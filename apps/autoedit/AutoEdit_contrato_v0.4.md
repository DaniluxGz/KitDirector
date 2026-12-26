# AutoEdit v0.4 — Contrato de montaje

Referencia para el director de producción. El motor local Python + FFmpeg interpreta instrucciones JSON; no necesita IA ni API durante el render. Este contrato describe la implementación v0.4, no funciones futuras.

## Entradas y salida

- `recursos/`: locución y recursos visuales disponibles (JPG, JPEG, PNG, WEBP, MP4).
- `renders/narracion.json`: transcripción local generada con `python transcribe.py` a partir de `recursos/voz.mp3`. Contiene `audio`, `language` y `segments` con `id`, `start`, `end`, `text`; tiempos en segundos.
- `montaje.json`: instrucciones en la raíz del proyecto.
- `renders/`: salida MP4. No se sobrescribe un archivo existente.
- Las rutas en el JSON son relativas a su carpeta correspondiente; no incluir prefijos `recursos/` o `renders/`, rutas absolutas ni rutas que salgan de esas carpetas.

## Modo recomendado: locución completa

Usar `full_narration: true` para una producción completa. Cada escena contiene una lista `segments` de IDs consecutivos. Entre todas las escenas se deben cubrir todos los IDs de la transcripción exactamente una vez y en orden. No incluir `duration` en este modo.

La primera escena empieza en cero; cada escena siguiente empieza en la marca de inicio de su primer segmento, ajustada a 30 FPS. La última termina en la duración real del audio redondeada hacia arriba al fotograma. Las pausas quedan cubiertas por la escena anterior. El nombre de audio de la transcripción debe coincidir con el de la locución; esto no verifica que los contenidos sean idénticos.

Ejemplo válido **solo** para una transcripción de cuatro segmentos y los recursos indicados, si el MP4 tiene duración suficiente:

```json
{
  "audio": "voz.mp3",
  "transcription": "narracion.json",
  "output": "video_final.mp4",
  "full_narration": true,
  "scenes": [
    {"file": "01.jpg", "segments": [1], "text": "EL NEGOCIO"},
    {"file": "02.mp4", "segments": [2, 3]},
    {"file": "03.jpg", "segments": [4], "overlay": {"file": "personaje.png", "width": 600, "x": 1220, "y": 400}}
  ]
}
```

## Campos de escena

| Campo | Tipo | Uso / valor predeterminado |
|---|---|---|
| `file` | texto | Obligatorio. Archivo visual base existente. |
| `segments` | lista de enteros | Obligatorio en modo completo. IDs reales, consecutivos. |
| `duration` | número | Alternativa manual en segundos, nunca junto con `segments`. |
| `fade` | número | Solo imágenes base. 0.5 s de entrada y salida como máximo, limitado a la mitad de la duración. `0` desactiva. |
| `zoom` | número | Solo imágenes base. 1.10 por defecto (100% a 110%); `1` desactiva acercamiento. Rango 1–10; usar valores moderados. |
| `text` | texto | Opcional. Texto fijo durante toda la escena, Arial Bold 72 px, #252525, centrado abajo, margen 100 px. |
| `overlay` | objeto | Opcional. Una capa visual encima de la base, debajo del texto. |

### Campos de `overlay`

| Campo | Tipo | Uso / valor predeterminado |
|---|---|---|
| `file` | texto | Obligatorio. JPG, JPEG, PNG, WEBP o MP4. |
| `width` | entero positivo | Ancho en píxeles; 600 por defecto. Altura proporcional. |
| `x`, `y` | enteros | Posición de la esquina superior izquierda; 1220, 400 por defecto. |
| `chroma` | booleano | `false` por defecto. Elimina color crema #FBF8F1 si se activa. |
| `similarity` | número | 0.08 por defecto en el código, rango 0.01–1. Para fondo crema probar explícitamente 0.025. |
| `blend` | número | 0.02 por defecto en el código, rango 0–1. Para fondo crema probar explícitamente 0.01. |

PNG con transparencia: no activar chroma. JPG/MP4 con fondo crema que no interfiere: no activar chroma. Chroma puede eliminar blancos internos (ojos, ropa); usar PNG transparente cuando la calidad lo requiera. Los valores 0.025/0.01 son experimentales, no garantizan resultado perfecto.

## Reglas de dirección

1. El guion original es la fuente narrativa; Whisper es una referencia temporal aproximada y puede transcribir mal cifras o nombres.
2. Usar solo IDs existentes y archivos confirmados. No inventar nombres, tiempos ni recursos disponibles. Si faltan recursos, solicitar su generación antes de presentar el JSON como listo para render.
3. Agrupar segmentos contiguos cuando corresponda. No obligar una escena por segmento ni agrupar tantos que el ritmo visual se vuelva lento. En v0.4 no se puede cortar dentro de un segmento en modo completo; declarar esta limitación si impide la dirección deseada.
4. Los MP4 base conservan su animación, se recortan al tiempo asignado y se silencian; deben tener duración suficiente. No se ralentizan, repiten ni extienden automáticamente. Una superposición MP4 más corta mantiene su último fotograma; una larga se limita a la escena.
5. Usar texto solo cuando aporta valor; no duplicar la locución como subtítulos. Las capas son de duración completa, posición fija y no admiten animaciones independientes.
6. Omitir parámetros predeterminados innecesarios. Entregar JSON válido sin comentarios, sin puntos suspensivos ni campos no admitidos. Mantener las instrucciones de generación de recursos separadas del JSON.
7. No escribir comandos FFmpeg, HTML ni código Python para cada video. Los Motion Graphics se generan aparte con su skill existente.

## Modo manual (pruebas y excepciones)

`full_narration` omitido o `false`: se admite `duration` en segundos por escena, o referencias `segments` que deben ser temporalmente contiguas (tolerancia de un fotograma). Si hay referencias, se requiere `transcription`. El montaje no puede ser más corto que la locución; si es más largo, se añade silencio. No usar este modo como sustituto automático de la cobertura completa.

## Render y revisión

Desde la raíz de AutoEdit:

```powershell
python transcribe.py
# After generating all resources and saving montaje.json:
python autoedit.py
Invoke-Item .\renders\video_final.mp4
```

No repetir la transcripción si ya corresponde al mismo audio; el script no sobrescribe sus salidas. Si se modifica el audio, generar una transcripción nueva y utilizarla. El motor valida rutas, existencia de recursos, parámetros, duración y número de fotogramas; renderiza cada escena una sola vez a 1920×1080, 30 FPS, H.264 CRF 18, y añade la locución AAC. Revisar visualmente el resultado, sincronización, cortes, contraste y conservación de detalles antes de publicar. No hay línea de tiempo editable convencional ni garantía de sincronización exacta por palabra.
