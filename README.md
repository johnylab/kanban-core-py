# kanban-core

Um quadro kanban local, descrito em JSON, servido por um pequeno servidor HTTP em Python. Você escreve um `quadro.json` (colunas, cartões, visões, filtros, ações) e um **adaptador** em Python (de onde vêm os dados e o que cada ação faz); o núcleo cuida do servidor, da segurança, dos filtros, das visões, dos chips, do tema claro/escuro, dos atalhos de teclado e da interface web. **Um quadro não tem JavaScript nem CSS próprios.**

Serve a quem quer um quadro por projeto ou por fonte de dados (arquivo JSON, CSV, planilha, banco, API...) sem montar um front-end a cada vez: o adaptador entrega os cartões, o núcleo desenha.

- Só biblioteca padrão do Python (3.8 ou mais novo), sem build e sem dependências.
- Roda em macOS e Linux (usa `fcntl` e `ps`; Windows não é suportado).
- Versão: 1.2.0 (veja [`CHANGELOG.md`](CHANGELOG.md) e [`VERSIONAMENTO.md`](VERSIONAMENTO.md)).
- Licença: [MIT](LICENSE).

## Instalação

Não há pacote para `pip`: o projeto é uma pasta com o módulo `kanban_core`. Baixe o repositório e rode a partir da raiz dele (ou ponha a raiz no `PYTHONPATH`):

    git clone https://github.com/johnylab/kanban-core-py.git
    cd kanban-core-py
    python3 -m kanban_core

Sem argumentos, o comando mostra o uso. Para usar o núcleo a partir de outro projeto, adicione a pasta do clone ao `PYTHONPATH` (ou ao `sys.path`) e faça `from kanban_core import quadro, armazenamento, lancador`.

## Exemplo mínimo

A pasta [`exemplos/tarefas`](exemplos/tarefas) tem um quadro completo com três colunas, arrastar e soltar entre elas e dados num `tarefas.json`:

    python3 -m kanban_core validar exemplos/tarefas/quadro.json
    python3 -m kanban_core servir exemplos/tarefas/quadro.json --caminho exemplos/tarefas

Abra `http://localhost:8765`. Arrastar um cartão para outra coluna chama a ação `mover` do adaptador, que grava no `tarefas.json`. Pare com Ctrl+C. (`--caminho` diz onde está o módulo do adaptador; `--porta N` troca a porta do `quadro.json`.)

O quadro do exemplo:

```json
{
  "id": "tarefas",
  "nome": "Tarefas",
  "porta": 8765,
  "adaptador": "adaptador_tarefas",
  "coluna": {
    "campo": "status",
    "valores": {"a-fazer": "A fazer", "fazendo": "Fazendo", "feito": "Feito"},
    "mover": "mover"
  },
  "cartao": {
    "titulo": "titulo",
    "chips": ["prioridade", {"texto": "sem prazo", "tom": "aviso", "se": {"campo": "prazo", "vazio": true}}]
  },
  "visoes": {
    "quadro": {"tipo": "colunas", "titulo": "Quadro", "ordenar": ["prazo"]},
    "todas": {"tipo": "lista", "titulo": "Todas", "agrupar": "status"}
  },
  "filtros": ["prioridade"],
  "acoes": ["mover"],
  "teclado": true
}
```

E o adaptador (resumido; o arquivo completo está em `exemplos/tarefas/adaptador_tarefas.py`):

```python
from kanban_core import armazenamento as A
from kanban_core import quadro as Q

class Tarefas(Q.Adaptador):
    def __init__(self, arquivo):
        self.arquivo = arquivo
        self.acoes = {"mover": self.mover}             # nome -> função(dados) -> dict

    def estado(self, filtros):                         # obrigatório
        return {"cartoes": A.ler_json(self.arquivo)}   # todo cartão tem "id"

    def mover(self, dados):                            # dados = {"id": ..., "para": ...}
        if dados.get("para") not in ("a-fazer", "fazendo", "feito"):
            raise Q.ErroAcao("status inválido")        # vira HTTP 400 com esta mensagem
        def alterar(cartoes):
            for c in cartoes:
                if c["id"] == dados.get("id"):
                    c["status"] = dados["para"]
        A.atualizar_json(self.arquivo, alterar)        # lê, altera e grava sob trava
        return {"ok": True}

def criar(quadro):                                     # o núcleo chama criar(quadro) no módulo "adaptador"
    return Tarefas("tarefas.json")
```

## Módulos

| Módulo | Função |
|---|---|
| `armazenamento` | `gravar_atomico`, `Trava` (`flock` entre processos), `ler_json`/`gravar_json`/`atualizar_json` e `ler_csv`/`atualizar_csv` (ler, alterar e gravar sob trava, sem perder alteração concorrente) |
| `quadro` | esquema do `quadro.json` (validação, herança de `base`, chips condicionais avaliados no servidor, filtros), contrato `Adaptador`, `ErroAcao`, `ErroQuadro` |
| `servidor` | HTTP só em 127.0.0.1: tabela de rotas, token por execução, checagem de Host, `no-store`, erros em JSON, estático seguro, SPA |
| `multi` | vários quadros em um servidor e uma porta: `Multi([Servidor, ...], porta)` serve o primeiro na raiz e os demais em `/q/<id>/`, cada um com token, adaptador e `quadro.json` próprios, e o cabeçalho ganha uma aba por quadro; `servidor_de(quadro_json, caminhos)` monta o `Servidor` de um quadro; `redirecionar(porta_antiga, destino)` deixa uma porta antiga só redirecionando (302) |
| `lancador` | sobe, para e abre o quadro (`--no-open`, `--parar`, `--porta`), com pidfile por porta (nunca mata outro programa) |
| `aprovacao` | rascunho = arquivo `.md` com `status:` no front matter (`rascunho`, `aprovado AAAA-MM-DD`, `ajustar — obs`); `ler`, `salvar` (atômico, mantém o front matter; editar depois de aprovado volta a rascunho), `aprovar`, `pedir_ajuste`; `marcar: false` deixa o arquivo intocado e só dispara o gancho |
| `web/` | `board.js` (interface genérica: colunas, listas agrupadas e tabelas por visão; chips; tela de detalhe do cartão; novo cartão; rodapé; filtros; atalhos), `index.html` (casca única), `tokens.css` (cores claro/escuro), `base.css` e `core.js` (utilitários e diálogos), servidos em `/web/` |

**Vários quadros, uma porta (1.2).** `Multi` evita um servidor e uma porta por quadro: o `id` de cada quadro (menos o primeiro) vira o prefixo `/q/<id>/`, e a interface lê `BASE` e `QUADROS` que a página recebe. Cada quadro continua isolado: o token de um não abre o outro, e uma ação só afeta o adaptador da URL. O `id` precisa ser simples (`a-z`, `0-9`, `-`). Uma página própria (`index=`) só precisa trocar `const TOKEN="__TOKEN__"` por `const TOKEN="__TOKEN__",BASE="__BASE__",QUADROS=__QUADROS__;` para entrar em um `Multi`.

Um quadro pode servir ativos próprios em `/app/` e uma página própria (`Servidor(quadro, adaptador, app_dir=..., index=...)`), mas o esperado é não precisar. Para um `kanban.py` próprio que sobe e para o quadro: `sys.exit(lancador.main(sys.argv[1:], "quadro.json", caminhos=[pasta]))` (aceita `--no-open`, `--parar`, `--porta N`).

## Esquema do `quadro.json`

`python3 -m kanban_core validar quadro.json` confere tudo abaixo e lista os erros. Chaves desconhecidas são recusadas.

| Chave | Obrigatória | Conteúdo |
|---|---|---|
| `id` | sim | minúsculas, números e hífens |
| `nome` | sim | texto exibido |
| `porta` | sim | inteiro entre 1024 e 65535 |
| `adaptador` ou `base` | exatamente um | `adaptador`: nome do módulo Python (com `criar(quadro)`); `base`: nome de um quadro-base (veja abaixo) |
| `filtro` | não | filtro fixo do quadro: `{campo: valor}` ou `{campo: [valores]}` (E entre campos, OU entre valores) |
| `coluna` | não | `{campo, valores: {valor: título}, mover?}`; `mover` é o nome de uma ação, chamada com `{id, para}` ao arrastar |
| `cartao` | não | `{titulo: campo, chips?, extra?, borda?}` |
| `filtros` | não | campos que viram filtros na barra e no `GET /api/state` |
| `visoes` | não | nome -> visão (ordem = ordem das abas) |
| `acoes`, `comandos` | não | listas fechadas de nomes que o servidor aceita executar |
| `aprovacao` | não | `{campo, marcar?}`: o cartão que tem esse campo tem rascunho aprovável |
| `painel` | não | `{campos, salvar, botoes}`: campos editáveis e botões do cartão |
| `novo` | não | `{acao, campos, rotulo?, botao?}`: formulário de novo cartão |
| `inicio` | não | nome da visão inicial |
| `rodape` | não | widgets do rodapé, sem repetir: `progresso medidor resumo contagem mensagem atalhos servidor` |
| `atalhos` | não | `[{tecla, tipo, alvo, rotulo?}]`, `tipo` = `abrir`, `filtro`, `visao`, `acao` ou `url`; a tecla tem 1 caractere, não repete e não pode ser reservada (`/ ? j k n z a p 1-9`) |
| `painel_lateral` | não | `{aberto?, blocos}` (de 1 a 6 blocos); também aceito dentro de uma visão |
| `detalhe` | não | `{principal?, abaixo?, sem_chips?, marcadores?, lateral?}`: layout da tela de detalhe do cartão |
| `teclado`, `desfazer` | não | verdadeiro/falso; `desfazer` liga `POST /api/desfazer` e `/api/refazer` |
| `versao` | não | aceita pela validação (reservada) |

**Cartão.** `chips`: `"campo"` ou `{campo, tom?, tom_campo?}` (mostra o valor do campo; o tom pode vir de outro campo do cartão) ou `{texto, se, tom?}` (texto fixo quando a condição vale). `borda`: `{campo, tons: {valor: tom}}`. Tons: `neutro info sucesso aviso perigo`.

**Condições (`se`).** `{campo, igual | em | existe | vazio}` e os combinadores `e`, `ou`, `nao`. São avaliadas no servidor, sem `eval`.

**Visões.** Chaves aceitas: `titulo`, `tipo` (`colunas`, `lista`, `tabela`; padrão `lista`), `filtro`, `ordenar` (lista de campos; prefixo `-` = decrescente), `agrupar` (campo), `largura` (`normal` 360 px, `media` 560, `larga` 780, `total` 1000), `coluna` (como a do quadro, só para esta visão), `tabela` (nome devolvido em `tabelas` pelo adaptador, ou lista de `{tabela, titulo, descricao?}` para várias seções), `descricao`, `painel_lateral`. Uma visão `colunas` precisa de `coluna` na visão ou no quadro.

**Painel.** `painel.campos`: `{campo, rotulo, tipo?: texto|longo|data|select, opcoes?, se?}`; `opcoes` de um `select` é lista de valores, `{de: campo}` ou `{valor: rótulo}`. `painel.botoes`: `{rotulo, acao, dados?, se?, confirmar?, estilo?, tecla?, manter?, ok?}`; `{campo}` dentro de `dados` é trocado pelo valor do cartão. `painel.salvar` é o nome da ação que grava os campos editados.

**Blocos do painel lateral:** `indicador`, `indicadores`, `lista`, `contagem`, `resumo`, `texto`, `links`, `aprovacoes`, `atividade`, `grafico`, `calendario`, `acao`. **Blocos de `detalhe.lateral`:** `acoes`, `copiar`, `marcadores`, `prazos`, `links`, `relacionados`, `buscar`, `historico`, `texto`. O esquema exato de cada um está nas funções `_bloco_erros` e `_detalhe_erros` de [`kanban_core/quadro.py`](kanban_core/quadro.py), e os usos reais, em `tests/test_quadro.py`.

**Quadro-base (herança).** Vários quadros com a mesma configuração (um por projeto, por exemplo) podem herdar de um quadro-base: `{"id": "equipe-a", "nome": "Equipe A", "porta": 8767, "base": "geral", "filtro": {"projeto": ["projeto-a"]}}`. O quadro-base é registrado com `--base geral=geral.json` (ou `bases={"geral": "geral.json"}` na API). Um quadro com `base` só pode definir `id`, `nome`, `porta`, `base`, `filtro`, `atalhos`, `rodape`, `filtros`, `cartao`, `visoes`, `painel_lateral` e `detalhe`; o adaptador é o da base.

## Contrato do adaptador

Subclasse de `kanban_core.quadro.Adaptador`; o módulo precisa ter `criar(quadro) -> Adaptador`.

| Membro | Obrigatório | O que faz |
|---|---|---|
| `estado(filtros)` | sim | devolve `{"cartoes": [...], "indicadores": [...], "tabelas": {...}}`. Todo cartão tem `id` e traz os campos calculados que as visões usam (a coluna, o grupo etc.). `filtros` são os parâmetros da requisição |
| `acoes` | não | dicionário nome -> `função(dados) -> dict`; só roda o que também está em `acoes` do `quadro.json`. Levante `ErroAcao` para recusar (HTTP 400 com a mensagem) |
| `comandos` | não | dicionário nome -> `função() -> texto`, só os listados em `comandos` do `quadro.json` |
| `detalhe(id)` | não | markdown do detalhe do cartão, ou `None` se o id não existe |
| `versao()` | não | texto que muda quando os dados mudam; a interface consulta a cada 5 s e só redesenha se mudar |
| `arquivo_aprovavel(id)`, `arquivos_aprovaveis(id)` | não | caminho(s) absoluto(s) do(s) `.md` de rascunho do cartão. O cliente nunca informa caminho |
| `ao_aprovar(id, arquivo)`, `ao_ajustar(id, obs)` | não | ganchos depois de aprovar ou pedir ajuste; podem devolver `{"saida": texto}` |
| `desfazer()`, `refazer()` | não | só com `"desfazer": true`; devolvem `{"saida": texto}` ou levantam `ErroAcao` |
| `atividade(limite)`, `historico(id, limite)` | não | alimentam o bloco `atividade` do painel lateral e o bloco `historico` do detalhe: listas de `{texto, quando, detalhes?}` |
| `rotas` | não | rotas extras da API: `{("GET", "/api/x"): função(consulta, corpo) -> objeto JSON}` |
| `raizes_leitura` | não | pastas de onde o painel pode ler `.md` |

**Indicadores** (`estado()["indicadores"]`): `{id?, rotulo, valor, meta?, tom?}`; com `tipo` `progresso` (`valor`, `total`, `texto?`, `dica?`) ou `medidor` (`valor` em %, `ritmo?`, `dica?`) aparecem no rodapé. **Tabelas** (`estado()["tabelas"]`): `{nome: {"colunas": [títulos], "linhas": [[célula, ...]]}}`, em que a célula é texto, `{texto, tom?, dica?}` ou uma lista disso. Campos que o adaptador pode pôr nos cartões e que o núcleo entende: `rascunho_pendente` (`"1"`/`"0"`) e `rascunho_status`.

## API HTTP

Todas as rotas `/api/*` exigem o cabeçalho `X-Token` (injetado na página):

- `GET /api/quadro`, `GET /api/versao`, `GET /api/state[?visao=&campo=valor]` (cada cartão volta com `_chips`, `_botoes` e `_campos`), `GET /api/detalhe?id=`, `GET /api/painel?visao=`, `GET /api/historico?id=`, `GET /api/cmd?nome=`
- `POST /api/acao {"nome", "dados"}`
- só com `aprovacao` no quadro: `GET /api/rascunho?id=` e `POST /api/rascunho {id, op: salvar|aprovar|ajustar}` (o cliente informa o id do cartão, nunca o caminho)
- só com `desfazer`: `POST /api/desfazer` e `POST /api/refazer`
- rotas extras do adaptador

`ErroAcao` vira 400 com a mensagem; qualquer outra exceção vira 500 sem vazar detalhe.

## Segurança

- O servidor escuta **somente em `127.0.0.1`**; não há opção para expor na rede.
- **Token por execução** (`secrets.token_urlsafe`), exigido em toda rota `/api/*` (`X-Token`); protege contra páginas de outros sites (CSRF).
- **Checagem de `Host`** (`localhost` ou `127.0.0.1`) contra DNS rebinding.
- Ações e comandos são **lista fechada** no `quadro.json`: o cliente só escolhe entre nomes declarados.
- Arquivos estáticos só de dentro de `/web/` e `/app/` (sem travessia de pasta); corpo de requisição limitado a 1 MB; `Cache-Control: no-store`.
- O `lancador` guarda um pidfile por porta e só encerra o processo que ele mesmo iniciou.

Não há autenticação de usuário: o modelo é "um usuário, uma máquina". Não ponha o servidor atrás de um proxy público.

## Testes

    python3 -m unittest discover -s tests -t .      # ~155 testes, ~15 s; inclui concorrência entre processos e travessia de pasta

Os testes sobem servidores reais em portas livres e usam só arquivos temporários.

## Como contribuir

1. Abra uma issue descrevendo o problema ou a ideia.
2. Faça as mudanças em uma branch, com testes (o projeto não tem dependências; mantenha só biblioteca padrão e compatibilidade com Python 3.8).
3. Rode a suíte inteira e `python3 scripts/versao.py check`.
4. Registre o que muda para quem usa o núcleo em `## Não lançado` do [`CHANGELOG.md`](CHANGELOG.md), no mesmo commit; as regras de versão estão em [`VERSIONAMENTO.md`](VERSIONAMENTO.md).
5. Abra o pull request. Commits pequenos e mensagens em português são bem-vindos.

## Licença

[MIT](LICENSE) © 2026 João Ferreira.

## Notas de interface (layout v3)

- **Duas telas, escolhidas pela URL:** lista (`/`, `/<visao>`) e detalhe (`/tarefa/<id>`, alias `/cartao/<id>`). O detalhe tem 3 colunas (campos, conteúdo e rascunho, ações) que empilham sob 900 px. Voltar = Esc ou Backspace. Filtros vão na URL; trocar de visão limpa os filtros.
- **Barra de filtros:** busca com `/`, um select por filtro, Limpar. Sob 600 px: só a busca e o botão Filtros (tela cheia).
- **Rodapé** declarado no quadro (`"rodape"`): ordem de exibição; widget sem dado some; `resumo` = indicadores de texto atrás do botão **Resumo**.
- **Avisos:** confirmação rotineira no rodapé (4 s); erro e saída longa em toast no canto superior direito.
- **Atalhos globais:** `/ ? j k n z a`, `1-9` (abas), `Esc`, `Backspace`; `j` anterior, `k` próximo. Por quadro: `atalhos` (validados).
- **Ações do cartão** (`painel.botoes`): **toda ação pede confirmação** em pop-up (Esc mantém, Enter confirma). Nenhuma tecla executa ação sem esse pop-up.
- **Rascunho** inline no detalhe: aprovar (com confirmação), editar, comentário que pede ajuste. **Aprovações pendentes:** tecla `a`; o adaptador pode marcar `rascunho_pendente` para listar só o que ainda aguarda OK.
- **Movimento:** transições suaves entre telas e colunas, desligadas em `prefers-reduced-motion`.
- **Acessibilidade:** contraste AA (testado), foco visível, alvos de toque, link para pular ao conteúdo.

## Regras aprendidas ao construir

- **Edição em lote de CSS/JS por regex é perigosa:** uma remoção que come o fim de uma regra faz o navegador descartar o resto da folha sem erro. `tests/test_layout.py` confere chaves balanceadas, ids do JS no HTML e que toda função chamada por tecla existe. Depois de editar, meça no navegador (estilo calculado), não só rode os testes.
- **Tecla com efeito imediato causa acidente:** por isso ação só abre confirmação, e tecla numérica nunca executa ação.
- **`.r`, `.w`, `.ok` são classes genéricas do núcleo** (`.r` é a linha flex do painel): status usa prefixo `s-`. **`.md` é a classe do texto markdown:** não a use como modificador de tamanho.
- **Select focado engole as teclas de atalho** (type-ahead): solte o foco depois de escolher.
- **Pode a CSS por seletor, nunca por regra inteira:** uma regra `a,b{}` com um seletor morto perde os vivos.
- **Largura de pop-up é do `dialog`:** defina `max-width` no próprio `dialog` e deixe os filhos em 100%.
- **O que um `fn` de `atualizar_json`/`atualizar_csv` devolve vira os dados novos** (se não for `None`): cuidado com `pop`.
- **Teste de segurança de caminho precisa de um arquivo-isca fora da pasta**, senão passa sem proteger nada.
