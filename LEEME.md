# KitDirector

Kit para producir videos con ayuda de un agente de IA con acceso a terminal (`agy`, Claude Code o Codex CLI).

## Necesitas
- Windows 10 u 11 e internet.
- Un agente con terminal: Antigravity CLI (`agy`), Claude Code o Codex CLI.
- Cerca de 2 GB libres. El agente revisa si faltan Python, Node.js o FFmpeg y pide permiso antes de instalarlos desde fuentes oficiales.
- Opcional: ElevenLabs (voz), Gemini (imágenes), CapCut (montaje final) y una clave de la API de YouTube.

## Empezar
1. Descomprime la carpeta en un lugar tuyo, por ejemplo Documentos. No la ejecutes desde dentro del ZIP.
2. Abre la carpeta con tu agente (o abre `INICIAR.bat` si usas `agy`).
3. Escribe: **Configura mi kit**.

El asistente revisa tu equipo (`scripts/diagnostico.ps1`), te pide permiso una vez para instalar lo que falte, pregunta por tu canal y te propone tu primer video.

## Estado de agentes
- Antigravity CLI (`agy`): **no probado**
- Claude Code: **no probado**
- OpenAI Codex CLI: **no probado**

## Después
- Pide lo que necesites con tus palabras: ideas, título y miniatura, investigación, guion o montaje.
- Cada video va en `proyectos/`. Tu canal se describe en `perfil/`.
- Clave de YouTube: `apps/research/CLAVE_YOUTUBE.md`.
- No compartas tu archivo `.env` ni tus claves.

El kit no garantiza visitas ni resultados. Revisa los datos antes de publicar.
