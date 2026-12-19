"""Servidor HTTP local de um quadro (só 127.0.0.1). Tabela de rotas, token por execução, checagem de Host, no-store,
erros sempre em JSON, estático seguro e SPA. Quem fala com os dados é o adaptador (quadro.Adaptador)."""
import json
import mimetypes
import os
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import aprovacao as A
from . import quadro as Q

WEB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
LIMITE_CORPO = 1_000_000
HOSTS = ("localhost", "127.0.0.1")


class Resposta(Exception):
    def __init__(self, codigo, corpo):
        self.codigo, self.corpo = codigo, corpo


def _erro(codigo, msg):
    return Resposta(codigo, {"erro": msg})


class Servidor:
    def __init__(self, quadro, adaptador, porta=None, web_dir=WEB, app_dir=None, index=None):
        """web_dir: ativos do núcleo (/web/...). app_dir: ativos do quadro (/app/...). index: página do quadro
        (padrão: web_dir/index.html); o texto __TOKEN__ é trocado pelo token."""
        self.quadro, self.adaptador = quadro, adaptador
        self.porta = quadro.porta if porta is None else porta
        self.web_dir = os.path.realpath(web_dir)
        self.app_dir = os.path.realpath(app_dir) if app_dir else None
        self.index = index or os.path.join(self.web_dir, "index.html")
        self.token = secrets.token_urlsafe(24)
        self.prefixo = ""   # "/q/<id>" quando este quadro vive dentro de um servidor com vários quadros (multi.py)
        self.quadros = []   # abas de projeto mostradas no cabeçalho: [{id, nome, prefixo}] (vazio = quadro único)
        self._httpd = None
        self._thread = None
        # tabela de rotas da API: (método, caminho) -> função(self, consulta, corpo) -> objeto JSON
        self.rotas = {
            ("GET", "/api/quadro"): self._r_quadro,
            ("GET", "/api/versao"): self._r_versao,
            ("GET", "/api/state"): self._r_estado,
            ("GET", "/api/detalhe"): self._r_detalhe,
            ("GET", "/api/painel"): self._r_painel,
            ("GET", "/api/historico"): self._r_historico,
            ("GET", "/api/cmd"): self._r_cmd,
            ("POST", "/api/acao"): self._r_acao,
        }
        if quadro.dados.get("desfazer"):
            self.rotas[("POST", "/api/desfazer")] = self._r_desfazer
            self.rotas[("POST", "/api/refazer")] = self._r_refazer
        if quadro.dados.get("aprovacao"):
            self.rotas[("GET", "/api/rascunho")] = self._r_rascunho_ler
            self.rotas[("POST", "/api/rascunho")] = self._r_rascunho_acao
        self.rotas.update(getattr(adaptador, "rotas", None) or {})  # rotas extras do adaptador: {(método, caminho): fn(consulta, corpo)}

    # ---------------------------------------------------------------- rotas
    def _r_quadro(self, q, corpo):
        return self.quadro.publico()

    def _r_versao(self, q, corpo):
        return {"versao": str(self.adaptador.versao())}

    def _r_estado(self, q, corpo):
        pedido = {k: v[0] for k, v in q.items()}
        visao = pedido.get("visao", "")
        if visao and visao not in self.quadro.visoes:
            raise _erro(400, f"visão desconhecida: {visao}")
        est = self.adaptador.estado(pedido)
        cartoes = Q.filtrar(est.get("cartoes", []), self.quadro.filtro)
        if visao:
            v = self.quadro.visoes[visao]
            cartoes = Q.filtrar(cartoes, v.get("filtro"))
            cartoes = Q.ordenar(cartoes, v.get("ordenar", []))
        filtros = {k: pedido[k] for k in self.quadro.filtros if k in pedido}
        cartoes = Q.filtrar(cartoes, filtros)
        saida = dict(est)
        saida["cartoes"] = [dict(c, _chips=self.quadro.chips_de(c), _botoes=self.quadro.botoes_de(c), _campos=self.quadro.campos_de(c)) for c in cartoes]
        saida["versao"] = str(self.adaptador.versao())
        return saida

    def _r_painel(self, q, corpo):
        visao = (q.get("visao") or [""])[0]
        if visao not in self.quadro.visoes:
            raise _erro(400, f"visão desconhecida: {visao}")
        p = self.quadro.painel_lateral(visao, self.adaptador.estado({"visao": visao}), self.adaptador)
        if p is None:
            raise _erro(404, "esta visão não tem painel lateral")
        return p

    def _r_historico(self, q, corpo):
        id = (q.get("id") or [""])[0]
        if self.adaptador.detalhe(id) is None:
            raise _erro(404, "id não encontrado")
        try:
            limite = max(1, min(int((q.get("limite") or ["8"])[0]), 50))
        except ValueError:
            raise _erro(400, "limite inválido")
        return {"itens": [{"texto": str(x.get("texto", "")), "quando": str(x.get("quando", ""))} for x in self.adaptador.historico(id, limite)]}

    def _r_detalhe(self, q, corpo):
        texto = self.adaptador.detalhe((q.get("id") or [""])[0])
        if texto is None:
            raise _erro(404, "id não encontrado")
        return {"detalhe": texto}

    def _r_cmd(self, q, corpo):
        nome = (q.get("nome") or [""])[0]
        fn = self.adaptador.comandos.get(nome) if nome in self.quadro.comandos else None
        if fn is None:
            raise _erro(404, "comando desconhecido")  # lista fechada: só o que está no quadro.json
        return {"saida": str(fn())}

    def _r_acao(self, q, corpo):
        nome = corpo.get("nome") if isinstance(corpo, dict) else None
        fn = self.adaptador.acoes.get(nome) if nome in self.quadro.acoes else None
        if fn is None:
            raise _erro(404, "ação desconhecida")  # lista fechada: nada vem do cliente
        dados = corpo.get("dados", {})
        if not isinstance(dados, dict):
            raise _erro(400, "dados deve ser um objeto")
        try:
            return fn(dados) or {"ok": True}
        except Q.ErroAcao as e:
            raise _erro(400, str(e))

    def _r_desfazer(self, q, corpo):
        try:
            return self.adaptador.desfazer() or {"ok": True}
        except Q.ErroAcao as e:
            raise _erro(400, str(e))

    def _r_refazer(self, q, corpo):
        try:
            return self.adaptador.refazer() or {"ok": True}
        except Q.ErroAcao as e:
            raise _erro(400, str(e))

    def _arquivo(self, id, i=0):
        try:
            caminho = self.adaptador.arquivos_aprovaveis(str(id or ""))[int(i or 0)]
        except (IndexError, ValueError, TypeError):
            caminho = None
        if not caminho or not os.path.isfile(caminho):
            raise _erro(404, "este cartão não tem rascunho")
        return caminho

    def _r_rascunho_ler(self, q, corpo):
        id, i = (q.get("id") or [""])[0], (q.get("i") or ["0"])[0]
        r = A.ler(self._arquivo(id, i))
        todos = [c for c in self.adaptador.arquivos_aprovaveis(str(id)) if os.path.isfile(c)]
        r["nomes"], r["pendentes"] = [os.path.basename(c) for c in todos], [A.ler(c)["pendente"] for c in todos]
        return r

    def _r_rascunho_acao(self, q, corpo):
        if not isinstance(corpo, dict):
            raise _erro(400, "corpo inválido")
        id, op = corpo.get("id"), corpo.get("op")
        caminho = self._arquivo(id, corpo.get("i"))
        marcar = self.quadro.dados["aprovacao"].get("marcar", True)
        if op == "salvar":
            r = A.salvar(caminho, corpo.get("corpo"), marcar)
            if "erro" in r:
                raise _erro(400, r["erro"])
            return r
        if op == "aprovar":
            r = A.aprovar(caminho, marcar)
            r.update(self.adaptador.ao_aprovar(str(id), caminho) or {})
            return r
        if op == "ajustar":
            r = A.pedir_ajuste(caminho, corpo.get("obs"), marcar)
            r.update(self.adaptador.ao_ajustar(str(id), r["obs"]) or {})
            return r
        raise _erro(400, "op deve ser salvar, aprovar ou ajustar")

    # ---------------------------------------------------------------- página e estático
    def pagina(self):
        with open(self.index, encoding="utf-8") as f:
            texto = f.read()
        abas = json.dumps(self.quadros, ensure_ascii=False).replace("<", "\\u003c")  # nunca fecha o <script>
        return texto.replace("__TOKEN__", self.token).replace("__BASE__", self.prefixo).replace("__QUADROS__", abas)

    def estatico(self, caminho):
        """/web/<arquivo> (núcleo) e /app/<arquivo> (quadro). Só arquivos dentro da respectiva pasta."""
        if caminho.startswith("/web/"):
            raiz, rel = self.web_dir, caminho[len("/web/"):]
        elif caminho.startswith("/app/") and self.app_dir:
            raiz, rel = self.app_dir, caminho[len("/app/"):]
        else:
            return None
        real = os.path.realpath(os.path.join(raiz, rel))
        if not real.startswith(raiz + os.sep) or not os.path.isfile(real):
            return None
        tipo = mimetypes.guess_type(real)[0] or "application/octet-stream"
        with open(real, "rb") as f:
            return f.read(), tipo + ("; charset=utf-8" if tipo.startswith("text/") or tipo.endswith("javascript") else "")

    # ---------------------------------------------------------------- HTTP
    def _handler(self, resolver=None):
        """resolver(caminho_com_consulta) -> (Servidor, caminho_sem_prefixo): usado por multi.py para despachar por quadro."""
        padrao = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _enviar(self, codigo, corpo, tipo="application/json; charset=utf-8"):
                b = corpo if isinstance(corpo, bytes) else (corpo if isinstance(corpo, str) else json.dumps(corpo)).encode("utf-8")
                self.send_response(codigo)
                self.send_header("Content-Type", tipo)
                self.send_header("Content-Length", str(len(b)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.end_headers()
                self.wfile.write(b)

            def _host_ok(self):  # bloqueia DNS rebinding
                return self.headers.get("Host", "").rsplit(":", 1)[0] in HOSTS

            def _token_ok(self, srv):  # bloqueia páginas de outros sites (CSRF)
                return secrets.compare_digest(self.headers.get("X-Token", ""), srv.token)

            def _tratar(self, metodo):
                if not self._host_ok():
                    return self._enviar(403, {"erro": "host não permitido"})
                srv, rel = resolver(self.path) if resolver else (padrao, self.path)
                u = urlparse(rel)
                if u.path.startswith("/api/"):
                    if not self._token_ok(srv):
                        return self._enviar(403, {"erro": "token inválido: recarregue a página"})
                    fn = srv.rotas.get((metodo, u.path))
                    if fn is None:
                        return self._enviar(404, {"erro": "não encontrado"})
                    corpo = {}
                    if metodo == "POST":
                        try:
                            n = int(self.headers.get("Content-Length", 0))
                        except ValueError:
                            return self._enviar(400, {"erro": "Content-Length inválido"})
                        if n < 0:
                            return self._enviar(400, {"erro": "Content-Length inválido"})
                        if n > LIMITE_CORPO:
                            return self._enviar(413, {"erro": "corpo grande demais"})
                        try:
                            corpo = json.loads(self.rfile.read(n) or b"{}")
                        except ValueError:
                            return self._enviar(400, {"erro": "json inválido"})
                    try:
                        return self._enviar(200, fn(parse_qs(u.query), corpo))
                    except Resposta as r:
                        return self._enviar(r.codigo, r.corpo)
                    except Exception as e:  # erro do adaptador: não vaza traceback
                        return self._enviar(500, {"erro": f"erro interno: {type(e).__name__}"})
                if metodo != "GET":
                    return self._enviar(405, {"erro": "método não permitido"})
                if u.path.startswith(("/web/", "/app/")):
                    r = srv.estatico(u.path)
                    return self._enviar(200, r[0], r[1]) if r else self._enviar(404, {"erro": "não encontrado"})
                return self._enviar(200, srv.pagina(), "text/html; charset=utf-8")  # rotas do app (a página lê a URL)

            def do_GET(self):
                self._tratar("GET")

            def do_POST(self):
                self._tratar("POST")

            def do_PUT(self):
                self._tratar("PUT")

            def do_DELETE(self):
                self._tratar("DELETE")

        return H

    def iniciar(self):
        """Sobe em segundo plano (testes e uso embutido). porta=0 escolhe uma livre; self.porta fica com a real."""
        self._httpd = ThreadingHTTPServer(("127.0.0.1", self.porta), self._handler())
        self.porta = self._httpd.server_address[1]
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        return self

    def parar(self):
        if self._httpd:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None

    def servir_para_sempre(self):
        self._httpd = ThreadingHTTPServer(("127.0.0.1", self.porta), self._handler())
        self._httpd.serve_forever()
