---
name: configurar-kit
description: Configura KitDirector por primera vez con cualquier agente con terminal (agy, Claude Code, Codex CLI). Úsala cuando el usuario pida "configura mi kit", instalar, empezar, revisar el equipo o cambiar el perfil de su canal o personaje, o cuando no exista perfil/canal.md.
---

# Configurar el kit

El usuario puede no saber nada técnico. Explica cada paso con claridad y sin jerga.

## 1. Diagnóstico inicial (siempre primero)
Ejecuta:
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/diagnostico.ps1
```
Muestra al usuario un resumen claro de qué está instalado (`OK`) y qué falta (`FALTA` o `REVISAR`).

- `REVISAR`: el programa existe pero no respondió bien. Muestra el mensaje.
- Python en `REVISAR` con mención de Microsoft Store: es un alias, no Python real. Inclúyelo en lo que falta por instalar (y explica si hace falta desactivar el alias de ejecución de aplicaciones).
- `hyperframes` es opcional (solo necesario si se renderizan escenas de Motion).
- `winget` solo importa si falta algún programa del sistema.

## 2. Pedir permiso una sola vez e instalar lo que falta
Si falta algún programa del sistema (`python`, `node`, `ffmpeg`) o falta preparar el entorno local (`.venv`, dependencias en `apps/requirements.txt`, modelo Whisper de ~490 MB en `apps/autoedit/models/` y archivos opcionales de MCP):

1. Explica en una lista breve **todo** lo que falta, indicando que proviene de fuentes oficiales (`winget`: `Python.Python.3.12`, `OpenJS.NodeJS.LTS`, `Gyan.FFmpeg`; PyPI para `.venv`; HuggingFace `ggerganov/whisper.cpp` para `ggml-small.bin`).
2. **Pide permiso una sola vez** para instalar lo que falta.
3. Con esa autorización:
   - Instala únicamente los programas del sistema que falten vía `winget` (si falta `winget`, guía a las páginas oficiales).
   - Ejecuta `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/instalar.ps1` (este script es idempotente: no reinstala `.venv` ni vuelve a descargar `ggml-small.bin` si ya existen).
4. Vuelve a ejecutar `scripts/diagnostico.ps1` para verificar que todo quedó listo. Si el usuario vuelve a pedir `"Configura mi kit"`, detecta lo ya instalado y no reinstales nada.

## 3. Crear el perfil del canal
Si `perfil/canal.md` no existe, pregunta de a una cosa (acepta "no sé" y propón una opción):
1. Nombre del canal y de qué trata.
2. Idioma, país y público.
3. Tono y humor.
4. ¿Con personaje, solo voz o presentador real? Si hay personaje, su descripción e imagen.
5. Colores y tipografía preferidos.

Crea `perfil/canal.md`, `perfil/voz.md`, `perfil/identidad.md` (solo si hay personaje) y `perfil/estilo.json` a partir de `perfil/_plantillas/`.
Si ya existen, muestra qué cambiaría y pide permiso antes de sobrescribir.

## 4. Claves (opcional)
No pidas claves en el chat ni las leas. Si va a usar el motor de investigación de YouTube (`apps/research/`), indícale seguir `apps/research/CLAVE_YOUTUBE.md` para pegar su clave en `apps/research/.env`.

## 5. Cierre y propuesta del primer video
Resume qué quedó comprobado (entorno, MCP opcional generado para `agy` / Claude Code / Codex CLI y perfil).
Inmediatamente después, **propón un primer video concreto** alineado con el tema, público y formato de `perfil/canal.md`, y ofrece empezar por la primera etapa (`referencias`, `seleccion` o `investigacion`).
