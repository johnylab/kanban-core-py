"""Esquema declarativo de um quadro (quadro.json) e o contrato do adaptador.

Um quadro NÃO tem JS nem CSS próprios: o JSON diz colunas, cartão, visões, filtros, ações e comandos; o adaptador (Python)
entrega os dados e executa as ações. Chips condicionais são avaliados AQUI (não no navegador), então o JS só desenha."""
import copy
from datetime import date
import json
import os
import re

TONS = ("neutro", "info", "sucesso", "aviso", "perigo")
CHAVES = {"versao", "id", "nome", "porta", "base", "adaptador", "filtro", "coluna", "cartao", "filtros", "visoes",
          "acoes", "comandos", "aprovacao", "teclado", "desfazer", "painel", "novo", "inicio", "rodape", "atalhos", "painel_lateral", "detalhe"}
TIPOS_VISAO = ("colunas", "lista", "tabela")
LARGURAS = ("normal", "media", "larga", "total")  # 360, 560, 780 e 1000 px (nome da classe sem "md": .md é o texto markdown)
TIPOS_CAMPO = ("texto", "longo", "data", "select")
CHAVES_BASE_SOBREPOSTAS = {"id", "nome", "porta", "base", "filtro", "atalhos", "rodape", "filtros", "cartao", "visoes", "painel_lateral", "detalhe"}  # o que um quadro "base: x" pode mudar sozinho
WIDGETS_RODAPE = ("progresso", "medidor", "resumo", "contagem", "mensagem", "atalhos", "servidor")  # widgets do rodapé (board.js)
TIPOS_ATALHO = ("abrir", "filtro", "visao", "acao", "url")
TECLAS_GLOBAIS = set("/?jknza123456789p")  # reservadas pelo núcleo (board.js)
OPERADORES = ("igual", "existe", "vazio", "em")


class ErroQuadro(ValueError):
    def __init__(self, erros):
        self.erros = list(erros)
        super().__init__("quadro inválido:\n- " + "\n- ".join(self.erros))


class ErroAcao(Exception):
    """Levantada por uma ação do adaptador para devolver 400 com uma mensagem ao usuário."""


class Adaptador:
    """Contrato do adaptador (só Python). O núcleo faz o resto: HTTP, segurança, filtros, visões, chips, tema, atalhos."""
    acoes = {}            # nome -> função(dados: dict) -> dict      (levantar ErroAcao para recusar)
    comandos = {}         # nome -> função() -> str                  (barra de comandos)
    raizes_leitura = ()   # pastas de onde o painel pode ler .md
    rotas = {}            # rotas extras da API: {("GET", "/api/x"): função(consulta, corpo) -> objeto JSON}

    def estado(self, filtros):
        """Devolve {"cartoes": [{"id": ..., ...}], "indicadores": [{"rotulo","valor","meta","tom"}], ...}. Todo cartão tem id."""
        raise NotImplementedError

    def detalhe(self, id):
        """Markdown do painel do cartão (ou None se o id não existe)."""
        return None

    def versao(self):
        """Texto que muda quando os dados mudam; o navegador só redesenha se mudar."""
        return "0"

    def arquivo_aprovavel(self, id):
        """Caminho absoluto do .md de rascunho do cartão (ou None se o cartão não tem rascunho). O cliente nunca informa caminho."""
        return None

    def arquivos_aprovaveis(self, id):
        """Todos os .md de rascunho do cartão (caminhos absolutos). Padrão: o de arquivo_aprovavel. Com mais de um, o detalhe mostra uma aba por rascunho."""
        c = self.arquivo_aprovavel(id)
        return [c] if c else []

    def desfazer(self):
        """Desfaz a última alteração (só chamado se o quadro.json tem "desfazer": true). Devolve {"saida": texto}; ErroAcao se não há o que desfazer."""
        raise ErroAcao("este quadro não sabe desfazer")

    def refazer(self):
        """Refaz o último desfazer (só chamado se o quadro.json tem "desfazer": true). Devolve {"saida": texto}; ErroAcao se não há o que refazer."""
        raise ErroAcao("este quadro não sabe refazer")

    def atividade(self, limite):
        """Opcional, para o bloco 'atividade' do painel lateral: lista de {"texto", "quando", "detalhes"?} das últimas mudanças ("detalhes": lista de textos curtos que seguem o "quando"). Sem ela, o bloco não aparece."""
        return []

    def historico(self, id, limite):
        """Opcional, para o bloco 'historico' do detalhe: lista de {"texto", "quando"} do cartão, mais recente primeiro. Sem ela, o bloco não aparece."""
        return []

    def ao_aprovar(self, id, arquivo):
        """Gancho depois de aprovar o rascunho do cartão. Pode devolver {"saida": texto}."""

    def ao_ajustar(self, id, obs):
        """Gancho depois de pedir ajuste no rascunho do cartão. Pode devolver {"saida": texto}."""


def _cond_erros(c, onde, erros):
    if not isinstance(c, dict) or not c:
        erros.append(f"{onde}: condição deve ser um objeto não vazio")
        return
    for k, v in c.items():
        if k in ("e", "ou"):
            if not isinstance(v, list) or not v:
                erros.append(f"{onde}.{k}: lista de condições")
            else:
                for i, s in enumerate(v):
                    _cond_erros(s, f"{onde}.{k}[{i}]", erros)
        elif k == "nao":
            _cond_erros(v, f"{onde}.nao", erros)
        elif k == "campo":
            if not isinstance(v, str) or not v:
                erros.append(f"{onde}.campo: nome do campo")
        elif k in OPERADORES:
            pass
        else:
            erros.append(f"{onde}: chave desconhecida '{k}'")
    if "campo" in c and not any(o in c for o in OPERADORES):
        erros.append(f"{onde}: informe um operador ({', '.join(OPERADORES)})")
    if "campo" not in c and not any(k in c for k in ("e", "ou", "nao")):
        erros.append(f"{onde}: falta 'campo' ou e/ou/nao")


def avaliar(c, cartao):
    """Avalia a condição (sem eval) sobre o dict do cartão."""
    if "e" in c:
        return all(avaliar(s, cartao) for s in c["e"])
    if "ou" in c:
        return any(avaliar(s, cartao) for s in c["ou"])
    if "nao" in c:
        return not avaliar(c["nao"], cartao)
    v = cartao.get(c["campo"])
    vazio = v is None or v == "" or v == [] or v == {}
    if "igual" in c:
        return v == c["igual"]
    if "em" in c:
        return v in c["em"]
    if "existe" in c:
        return (not vazio) == bool(c["existe"])
    if "vazio" in c:
        return vazio == bool(c["vazio"])
    return False


def _filtro_erros(f, onde, erros):
    if not isinstance(f, dict):
        erros.append(f"{onde}: deve ser um objeto campo -> valor ou lista de valores")
        return
    for k, v in f.items():
        if not isinstance(v, (str, int, bool, list)) or (isinstance(v, list) and not v):
            erros.append(f"{onde}.{k}: valor, ou lista não vazia de valores")


def filtrar(cartoes, filtro):
    """Mantém os cartões cujos campos batem com o filtro (campo -> valor | lista de valores; E entre campos)."""
    def bate(c):
        for k, v in (filtro or {}).items():
            alvos = v if isinstance(v, list) else [v]
            if str(c.get(k, "")) not in [str(a) for a in alvos]:
                return False
        return True
    return [c for c in cartoes if bate(c)]


TIPOS_BLOCO = ("indicador", "indicadores", "lista", "contagem", "resumo", "texto", "links", "aprovacoes", "atividade", "grafico", "calendario", "acao")  # blocos do painel lateral (board.js)
MAX_BLOCOS = 6


def _bloco_erros(b, onde, erros):
    if not isinstance(b, dict) or b.get("tipo") not in TIPOS_BLOCO:
        erros.append(f"{onde}: bloco precisa de 'tipo' entre {', '.join(TIPOS_BLOCO)}")
        return
    t = b["tipo"]
    if not isinstance(b.get("titulo", ""), str):
        erros.append(f"{onde}.titulo: texto")
    if t == "indicador" and not (isinstance(b.get("indicador"), str) and b["indicador"]):
        erros.append(f"{onde}.indicador: id de um indicador do adaptador")
    if t in ("lista", "contagem"):
        _filtro_erros(b.get("onde"), onde + ".onde", erros)
    if t in ("grafico", "calendario"):
        if "onde" in b:
            _filtro_erros(b["onde"], onde + ".onde", erros)
        if not (isinstance(b.get("por" if t == "grafico" else "campo"), str) and b.get("por" if t == "grafico" else "campo")):
            erros.append(f"{onde}.{'por' if t == 'grafico' else 'campo'}: nome de campo")
    if t == "acao" and not (isinstance(b.get("rotulo"), str) and b["rotulo"]):
        erros.append(f"{onde}.rotulo: texto do botão (abre o formulário de 'novo')")
    if t == "contagem" and not isinstance(b.get("rotulo"), str):
        erros.append(f"{onde}.rotulo: texto")
    if t in ("lista", "atividade", "grafico") and "limite" in b and not (isinstance(b["limite"], int) and not isinstance(b["limite"], bool) and b["limite"] > 0):
        erros.append(f"{onde}.limite: inteiro maior que zero")
    if t == "indicadores" and not (isinstance(b.get("ids"), list) and b["ids"] and all(isinstance(x, str) for x in b["ids"])):
        erros.append(f"{onde}.ids: lista de ids de indicadores do adaptador")
    for k in ("ordenar", "mostrar"):
        if t in ("lista", "aprovacoes") and k in b and not (isinstance(b[k], list) and all(isinstance(x, str) for x in b[k])):
            erros.append(f"{onde}.{k}: lista de campos")
    if t == "texto" and not (isinstance(b.get("markdown"), str) and b["markdown"].strip()):
        erros.append(f"{onde}.markdown: texto não vazio")
    if t in ("resumo", "links"):
        itens = b.get("itens")
        if not (isinstance(itens, list) and itens):
            erros.append(f"{onde}.itens: lista não vazia")
        else:
            for i, it in enumerate(itens):
                if not (isinstance(it, dict) and isinstance(it.get("rotulo"), str)):
                    erros.append(f"{onde}.itens[{i}]: {{rotulo, " + ("onde}" if t == "resumo" else "url}"))
                elif t == "resumo":
                    _filtro_erros(it.get("onde"), f"{onde}.itens[{i}].onde", erros)
                elif not str(it.get("url", "")).startswith(("http://", "https://", "/")):
                    erros.append(f"{onde}.itens[{i}].url: http(s) ou caminho do próprio quadro")


def _painel_lateral_erros(p, onde, erros):
    if not isinstance(p, dict) or set(p) - {"aberto", "blocos"}:
        erros.append(f"{onde}: {{aberto?, blocos}}")
        return
    if not isinstance(p.get("aberto", True), bool):
        erros.append(f"{onde}.aberto: verdadeiro ou falso")
    bs = p.get("blocos")
    if not (isinstance(bs, list) and 1 <= len(bs) <= MAX_BLOCOS):
        erros.append(f"{onde}.blocos: de 1 a {MAX_BLOCOS} blocos")
        return
    for i, b in enumerate(bs):
        _bloco_erros(b, f"{onde}.blocos[{i}]", erros)


TIPOS_DETALHE = ("acoes", "copiar", "marcadores", "prazos", "links", "relacionados", "buscar", "historico", "texto")  # blocos da coluna direita do detalhe (board.js)


def _marcadores_erros(ms, erros):
    """detalhe.marcadores: pílulas editáveis no centro do detalhe; {campo, rotulo?, exibe?, tom?, rotulos?}."""
    if not (isinstance(ms, list) and len(ms) <= 6):
        erros.append("detalhe.marcadores: lista de até 6 marcadores")
        return
    for i, m in enumerate(ms):
        onde = f"detalhe.marcadores[{i}]"
        if not isinstance(m, dict) or set(m) - {"campo", "rotulo", "exibe", "tom", "rotulos"} or not (isinstance(m.get("campo"), str) and m["campo"]):
            erros.append(f"{onde}: {{campo, rotulo?, exibe?, tom?, rotulos?}}")
            continue
        if not all(isinstance(m.get(k, ""), str) for k in ("rotulo", "exibe", "tom")):
            erros.append(f"{onde}: rotulo, exibe e tom são texto")
        r = m.get("rotulos", {})
        if not (isinstance(r, dict) and all(isinstance(k, str) and isinstance(v, str) for k, v in r.items())):
            erros.append(f"{onde}.rotulos: {{valor: texto da opção}}")


def _detalhe_erros(d, erros):
    if not isinstance(d, dict) or set(d) - {"principal", "abaixo", "sem_chips", "lateral", "marcadores"}:
        erros.append("detalhe: {principal?: campo editável no centro, abaixo?: campo editável sob a descrição, sem_chips?: [campos de chip omitidos no detalhe], marcadores?: [marcadores], lateral: [blocos]}")
        return
    _marcadores_erros(d.get("marcadores", []), erros)
    if "principal" in d and not (isinstance(d["principal"], str) and d["principal"]):
        erros.append("detalhe.principal: nome de campo")
    if "abaixo" in d and not (isinstance(d["abaixo"], str) and d["abaixo"]):
        erros.append("detalhe.abaixo: nome de campo")
    if "sem_chips" in d and not (isinstance(d["sem_chips"], list) and all(isinstance(x, str) and x for x in d["sem_chips"])):
        erros.append("detalhe.sem_chips: lista de nomes de campo")
    lat = d.get("lateral", [])
    if not (isinstance(lat, list) and len(lat) <= 8):
        erros.append("detalhe.lateral: lista de até 8 blocos")
        return
    for i, b in enumerate(lat):
        onde = f"detalhe.lateral[{i}]"
        if not isinstance(b, dict) or b.get("tipo") not in TIPOS_DETALHE:
            erros.append(f"{onde}: bloco precisa de 'tipo' entre {', '.join(TIPOS_DETALHE)}")
            continue
        t = b["tipo"]
        if not isinstance(b.get("titulo", ""), str):
            erros.append(f"{onde}.titulo: texto")
        if t == "marcadores" and not (isinstance(b.get("campos"), list) and b["campos"] and all(isinstance(x, str) for x in b["campos"])):
            erros.append(f"{onde}.campos: lista de campos")
        if t in ("relacionados", "buscar") and not (isinstance(b.get("campo"), str) and b["campo"]):
            erros.append(f"{onde}.campo: campo que guarda o id do cartão ligado")
        if t == "links" and not (isinstance(b.get("itens"), list) and b["itens"] and all(
                isinstance(x, dict) and ((isinstance(x.get("rotulo"), str) and isinstance(x.get("campo"), str)) or isinstance(x.get("lista"), str)) for x in b["itens"])):
            erros.append(f"{onde}.itens: lista de {{rotulo, campo}} ou {{lista}}")
        if t == "copiar" and not (isinstance(b.get("campo"), str) and b["campo"]):
            erros.append(f"{onde}.campo: campo cujo valor aparece com o ícone de copiar")
        if t == "prazos" and not all(isinstance(b.get(k, ""), str) for k in ("campo", "agenda")):
            erros.append(f"{onde}: 'campo' (data) e 'agenda' são nomes de campo")
        if t == "historico" and "limite" in b and not (isinstance(b["limite"], int) and not isinstance(b["limite"], bool) and b["limite"] > 0):
            erros.append(f"{onde}.limite: inteiro maior que zero")
        if t == "texto" and not (isinstance(b.get("markdown"), str) and b["markdown"].strip()):
            erros.append(f"{onde}.markdown: texto não vazio")


def _coluna_erros(c, onde, erros):
    if not (isinstance(c, dict) and isinstance(c.get("campo"), str) and isinstance(c.get("valores"), dict) and c["valores"]
            and all(isinstance(t, str) for t in c["valores"].values())):
        erros.append(f"{onde}: {{campo: texto, valores: {{valor: título}}}}")
    elif any(k not in ("campo", "valores", "mover") for k in c) or not isinstance(c.get("mover", ""), str):
        erros.append(f"{onde}: chaves permitidas campo, valores, mover (nome de ação)")


def _campo_erros(c, onde, erros):
    if not (isinstance(c, dict) and isinstance(c.get("campo"), str) and isinstance(c.get("rotulo"), str)):
        erros.append(f"{onde}: {{campo, rotulo, tipo?, opcoes?}}")
        return
    if c.get("tipo", "texto") not in TIPOS_CAMPO:
        erros.append(f"{onde}.tipo: use um de {', '.join(TIPOS_CAMPO)}")
    o = c.get("opcoes")
    ok = (isinstance(o, list) and o) or (isinstance(o, dict) and o and ((list(o) == ["de"] and isinstance(o["de"], str))
          or (list(o) != ["de"] and all(isinstance(v, str) for v in o.values()))))
    if c.get("tipo") == "select" and not ok:
        erros.append(f"{onde}.opcoes: lista de valores, {{de: campo}} ou {{valor: rótulo}}")
    if "se" in c:
        _cond_erros(c["se"], onde + ".se", erros)


def _form_erros(f, nome, erros, com_botoes):
    if not isinstance(f, dict):
        erros.append(f"{nome}: deve ser um objeto")
        return
    permitidas = {"campos", "salvar", "botoes"} if com_botoes else {"campos", "acao", "rotulo", "botao"}
    for k in f:
        if k not in permitidas:
            erros.append(f"{nome}: chave desconhecida '{k}'")
    for i, c in enumerate(f.get("campos", [])):
        _campo_erros(c, f"{nome}.campos[{i}]", erros)
    ac = "salvar" if com_botoes else "acao"
    if ac in f and not isinstance(f[ac], str):
        erros.append(f"{nome}.{ac}: nome de ação")
    vistas_botoes = set()
    for i, b in enumerate(f.get("botoes", []) if com_botoes else []):
        onde = f"{nome}.botoes[{i}]"
        if not (isinstance(b, dict) and isinstance(b.get("rotulo"), str) and isinstance(b.get("acao"), str)):
            erros.append(f"{onde}: {{rotulo, acao, dados?, se?, confirmar?, estilo?, tecla?, manter?, ok?}}")
            continue
        if "se" in b:
            _cond_erros(b["se"], onde + ".se", erros)
        if "dados" in b and not isinstance(b["dados"], dict):
            erros.append(f"{onde}.dados: objeto")
        for k in ("manter", "ok", "confirmar"):
            if k in b and not isinstance(b[k], str):
                erros.append(f"{onde}.{k}: texto")
        if "tecla" in b:
            t = b["tecla"]
            if not (isinstance(t, str) and len(t) == 1 and t not in TECLAS_GLOBAIS):
                erros.append(f"{onde}.tecla: 1 caractere, não reservado ({''.join(sorted(TECLAS_GLOBAIS))})")
            elif t in vistas_botoes:
                erros.append(f"{onde}.tecla: '{t}' repetida")
            vistas_botoes.add(t)


def validar(q):
    """Devolve a lista de erros (vazia se o quadro é válido). Não levanta."""
    erros = []
    if not isinstance(q, dict):
        return ["o quadro deve ser um objeto JSON"]
    for k in q:
        if k not in CHAVES:
            erros.append(f"chave desconhecida '{k}'")
    if not isinstance(q.get("id"), str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", q.get("id") or ""):
        erros.append("id: texto em minúsculas, números e hífens")
    if not isinstance(q.get("nome"), str) or not q.get("nome"):
        erros.append("nome: texto obrigatório")
    p = q.get("porta")
    if isinstance(p, bool) or not isinstance(p, int) or not 1024 <= p <= 65535:
        erros.append("porta: inteiro entre 1024 e 65535")
    if ("base" in q) == ("adaptador" in q):
        erros.append("informe exatamente um entre 'base' e 'adaptador'")
    for k in ("base", "adaptador"):
        if k in q and (not isinstance(q[k], str) or not re.fullmatch(r"[A-Za-z_][\w.]*", q[k])):
            erros.append(f"{k}: nome de módulo/base válido")
    if "filtro" in q:
        _filtro_erros(q["filtro"], "filtro", erros)
    if "coluna" in q:
        _coluna_erros(q["coluna"], "coluna", erros)
    if "cartao" in q:
        c = q["cartao"]
        if not isinstance(c, dict) or not isinstance(c.get("titulo"), str):
            erros.append("cartao: objeto com 'titulo' (nome de campo)")
        else:
            for k in c:
                if k not in ("titulo", "chips", "extra", "borda"):
                    erros.append(f"cartao: chave desconhecida '{k}'")
            for i, ch in enumerate(c.get("chips", [])):
                if isinstance(ch, str):
                    continue
                onde = f"cartao.chips[{i}]"
                if not isinstance(ch, dict) or not (("campo" in ch) ^ ("texto" in ch)):
                    erros.append(f"{onde}: use {{campo, tom?}} ou {{texto, se, tom?}}")
                    continue
                if ch.get("tom", "neutro") not in TONS:
                    erros.append(f"{onde}.tom: use um de {', '.join(TONS)}")
                if "tom_campo" in ch and not isinstance(ch["tom_campo"], str):
                    erros.append(f"{onde}.tom_campo: nome de campo cujo valor é o tom")
                if "texto" in ch:
                    if "se" not in ch:
                        erros.append(f"{onde}: chip com 'texto' precisa de 'se'")
                    else:
                        _cond_erros(ch["se"], f"{onde}.se", erros)
            if not all(isinstance(x, str) for x in c.get("extra", [])):
                erros.append("cartao.extra: lista de nomes de campo")
            b = c.get("borda")
            if b is not None and not (isinstance(b, dict) and isinstance(b.get("campo"), str) and isinstance(b.get("tons"), dict)
                                      and all(t in TONS for t in b["tons"].values())):
                erros.append("cartao.borda: {campo, tons: {valor: tom}}")
    for k in ("filtros", "acoes", "comandos"):
        if k in q and not (isinstance(q[k], list) and all(isinstance(x, str) and x for x in q[k])):
            erros.append(f"{k}: lista de nomes")
    if "visoes" in q:
        if not isinstance(q["visoes"], dict):
            erros.append("visoes: objeto nome -> visão")
        else:
            for n, v in q["visoes"].items():
                onde = f"visoes.{n}"
                if not isinstance(v, dict):
                    erros.append(f"{onde}: objeto")
                    continue
                for k in v:
                    if k not in ("titulo", "filtro", "ordenar", "agrupar", "tipo", "tabela", "descricao", "largura", "coluna", "painel_lateral"):
                        erros.append(f"{onde}: chave desconhecida '{k}'")
                if "filtro" in v:
                    _filtro_erros(v["filtro"], onde + ".filtro", erros)
                if "ordenar" in v and not (isinstance(v["ordenar"], list) and all(isinstance(x, str) for x in v["ordenar"])):
                    erros.append(f"{onde}.ordenar: lista de campos")
                if "painel_lateral" in v:
                    _painel_lateral_erros(v["painel_lateral"], onde + ".painel_lateral", erros)
                if "agrupar" in v and not isinstance(v["agrupar"], str):
                    erros.append(f"{onde}.agrupar: nome de campo")
                if "coluna" in v:
                    _coluna_erros(v["coluna"], onde + ".coluna", erros)
                if v.get("tipo") == "colunas" and "coluna" not in v and "coluna" not in q:
                    erros.append(f"{onde}: visão 'colunas' precisa de 'coluna' (na visão ou no quadro)")
                if v.get("largura", "normal") not in LARGURAS:
                    erros.append(f"{onde}.largura: use um de {', '.join(LARGURAS)}")
                if v.get("tipo", "lista") not in TIPOS_VISAO:
                    erros.append(f"{onde}.tipo: use um de {', '.join(TIPOS_VISAO)}")
                if v.get("tipo") == "tabela":
                    tb = v.get("tabela")
                    if isinstance(tb, list) and not (tb and all(isinstance(x, dict) and isinstance(x.get("tabela"), str) and isinstance(x.get("titulo"), str)
                                                                  and set(x) <= {"tabela", "titulo", "descricao"} for x in tb)):
                        erros.append(f"{onde}.tabela: lista de {{tabela, titulo, descricao?}}")
                    elif not isinstance(tb, (str, list)):
                        erros.append(f"{onde}: visão 'tabela' precisa de 'tabela' (nome devolvido pelo adaptador, ou lista de {{tabela, titulo}} em seções)")
    if "painel_lateral" in q:
        _painel_lateral_erros(q["painel_lateral"], "painel_lateral", erros)
    if "detalhe" in q:
        _detalhe_erros(q["detalhe"], erros)
    if "aprovacao" in q:
        a = q["aprovacao"]
        if not (isinstance(a, dict) and isinstance(a.get("campo"), str) and a["campo"] and set(a) <= {"campo", "marcar"}
                and isinstance(a.get("marcar", True), bool)):
            erros.append("aprovacao: {campo: campo do cartão que marca um rascunho, marcar?: verdadeiro/falso}")
    for chave in ("painel", "novo"):
        if chave in q:
            _form_erros(q[chave], chave, erros, com_botoes=(chave == "painel"))
    if "inicio" in q and q["inicio"] not in q.get("visoes", {}):
        erros.append("inicio: deve ser o nome de uma visão")
    if "rodape" in q:
        r = q["rodape"]
        if not (isinstance(r, list) and all(isinstance(w, str) and w in WIDGETS_RODAPE for w in r) and len(set(r)) == len(r)):
            erros.append(f"rodape: lista (sem repetir) de widgets entre {', '.join(WIDGETS_RODAPE)}")
    if "atalhos" in q:
        erros.extend(_atalhos_erros(q))
    # tecla de botão não pode colidir com atalho de projeto (as duas valem na tela de detalhe)
    if isinstance(q.get("painel"), dict) and isinstance(q.get("atalhos"), list):
        usadas = {a.get("tecla") for a in q["atalhos"] if isinstance(a, dict)}
        for i, b in enumerate(q["painel"].get("botoes", [])):
            if isinstance(b, dict) and b.get("tecla") in usadas:
                erros.append(f"painel.botoes[{i}].tecla: '{b['tecla']}' já é atalho de projeto")
    for k in ("teclado", "desfazer"):
        if k in q and not isinstance(q[k], bool):
            erros.append(f"{k}: verdadeiro ou falso")
    return erros


def _atalhos_erros(q):
    """atalhos: lista de {tecla, tipo, alvo, rotulo}; tecla de 1 caractere, sem repetir nem usar as reservadas."""
    a, erros, vistas = q["atalhos"], [], set()
    if not isinstance(a, list):
        return ["atalhos: lista de {tecla, tipo, alvo, rotulo}"]
    for i, x in enumerate(a):
        onde = f"atalhos[{i}]"
        if not (isinstance(x, dict) and set(x) <= {"tecla", "tipo", "alvo", "rotulo"} and {"tecla", "tipo", "alvo"} <= set(x)):
            erros.append(f"{onde}: {{tecla, tipo, alvo, rotulo?}}")
            continue
        t = x["tecla"]
        if not (isinstance(t, str) and len(t) == 1 and t not in TECLAS_GLOBAIS):
            erros.append(f"{onde}: tecla deve ter 1 caractere e não ser reservada ({''.join(sorted(TECLAS_GLOBAIS))})")
        elif t in vistas:
            erros.append(f"{onde}: tecla '{t}' repetida")
        vistas.add(t)
        tipo, alvo = x["tipo"], x["alvo"]
        if tipo not in TIPOS_ATALHO:
            erros.append(f"{onde}: tipo deve ser um de {', '.join(TIPOS_ATALHO)}")
        elif tipo == "filtro":
            if not (isinstance(alvo, dict) and alvo and set(alvo) <= set(q.get("filtros", [])) and all(isinstance(v, str) for v in alvo.values())):
                erros.append(f"{onde}: filtro precisa de {{filtro: valor}} com filtros declarados em 'filtros'")
        elif not (isinstance(alvo, str) and alvo):
            erros.append(f"{onde}: alvo deve ser texto")
        elif tipo == "visao" and alvo not in q.get("visoes", {}):
            erros.append(f"{onde}: visão '{alvo}' não existe")
        elif tipo == "acao" and alvo not in q.get("acoes", []):
            erros.append(f"{onde}: ação '{alvo}' não está em 'acoes'")
        if "rotulo" in x and not isinstance(x["rotulo"], str):
            erros.append(f"{onde}: rotulo deve ser texto")
    return erros


class Quadro:
    def __init__(self, dados):
        erros = validar(dados)
        if erros:
            raise ErroQuadro(erros)
        self.dados = copy.deepcopy(dados)
        self.id = dados["id"]
        self.nome = dados["nome"]
        self.porta = dados["porta"]
        self.base = dados.get("base")
        self.adaptador = dados.get("adaptador")
        self.filtro = dados.get("filtro", {})
        self.acoes = tuple(dados.get("acoes", ()))
        self.comandos = tuple(dados.get("comandos", ()))
        self.visoes = dados.get("visoes", {})
        self.filtros = tuple(dados.get("filtros", ()))

    def chips_de(self, cartao):
        """Chips do cartão já resolvidos: [{"texto": ..., "tom": ...}]. Campo vazio não gera chip."""
        saida = []
        for ch in self.dados.get("cartao", {}).get("chips", []):
            if isinstance(ch, str):
                ch = {"campo": ch}
            if "campo" in ch:
                v = cartao.get(ch["campo"])
                if v not in (None, "", [], {}):
                    tom = cartao.get(ch["tom_campo"]) if ch.get("tom_campo") else None
                    saida.append({"texto": str(v), "tom": tom if tom in TONS else ch.get("tom", "neutro"), "campo": ch["campo"]})
            elif avaliar(ch["se"], cartao):
                saida.append({"texto": ch["texto"], "tom": ch.get("tom", "neutro")})
        return saida

    def campos_de(self, cartao):
        """Campos do painel que valem para este cartão (os que têm 'se' só aparecem quando a condição é verdadeira)."""
        return [f for f in self.dados.get("painel", {}).get("campos", []) if "se" not in f or avaliar(f["se"], cartao)]

    def botoes_de(self, cartao):
        """Botões do painel para este cartão, já filtrados pela condição 'se' e com {campo} trocado pelo valor do cartão."""
        subst = lambda v: re.sub(r"\{(\w+)\}", lambda m: str(cartao.get(m.group(1), "")), v) if isinstance(v, str) else v
        saida = []
        for b in self.dados.get("painel", {}).get("botoes", []):
            if "se" in b and not avaliar(b["se"], cartao):
                continue
            saida.append({"rotulo": b["rotulo"], "acao": b["acao"], "dados": {k: subst(v) for k, v in b.get("dados", {}).items()},
                          "confirmar": b.get("confirmar", ""), "estilo": b.get("estilo", ""), "tecla": b.get("tecla", ""),
                          "manter": b.get("manter", ""), "ok": b.get("ok", "")})
        return saida

    def painel_lateral(self, visao, est, adaptador):
        """Painel lateral da visão já resolvido (o navegador só desenha). None se a visão não tem painel.
        Bloco vazio some (menos o 'resumo', que anuncia zero); o 'atividade' só existe se o adaptador souber contá-la."""
        v = self.visoes.get(visao) or {}
        cfg = v.get("painel_lateral", self.dados.get("painel_lateral"))
        if not cfg:
            return None
        cartoes = filtrar(est.get("cartoes", []), self.filtro)
        tit = self.dados.get("cartao", {}).get("titulo", "titulo")
        apr = (self.dados.get("aprovacao") or {}).get("campo")
        blocos = []
        for i, b in enumerate(cfg["blocos"]):
            t, r = b["tipo"], {"id": i, "tipo": b["tipo"], "titulo": b.get("titulo", "")}
            if t == "indicador":
                ind = next((x for x in est.get("indicadores", []) if x.get("id") == b["indicador"]), None)
                if ind is None:
                    continue
                r["indicador"] = ind
            elif t == "lista":
                cs = ordenar(filtrar(cartoes, b["onde"]), b.get("ordenar", []))[: b.get("limite", 8)]
                if not cs:
                    continue
                r.update(compacta=bool(b.get("compacta")), itens=[
                    {"id": c["id"], "titulo": str(c.get(tit, "")), "sub": rotulos(c, b.get("mostrar", []))} for c in cs])
            elif t == "indicadores":  # textos de indicadores do adaptador (o que antes ficava no rodapé)
                its = [x for i in b["ids"] for x in est.get("indicadores", []) if x.get("id") == i]
                if not its:
                    continue
                r["itens"] = [{"rotulo": str(x.get("rotulo", ""))} for x in its]
            elif t == "contagem":
                n = len(filtrar(cartoes, b["onde"]))
                if not n:
                    continue
                r.update(n=n, rotulo=b["rotulo"])
            elif t == "resumo":
                r["itens"] = [{"rotulo": it["rotulo"], "n": len(filtrar(cartoes, it["onde"]))} for it in b["itens"]]
            elif t == "grafico":  # barras: valores de um campo, do mais ao menos frequente
                cont = {}
                for c in filtrar(cartoes, b.get("onde")):
                    v = str(c.get(b["por"], ""))
                    if v:
                        cont[v] = cont.get(v, 0) + 1
                top = sorted(cont.items(), key=lambda x: (-x[1], x[0]))[: b.get("limite", 6)]
                if not top:
                    continue
                r["itens"] = [{"rotulo": k, "n": n} for k, n in top]
            elif t == "calendario":  # mês corrente: dia -> títulos dos cartões com a data (campo AAAA-MM-DD)
                hoje = date.today()
                mes = hoje.strftime("%Y-%m")
                dias = {}
                for c in filtrar(cartoes, b.get("onde")):
                    d = str(c.get(b["campo"], ""))
                    if d.startswith(mes) and len(d) == 10:
                        dias.setdefault(int(d[8:]), []).append(str(c.get(tit, "")))
                r.update(mes=mes, hoje=hoje.day, primeiro=date(hoje.year, hoje.month, 1).weekday(),
                         dias_no_mes=(date(hoje.year + hoje.month // 12, hoje.month % 12 + 1, 1) - date(hoje.year, hoje.month, 1)).days,
                         marcados={str(k): v[:5] for k, v in dias.items()})
            elif t == "acao":
                r["rotulo"] = b["rotulo"]
            elif t == "texto":
                r["markdown"] = b["markdown"]
            elif t == "links":
                r["itens"] = list(b["itens"])
            elif t == "aprovacoes":
                cs = [c for c in cartoes if apr and str(c.get(apr, "")) == "1" and str(c.get("rascunho_pendente", "1")) != "0"]
                if not cs:
                    continue
                r["itens"] = [{"id": c["id"], "titulo": str(c.get(tit, "")), "sub": rotulos(c, b.get("mostrar", []))} for c in cs]
            elif t == "atividade":
                fn = getattr(adaptador, "atividade", None)
                linhas = fn(b.get("limite", 5)) if fn else []
                if not linhas:
                    continue
                r["itens"] = [{"titulo": str(x.get("texto", "")), "sub": ([str(x["quando"])] if x.get("quando") else []) + [str(d) for d in x.get("detalhes", [])]} for x in linhas]
            blocos.append(r)
        return {"aberto": cfg.get("aberto", True), "blocos": blocos}

    def publico(self):
        """O que o navegador recebe (sem caminhos nem nome de módulo)."""
        d = {k: v for k, v in self.dados.items() if k not in ("adaptador", "base", "porta", "filtro")}
        d["acoes"] = list(self.acoes)
        d["comandos"] = list(self.comandos)
        return d


def carregar(origem, bases=None):
    """origem: caminho de um quadro.json ou dict. bases: {nome: caminho} dos quadros-base (herança de 'base').
    Um quadro 'base: x' herda tudo do quadro-base e só pode mudar id, nome, porta e filtro."""
    if isinstance(origem, (str, os.PathLike)):
        with open(origem, encoding="utf-8") as f:
            dados = json.load(f)
    else:
        dados = copy.deepcopy(origem)
    base = dados.get("base") if isinstance(dados, dict) else None
    if base:
        if base not in (bases or {}):
            raise ErroQuadro([f"base '{base}' não registrada"])
        with open(bases[base], encoding="utf-8") as f:
            herdado = json.load(f)
        extra = [k for k in dados if k not in CHAVES_BASE_SOBREPOSTAS]
        if extra:
            raise ErroQuadro([f"quadro com base só pode definir {sorted(CHAVES_BASE_SOBREPOSTAS)}; sobrou: {extra}"])
        junto = {**herdado, **{k: v for k, v in dados.items() if k != "base"}}
        junto["adaptador"] = herdado["adaptador"]
        return Quadro(junto)
    return Quadro(dados)


def validar_registro(quadros):
    """Lista de erros do conjunto de quadros: ids e portas repetidos."""
    erros, ids, portas = [], {}, {}
    for q in quadros:
        if q.id in ids:
            erros.append(f"id repetido: {q.id}")
        if q.porta in portas:
            erros.append(f"porta {q.porta} usada por '{portas[q.porta]}' e '{q.id}'")
        ids[q.id], portas[q.porta] = True, q.id
    return erros


def rotulos(c, mostrar):
    """Rótulos de um item de lista, em linha própria: campo do cartão ("prio_txt") ou modelo com campos ("{n_rasc} rascunhos"; some se algum campo for vazio)."""
    saida = []
    for m in mostrar:
        if "{" in m:
            nomes = re.findall(r"\{(\w+)\}", m)
            if all(str(c.get(n, "")) not in ("", "0") for n in nomes):
                saida.append(re.sub(r"\{(\w+)\}", lambda x: str(c.get(x.group(1), "")), m))
        elif c.get(m):
            saida.append(str(c[m]))
    return saida


def ordenar(cartoes, campos):
    """Ordena por vários campos, na ordem dada. Prefixo "-" = decrescente (ex.: "-data").
    Cartão sem valor no campo fica no fim, nos dois sentidos ("se existir")."""
    for campo in reversed(campos):
        desc = campo.startswith("-")
        nome = campo[1:] if desc else campo
        com = sorted((c for c in cartoes if str(c.get(nome, "")) != ""), key=lambda c: str(c.get(nome, "")), reverse=desc)
        sem = [c for c in cartoes if str(c.get(nome, "")) == ""]
        cartoes = com + sem
    return cartoes
