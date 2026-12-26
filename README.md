<p align="center">
  <img src="docs/img/banner.png" alt="KitDirector: producción de video asistida por agentes de IA" width="100%">
</p>

<h1 align="center">KitDirector</h1>

<p align="center"><b>Tú diriges. Los agentes producen.</b><br>
Un kit para llevar tu idea desde la investigación hasta el video, con tu propio agente de IA.</p>

<p align="center">
  <img src="https://img.shields.io/badge/estado-beta-orange" alt="Estado: beta">
  <img src="https://img.shields.io/badge/Windows-10%20%7C%2011-blue" alt="Windows 10 y 11">
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/licencia-MIT-green" alt="Licencia MIT">
  <img src="https://img.shields.io/badge/costo-herramientas%20gratuitas-brightgreen" alt="Pensado para herramientas gratuitas">
</p>

## ¿Qué problema resuelve?

Producir un video obliga a saltar entre investigación, guion, edición y animación. KitDirector reúne ese proceso en una sola carpeta que tu agente sabe leer, adaptada a tu canal, tu voz y tu estilo.

## Cómo funciona

<p align="center">
  <img src="docs/img/flujo.png" alt="De la idea al video: investigar, escribir, dirigir y editar" width="100%">
</p>

| Etapa | Qué incluye |
|---|---|
| 🔎 **Investigar** | App de escritorio para analizar temas en YouTube |
| ✍️ **Escribir** | Skills de narrativa y guion, con validación automática |
| 🎬 **Dirigir** | Plan de escenas y revisión del texto para voz |
| ✨ **Animar** | Motion graphics con HyperFrames |
| 🎞️ **Editar** | Montaje con FFmpeg y transcripción local con Whisper |

## 💸 Sin suscripciones obligatorias

KitDirector está pensado para funcionar con herramientas y planes gratuitos:

- **Agente:** Antigravity CLI (`agy`) con su plan gratuito.
- **Edición y transcripción:** FFmpeg y Whisper, en tu propio equipo.
- **Investigación:** YouTube Data API, dentro de su cuota gratuita.

Los planes gratuitos tienen límites que pueden cambiar. El consumo de un video completo aún no se ha medido. Claude Code y otros servicios opcionales pueden ser de pago.

## Empieza en 3 pasos

1. Descarga o clona el repositorio:
   ```powershell
   git clone https://github.com/TU_USUARIO/KitDirector.git
   ```
2. Abre la carpeta con tu agente (o ejecuta `INICIAR.bat` si usas `agy`).
3. Escribe: **`Configura mi kit`**

El agente revisa tu equipo, te pide permiso para instalar lo que falte, crea tu perfil y te propone tu primer video.

## Arquitectura

```mermaid
flowchart LR
    U[Tú] --> A[Agente de IA]
    A --> I[AGENTS.md]
    I --> S[Skills editoriales]
    S --> R[Research]
    S --> M[Motion]
    S --> E[AutoEdit]
    P[(Tu perfil)] --> S
    R --> V[Tu proyecto]
    M --> V
    E --> V
```

- **Independiente del agente:** `AGENTS.md` es la fuente de instrucciones y la lógica vive en `scripts/`, `apps/` y `.agents/skills/`.
- **Personalizable:** la identidad de cada canal está separada del motor, en `perfil/`.
- **MCP opcional:** el instalador genera la configuración para cada agente.

## Compatibilidad

| Agente | Estado |
|---|---|
| Antigravity CLI (`agy`) | 🟡 Por probar |
| Claude Code | 🟡 Por probar |
| OpenAI Codex CLI | 🟡 Por probar |

## Requisitos

- Windows 10 u 11
- Un agente de IA con acceso a terminal (según el agente, puede requerir un plan de pago)
- Python 3.11+, Node.js LTS y npm
- FFmpeg y FFprobe (con filtro `whisper` para transcribir)
- HyperFrames CLI, solo para renderizar animaciones

## Estado del proyecto

KitDirector está en **beta**. Hay pruebas unitarias para parte de la lógica, pero la instalación en un equipo limpio y la producción de un video de principio a fin aún están pendientes.

- [x] Separación entre motor y perfil de usuario
- [x] Instrucciones comunes para varios agentes
- [ ] Prueba completa en un equipo limpio
- [ ] Video de demostración

## Estructura

```text
AGENTS.md          Instrucciones para el agente
.agents/skills/    Criterios editoriales por etapa
apps/              Research, AutoEdit, Motion y automatización
perfil/            Identidad de tu canal
proyectos/         Un espacio de trabajo por video
scripts/           Diagnóstico, instalación y arranque
tests/             Pruebas unitarias
```

## Seguridad y privacidad

No subas archivos `.env`, claves ni el contenido de `perfil/` o `proyectos/`. Para configurar tu clave de YouTube, lee la [guía](apps/research/CLAVE_YOUTUBE.md).

## Licencia

Código bajo licencia [MIT](LICENSE). Los componentes de terceros conservan sus propias licencias.
