import http.client, json, os, tempfile, unittest

from kanban_core import aprovacao as A, quadro as Q
from kanban_core.servidor import Servidor

RASC = "---\nstatus: rascunho\nvaga: v9\n---\n\nTexto original.\n"


class Arquivo(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.f = os.path.join(self.d, "r.md")
        open(self.f, "w", encoding="utf-8").write(RASC)

    def txt(self):
        return open(self.f, encoding="utf-8").read()

    def test_ler_pendente_e_front_matter(self):
        r = A.ler(self.f)
        self.assertEqual((r["arquivo"], r["status"], r["pendente"], r["corpo"]), ("r.md", "rascunho", True, "Texto original."))
        self.assertEqual(r["fm"]["vaga"], "v9")

    def test_sem_status_conta_como_pendente(self):
        open(self.f, "w").write("Sem front matter.\n")
        self.assertTrue(A.ler(self.f)["pendente"])

    def test_salvar_mantem_front_matter_e_nao_reescreve_igual(self):
        self.assertEqual(A.salvar(self.f, "Texto v2.\n"), {"ok": True, "voltou_a_rascunho": False})
        self.assertTrue(self.txt().startswith("---\nstatus: rascunho\nvaga: v9\n---\n"))
        self.assertIn("Texto v2.", self.txt())
        self.assertTrue(A.salvar(self.f, "Texto v2.\n").get("igual"))

    def test_aprovar_e_editar_depois_volta_a_rascunho(self):
        A.aprovar(self.f)
        self.assertRegex(self.txt(), r"(?m)^status: aprovado \d{4}-\d{2}-\d{2}$")
        self.assertFalse(A.ler(self.f)["pendente"])
        r = A.salvar(self.f, "Texto v3.\n")
        self.assertTrue(r["voltou_a_rascunho"])
        self.assertIn("status: rascunho — editado no kanban, aguarda novo OK", self.txt())
        self.assertTrue(A.ler(self.f)["pendente"])
        self.assertIn("vaga: v9", self.txt())  # outros campos preservados

    def test_pedir_ajuste(self):
        r = A.pedir_ajuste(self.f, "  mais  curto \n por favor ")
        self.assertEqual(r["obs"], "mais curto por favor")
        self.assertIn("status: ajustar — mais curto por favor", self.txt())
        self.assertFalse(A.ler(self.f)["pendente"])

    def test_arquivo_sem_front_matter_ganha_status_ao_aprovar(self):
        open(self.f, "w").write("Só texto.\n")
        A.aprovar(self.f)
        self.assertTrue(self.txt().startswith("---\nstatus: aprovado "))
        self.assertTrue(self.txt().endswith("Só texto.\n"))

    def test_marcar_falso_nao_toca_no_status(self):
        A.aprovar(self.f, marcar=False)
        A.pedir_ajuste(self.f, "x", marcar=False)
        self.assertEqual(self.txt(), RASC)
        A.aprovar(self.f)
        A.salvar(self.f, "Novo.\n", marcar=False)
        self.assertRegex(self.txt(), r"(?m)^status: aprovado")  # editar não reverte quando marcar=False

    def test_limite_e_tipo(self):
        self.assertIn("erro", A.salvar(self.f, "x" * (A.LIMITE + 1)))
        self.assertIn("erro", A.salvar(self.f, None))
        self.assertEqual(self.txt(), RASC)


class Falso(Q.Adaptador):
    def __init__(self, arquivo):
        self.arquivo, self.log = arquivo, []
        self.acoes, self.comandos = {}, {}

    def estado(self, f):
        return {"cartoes": [{"id": "c1", "titulo": "T", "rascunho": "1"}, {"id": "c2", "titulo": "U"}]}

    def arquivo_aprovavel(self, id):
        return self.arquivo if id == "c1" else None

    def ao_aprovar(self, id, arquivo):
        self.log.append(("aprovar", id))
        return {"saida": "gancho ok"}

    def ao_ajustar(self, id, obs):
        self.log.append(("ajustar", id, obs))


def quadro(marcar=True, aprov=True):
    d = {"id": "t", "nome": "T", "porta": 8791, "adaptador": "x", "cartao": {"titulo": "titulo"}}
    if aprov:
        d["aprovacao"] = {"campo": "rascunho", "marcar": marcar}
    return Q.Quadro(d)


class FalsoDois(Falso):
    def arquivos_aprovaveis(self, id):
        return [self.arquivo, self.segundo] if id == "c1" else []


class Rotas(unittest.TestCase):
    def setUp(self):
        d = tempfile.mkdtemp()
        self.f = os.path.join(d, "r.md")
        open(self.f, "w", encoding="utf-8").write(RASC)
        self.ad = Falso(self.f)
        self.srv = Servidor(quadro(), self.ad, porta=0).iniciar()
        self.addCleanup(self.srv.parar)

    def req(self, m, caminho, corpo=None, token=True):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.porta, timeout=10)
        h = {"Host": "localhost"}
        if token:
            h["X-Token"] = self.srv.token
        c.request(m, caminho, body=json.dumps(corpo).encode() if corpo is not None else None, headers=h)
        r = c.getresponse()
        return r.status, json.loads(r.read().decode())

    def test_ler_e_404_sem_rascunho(self):
        st, r = self.req("GET", "/api/rascunho?id=c1")
        self.assertEqual((st, r["corpo"], r["pendente"]), (200, "Texto original.", True))
        self.assertEqual(self.req("GET", "/api/rascunho?id=c2")[0], 404)
        self.assertEqual(self.req("GET", "/api/rascunho?id=../../etc/hosts")[0], 404)  # o cliente nunca informa caminho
        self.assertEqual(self.req("GET", "/api/rascunho?id=c1", token=False)[0], 403)

    def test_salvar_aprovar_ajustar_e_ganchos(self):
        self.assertEqual(self.req("POST", "/api/rascunho", {"id": "c1", "op": "salvar", "corpo": "Novo texto.\n"})[1]["ok"], True)
        self.assertIn("Novo texto.", open(self.f, encoding="utf-8").read())
        st, r = self.req("POST", "/api/rascunho", {"id": "c1", "op": "aprovar"})
        self.assertEqual((st, r["saida"]), (200, "gancho ok"))  # resposta mistura o resultado do gancho
        self.assertRegex(open(self.f, encoding="utf-8").read(), r"(?m)^status: aprovado")
        self.assertEqual(self.req("POST", "/api/rascunho", {"id": "c1", "op": "ajustar", "obs": "curto"})[0], 200)
        self.assertEqual(self.ad.log, [("aprovar", "c1"), ("ajustar", "c1", "curto")])

    def test_erros(self):
        self.assertEqual(self.req("POST", "/api/rascunho", {"id": "c1", "op": "apagar"})[0], 400)
        self.assertEqual(self.req("POST", "/api/rascunho", {"id": "c2", "op": "aprovar"})[0], 404)
        self.assertEqual(self.req("POST", "/api/rascunho", {"id": "c1", "op": "salvar", "corpo": "x" * 70000})[0], 400)
        self.assertEqual(self.req("POST", "/api/rascunho", {"id": "c1", "op": "salvar"})[0], 400)
        self.assertEqual(self.req("POST", "/api/rascunho", [1])[0], 400)

    def test_marcar_falso_so_dispara_o_gancho(self):
        s2 = Servidor(quadro(marcar=False), self.ad, porta=0).iniciar()
        self.addCleanup(s2.parar)
        c = http.client.HTTPConnection("127.0.0.1", s2.porta)
        c.request("POST", "/api/rascunho", body=json.dumps({"id": "c1", "op": "aprovar"}), headers={"Host": "localhost", "X-Token": s2.token})
        self.assertEqual(c.getresponse().status, 200)
        self.assertEqual(open(self.f, encoding="utf-8").read(), RASC)
        self.assertIn(("aprovar", "c1"), self.ad.log)

    def test_sem_aprovacao_no_quadro_nao_ha_rota(self):
        s3 = Servidor(quadro(aprov=False), self.ad, porta=0).iniciar()
        self.addCleanup(s3.parar)
        c = http.client.HTTPConnection("127.0.0.1", s3.porta)
        c.request("GET", "/api/rascunho?id=c1", headers={"Host": "localhost", "X-Token": s3.token})
        self.assertEqual(c.getresponse().status, 404)


class VariosRascunhos(Rotas):
    def setUp(self):
        super().setUp()
        self.f2 = os.path.join(os.path.dirname(self.f), "r2.md")
        open(self.f2, "w", encoding="utf-8").write(RASC.replace("Texto original.", "Segundo texto."))
        self.ad.segundo = self.f2
        self.ad.__class__ = FalsoDois

    def test_le_cada_rascunho_pelo_indice(self):
        r = self.req("GET", "/api/rascunho?id=c1&i=1")[1]
        self.assertEqual((r["corpo"], r["nomes"], r["pendentes"]), ("Segundo texto.", ["r.md", "r2.md"], [True, True]))
        self.assertEqual(self.req("GET", "/api/rascunho?id=c1")[1]["corpo"], "Texto original.")
        self.assertEqual(self.req("GET", "/api/rascunho?id=c1&i=2")[0], 404)
        self.assertEqual(self.req("GET", "/api/rascunho?id=c1&i=x")[0], 404)

    def test_aprova_so_o_rascunho_indicado(self):
        self.assertEqual(self.req("POST", "/api/rascunho", {"id": "c1", "i": 1, "op": "aprovar"})[0], 200)
        self.assertRegex(open(self.f2, encoding="utf-8").read(), r"(?m)^status: aprovado")
        self.assertEqual(open(self.f, encoding="utf-8").read(), RASC)
        self.assertEqual(self.req("GET", "/api/rascunho?id=c1")[1]["pendentes"], [True, False])


if __name__ == "__main__":
    unittest.main()
