"""Layout do núcleo (design doc layout v3): estrutura do index.html e consistência dos ids usados pelo JS. Sem navegador."""
import re
import unittest
from pathlib import Path

WEB = Path(__file__).resolve().parent.parent / "kanban_core" / "web"
DINAMICOS = {"ps", "pdet", "rasc"}  # criados por board.js em tempo de execução


class Layout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (WEB / "index.html").read_text()
        cls.js = (WEB / "board.js").read_text() + (WEB / "core.js").read_text()
        cls.css = (WEB / "base.css").read_text()

    def test_estrutura_nova(self):
        for i in ("fb", "q", "filtros", "lfil", "bfil", "board", "det", "dth", "dtl", "dtc", "dtr", "dta", "rod", "prog", "cns", "rsm", "rsp", "rod-msg", "rod-ct", "rod-dk", "rod-srv", "toast", "dm", "dmb", "dmt", "dmx"):
            self.assertIn(f'id="{i}"', self.html, i)

    def test_escape_html_cobre_aspas(self):
        """E() entra em atributos (href): sem escapar aspas, um link markdown injeta handlers."""
        self.assertIn('.replace(/"/g,"&quot;")', self.js)

    def test_painel_antigo_removido(self):
        for i in ("pn", "pcard", "pmenu", "bmn", "scrim", "pmx", "pmm"):
            self.assertNotIn(f'id="{i}"', self.html, i)
            self.assertNotIn(f'"#{i}"', self.js, i)
        for velho in ("setPainel", "gaveta()", "drawer-open", "max-width:1279px"):
            self.assertNotIn(velho, self.js + self.css, velho)

    def test_ids_do_js_existem_no_html(self):
        usados = set(re.findall(r'\$\("#([\w-]+)', self.js))
        ausentes = usados - set(re.findall(r'id="([\w-]+)"', self.html)) - DINAMICOS
        self.assertFalse(ausentes, ausentes)

    def test_filtros_em_tela_pequena_so_busca_e_botao(self):
        m = re.search(r"@media\(max-width:600px\)\{(.*?)\n\}", self.css, re.S)
        self.assertIsNotNone(m)
        self.assertIn("#fb .filter-row,#fb .limpar{display:none}", m.group(1))
        self.assertIn(".narrow{display:inline-flex}", m.group(1))

    def test_pagina_do_detalhe_rola_com_painel_e_titulo_fixos(self):
        # a linha da grade tem altura limitada (minmax(0,1fr)); sem isso cada coluna cresce com o conteúdo e nada rola
        self.assertIn("#det{flex:1;min-height:0;overflow-y:auto", self.css)  # a seção inteira rola, uma barra só
        self.assertIn("#det .pn-h{position:sticky;top:0", self.css)  # título fixo
        self.assertIn("#dtl,#dtr{position:sticky;top:var(--ht)", self.css)  # painéis laterais fixos

    def test_toast_no_topo_direito(self):
        self.assertRegex(self.css, r"\.toast\{position:fixed;top:56px;right:16px")
        self.assertNotIn("msg(", self.js.replace("const msg=", "").replace("aviso(", ""))  # só o atalho de compatibilidade

    def test_avisos_por_tipo(self):
        self.assertIn('tipo==="rodape"', self.js)
        self.assertIn("resta-=Date.now()-ini", self.js)  # pausa sob o mouse
        self.assertIn('tipo==="erro"?10000:6000', self.js)


class Acessibilidade(unittest.TestCase):
    """Etapa P2 da auditoria (plans/auditoria-kanban-a11y-ux.md)."""

    @classmethod
    def setUpClass(cls):
        cls.html = (WEB / "index.html").read_text()
        cls.js = (WEB / "board.js").read_text()

    def test_dialogs_nomeados_pelo_titulo(self):
        for d, h in (("dn", "dnt"), ("dm", "dmt"), ("dc", "dct")):
            with self.subTest(dialog=d):
                self.assertIn(f'<dialog id="{d}" aria-labelledby="{h}">', self.html)
                self.assertIn(f'id="{h}"', self.html)

    def test_cartao_tem_papel_e_nome(self):
        self.assertIn('d.setAttribute("role","button")', self.js)
        self.assertIn('d.setAttribute("aria-label",t.textContent+', self.js)

    def test_acoes_anunciam_a_tecla(self):
        self.assertIn('setAttribute("aria-keyshortcuts",bt.tecla)', self.js)

    def test_estado_em_texto_alem_da_cor(self):
        self.assertIn('ROT_ST={"s-ok":"ok","s-w":"atenção","s-r":"esgota"}', self.js)
        self.assertIn('v.textContent=i.valor+"% · "+ROT_ST[st]', self.js)
        self.assertIn('ROT_TOM={perigo:"alerta",aviso:"atenção",neutro:"normal"}', self.js)

    def test_link_pular_e_alto_contraste(self):
        css = (WEB / "base.css").read_text()
        self.assertIn('id="skip" href="#board"', self.html)
        self.assertIn('$("#skip").onclick', self.js)
        self.assertIn("@media(prefers-contrast:more)", css)

    def test_rotulos_de_confirmacao_curtos(self):
        css = (WEB / "base.css").read_text()
        self.assertIn("#dc{max-width:540px}", css)
        self.assertIn("#dc .df button{white-space:nowrap}", css)
        for rot in re.findall(r'(?:manter|ok):"([^"]+)"', self.js):
            self.assertLessEqual(len(rot), 22, rot)  # cabe com a tecla ao lado sem quebrar linha

    def test_trilho_das_barras_visivel_no_rodape(self):
        # o rodapé usa --column; o trilho com a mesma cor sumia (2026-11-09)
        css = (WEB / "base.css").read_text()
        for seletor in (".bar{", ".meter .tr{"):
            regra = next(l for l in css.splitlines() if l.startswith(seletor))
            self.assertIn("background:var(--background)", regra, seletor)
            self.assertIn("outline:1px solid var(--border-strong)", regra, seletor)

    def test_classes_com_nomes_legiveis(self):
        # etapa P5: nomes abreviados antigos não podem voltar; os novos existem no CSS e são usados
        css = (WEB / "base.css").read_text()
        usados = self.html + self.js + (WEB / "core.js").read_text()
        antigos = ("mt", "tb", "dp", "dpc", "ib", "gh", "pri", "pn-b", "blq", "cns", "frow", "rb", "ra")
        for a in antigos:
            with self.subTest(antigo=a):
                self.assertNotRegex(css, rf"\.{re.escape(a)}(?![\w-])")
                self.assertNotRegex(self.html, rf'class="[^"]*(?<![\w-]){re.escape(a)}(?![\w-])')
        for novo in ("meter", "table", "detail-panel", "detail-main", "icon-button", "ghost", "primary",
                     "panel-body", "blocked", "consumption", "filter-row", "draft-body", "draft-actions"):
            with self.subTest(novo=novo):
                self.assertRegex(css, rf"\.{novo}(?![\w-])")
                if novo != "panel-body":  # só existe no CSS: código morto a remover
                    self.assertIn(novo, usados)

    def test_estado_vazio_com_proxima_acao_e_contador_de_filtros(self):
        # etapa P6 da auditoria
        self.assertIn('Nenhum cartão aqui. Pressione n para criar um.', self.js)
        self.assertIn('Nenhum cartão com estes filtros. Limpe-os para ver tudo.', self.js)
        self.assertIn('if(!nos.length)l.append(el("p","vazio",vazioDe()))', self.js)
        self.assertIn('$("#bfil").textContent="Filtros"+(n?" · "+n:"")', self.js)
        self.assertIn('if(Q.teclado)e.append(" ",el("kbd",null,bt.tecla))', self.js.replace("if(Q.teclado)e.append", "if(Q.teclado)e.append"))  # letra da ação no botão (já existia)

    def test_seletor_de_tema(self):
        # etapa P7: auto/claro/escuro; sem flash (script no head) e sem depender do localStorage
        tok = (WEB / "tokens.css").read_text()
        self.assertIn('localStorage.getItem("tema")', self.html)
        self.assertLess(self.html.index("localStorage"), self.html.index("tokens.css"))
        self.assertIn(':root:not([data-theme="light"])', tok)
        self.assertIn(':root[data-theme="dark"]', tok)
        self.assertIn("iniciaTema();", self.js)
        self.assertRegex(self.html, r'<span class="sp"></span>\s*<button id="tema"')  # à direita, depois do espaçador
        for linha in (l for l in self.js.splitlines() if "localStorage" in l):
            self.assertIn("try{", linha)  # todo acesso ao localStorage dentro de try
        # os dois blocos escuros têm os mesmos valores
        blocos = re.findall(r"(?::root:not\(\[data-theme=\"light\"\]\)|:root\[data-theme=\"dark\"\])\{(.*?)\}", tok, re.S)
        self.assertEqual(len(blocos), 2)
        self.assertEqual(sorted(blocos[0].split()), sorted(blocos[1].split()))

    def test_detalhe_espera_a_transicao_antes_de_preencher(self):
        # bug de 2026-11-09 (cartão com rascunho): ao recarregar /tarefa/<id> o conteúdo não aparecia,
        # porque a View Transition monta o painel depois do próximo quadro e o fetch podia chegar antes
        self.assertIn("return v.updateCallbackDone.catch(()=>{})", self.js)
        self.assertIn("await trans(()=>{telas();montaPainel(c)})", self.js)
        self.assertIn('if(CUR!==id||!$("#pdet"))return;', self.js)

    def test_javascript_com_sintaxe_valida(self):
        # o resto dos testes lê texto; um parêntese perdido só aparecia no navegador
        import shutil, subprocess
        node = shutil.which("node")
        if not node:
            self.skipTest("node não instalado")
        for arq in ("board.js", "core.js"):
            r = subprocess.run([node, "--check", str(WEB / arq)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
    def test_toast_do_desfazer_oferece_refazer(self):
        core = (WEB / "core.js").read_text()
        self.assertIn("opt.acao", core)
        self.assertIn('acao:{rotulo:"Refazer",fn:refazer}', self.js)
        self.assertIn('post("/api/refazer",{})', self.js)
        self.assertIn("async function refazer()", self.js)


if __name__ == "__main__":
    unittest.main()


class SemColisao(unittest.TestCase):
    def test_status_do_consumo_nao_usa_classes_genericas(self):
        # ".r" é a linha flex do painel e ".w"/".ok" são genéricas: o status usa prefixo s-
        js = (WEB / "board.js").read_text()
        self.assertIn('"s-r":p>=80?"s-w":"s-ok"', js)
        self.assertNotIn('"v r"', js)


class Navegacao(unittest.TestCase):
    def test_trocar_de_visao_limpa_filtros(self):
        js = (WEB / "board.js").read_text()
        self.assertIn("function irVisao(k){if(CUR)fechar({nopush:true});limpaFiltros();", js)


class Detalhe(unittest.TestCase):
    def test_sem_rotulos_e_acoes_uniformes(self):
        js, html, css = (WEB / "board.js").read_text(), (WEB / "index.html").read_text(), (WEB / "base.css").read_text()
        for r in ('"Campos"', '"Detalhes"'):
            self.assertNotIn(r, js)
        self.assertNotIn("Ações</span>", html)
        self.assertIn(".acoes button{width:100%;text-align:center", css)


class Rascunho(unittest.TestCase):
    def test_rascunho_vive_no_detalhe_sem_popup(self):
        js, html = (WEB / "board.js").read_text(), (WEB / "index.html").read_text()
        self.assertNotIn('id="dr"', html)
        self.assertNotIn('"#dr', js)
        self.assertIn("async function rascunho(c,box)", js)
        self.assertNotIn("Revisar rascunho", js)
        self.assertIn("await load();volta()", js)  # não oculta o rascunho após aprovar/ajustar
        self.assertNotIn("else box.replaceChildren()", js)
        self.assertIn("lin,det,...(ab?[ab]:[]),...(temRascunho(c)?[rs]:[]))", js)  # rascunho depois dos detalhes e do campo "abaixo" (o conteúdo principal editável, se houver, vem antes)

    def test_aprovado_mostra_status_no_lugar_do_botao(self):
        js = (WEB / "board.js").read_text()
        self.assertIn('pend=x.pendente&&!aprovado', js)  # card com rascunho_status: sem botão Aprovar nem atalho a
        self.assertIn('...(aprovado?[chip("✓ "+aprovado,"ok")]:pend?[ap]:[])', js)  # o status ocupa o lugar do botão
        self.assertIn("RK.a=pend?()=>ap.click():null", js)


class AtalhosAcoes(unittest.TestCase):
    """Incidente de 2026-11-08: "1" no detalhe tirou um cartão da sprint. Agora a tecla só abre a confirmação."""

    def setUp(self):
        self.js = (WEB / "board.js").read_text()

    def test_tecla_de_acao_so_clica_o_botao_e_o_botao_confirma_antes(self):
        self.assertIn('x.dataset.tecla===e.key', self.js)
        self.assertIn("e.onclick=async()=>{if(!await confirma(bt.rotulo", self.js)  # nada roda antes do pop-up
        self.assertIn('ap.onclick=async()=>{if(await confirma("Aprovar rascunho"', self.js)
        self.assertIn("acao:async a=>{if(!await confirma(", self.js)  # atalho de projeto do tipo acao também
        self.assertNotIn('$("#dta").children[+e.key-1]', self.js)  # sem número de ação
        self.assertIn('/^[1-9]$/.test(e.key)&&vNomes()[+e.key-1]){e.preventDefault();irVisao', self.js)  # 1-9 = abas

    def test_trava_depois_do_popup(self):
        self.assertIn("LOCK=Date.now()+350", self.js)
        self.assertIn("if(Date.now()<LOCK){e.preventDefault();return}", self.js)  # Esc/Enter do pop-up não fecha o detalhe
        self.assertIn('$("#dcs").focus()', self.js)  # Enter confirma


class Popups(unittest.TestCase):
    def test_popup_sem_bordas_de_cabecalho_e_rodape_nem_corpo_arredondado(self):
        css, html = (WEB / "base.css").read_text(), (WEB / "index.html").read_text()
        self.assertIn(".dh{flex:none;padding:14px 16px 10px}", css)
        self.assertIn(".row.df{flex:none;margin:0;padding:10px 16px;background:var(--background)}", css)
        self.assertIn('id="dmb"', html)
        self.assertNotIn('class="db md" id="dmb"', html)
        self.assertIn("#dmb button.lst{border-radius:0;background:var(--card)}", css)


class TeclasJK(unittest.TestCase):
    def test_j_anterior_k_proximo(self):
        js = (WEB / "board.js").read_text()
        self.assertEqual(js.count('(e.key==="k"?1:-1)'), 2)  # lista e detalhe
        self.assertNotIn('(e.key==="j"?1:-1)', js)


class Movimento(unittest.TestCase):
    def test_transicoes_sutis_e_respeito_a_movimento_reduzido(self):
        js, css = (WEB / "board.js").read_text(), (WEB / "base.css").read_text()
        self.assertIn("!document.startViewTransition||calmo()||document.hidden", js)  # aba em segundo plano não anima
        self.assertIn("c.animate([{transform:", js)  # FLIP ao mover cartão
        self.assertIn(".aba-ind{", css)
        self.assertIn("@media(prefers-reduced-motion:reduce){*,", css)
        for k in ("transition:all", "animation:spin"):
            self.assertNotIn(k, css)


class Faixas(unittest.TestCase):
    def test_faixas_sem_bordas_e_rodape_realcado(self):
        css = (WEB / "base.css").read_text()
        self.assertIn("height:28px;padding:0 16px;background:var(--column)", css)
        for seletor in ("header{display:flex", "#fb{flex:none", "#rod{flex:none"):
            linha = next(l for l in css.splitlines() if l.startswith(seletor))
            self.assertNotIn("border-bottom", linha, seletor)
            self.assertNotIn("border-top", linha, seletor)


class SemLinhaDeDicas(unittest.TestCase):
    def test_linha_de_dicas_removida(self):
        js, html, css = (WEB / "board.js").read_text(), (WEB / "index.html").read_text(), (WEB / "base.css").read_text()
        self.assertNotIn('id="dicas"', html)
        self.assertNotIn("function dicas()", js)
        self.assertNotIn("uso(", js)  # sem referência ao contador da linha removida
        self.assertNotIn(".dicas", css)


class BarraDeFiltros(unittest.TestCase):
    def test_barra_com_fundo_col_e_campos_em_card(self):
        css = (WEB / "base.css").read_text()
        self.assertIn("padding:6px 16px;background:var(--column)}", css)
        self.assertIn("#fb input,#fb select{background:var(--card)}", css)
        self.assertIn("#det .pn-h{background:var(--column)}", css)  # barra de título do detalhe


class CssIntegro(unittest.TestCase):
    def test_chaves_balanceadas_e_media_fechado(self):
        # incidente de 2026-11-08: uma edição deixou "@media(hover:none){kbd," aberto e o navegador descartou o resto da folha
        css = re.sub(r"/\*.*?\*/", "", (WEB / "base.css").read_text(), flags=re.S)
        nivel = 0
        for ch in css:
            nivel += ch == "{"
            nivel -= ch == "}"
            self.assertGreaterEqual(nivel, 0)
        self.assertEqual(nivel, 0)

    def test_sem_regra_com_seletor_pendurado(self):
        css = (WEB / "base.css").read_text()
        self.assertNotRegex(css, r",\s*#dmb button\.lst\{display:flex")


class ConfirmacaoExplicita(unittest.TestCase):
    def test_item_destacado_e_botoes_com_resultado_explicito(self):
        js, css = (WEB / "board.js").read_text(), (WEB / "base.css").read_text()
        self.assertIn('el("strong",null,o.item||"")', js)
        self.assertIn("#dc .ci{background:var(--card);border-left:4px solid var(--accent)", css)
        self.assertIn('o.manter||"Manter como está"', js)
        self.assertIn('Aprovar rascunho', js)


class FuncoesReferenciadas(unittest.TestCase):
    def test_toda_funcao_chamada_pelas_teclas_existe(self):
        # incidente de 2026-11-08: uma remoção em bloco levou junto "aprovacoes()" e a tecla "a" parou
        js = (WEB / "board.js").read_text()
        for nome in ("aprovacoes", "atalhos", "irVisao", "abrir", "fechar", "desfazer", "novo", "aplicarFiltro", "confirma", "caixa"):
            self.assertRegex(js + (WEB / "core.js").read_text(), rf"(async )?function {nome}\(", nome)


class ListaDeAprovacoes(unittest.TestCase):
    def test_so_lista_o_que_ainda_aguarda_ok(self):
        js = (WEB / "board.js").read_text()
        self.assertIn('const aguardaOK=c=>"rascunho_pendente" in c?c.rascunho_pendente==="1":temRascunho(c)', js)
        self.assertNotIn('caixa("Aprovações', js)  # sem pop-up de aprovações: o bloco do painel lateral o substitui


class BotaoDeAprovacoes(unittest.TestCase):
    def test_botao_visivel_e_select_solta_o_foco(self):
        js = (WEB / "board.js").read_text()
        self.assertNotIn('el("button",null,"Aprovações")', js)  # sem botão no topo (decisão de 10/11); a tecla a vai ao bloco do painel
        self.assertIn("function aprovacoes()", js)
        self.assertIn("empurra(true);s.blur()", js)

class PainelLateral(unittest.TestCase):
    def setUp(self):
        self.js, self.html, self.css = (WEB / "board.js").read_text(), (WEB / "index.html").read_text(), (WEB / "base.css").read_text()

    def test_painel_indicador_resumo_lista_e_rodape(self):
        js, css = self.js, self.css
        self.assertIn('const ln=el("div","ind-lin");ln.append(el("strong",null,i.rotulo)', js)  # el() não recebe filhos: append depois  # barra primeiro; rótulo embaixo e texto (dias) à direita
        self.assertIn('el("div","stats")', js)  # números grandes lado a lado, rótulo pequeno embaixo
        self.assertRegex(css, r"\.side-block \.stats\{display:flex;flex-wrap:wrap")
        self.assertRegex(css, r"\.side-block \.stat b\{font-size:24px")
        self.assertIn('el("span","sub-lin")', js)  # rótulos da lista em linha separada
        self.assertIn('RCT.title=', js)  # o rodapé explica "N de M cartões"

    def test_varios_rascunhos_em_blocos_em_sequencia(self):
        js = (WEB / "board.js").read_text()
        self.assertIn('el("div","rasc-item rasc")', js)
        self.assertIn("rascunhoUm(c,b,k,", js)
        self.assertNotIn("abas-rasc", (WEB / "base.css").read_text())  # sem abas: blocos separados
        self.assertIn(".rasc-varios{border:0;background:none", (WEB / "base.css").read_text())  # cada rascunho é uma caixa própria, com espaço entre elas

    def test_links_externos_abrem_em_nova_aba(self):
        # links http(s) do painel e do detalhe: target _blank (com noopener); regressão de 10/11
        self.assertIn('if(/^https?:\\/\\//.test(i.url))a.target="_blank"', self.js)
        self.assertIn('t.rel="noopener noreferrer";t.target="_blank"', self.js)

    def test_links_longos_com_ellipsis_sem_rolagem_horizontal(self):
        self.assertRegex(self.css, r"\.side-block a,[^{]*\{[^}]*text-overflow:ellipsis[^}]*white-space:nowrap")
        self.assertIn("max-width:100%", self.css)

    def test_regiao_nomeada_e_botao_com_aria(self):
        self.assertIn('<aside id="lateral" class="side-panel" aria-label="Painel lateral" hidden>', self.html)
        self.assertIn('id="plbtn"', self.html)
        self.assertIn('aria-expanded="false" aria-controls="lateral"', self.html)
        self.assertLess(self.html.index('id="board"'), self.html.index('id="lateral"'))  # foco: lista antes do painel

    def test_largura_400_e_gaveta_abaixo_de_1280(self):
        self.assertIn("--side-width:400px", (WEB / "tokens.css").read_text())
        self.assertIn("@media(width<1280px){\n  .side-panel{position:fixed", self.css)

    def test_tecla_p_nos_dois_lados(self):
        self.assertIn('"/?jknza123456789p"', self.js)
        self.assertIn('e.key==="p"&&!CUR&&PL', self.js)  # só nas listas e só se a visão tem painel (sem painel, p não faz nada)

    def test_estado_por_quadro_e_aba_em_try(self):
        self.assertIn('"pl:"+Q.id+":"+VISAO', self.js)
        self.assertIn("try{return localStorage.getItem(PLK())}catch(e){return null}", self.js)

    def test_sem_config_o_painel_e_escondido(self):
        self.assertIn("if(!cfg){PL=null;plAplica();return}", self.js)
        self.assertIn("if(!tem||CUR){p.hidden=true;return}", self.js)
        self.assertIn('$("#area").hidden=!!CUR', self.js)

    def test_foco_volta_ao_botao_ao_fechar(self):
        self.assertIn('if(!n)$("#plbtn").focus()', self.js)

    def test_aprovacoes_do_cabecalho_abrem_o_bloco_do_painel(self):
        self.assertIn('PL.blocos.some(b=>b.tipo==="aprovacoes")', self.js)
        self.assertIn("s.dataset.tipo=b.tipo", self.js)
        self.assertIn("[data-tipo=\"aprovacoes\"] button", self.js)

    def test_tabelas_em_secoes_empilhadas(self):
        self.assertIn("Array.isArray(v.tabela)", self.js)
        self.assertIn('b.className="lst stack"', self.js)
        self.assertIn("main.stack{flex-direction:column", self.css)


class DetalheComBlocos(unittest.TestCase):
    def setUp(self):
        self.js, self.css = (WEB / "board.js").read_text(), (WEB / "base.css").read_text()

    def test_campos_movidos_nao_ficam_duplicados_na_esquerda(self):
        self.assertIn("filter(f=>!fora.has(f.campo)).forEach(f=>L.append(campoCtl(c,f)))", self.js)
        self.assertIn('...(D.principal?[D.principal]:[])', self.js)

    def test_acoes_continuam_no_dta_e_blocos_na_direita(self):
        self.assertIn('if(b.tipo==="acoes"){nos.push($("#dta"));return}', self.js)
        self.assertIn("R.replaceChildren(...nos)", self.js)
        self.assertIn("detalheLateral(c);alturaTitulo()", self.js)

    def test_caminho_de_arquivo_nunca_vira_link(self):
        self.assertIn('/^https?:\\/\\//.test(v)', self.js)
        self.assertIn('v.split("/").pop()', self.js)  # só o nome do arquivo, com o caminho no title

    def test_ligar_tarefas_pede_confirmacao(self):
        self.assertIn('confirma("Ligar tarefas"', self.js)

    def test_blocos_sem_dado_somem_e_historico_vem_do_servidor(self):
        self.assertIn('/api/historico?id="', self.js)
        self.assertIn("if(ok)nos.push(s)", self.js)

    def test_blocos_grafico_calendario_acao(self):
        self.assertIn('b.tipo==="grafico"', self.js)
        self.assertIn('b.tipo==="calendario"', self.js)
        self.assertIn('b.tipo==="acao"', self.js)
        self.assertIn("td.mark{background:var(--primary);color:var(--on-primary)", self.css)  # par de tokens já coberto pelo teste de contraste
