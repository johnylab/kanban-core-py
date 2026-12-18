"""O exemplo de exemplos/tarefas tem de continuar válido e funcionando (é o que o README manda rodar)."""
import json, os, shutil, sys, tempfile, unittest

from kanban_core import quadro as Q

EXEMPLO = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "exemplos", "tarefas")


class Exemplo(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)
        for n in ("quadro.json", "tarefas.json", "adaptador_tarefas.py"):
            shutil.copy(os.path.join(EXEMPLO, n), self.d)
        sys.path.insert(0, self.d)
        self.addCleanup(sys.path.remove, self.d)
        self.addCleanup(sys.modules.pop, "adaptador_tarefas", None)

    def test_quadro_valido_e_adaptador_move_cartao(self):
        q = Q.carregar(os.path.join(self.d, "quadro.json"))
        import adaptador_tarefas
        a = adaptador_tarefas.criar(q)
        a.arquivo = os.path.join(self.d, "tarefas.json")
        self.assertEqual(len(a.estado({})["cartoes"]), 4)
        a.acoes["mover"]({"id": "2", "para": "feito"})
        self.assertEqual([c["status"] for c in a.estado({})["cartoes"] if c["id"] == "2"], ["feito"])
        with self.assertRaises(Q.ErroAcao):
            a.acoes["mover"]({"id": "2", "para": "inexistente"})
        with self.assertRaises(Q.ErroAcao):
            a.acoes["mover"]({"id": "99", "para": "feito"})
        self.assertIsNone(a.detalhe("99"))
        self.assertIn("Revisar", a.detalhe("2"))


if __name__ == "__main__":
    unittest.main()
