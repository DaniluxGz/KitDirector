# Prompt de extracción para Gemini

Cuando el usuario pida un prompt para que otra IA extraiga de un video lo necesario, entregar este bloque tal cual. Indicar dos cosas de uso: pasar el video junto con su guion o transcripción (si la IA no accede al video, pegar el guion y escribir a mano vistas, fecha y duración), y procesar uno a cinco videos por vez, porque con más la tabla final se vuelve superficial. Si la salida se corta, pedir "continúa desde el minuto X" en vez de un resumen.

```text
Eres un analista de contenido de YouTube. Te paso un video (enlace o archivo) y, si existe, su guion o transcripción. Extrae TODO lo que sirva para tres etapas posteriores: (1) elegir y formular una idea nueva, (2) diseñar su narrativa y (3) escribir un guion propio. El video nuevo será animado, en español, con imágenes estáticas animadas con IA. Incluye lo propio del video: guion, estructura, gancho, voz y recursos.

REGLAS
1. Etiqueta cada dato: [OBS] visto o escuchado en el video, el guion o la página; [INF] deducido (explica por qué en pocas palabras). Si no lo puedes ver, escribe "no visible". No inventes cifras, fechas, nombres ni citas.
2. Vistas, fecha y duración: solo si aparecen en la página o en lo que te di. Anota la fecha de consulta. No infieras retención, CTR ni causas del rendimiento.
3. Si la transcripción o el guion tienen errores evidentes (nombres, cifras), señálalos sin corregirlos en silencio.
4. Separa lo que el video AFIRMA de lo que está comprobado. Toda cifra, dato médico, legal o financiero va a la lista de verificación.
5. Si hay patrocinio o publicidad, marca dónde está y cuánto dura, y no lo cuentes como parte del tema.
6. Cuando cites, usa el texto literal con marca de tiempo y entre comillas. Todo lo demás va en tus palabras.

DEVUELVE ESTE FORMATO (un bloque por video):

A. FICHA
- Título | Canal | Enlace | Vistas | Fecha de publicación | Fecha de consulta | Duración | Idioma
- Hasta 3 videos más del mismo canal con vistas y fecha, para comparar tamaño de canal y antigüedad
- Miniatura: descripción breve de lo que muestra y del texto que lleva

B. TEMA
- Tema general (una frase) | Sector más cercano: IA, trabajo y dinero / Mente y cuerpo con ciencia / Herramientas y sistemas
- Pregunta central que responde | Problema que el espectador reconoce, en sus palabras | Público al que parece dirigido

C. ENFOQUE
- Ángulo | Promesa de valor (comprender / resolver / decidir / descubrir / aprender un procedimiento / cuestionar una creencia / interpretar) | Minuto en que empieza a cumplirse
- Si el título anuncia una lista (por ejemplo "5 trabajos"), enuméralas todas con el minuto en que aparece cada una
- Mecanismos de interés presentes: problema cotidiano, mecanismo oculto, identificación, dato sorprendente, miedo, ventaja, novedad, autoridad, contradicción, conflicto, humor
- Tratamiento general: explicación / comparación / historia / mito vs realidad / problema y solución / demostración / análisis de caso / dilema

D. GUION COMPLETO
- Pega aquí, dentro de tu respuesta, la transcripción íntegra con marcas de tiempo cada 30 a 60 segundos. No escribas que "está en el contexto". Si el guion que te pasé es mejor que la transcripción, úsalo y avisa. Si no puedes obtenerla completa, dime qué tramos faltan en vez de resumir.

E. ESTRUCTURA Y NARRATIVA
- Segmentos con minuto de inicio, función de cada uno (gancho, contexto, explicación, ejemplo, giro, paso práctico, cierre, llamada a la acción) y duración
- Gancho: texto de los primeros 30 segundos, qué técnica usa (pregunta, dato, caso, contradicción, promesa) y qué dejó abierto
- Cierre: cómo termina y qué pide al espectador
- Cada cuánto cambia de idea, ejemplo o escena y qué recursos de retención usa (preguntas, cliffhangers, repeticiones, resúmenes, cambios de ritmo)
- Frases puente entre segmentos (literales, con minuto)

F. VOZ Y ESTILO
- Persona gramatical, tono, humor, ritmo de frases, vocabulario recurrente, muletillas, uso de segunda persona y preguntas retóricas (conteo aproximado)
- Cómo explica lo difícil: analogías y ejemplos usados, y cuáles se pueden mostrar con imágenes estáticas animadas y cuáles dependen de pantalla, demostración o rostro
- Persona o método referente citado y si el video da forma de verificarlo

G. DISEÑO VISUAL Y SONORO
- Estilo gráfico, tipo de imágenes, texto en pantalla, cambios de plano o escena por minuto, música y efectos, y qué se vería animado con IA a partir de imágenes estáticas

H. VERIFICACIÓN
- Lista de afirmaciones y cifras que requieren fuente (una por línea)
- Respaldo que da el video: ninguno / mencionado sin enlace / fuente identificable
- Riesgo si el dato es falso (bajo, medio, alto) y vigencia (hasta cuándo sigue siendo cierto)

I. APORTE PROPIO POSIBLE
- Hasta 3 preguntas, casos, mecanismos o consecuencias que este video no cubre y un video nuevo sobre el mismo tema sí podría ofrecer, cada una en una frase
- Qué conviene no copiar (título, frases distintivas, secuencia de ejemplos)

J. LIMITACIONES
- Datos que faltaron o quedaron en "no visible", dudas sobre la transcripción o la fuente

Si te paso varios videos, repite el bloque por cada uno y al final agrega una tabla comparativa: canal, vistas, fecha, duración, promesa, ángulo, tipo de gancho, voz y aporte posible. No ordenes por calidad ni predigas rendimiento.
```
