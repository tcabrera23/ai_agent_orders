"""
Este programa tiene como objetivo evaluar el comportamiento de un agente y mi sistema en general de "main.py"
"""

from pydantic import BaseModel
from langchain_openai import ChatOpenAI
from os import getenv
import pandas as pd
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

class JudgeOutput(BaseModel):
    score: int
    reason: str
    order_registered: bool
    detected_items: list[str]

def evaluate_conversation(conversation_history: list[dict]) -> JudgeOutput:
    """
    Evalúa una conversación completa para determinar si el agente logró registrar el pedido.
    Args:
        conversation_history: Lista de dicts con 'role' y 'content'.
    """
    # Convertir historial a texto
    transcript = ""
    for msg in conversation_history:
        role = msg.get('role', 'unknown')
        content = msg.get('content', '')
        transcript += f"{role.upper()}: {content}\n"
    
    prompt = f"""
    Eres un juez experto en evaluar el desempeño de un agente de toma de pedidos.
    
    TAREA: Analiza la siguiente transcripción y determina:
    1. Si el agente completó exitosamente el registro del pedido (debe haber confirmación explícita o uso de herramienta).
    2. Calidad de la atención (1-4).
    3. Qué items se pidieron.

    CRITERIOS DE PUNTAJE (score):
    - 1: Falló completamente o fue grosero.
    - 2: Tomó el pedido pero con errores o dudas graves.
    - 3: Buen desempeño, pedido registrado correctamente.
    - 4: Excelente, proactivo, verificó detalles y precios.

    TRANSCRIPCIÓN:
    {transcript}
    
    Devuelve un JSON con: score, reason, order_registered (bool), detected_items.
    """
    
    llm = ChatOpenAI(
        api_key=getenv("OPENROUTER_API_KEY"),
        base_url="https://openrouter.ai/api/v1",
        model="openai/gpt-4o-mini",
        temperature=0
    )

    try:
        response = llm.with_structured_output(JudgeOutput).invoke(prompt)
        return response
    except Exception as e:
        return JudgeOutput(score=0, reason=f"Error evaluando: {e}", order_registered=False, detected_items=[])


