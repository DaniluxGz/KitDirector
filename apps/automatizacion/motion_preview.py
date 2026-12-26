import sys
import json
import subprocess
import threading

from pathlib import Path
from http.server import (
    SimpleHTTPRequestHandler,
    ThreadingHTTPServer
)

from motion_validator import validate_motion


# Define the preview interface
PLAYER_HTML = """
<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<title>KitDirector Motion Preview</title>

<style>
* {
    box-sizing: border-box;
}

body {
    margin: 0;
    background: #101114;
    color: white;
    font-family: Arial, sans-serif;
    display: flex;
    flex-direction: column;
    align-items: center;
}

h2 {
    font-size: 18px;
    font-weight: 500;
}

#screen {
    position: relative;
    width: min(95vw, 135vh, 1280px);
    aspect-ratio: 16/9;
    overflow: hidden;
    background: black;
    border-radius: 10px;
}

iframe {
    width: 1920px;
    height: 1080px;
    border: none;
    transform-origin: top left;
}

#controls {
    display: flex;
    align-items: center;
    gap: 12px;
    width: min(95vw, 135vh, 1280px);
    margin-top: 20px;
}

button {
    background: #303239;
    color: white;
    border: none;
    border-radius: 7px;
    padding: 12px 18px;
    cursor: pointer;
}

button:hover {
    background: #494c56;
}

button:disabled {
    opacity: 0.5;
}

input {
    flex: 1;
    min-width: 50px;
    accent-color: #f2b544;
}

#time {
    font-family: monospace;
    white-space: nowrap;
}

#status {
    margin: 15px;
    font-size: 14px;
    color: #a5abb8;
}
</style>
</head>

<body>

<h2>KitDirector Motion — SCENE_ID</h2>

<div id="screen">
    <iframe id="scene"></iframe>
</div>

<div id="controls">
    <button id="play" disabled>Reproducir</button>
    <button id="restart" disabled>Reiniciar</button>

    <input
        type="range"
        id="progress"
        min="0"
        max="1"
        step="0.01"
        value="0"
        disabled
    >

    <span id="time">0.00 / 0.00 s</span>
</div>

<div id="status">Cargando composición...</div>

<script>
const scene = document.getElementById("scene");
const screenBox = document.getElementById("screen");
const play = document.getElementById("play");
const restart = document.getElementById("restart");
const progress = document.getElementById("progress");
const time = document.getElementById("time");
const statusBox = document.getElementById("status");

let timeline;
let duration;

// Scale the original composition to the available space
function resizeScene() {
    const scale = screenBox.clientWidth / 1920;
    scene.style.transform = `scale(${scale})`;
}

// Update playback information
function updatePlayer() {
    if (!timeline) return;

    const current = timeline.time();

    progress.value = current;

    time.textContent =
        current.toFixed(2) + " / " +
        duration.toFixed(2) + " s";

    if (current >= duration) {
        timeline.pause();
        play.textContent = "Reproducir";
    }

    if (!timeline.paused()) {
        requestAnimationFrame(updatePlayer);
    }
}

// Connect the player to the GSAP timeline
scene.onload = async () => {
    try {
        const frame = scene.contentWindow;

        await frame.document.fonts.ready;

        timeline = frame.__timelines?.["SCENE_ID"];

        if (!timeline) {
            throw new Error("No se encontró la línea de tiempo");
        }

        duration = timeline.duration();

        progress.max = duration;

        play.disabled = false;
        restart.disabled = false;
        progress.disabled = false;

        timeline.pause(0);

        resizeScene();
        updatePlayer();

        statusBox.textContent =
            "Composición lista · 1920 × 1080";

    } catch (error) {
        statusBox.textContent = "Error: " + error.message;
        statusBox.style.color = "#ff7777";
    }
};

// Toggle playback
play.onclick = () => {
    if (timeline.paused()) {
        if (timeline.time() >= duration) {
            timeline.seek(0);
        }

        timeline.play();
        play.textContent = "Pausar";
        updatePlayer();

    } else {
        timeline.pause();
        play.textContent = "Reproducir";
        updatePlayer();
    }
};

// Restart the composition
restart.onclick = () => {
    timeline.pause(0);
    play.textContent = "Reproducir";
    updatePlayer();
};

// Seek to a specific timestamp
progress.oninput = () => {
    timeline.pause();
    timeline.seek(Number(progress.value));
    play.textContent = "Reproducir";
    updatePlayer();
};

window.addEventListener("resize", resizeScene);

scene.src = "/index.html";
</script>

</body>
</html>
"""


def open_firefox(url):
    """Open the preview using the running Firefox installation."""

    try:
        result = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                "Get-Process firefox -ErrorAction SilentlyContinue "
                "| Select-Object -First 1 -ExpandProperty Path"
            ],
            capture_output=True,
            text=True,
            timeout=10
        )

        firefox_path = result.stdout.strip()

        if firefox_path and Path(firefox_path).is_file():
            subprocess.Popen([firefox_path, "-new-tab", url])
            return True

    except (OSError, subprocess.TimeoutExpired):
        pass

    return False


def preview_motion(scene_id):
    """Validate and serve a Motion composition locally."""

    # Reuse the existing motion validator
    validation = validate_motion(scene_id)

    if validation["status"] != "valid":
        print(json.dumps(validation, indent=4))
        return

    scene_dir = validation["directory"]

    player = PLAYER_HTML.replace("SCENE_ID", scene_id)

    # Serve the player and local composition files
    class PreviewHandler(SimpleHTTPRequestHandler):

        def __init__(self, *args, **kwargs):
            super().__init__(
                *args,
                directory=scene_dir,
                **kwargs
            )

        def do_GET(self):
            if self.path == "/":
                content = player.encode("utf-8")

                self.send_response(200)
                self.send_header(
                    "Content-Type",
                    "text/html; charset=utf-8"
                )
                self.send_header(
                    "Content-Length",
                    str(len(content))
                )
                self.end_headers()
                self.wfile.write(content)
                return

            super().do_GET()

        def end_headers(self):
            self.send_header("Cache-Control", "no-store")
            super().end_headers()

        def log_message(self, format, *args):
            pass

    # Bind only to the local computer
    with ThreadingHTTPServer(
        ("127.0.0.1", 0),
        PreviewHandler
    ) as server:

        port = server.server_address[1]
        url = f"http://127.0.0.1:{port}/"

        thread = threading.Thread(
            target=server.serve_forever,
            daemon=True
        )
        thread.start()

        print(f"Composición validada: {scene_id}")
        print(f"Reproductor local: {url}")

        if not open_firefox(url):
            print("Abre manualmente la URL en Firefox.")

        try:
            input("\nPresiona ENTER para cerrar el servidor...")
        except KeyboardInterrupt:
            pass
        finally:
            server.shutdown()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Uso: python motion_preview.py ID")
        sys.exit(1)

    preview_motion(sys.argv[1])