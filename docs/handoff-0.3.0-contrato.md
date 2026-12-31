# Handoff 0.3.0, contrato

Status: Aprovado
Spec: `docs/specs/spec-v0.3.0.md`, aprovada e já na `main`
Branch: `feature/nucleo-contrato`
Worktree: `.worktrees/nucleo-contrato`
Relatório de fechamento: `docs/relatorio-0.3.0-contrato.md`

Este é o primeiro escopo. As outras sessões só começam depois que ele estiver na `main`, porque as três dependem dos formatos definidos aqui.

## Antes de começar
Leia, nesta ordem: `AGENTS.md`, a spec, a ADR 0006, a ADR 0015, `docs/produto/glossario.md`, `docs/contratos/vision/v1/vision.proto` e `vision/tools/generate_contract.py`.

Este handoff completa a spec e não a substitui. Se os dois divergirem, ou se algo estiver ambíguo, pare e pergunte ao autor.

Antes de escrever, mostre ao autor um plano curto, com os arquivos, a ordem e como cada item será verificado, e espere a aprovação.

## Onde trabalhar
- Só dentro da worktree acima. Confira com `git rev-parse --show-toplevel` e `git branch --show-current` antes de editar.
- Pastas deste escopo:
  - `docs/contratos/`;
  - `docs/produto/glossario.md` e `docs/referencias.md`;
  - `vision/tools/generate_contract.py`, `vision/src/argos/contract/` e os testes de contrato;
  - `vision/pyproject.toml` e `vision/uv.lock`, só para o `grpcio`.
- Não altere `matching`, `vision`, `evaluation`, `cli`, specs, ADRs, CI nem `.claude/`. Achou algo errado neles, escreva no relatório.
- Commits locais pequenos. Sem push, PR, merge ou tag até a orquestradora revisar.

## Ordem sugerida
1. Serviço e mensagens em `vision.proto`.
2. `grpcio` como dependência de execução e geração do código do serviço em Python.
3. Schema do mapa das câmeras.
4. Schemas da denúncia e da sessão do núcleo.
5. Glossário, referências e relatório.

## Detalhes que a spec deixa em aberto
### Serviço de visão
- `VisionService`, com `rpc Search(SearchRequest) returns (SearchResponse)`.
- `SearchRequest` traz `query`, do tipo `SearchQuery`.
- `SearchResponse` traz `result`, do tipo `SearchResult`, e `cameras_without_index`, com os identificadores das câmeras pedidas que não têm índice.
- Nenhum campo existente muda de número, nome ou tipo.
- Comentário curto em `SearchQuery` com o significado do horário:
  - entra só a passagem que **terminou** entre `start_seconds` e `end_seconds`, com os dois limites incluídos;
  - limite ausente não filtra;
  - lista de câmeras vazia quer dizer todas.
- Consulta sem característica e sem frase é erro `INVALID_ARGUMENT`. Visão ainda não pronta é `UNAVAILABLE`.
- O identificador da ocorrência vai no metadado `argos-incident-id` da chamada, opcional, só para o log. Um comentário curto no serviço registra isso.
- O número de revisão da ocorrência fica no núcleo e não entra no contrato, porque cada resposta já chega ligada ao seu pedido.

### Código gerado em Python
- O `generate_contract.py` passa a gerar também o `vision_pb2_grpc.py`, e o teste de arquivo desatualizado cobre os três.
- O arquivo do serviço importa `vision.v1`, que não existe como pacote no projeto. O gerador troca essa linha pelo caminho `argos.contract.vision.v1` e falha se ela não aparecer exatamente uma vez.
- O arquivo gerado fica fora do `ruff` e do `pyright`, como os outros dois.
- `grpcio` na versão 1.86.1, igual à do `grpcio-tools`.
- Os tipos em C# são gerados na compilação, no escopo do núcleo. Aqui não entra C#.

### Mapa das câmeras, `docs/contratos/camera-network.schema.json`
JSON Schema 2020-12, no estilo do `data-manifest.schema.json`, com `additionalProperties` falso.

| Campo | Conteúdo |
|---|---|
| `schema_version` | `1.0.0` |
| `scenario` | Identificador do cenário |
| `cameras` | De 1 a 8 câmeras |
| `cameras[].camera_id` | Cenário e câmera, como `core01-cam02` |
| `cameras[].position_meters` | `x` e `y` na cidade simulada |
| `cameras[].exits` | Saídas da câmera, cada uma com `exit_id` |
| `exits[].region` | Retângulo do quadro, em pixels, por onde o veículo sai |
| `exits[].routes` | Câmeras alcançáveis por essa saída, com `camera_id` e `distance_meters`, a distância pela rua |

Não entra nenhum dado de veículo, rota do cenário ou gabarito.

### Denúncia, `docs/contratos/report.schema.json`
| Campo | Conteúdo |
|---|---|
| `schema_version` | `1.0.0` |
| `position_meters` | Local, com `x` e `y` |
| `time_seconds` | Instante do cenário |
| `description` | As características, com os nomes do JSON de `VehicleDescription`. Exige pelo menos uma |
| `text` | Frase opcional, com até 500 caracteres |

### Sessão do núcleo, `docs/contratos/core-session.schema.json`
Formato das linhas de JSON do modo `--json`, por onde o operador simulado da avaliação conversa com o núcleo. A avaliação é em Python e o núcleo em C#, então o formato é um contrato entre as duas.

| Sentido | Mensagens |
|---|---|
| Do operador para o núcleo | `confirm`, `dismiss`, `undo_confirmation`, `remove_passage`, `advance_clock` e `close` |
| Do núcleo para o operador | `candidates`, `trajectory`, `prediction`, `no_new_passages`, `vision_unavailable`, `rejected` e `closed` |

- Toda mensagem traz `type` e `time_seconds`.
- `candidates` traz até cinco candidatos, as câmeras e a janela procuradas e as câmeras não procuradas. Sem candidato e com câmeras procuradas, nada foi encontrado. Sem câmera procurada, nenhuma era alcançável ainda, e a janela não vem.
- `trajectory` traz as passagens em ordem, cada uma marcada como confirmada ou sugerida, com a confiança, e as câmeras não procuradas.
- `prediction` traz de uma a duas câmeras, com a janela de chegada e o instante em que foi feita.
- `no_new_passages` avisa que todas as janelas venceram, e a busca segue até o operador encerrar.
- `closed` traz o histórico das decisões do operador, cada uma com o horário, inclusive as desfeitas.
- `rejected` traz um `code` estável, para comando que a ocorrência não aceita.
- Placa nunca aparece sem máscara.

### Exemplos
Um exemplo completo de cada formato fica em `docs/contratos/exemplos/`. Os testes em Python e em C# leem os mesmos arquivos, para as duas aplicações não entenderem o formato de jeitos diferentes.

### Glossário
- **Entram:** saída da câmera, `CameraExit`, passagem sugerida, `SuggestedPassage`, e mapa das câmeras, `camera_network`.
- **Muda:** a definição de ocorrência, que deixa de incluir a trajetória e passa a apontar para ela.

## Verificação
- A verificação de `vision/`, da seção 15 do `AGENTS.md`.
- `buf lint`, `buf format --diff --exit-code` e `buf breaking` contra a `origin/main`, com a mesma versão do Buf do CI.
- Testes novos:
  - o serviço gerado pode ser importado, e uma chamada a um servidor falso em `127.0.0.1` vai e volta com as mensagens novas;
  - o JSON de busca da 0.2.0 continua válido;
  - cada schema aceita um exemplo completo e recusa pelo menos: campo desconhecido, campo obrigatório ausente, denúncia sem característica, distância negativa e mensagem de sessão com `type` desconhecido.
- Critério da spec neste escopo: CA-05, na parte do Buf e dos tipos em Python.

O relatório segue o modelo, com a saída dos comandos e o que não foi verificado.
