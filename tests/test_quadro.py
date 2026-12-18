import copy, json, os, tempfile, unittest

from kanban_core import quadro as Q

MIN = {"id": "tarefas", "nome": "Tarefas", "porta": 8766, "adaptador": "adaptador_tarefas"}
COMPLETO = {
    "id": "tarefas", "nome": "Tarefas", "porta": 8766, "adaptador": "adaptador_tarefas",
    "coluna": {"campo": "dono", "valores": {"voce": "Com você", "bia": "Bia"}},
    "cartao": {"titulo": "titulo", "chips": ["etapa", {"campo": "prioridade", "tom": "info"},
                                              {"texto": "sem evento", "tom": "aviso",
                                               "se": {"e": [{"campo": "data", "existe": True}, {"campo": "agenda", "vazio": True}]}}],
              "extra": ["prazo"]},
    "aprovacao": {"campo": "rascunho", "marcar": False},
    "visoes": {"enviadas": {"filtro": {"status": "sent"}, "ordenar": ["data"], "agrupar": "etapa"}},
    "filtros": ["etapa"], "acoes": ["mover"], "comandos": ["painel"], "teclado": True, "desfazer": True,
}


def com(**kw):
    d = copy.deepcopy(MIN)
    d.update(kw)
    return d


class Esquema(unittest.TestCase):
    def test_minimo_e_completo_sao_validos(self):
        self.assertEqual(Q.validar(MIN), [])
        self.assertEqual(Q.validar(COMPLETO), [])

    def invalido(self, dados, trecho):
        erros = Q.validar(dados)
        self.assertTrue(any(trecho in e for e in erros), (trecho, erros))

    def test_erros_comuns(self):
        self.invalido({}, "id:")
        self.invalido(com(id="Maiusculo"), "id:")
        self.invalido(com(porta=80), "porta")
        self.invalido(com(porta="8766"), "porta")
        self.invalido(com(porta=True), "porta")
        self.invalido(com(nome=""), "nome")
        self.invalido(com(base="geral"), "exatamente um")
        d = com(); del d["adaptador"]
        self.invalido(d, "exatamente um")
        self.invalido(com(typo=1), "chave desconhecida 'typo'")
        self.invalido(com(adaptador="com espaço"), "adaptador")

    def test_coluna_cartao_chips(self):
        self.invalido(com(coluna={"campo": "x"}), "coluna")
        self.invalido(com(coluna={"campo": "x", "valores": {}}), "coluna")
        self.invalido(com(cartao={"chips": []}), "cartao")
        self.invalido(com(cartao={"titulo": "t", "chips": [{"campo": "a", "tom": "rosa"}]}), "tom")
        self.invalido(com(cartao={"titulo": "t", "chips": [{"texto": "x"}]}), "precisa de 'se'")
        self.invalido(com(cartao={"titulo": "t", "chips": [{"campo": "a", "texto": "x"}]}), "use {campo")
        self.invalido(com(cartao={"titulo": "t", "chips": [{"texto": "x", "se": {"campo": "a"}}]}), "operador")
        self.invalido(com(cartao={"titulo": "t", "chips": [{"texto": "x", "se": {"campo": "a", "igual": 1, "eval": "1"}}]}), "desconhecida")
        self.invalido(com(cartao={"titulo": "t", "x": 1}), "chave desconhecida 'x'")

    def test_visoes_filtros_acoes_aprovacao(self):
        self.invalido(com(visoes=[]), "visoes")
        self.invalido(com(visoes={"a": {"filtro": {"k": []}}}), "visoes.a.filtro.k")
        self.invalido(com(visoes={"a": {"ordenar": "data"}}), "ordenar")
        self.invalido(com(visoes={"a": {"zzz": 1}}), "desconhecida")
        self.invalido(com(acoes="mover"), "acoes")
        self.invalido(com(aprovacao={"pasta": []}), "aprovacao")
        self.invalido(com(aprovacao={"campo": "r", "marcar": "sim"}), "aprovacao")
        self.invalido(com(teclado="sim"), "teclado")
        ok = {"tecla": "g", "tipo": "filtro", "alvo": {"etapa": "x"}}
        self.assertEqual(Q.validar(com(filtros=["etapa"], atalhos=[ok])), [])
        self.invalido(com(filtros=["etapa"], atalhos=[dict(ok, tecla="j")]), "reservada")
        self.invalido(com(filtros=["etapa"], atalhos=[ok, dict(ok)]), "repetida")
        self.invalido(com(filtros=["etapa"], atalhos=[dict(ok, tecla="gg")]), "1 caractere")
        self.invalido(com(filtros=["etapa"], atalhos=[dict(ok, tipo="voar")]), "tipo")
        self.invalido(com(filtros=["etapa"], atalhos=[dict(ok, alvo={"naoexiste": "x"})]), "filtro")
        self.invalido(com(atalhos=[dict(ok, tipo="visao", alvo="fantasma")]), "não existe")
        self.invalido(com(atalhos=[dict(ok, tipo="acao", alvo="fantasma")]), "'acoes'")
        self.invalido(com(atalhos=[{"tecla": "g"}]), "atalhos[0]")
        pn = lambda *bs: {"campos": [], "salvar": "set", "botoes": [dict({"rotulo": "x", "acao": "mover"}, **b) for b in bs]}
        self.assertEqual(Q.validar(com(painel=pn({"tecla": "u"}, {"tecla": "i"}))), [])
        self.assertEqual(Q.validar(com(painel=pn({"manter": "Manter", "ok": "Sim, fazer"}))), [])
        self.invalido(com(painel=pn({"manter": 3})), "manter")
        self.invalido(com(painel=pn({"tecla": "j"})), "reservado")
        self.invalido(com(painel=pn({"tecla": "u"}, {"tecla": "u"})), "repetida")
        self.invalido(com(painel=pn({"tecla": "uu"})), "1 caractere")
        self.invalido(com(filtros=["etapa"], atalhos=[{"tecla": "g", "tipo": "filtro", "alvo": {"etapa": "x"}}], painel=pn({"tecla": "g"})), "atalho de projeto")
        self.invalido(com(rodape="progresso"), "rodape")
        self.invalido(com(rodape=["progresso", "inexistente"]), "rodape")
        self.invalido(com(rodape=["progresso", "progresso"]), "rodape")
        self.assertEqual(Q.validar(com(rodape=["progresso", "mensagem", "servidor"])), [])

    def test_erros_vem_todos_juntos(self):
        with self.assertRaises(Q.ErroQuadro) as cm:
            Q.Quadro({"id": "X", "porta": 1})
        self.assertGreaterEqual(len(cm.exception.erros), 3)

    def test_registro_detecta_porta_e_id_repetidos(self):
        a, b = Q.Quadro(MIN), Q.Quadro(com(id="outro"))
        self.assertTrue(any("porta 8766" in e for e in Q.validar_registro([a, b])))
        c = Q.Quadro(com(id="tarefas", porta=8767))
        self.assertTrue(any("id repetido" in e for e in Q.validar_registro([a, c])))
        self.assertEqual(Q.validar_registro([a, Q.Quadro(com(id="outro", porta=8767))]), [])


class Comportamento(unittest.TestCase):
    def setUp(self):
        self.q = Q.Quadro(COMPLETO)

    def test_chips_campo_e_condicional(self):
        c = {"etapa": "enviada", "prioridade": "", "data": "2026-11-10", "agenda": ""}
        self.assertEqual(self.q.chips_de(c), [{"texto": "enviada", "tom": "neutro", "campo": "etapa"}, {"texto": "sem evento", "tom": "aviso"}])
        c2 = {"etapa": "", "prioridade": 2, "data": "2026-11-10", "agenda": "evt"}
        self.assertEqual(self.q.chips_de(c2), [{"texto": "2", "tom": "info", "campo": "prioridade"}])  # campo vazio não gera chip; agenda cobre a data

    def test_condicoes(self):
        a = Q.avaliar
        c = {"s": "x", "n": 0, "v": "", "l": [1]}
        self.assertTrue(a({"campo": "s", "igual": "x"}, c))
        self.assertTrue(a({"campo": "s", "em": ["x", "y"]}, c))
        self.assertTrue(a({"campo": "n", "existe": True}, c))  # 0 conta como preenchido
        self.assertTrue(a({"campo": "v", "vazio": True}, c))
        self.assertTrue(a({"campo": "nao", "vazio": True}, c))
        self.assertTrue(a({"nao": {"campo": "s", "igual": "y"}}, c))
        self.assertTrue(a({"ou": [{"campo": "s", "igual": "y"}, {"campo": "l", "existe": True}]}, c))
        self.assertFalse(a({"e": [{"campo": "s", "igual": "x"}, {"campo": "v", "existe": True}]}, c))

    def test_filtrar_campo_valor_e_lista(self):
        cs = [{"id": 1, "p": "a", "s": 1}, {"id": 2, "p": "b", "s": 1}, {"id": 3, "p": "a", "s": 2}]
        self.assertEqual([c["id"] for c in Q.filtrar(cs, {"p": "a"})], [1, 3])
        self.assertEqual([c["id"] for c in Q.filtrar(cs, {"p": ["a", "b"], "s": 1})], [1, 2])
        self.assertEqual(len(Q.filtrar(cs, None)), 3)
        self.assertEqual([c["id"] for c in Q.filtrar(cs, {"s": "2"})], [3])  # compara como texto (querystring)

    def test_publico_nao_vaza_modulo_nem_porta(self):
        pub = self.q.publico()
        for k in ("adaptador", "porta", "base"):
            self.assertNotIn(k, pub)
        self.assertEqual(pub["acoes"], ["mover"])


class Interface(unittest.TestCase):
    """Painel, botões, novo cartão, tom por campo, borda e tipos de visão (o que o board.js lê)."""
    DADOS = com(
        coluna={"campo": "dono", "valores": {"a": "A", "b": "B"}, "mover": "mover"},
        cartao={"titulo": "t", "chips": [{"campo": "prio", "tom_campo": "prio_tom"}], "extra": ["bloq"],
                "borda": {"campo": "p", "tons": {"1": "perigo"}}},
        visoes={"v": {"tipo": "colunas", "titulo": "V"}, "tab": {"tipo": "tabela", "tabela": "x"}}, inicio="v",
        painel={"salvar": "set", "campos": [{"campo": "t", "rotulo": "T", "tipo": "longo"},
                                           {"campo": "p", "rotulo": "P", "tipo": "select", "opcoes": {"de": "p"}}],
                "botoes": [{"rotulo": "Feita", "acao": "done", "dados": {"id": "{id}"}, "se": {"campo": "aberta", "igual": "1"}, "estilo": "pri"},
                           {"rotulo": "Reabrir", "acao": "reabrir", "dados": {"id": "{id}"}, "se": {"campo": "aberta", "igual": "0"}}]},
        novo={"rotulo": "Novo", "acao": "add", "campos": [{"campo": "titulo", "rotulo": "Descrição", "tipo": "longo"}]})

    def test_valido(self):
        self.assertEqual(Q.validar(self.DADOS), [])

    def test_coluna_por_visao_e_visao_colunas_exige_coluna(self):
        d = com(visoes={"a": {"tipo": "colunas", "coluna": {"campo": "f", "valores": {"x": "X"}, "mover": "mover"}}})
        self.assertEqual(Q.validar(d), [])  # sem coluna no quadro, mas a visão traz a sua
        self.assertTrue(any("precisa de 'coluna'" in e for e in Q.validar(com(visoes={"a": {"tipo": "colunas"}}))))
        self.assertTrue(any("a.coluna" in e for e in Q.validar(com(visoes={"a": {"coluna": {"campo": "f"}}}))))

    def test_campos_do_painel_por_condicao_e_opcoes_com_rotulo(self):
        d = dict(self.DADOS)
        d["painel"] = {"salvar": "set", "campos": [
            {"campo": "a", "rotulo": "A", "se": {"campo": "tipo", "igual": "app"}},
            {"campo": "b", "rotulo": "B", "tipo": "select", "opcoes": {"": "Nada", "x": "Xis"}, "se": {"campo": "tipo", "igual": "tarefa"}},
            {"campo": "c", "rotulo": "C"}]}
        self.assertEqual(Q.validar(d), [])
        q = Q.Quadro(d)
        self.assertEqual([f["campo"] for f in q.campos_de({"tipo": "app"})], ["a", "c"])
        self.assertEqual([f["campo"] for f in q.campos_de({"tipo": "tarefa"})], ["b", "c"])
        d["painel"]["campos"][1]["opcoes"] = {"x": 1}
        self.assertTrue(any("opcoes" in e for e in Q.validar(d)))

    def test_botoes_filtrados_e_com_valores_do_cartao(self):
        q = Q.Quadro(self.DADOS)
        self.assertEqual([b["rotulo"] for b in q.botoes_de({"id": "x1", "aberta": "1"})], ["Feita"])
        b = q.botoes_de({"id": "x2", "aberta": "0"})
        self.assertEqual((b[0]["rotulo"], b[0]["dados"]), ("Reabrir", {"id": "x2"}))
        self.assertEqual(q.botoes_de({"id": "x1", "aberta": "1"})[0]["estilo"], "pri")

    def test_tom_vem_do_campo_do_cartao(self):
        q = Q.Quadro(self.DADOS)
        self.assertEqual(q.chips_de({"prio": "P1", "prio_tom": "perigo"}), [{"texto": "P1", "tom": "perigo", "campo": "prio"}])
        self.assertEqual(q.chips_de({"prio": "P3", "prio_tom": "invalido"}), [{"texto": "P3", "tom": "neutro", "campo": "prio"}])  # tom desconhecido cai no padrão

    def invalido(self, trecho, **kw):
        erros = Q.validar(com(**kw))
        self.assertTrue(any(trecho in e for e in erros), (trecho, erros))

    def test_erros(self):
        self.invalido("coluna: chaves", coluna={"campo": "d", "valores": {"a": "A"}, "x": 1})
        self.invalido("cartao.borda", cartao={"titulo": "t", "borda": {"campo": "p", "tons": {"1": "rosa"}}})
        self.invalido("tom_campo", cartao={"titulo": "t", "chips": [{"campo": "a", "tom_campo": 1}]})
        self.invalido("tipo: use um de", visoes={"v": {"tipo": "mosaico"}})
        self.invalido("precisa de 'tabela'", visoes={"v": {"tipo": "tabela"}})
        self.invalido("largura: use um de", visoes={"v": {"largura": "enorme"}})
        self.assertEqual(Q.validar(com(visoes={"v": {"largura": "media"}})), [])
        self.invalido("inicio", inicio="nao-existe")
        self.invalido("painel.campos[0].tipo", painel={"campos": [{"campo": "a", "rotulo": "A", "tipo": "radio"}]})
        self.invalido("opcoes", painel={"campos": [{"campo": "a", "rotulo": "A", "tipo": "select"}]})
        self.invalido("painel.botoes[0]", painel={"botoes": [{"rotulo": "x"}]})
        self.invalido("painel.botoes[0].se", painel={"botoes": [{"rotulo": "x", "acao": "a", "se": {"campo": "c"}}]})
        self.invalido("novo: chave desconhecida", novo={"campos": [], "salvar": "x"})


class Heranca(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.base = os.path.join(self.d, "geral.json")
        json.dump({"id": "geral", "nome": "Geral", "porta": 8765, "adaptador": "geral.adaptador", "filtros": ["projeto"],
                   "acoes": ["done"]}, open(self.base, "w"))

    def test_quadro_por_projeto_tem_5_linhas(self):
        q = Q.carregar({"id": "equipe-a", "nome": "Equipe A", "porta": 8767, "base": "geral", "filtro": {"projeto": ["projeto-a"]}},
                       bases={"geral": self.base})
        self.assertEqual((q.id, q.porta, q.adaptador, q.acoes, q.filtro), ("equipe-a", 8767, "geral.adaptador", ("done",), {"projeto": ["projeto-a"]}))

    def test_base_desconhecida_e_extras_proibidos(self):
        with self.assertRaises(Q.ErroQuadro):
            Q.carregar({"id": "x", "nome": "X", "porta": 8770, "base": "nao-existe"})
        with self.assertRaises(Q.ErroQuadro) as cm:
            Q.carregar({"id": "x", "nome": "X", "porta": 8770, "base": "geral", "acoes": ["apagar"]}, bases={"geral": self.base})
        self.assertIn("acoes", str(cm.exception))

    def test_carrega_de_arquivo(self):
        arq = os.path.join(self.d, "q.json")
        json.dump(MIN, open(arq, "w"))
        self.assertEqual(Q.carregar(arq).id, "tarefas")



class Ordenacao(unittest.TestCase):
    C = [{"id": "a", "data": "2026-11-10", "p": "2"}, {"id": "b", "p": "1"},
         {"id": "c", "data": "2026-11-12", "p": "3"}, {"id": "d", "data": "2026-11-12", "p": "1"}]

    def ids(self, campos):
        return [c["id"] for c in Q.ordenar(list(self.C), campos)]

    def test_decrescente_por_data_e_depois_prioridade(self):
        self.assertEqual(self.ids(["-data", "p"]), ["d", "c", "a", "b"])

    def test_sem_data_fica_no_fim_nos_dois_sentidos(self):
        self.assertEqual(self.ids(["-data"])[-1], "b")
        self.assertEqual(self.ids(["data"])[-1], "b")

    def test_crescente_continua_igual(self):
        self.assertEqual(self.ids(["p"]), ["b", "d", "a", "c"])


PAINEL = {"aberto": True, "blocos": [
    {"tipo": "indicador", "indicador": "sprint"},
    {"tipo": "resumo", "itens": [{"rotulo": "na fila", "onde": {"etapa": "fila"}}, {"rotulo": "urgentes", "onde": {"prio": "1"}}]},
    {"tipo": "lista", "titulo": "Fila", "onde": {"etapa": "fila"}, "limite": 1, "ordenar": ["-data"], "mostrar": ["data"]},
    {"tipo": "contagem", "rotulo": "sem etapa", "onde": {"etapa": "nenhuma"}},
    {"tipo": "texto", "markdown": "Regra."}]}


class TabelasEmSecoes(unittest.TestCase):
    def test_lista_de_secoes_valida(self):
        ok = {"v": {"tipo": "tabela", "tabela": [{"tabela": "a", "titulo": "A"}, {"tabela": "b", "titulo": "B", "descricao": "x"}]}}
        self.assertEqual(Q.validar(com(visoes=ok)), [])
        self.assertEqual(Q.validar(com(visoes={"v": {"tipo": "tabela", "tabela": "a"}})), [])  # forma antiga continua valendo

    def test_secao_sem_titulo_ou_lista_vazia_e_erro(self):
        for ruim in ([], [{"tabela": "a"}], ["a"], [{"tabela": "a", "titulo": "A", "x": 1}]):
            erros = Q.validar(com(visoes={"v": {"tipo": "tabela", "tabela": ruim}}))
            self.assertTrue(any("v.tabela" in e for e in erros), (ruim, erros))


class DetalheLateral(unittest.TestCase):
    OK = {"principal": "titulo", "lateral": [{"tipo": "acoes"}, {"tipo": "marcadores", "campos": ["prioridade"]}, {"tipo": "prazos"},
          {"tipo": "links", "itens": [{"rotulo": "Plano", "campo": "ref"}, {"lista": "links"}]}, {"tipo": "relacionados", "campo": "depende"},
          {"tipo": "buscar", "campo": "depende"}, {"tipo": "historico", "limite": 5}, {"tipo": "texto", "markdown": "Instrução"}]}

    def invalido(self, d, trecho):
        erros = Q.validar(com(detalhe=d))
        self.assertTrue(any(trecho in e for e in erros), (trecho, erros))

    def test_valido(self):
        self.assertEqual(Q.validar(com(detalhe=self.OK)), [])

    def test_marcadores_do_centro(self):
        ok = {"marcadores": [{"campo": "prioridade", "exibe": "prio_txt", "tom": "prio_tom", "rotulos": {"1": "P1 urgente"}}, {"campo": "custo"}]}
        self.assertEqual(Q.validar(com(detalhe=ok)), [])
        self.invalido({"marcadores": [{"exibe": "x"}]}, "detalhe.marcadores[0]")
        self.invalido({"marcadores": [{"campo": "a", "inventado": 1}]}, "detalhe.marcadores[0]")
        self.invalido({"marcadores": [{"campo": "a", "rotulos": {"1": 2}}]}, "rotulos")
        self.invalido({"marcadores": [{"campo": "a"}] * 7}, "até 6")

    def test_erros(self):
        self.invalido({"lateral": [{"tipo": "inventado"}]}, "'tipo' entre")
        self.invalido({"lateral": [{"tipo": "marcadores"}]}, "campos")
        self.invalido({"lateral": [{"tipo": "relacionados"}]}, "campo")
        self.invalido({"lateral": [{"tipo": "links", "itens": [{"rotulo": "x"}]}]}, "itens")
        self.invalido({"lateral": [{"tipo": "historico", "limite": 0}]}, "limite")
        self.invalido({"lateral": [{"tipo": "acoes"}] * 9}, "até 8")
        self.invalido({"principal": 3}, "principal")
        self.invalido({"extra": 1}, "detalhe:")


class PainelLateral(unittest.TestCase):
    def invalido(self, p, trecho):
        erros = Q.validar(com(visoes={"v": {"painel_lateral": p}}))
        self.assertTrue(any(trecho in e for e in erros), (trecho, erros))

    def test_valido_na_visao_e_na_raiz(self):
        self.assertEqual(Q.validar(com(visoes={"v": {"painel_lateral": PAINEL}})), [])
        self.assertEqual(Q.validar(com(painel_lateral=PAINEL)), [])

    def test_erros(self):
        self.invalido({"blocos": []}, "de 1 a 6 blocos")
        self.invalido({"blocos": [{"tipo": "texto", "markdown": "x"}] * 7}, "de 1 a 6 blocos")
        self.invalido({"blocos": [{"tipo": "inventado"}]}, "'tipo' entre")
        self.invalido({"blocos": [{"tipo": "lista", "onde": {"a": "b"}, "limite": 0}]}, "limite")
        self.invalido({"blocos": [{"tipo": "lista"}]}, "onde")
        self.invalido({"blocos": [{"tipo": "links", "itens": [{"rotulo": "x", "url": "file:///etc/passwd"}]}]}, "url")
        self.invalido({"blocos": [{"tipo": "texto", "markdown": " "}]}, "markdown")
        self.invalido({"aberto": "sim", "blocos": [{"tipo": "aprovacoes"}]}, "aberto")

    def test_rotulos_da_lista_e_bloco_indicadores(self):
        cfg = {"blocos": [{"tipo": "lista", "onde": {"x": "1"}, "mostrar": ["prio_txt", "{n_rasc} rascunhos", "{vazio} nunca", "projeto"]},
                          {"tipo": "aprovacoes", "mostrar": ["prio_txt"]}, {"tipo": "indicadores", "ids": ["a", "b", "zz"]}]}
        q = Q.Quadro(com(visoes={"v": {"painel_lateral": cfg}}, aprovacao={"campo": "rascunho", "marcar": True}))
        est = {"cartoes": [{"id": "1", "titulo": "A", "x": "1", "prio_txt": "P1", "n_rasc": "2", "projeto": "alfa", "vazio": "", "rascunho": "1"}],
               "indicadores": [{"id": "a", "tipo": "texto", "rotulo": "um"}, {"id": "b", "tipo": "texto", "rotulo": "dois"}]}
        p = q.painel_lateral("v", est, Q.Adaptador())
        self.assertEqual(p["blocos"][0]["itens"][0]["sub"], ["P1", "2 rascunhos", "alfa"])  # modelo some se o campo é vazio
        self.assertEqual(p["blocos"][1]["itens"][0]["sub"], ["P1"])
        self.assertEqual([i["rotulo"] for i in p["blocos"][2]["itens"]], ["um", "dois"])
        self.assertTrue(any("ids" in e for e in Q.validar(com(visoes={"v": {"painel_lateral": {"blocos": [{"tipo": "indicadores"}]}}}))))

    def test_p_e_tecla_reservada(self):
        erros = Q.validar(com(atalhos=[{"tecla": "p", "tipo": "visao", "alvo": "v"}], visoes={"v": {}}))
        self.assertTrue(any("tecla" in e for e in erros), erros)

    def test_resolve_blocos_e_oculta_vazios(self):
        q = Q.Quadro(com(visoes={"v": {"painel_lateral": PAINEL}}))
        est = {"cartoes": [{"id": "1", "titulo": "A", "etapa": "fila", "data": "2026-11-10", "prio": "1"},
                           {"id": "2", "titulo": "B", "etapa": "fila", "data": "2026-11-12", "prio": "2"}],
               "indicadores": [{"id": "sprint", "tipo": "progresso", "valor": 1, "total": 2}]}
        p = q.painel_lateral("v", est, Q.Adaptador())
        self.assertEqual([b["tipo"] for b in p["blocos"]], ["indicador", "resumo", "lista", "texto"])  # contagem zero some
        self.assertEqual([i["n"] for i in p["blocos"][1]["itens"]], [2, 1])
        self.assertEqual(p["blocos"][2]["itens"], [{"id": "2", "titulo": "B", "sub": ["2026-11-12"]}])  # -data, limite 1
        self.assertIsNone(Q.Quadro(com(visoes={"v": {}})).painel_lateral("v", est, Q.Adaptador()))

    def test_lista_e_aprovacoes_vazias_somem(self):
        b = [{"tipo": "lista", "onde": {"etapa": "nada"}}, {"tipo": "aprovacoes"}, {"tipo": "atividade"}, {"tipo": "texto", "markdown": "ok"}]
        q = Q.Quadro(com(aprovacao={"campo": "rascunho"}, visoes={"v": {"painel_lateral": {"blocos": b}}}))
        p = q.painel_lateral("v", {"cartoes": [{"id": "1", "titulo": "A", "etapa": "fila"}]}, Q.Adaptador())
        self.assertEqual([x["tipo"] for x in p["blocos"]], ["texto"])  # sem lista vazia nem atividade que o adaptador não conta

    def test_aprovacoes_so_com_rascunho_pendente(self):
        q = Q.Quadro(com(aprovacao={"campo": "rascunho"}, visoes={"v": {"painel_lateral": {"blocos": [{"tipo": "aprovacoes", "titulo": "Aprovações"}]}}}))
        est = {"cartoes": [{"id": "1", "titulo": "A", "rascunho": "1"}, {"id": "2", "titulo": "B", "rascunho": "1", "rascunho_pendente": "0"},
                           {"id": "3", "titulo": "C"}]}
        self.assertEqual([i["id"] for i in q.painel_lateral("v", est, Q.Adaptador())["blocos"][0]["itens"]], ["1"])

    def test_grafico_calendario_e_acao(self):
        b = [{"tipo": "grafico", "titulo": "Por etapa", "por": "etapa", "limite": 1}, {"tipo": "calendario", "campo": "data"}, {"tipo": "acao", "rotulo": "Criar"}]
        q = Q.Quadro(com(visoes={"v": {"painel_lateral": {"blocos": b}}}))
        from datetime import date
        mes = date.today().strftime("%Y-%m")
        est = {"cartoes": [{"id": "1", "titulo": "A", "etapa": "fila", "data": mes + "-10"}, {"id": "2", "titulo": "B", "etapa": "fila", "data": mes + "-10"},
                           {"id": "3", "titulo": "C", "etapa": "feita", "data": "2000-01-01"}]}
        p = q.painel_lateral("v", est, Q.Adaptador())
        self.assertEqual(p["blocos"][0]["itens"], [{"rotulo": "fila", "n": 2}])  # mais frequente primeiro, limite 1
        cal = p["blocos"][1]
        self.assertEqual(cal["marcados"], {"10": ["A", "B"]})  # só o mês corrente
        self.assertIn(cal["dias_no_mes"], (28, 29, 30, 31))
        self.assertEqual(p["blocos"][2]["rotulo"], "Criar")

    def test_grafico_e_calendario_exigem_campo(self):
        for b in ({"tipo": "grafico"}, {"tipo": "calendario"}, {"tipo": "acao"}):
            erros = Q.validar(com(visoes={"v": {"painel_lateral": {"blocos": [b]}}}))
            self.assertTrue(erros, b)

    def test_resumo_anuncia_zero(self):
        q = Q.Quadro(com(visoes={"v": {"painel_lateral": {"blocos": [{"tipo": "resumo", "itens": [{"rotulo": "x", "onde": {"etapa": "z"}}]}]}}}))
        p = q.painel_lateral("v", {"cartoes": []}, Q.Adaptador())
        self.assertEqual(p["blocos"][0]["itens"], [{"rotulo": "x", "n": 0}])

if __name__ == "__main__":
    unittest.main()
