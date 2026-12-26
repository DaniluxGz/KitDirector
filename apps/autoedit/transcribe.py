
import json
import os
import re
import subprocess
from pathlib import Path

# Project configuration
BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent.parent
MODEL = BASE_DIR / "models/ggml-small.bin"
PROFILE_CANAL_PATH = ROOT_DIR / "perfil" / "canal.md"

_LANGUAGE_MAP = {
    "espanol": "es",
    "spanish": "es",
    "castellano": "es",
    "ingles": "en",
    "english": "en",
    "portugues": "pt",
    "portuguese": "pt",
    "frances": "fr",
    "french": "fr",
    "aleman": "de",
    "german": "de",
    "italiano": "it",
    "italian": "it",
}


def _detect_profile_language():
    """Read language from perfil/canal.md if configured, defaulting to auto."""
    if not PROFILE_CANAL_PATH.is_file():
        return "auto"
    try:
        text = PROFILE_CANAL_PATH.read_text(encoding="utf-8-sig")
    except OSError:
        return "auto"
    for line in text.splitlines():
        match = re.match(r"^\s*-\s*Idioma(?:\s+y\s+pa[ií]s)?\s*:\s*(.+)$", line, re.I)
        if not match:
            continue
        raw = match.group(1).strip().lower()
        if not raw:
            return "auto"
        normalized = (
            raw.replace("á", "a").replace("é", "e").replace("í", "i")
            .replace("ó", "o").replace("ú", "u").replace("ñ", "n")
        )
        first_token = re.split(r"[\s,;/()]+", normalized)[0]
        if first_token in _LANGUAGE_MAP:
            return _LANGUAGE_MAP[first_token]
        if re.fullmatch(r"[a-z]{2}", first_token):
            return first_token
    return "auto"


def parse_segment(line):
    """Read one Whisper line, even when the text has unescaped quotes."""
    try:
        return json.loads(line)
    except json.JSONDecodeError:
        match = re.fullmatch(
            r'\{"start":(\d+),"end":(\d+),"text":"(.*)"\}',
            line.strip()
        )
        if not match:
            raise
        start, end, text = match.groups()
        return {"start": int(start), "end": int(end), "text": text}


def transcribe_audio(source, output, language=None):
    source = Path(source).resolve()
    output = Path(output).resolve()
    selected_language = (language or _detect_profile_language()).strip().lower()
    if not re.fullmatch(r"(?:auto|[a-z]{2})", selected_language):
        raise ValueError(f"Unsupported language code: {selected_language!r}")

    # Validate required resources
    for resource in (source, MODEL):
        if not resource.is_file():
            raise FileNotFoundError(resource)

    output.parent.mkdir(parents=True, exist_ok=True)

    raw_output = output.with_suffix(".jsonl")

    if output.exists() or raw_output.exists():
        raise FileExistsError("Transcription already exists")

    # Build relative paths for FFmpeg filters
    model_path = os.path.relpath(MODEL, BASE_DIR).replace("\\", "/")
    raw_path = os.path.relpath(raw_output, BASE_DIR).replace("\\", "/")

    # Configure local speech recognition
    audio_filter = (
        f"whisper=model={model_path}"
        f":language={selected_language}"
        ":queue=30"
        ":use_gpu=false"
        f":destination={raw_path}"
        ":format=json"
    )

    command = [
        "ffmpeg",
        "-hide_banner",
        "-i", str(source),
        "-af", audio_filter,
        "-f", "null", "-"
    ]

    subprocess.run(
        command,
        cwd=BASE_DIR,
        check=True
    )

    # Convert JSON Lines into a standard JSON document
    segments = []

    for line in raw_output.read_text(
        encoding="utf-8"
    ).splitlines():

        if not line.strip():
            continue

        item = parse_segment(line)

        segments.append({
            "id": len(segments) + 1,
            "start": item["start"] / 1000,
            "end": item["end"] / 1000,
            "text": item["text"].strip()
        })

    if not segments:
        raise ValueError("No transcription segments found")

    # Save normalized transcription
    result = {
        "audio": source.name,
        "language": selected_language,
        "segments": segments
    }

    output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print(f"Segments: {len(segments)}")
    print(f"Transcription completed: {output}")

    return result


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Transcribe audio with local Whisper.")
    parser.add_argument("--proyecto", default=None, help="Project folder inside proyectos/")
    parser.add_argument("--audio", default="voz.mp3", help="Audio filename inside recursos/")
    parser.add_argument("--salida", default="narracion.json", help="Output JSON inside renders/")
    parser.add_argument("--idioma", default=None, help="Optional language code (e.g. es, en, auto)")
    cli_args = parser.parse_args()

    if cli_args.proyecto:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", cli_args.proyecto):
            raise ValueError("Invalid project name.")
        base = ROOT_DIR / "proyectos" / cli_args.proyecto
    else:
        base = BASE_DIR

    transcribe_audio(
        source=base / "recursos" / cli_args.audio,
        output=base / "renders" / cli_args.salida,
        language=cli_args.idioma,
    )
