import streamlit as st
import os
from datetime import datetime
import json
from pathlib import Path
import base64
from io import BytesIO
from app import (
    create_order_agent,
    load_menu,
    load_order_history,
    process_audio_to_text
)

# Configuración de la página
st.set_page_config(
    page_title="Cafetería - Toma de Pedidos",
    page_icon="☕",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Estilos CSS personalizados
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #6F4E37;
        text-align: center;
        padding: 1rem 0;
        background: linear-gradient(135deg, #FFF8DC 0%, #F5DEB3 100%);
        border-radius: 10px;
        margin-bottom: 2rem;
    }
    
    .order-card {
        background-color: #FFF8DC;
        padding: 1rem;
        border-radius: 10px;
        border-left: 4px solid #6F4E37;
        margin: 0.5rem 0;
    }
    
    .menu-item {
        background-color: #FFFAF0;
        padding: 0.8rem;
        border-radius: 8px;
        margin: 0.5rem 0;
        border-left: 3px solid #D2691E;
    }
    
    .category-header {
        color: #6F4E37;
        font-weight: bold;
        font-size: 1.2rem;
        margin-top: 1rem;
        padding: 0.5rem;
        background-color: #F5DEB3;
        border-radius: 5px;
    }
    
    .price-tag {
        color: #228B22;
        font-weight: bold;
    }
    
    /* Fix for message visibility in both light and dark modes */
    .stChatMessage {
        background-color: #FFFAF0;
        color: #000000; /* Force black text */
    }
    
    /* Ensure markdown inside chat message is also black */
    .stChatMessage p, .stChatMessage li, .stChatMessage h1, .stChatMessage h2, .stChatMessage h3 {
        color: #4A3B2C !important; /* Dark brown for readability */
    }

    div[data-testid="stChatMessageContent"] {
        color: #4A3B2C !important;
    }
</style>
""", unsafe_allow_html=True)

# Inicializar session state
if 'conversation_history' not in st.session_state:
    st.session_state.conversation_history = []

if 'messages' not in st.session_state:
    st.session_state.messages = []

if 'agent' not in st.session_state:
    st.session_state.agent = create_order_agent()

# Header
st.markdown('<div class="main-header">☕ Cafetería - Sistema de Pedidos ☕</div>', unsafe_allow_html=True)

# Sidebar
with st.sidebar:
    st.header("📋 Menú")
    
    # Mostrar menú
    menu = load_menu()
    
    for categoria, items in menu.get("categorias", {}).items():
        st.markdown(f'<div class="category-header">{categoria.upper().replace("_", " ")}</div>', unsafe_allow_html=True)
        
        for item in items:
            with st.expander(f"☕ {item['nombre']}"):
                st.write(f"**Descripción:** {item['descripcion']}")
                
                if 'precio' in item:
                    st.markdown(f'<span class="price-tag">💵 ${item["precio"]}</span>', unsafe_allow_html=True)
                elif 'precio_base' in item:
                    st.markdown(f'<span class="price-tag">💵 Desde ${item["precio_base"]}</span>', unsafe_allow_html=True)
                elif 'precio_unitario' in item:
                    st.markdown(f'<span class="price-tag">💵 ${item["precio_unitario"]} c/u</span>', unsafe_allow_html=True)
                
                if 'tamaños' in item:
                    st.write("**Tamaños:**")
                    for tamano, precio in item['tamaños'].items():
                        st.write(f"  - {tamano.title()}: ${precio}")
                
                if 'variedades' in item:
                    if isinstance(item['variedades'], list):
                        varieties = []
                        for v in item['variedades']:
                            if isinstance(v, dict):
                                varieties.append(f"{v.get('nombre')} (${v.get('precio')})")
                            else:
                                varieties.append(str(v))
                        st.write(f"**Variedades:** {', '.join(varieties)}")
    
    # Extras
    if "extras" in menu:
        st.markdown('<div class="category-header">EXTRAS</div>', unsafe_allow_html=True)
        for extra in menu["extras"]:
            st.write(f"**{extra['nombre']}**: ${extra['precio']}")
    
    st.markdown("---")
    
    # Historial de pedidos
    st.header("📊 Historial de Pedidos")
    order_history = load_order_history()
    
    if order_history:
        st.metric("Total de Pedidos", len(order_history))
        
        # Mostrar últimos 5 pedidos
        st.subheader("Últimos Pedidos")
        for order in reversed(order_history[-5:]):
            with st.expander(f"🧾 {order['nombre_cliente']} - ${order['total']}"):
                st.write(f"**ID:** {order['order_id'][:8]}...")
                st.write(f"**Fecha:** {datetime.fromisoformat(order['timestamp']).strftime('%d/%m/%Y %H:%M')}")
                st.write("**Items:**")
                for item in order['items']:
                    st.write(f"  - {item['cantidad']}x {item['nombre']} (${item['subtotal']})")
                if order.get('notas'):
                    st.write(f"**Notas:** {order['notas']}")
    else:
        st.info("No hay pedidos registrados aún")
    
    # Botón para limpiar conversación
    st.markdown("---")
    if st.button("🔄 Nueva Conversación"):
        st.session_state.conversation_history = []
        st.session_state.messages = []
        # Recargar agente para limpiar su memoria interna si la tuviera
        st.session_state.agent = create_order_agent()
        st.rerun()

# Main chat interface
st.header("💬 Chat de Pedidos")

# Display chat messages
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# Función para procesar y mostrar respuesta
def handle_agent_response(user_input, render_ui=True):
    """
    Procesa la respuesta del agente.
    Args:
        user_input: El texto del usuario
        render_ui: Si True, renderiza en la UI (para chat input). Si False, solo actualiza el estado (para audio).
    """
    # Agregar al historial de conversación de LangChain
    st.session_state.conversation_history.append({
        "role": "user",
        "content": user_input
    })
    
    try:
        if render_ui:
            # Modo normal: renderizar en tiempo real
            with st.chat_message("assistant"):
                with st.spinner("Pensando..."):
                    result = st.session_state.agent.invoke({
                        "messages": st.session_state.conversation_history
                    })
                    
                    # Actualizar historial
                    st.session_state.conversation_history = result['messages']
                    
                    # Obtener la última respuesta
                    if 'messages' in result:
                        final_message = result['messages'][-1]
                        agent_output = final_message.content
                        
                        # Mostrar respuesta
                        st.markdown(agent_output)
                        
                        # Agregar a mensajes de UI
                        st.session_state.messages.append({
                            "role": "assistant",
                            "content": agent_output
                        })
                        
                        # Intentar extraer Token Usage (Depende del proveedor/modelo)
                        if hasattr(final_message, 'response_metadata'):
                            usage = final_message.response_metadata.get('token_usage')
                            if usage:
                                # Log discreto en la UI (expander o status pequeño abajo)
                                with st.expander("📊 Tokens Usage (Debug)", expanded=False):
                                    st.json(usage)
                                    if 'total_tokens' in usage:
                                        st.caption(f"Total Tokens: {usage['total_tokens']}")
        else:
            # Modo audio: solo actualizar estado, sin renderizar
            result = st.session_state.agent.invoke({
                "messages": st.session_state.conversation_history
            })
            
            # Actualizar historial
            st.session_state.conversation_history = result['messages']
            
            # Obtener la última respuesta y agregarla al estado
            if 'messages' in result:
                final_message = result['messages'][-1]
                agent_output = final_message.content
                
                # Solo agregar a mensajes de UI, NO renderizar
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": agent_output
                })

    except Exception as e:
        error_msg = f"❌ Error del agente: {str(e)}\n\nPor favor, intenta reformular tu pregunta o usa el chat de texto."
        print(f"DEBUG - Error completo: {e}")  # Para debugging en consola
        if render_ui:
            st.error(error_msg)
        else:
            # En modo audio, guardar error para mostrarlo después del rerun
            st.session_state.messages.append({
                "role": "assistant",
                "content": error_msg
            })

# Audio input section - Intentando replicar estilo "botón" a la derecha o izquierda
# Streamlit nativo no permite poner botones DENTRO del chat_input.
# Ponemos el audio_input "flotando" justo antes del input, alineado a la derecha para simular lo de la imagen
# o a la izquierda como pidió antes el usuario. La imagen muestra derecha.
# El usuario pidió "boton del microfono como aparece en la imagen" (a la derecha).
# Usaremos columnas.

c_space, c_mic = st.columns([8, 1])
with c_mic:
    # st.audio_input se renderiza como un botón de microfono en versiones recientes cuando está 'vacío'
    audio_val = st.audio_input("🎙️", label_visibility="collapsed")

if audio_val:
    # Evitar reprocesar el mismo audio usando un hash del contenido
    if 'last_audio_hash' not in st.session_state:
        st.session_state.last_audio_hash = None
        
    # Leer bytes del audio para obtener hash
    audio_bytes = audio_val.getvalue()
    audio_hash = hash(audio_bytes)
    
    if audio_hash != st.session_state.last_audio_hash:
        st.session_state.last_audio_hash = audio_hash
        
        with st.spinner("Procesando audio..."):
            # Crear nombre único para el archivo temporal usando timestamp y hash
            temp_audio_path = f"temp_audio_{datetime.now().timestamp()}_{audio_hash}.wav"
            try:
                # Guardar audio temporal
                with open(temp_audio_path, "wb") as f:
                    f.write(audio_bytes)
                
                # Transcribir audio (el agente recibe el texto ya transcribido)
                transcription = process_audio_to_text(temp_audio_path)
                
                # Limpiar archivo temporal inmediatamente después de transcribir
                if os.path.exists(temp_audio_path):
                    os.remove(temp_audio_path)
                
                if transcription:
                    # Agregar mensaje del usuario al historial de UI
                    st.session_state.messages.append({"role": "user", "content": transcription})
                    
                    # Procesar respuesta del agente (sin renderizar, solo actualizar estado)
                    handle_agent_response(transcription, render_ui=False)
                    
                    # Mostrar toast confirmando transcripción
                    st.toast(f"🎤 Dijiste: {transcription}", icon="✅")
                    
                    # Forzar actualización de la UI para mostrar todo correctamente
                    st.rerun()
                else:
                    st.toast("No se pudo transcribir o saldo insuficiente.", icon="⚠️")
                
            except Exception as e:
                st.toast(f"Error: {e}", icon="❌")
                # Asegurar limpieza en caso de error
                if os.path.exists(temp_audio_path):
                    os.remove(temp_audio_path)

# Chat input
if prompt := st.chat_input("Pregunta lo que quieras..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)
    handle_agent_response(prompt)

# Footer con información
st.markdown("---")
st.markdown("""
<div style='text-align: center; color: #6F4E37; padding: 1rem;'>
    <p>💡 <b>Tips:</b> Pregunta por precios, variantes, o haz tu pedido completo.</p>
</div>
""", unsafe_allow_html=True)
