"""python -m kanban_core servir <quadro.json> [--porta N] [--caminho DIR]... [--base nome=arquivo]...   (processo do servidor)
python -m kanban_core validar <quadro.json>...                                                          (confere o esquema)"""
import sys

from . import lancador, quadro as Q


def main(a):
    if len(a) >= 2 and a[0] == "validar":
        ruim = 0
        for arq in a[1:]:
            try:
                Q.carregar(arq)
                print("ok", arq)
            except Q.ErroQuadro as e:
                ruim += 1
                print(arq, e)
        return 1 if ruim else 0
    if len(a) >= 2 and a[0] == "servir":
        def todos(flag):
            return [a[i + 1] for i, x in enumerate(a) if x == flag and i + 1 < len(a)]
        porta = int(todos("--porta")[0]) if todos("--porta") else None
        bases = dict(x.split("=", 1) for x in todos("--base"))
        lancador.executar(a[1], todos("--caminho"), porta, bases)
        return 0
    print(__doc__)
    return 2


sys.exit(main(sys.argv[1:]))
