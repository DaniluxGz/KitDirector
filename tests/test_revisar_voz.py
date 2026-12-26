import sys
import unittest
from pathlib import Path

DIRECTOR_SCRIPTS = (
    Path(__file__).resolve().parent.parent
    / ".agents"
    / "skills"
    / "director"
    / "scripts"
)
sys.path.insert(0, str(DIRECTOR_SCRIPTS))

import revisar_voz


class TestRevisarVoz(unittest.TestCase):
    def test_parse_extracts_clean_voice_and_handles_pauses(self):
        sample = (
            "### 0:00 - 0:10 · Bloque\n"
            "[NARRADOR] Primera frase. [H1]\n"
            "[PAUSA] 1.5 s\n"
            "[NARRADOR] Segunda frase.\n"
            "Listo para la skill de escenas\n"
        )
        clean = revisar_voz.parse(sample)
        self.assertEqual(clean, "Primera frase.\n\nSegunda frase.\n")

    def test_parse_requires_filtro_after_actor(self):
        sample = (
            "### 0:00 - 0:10 · Bloque\n"
            "[ACTOR] Gesto breve. Duración: 2 s\n"
            "[NARRADOR] Falta etiqueta filtro.\n"
            "Listo para la skill de escenas\n"
        )
        with self.assertRaises(ValueError):
            revisar_voz.parse(sample)


if __name__ == "__main__":
    unittest.main()
