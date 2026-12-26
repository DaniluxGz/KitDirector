import json
import math
import re
import subprocess
from pathlib import Path

from timeline import load_segments, resolve_timeline, resolve_full_timeline, resolve_clip_timeline

# Project configuration
BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent.parent
RESOURCES_DIR = BASE_DIR / "recursos"
RENDERS_DIR = BASE_DIR / "renders"
PROFILE_STYLE_PATH = ROOT_DIR / "perfil" / "estilo.json"


def resolve_project_dirs(project=None):
    """Return (recursos_dir, renders_dir, montaje_path) for a project or default."""
    if not project:
        return BASE_DIR / "recursos", BASE_DIR / "renders", BASE_DIR / "montaje.json"
    if not isinstance(project, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", project):
        raise ValueError("Invalid project name. Use letters, numbers, '-' or '_'.")
    proj_dir = ROOT_DIR / "proyectos" / project
    return proj_dir / "recursos", proj_dir / "renders", proj_dir / "montaje.json"


def _hex_to_ffmpeg(value, default):
    """Convert #RRGGBB or 0xRRGGBB to FFmpeg 0xRRGGBB color format."""
    if isinstance(value, str):
        cleaned = value.strip()
        if re.fullmatch(r"#[0-9A-Fa-f]{6}", cleaned):
            return "0x" + cleaned[1:].upper()
        if re.fullmatch(r"0x[0-9A-Fa-f]{6}", cleaned):
            return cleaned
    return default


def _load_profile_colors():
    """Load background, accent, and text colors from perfil/estilo.json when present."""
    defaults = {
        "fondo": "0xFBF8F1",
        "acento": "0xF2B544",
        "texto": "0x252525",
    }
    if not PROFILE_STYLE_PATH.is_file():
        return defaults
    try:
        data = json.loads(PROFILE_STYLE_PATH.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return defaults
    if not isinstance(data, dict):
        return defaults
    return {
        key: _hex_to_ffmpeg(data.get(key), fallback)
        for key, fallback in defaults.items()
    }


_COLORS = _load_profile_colors()
BACKGROUND = _COLORS["fondo"]
FPS = 30
WIDTH = 1920
HEIGHT = 1080
FONT_DIR = BASE_DIR / "fonts/Montserrat/static"
FONT_PATH = FONT_DIR / "Montserrat-ExtraBold.ttf"
SECONDARY_FONT = FONT_DIR / "Montserrat-SemiBold.ttf"
TEXT_STYLES = {"impact": 100, "explain": 85, "dark": 100}
ACCENT_COLOR = _COLORS["acento"]
TEXT_COLOR = _COLORS["texto"]
TEXT_SIZE = 72
TEXT_MARGIN = 100


def concatenate_clips(clips, output):
    import tempfile

    clips = [Path(clip).resolve() for clip in clips]
    output = Path(output).resolve()

    # Validate input files
    if not clips:
        raise ValueError("No clips provided")

    for clip in clips:
        if not clip.is_file():
            raise FileNotFoundError(clip)

    output.parent.mkdir(parents=True, exist_ok=True)

    # Create a temporary FFmpeg concat manifest
    with tempfile.TemporaryDirectory() as temp_dir:
        manifest = Path(temp_dir) / "clips.txt"

        entries = []

        for clip in clips:
            path = clip.as_posix().replace("'", "'\\''")
            entries.append(f"file '{path}'")

        manifest.write_text(
            "\n".join(entries),
            encoding="utf-8"
        )

        # Join normalized clips without re-encoding
        command = [
            "ffmpeg",
            "-hide_banner",
            "-loglevel", "error",
            "-stats",
            "-n",
            "-f", "concat",
            "-safe", "0",
            "-i", str(manifest),
            "-c", "copy",
            "-movflags", "+faststart",
            str(output)
        ]

        subprocess.run(command, check=True)

    print(f"Montage completed: {output}")


def add_audio(video, audio, output, interval=None):
    video = Path(video)
    audio = Path(audio)
    output = Path(output)

    # Validate input files
    for source in (video, audio):
        if not source.is_file():
            raise FileNotFoundError(source)

    output.parent.mkdir(parents=True, exist_ok=True)

    # Combine video and narration without video re-encoding
    command = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel", "error",
        "-stats",
        "-n",
        "-i", str(video),
        "-i", str(audio),
        "-map", "0:v:0",
        "-map", "1:a:0",
        "-c:v", "copy",
        "-c:a", "aac",
        "-b:a", "192k",
    ]
    if interval is None:
        command.extend(["-af", "apad", "-shortest"])
    else:
        # Trim decoded narration on the global frame grid, then reset its timestamps.
        start_frame, end_frame = interval
        start = start_frame / FPS
        duration = (end_frame - start_frame) / FPS
        command.extend([
            "-af", f"atrim=start={start:.9f},asetpts=PTS-STARTPTS,apad,atrim=duration={duration:.9f}",
        ])
    command.extend(["-movflags", "+faststart", str(output)])

    subprocess.run(command, check=True)
    print(f"Video with audio completed: {output}")


def get_duration(source):
    source = Path(source)

    # Validate input file
    if not source.is_file():
        raise FileNotFoundError(source)

    # Read media duration in seconds
    command = [
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(source)
    ]

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        check=True
    )

    duration = float(result.stdout.strip())

    return duration


def get_video_frames(source):
    # Read the MP4 frame count without decoding when metadata is available.
    command = [
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=nb_frames",
        "-of", "default=noprint_wrappers=1:nokey=1", str(source)
    ]
    result = subprocess.run(command, capture_output=True, text=True, check=True)
    value = result.stdout.strip()

    # Fall back to decoding only when the container has no frame count.
    if not value.isdecimal():
        command = [
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-count_frames", "-show_entries", "stream=nb_read_frames",
            "-of", "default=noprint_wrappers=1:nokey=1", str(source)
        ]
        result = subprocess.run(command, capture_output=True, text=True, check=True)
        value = result.stdout.strip()

    if not value.isdecimal() or int(value) < 1:
        raise ValueError(f"Cannot determine video frame count: {source}")
    return int(value)


def validate_video_frames(source, expected, label):
    # Reject unexpected frame counts before publishing the final output.
    actual = get_video_frames(source)
    if actual != expected:
        raise ValueError(f"{label}: expected {expected} frames, got {actual}")
    print(f"{label}: {actual}/{expected} frames OK", flush=True)


def validate_timeline(audio, scenes, interval=None):
    # Calculate timeline and narration duration
    total_frames = sum(
        round(scene["duration"] * FPS)
        for scene in scenes
    )

    timeline_duration = total_frames / FPS
    audio_duration = get_duration(audio)
    tolerance = 1 / FPS

    print("\n--- Timeline validation ---")
    print(f"Audio:    {audio_duration:.3f} s")
    print(f"Timeline: {timeline_duration:.3f} s")

    # Prevent narration truncation
    if interval is not None:
        start_frame, end_frame = interval
        if not 0 <= start_frame < end_frame <= math.ceil(audio_duration * FPS):
            raise ValueError("Clip interval exceeds narration")
        if total_frames != end_frame - start_frame:
            raise ValueError("Clip frame duration mismatch")
    elif audio_duration > timeline_duration:
        raise ValueError(
            f"Timeline is shorter than narration "
            f"by {audio_duration - timeline_duration:.3f} s"
        )

    # Validate video scene durations
    for index, scene in enumerate(scenes):
        source = project_path(RESOURCES_DIR, scene["file"]) if "file" in scene else None

        if source is not None and source.suffix.lower() == ".mp4":
            available = get_duration(source)
            required = round(scene["duration"] * FPS) / FPS

            if available + tolerance < required:
                raise ValueError(
                    f"Scene {index + 1}: {source.name} "
                    f"requires {required:.3f} s, "
                    f"but only {available:.3f} s are available"
                )

    print("Timeline validation passed.\n")


def render_scene(scene, output):
    import tempfile

    source = project_path(RESOURCES_DIR, scene["file"]) if "file" in scene else None
    output = Path(output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    frames = round(scene["duration"] * FPS)
    duration = frames / FPS

    # Prepare the base layer at the project resolution and frame rate.
    native_png = source is not None and source.suffix.lower() == ".png"
    if native_png:
        # Reserve room for the entire zoom without exceeding native pixels.
        size = scene.get("size", 0.7)
        zoom = scene.get("zoom", 1.10)
        fade = scene.get("fade", min(0.5, duration / 2))
        factor = f"min(1,min({WIDTH}*{size}/iw,{HEIGHT}*{size}/ih))"
        progress = f"(1+({zoom}-1)*n/{max(frames-1, 1)})/{zoom}"
        ratio = f"({factor})*({progress})"
        layer = [
            "format=rgba",
            f"scale=w='max(1,floor(iw*{ratio}))':h='max(1,floor(ih*{ratio}))':eval=frame:flags=lanczos",
            "format=rgba",
        ]
        if fade > 0:
            layer.extend([
                f"fade=t=in:st=0:d={fade}:alpha=1",
                f"fade=t=out:st={max(0, duration-fade)}:d={fade}:alpha=1",
            ])
        x = {"left": "(W/2-w)/2", "center": "(W-w)/2", "right": "W/2+(W/2-w)/2"}[scene.get("position", "center")]
        # Keep large assets inside the canvas even in side positions.
        x = f"max(0,min(W-w,{x}))"
        graph = [
            f"color=c={BACKGROUND}:s={WIDTH}x{HEIGHT}:r={FPS}:d={duration}[canvas]",
            f"[0:v:0]{','.join(layer)}[png]",
            f"[canvas][png]overlay=x='{x}':y='(H-h)/2':eval=frame:shortest=1,setsar=1,format=yuv420p[base]",
        ]
    elif source is None:
        base_filters = []
    elif source.suffix.lower() == ".mp4":
        base_filters = [
            f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=decrease",
            f"pad={WIDTH}:{HEIGHT}:(ow-iw)/2:(oh-ih)/2:color={BACKGROUND}",
            f"fps={FPS}",
        ]
    else:
        fade = scene.get("fade", min(0.5, scene["duration"] / 2))
        zoom_step = scene.get("zoom", 1.10) - 1
        base_filters = [
            "scale=3840:2160:force_original_aspect_ratio=decrease",
            f"pad=3840:2160:(ow-iw)/2:(oh-ih)/2:color={BACKGROUND}",
            (
                f"zoompan=z='1+{zoom_step}*on/{max(frames - 1, 1)}'"
                ":x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2'"
                f":d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS}"
            ),
        ]
        if fade > 0:
            base_filters.extend([
                f"fade=t=in:st=0:d={fade}:color={BACKGROUND}",
                f"fade=t=out:st={max(0, duration-fade)}:d={fade}:color={BACKGROUND}",
            ])

    # Normalize legacy full-frame sources; PNGs already have a native canvas.
    if not native_png:
        base_filters.extend([
            f"trim=end_frame={frames}", "setpts=PTS-STARTPTS",
            "setsar=1", "format=yuv420p",
        ])
        graph = [f"[0:v:0]{','.join(base_filters)}[base]"]
    current = "base"
    command = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-stats", "-n",
    ]
    if native_png:
        command.extend(["-loop", "1", "-framerate", str(FPS)])
    if source is None:
        color = "0x252525" if scene.get("style") == "dark" else BACKGROUND
        command.extend(["-f", "lavfi", "-i",
                        f"color=c={color}:s={WIDTH}x{HEIGHT}:r={FPS}:d={duration}"])
    else:
        command.extend(["-i", str(source)])

    # Composite the optional asset without encoding an intermediate clip.
    if scene.get("overlay"):
        overlay = scene["overlay"]
        asset = project_path(RESOURCES_DIR, overlay["file"])
        command.extend(["-i", str(asset)])
        layer = [f"scale={overlay.get('width', 600)}:-2", "setpts=PTS-STARTPTS"]
        if overlay.get("chroma", False):
            layer.extend([
                "format=rgba",
                f"colorkey={BACKGROUND}:{overlay.get('similarity', 0.08)}:"
                f"{overlay.get('blend', 0.02)}",
            ])
        graph.append(f"[1:v:0]{','.join(layer)}[asset]")
        graph.append(
            f"[{current}][asset]overlay=x={overlay.get('x', 1220)}:"
            f"y={overlay.get('y', 400)}:eof_action=repeat:repeatlast=1[composed]"
        )
        current = "composed"

    # Keep literal text in a temporary UTF-8 file, outside the filter expression.
    with tempfile.TemporaryDirectory() as work_dir:
        if scene.get("text"):
            # Copy the local fonts to simple relative paths for filter portability.
            import shutil
            work = Path(work_dir)
            shutil.copyfile(FONT_PATH, work / "title.ttf")
            (work / "text.txt").write_text(scene["text"], encoding="utf-8")
            style = scene.get("style", "explain")
            secondary = scene.get("secondary", "")
            accent = scene.get("accent", False)
            color = "0xF5EBD7" if style == "dark" else TEXT_COLOR
            fade = scene.get("text_fade", 0.2)
            alpha = f":alpha='min(1,t/{fade})'" if fade else ""
            # Use conservative font sizing for long lines without external libraries.
            def fit(text, maximum):
                longest = max(len(line) for line in text.splitlines())
                return min(maximum, max(1, int(WIDTH * 0.8 / max(1, longest))))
            size = fit(scene["text"], TEXT_STYLES[style])
            if source is not None and "style" not in scene and not secondary and not accent:
                y = f"h-th-{TEXT_MARGIN}"
            elif secondary:
                y = "500-th"
            else:
                y = "(h-th)/2-30" if accent else "(h-th)/2"
            graph.append(
                f"[{current}]drawtext=fontfile=title.ttf:textfile=text.txt"
                f":expansion=none:fontsize={size}:fontcolor={color}"
                f":x=(w-tw)/2:y={y}{alpha}[titled]"
            )
            current = "titled"
            if secondary:
                shutil.copyfile(SECONDARY_FONT, work / "secondary.ttf")
                (work / "secondary.txt").write_text(secondary, encoding="utf-8")
                graph.append(
                    f"[{current}]drawtext=fontfile=secondary.ttf:textfile=secondary.txt"
                    f":expansion=none:fontsize={fit(secondary, 52)}:fontcolor={color}"
                    f":x=(w-tw)/2:y=570{alpha}[subtitled]"
                )
                current = "subtitled"
            if accent:
                y_bar = 688 if secondary else 610
                graph.append(f"[{current}]drawbox=x=810:y={y_bar}:w=300:h=8:"
                             f"color={ACCENT_COLOR}:t=fill:enable='gte(t,{fade})'[accented]")
                current = "accented"

        # Encode the completed scene exactly once.
        command.extend([
            "-filter_complex", ";".join(graph), "-map", f"[{current}]",
            "-an", "-frames:v", str(frames), "-c:v", "libx264",
            "-crf", "18", "-pix_fmt", "yuv420p", str(output),
        ])
        subprocess.run(command, cwd=work_dir, check=True)

    print(f"Scene rendered in one pass: {output}", flush=True)


VISUAL_FORMATS = {".png", ".jpg", ".jpeg", ".webp", ".mp4"}


def project_path(directory, filename):
    # Restrict configuration paths to their designated project directory.
    if not isinstance(filename, str) or not filename.strip():
        raise ValueError("Invalid file path")

    relative = Path(filename)
    if relative.is_absolute() or relative.drive or relative.anchor:
        raise ValueError(f"Absolute paths are not allowed: {filename}")

    root = directory.resolve()
    path = (root / relative).resolve()
    if path == root or not path.is_relative_to(root):
        raise ValueError(f"Path outside project directory: {filename}")
    return path


def validate_number(value, name, minimum, maximum=None):
    # Reject non-numeric and non-finite filter parameters.
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(f"Invalid number: {name}")
    if value < minimum or (maximum is not None and value > maximum):
        raise ValueError(f"Value out of range: {name}")


def validate_visual(filename):
    source = project_path(RESOURCES_DIR, filename)
    if not source.is_file():
        raise FileNotFoundError(source)
    if source.suffix.lower() not in VISUAL_FORMATS:
        raise ValueError(f"Unsupported visual format: {source}")
    return source


def validate_scene_resources(scenes):
    # Validate every scene before the first render.
    for index, scene in enumerate(scenes, 1):
        try:
            source = validate_visual(scene["file"]) if "file" in scene else None
            if source is None and not scene.get("text"):
                raise ValueError("Text-only scene requires text")
            duration = scene["duration"]
            validate_number(duration, "duration", 0)
            if round(duration * FPS) < 1:
                raise ValueError("Duration must contain at least one frame")

            if source is not None and source.suffix.lower() != ".mp4":
                validate_number(scene.get("fade", min(0.5, duration / 2)),
                                "fade", 0, duration / 2)
                validate_number(scene.get("zoom", 1.10), "zoom", 1, 10)

            if source is not None and source.suffix.lower() == ".png":
                validate_number(scene.get("size", 0.7), "size", 0.01, 1)
                if scene.get("position", "center") not in ("left", "center", "right"):
                    raise ValueError("Invalid PNG position")

            text = scene.get("text", "")
            if not isinstance(text, str):
                raise ValueError("Text must be a string")
            if scene.get("style", "explain") not in TEXT_STYLES:
                raise ValueError("Invalid text style")
            secondary = scene.get("secondary", "")
            if not isinstance(secondary, str):
                raise ValueError("Secondary text must be a string")
            if type(scene.get("accent", False)) is not bool:
                raise ValueError("Accent must be true or false")
            if secondary or scene.get("accent"):
                if not text.strip():
                    raise ValueError("Secondary text and accent require a title")
            validate_number(scene.get("text_fade", 0.2), "text_fade", 0, 10)
            if text and not FONT_PATH.is_file():
                raise FileNotFoundError(FONT_PATH)
            if secondary and not SECONDARY_FONT.is_file():
                raise FileNotFoundError(SECONDARY_FONT)
            if scene.get("style") == "dark" and source is not None:
                raise ValueError("Dark style requires a text-only scene")

            if "overlay" in scene:
                overlay = scene["overlay"]
                if not isinstance(overlay, dict) or "file" not in overlay:
                    raise ValueError("Overlay must contain a file")
                validate_visual(overlay["file"])
                for name, default in (("width", 600), ("x", 1220), ("y", 400)):
                    value = overlay.get(name, default)
                    if type(value) is not int or (name == "width" and value < 1):
                        raise ValueError(f"Invalid overlay {name}")
                if type(overlay.get("chroma", False)) is not bool:
                    raise ValueError("Chroma must be true or false")
                validate_number(overlay.get("similarity", 0.08), "similarity", 0.01, 1)
                validate_number(overlay.get("blend", 0.02), "blend", 0, 1)
        except (ValueError, FileNotFoundError, KeyError) as exc:
            raise ValueError(f"Scene {index}: {exc}") from exc


def build_video(config_path=None, project=None):
    import json
    import tempfile

    global RESOURCES_DIR, RENDERS_DIR
    RESOURCES_DIR, RENDERS_DIR, default_config = resolve_project_dirs(project)
    config_path = Path(config_path) if config_path else default_config

    # Load montage configuration
    config = json.loads(
        Path(config_path).read_text(encoding="utf-8-sig")
    )

    audio = project_path(RESOURCES_DIR, config["audio"])
    output = project_path(RENDERS_DIR, config["output"])
    scenes = config["scenes"]

    if not isinstance(scenes, list) or not scenes or not all(
        isinstance(scene, dict) for scene in scenes
    ):
        raise ValueError("Scenes must be a non-empty list of objects")

    if not audio.is_file():
        raise FileNotFoundError(audio)
    if output.suffix.lower() != ".mp4":
        raise ValueError("Output must be an MP4 file")
    if output.exists():
        raise FileExistsError(output)

    # Clip mode is opt-in; existing full-video configurations remain valid.
    mode = config.get("mode", "video")
    if mode not in ("video", "clip"):
        raise ValueError("mode must be video or clip")
    preview = output.with_name(output.stem + "_preview.mp4") if mode == "clip" else None
    if preview is not None and preview.exists():
        raise FileExistsError(preview)
    interval = None

    # Resolve narrative timing before resource validation
    full_narration = config.get("full_narration", False)
    if type(full_narration) is not bool:
        raise ValueError("full_narration must be true or false")

    if mode == "clip" and full_narration:
        raise ValueError("Clip mode cannot be combined with full_narration")
    if mode == "clip" or full_narration or any("segments" in scene for scene in scenes):
        transcription = project_path(RENDERS_DIR, config["transcription"])
        segments = load_segments(transcription)

        if full_narration or mode == "clip":
            metadata = json.loads(transcription.read_text(encoding="utf-8-sig"))
            if metadata.get("audio") != audio.name:
                raise ValueError("Transcription audio name does not match narration")
            if mode == "clip":
                scenes, start_frame, end_frame = resolve_clip_timeline(scenes, segments, get_duration(audio))
                interval = (start_frame, end_frame)
                print(f"Clip interval: {start_frame / FPS:.6f} - {end_frame / FPS:.6f} s (frames {start_frame}:{end_frame})")
            else:
                scenes = resolve_full_timeline(scenes, segments, get_duration(audio))
        else:
            scenes = resolve_timeline(scenes, segments)

        print("\n--- Resolved scenes ---")

        for index, scene in enumerate(scenes):
            print(
                f"Scene {index + 1}: "
                f"{scene['duration']:.6f} s"
            )

    # Validate all visual resources and filter parameters.
    validate_scene_resources(scenes)
    print("Resource validation passed.")

    # Validate timeline duration
    validate_timeline(audio, scenes, interval)

    # Render scenes into temporary clips
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_dir = Path(temp_dir)
        clips = []

        for index, scene in enumerate(scenes):
            source = project_path(RESOURCES_DIR, scene["file"]) if "file" in scene else None
            duration = scene["duration"]
            clip = temp_dir / f"scene_{index:04d}.mp4"

            print(
                f"Scene {index + 1}/{len(scenes)}: "
                f"{source.name if source else 'Text only'}", flush=True
            )

            render_scene(scene, clip)

            # Verify the completed scene, including optional layers.
            expected = round(duration * FPS)
            validate_video_frames(clip, expected, f"Scene {index + 1}")
            clips.append(clip)

        # Assemble and verify the visual sequence.
        total_frames = sum(round(scene["duration"] * FPS) for scene in scenes)
        montage = temp_dir / "montage.mp4"
        if len(clips) == 1:
            clips[0].rename(montage)
        else:
            # Only scenes within this request are joined, never previous clips.
            concatenate_clips(clips, montage)
        validate_video_frames(montage, total_frames, "Montage")

        # Stage the final file on the destination filesystem until verified.
        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=output.parent) as stage_dir:
            staged = Path(stage_dir) / "final.mp4"
            if interval is not None:
                import shutil
                # Stage both outputs before publication; only the preview gets narration.
                shutil.copyfile(montage, staged)
                staged_preview = Path(stage_dir) / "preview.mp4"
                add_audio(staged, audio, staged_preview, interval)
                validate_video_frames(staged_preview, total_frames, "Clip preview")
                validate_video_frames(staged, total_frames, "Silent clip")
                for destination in (output, preview):
                    if destination.exists():
                        raise FileExistsError(destination)
                staged.rename(output)
                try:
                    staged_preview.rename(preview)
                except OSError:
                    output.unlink()
                    raise
                print(f"Preview with narration: {preview}")
            else:
                add_audio(montage, audio, staged)
                validate_video_frames(staged, total_frames, "Final video")
                if output.exists():
                    raise FileExistsError(output)
                staged.rename(output)

    print(f"Final video: {output}")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Render AutoEdit video or clip.")
    parser.add_argument("--proyecto", default=None, help="Project folder inside proyectos/")
    parser.add_argument("--config", default=None, help="Optional path to montaje.json")
    cli_args = parser.parse_args()
    build_video(config_path=cli_args.config, project=cli_args.proyecto)
