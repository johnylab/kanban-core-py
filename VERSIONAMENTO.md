# Versionamento do kanban-core

Versão semântica `MAJOR.MINOR.PATCH`, em `kanban_core/__version__` (fonte única). Cada versão liberada tem **tag** `vX.Y.Z` no commit que a liberou e uma seção no `CHANGELOG.md`.

## O que é o contrato (o que os quadros usam)
1. **Esquema do `quadro.json`**: chaves, valores e operadores aceitos (`quadro.CHAVES` e a validação).
2. **Contrato do `Adaptador`**: métodos obrigatórios e opcionais, `ErroAcao`, campos que o adaptador devolve (`rascunho_pendente`, `rascunho_status`...).
3. **API HTTP** (`/api/*`): rotas, parâmetros e formato das respostas.
4. **Funções públicas** de `armazenamento`, `aprovacao`, `lancador` (as que os adaptadores importam).
5. **Ativos de `/web/`** que os quadros reaproveitam em `/app/`: nomes de classes CSS e de tokens.

Detalhe interno (estilo, texto de interface, refatoração sem mudar nada do acima) não é contrato.

## Quando sobe cada número
| Mudança | Sobe |
|---|---|
| Remove ou renomeia chave, rota, método, função, classe ou token do contrato; muda o significado de algo existente | **MAJOR** |
| Novo recurso compatível: chave opcional, bloco, rota, método opcional, comportamento novo que não quebra quem não usa | **MINOR** |
| Correção que não mexe no contrato (bug, acessibilidade, visual) | **PATCH** |

Dúvida entre dois níveis: o maior. Antes de qualquer MAJOR, listar no CHANGELOG o que cada consumidor precisa mudar.

## Consumidores (conferir antes de liberar MINOR ou MAJOR)
Quem usa o núcleo (cada quadro, com seu `quadro.json` e seu adaptador) roda os próprios testes contra a versão nova antes de atualizar. O núcleo é carregado **pelo caminho** (a pasta do clone, no `PYTHONPATH` ou em `sys.path`), então qualquer commit na pasta vale para todos os quadros que apontam para ela. Por isso: commit só com os testes do núcleo passando e, depois de mudar, reinicie os servidores dos quadros.

## Compatibilidade declarada
O consumidor chama `kanban_core.requer("X.Y")` ao carregar (por exemplo, no módulo que carrega o núcleo). Se o núcleo for mais antigo que o exigido, o quadro não sobe e diz qual versão falta. Ao usar um recurso novo no consumidor, suba o mínimo exigido.

## Liberar uma versão
    python3 scripts/versao.py check            # coerência: __version__, README, CHANGELOG e tags
    python3 scripts/versao.py liberar 1.2.0    # testes, __version__, README, CHANGELOG (data), commit e tag
1. Escreva em `## Não lançado` do CHANGELOG, sob `Adicionado`, `Mudado`, `Corrigido` ou `Quebra`, tudo o que o consumidor precisa saber.
2. Rode `liberar`. Ele recusa árvore suja, testes falhando, versão que não sobe ou seção vazia.
3. Push do commit e das tags (`git push && git push --tags`) fica a cargo de quem mantém o repositório.

## Voltar atrás (rollback)
    git worktree add ../kanban-core-X.Y.Z vX.Y.Z
    PYTHONPATH=../kanban-core-X.Y.Z python3 -m kanban_core servir quadro.json --caminho <pasta do adaptador>
Serve para comparar ou fixar um quadro numa versão antiga sem mexer na pasta principal. Remova com `git worktree remove`.

## Regras
- Não reaproveite número de versão nem mova tag publicada; corrija com PATCH novo.
- Commit entre versões é permitido: o CHANGELOG acumula em `Não lançado` e `check` avisa quando há commits depois da última tag.
- Itens com impacto em consumidor vão para o CHANGELOG no mesmo commit que os cria.
