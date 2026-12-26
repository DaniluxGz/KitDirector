import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

VALIDAR_SCRIPT = (
    Path(__file__).resolve().parent.parent
    / ".agents"
    / "skills"
    / "guion"
    / "scripts"
    / "validar.py"
)

VALID_SCRIPT_MD = """# GUION · Prueba mínima
**Forma:** narración
**Título:** Prueba
**Duración:** 0:10
**Fecha:** 2026-12-26
**Versión:** 1

### 0:00 - 0:10 · Apertura
[NARRADOR] Esto es una prueba corta con palabras suficientes para cubrir diez segundos completos de locución clara y directa sin errores de formato. [H1]

## Datos por comprobar
- Ninguno.

## Trazabilidad factual
- [H1] Dato de prueba verificado.

Listo para la skill de escenas
"""


class TestValidarGuion(unittest.TestCase):
    def test_valid_script_passes_and_exports_tts(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            guion = tmp_path / "guion.md"
            tts = tmp_path / "voz.txt"
            guion.write_text(VALID_SCRIPT_MD, encoding="utf-8")

            result = subprocess.run(
                [sys.executable, str(VALIDAR_SCRIPT), str(guion), "--minutos", "0.17", "--tts", str(tts)],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            self.assertTrue(tts.is_file())
            self.assertIn("Esto es una prueba corta", tts.read_text(encoding="utf-8"))

    def test_missing_header_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            guion = Path(tmp) / "invalido.md"
            guion.write_text("Texto sin cabecera\n", encoding="utf-8")

            result = subprocess.run(
                [sys.executable, str(VALIDAR_SCRIPT), str(guion)],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertNotEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
