# Changelog

Formato e regras: `VERSIONAMENTO.md`. Versões liberadas têm tag `vX.Y.Z`.

## Não lançado

## 1.2.0 — 2026-12-19
Reúne o que entrou depois da 1.1.0 (08/11/2026); a próxima liberação provavelmente é **1.2.0** (MINOR), mas há mudança de classes e tokens CSS: se algum quadro usar CSS próprio em `/app/`, trate como MAJOR e confira.

### Adicionado
- **Vários quadros em um servidor** (`kanban_core.multi`): `Multi([Servidor, ...], porta)` responde com o primeiro quadro na raiz e os demais em `/q/<id>/` (página, API e rotas do app), cada um com o próprio token, adaptador e `quadro.json`; `servidor_de(quadro_json, caminhos)` monta o `Servidor` de um quadro; `redirecionar(porta_antiga, destino)` mantém uma porta antiga só para redirecionar (302). A página recebe `BASE` (prefixo) e `QUADROS` (abas de projeto) no lugar de `__BASE__` e `__QUADROS__`; o cabeçalho mostra uma aba por quadro quando há mais de um. Quadros de página própria que não usam esses marcadores seguem iguais.
- `scripts/espelhar.py`: este repositório é a única fonte; o `kanban-core-py` público passa a ser espelho gerado (`check` e `aplicar`, sem push).
- Repositório público: licença MIT (`LICENSE`), README reescrito (instalação, exemplo, esquema do `quadro.json`, contrato do adaptador, API, segurança, contribuição) e exemplo rodável em `exemplos/tarefas`.
- `detalhe.lateral` bloco `links`: item `{"lista": "<campo>"}` mostra vários links de um campo só, no formato `Rótulo::URL || Rótulo::URL` (só http/https; cada par vira um link com o rótulo). Compatível: itens `{rotulo, campo}` seguem iguais.
- `detalhe.sem_chips`: lista de campos de chip que não aparecem no detalhe (continuam no cartão), para não repetir o que o detalhe já mostra em outro lugar.
- `detalhe.abaixo`: campo editável mostrado logo abaixo da descrição do cartão (como `principal`, mas depois do texto).
- Filtros: as opções usam os rótulos de `opcoes` quando existe campo editável do painel com o mesmo nome (o valor filtrado continua o original).
- `detalhe.marcadores`: pílulas coloridas e editáveis no centro do detalhe (`{campo, rotulo?, exibe?, tom?, rotulos?}`; o chip equivalente deixa de repetir ali). Cada chip de `_chips` agora traz `campo`.
- Bloco `copiar` no `detalhe.lateral` (`{"tipo":"copiar","titulo":"ID","campo":"id"}`): mostra o valor do campo com ícone que copia para a área de transferência.
- Painel lateral (`painel_lateral`, tecla `p`) e blocos do detalhe (`detalhe`: marcadores, prazos, links, relacionados, buscar, histórico, gráfico, calendário, ação); várias tabelas por aba.
- Vários rascunhos por cartão (`arquivos_aprovaveis`, parâmetro `i` nas rotas de rascunho); `rascunho_status`; atalhos a/d/m no rascunho; Cmd/Ctrl+Enter.
- Refazer (`/api/refazer`), `ordenar` com prefixo `-`, seletor de tema auto/claro/escuro, indicadores com barra e resumo.
- Acessibilidade: contraste AA, foco, alvos de toque, link para pular ao conteúdo.

### Mudado
- Texto do comentário de ajuste do rascunho sem referência a um destinatário específico.
- Bloco `atividade`: o adaptador pode devolver `detalhes` (lista de textos) em cada item, exibidos depois do horário.
- Nomes legíveis de classes CSS e de tokens (`background`, `text`, `muted`, `accent`...).
- Aprovações: só o que aguarda OK; sem pop-up vazio.

### Corrigido
- Cartão de aprovação não repete o `ref` como detalhe (o bloco do rascunho é o conteúdo).
- Detalhe em branco ao recarregar `/tarefa/<id>`.

## 1.1.0 — 2026-11-08
Layout v3: duas telas (lista e detalhe), barra de filtros, rodapé declarado, avisos. Ver `README.md`.

## 1.0.0 — 2026-11-07
Refatoração: núcleo compartilhado (armazenamento, quadro, servidor, lançador, aprovação, interface genérica) para os quadros kanban de projetos distintos (um adaptador por fonte de dados).
