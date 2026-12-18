"""Leitura e escrita de arquivos de dados sem corrida e sem arquivo pela metade.

- gravar_atomico: escreve num temporário na mesma pasta e troca de uma vez (os.replace).
- Trava: exclusão mútua entre processos por arquivo (flock num '<arquivo>.lock').
- atualizar_json / atualizar_csv: ler, alterar e gravar sob a trava (nenhuma alteração concorrente se perde).
Formato do JSON gravado: indent=2, ensure_ascii=False e uma quebra de linha no fim."""
import csv
import fcntl
import json
import os
import tempfile
from contextlib import contextmanager


def gravar_atomico(caminho, escrever, newline=None):
    """escrever(f) recebe o arquivo temporário aberto em texto utf-8. Se levantar exceção, o original fica intacto."""
    pasta = os.path.dirname(os.path.abspath(caminho))
    fd, tmp = tempfile.mkstemp(dir=pasta, prefix=".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline=newline) as f:
            escrever(f)
            f.flush()
            os.fsync(f.fileno())
        try:
            os.chmod(tmp, os.stat(caminho).st_mode & 0o777)
        except OSError:
            pass
        os.replace(tmp, caminho)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


@contextmanager
def Trava(caminho):
    """Trava exclusiva (entre processos) para 'caminho'. Uso: with Trava(arq): ..."""
    with open(os.path.abspath(caminho) + ".lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def ler_json(caminho):
    with open(caminho, encoding="utf-8") as f:
        return json.load(f)


def _escrever_json(dados):
    def esc(f):
        json.dump(dados, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return esc


def gravar_json(caminho, dados):
    gravar_atomico(caminho, _escrever_json(dados))


def atualizar_json(caminho, fn):
    """Lê, aplica fn(dados) sob a trava e grava atômico. fn pode alterar no lugar (retorno None) ou devolver o novo valor.
    Devolve o que fn devolveu (ou os dados alterados). Se fn levantar exceção, nada é gravado."""
    with Trava(caminho):
        dados = ler_json(caminho)
        novo = fn(dados)
        resultado = dados if novo is None else novo
        gravar_atomico(caminho, _escrever_json(resultado))
        return resultado


def ler_csv(caminho):
    with open(caminho, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def atualizar_csv(caminho, fn, campos=None, terminador="\n"):
    """Lê as linhas (lista de dict), aplica fn(linhas) sob a trava e grava atômico. campos: ordem das colunas
    (padrão: as do arquivo)."""
    with Trava(caminho):
        with open(caminho, newline="", encoding="utf-8") as f:
            leitor = csv.DictReader(f)
            cabecalho = campos or list(leitor.fieldnames or [])
            linhas = list(leitor)
        novo = fn(linhas)
        if novo is not None:
            linhas = novo

        def esc(f):
            w = csv.DictWriter(f, fieldnames=cabecalho, lineterminator=terminador)
            w.writeheader()
            w.writerows(linhas)
        gravar_atomico(caminho, esc, newline="")
        return linhas
