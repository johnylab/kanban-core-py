import os
import subprocess
import sys
import unittest

import kanban_core

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(RAIZ, "scripts", "versao.py")


class TestVersao(unittest.TestCase):
    def test_requer(self):
        kanban_core.requer("1.0")
        kanban_core.requer(kanban_core.__version__)
        with self.assertRaises(SystemExit) as c:
            kanban_core.requer("99.0")
        self.assertIn("mais antigo que o exigido (99.0)", str(c.exception))

    def test_requer_compara_numeros_nao_texto(self):
        antes = kanban_core.__version__
        try:
            kanban_core.__version__ = "1.10.0"
            kanban_core.requer("1.9")  # como texto, "1.10" < "1.9"
        finally:
            kanban_core.__version__ = antes

    def test_check_do_repositorio(self):
        r = subprocess.run([sys.executable, SCRIPT, "check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_liberar_recusa_versao_que_nao_sobe(self):
        r = subprocess.run([sys.executable, SCRIPT, "liberar", kanban_core.__version__], capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("deve subir", r.stderr)


if __name__ == "__main__":
    unittest.main()
