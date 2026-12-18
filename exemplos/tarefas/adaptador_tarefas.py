"""Adaptador de exemplo: cartões num tarefas.json ao lado deste arquivo.
O núcleo cuida de HTTP, filtros, visões e chips; aqui só entram os dados e a ação "mover"."""
import os

from kanban_core import armazenamento as A
from kanban_core import quadro as Q

ARQUIVO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tarefas.json")
STATUS = ("a-fazer", "fazendo", "feito")


class Tarefas(Q.Adaptador):
    def __init__(self, arquivo=ARQUIVO):
        self.arquivo = arquivo
        self.acoes = {"mover": self.mover}

    def estado(self, filtros):
        return {"cartoes": A.ler_json(self.arquivo)}

    def versao(self):
        # muda quando o arquivo muda: o navegador só redesenha nesse caso
        return str(os.stat(self.arquivo).st_mtime_ns)

    def detalhe(self, id):
        for c in A.ler_json(self.arquivo):
            if c["id"] == id:
                return "# %s\n\nStatus: %s" % (c["titulo"], c["status"])
        return None

    def mover(self, dados):
        if dados.get("para") not in STATUS:
            raise Q.ErroAcao("status inválido")

        def alterar(cartoes):
            for c in cartoes:
                if c["id"] == dados.get("id"):
                    c["status"] = dados["para"]
                    return
            raise Q.ErroAcao("cartão não encontrado")

        A.atualizar_json(self.arquivo, alterar)
        return {"ok": True}


def criar(quadro):
    return Tarefas()
