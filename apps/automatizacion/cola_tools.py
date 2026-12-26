"""Motion queue: one background process renders every scene, one after another."""
import json
import os
import re
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

from agy_quota import get_agy_quota
from motion_agent import HOME, LOGS, STATE, RESOURCES, MOTION_DIR, locked, stamp, save

QUEUE = STATE / "cola.json"
PROMPTS = HOME / "prompts"
NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0


@contextmanager
def queue_lock():
    # Held by the runner for its whole life, released by the system if it dies
    STATE.mkdir(parents=True, exist_ok=True)
    with (STATE / "cola.lock").open("a+b") as stream:
        stream.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def running():
    try:
        with queue_lock():
            return False
    except OSError:
        return True


def load():
    return json.loads(QUEUE.read_text(encoding="utf-8"))


def motion_busy():
    try:
        with locked():
            return False
    except RuntimeError:
        return True


def agent(item, create):
    command = [sys.executable, "-X", "utf8", str(HOME / "motion_agent.py"),
               item["nombre"], item["segundos"]]
    if create:
        PROMPTS.mkdir(exist_ok=True)
        prompt = PROMPTS / f"{item['nombre'][:-4]}_{stamp()}.txt"
        prompt.write_text(item["brief"], encoding="utf-8")
        command += ["--crear", str(prompt)]
    return subprocess.run(command, cwd=HOME, stdin=subprocess.DEVNULL, capture_output=True,
                          text=True, encoding="utf-8", errors="replace",
                          creationflags=NO_WINDOW)


def checkpoint_status(nombre):
    path = STATE / (nombre[:-4].replace("_", "-").lower() + ".json")
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("status")
    except (OSError, ValueError):
        return None


def run_queue():
    with queue_lock():
        queue = load()

        def mark(status):
            queue.update(status=status, updated=stamp())
            save(QUEUE, queue)

        mark("en_curso")
        failures = 0
        for item in queue["escenas"]:
            if item["status"] == "listo":
                continue
            while motion_busy():
                time.sleep(10)
            nombre = item["nombre"]
            create = not ((RESOURCES / nombre).exists() or (MOTION_DIR / "renders" / nombre).exists())
            if create:
                quota = get_agy_quota()
                if quota.get("status") != "available":
                    queue["cuota"] = quota
                    return mark("sin_cuota")
            item["status"] = "en_curso"
            mark("en_curso")
            result = agent(item, create)
            if result.returncode == 0:
                item.update(status="listo", message="")
                failures = 0
            elif checkpoint_status(nombre) == "quota_paused":
                item["status"] = "pendiente"
                return mark("sin_cuota")
            else:
                item.update(status="error", message=result.stderr.strip()[-600:])
                failures += 1
            mark("en_curso")
            # Two failures in a row point to a general problem: stop spending quota
            if failures == 2:
                return mark("detenida_por_errores")
        done = all(item["status"] == "listo" for item in queue["escenas"])
        mark("completa" if done else "terminada_con_errores")


def summary():
    queue = load()
    scenes = [{k: v for k, v in item.items() if k != "brief" and v} for item in queue["escenas"]]
    status = queue["status"]
    if status == "en_curso" and not running():
        status = "interrumpida"
    return {"status": status, "listas": sum(s["status"] == "listo" for s in scenes),
            "total": len(scenes), "cuota": queue.get("cuota"), "escenas": scenes}


def launch():
    LOGS.mkdir(exist_ok=True)
    flags = NO_WINDOW | (subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0)
    with (LOGS / f"cola_{stamp()}.log").open("wb") as out:
        subprocess.Popen([sys.executable, "-X", "utf8", str(HOME / "cola_tools.py")],
                         cwd=HOME, stdin=subprocess.DEVNULL, stdout=out,
                         stderr=subprocess.STDOUT, creationflags=flags)
    # Wait until the runner owns the queue
    for _ in range(50):
        if running() or load()["status"] != "pendiente":
            break
        time.sleep(0.1)


def create_queue(escenas: list[dict]) -> dict:
    """Generate and render several motion graphics in sequence. CONSUMES QUOTA.

    escenas: list of {"nombre": "S06_intro.mp4", "segundos": "5", "brief": "..."}.
    Runs in the background until all are done, quota runs out or two fail in a row.
    """
    try:
        if running():
            raise RuntimeError("Ya hay una cola activa. Consulta estado_cola_motion.")
        items, names = [], set()
        for scene in escenas:
            nombre = str(scene.get("nombre", ""))
            segundos = str(scene.get("segundos", ""))
            brief = str(scene.get("brief", "")).strip()
            if not re.fullmatch(r"[A-Za-z0-9]+(?:[-_][A-Za-z0-9]+)*\.mp4", nombre):
                raise ValueError(f"Nombre no válido: {nombre!r}")
            if not re.fullmatch(r"\d{1,5}(?:[.,]\d{1,6})?", segundos):
                raise ValueError(f"Duración no válida en {nombre}")
            if not brief or len(brief) > 16000 or re.search(r"sin renderizar|no renderices", brief, re.I):
                raise ValueError(f"Revisa el brief de {nombre}")
            slug = nombre[:-4].replace("_", "-").lower()
            if slug in names:
                raise ValueError(f"Escena repetida: {nombre}")
            names.add(slug)
            if (RESOURCES / nombre).exists():
                raise ValueError(f"{nombre} ya existe en recursos. Quítala de la lista.")
            items.append({"nombre": nombre, "segundos": segundos, "brief": brief,
                          "status": "pendiente"})
        if not items:
            raise ValueError("La lista está vacía.")
        save(QUEUE, {"status": "pendiente", "updated": stamp(), "escenas": items})
        launch()
        return summary()
    except Exception as exc:
        return {"status": "error", "message": str(exc)}


def queue_status() -> dict:
    """Check the motion queue. Never consumes quota."""
    try:
        if not QUEUE.exists():
            return {"status": "sin_cola"}
        # Wait a little so that following a queue needs fewer calls
        for _ in range(40):
            if not running():
                break
            time.sleep(1)
        return summary()
    except Exception as exc:
        return {"status": "error", "message": str(exc)}


def resume_queue() -> dict:
    """Continue the pending scenes, e.g. when quota is available again. CONSUMES QUOTA."""
    try:
        if running():
            raise RuntimeError("La cola ya está activa.")
        queue = load()
        for item in queue["escenas"]:
            if item["status"] == "en_curso":
                item["status"] = "pendiente"
        queue.pop("cuota", None)
        queue["status"] = "pendiente"
        save(QUEUE, queue)
        launch()
        return summary()
    except Exception as exc:
        return {"status": "error", "message": str(exc)}


def register(mcp):
    mcp.tool(name="crear_cola_motion")(create_queue)
    mcp.tool(name="estado_cola_motion")(queue_status)
    mcp.tool(name="reanudar_cola_motion")(resume_queue)


if __name__ == "__main__":
    run_queue()
