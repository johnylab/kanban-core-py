import http.client, json, os, tempfile, unittest

from kanban_core import quadro as Q
from kanban_core.servidor import Servidor


class Falso(Q.Adaptador):
    """Adaptador de teste: cartões em memória."""

    def __init__(self):
        self.cartoes = [
            {"id": "1", "titulo": "A", "etapa": "fila", "data": "2026-11-10", "agenda": "", "prio": "1", "status": "sent"},
            {"id": "2", "titulo": "B", "etapa": "fila", "data": "", "agenda": "", "prio": "2", "status": "queued"},
            {"id": "3", "titulo": "C", "etapa": "feita", "data": "", "agenda": "", "prio": "1", "status": "sent"},
        ]
        self.v = 0
        self.acoes = {"mover": self._mover, "quebra": self._quebra, "explode": self._explode, "nula": lambda d: None}
        self.comandos = {"painel": lambda: "saída do painel"}

    def _mover(self, d):
        if d.get("id") not in [c["id"] for c in self.cartoes]:
            raise Q.ErroAcao("id inválido")
        self.v += 1
        return {"ok": True, "id": d["id"]}

    def _quebra(self, d):
        raise Q.ErroAcao("não pode")

    def _explode(self, d):
        raise KeyError("segredo-interno")

    def estado(self, filtros):
        return {"cartoes": [dict(c) for c in self.cartoes], "indicadores": [{"rotulo": "x", "valor": 1}], "eco": filtros}

    def detalhe(self, id):
        return "# detalhe " + id if id in ("1", "2", "3") else None

    def versao(self):
        return str(self.v)


QUADRO = {"id": "teste", "nome": "Teste", "porta": 8790, "adaptador": "falso",
          "cartao": {"titulo": "titulo", "chips": ["etapa", {"texto": "sem evento", "tom": "aviso",
                                                              "se": {"e": [{"campo": "data", "existe": True}, {"campo": "agenda", "vazio": True}]}}]},
          "visoes": {"enviadas": {"filtro": {"status": "sent"}, "ordenar": ["titulo"],
                                  "painel_lateral": {"blocos": [{"tipo": "resumo", "itens": [{"rotulo": "urgentes", "onde": {"prio": "1"}}]},
                                                                {"tipo": "lista", "titulo": "Fila", "onde": {"etapa": "fila"}}]}},
                     "sem": {}},
          "filtros": ["etapa", "prio"], "acoes": ["mover", "quebra", "explode", "nula"], "comandos": ["painel"]}


class Base(unittest.TestCase):
    quadro = QUADRO

    @classmethod
    def setUpClass(cls):
        raiz = tempfile.mkdtemp()
        cls.web = os.path.join(raiz, "web")
        os.mkdir(cls.web)
        open(os.path.join(raiz, "segredo.txt"), "w").write("nao-pode-vazar")
        open(os.path.join(cls.web, "index.html"), "w").write('<html><script>const TOKEN="__TOKEN__"</script></html>')
        open(os.path.join(cls.web, "app.js"), "w").write("console.log(1)")
        open(os.path.join(cls.web, "base.css"), "w").write("a{}")
        cls.ad = Falso()
        cls.srv = Servidor(Q.Quadro(cls.quadro), cls.ad, porta=0, web_dir=cls.web).iniciar()

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def req(self, metodo, caminho, corpo=None, token=True, host=None, bruto=None, cab=None):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.porta, timeout=10)
        h = {"Host": host or f"localhost:{self.srv.porta}"}
        if token:
            h["X-Token"] = self.srv.token
        h.update(cab or {})
        data = bruto if bruto is not None else (json.dumps(corpo).encode() if corpo is not None else None)
        c.request(metodo, caminho, body=data, headers=h)
        r = c.getresponse()
        txt = r.read().decode()
        cabs = dict(r.getheaders())
        c.close()
        try:
            return r.status, json.loads(txt), cabs
        except ValueError:
            return r.status, txt, cabs


class Seguranca(Base):
    def test_historico_do_cartao(self):
        st, r, _ = self.req("GET", "/api/historico?id=1")
        self.assertEqual((st, r), (200, {"itens": []}))  # adaptador sem historico(): vazio, o bloco some no navegador
        self.assertEqual(self.req("GET", "/api/historico?id=nao")[0], 404)
        self.assertEqual(self.req("GET", "/api/historico?id=1&limite=x")[0], 400)
        self.assertEqual(self.req("GET", "/api/historico?id=1", token=False)[0], 403)

    def test_painel_lateral_resolvido_no_servidor(self):
        st, p, _ = self.req("GET", "/api/painel?visao=enviadas")
        self.assertEqual(st, 200)
        self.assertEqual([b["tipo"] for b in p["blocos"]], ["resumo", "lista"])
        self.assertEqual(p["blocos"][0]["itens"], [{"rotulo": "urgentes", "n": 2}])
        self.assertEqual(self.req("GET", "/api/painel?visao=sem")[0], 404)  # visão sem painel
        self.assertEqual(self.req("GET", "/api/painel?visao=nao-existe")[0], 400)
        self.assertEqual(self.req("GET", "/api/painel?visao=enviadas", token=False)[0], 403)  # exige token como as outras rotas

    def test_host_invalido_e_token(self):
        self.assertEqual(self.req("GET", "/", token=False, host="evil.com")[0], 403)
        self.assertEqual(self.req("GET", "/api/state", host="evil.com")[0], 403)
        self.assertEqual(self.req("GET", "/api/state", token=False)[0], 403)
        self.assertEqual(self.req("POST", "/api/acao", {"nome": "mover"}, token=False)[0], 403)
        self.assertEqual(self.req("GET", "/api/state", cab={"X-Token": "errado"})[0], 403)
        self.assertEqual(self.req("GET", "/", host="127.0.0.1:1234")[0], 200)

    def test_cabecalhos_e_metodos(self):
        st, _, cab = self.req("GET", "/api/versao")
        self.assertEqual(cab["Cache-Control"], "no-store")
        self.assertEqual(cab["X-Content-Type-Options"], "nosniff")
        self.assertEqual(self.req("DELETE", "/api/state")[0], 404)
        self.assertEqual(self.req("DELETE", "/qualquer")[0], 405)

    def test_json_invalido_e_corpo_grande(self):
        self.assertEqual(self.req("POST", "/api/acao", bruto=b"{nao")[0], 400)
        self.assertEqual(self.req("POST", "/api/acao", cab={"Content-Length": "2000000"}, bruto=b"{}")[0], 413)  # recusa sem ler o corpo
        self.assertEqual(self.req("POST", "/api/acao", cab={"Content-Length": "abc"}, bruto=b"{}")[0], 400)
        self.assertEqual(self.req("POST", "/api/acao", cab={"Content-Length": "-1"}, bruto=b"{}")[0], 400)  # negativo não pode travar a leitura


class Paginas(Base):
    def test_spa_injeta_token_e_serve_qualquer_rota_do_app(self):
        for rota in ("/", "/sprint", "/tarefa/a1", "/tarefas/enviadas?x=1"):
            st, html, cab = self.req("GET", rota, token=False)
            self.assertEqual(st, 200, rota)
            self.assertIn(f'TOKEN="{self.srv.token}"', html)
            self.assertNotIn("__TOKEN__", html)
            self.assertTrue(cab["Content-Type"].startswith("text/html"))

    def test_estatico_e_travessia_de_pasta(self):
        st, js, cab = self.req("GET", "/web/app.js", token=False)
        self.assertEqual((st, js), (200, "console.log(1)"))
        self.assertIn("javascript", cab["Content-Type"])
        self.assertTrue(self.req("GET", "/web/base.css", token=False)[2]["Content-Type"].startswith("text/css"))
        for ruim in ("/web/../segredo.txt", "/web/%2e%2e/segredo.txt", "/web/..%2fsegredo.txt", "/web/nao-existe.js", "/web/"):
            st, corpo, _ = self.req("GET", ruim, token=False)
            self.assertEqual(st, 404, ruim)
            self.assertNotIn("nao-pode-vazar", str(corpo))


class Api(Base):
    def test_quadro_publico(self):
        st, q, _ = self.req("GET", "/api/quadro")
        self.assertEqual(st, 200)
        self.assertEqual(q["nome"], "Teste")
        self.assertNotIn("adaptador", q)
        self.assertNotIn("porta", q)

    def test_estado_com_chips_visao_e_filtros(self):
        st, d, _ = self.req("GET", "/api/state")
        self.assertEqual(st, 200)
        c1 = next(c for c in d["cartoes"] if c["id"] == "1")
        self.assertEqual(c1["_chips"], [{"texto": "fila", "tom": "neutro", "campo": "etapa"}, {"texto": "sem evento", "tom": "aviso"}])
        self.assertEqual(next(c for c in d["cartoes"] if c["id"] == "2")["_chips"], [{"texto": "fila", "tom": "neutro", "campo": "etapa"}])
        self.assertEqual(d["indicadores"], [{"rotulo": "x", "valor": 1}])
        st, d, _ = self.req("GET", "/api/state?visao=enviadas")
        self.assertEqual([c["id"] for c in d["cartoes"]], ["1", "3"])
        st, d, _ = self.req("GET", "/api/state?etapa=fila&prio=2")
        self.assertEqual([c["id"] for c in d["cartoes"]], ["2"])
        st, d, _ = self.req("GET", "/api/state?status=queued")  # campo fora de 'filtros' é ignorado
        self.assertEqual(len(d["cartoes"]), 3)
        self.assertEqual(self.req("GET", "/api/state?visao=inexistente")[0], 400)

    def test_detalhe_e_comandos(self):
        self.assertEqual(self.req("GET", "/api/detalhe?id=1")[1], {"detalhe": "# detalhe 1"})
        self.assertEqual(self.req("GET", "/api/detalhe?id=99")[0], 404)
        self.assertEqual(self.req("GET", "/api/cmd?nome=painel")[1], {"saida": "saída do painel"})
        self.assertEqual(self.req("GET", "/api/cmd?nome=rm")[0], 404)

    def test_acoes_lista_fechada_erro_do_usuario_e_erro_interno(self):
        v0 = self.req("GET", "/api/versao")[1]["versao"]
        st, r, _ = self.req("POST", "/api/acao", {"nome": "mover", "dados": {"id": "1"}})
        self.assertEqual((st, r), (200, {"ok": True, "id": "1"}))
        self.assertNotEqual(self.req("GET", "/api/versao")[1]["versao"], v0)  # versão muda com os dados
        self.assertEqual(self.req("POST", "/api/acao", {"nome": "mover", "dados": {"id": "zz"}})[:2], (400, {"erro": "id inválido"}))
        self.assertEqual(self.req("POST", "/api/acao", {"nome": "quebra"})[:2], (400, {"erro": "não pode"}))
        self.assertEqual(self.req("POST", "/api/acao", {"nome": "nula"})[1], {"ok": True})
        self.assertEqual(self.req("POST", "/api/acao", {"nome": "apagar-tudo"})[0], 404)
        self.assertEqual(self.req("POST", "/api/acao", {"nome": "mover", "dados": [1]})[0], 400)
        st, r, _ = self.req("POST", "/api/acao", {"nome": "explode"})
        self.assertEqual(st, 500)
        self.assertNotIn("segredo-interno", json.dumps(r))  # não vaza detalhe do erro


class AppEIndex(unittest.TestCase):
    """Ativos do quadro em /app/, página própria e rotas extras do adaptador."""

    @classmethod
    def setUpClass(cls):
        raiz = tempfile.mkdtemp()
        cls.web, cls.app = os.path.join(raiz, "web"), os.path.join(raiz, "app")
        os.mkdir(cls.web)
        os.mkdir(cls.app)
        open(os.path.join(raiz, "segredo.txt"), "w").write("nao-pode-vazar")
        open(os.path.join(cls.web, "core.js"), "w").write("// core")
        open(os.path.join(cls.app, "quadro.js"), "w").write("// quadro")
        cls.pag = os.path.join(raiz, "pagina.html")
        open(cls.pag, "w").write('<script>const TOKEN="__TOKEN__"</script><!--minha pagina-->')
        ad = Falso()
        ad.rotas = {("GET", "/api/extra"): lambda q, c: {"extra": True}}
        cls.srv = Servidor(Q.Quadro(QUADRO), ad, porta=0, web_dir=cls.web, app_dir=cls.app, index=cls.pag).iniciar()

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()

    def get(self, caminho, token=False):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.porta, timeout=10)
        h = {"Host": "localhost"}
        if token:
            h["X-Token"] = self.srv.token
        c.request("GET", caminho, headers=h)
        r = c.getresponse()
        return r.status, r.read().decode()

    def test_pagina_propria_e_ativos_do_nucleo_e_do_quadro(self):
        st, html = self.get("/qualquer")
        self.assertEqual(st, 200)
        self.assertIn("minha pagina", html)
        self.assertIn(self.srv.token, html)
        self.assertEqual(self.get("/web/core.js"), (200, "// core"))
        self.assertEqual(self.get("/app/quadro.js"), (200, "// quadro"))
        self.assertEqual(self.get("/app/core.js")[0], 404)  # cada prefixo só enxerga a sua pasta
        self.assertEqual(self.get("/web/quadro.js")[0], 404)

    def test_travessia_de_pasta_em_app(self):
        for ruim in ("/app/../segredo.txt", "/app/%2e%2e/segredo.txt", "/app/..%2fsegredo.txt"):
            st, corpo = self.get(ruim)
            self.assertEqual(st, 404, ruim)
            self.assertNotIn("nao-pode-vazar", corpo)

    def test_rota_extra_do_adaptador_exige_token(self):
        self.assertEqual(self.get("/api/extra")[0], 403)
        self.assertEqual(self.get("/api/extra", token=True), (200, '{"extra": true}'))

    def test_sem_app_dir_o_prefixo_app_nao_serve(self):
        s = Servidor(Q.Quadro(QUADRO), Falso(), porta=0, web_dir=self.web).iniciar()
        self.addCleanup(s.parar)
        c = http.client.HTTPConnection("127.0.0.1", s.porta)
        c.request("GET", "/app/quadro.js", headers={"Host": "localhost"})
        self.assertEqual(c.getresponse().status, 404)


class Desfazer(unittest.TestCase):
    def _chama(self, ativo):
        ad = Falso()
        chamadas = []
        ad.desfazer = lambda: (chamadas.append(1), {"saida": "desfeito"})[1]
        d = dict(QUADRO, desfazer=True) if ativo else dict(QUADRO)
        s = Servidor(Q.Quadro(d), ad, porta=0).iniciar()
        self.addCleanup(s.parar)
        c = http.client.HTTPConnection("127.0.0.1", s.porta)
        c.request("POST", "/api/desfazer", body=b"{}", headers={"Host": "localhost", "X-Token": s.token})
        r = c.getresponse()
        return r.status, json.loads(r.read().decode()), chamadas

    def test_rota_so_existe_com_desfazer_no_quadro(self):
        st, r, ch = self._chama(True)
        self.assertEqual((st, r, len(ch)), (200, {"saida": "desfeito"}, 1))
        self.assertEqual(self._chama(False)[0], 404)

    def test_rota_refazer_so_existe_com_desfazer_no_quadro(self):
        for ativo, esperado in ((True, 200), (False, 404)):
            ad = Falso()
            ad.refazer = lambda: {"saida": "refeito"}
            d = dict(QUADRO, desfazer=True) if ativo else dict(QUADRO)
            s = Servidor(Q.Quadro(d), ad, porta=0).iniciar()
            self.addCleanup(s.parar)
            c = http.client.HTTPConnection("127.0.0.1", s.porta)
            c.request("POST", "/api/refazer", body=b"{}", headers={"Host": "localhost", "X-Token": s.token})
            self.assertEqual(c.getresponse().status, esperado)

    def test_erro_de_acao_vira_400(self):
        ad = Falso()
        s = Servidor(Q.Quadro(dict(QUADRO, desfazer=True)), ad, porta=0).iniciar()  # o contrato padrão levanta ErroAcao
        self.addCleanup(s.parar)
        c = http.client.HTTPConnection("127.0.0.1", s.porta)
        c.request("POST", "/api/desfazer", body=b"{}", headers={"Host": "localhost", "X-Token": s.token})
        r = c.getresponse()
        self.assertEqual((r.status, json.loads(r.read().decode())), (400, {"erro": "este quadro não sabe desfazer"}))


class Filtro(unittest.TestCase):
    def test_quadro_filtrado_permanentemente(self):
        d = dict(QUADRO, filtro={"etapa": "fila"})
        s = Servidor(Q.Quadro(d), Falso(), porta=0, web_dir=Base.__dict__.get("web") or tempfile.mkdtemp()).iniciar()
        self.addCleanup(s.parar)
        c = http.client.HTTPConnection("127.0.0.1", s.porta)
        c.request("GET", "/api/state", headers={"Host": "localhost", "X-Token": s.token})
        ids = [x["id"] for x in json.loads(c.getresponse().read())["cartoes"]]
        self.assertEqual(ids, ["1", "2"])


if __name__ == "__main__":
    unittest.main()
