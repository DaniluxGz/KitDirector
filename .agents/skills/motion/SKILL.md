---
name: motion
description: Create and edit MotionGraphics Dark Glass animations, HyperFrames, local logos, loading bars, counters and charts.
---

## Perfil del canal

Antes de empezar lee `perfil/canal.md`, `perfil/voz.md`, `perfil/identidad.md` y `perfil/estilo.json`.
El perfil manda sobre cualquier nicho, idioma, trato, paleta, fuente, estilo o formato que esta skill mencione.
Si el canal no usa personaje, omite todo lo relativo al personaje.
Run from apps/motion. Take natural-language requests directly. No directory scans, generator reads, automated checks, previews, or render unless needed for a reported failure or requested. Reply in one Spanish line with path and status. Never overwrite another scene. Use a fresh lowercase slug.
- 1–3 local logos: node motion/logos.cjs ID 6 marca-a marca-b marca-c (seconds, lowercase PNG stems). Looks in Logos-PNG/logos then motion/assets/logos.
- Loading bar: node motion/progress.cjs ID 6 87 1.4 2.2 0.65 (seconds, stall %, arrival second, pause length, final hold). Last three optional together.
- Custom: node motion/new.cjs ID 8 marca-a marca-b (seconds and optional PNG stems). Read motion/API.md only for custom scenes, write componentes/ID/scene.js with the requested choreography. Use custom HTML/CSS/GSAP where useful. Preserve factual data. No invented labels.
- Explicit demo only: node motion/new.cjs ID 8 --demo
- Edit only requested parts of existing scenes. Preserve audio, visual identity, timing and unrelated files. Default 1920×1080, 30 fps, seekable paused window.__timelines. Keep proyecto and renders untouched unless requested.
