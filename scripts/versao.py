#!/usr/bin/env python3
"""Versionamento do kanban-core (regras em VERSIONAMENTO.md).
  versao.py check              coerência entre __version__, README, CHANGELOG e tags
  versao.py liberar X.Y.Z      testes, atualiza __version__/README/CHANGELOG, commit e tag (sem push)"""
import datetime
import os
import re
import subprocess
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INIT, README, LOG = (os.path.join(RAIZ, p) for p in ("kanban_core/__init__.py", "README.md", "CHANGELOG.md"))
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")


def ler(p):
    return open(p, encoding="utf-8").read()


def git(*a, ok=False):
    r = subprocess.run(["git", "-C", RAIZ, *a], capture_output=True, text=True)
    if r.returncode and not ok:
        sys.exit("git %s: %s" % (" ".join(a), r.stderr.strip()))
    return r.stdout.strip()


def versao_atual():
    return re.search(r'__version__ = "([^"]+)"', ler(INIT)).group(1)


def tupla(v):
    return tuple(int(p) for p in v.split("."))


def ultima_tag():
    tags = [t[1:] for t in git("tag", "-l", "v*").split() if SEMVER.match(t[1:])]
    return max(tags, key=tupla) if tags else None


def problemas(antes_da_tag=False):
    v, ps = versao_atual(), []
    if not SEMVER.match(v):
        ps.append("__version__ inválida: %s" % v)
    if "Versão: %s" % v not in ler(README):
        ps.append("README não cita 'Versão: %s'" % v)
    cab = re.findall(r"(?m)^## (\d+\.\d+\.\d+)\b", ler(LOG))
    if not cab or cab[0] != v:
        ps.append("topo do CHANGELOG (%s) difere de __version__ (%s)" % (cab[0] if cab else "nenhum", v))
    if "## Não lançado" not in ler(LOG):
        ps.append("CHANGELOG sem a seção '## Não lançado'")
    tag = ultima_tag()
    if not antes_da_tag and tag and tupla(tag) != tupla(v):  # ao liberar, a tag nova ainda não existe
        ps.append("última tag v%s difere de __version__ %s" % (tag, v))
    return ps


def aviso_depois_da_tag():
    tag = ultima_tag()
    n = git("rev-list", "--count", "v%s..HEAD" % tag, ok=True) if tag else "?"
    return "%s commit(s) depois de v%s (acumulam em 'Não lançado')" % (n, tag) if n not in ("0", "?") else ""


def check(antes_da_tag=False):
    ps = problemas(antes_da_tag)
    for p in ps:
        print("ERRO:", p)
    a = aviso_depois_da_tag()
    if a:
        print("aviso:", a)
    print("check:", "ok" if not ps else "FALHOU", "(versão %s)" % versao_atual())
    return 1 if ps else 0


def liberar(nova):
    if not SEMVER.match(nova):
        sys.exit("use X.Y.Z")
    atual = versao_atual()
    if tupla(nova) <= tupla(atual):
        sys.exit("a versão deve subir (atual %s)" % atual)
    if git("status", "--porcelain"):
        sys.exit("árvore suja: faça commit antes de liberar")
    log = ler(LOG)
    m = re.search(r"## Não lançado\n(.*?)(?=\n## \d)", log, re.S)
    if not m or not re.search(r"(?m)^- ", m.group(1)):
        sys.exit("a seção 'Não lançado' do CHANGELOG está vazia")
    r = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", "."], cwd=RAIZ)
    if r.returncode:
        sys.exit("testes do núcleo falharam; nada foi alterado")
    corpo = m.group(1).strip("\n")
    nova_secao = "## Não lançado\n\n## %s — %s\n%s\n" % (nova, datetime.date.today().isoformat(), corpo)
    # ler antes de abrir para escrita: open(..., "w") zera o arquivo e a leitura depois devolveria vazio
    novos = {LOG: log.replace(m.group(0), nova_secao, 1),
             INIT: re.sub(r'__version__ = "[^"]+"', '__version__ = "%s"' % nova, ler(INIT), 1),
             README: re.sub(r"Versão: \d+\.\d+\.\d+", "Versão: %s" % nova, ler(README), 1)}
    for caminho, texto in novos.items():
        with open(caminho, "w", encoding="utf-8") as f:
            f.write(texto)
    if check(antes_da_tag=True):
        sys.exit("coerência falhou depois da edição; revise o diff (git diff)")
    git("add", "-A")
    git("commit", "-m", "kanban-core %s" % nova)
    git("tag", "-a", "v%s" % nova, "-m", "kanban-core %s" % nova)
    print("liberada v%s (commit e tag locais). Push: git push && git push --tags." % nova)
    print("Lembre: rodar os testes dos consumidores e reiniciar os servidores (VERSIONAMENTO.md).")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["check"]:
        sys.exit(check())
    if a[:1] == ["liberar"] and len(a) == 2:
        liberar(a[1])
    else:
        sys.exit(__doc__)
