"""Vários quadros em um só servidor (uma porta). O primeiro quadro responde na raiz (/); os demais em /q/<id>/ (a página, a API e as
rotas do app). Cada quadro mantém o próprio token, adaptador e quadro.json; a interface de /web/ é a mesma. O cabeçalho ganha abas de projeto."""
import importlib
import re
import sys
from http.server import ThreadingHTTPServer

from . import quadro as Q
from .servidor import Servidor

ID_OK = re.compile(r"^[a-z0-9][a-z0-9-]*$")


class Multi:
    def __init__(self, servidores, porta):
        """servidores: lista de Servidor; o primeiro é o padrão (prefixo vazio). Cada um precisa de um quadro.id único e simples."""
        if not servidores:
            raise ValueError("Multi precisa de ao menos um quadro")
        self.servidores, self.porta = list(servidores), porta
        ids = [s.quadro.id for s in self.servidores]
        if len(set(ids)) != len(ids):
            raise ValueError("ids de quadro repetidos: %s" % ids)
        for i, s in enumerate(self.servidores):
            if i and not ID_OK.match(s.quadro.id):
                raise ValueError("id de quadro inválido para a URL: %r" % s.quadro.id)
            s.prefixo = "" if i == 0 else "/q/" + s.quadro.id
        abas = [{"id": s.quadro.id, "nome": s.quadro.nome, "prefixo": s.prefixo} for s in self.servidores]
        for s in self.servidores:
            s.quadros = abas if len(abas) > 1 else []
        self._httpd = None
        self._thread = None

    def resolver(self, caminho):
        """Devolve (servidor, caminho sem o prefixo do quadro). Fora de /q/<id> vale o quadro padrão."""
        limpo = caminho.split("?", 1)[0]
        for s in self.servidores[1:]:
            if limpo == s.prefixo or limpo.startswith(s.prefixo + "/"):
                resto = caminho[len(s.prefixo):]
                return s, (resto if resto.startswith(("/", "?")) else "/" + resto)
        return self.servidores[0], caminho

    def iniciar(self):
        """Sobe em segundo plano (testes). porta=0 escolhe uma livre; self.porta fica com a real."""
        import threading
        self._httpd = ThreadingHTTPServer(("127.0.0.1", self.porta), self.servidores[0]._handler(self.resolver))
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
        self._httpd = ThreadingHTTPServer(("127.0.0.1", self.porta), self.servidores[0]._handler(self.resolver))
        self._httpd.serve_forever()


def servidor_de(quadro_json, caminhos=(), bases=None, porta=None):
    """Monta o Servidor de um quadro a partir do seu quadro.json: o adaptador é o módulo `adaptador` do quadro, com criar(quadro)."""
    for c in caminhos:
        if str(c) not in sys.path:
            sys.path.append(str(c))  # no fim: o quadro não pode esconder módulos de quem hospeda o servidor
    q = Q.carregar(quadro_json, bases)
    return Servidor(q, importlib.import_module(q.adaptador).criar(q), porta=porta)


def redirecionar(porta_antiga, destino):
    """Mantém uma porta antiga viva só para redirecionar (GET/HEAD) ao novo endereço: destino = 'http://localhost:8765/q/vagas'.
    Devolve o servidor (já em segundo plano) ou None se a porta estiver ocupada (o quadro antigo ainda rodando, por exemplo)."""
    import threading
    from http.server import BaseHTTPRequestHandler

    class R(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _ir(self):
            self.send_response(302)
            self.send_header("Location", destino.rstrip("/") + (self.path if self.path.startswith("/") else "/" + self.path))
            self.send_header("Content-Length", "0")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()

        do_GET = do_HEAD = _ir

        def _nao(self):
            self.send_error(405)

        do_POST = do_PUT = do_DELETE = _nao

    try:
        httpd = ThreadingHTTPServer(("127.0.0.1", porta_antiga), R)
    except OSError:
        return None
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd
