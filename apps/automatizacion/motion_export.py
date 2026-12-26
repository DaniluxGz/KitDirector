"""Validate and copy a Motion render into AutoEdit without overwriting assets."""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from datetime import datetime
from fractions import Fraction
from pathlib import Path

from agy_executor import MOTION_DIR


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify(path, frames):
    # Decode and count frames rather than trusting container metadata alone.
    result = subprocess.run([
        "ffprobe", "-v", "error", "-threads", "1", "-count_frames",
        "-show_streams", "-show_format", "-of", "json", str(path)
    ], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    if result.returncode or result.stderr.strip():
        raise ValueError(result.stderr.strip() or "FFprobe no pudo leer el video.")
    data = json.loads(result.stdout)
    streams = data["streams"]
    if len(streams) != 1 or streams[0]["codec_type"] != "video":
        raise ValueError("Se requiere una sola pista de video, sin audio.")
    v = streams[0]
    info = data["format"]
    if "mp4" not in info["format_name"].split(","):
        raise ValueError("Contenedor incompatible.")
    if (v["codec_name"], v["width"], v["height"]) != ("h264", 1920, 1080):
        raise ValueError("Se esperaba H.264 de 1920x1080.")
    if Fraction(v["avg_frame_rate"]) != 30 or Fraction(v["r_frame_rate"]) != 30:
        raise ValueError("Se esperaban 30 fps.")
    actual = int(v["nb_read_frames"])
    if actual != frames:
        raise ValueError(f"Se leyeron {actual} fotogramas. Se esperaban {frames}.")
    for track in (v, info):
        if abs(Fraction(track["duration"]) * 30 - frames) > Fraction(1, 2):
            raise ValueError("La duración difiere en más de medio fotograma.")


def export_motion(filename, frames):
    if not re.fullmatch(r"[A-Za-z0-9_-]+[.]mp4", filename) or frames <= 0:
        raise ValueError("Indica un nombre MP4 simple y una cantidad positiva de fotogramas.")
    source = MOTION_DIR / "renders" / filename
    target = MOTION_DIR.parent / "autoedit" / "recursos" / filename
    if not source.is_file() or not target.parent.is_dir():
        raise ValueError(f"Comprueba el origen {source} y la carpeta {target.parent}.")
    logs = Path(__file__).resolve().parent / "logs"
    logs.mkdir(exist_ok=True)
    # Stage the copy in the destination directory before publishing it.
    with tempfile.NamedTemporaryFile(dir=target.parent, suffix=".mp4", delete=False) as out:
        temp = Path(out.name)
    try:
        shutil.copyfile(source, temp)
        verify(temp, frames)
        fingerprint = digest(temp)
        if fingerprint != digest(source):
            raise ValueError("El original cambió o la copia difiere.")
        try:
            # Windows rename refuses to replace an existing destination.
            if os.name == "nt":
                temp.rename(target)
            else:
                os.link(temp, target)
            status = "copied"
        except FileExistsError:
            if digest(target) != fingerprint:
                raise ValueError("Ya existe otro archivo con ese nombre. Se conservó intacto.")
            status = "already_present"
    finally:
        temp.unlink(missing_ok=True)

    report = dict(status=status, destination=str(target), frames=frames,
                  fps=30, seconds=frames/30, sha256=fingerprint)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    with (logs / f"export_{source.stem}_{stamp}.json").open("x", encoding="utf-8") as log:
        json.dump(report, log, indent=2)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("filename")
    parser.add_argument("frames", type=int)
    args = parser.parse_args()
    try:
        print(json.dumps(export_motion(args.filename, args.frames), indent=2))
    except (OSError, ValueError, KeyError, ZeroDivisionError, subprocess.TimeoutExpired) as exc:
        parser.exit(1, f"Error: {exc}\n")
