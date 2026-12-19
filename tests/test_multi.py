"""Vários quadros no mesmo servidor: o primeiro na raiz, os outros em /q/<id>/; token, dados e ações de cada um ficam separados."""
import http.client, json, os, re, tempfile, unittest

from kanban_core import quadro as Q
from kanban_core.multi import Multi, redirecionar
from kanban_core.servidor import Servidor
from tests.test_servidor import Falso, QUADRO


def quadro(id, nome):
    return Q.Quadro(dict(QUADRO, id=id, nome=nome))


class Varios(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raiz = tempfile.mkdtemp()
        web = os.path.join(raiz, "web")
        os.mkdir(web)
        open(os.path.join(web, "index.html"), "w").write('<html><script>const TOKEN="__TOKEN__",BASE="__BASE__",QUADROS=__QUADROS__;</script></html>')
        open(os.path.join(web, "app.js"), "w").write("console.log(1)")
        cls.a, cls.b = Falso(), Falso()
        cls.b.cartoes = [dict(c, titulo="Vaga " + c["titulo"]) for c in cls.b.cartoes][:2]
        sa = Servidor(quadro("pm", "PM"), cls.a, porta=0, web_dir=web)
        sb = Servidor(quadro("vagas", "Vagas"), cls.b, porta=0, web_dir=web)
        cls.multi = Multi([sa, sb], 0).iniciar()
        cls.sa, cls.sb = sa, sb

    @classmethod
    def tearDownClass(cls):
        cls.multi.parar()

    def req(self, metodo, caminho, corpo=None, token=None):
        c = http.client.HTTPConnection("127.0.0.1", self.multi.porta, timeout=10)
        h = {"Host": f"localhost:{self.multi.porta}"}
        if token:
            h["X-Token"] = token
        c.request(metodo, caminho, body=json.dumps(corpo).encode() if corpo is not None else None, headers=h)
        r = c.getresponse()
        txt = r.read().decode()
        c.close()
        try:
            return r.status, json.loads(txt)
        except ValueError:
            return r.status, txt

    def test_cada_quadro_tem_seu_prefixo_e_suas_abas(self):
        st, html = self.req("GET", "/")
        self.assertIn('BASE=""', html)
        st, html2 = self.req("GET", "/q/vagas/")
        self.assertIn('BASE="/q/vagas"', html2)
        abas = json.loads(re.search(r"QUADROS=(\[.*?\]);", html2).group(1))
        self.assertEqual(abas, [{"id": "pm", "nome": "PM", "prefixo": ""}, {"id": "vagas", "nome": "Vagas", "prefixo": "/q/vagas"}])
        self.assertEqual(self.req("GET", "/q/vagas")[0], 200)  # sem a barra final
        self.assertEqual(self.req("GET", "/q/vagas/tarefa/1")[0], 200)  # rota do app (a página lê a URL)

    def test_dados_e_token_separados(self):
        self.assertEqual(self.req("GET", "/api/state", token=self.sa.token)[1]["cartoes"][0]["titulo"], "A")
        r = self.req("GET", "/q/vagas/api/state", token=self.sb.token)[1]["cartoes"]
        self.assertEqual([c["titulo"] for c in r], ["Vaga A", "Vaga B"])
        self.assertEqual(self.req("GET", "/q/vagas/api/state", token=self.sa.token)[0], 403)  # token de um quadro não vale no outro
        self.assertEqual(self.req("GET", "/api/state", token=self.sb.token)[0], 403)
        self.assertEqual(self.req("GET", "/q/vagas/api/quadro", token=self.sb.token)[1]["nome"], "Vagas")

    def test_acao_so_afeta_o_quadro_da_url(self):
        antes = self.a.v
        self.assertEqual(self.req("POST", "/q/vagas/api/acao", {"nome": "mover", "dados": {"id": "1"}}, token=self.sb.token)[0], 200)
        self.assertEqual((self.a.v, self.b.v), (antes, 1))

    def test_estatico_e_prefixo_desconhecido(self):
        self.assertEqual(self.req("GET", "/web/app.js")[0], 200)
        st, corpo = self.req("GET", "/q/nao/api/state", token=self.sa.token)  # prefixo desconhecido: é só uma rota do app do quadro padrão (a página), nunca a API de outro quadro
        self.assertTrue(st == 200 and isinstance(corpo, str) and "cartoes" not in corpo)
        self.assertIn('BASE=""', self.req("GET", "/q/vagasx/")[1])  # não confunde com o prefixo /q/vagas: é do quadro padrão

    def test_ids_invalidos_ou_repetidos_sao_recusados(self):
        with self.assertRaises(ValueError):
            Multi([Servidor(quadro("pm", "PM"), Falso(), porta=0), Servidor(quadro("pm", "Outro"), Falso(), porta=0)], 0)
        with self.assertRaises(ValueError):
            Multi([Servidor(quadro("pm", "PM"), Falso(), porta=0), Servidor(quadro("A/b", "X"), Falso(), porta=0)], 0)

    def test_quadro_unico_nao_mostra_abas(self):
        s = Servidor(quadro("so", "So"), Falso(), porta=0, web_dir=self.sa.web_dir)
        Multi([s], 0)
        self.assertEqual(s.quadros, [])
        self.assertEqual(s.prefixo, "")


class Redirecao(unittest.TestCase):
    def test_porta_antiga_redireciona_sem_perder_caminho_e_consulta(self):
        r = redirecionar(0, "http://localhost:9/q/vagas")
        try:
            c = http.client.HTTPConnection("127.0.0.1", r.server_address[1], timeout=5)
            c.request("GET", "/tarefa/v9?rascunho=1")
            resp = c.getresponse()
            self.assertEqual((resp.status, resp.getheader("Location")), (302, "http://localhost:9/q/vagas/tarefa/v9?rascunho=1"))
            c.close()
            c = http.client.HTTPConnection("127.0.0.1", r.server_address[1], timeout=5)
            c.request("POST", "/api/acao", body=b"{}")
            self.assertEqual(c.getresponse().status, 405)  # nada além de navegação
            c.close()
        finally:
            r.shutdown()
            r.server_close()

    def test_porta_ocupada_devolve_none(self):
        r = redirecionar(0, "http://localhost:9")
        try:
            self.assertIsNone(redirecionar(r.server_address[1], "http://localhost:9"))
        finally:
            r.shutdown()
            r.server_close()


if __name__ == "__main__":
    unittest.main()
