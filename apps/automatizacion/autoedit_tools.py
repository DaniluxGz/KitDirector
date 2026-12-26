"""MCP tools that run the existing AutoEdit scripts without modifying them."""
import json
import os
import re
import subprocess
import sys

from motion_agent import HOME, LOGS, stamp

AUTOEDIT = HOME.parent / "autoedit"
PROJECTS_DIR = HOME.parent.parent / "proyectos"
WAIT_SECONDS = 40
# The single AutoEdit job of this server session
JOB = {}


def project_root(proyecto=""):
    if not proyecto:
        return AUTOEDIT
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", proyecto):
        raise ValueError("Nombre de proyecto inválido. Usa letras, números, '-' o '_'.")
    return PROJECTS_DIR / proyecto


def inside(base_dir, folder, name):
    # Plain file names only, inside the given folder
    if not name or os.path.basename(name) != name or name in (".", ".."):
        raise ValueError(f"Usa solo el nombre del archivo: {name!r}")
    return base_dir / folder / name


def report():
    code = JOB["process"].poll()
    log = JOB["log"].read_text(encoding="utf-8", errors="replace")[-3000:]
    base = {"tarea": JOB["task"], "log": str(JOB["log"]), "log_tail": log}
    if code is None:
        return {"status": "en_curso", **base}
    missing = [str(p) for p in JOB["outputs"] if not p.is_file()]
    if code or missing:
        return {"status": "error", "returncode": code, "faltan": missing, **base}
    return {"status": "listo", "archivos": [str(p) for p in JOB["outputs"]], **base}


def start(task, arguments, outputs):
    if JOB and JOB["process"].poll() is None:
        raise RuntimeError("AutoEdit ya está trabajando. Consulta estado_autoedit.")
    LOGS.mkdir(exist_ok=True)
    log = LOGS / f"autoedit_{stamp()}.log"
    # stdin is closed so ffmpeg never reads the MCP channel
    with log.open("wb") as out:
        process = subprocess.Popen(
            [sys.executable, "-u", "-X", "utf8", *arguments], cwd=AUTOEDIT,
            stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
    JOB.update(process=process, log=log, task=task, outputs=outputs)
    try:
        process.wait(timeout=WAIT_SECONDS)
    except subprocess.TimeoutExpired:
        pass
    return report()


def render_clip(proyecto: str = "") -> dict:
    """Run autoedit.py with montaje.json (in proyectos/<proyecto>/ or apps/autoedit/)."""
    try:
        base = project_root(proyecto)
        config = json.loads((base / "montaje.json").read_text(encoding="utf-8-sig"))
        if config.get("mode") != "clip":
            raise ValueError('montaje.json debe usar "mode": "clip".')
        output = inside(base, "renders", config["output"])
        preview = output.with_name(output.stem + "_preview.mp4")
        for path in (output, preview):
            if path.exists():
                raise ValueError(f"Ya existe {path.name}. Usa otro nombre de salida.")
        args = ["autoedit.py"] + (["--proyecto", proyecto] if proyecto else [])
        return start("render " + output.name, args, [output, preview])
    except Exception as exc:
        return {"status": "error", "message": str(exc)}


def transcribe(audio: str, salida: str = "narracion.json", proyecto: str = "") -> dict:
    """Transcribe an audio in recursos/ to renders/ with local Whisper."""
    try:
        base = project_root(proyecto)
        source = inside(base, "recursos", audio)
        output = inside(base, "renders", salida)
        if not source.is_file():
            raise FileNotFoundError(f"No existe recursos/{audio}")
        if output.suffix != ".json" or output.exists():
            raise ValueError("La salida debe ser un .json que todavía no exista.")
        code = ("import sys; sys.path.insert(0, '.'); "
                "from transcribe import transcribe_audio; "
                "transcribe_audio(sys.argv[1], sys.argv[2])")
        return start("transcripción " + audio,
                     ["-c", code, str(source), str(output)], [output])
    except Exception as exc:
        return {"status": "error", "message": str(exc)}


def estado() -> dict:
    """Check the last AutoEdit render or transcription."""
    if not JOB:
        return {"status": "sin_trabajo"}
    return report()


def register(mcp):
    mcp.tool(name="ejecutar_autoedit")(render_clip)
    mcp.tool(name="transcribir_narracion")(transcribe)
    mcp.tool(name="estado_autoedit")(estado)
