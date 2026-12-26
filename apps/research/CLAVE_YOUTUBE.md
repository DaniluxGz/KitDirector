# Clave de la API de YouTube

La app de investigación necesita tu propia clave. Es personal: no la compartas ni la pegues en el chat.

1. Entra a https://console.cloud.google.com con tu cuenta de Google y crea un proyecto.
2. En "APIs y servicios > Biblioteca", busca **YouTube Data API v3** y habilítala.
3. En "APIs y servicios > Credenciales", elige "Crear credenciales > Clave de API".
4. Edita la clave y restríngela a YouTube Data API v3.
5. En `apps\research`, copia `.env.example` como `.env` y escribe la clave después de `YOUTUBE_API_KEY=`.

La API tiene una cuota diaria gratuita y cada búsqueda gasta bastante. Si se agota, espera al día siguiente.

Para abrir la app, desde la carpeta del kit:

    cd apps\research
    ..\..\.venv\Scripts\python.exe gui.py
