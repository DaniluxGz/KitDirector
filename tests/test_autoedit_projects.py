import sys
import unittest
from pathlib import Path

AUTOEDIT_DIR = Path(__file__).resolve().parent.parent / "apps" / "autoedit"
sys.path.insert(0, str(AUTOEDIT_DIR))

import autoedit


class TestAutoeditProjects(unittest.TestCase):
    def test_default_project_dirs(self):
        recursos, renders, montaje = autoedit.resolve_project_dirs()
        self.assertEqual(recursos, AUTOEDIT_DIR / "recursos")
        self.assertEqual(renders, AUTOEDIT_DIR / "renders")
        self.assertEqual(montaje, AUTOEDIT_DIR / "montaje.json")

    def test_named_project_dirs_isolated_in_proyectos(self):
        recursos, renders, montaje = autoedit.resolve_project_dirs("video_01")
        expected_root = AUTOEDIT_DIR.parent.parent / "proyectos" / "video_01"
        self.assertEqual(recursos, expected_root / "recursos")
        self.assertEqual(renders, expected_root / "renders")
        self.assertEqual(montaje, expected_root / "montaje.json")

    def test_rejects_path_traversal(self):
        with self.assertRaises(ValueError):
            autoedit.resolve_project_dirs("../otro")


if __name__ == "__main__":
    unittest.main()
