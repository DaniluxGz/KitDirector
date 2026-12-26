"""Run one Antigravity request and preserve the result for motion_agent."""
import json
import subprocess
import time
from pathlib import Path

from agy_quota import get_agy_quota

MOTION_DIR = Path(__file__).resolve().parent.parent / "motion"
DEFAULT_TIMEOUT_SECONDS = 3600


def execute_agy(prompt, conversation_id=None, dry_run=True, *, timeout_seconds=DEFAULT_TIMEOUT_SECONDS):
    """Check quota, then run at most one request without automatic retries."""
    meta = {"conversation_id": conversation_id, "timeout_seconds": timeout_seconds}
    if type(timeout_seconds) is not int or timeout_seconds <= 0:
        return {"status": "error", "message": "Tiempo de espera inválido."}
    if not MOTION_DIR.is_dir():
        return {**meta, "status": "error", "message": f"No se encontró {MOTION_DIR}"}
    if not isinstance(prompt, str) or not prompt.strip():
        return {**meta, "status": "error", "message": "Falta el prompt."}

    quota = get_agy_quota()
    if quota.get("status") != "available":
        return {**meta, "status": "paused", "quota": quota}
    if dry_run:
        return {**meta, "status": "ready", "working_directory": str(MOTION_DIR),
                "remaining_percent": quota["remaining_percent"], "prompt": prompt,
                "dry_run": True}

    command = ["agy", "--print", prompt, "--output-format", "json"]
    if conversation_id:
        command.extend(["--conversation", conversation_id])

    # Time the CLI separately from quota checks and the agent's own clock.
    start = time.monotonic()

    def finish(status, **fields):
        return {**meta, "status": status, "elapsed_seconds": round(time.monotonic() - start, 3),
                **fields}

    try:
        result = subprocess.run(command, cwd=MOTION_DIR, capture_output=True,
                                text=True, encoding="utf-8", errors="replace",
                                timeout=timeout_seconds)
    except subprocess.TimeoutExpired:
        return finish("timeout", message="Tiempo agotado. Comprueba el render antes de reintentar.")
    except KeyboardInterrupt:
        return finish("interrupted", message="Interrumpido. Comprueba el render antes de reintentar.")
    except OSError as exc:
        return finish("error", message=str(exc))

    # Keep structured diagnostics even when the CLI exits with an error.
    try:
        data = json.loads(result.stdout)
        if not isinstance(data, dict):
            raise ValueError("Expected a JSON object")
    except ValueError:
        return finish("error", message=result.stderr.strip() or "Respuesta JSON inválida.",
                      raw=result.stdout, returncode=result.returncode)

    meta["conversation_id"] = data.get("conversation_id") or conversation_id
    status = "error" if result.returncode else data.get("status", "unknown")
    report = finish(status, response=data.get("response"), usage=data.get("usage", {}),
                    duration_seconds=data.get("duration_seconds"), returncode=result.returncode)
    if status != "SUCCESS":
        report["message"] = (result.stderr.strip() or data.get("message")
                             or data.get("error") or data.get("response") or "Revisar sesión.")
    return report


if __name__ == "__main__":
    print(json.dumps(execute_agy("KIT_TEST"), indent=4, ensure_ascii=False))
