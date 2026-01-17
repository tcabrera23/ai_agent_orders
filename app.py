from langchain_openai import ChatOpenAI
from langchain.agents import create_agent
from langchain.tools import tool
from pydantic import BaseModel, Field
from dotenv import load_dotenv
import os
import json
import base64
from datetime import datetime
from typing import Optional, List
import uuid
import pandas as pd
import requests

load_dotenv()

# Configuración del modelo principal (Agente de pedidos)
# Usando un modelo que soporte bien function calling
# GPT-4 o GPT-3.5-turbo también son confiables y ecónomicos para function calling
MODEL_AGENT = "google/gemini-3-flash-preview"

# Configuración del modelo para Transcripción (Debe ser Multimodal)
MODEL_AUDIO = "google/gemini-3-flash-preview" 

MENU_FILE = "menu.json"
MENU_CSV = "menu.csv"
HISTORY_FILE = "order_history.json"

# Cargar DataFrame Global
try:
    df_menu = pd.read_csv(MENU_CSV)
except Exception:
    df_menu = pd.DataFrame()

# Pydantic Models
class OrderItem(BaseModel):
    """Modelo para un item del pedido"""
    nombre: str
    cantidad: int
    tamano: Optional[str] = None
    variedad: Optional[str] = None
    precio_unitario: float
    subtotal: float

class ClientOrder(BaseModel):
    """Modelo para pedido del cliente"""
    nombre_cliente: str
    items: List[OrderItem]
    total: float
    notas: Optional[str] = None

class SavedOrder(BaseModel):
    """Modelo para pedidos guardados en historial"""
    order_id: str
    timestamp: str
    nombre_cliente: str
    items: List[OrderItem]
    total: float
    notas: Optional[str] = None
    validado: bool = True

# Funciones auxiliares
def load_menu() -> dict:
    """Carga el menú desde el archivo JSON (para la UI)"""
    try:
        with open(MENU_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return {"categorias": {}}
    except json.JSONDecodeError:
        return {"categorias": {}}

def load_order_history() -> list:
    """Carga el historial de pedidos"""
    try:
        with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return []
    except json.JSONDecodeError:
        return []

def save_order_to_file(order: ClientOrder) -> str:
    """Guarda un pedido en el historial"""
    history = load_order_history()
    
    saved_order = SavedOrder(
        order_id=str(uuid.uuid4()),
        timestamp=datetime.now().isoformat(),
        nombre_cliente=order.nombre_cliente,
        items=order.items,
        total=order.total,
        notas=order.notas,
        validado=True
    )
    
    history.append(saved_order.model_dump())
    
    try:
        with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
            json.dump(history, f, ensure_ascii=False, indent=2)
        return saved_order.order_id
    except Exception as e:
        print(f"Error al guardar pedido: {e}")
        return ""

def validate_order_against_menu(order: ClientOrder) -> tuple[bool, str]:
    """
    Valida que todos los items del pedido existan en el menú.
    Usa el DataFrame para validar.
    """
    if df_menu.empty:
        return True, "No se pudo validar (menú vacío)"
        
    errors = []
    
    # Normalizar nombres del menú para búsqueda
    available_items = set(df_menu['nombre'].str.lower().tolist())
    
    # Validar cada item del pedido
    for item in order.items:
        # Búsqueda simple
        if item.nombre.lower() not in available_items:
            # Búsqueda parcial si no es exacto
            matches = df_menu[df_menu['nombre'].str.contains(item.nombre, case=False, na=False)]
            if matches.empty:
                 errors.append(f"El item '{item.nombre}' no se encuentra en el menú")
    
    if errors:
        return False, "; ".join(errors)
    return True, "Pedido válido"

def process_audio_to_text(audio_path: str) -> str:
    """
    Procesa audio con OpenRouter usando requests directo para evitar problemas con LangChain.
    Usa el modelo Gemini explícitamente.
    """
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        print("Error: OPENROUTER_API_KEY no encontrada")
        return ""
        
    url = "https://openrouter.ai/api/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    try:
        # Leer y codificar audio
        with open(audio_path, "rb") as audio_file:
            audio_base64 = base64.b64encode(audio_file.read()).decode('utf-8')
        
        # Determinar formato (wav o mp3) - Gemini soporta wav
        # Si viene de st.audio_input suele ser wav
        
        messages = [
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": "Transcribe este audio a texto en español. Solo devuelve el texto transcrito."
                    },
                    {
                        "type": "input_audio",
                        "input_audio": {
                            "data": audio_base64,
                            "format": "wav" 
                        }
                    }
                ]
            }
        ]

        payload = {
            "model": MODEL_AUDIO,
            "messages": messages
        }

        response = requests.post(url, headers=headers, json=payload)
        response_data = response.json()
        
        if 'choices' in response_data and len(response_data['choices']) > 0:
            return response_data['choices'][0]['message']['content']
        else:
            print(f"Error en respuesta API: {response_data}")
            return ""

    except Exception as e:
        print(f"Error procesando audio: {e}")
        return ""

# ---- TOOLS ----
@tool
def consult_menu(query: str) -> str:
    """
    Busca productos en el menú usando Pandas.
    Args:
        query: Término de búsqueda (ej: 'cafe', 'tostado', 'precio de medialunas').
    Returns:
        String con la información de los productos encontrados (nombre, descripción, precio, opciones).
    """
    if df_menu.empty:
        return "Error: El menú no está cargado."
    
    # Convertir query a minúsculas
    q = query.lower()
    
    # Filtrar dataframe
    # Busca en nombre, categoría o descripción
    mask = (
        df_menu['nombre'].str.contains(q, case=False, na=False) | 
        df_menu['categoria'].str.contains(q, case=False, na=False) |
        df_menu['descripcion'].str.contains(q, case=False, na=False)
    )
    
    results = df_menu[mask]
    
    if results.empty:
        return f"No se encontraron productos que coincidan con '{query}'."
        
    # Formatear salida
    output = "Productos encontrados:\n"
    for _, row in results.iterrows():
        output += f"- {row['nombre']} ({row['categoria']}): ${row['precio_base']}\n"
        if row['descripcion']:
            output += f"  Desc: {row['descripcion']}\n"
        if str(row['tamaños']) != 'nan' and row['tamaños']:
            output += f"  Tamaños: {row['tamaños']}\n"
        if str(row['variedades']) != 'nan' and row['variedades']:
            output += f"  Variedades: {row['variedades']}\n"
        if str(row['opciones']) != 'nan' and row['opciones']:
            output += f"  Opciones: {row['opciones']}\n"
        output += "---\n"
            
    return output

@tool
def submit_order(nombre_cliente: str, items: List[dict], total: float, notas: str = "") -> str:
    """
    FINALIZA y GUARDA el pedido en el sistema una vez que el cliente ha confirmado todo.
    
    Args:
        nombre_cliente: Nombre del cliente.
        items: Lista de diccionarios con keys: nombre, cantidad, tamano (opc), variedad (opc), precio_unitario, subtotal.
        total: Precio total del pedido.
        notas: Notas adicionales (opcional).
        
    Returns:
        Mensaje de confirmación con el ID del pedido.
    """
    try:
        order_items = [OrderItem(**item) for item in items]
        
        client_order = ClientOrder(
            nombre_cliente=nombre_cliente,
            items=order_items,
            total=total,
            notas=notas
        )
        
        order_id = save_order_to_file(client_order)
        return f"Pedido guardado exitosamente. ID: {order_id}"
    except Exception as e:
        return f"Error al guardar pedido: {str(e)}"

# Inicializar el agente
def create_order_agent():
    """Crea el agente con acceso al tool de búsqueda de menú"""
    
    system_prompt = """Eres un asistente amable y eficiente de la cafetería "Aroma & Sabor de Argentina.".

TU OBJETIVO: Conversar con el cliente para tomar su pedido, resolver dudas sobre el menú y finalmente registrar la orden.

HERRAMIENTAS:
1. `consult_menu`: ÚSALA SIEMPRE para buscar precios, variantes y confirmar que tenemos los productos. NO inventes precios.
2. `submit_order`: ÚSALA ÚNICAMENTE cuando el cliente haya CONFIRMADO su pedido final y tengas todos los detalles (tamaños, variedades, etc).

REGLAS DE INTERACCIÓN:
- Sé conversacional y amable. No devuelvas JSON crudo al usuario.
- Si el cliente pide algo genérico (ej: "un café"), pregunta los detalles (¿qué tipo?, ¿qué tamaño?). Usa `consult_menu` para ver qué opciones tenemos.
- Antes de finalizar, haz un resumen del pedido con el total y pide confirmación con el nombre del cliente.
- SOLO cuando el cliente diga "sí" o confirme, llama a la herramienta `submit_order`.
- Trabajas con la moneda Peso Argentino (ARS).
"""
    
    llm = ChatOpenAI(
        api_key=os.getenv("OPENROUTER_API_KEY"),
        base_url="https://openrouter.ai/api/v1",
        model=MODEL_AGENT,
        temperature=0.7,
    )
    
    tools = [consult_menu, submit_order]
    
    agent = create_agent(
        llm, 
        tools, 
        system_prompt=system_prompt
    )
    
    return agent

if __name__ == "__main__":
    agent = create_order_agent()
    print("Agente conversacional creado.")