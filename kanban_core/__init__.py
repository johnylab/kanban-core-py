"""kanban-core: servidor, armazenamento e esquema compartilhados por quadros kanban descritos em JSON (um quadro por projeto, cada um com seu adaptador).
Só biblioteca padrão; compatível com Python 3.8."""
__version__ = "1.1.0"


def _tupla(v):
    return tuple(int(p) for p in str(v).split(".")[:3])


def requer(minimo):
    """Consumidor declara a versão mínima do núcleo ("1.2" ou "1.2.0"); levanta SystemExit com a causa se for mais antigo."""
    if _tupla(__version__) < _tupla(minimo):
        raise SystemExit("kanban-core %s é mais antigo que o exigido (%s): atualize %s" % (
            __version__, minimo, __file__.rsplit("/kanban_core/", 1)[0]))
