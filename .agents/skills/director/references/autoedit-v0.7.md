# AutoEdit v0.7 — Contrato operativo de clips

Describe el motor existente, no capacidades futuras. El usuario ejecuta Python + FFmpeg localmente; el agente dirige la producción y emite JSON. El modo recomendado para escenas individuales es `clip`: no generar video acumulado.

## Preparación única por video

- Desde la raíz de AutoEdit, guarda la locución y los visuales en `recursos/`. Si hay un MP3, puede usarse directamente. Si hay dos partes, unirlas en orden a WAV sin otra compresión con pérdida:

```powershell
ffmpeg -n -i recursos/voz_01.mp3 -i recursos/voz_02.mp3 -filter_complex "[0:a]aformat=sample_rates=48000:channel_layouts=mono[a0];[1:a]aformat=sample_rates=48000:channel_layouts=mono[a1];[a0][a1]concat=n=2:v=0:a=1[a]" -map "[a]" -c:a pcm_s16le recursos/voz_maestra.wav
```

- Escuchar la unión. Si se usó `recursos/voz.mp3`, ejecutar `python transcribe.py`. Para otro nombre, por ejemplo WAV:

```powershell
python -c "from transcribe import transcribe_audio; transcribe_audio('recursos/voz_maestra.wav', 'renders/narracion.json')"
```

- Whisper produce `renders/narracion.json` y un JSONL auxiliar. El JSON contiene `audio` (nombre del archivo), `language` y `segments` con `id`, `start`, `end`, `text`. Los tiempos están en segundos y son estimaciones de habla, no marcas exactas por palabra. No sobrescribe la transcripción existente; para audio cambiado utilizar nuevos nombres. Mantener el mismo archivo maestro para el montaje final en CapCut. El motor coteja nombres, no hash del audio.
- Pedir el JSON real al usuario y usar IDs existentes; guion aprobado manda sobre posibles errores de Whisper. No inventar marcas temporales.

## JSON por clip

Guardar UTF-8 en `montaje.json` en la raíz. Ejemplo ilustrativo (solo si existen los IDs 3, 4 y archivos indicados):

```json
{
  "mode": "clip",
  "audio": "voz_maestra.wav",
  "transcription": "narracion.json",
  "output": "clip_002.mp4",
  "scenes": [
    {"file": "S02_televisor.png", "segments": [3], "position": "left", "size": 0.6},
    {"segments": [4], "text": "EL NEGOCIO CONTINÚA", "style": "impact", "accent": true}
  ]
}
```

`audio` y `file` (incluido overlay) son relativos a `recursos/`; `transcription` y `output`, a `renders/`. No usar rutas absolutas, prefijos de carpeta, ni salir de esas carpetas. `output` termina en .mp4. `scenes` no puede estar vacío. Cada escena necesita `segments` (lista de enteros consecutivos) y un `file` o `text` no vacío. Todos los IDs del clip deben ser consecutivos, en orden, sin duplicados. No incluir `duration` ni `full_narration: true`. No incluir campos inventados ni comentarios JSON.

### Duración y continuidad

Una escena comienza en el inicio del primer segmento asignado, redondeado al fotograma de la cuadrícula global de 30 FPS; el segmento 1 empieza en cero. Termina al inicio del siguiente segmento de la transcripción, aunque esté fuera del clip; el último termina en la duración real del audio redondeada hacia arriba al fotograma. Las pausas se asignan a la escena precedente. Calcular los tiempos de los MP4 con estas fronteras, no simplemente restando `end - start`; si falta duración real del audio final, pedirla o dejar margen explícito al producir el recurso. Un MP4 principal debe cubrir toda la escena (no se ralentiza ni repite automáticamente), se recorta desde su inicio y se silencia. No cortar dentro de un segmento con este modo. Evitar omitir IDs entre clips.

## Campos de escena

| Campo | Comportamiento |
|---|---|
| `file` | PNG, JPG, JPEG, WEBP o MP4 existente; omitir para escena exclusivamente tipográfica. |
| `segments` | IDs consecutivos reales; obligatorio. |
| `size` | Solo PNG principal: 0.01–1, defecto 0.7. Limita ancho y alto respecto al lienzo, sin superar píxeles nativos al final del zoom. |
| `position` | Solo PNG principal: `left`, `center` (defecto), `right`. Centrado vertical, posiciones laterales limitadas al lienzo. |
| `zoom` | Imagen principal: 1–10, defecto 1.10; usar valores moderados. `1` desactiva. |
| `fade` | Imagen principal: segundos de entrada y salida, defecto mínimo entre 0.5 y mitad de duración. `0` desactiva; no superar mitad de duración. |
| `text` | Titular literal; Montserrat ExtraBold, carbón #252525 salvo estilo dark. |
| `style` | `impact` 100 px, `explain` 85 px (defecto), `dark` 100 px. Tamaño puede reducirse por longitud estimada. |
| `secondary` | Línea secundaria Montserrat SemiBold, hasta 52 px; requiere titular. |
| `accent` | Booleano, defecto false; barra #F2B544 de 300 × 8 px debajo de composición; requiere titular. |
| `text_fade` | Segundos de entrada, defecto 0.2, rango 0–10. `0` es corte. Sin fundido de salida de texto independiente. |
| `overlay` | Una sola capa visual opcional (objeto descrito abajo). |

PNG principal sobre fondo #FBF8F1; conservar transparencia real, recortar márgenes transparentes en Photopea cuando proceda. JPG/JPEG/WEBP siguen tratamiento de imagen de fondo (pueden ampliarse); MP4 se normaliza a lienzo sin zoom/fade de imagen. Preferir PNG principal para objetos y personajes de baja resolución. `dark` solo sin archivo principal: fondo #252525 y texto #F5EBD7; evitar overlay en ese preset editorial. Texto sin estilo explícito sobre recurso, sin secundaria ni acento: centrado abajo (margen 100 px). Con estilo explícito, secundaria o acento, texto centrado horizontalmente en la composición. Evitar solapamientos; verificar el render. Reducción de fuente aproximada, no ajuste exacto por métricas. Barra aparece por corte después del fundido. No hay parámetro de fondo arbitrario, tamaño tipográfico libre ni coordenadas de texto.

### Overlay

`overlay`: `file` obligatorio, `width` entero positivo (600 px por defecto), `x` y `y` enteros de esquina superior izquierda (1220, 400 por defecto), `chroma` booleano (false), `similarity` 0.01–1 (0.08), `blend` 0–1 (0.02). Capa sobre base y debajo del texto. Un video corto mantiene su último fotograma; el largo se limita a escena. No hay animaciones ni intervalos independientes. El overlay puede ampliarse (no tiene protección de resolución nativa). Para PNG transparente, no activar chroma. Para fondo crema, chroma opcional; probar similarity 0.025 y blend 0.01 si hace falta. Puede eliminar blancos internos; no garantizar resultado perfecto. Preferir transparencia real.

## Ejecución y revisión

```powershell
python autoedit.py
Invoke-Item .\renders\clip_002_preview.mp4
```

Dos salidas: `renders/clip_002.mp4` sin audio, y `renders/clip_002_preview.mp4` con el extracto correspondiente del maestro. Ambos comparten el video; se codifica cada escena una vez a 1920 × 1080, 30 FPS, H.264 CRF 18, y la previsualización añade AAC. Las escenas internas se concatenan sin recodificar, nunca se unen clips previos. El motor valida archivos, parámetros, duración y fotogramas. La salida existente (cualquiera de las dos) bloquea la ejecución: para corregir usar `clip_002_r02.mp4` y registrar la revisión aprobada, o retirar ambos archivos con autorización del usuario. El motor no guarda una línea de tiempo de clips ni un historial JSON automáticamente; registrar el estado de producción y, si procede, guardar una copia del JSON por clip.

Revisar previsualización con voz: sincronía, claridad, texto, fondo, encuadre, movimiento, cortes y duración. Solo continuar tras confirmación del usuario. Para CapCut usar exclusivamente los MP4 sin audio aprobados, ordenados según IDs, sobre la locución maestra original. Verificar que no falten intervalos. No generar un video acumulado. No se automatizan música, SFX ni montaje editable de CapCut. Si hace falta una capacidad no soportada, usar HyperFrames o CapCut según convenga, sin inventar campos JSON.
