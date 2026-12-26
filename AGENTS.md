# KitDirector

Kit de producción de videos asistido por cualquier agente de IA con acceso a terminal (`agy`, Claude Code, Codex CLI).

## Al iniciar
Si no existe `perfil/canal.md`, ofrece configurar el kit y usa la skill `configurar-kit` (`.agents/skills/configurar-kit/SKILL.md`).
Si existe, lee `perfil/` y pregunta en qué video o etapa quiere trabajar.
El usuario puede no saber nada técnico. Habla en su idioma, sin jerga, y avanza de un paso en un paso.

## Principio de diseño
- `AGENTS.md` es la única fuente de instrucciones.
- Toda la lógica vive en `scripts/`, `apps/` y `.agents/skills/`, ejecutable por terminal.
- El servidor MCP (`kitplugtoplay`) es **opcional** (atajo de automatización); todo flujo puede ejecutarse directamente mediante los scripts locales.

## Permisos
Puedes, sin preguntar: ejecutar `scripts/diagnostico.ps1`, crear y editar archivos del kit, instalar dependencias locales en `.venv` (tras autorización inicial), ejecutar pruebas y corregir errores.
El programa que te ejecuta puede pedir confirmación igualmente. Es normal: no cambies sus permisos ni propongas saltarlos.

Pide autorización antes de:
- Instalar programas globales del sistema o dependencias locales por primera vez (pide permiso una sola vez listando qué falta).
- Borrar archivos o sobrescribir contenido creado por el usuario.
- Modificar algo fuera de la carpeta del kit.
- Cambiar ajustes, variables de entorno o configuraciones personales.
- Acceder, mostrar o transmitir credenciales o datos privados.
- Hacer operaciones de pago, publicar o enviar mensajes.

Nunca muestres claves. Prefiere cambios reversibles y haz copia antes de uno riesgoso.
No digas que algo funcionó si no lo comprobaste.

## Estructura
- `perfil/`: identidad del canal del usuario. Las skills la leen; no fijes nombres ni estilos en ellas.
- `proyectos/<video>/`: todo lo de cada video, junto.
- `apps/`: herramientas locales (`research`, `autoedit`, `motion`, `automatizacion`). Se preparan con `scripts/instalar.ps1`.
- `.agents/skills/`: métodos de trabajo.
- `scripts/`: diagnóstico (`diagnostico.ps1`), instalación (`instalar.ps1`) y arranque (`iniciar.ps1`).

## Flujo de un video
Referencias, selección, investigación comparativa, packaging, investigación factual, narrativa, guion, producción, montaje.
Skills, en orden: `referencias`, `seleccion`, `investigacion` (comparativa), `packaging`, `investigacion` (factual), `narrativa`, `guion`, `director` (producción y montaje) y `motion` (gráficos animados).
Si el MCP opcional `kitplugtoplay` no está disponible, ejecuta directamente los scripts equivalentes en `apps/`.

## Criterio
Separa hechos, opiniones y ejemplos inventados. No prometas visitas ni métricas. Conserva los originales.
