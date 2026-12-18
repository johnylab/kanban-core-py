import json, os, subprocess, sys, tempfile, unittest

from kanban_core import armazenamento as A

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Atomico(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.arq = os.path.join(self.d, "x.json")

    def restos(self):
        return [n for n in os.listdir(self.d) if n.endswith(".tmp")]

    def test_grava_e_substitui(self):
        A.gravar_atomico(self.arq, lambda f: f.write("um\n"))
        A.gravar_atomico(self.arq, lambda f: f.write("dois\n"))
        self.assertEqual(open(self.arq).read(), "dois\n")
        self.assertEqual(self.restos(), [])

    def test_erro_no_meio_mantem_original_e_limpa_temporario(self):
        A.gravar_atomico(self.arq, lambda f: f.write("original\n"))

        def falha(f):
            f.write("pela metade")
            raise RuntimeError("caiu")
        with self.assertRaises(RuntimeError):
            A.gravar_atomico(self.arq, falha)
        self.assertEqual(open(self.arq).read(), "original\n")
        self.assertEqual(self.restos(), [])

    def test_preserva_permissao(self):
        A.gravar_atomico(self.arq, lambda f: f.write("a"))
        os.chmod(self.arq, 0o640)
        A.gravar_atomico(self.arq, lambda f: f.write("b"))
        self.assertEqual(os.stat(self.arq).st_mode & 0o777, 0o640)

    def test_formato_json_igual_ao_do_tarefas_py(self):
        A.gravar_json(self.arq, {"título": "ação", "n": [1, 2]})
        self.assertEqual(open(self.arq, encoding="utf-8").read(), '{\n  "título": "ação",\n  "n": [\n    1,\n    2\n  ]\n}\n')


class Atualizar(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.arq = os.path.join(self.d, "t.json")
        A.gravar_json(self.arq, {"n": 0, "itens": []})

    def test_altera_no_lugar_e_devolve(self):
        r = A.atualizar_json(self.arq, lambda d: d["itens"].append("a"))
        self.assertEqual(r["itens"], ["a"])
        self.assertEqual(A.ler_json(self.arq)["itens"], ["a"])

    def test_devolve_novo_valor(self):
        A.atualizar_json(self.arq, lambda d: {"novo": True})
        self.assertEqual(A.ler_json(self.arq), {"novo": True})

    def test_excecao_nao_grava(self):
        def ruim(d):
            d["n"] = 99
            raise ValueError("não grave")
        with self.assertRaises(ValueError):
            A.atualizar_json(self.arq, ruim)
        self.assertEqual(A.ler_json(self.arq)["n"], 0)

    def test_concorrencia_entre_processos_nao_perde_alteracao(self):
        """4 processos x 25 incrementos = 100. Sem a trava, o total fica abaixo (corrida de ler-alterar-gravar)."""
        codigo = ("import sys; sys.path.insert(0, %r)\nfrom kanban_core import armazenamento as A\n"
                  "for _ in range(25): A.atualizar_json(%r, lambda d: d.__setitem__('n', d['n'] + 1))\n") % (RAIZ, self.arq)
        ps = [subprocess.Popen([sys.executable, "-c", codigo]) for _ in range(4)]
        for p in ps:
            self.assertEqual(p.wait(60), 0)
        self.assertEqual(A.ler_json(self.arq)["n"], 100)
        json.load(open(self.arq))  # continua JSON válido

    def test_csv_ida_e_volta_preserva_colunas_e_acentos(self):
        arq = os.path.join(self.d, "t.csv")
        open(arq, "w", encoding="utf-8", newline="").write("dono,tarefa,prazo\nana,Ação, \n")
        A.atualizar_csv(arq, lambda r: r.append({"dono": "bia", "tarefa": "nova", "prazo": "2026-12-01"}))
        self.assertEqual(A.ler_csv(arq)[1], {"dono": "bia", "tarefa": "nova", "prazo": "2026-12-01"})
        self.assertEqual(open(arq, encoding="utf-8", newline="").read().splitlines()[0], "dono,tarefa,prazo")
        A.atualizar_csv(arq, lambda r: [x for x in r if x["dono"] != "ana"])
        self.assertEqual([x["dono"] for x in A.ler_csv(arq)], ["bia"])


if __name__ == "__main__":
    unittest.main()
