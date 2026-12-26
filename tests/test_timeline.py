import sys
import unittest
from pathlib import Path

AUTOEDIT_DIR = Path(__file__).resolve().parent.parent / "apps" / "autoedit"
sys.path.insert(0, str(AUTOEDIT_DIR))

import timeline


class TestTimeline(unittest.TestCase):
    def setUp(self):
        self.segments = {
            1: {"id": 1, "start": 0.0, "end": 2.0, "text": "Uno"},
            2: {"id": 2, "start": 2.0, "end": 4.0, "text": "Dos"},
            3: {"id": 3, "start": 4.5, "end": 6.0, "text": "Tres"},
        }

    def test_resolve_scene_consecutive(self):
        result = timeline.resolve_scene([1, 2], self.segments)
        self.assertEqual(result["start"], 0.0)
        self.assertEqual(result["end"], 4.0)
        self.assertEqual(result["duration"], 4.0)

    def test_resolve_scene_rejects_non_consecutive(self):
        with self.assertRaises(ValueError):
            timeline.resolve_scene([1, 3], self.segments)

    def test_resolve_full_timeline_covers_audio(self):
        scenes = [
            {"file": "01.jpg", "segments": [1, 2]},
            {"file": "02.jpg", "segments": [3]},
        ]
        resolved = timeline.resolve_full_timeline(scenes, self.segments, 6.0)
        self.assertEqual(len(resolved), 2)
        self.assertAlmostEqual(sum(s["duration"] for s in resolved), 6.0)

    def test_resolve_clip_timeline_returns_frame_bounds(self):
        scenes = [{"file": "02.jpg", "segments": [2]}]
        clip_scenes, start_frame, end_frame = timeline.resolve_clip_timeline(
            scenes, self.segments, 6.0
        )
        self.assertEqual(len(clip_scenes), 1)
        self.assertEqual(start_frame, 60)
        self.assertEqual(end_frame, 135)


if __name__ == "__main__":
    unittest.main()
