"""scripts/espelhar.py: o espelho público recebe o código e só o trecho de instalação do README muda."""
import importlib.util
import os
import subprocess
import tempfile
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("espelhar", os.path.join(RAIZ, "scripts", "espelhar.py"))
E = importlib.util.module_from_spec(spec)
spec.loader.exec_module(E)


class Espelho(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="espelho-")
        subprocess.run(["git", "init", "-q", self.tmp], check=True)

    def test_aplicar_deixa_o_espelho_em_dia_e_so_o_readme_difere(self):
        self.assertTrue(E.diferencas(self.tmp))  # vazio: falta tudo
        E.aplicar(self.tmp)
        self.assertEqual(E.diferencas(self.tmp), [])
        readme = open(os.path.join(self.tmp, "README.md"), encoding="utf-8").read()
        self.assertIn("kanban-core-py.git", readme)
        self.assertEqual(open(os.path.join(self.tmp, "kanban_core", "servidor.py"), "rb").read(),
                         open(os.path.join(RAIZ, "kanban_core", "servidor.py"), "rb").read())

    def test_detecta_arquivo_alterado_no_espelho(self):
        E.aplicar(self.tmp)
        with open(os.path.join(self.tmp, "kanban_core", "servidor.py"), "a") as f:
            f.write("# alterado\n")
        self.assertEqual(E.diferencas(self.tmp), [("kanban_core/servidor.py", "difere")])


if __name__ == "__main__":
    unittest.main()
