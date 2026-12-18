import http.client, json, os, subprocess, sys, tempfile, unittest

from kanban_core import lancador as L

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Portas(unittest.TestCase):
    def test_porta_livre_e_no_ar(self):
        p = L.porta_livre()
        self.assertFalse(L.no_ar(p))
        import socket
        s = socket.socket()
        s.bind(("127.0.0.1", p))
        s.listen(1)
        self.addCleanup(s.close)
        self.assertTrue(L.no_ar(p))


class CicloDeVida(unittest.TestCase):
    """Sobe um quadro real em subprocesso (python -m kanban_core servir), confere no ar, para só o dele."""

    def setUp(self):
        self.d = tempfile.mkdtemp()
        open(os.path.join(self.d, "adaptador_teste.py"), "w").write(
            "from kanban_core import quadro as Q\n"
            "class A(Q.Adaptador):\n"
            "    def estado(self, f): return {'cartoes': [{'id': '1', 'titulo': 'x'}]}\n"
            "def criar(q): return A()\n")
        self.porta = L.porta_livre()
        self.arq = os.path.join(self.d, "quadro.json")
        json.dump({"id": "teste", "nome": "Teste", "porta": self.porta, "adaptador": "adaptador_teste"}, open(self.arq, "w"))
        self.addCleanup(L.parar, self.porta)

    def get(self, caminho):
        c = http.client.HTTPConnection("127.0.0.1", self.porta, timeout=5)
        c.request("GET", caminho, headers={"Host": "localhost"})
        r = c.getresponse()
        return r.status, r.read().decode()

    def test_iniciar_idempotente_e_parar_so_o_dele(self):
        self.assertEqual(L.iniciar(self.arq, caminhos=[self.d]), self.porta)
        self.assertTrue(L.no_ar(self.porta))
        self.assertEqual(self.get("/")[0], 200)
        pid = L.pid_do_quadro(self.porta)
        self.assertIsNotNone(pid)
        self.assertEqual(L.iniciar(self.arq, caminhos=[self.d]), self.porta)  # segunda vez não sobe outro
        self.assertEqual(L.pid_do_quadro(self.porta), pid)
        self.assertTrue(L.parar(self.porta))
        self.assertFalse(L.no_ar(self.porta))
        self.assertFalse(L.parar(self.porta))  # nada mais a parar

    def test_porta_ocupada_por_outro_programa_recusa(self):
        import socket
        s = socket.socket()
        s.bind(("127.0.0.1", self.porta))
        s.listen(1)
        self.addCleanup(s.close)
        with self.assertRaises(OSError):
            L.iniciar(self.arq, caminhos=[self.d])
        self.assertFalse(L.parar(self.porta))  # nunca mata o que não é dele

    def test_cli_validar_e_main(self):
        env = dict(os.environ, PYTHONPATH=RAIZ)
        r = subprocess.run([sys.executable, "-m", "kanban_core", "validar", self.arq], capture_output=True, text=True, env=env)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "ok " + self.arq))
        ruim = os.path.join(self.d, "ruim.json")
        json.dump({"id": "X"}, open(ruim, "w"))
        r = subprocess.run([sys.executable, "-m", "kanban_core", "validar", ruim], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 1)
        self.assertIn("quadro inválido", r.stdout)
        self.assertEqual(L.main(["--no-open"], self.arq, caminhos=[self.d]), 0)
        self.assertTrue(L.no_ar(self.porta))
        self.assertEqual(L.main(["--parar"], self.arq), 0)
        self.assertFalse(L.no_ar(self.porta))


if __name__ == "__main__":
    unittest.main()
