# Agente de Pedidos de Cafetería ☕

Este proyecto implementa un agente conversacional inteligente para una cafetería, capaz de tomar pedidos por texto y audio, consultar un menú en tiempo real, validar disponibilidad y registrar órdenes estructuradas.

## ✨ Características

-   **Conversación Natural**: Agente basado en LLMs (Gemini/Llama/GPT) que charla amablemente con el cliente.
-   **Audio Input**: Soporte para tomar pedidos por voz usando modelos multimodales (Gemini).
-   **Consulta de Menú**: El agente busca precios y productos en un CSV (`menu.csv`) para dar información precisa.
-   **Validación de Pedidos**: Verifica que los productos existan y calcula totales antes de confirmar.
-   **Interfaz Web**: UI moderna construida con Streamlit, simulando una app de delivery/cafetería.
-   **Historial**: Registro de pedidos confirmados en `order_history.json`.

## 🚀 Instalación y Uso

1.  **Clonar el repositorio**:
    ```bash
    git clone <url-repositorio>
    cd agente_pedidos
    ```

2.  **Instalar dependencias**:
    ```bash
    pip install -r requirements.txt
    ```

3.  **Configurar API Key**:
    Crea un archivo `.env` en la raíz y agrega tu llave de OpenRouter:
    ```
    OPENROUTER_API_KEY=sk-or-v1-...
    ```

4.  **Ejecutar la App**:
    ```bash
    streamlit run bakery_app.py
    ```

## 🛠️ Estructura del Proyecto

-   `app.py`: Lógica del agente (Python + LangChain), herramientas y configuración del LLM.
-   `bakery_app.py`: Interfaz de usuario (Streamlit).
-   `menu.csv` / `menu.json`: Tabla de productos.
-   `test_agent.py`: Tests unitarios para validar la lógica.

## 🧪 Tests

Para verificar que el agente funciona correctamente:
```bash
python -m unittest test_agent.py
```

## 📝 Notas
- El modelo de audio (Gemini) puede requerir créditos en OpenRouter.
- El agente principal se puede configurar en `app.py` (`MODEL_AGENT`).
