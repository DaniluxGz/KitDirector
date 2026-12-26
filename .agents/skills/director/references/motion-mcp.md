# Motion graphics por MCP

Servidor local opcional `kitplugtoplay`. Herramientas: `consultar_cuota_agy`, `crear_motion`, `estado_motion`.
- **Nota multiagente:** `crear_motion` y `crear_cola_motion` delegan la generación internamente en `agy --print`. Si trabajas desde **Claude Code** o **Codex CLI** sin `agy`, usa directamente los scripts locales en `apps/motion/` (`node motion/logos.cjs`, `node motion/progress.cjs`, `node motion/new.cjs`) y renderiza con `hyperframes` desde la terminal.
Si estas herramientas no están disponibles, dilo y ofrece la vía manual de la skill.

## Generar
1. Calcula la duración con las fronteras de `autoedit-v0.7.md` sobre la transcripción real. Pasa `segundos` = fotogramas / 30 (hasta 6 decimales). Sin transcripción no inventes la duración; pide el archivo.
2. Consulta la cuota. Si no está disponible, no generes y di cuándo se reinicia.
3. Llama a `crear_motion`:
   - `nombre`: `S01_dinero.mp4` (letras sin tildes, números, `-` o `_`).
   - `segundos`: texto, por ejemplo `"6"`.
   - `brief`: solo lo que debe verse. El script ya añade ID, formato 1920 × 1080, 30 fps, sin audio y render. No escribas «sin renderizar» ni «no renderices».
4. Se procesa un trabajo a la vez y corre en segundo plano. No puedes avisar por tu cuenta: di al usuario que escriba para revisar y que deje el agente abierto. Lanza la siguiente escena cuando la anterior esté `listo`.

## Comprobar
1. `estado_motion` no gasta cuota. Valida el MP4 y lo entrega en `apps/autoedit/recursos/`.
2. Si puedes leer archivos, abre `apps/motion/componentes/<id>/index.html` y `scene.js` (el id es el nombre en minúsculas con `-` en vez de `_`) y coteja textos, cifras, unidades y marcas con el guion.
3. No puedes ver la animación a partir de esos archivos. No afirmes que se ve bien.

## Fallos y correcciones
- `en_curso` u `ocupado`: espera. `revisar`, `error` o `sin_render`: lee el mensaje y explica la causa. No reintentes solo, porque cada generación gasta cuota.
- No hay edición de una composición existente. Una corrección es una generación nueva con otro nombre (`S01_dinero_r02.mp4`) y un brief completo. Avisa de que gasta cuota.

## AutoEdit
- `transcribir_narracion(audio, salida)`: `audio` es un nombre dentro de `recursos/`; `salida`, un `.json` nuevo en `renders/`.
- `ejecutar_autoedit()`: ejecuta `autoedit.py` con `apps/autoedit/montaje.json`. Antes de llamarlo escribe ese archivo en modo `clip` con un `output` nuevo y guarda una copia con el nombre del clip.
- `estado_autoedit()`: si algo quedó `en_curso`, el usuario escribe y lo consultas.
- Si hay `error`, lee `log_tail` y explica la causa. Corrige el JSON cuando sea un problema del montaje y vuelve a ejecutar. No modifiques los scripts ni borres salidas sin permiso.
- `listo` confirma que los archivos existen y pasaron las validaciones del motor. La sincronía y la apariencia las revisa el usuario en la previsualización.

## Cola de motion (método por defecto para un video)
- `crear_cola_motion(escenas)`: lista de `{nombre, segundos, brief}`. Corre sola en el PC, una escena tras otra.
- `estado_cola_motion()`: sigue la cola. Mientras puedas, sigue consultando hasta que termine; si no alcanzas, di cuántas van. La cola continúa sin ti con el agente abierto.
- `sin_cuota`: di cuántas escenas faltan y cuándo se reinicia la cuota. Cuando haya cuota, llama a `reanudar_cola_motion()`; no pidas repetir briefs ni datos.
- `detenida_por_errores` o `terminada_con_errores`: explica la causa. No reintentes una escena con error sin avisar; requiere un nombre nuevo.
