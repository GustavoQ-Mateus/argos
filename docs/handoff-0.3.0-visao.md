# Handoff 0.3.0, serviço de visão

Status: Aprovado
Spec: `docs/specs/spec-v0.3.0.md`, aprovada e já na `main`
Branch: `feature/nucleo-visao`
Worktree: `.worktrees/nucleo-visao`
Relatório de fechamento: `docs/relatorio-0.3.0-visao.md`

Começa depois que o contrato estiver na `main`. Pode andar junto com o núcleo e com o gerador de cenários. Não usa AWS nem GPU. O modelo de texto só é preciso para conferir a busca com frase.

## Antes de começar
Leia, nesta ordem: `AGENTS.md`, a spec, as ADRs 0005, 0006 e 0015, `docs/contratos/vision/v1/vision.proto`, e em `vision/src/argos/`: `matching/`, `vision/adapters/sqlite_index.py`, `cli/search_command.py` e `platform/config.py`.

Este handoff completa a spec e não a substitui. Se os dois divergirem, ou se algo estiver ambíguo, pare e pergunte ao autor.

Antes de escrever, mostre ao autor um plano curto, com os arquivos, a ordem e como cada item será verificado, e espere a aprovação.

## Onde trabalhar
- Só dentro da worktree acima. Confira com `git rev-parse --show-toplevel` e `git branch --show-current` antes de editar.
- Pastas deste escopo:
  - `vision/src/argos/matching/` e os testes dela;
  - o comando novo em `vision/src/argos/cli/` e o registro dele em `main.py`;
  - `vision/src/argos/platform/config.py`, só para a variável do endereço;
  - `docs/referencias.md` e `docs/seguranca/modelo-de-ameacas.md`, só as linhas deste escopo, porque outras sessões mexem nos mesmos arquivos.
- Não altere `vision/src/argos/vision/`, `evaluation/`, contratos, `core/`, specs, ADRs, CI nem `.claude/`. Achou algo errado neles, escreva no relatório.
- Commits locais pequenos. Sem push, PR, merge ou tag até a orquestradora revisar.

## Ordem sugerida
1. Filtro por câmera e horário no domínio da busca, em TDD.
2. Leitura da consulta do contrato, com a validação.
3. Servidor gRPC e testes com um cliente de verdade em `127.0.0.1`.
4. Comando `argos serve`.
5. Medição, documentos e relatório.

## Detalhes que a spec deixa em aberto
### O que não pode mudar
O `argos search` e o `argos evaluate` dão os mesmos resultados de antes. Os testes atuais deles passam sem edição. Modelos, limites, recorte, ordem dos candidatos e formato do índice ficam como estão.

### Filtro
- Entra a passagem que terminou entre `start_seconds` e `end_seconds`, com os dois limites incluídos. Limite ausente não filtra, e lista de câmeras vazia quer dizer todas.
- O filtro vem antes da ordenação, então a posição já conta só o que foi pedido.
- `videos` traz só as câmeras procuradas. Câmera pedida sem índice vai em `cameras_without_index` e não é erro.

### Consulta
| Consulta | Resultado |
|---|---|
| Só descrição | Compara as características. Nenhum modelo é carregado |
| Só frase | Como na 0.2.0: o vocabulário lê as características, e a semelhança desempata |
| As duas | Só a descrição define as características. A frase inteira conta como semelhança e aparece em `unrecognized_text`, com a placa mascarada |
| Nenhuma | `INVALID_ARGUMENT` |

- A visão compara tipo, carroceria, cor e carga no teto. Qualquer outra característica informada volta como não observada, com o motivo "ainda não suportada". O mesmo vale para carga fora do teto.
- Da carga, só a presença é comparada. O tipo informado não é verificado, e isso vai para o relatório.
- Um teste falha se o contrato ganhar uma característica que a leitura não conhece.
- Também é `INVALID_ARGUMENT`: enumeração sem valor dentro de uma característica informada, frase com mais de 500 caracteres, mais de 8 câmeras, horário que não é número finito e janela com início depois do fim.

### Servidor
- Fica em `matching/adapters/` e recebe as fontes de passagens prontas, pela porta `PassageSource`. O comando é quem abre os índices. Assim, o escopo da avaliação usa o mesmo servidor com as passagens do gabarito, sem copiar código.
- Os índices são lidos na abertura e ficam na memória. Vídeo processado depois só entra ao reabrir, e o comando avisa isso.
- A porta só abre com tudo carregado. Antes disso, quem chama recebe `UNAVAILABLE` do próprio gRPC.
- Uma busca por vez, com até 4 pedidos em espera. O pedido tem limite de 64 KB, e a resposta, de 16 MB, como no cliente do núcleo.
- Dois servidores não dividem a mesma porta. O segundo falha com mensagem clara, e um teste confere.
- `Ctrl+C` e o encerramento pelo sistema terminam a busca em andamento e fecham.

### Comando `argos serve`
- `--index`, repetível, como no `argos search`. Sem ele, entram todos. Câmera em mais de um índice é recusada na abertura.
- `--with-text` carrega o modelo de texto na abertura. Sem essa opção, consulta com frase recebe `FAILED_PRECONDITION`, com a instrução de reabrir com ela. Carregar no meio da busca passaria dos 5 segundos do núcleo, e ignorar a frase em silêncio enganaria o operador.
- O endereço vem de `ARGOS_VISION_ADDRESS`, com padrão `http://127.0.0.1:50051`, a mesma variável do núcleo. Ela precisa entrar em `Settings`, porque hoje toda variável `ARGOS_` desconhecida impede a CLI de abrir. Só `127.0.0.1` é aceito.
- O agente não lê nem edita `.env.example`. A linha a acrescentar vai no relatório, para o autor.

### Log e privacidade
- Um registro por busca, com duração, número de câmeras, de candidatos e de câmeras sem índice, e o código da resposta.
- O identificador da ocorrência chega no metadado `argos-incident-id`. Só vai para o log se for um UUID. Ausente ou inválido, a busca segue sem ele.
- Consulta, placa e frase nunca vão para log nem para mensagem de erro.
- `query`, na resposta, devolve só câmeras, janela, frase com a placa mascarada e as características comparadas. Texto livre das não suportadas não volta, porque poderia trazer uma placa.

## Verificação
- A verificação de `vision/`, da seção 15 do `AGENTS.md`.
- Testes com índice sintético, sem GPU e sem modelo. Os que abrem porta levam o marcador `integration`.

Critérios da spec neste escopo:

| Id | O que mostrar |
|---|---|
| CA-06 | Passagem que termina no limite, logo depois dele e em câmera não pedida |
| CA-12 | O serviço responde sem nenhum arquivo de gabarito na pasta de dados |
| CA-15 | A mesma consulta duas vezes, com respostas idênticas |
| CA-16 | Endereço fora de `127.0.0.1` recusado, e a porta fechada para o endereço de rede da máquina |
| CA-17 | Placa procurada na resposta, no log e no erro, inclusive escrita na frase ou em marca e modelo |
| CA-19 | Comandos acima, na parte de Python |

- **Tempo:** p95 de 100 buscas sem frase, com 4 câmeras e 80 passagens sintéticas de 600 caixas, contra a meta de 2 segundos. O relatório traz a máquina e o tamanho da resposta.
- **Fluxo real:** se o índice da 0.2.0 ainda estiver na máquina, abrir o serviço com um vídeo de validação e comparar uma busca com a do `argos search`. Nunca com o conjunto de avaliação. Se não houver índice, o relatório diz que não foi verificado.
- A ligação com o núcleo real é do escopo da avaliação.
