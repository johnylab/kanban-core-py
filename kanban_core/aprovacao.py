"""Aprovação de rascunhos: um arquivo .md com 'status:' no front matter. Estados: rascunho (pendente), aprovado, ajustar.
Toda gravação é atômica e mantém o front matter. Texto mudado depois de aprovado volta a rascunho e exige novo OK.
Com marcar=False o arquivo não recebe 'status' (o quadro só dispara o gancho): útil para arquivos de projetos de terceiros."""
import os
import re
from datetime import date

from . import armazenamento

PENDENTE = ("rascunho", "aguardando", "pronto")
LIMITE = 60000
_FM = re.compile(r"---\n(.*?)\n---\n", re.S)


def separar(txt):
    """(front matter como dict, corpo, bloco do front matter com os delimitadores ou '')."""
    m = _FM.match(txt)
    fm = {}
    if m:
        for ln in m.group(1).splitlines():
            if ":" in ln:
                k, v = ln.split(":", 1)
                fm[k.strip()] = v.strip()
    return fm, (txt[m.end():] if m else txt), (m.group(0) if m else "")


def _ler_txt(caminho):
    with open(caminho, encoding="utf-8") as f:
        return f.read()


def ler(caminho):
    fm, corpo, _ = separar(_ler_txt(caminho))
    st = fm.get("status", "")
    return {"arquivo": os.path.basename(caminho), "fm": fm, "corpo": corpo.strip(), "status": st,
            "pendente": (not st) or st.lower().startswith(PENDENTE)}


def _cab_com_status(cab, novo):
    """Troca (ou cria) a linha 'status:' num bloco de front matter."""
    if re.search(r"(?m)^status:", cab):
        return re.sub(r"(?m)^status:.*$", lambda _m: "status: " + novo, cab, count=1)
    return cab[:-len("---\n")] + "status: %s\n---\n" % novo


def _com_status(txt, novo):
    fm, corpo, cab = separar(txt)
    if not cab:
        return "---\nstatus: %s\n---\n%s" % (novo, txt)
    return _cab_com_status(cab, novo) + corpo


def _gravar(caminho, txt):
    armazenamento.gravar_atomico(caminho, lambda f: f.write(txt))


def salvar(caminho, corpo, marcar=True):
    """Grava o texto novo mantendo o front matter. Devolve {"ok", "igual"?, "voltou_a_rascunho"?}."""
    if not isinstance(corpo, str) or len(corpo) > LIMITE:
        return {"erro": "texto inválido ou grande demais"}
    txt = _ler_txt(caminho)
    fm, antigo, cab = separar(txt)
    novo = corpo.strip("\n") + "\n"
    if not cab:
        _gravar(caminho, novo)
        return {"ok": True}
    if novo.strip() == antigo.strip():
        return {"ok": True, "igual": True}
    sep = "\n" if antigo.startswith("\n") else ""
    st = fm.get("status", "")
    voltou = bool(marcar and st and not st.lower().startswith(PENDENTE))
    if voltou:
        cab = _cab_com_status(cab, "rascunho — editado no kanban, aguarda novo OK")
    _gravar(caminho, cab + sep + novo)
    return {"ok": True, "voltou_a_rascunho": voltou}


def aprovar(caminho, marcar=True):
    if marcar:
        _gravar(caminho, _com_status(_ler_txt(caminho), "aprovado " + date.today().isoformat()))
    return {"ok": True}


def pedir_ajuste(caminho, obs, marcar=True):
    obs = " ".join(str(obs or "").split())[:300]
    if marcar:
        _gravar(caminho, _com_status(_ler_txt(caminho), "ajustar — " + obs if obs else "ajustar"))
    return {"ok": True, "obs": obs}
