"""Sobe, abre e para o servidor de um quadro (o kanban.py de hoje, genérico). Usa pidfile para o --parar (não faz pkill por nome,
então quadros diferentes nunca se atrapalham)."""
import importlib
import os
import signal
import socket
import subprocess
import sys
import tempfile
import time
import webbrowser

from . import quadro as Q
from .servidor import Servidor


def porta_livre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def no_ar(porta):
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", porta)) == 0


def _pidfile(porta):
    return os.path.join(tempfile.gettempdir(), f"kanban-core-{porta}.pid")


def _pid_vivo(pid):
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    cmd = subprocess.run(["ps", "-p", str(pid), "-o", "command="], capture_output=True, text=True).stdout
    return "kanban_core" in cmd


def pid_do_quadro(porta):
    try:
        pid = int(open(_pidfile(porta)).read().strip())
    except (OSError, ValueError):
        return None
    return pid if _pid_vivo(pid) else None


def parar(porta):
    """Para só o servidor desta porta. Devolve True se havia um para parar."""
    pid = pid_do_quadro(porta)
    if not pid:
        return False
    os.kill(pid, signal.SIGTERM)
    for _ in range(50):
        if not _pid_vivo(pid):
            break
        time.sleep(0.1)
    try:
        os.unlink(_pidfile(porta))
    except OSError:
        pass
    return True


def iniciar(quadro_json, caminhos=(), porta=None, bases=None):
    """Sobe o servidor deste quadro em segundo plano, se ainda não estiver no ar. Devolve a porta."""
    q = Q.carregar(quadro_json, bases)
    porta = porta or q.porta
    if no_ar(porta):
        if pid_do_quadro(porta):
            return porta  # já é este servidor
        raise OSError(f"porta {porta} ocupada por outro programa")
    cmd = [sys.executable, "-m", "kanban_core", "servir", str(quadro_json), "--porta", str(porta)]
    for c in caminhos:
        cmd += ["--caminho", str(c)]
    for nome, arq in (bases or {}).items():
        cmd += ["--base", f"{nome}={arq}"]
    env = dict(os.environ, PYTHONPATH=os.pathsep.join([os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]
                                                      + [p for p in [os.environ.get("PYTHONPATH")] if p]))
    p = subprocess.Popen(cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    with open(_pidfile(porta), "w") as f:
        f.write(str(p.pid))
    for _ in range(100):
        if no_ar(porta):
            return porta
        if p.poll() is not None:
            raise RuntimeError("o servidor do quadro caiu ao iniciar (rode `python -m kanban_core servir ...` para ver o erro)")
        time.sleep(0.1)
    raise RuntimeError("o servidor do quadro não respondeu em 10 s")


def executar(quadro_json, caminhos=(), porta=None, bases=None):
    """Roda o servidor em primeiro plano (processo do `servir`). O adaptador é o módulo 'adaptador' do quadro com criar(quadro)."""
    for c in caminhos:
        if c not in sys.path:
            sys.path.insert(0, str(c))
    q = Q.carregar(quadro_json, bases)
    mod = importlib.import_module(q.adaptador)
    Servidor(q, mod.criar(q), porta=porta or q.porta).servir_para_sempre()


def main(argv, quadro_json, caminhos=(), bases=None):
    """Ponto de entrada de um kanban.py: [--no-open] [--parar] [--porta N]. Devolve o código de saída."""
    porta = int(argv[argv.index("--porta") + 1]) if "--porta" in argv else None
    q = Q.carregar(quadro_json, bases)
    alvo = porta or q.porta
    if "--parar" in argv:
        print("parado" if parar(alvo) else "não estava rodando")
        return 0
    iniciar(quadro_json, caminhos, porta, bases)
    url = f"http://localhost:{alvo}"
    print(url)
    if "--no-open" not in argv:
        webbrowser.open(url)
    return 0
