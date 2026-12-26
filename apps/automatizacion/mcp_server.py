import json
import os
import re
import subprocess
import sys
from pathlib import Path

from mcp.server.fastmcp import FastMCP
from agy_quota import get_agy_quota
from motion_agent import HOME, LOGS, STATE, RESOURCES, MOTION_DIR, locked, stamp, save

# Initialize the MCP server
mcp = FastMCP("kitplugtoplay")

PROMPTS = HOME / "prompts"
# Processes started by this server session, keyed by scene slug
RUNNING = {}


@mcp.tool()
def consultar_cuota_agy() -> dict:
    """Check the available Antigravity quota."""
    try:
        return get_agy_quota()
    except Exception as exc:
        return {
            "status": "error",
            "message": str(exc)
        }


def scene_slug(nombre):
    # Same rule as motion_agent: a plain file name, never a path
    if not re.fullmatch(r"[A-Za-z0-9]+(?:[-_][A-Za-z0-9]+)*\.mp4", nombre):
        raise ValueError("Usa un nombre simple como S05_ketchup.mp4.")
    return nombre[:-4].replace("_", "-").lower()


def motion_busy():
    try:
        with locked():
            return False
    except RuntimeError:
        return True


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def tail(path, limit=1500):
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")[-limit:]
    except OSError:
        return ""


def agent_command(nombre, segundos):
    return [sys.executable, "-X", "utf8", str(HOME / "motion_agent.py"), nombre, str(segundos)]


@mcp.tool()
def crear_motion(nombre: str, segundos: str, brief: str) -> dict:
    """Generate and render a motion graphic with agy. CONSUMES QUOTA.

    Call only when the user asked for this scene. nombre: e.g. S06_intro.mp4.
    segundos: duration at 30 fps, e.g. "5". brief: what the scene must show.
    Returns immediately; follow progress with estado_motion.
    """
    try:
        slug = scene_slug(nombre)
        brief = brief.strip()
        if not re.fullmatch(r"\d{1,5}(?:[.,]\d{1,6})?", segundos):
            raise ValueError("Duración inválida.")
        if not brief or len(brief) > 16000 or re.search(r"sin renderizar|no renderices", brief, re.I):
            raise ValueError("El brief está vacío, es muy largo o prohíbe renderizar.")
        if motion_busy():
            raise RuntimeError("Ya hay un trabajo de Motion activo. Espera a que termine.")
        if (MOTION_DIR / "renders" / nombre).exists() or (RESOURCES / nombre).exists():
            raise ValueError("Ya existe ese MP4. Usa otro nombre.")
        previous = read_json(STATE / (slug + ".json")).get("status")
        if previous not in (None, "quota_paused"):
            raise RuntimeError(f"Hay un intento previo ({previous}). Revísalo o usa otro nombre.")

        PROMPTS.mkdir(exist_ok=True)
        LOGS.mkdir(exist_ok=True)
        run_id = stamp()
        prompt_file = PROMPTS / f"{slug}_{run_id}.txt"
        prompt_file.write_text(brief, encoding="utf-8")
        log = LOGS / f"mcp_{slug}_{run_id}.log"
        flags = 0
        if os.name == "nt":
            flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
        # stdin is closed so the job never touches the MCP channel
        with log.open("wb") as out:
            RUNNING[slug] = subprocess.Popen(
                agent_command(nombre, segundos) + ["--crear", str(prompt_file)],
                cwd=HOME, stdin=subprocess.DEVNULL, stdout=out,
                stderr=subprocess.STDOUT, creationflags=flags)
        save(STATE / (slug + ".mcp.json"),
             {"file": nombre, "seconds": segundos, "log": str(log), "started": run_id})
        return {"status": "iniciado", "scene": slug, "log": str(log)}
    except Exception as exc:
        return {"status": "error", "message": str(exc)}


@mcp.tool()
def estado_motion(nombre: str, segundos: str = "") -> dict:
    """Check a motion graphic. Never generates and never consumes quota.

    If a render exists but was not delivered, it validates and copies it.
    segundos is only needed for scenes not started with crear_motion.
    """
    try:
        slug = scene_slug(nombre)
        job = read_json(STATE / (slug + ".mcp.json"))
        process = RUNNING.get(slug)
        if process is not None and process.poll() is None:
            return {"status": "en_curso", "scene": slug, "started": job.get("started")}
        if motion_busy():
            return {"status": "ocupado", "message": "Hay un trabajo de Motion activo."}

        state = read_json(STATE / (slug + ".json"))
        report = {"scene": slug, "recorded_status": state.get("status"),
                  "log_tail": tail(job["log"]) if job.get("log") else ""}
        segundos = segundos or job.get("seconds", "")
        if not segundos and state.get("frames"):
            segundos = str(round(state["frames"] / 30, 6))
        has_file = (MOTION_DIR / "renders" / nombre).exists() or (RESOURCES / nombre).exists()
        if not has_file or not segundos:
            return {"status": "sin_render", **report}
        # Without --crear motion_agent only verifies and delivers
        result = subprocess.run(agent_command(nombre, segundos), cwd=HOME,
                                stdin=subprocess.DEVNULL, capture_output=True,
                                text=True, encoding="utf-8", errors="replace", timeout=600)
        if result.returncode:
            return {"status": "revisar", "message": result.stderr.strip()[-1500:], **report}
        return {"status": "listo", "scene": slug, "result": json.loads(result.stdout)}
    except Exception as exc:
        return {"status": "error", "message": str(exc)}


import autoedit_tools
autoedit_tools.register(mcp)
import cola_tools
cola_tools.register(mcp)

if __name__ == "__main__":
    mcp.run(transport="stdio")
