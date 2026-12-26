# KitDirector

Kit de producción audiovisual asistido por cualquier agente de IA con acceso a terminal (`agy`, Claude Code, OpenAI Codex CLI), adaptable a cualquier canal, idioma, identidad visual y formato.

## Principio de arquitectura
- **`AGENTS.md`** es la única fuente de instrucciones del kit (`CLAUDE.md` solo apunta a él para Claude Code).
- Toda la lógica ejecutable vive en **`scripts/`**, **`apps/`** y **`.agents/skills/`**, por lo que no depende de funciones exclusivas de un agente concreto.
- El servidor MCP (`kitplugtoplay`) es **opcional**; `scripts/instalar.ps1` genera su configuración para cada agente (`.agents/mcp_config.json`, `.mcp.json` y `.codex/config.toml`).

## Compatibilidad de agentes

| Agente | Archivo de entrada | Config MCP opcional | Nota de ejecución | Estado |
|---|---|---|---|---|
| **Antigravity CLI (`agy`)** | `AGENTS.md` | `.agents/mcp_config.json` | Soporta `crear_motion` vía MCP | **no probado** |
| **Claude Code** | `CLAUDE.md` → `AGENTS.md` | `.mcp.json` | En Motion usa `apps/motion/` por terminal | **no probado** |
| **OpenAI Codex CLI** | `AGENTS.md` | `.codex/config.toml` | En Motion usa `apps/motion/` por terminal | **no probado** |

## Requisitos
- Windows 10 u 11
- Un agente de IA con acceso a terminal (`agy`, Claude Code o Codex CLI)
- Python 3.11 o superior
- Node.js LTS y npm
- FFmpeg y FFprobe (con soporte de filtro `whisper` para transcripción local)
- HyperFrames CLI (opcional, necesario para renderizar escenas de Motion)

## Inicio rápido
1. Clona o descarga este repositorio.
2. Abre la carpeta con tu agente con terminal (o ejecuta `INICIAR.bat` si usas `agy`).
3. Escribe: **`Configura mi kit`**.

El agente ejecutará `scripts/diagnostico.ps1`, te pedirá permiso una sola vez para instalar lo que falte desde fuentes oficiales, creará tu perfil en `perfil/` y te propondrá tu primer video.

## Seguridad y privacidad
- Nunca subas archivos `.env`, claves de API ni contenido privado de `perfil/` o `proyectos/` a un repositorio público.
- Revisa [`apps/research/CLAVE_YOUTUBE.md`](apps/research/CLAVE_YOUTUBE.md) para configurar tu clave personal de YouTube Data API v3 en `apps/research/.env`.

## Estructura del proyecto
- `AGENTS.md`: única fuente de instrucciones (`CLAUDE.md` apunta a él).
- `perfil/`: identidad del canal del usuario (plantillas base en `perfil/_plantillas/`).
- `proyectos/`: carpetas de trabajo por cada video.
- `apps/`: motores locales (`research`, `autoedit`, `motion`, `automatizacion`).
- `.agents/skills/`: flujos y criterios editoriales por etapa.
- `scripts/`: diagnóstico (`diagnostico.ps1`), instalación idempotente (`instalar.ps1`) y arranque (`iniciar.ps1`).
- `tests/`: pruebas unitarias offline (`python -m unittest discover -s tests`).
