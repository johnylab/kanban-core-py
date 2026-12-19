#!/usr/bin/env python3
"""Espelho público: este repositório (kanban-core) é a única fonte do código; o kanban-core-py é só uma cópia publicável.
  espelhar.py check [destino]   diz o que difere do espelho (código 1 se houver diferença)
  espelhar.py aplicar [destino] copia os arquivos versionados para o espelho (sem commit nem push; quem publica é o João)
destino padrão: ../kanban-core-py. Só o trecho de instalação do README difere entre os dois."""
import os
import subprocess
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORIGEM_README = ("    git clone <endereço do repositório> kanban-core\n    cd kanban-core\n",
                 "    git clone https://github.com/johnylab/kanban-core-py.git\n    cd kanban-core-py\n")


def arquivos():
    saida = subprocess.run(["git", "-C", RAIZ, "ls-files"], capture_output=True, text=True, check=True).stdout
    return [p for p in saida.splitlines() if p]


def conteudo_para_espelho(rel):
    dados = open(os.path.join(RAIZ, rel), "rb").read()
    if rel == "README.md":
        txt = dados.decode("utf-8")
        if ORIGEM_README[0] not in txt:
            sys.exit("README.md: trecho de instalação mudou; ajuste ORIGEM_README em scripts/espelhar.py")
        dados = txt.replace(*ORIGEM_README).encode("utf-8")
    return dados


def diferencas(destino):
    """Lista (arquivo, motivo) do que difere: ausente, diferente ou sobrando no espelho."""
    diff = []
    origem = arquivos()
    for rel in origem:
        alvo = os.path.join(destino, rel)
        if not os.path.isfile(alvo):
            diff.append((rel, "falta no espelho"))
        elif open(alvo, "rb").read() != conteudo_para_espelho(rel):
            diff.append((rel, "difere"))
    sobras = subprocess.run(["git", "-C", destino, "ls-files"], capture_output=True, text=True).stdout.splitlines()
    diff += [(rel, "só existe no espelho") for rel in sobras if rel and rel not in origem and not rel.startswith(".git")]
    return diff


def aplicar(destino):
    for rel, motivo in diferencas(destino):
        alvo = os.path.join(destino, rel)
        if motivo == "só existe no espelho":
            continue  # nunca apaga: quem decide é o João
        os.makedirs(os.path.dirname(alvo), exist_ok=True)
        with open(alvo, "wb") as f:
            f.write(conteudo_para_espelho(rel))


def main(a):
    if not a or a[0] not in ("check", "aplicar"):
        print(__doc__)
        return 2
    destino = os.path.abspath(a[1]) if len(a) > 1 else os.path.join(os.path.dirname(RAIZ), "kanban-core-py")
    if not os.path.isdir(os.path.join(destino, ".git")):
        sys.exit("espelho não encontrado em %s" % destino)
    if a[0] == "aplicar":
        aplicar(destino)
    diff = diferencas(destino)
    for rel, motivo in diff:
        print(f"{motivo}: {rel}")
    print("espelho em dia" if not diff else f"{len(diff)} diferença(s)")
    return 1 if (diff and a[0] == "check") else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
