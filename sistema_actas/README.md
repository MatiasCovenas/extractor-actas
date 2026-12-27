# Extractor de Actas y Materiales

## Estructura
- `app.py`: interfaz web en Streamlit limpia para el usuario final (sin contraseña ni paneles técnicos).
- `core/config.py`: modelo por defecto, valor para celdas vacías (`-`), extensiones y columnas de Excel.
- `core/prompts.py`: reglas de lectura para Gemini Vision.
- `core/validators.py`: limpieza de números, letras, hora (`HH:MM`), firma y relleno de vacíos con `-`.
- `core/extractor.py`: lectura de PDF/imágenes página por página y llamadas a Gemini con reintento ante `429`/`503`.
- `core/exporter.py`: generación dinámica del archivo `reporte_actas.xlsx`.
- `check.py`: verificación local sin llamar a la API.

## Ejecución local
1. Copiar `.streamlit/secrets.toml.example` a `.streamlit/secrets.toml` y colocar `GEMINI_API_KEY`.
2. Activar `.venv` e instalar dependencias: `pip install -r requirements.txt`.
3. Verificar: `python check.py`.
4. Iniciar: `streamlit run app.py`.
