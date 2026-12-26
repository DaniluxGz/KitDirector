import json
import math
from pathlib import Path

# Project configuration
BASE_DIR = Path(__file__).resolve().parent
FPS = 30


def load_segments(source):
    # Load normalized transcription
    data = json.loads(
        Path(source).read_text(encoding="utf-8-sig")
    )

    return {
        segment["id"]: segment
        for segment in data["segments"]
    }


def resolve_scene(segment_ids, segments):
    # Validate segment references
    if not segment_ids:
        raise ValueError("No segments provided")

    if segment_ids != list(range(
        segment_ids[0], segment_ids[-1] + 1
    )):
        raise ValueError("Segments must be consecutive")

    for segment_id in segment_ids:
        if segment_id not in segments:
            raise ValueError(
                f"Unknown segment: {segment_id}"
            )

    # Resolve scene boundaries
    start = segments[segment_ids[0]]["start"]
    end = segments[segment_ids[-1]]["end"]

    # Align absolute boundaries to video frames
    start_frame = round(start * FPS)
    end_frame = round(end * FPS)

    return {
        "start": round(start_frame / FPS, 6),
        "end": round(end_frame / FPS, 6),
        "duration": round(
            (end_frame - start_frame) / FPS, 6
        )
    }


def resolve_timeline(scenes, segments):
    resolved = []
    current_frame = 0

    for index, original in enumerate(scenes):
        scene = original.copy()

        # Resolve scene timing from narration segments
        if "segments" in scene:
            if "duration" in scene:
                raise ValueError(
                    f"Scene {index + 1}: "
                    "Use segments or duration, not both"
                )

            timing = resolve_scene(
                scene["segments"],
                segments
            )

            start_frame = round(timing["start"] * FPS)
            end_frame = round(timing["end"] * FPS)

            # Prevent gaps and overlapping scenes
            if abs(start_frame - current_frame) > 1:
                raise ValueError(
                    f"Scene {index + 1}: "
                    "Timeline gap or overlap detected"
                )

            frames = end_frame - current_frame

        else:
            # Preserve manual duration support
            frames = round(scene["duration"] * FPS)

        if frames <= 0:
            raise ValueError(
                f"Scene {index + 1}: Invalid duration"
            )

        scene["duration"] = frames / FPS

        resolved.append(scene)
        current_frame += frames

    return resolved



def resolve_full_timeline(scenes, segments, audio_duration):
    # Require complete, ordered coverage of the transcription.
    if not scenes or not segments:
        raise ValueError("Empty timeline or transcription")
    if not math.isfinite(audio_duration) or audio_duration <= 0:
        raise ValueError("Invalid audio duration")

    expected = list(range(1, len(segments) + 1))
    if sorted(segments) != expected:
        raise ValueError("Invalid transcription segment IDs")

    references = []
    starts = []
    for scene in scenes:
        if "segments" not in scene or "duration" in scene:
            raise ValueError("Full narration requires segments in every scene, without duration")
        ids = scene["segments"]
        if not isinstance(ids, list) or not ids or any(type(i) is not int for i in ids):
            raise ValueError("Invalid scene segment IDs")
        resolve_scene(ids, segments)
        references.extend(ids)
        starts.append(segments[ids[0]]["start"])

    if references != expected:
        raise ValueError("Full narration requires every segment exactly once, in order")

    # Validate estimated speech boundaries before mapping them to frames.
    previous_start = -1
    for segment_id in expected:
        segment = segments[segment_id]
        start, end = segment["start"], segment["end"]
        if not all(type(v) in (int, float) and math.isfinite(v) for v in (start, end)):
            raise ValueError("Invalid transcription timestamp")
        if not 0 <= start < end or start < previous_start or start >= audio_duration:
            raise ValueError("Invalid or unordered transcription timestamp")
        previous_start = start

    # Keep the preceding visual during pauses; cover the full audio.
    boundaries = [0] + [round(start * FPS) for start in starts[1:]]
    boundaries.append(math.ceil(audio_duration * FPS))

    resolved = []
    for index, scene in enumerate(scenes):
        frames = boundaries[index + 1] - boundaries[index]
        if frames < 1:
            raise ValueError(f"Scene {index + 1}: Invalid frame duration")
        resolved.append({**scene, "duration": frames / FPS})
    return resolved


def resolve_clip_timeline(scenes, segments, audio_duration):
    # Resolve a contiguous excerpt using the same global frame grid as the full video.
    if not scenes or not segments:
        raise ValueError("Empty clip or transcription")
    references = []
    for scene in scenes:
        ids = scene.get("segments")
        if "duration" in scene or not isinstance(ids, list) or not ids or any(type(i) is not int for i in ids):
            raise ValueError("Clip mode requires segments in every scene, without duration")
        resolve_scene(ids, segments)
        references.extend(ids)
    first, last = references[0], references[-1]
    if references != list(range(first, last + 1)):
        raise ValueError("Clip segments must be consecutive and ordered, without duplicates")

    # Synthetic surrounding scenes are used only for timing, never rendered.
    prefix = [{"segments": list(range(1, first))}] if first > 1 else []
    suffix = [{"segments": list(range(last + 1, len(segments) + 1))}] if last < len(segments) else []
    resolved = resolve_full_timeline(prefix + scenes + suffix, segments, audio_duration)
    offset = len(prefix)
    start_frame = sum(round(scene["duration"] * FPS) for scene in resolved[:offset])
    clip_scenes = resolved[offset:offset + len(scenes)]
    end_frame = start_frame + sum(round(scene["duration"] * FPS) for scene in clip_scenes)
    return clip_scenes, start_frame, end_frame


if __name__ == "__main__":
    segments = load_segments(
        BASE_DIR / "renders/narracion.json"
    )

    # Test consecutive narrative groups
    for group in ([1, 2], [3, 4], [5, 6]):
        result = resolve_scene(group, segments)

        print(f"Segments: {group}")
        print(json.dumps(result, indent=2))