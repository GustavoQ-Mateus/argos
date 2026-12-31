# Relatório 0.3.0, contrato

Spec: `docs/specs/spec-v0.3.0.md`
Branch: `feature/nucleo-contrato`, a partir do commit `ff84d15`
Worktree: `.worktrees/nucleo-contrato`
Verificado em: Windows 11, Python 3.13.18, uv 0.13.14 e Buf 1.76.0

## O que foi feito
- `vision.proto` ganhou o `VisionService`, o `SearchRequest`, o `SearchResponse` e o comentário com o significado do horário em `SearchQuery`. Nenhum campo existente mudou.
- `grpcio` 1.86.1 passou a ser dependência de execução. No lockfile só entraram as duas linhas que o ligam ao projeto.
- `generate_contract.py` gera também o `vision_pb2_grpc.py`, troca o `import` pelo caminho `argos.contract.vision.v1` e falha se ele não aparecer exatamente uma vez.
- Stubs de tipos do serviço em `vision_pb2_grpc.pyi` e do `grpc` em `vision/typings/grpc/`.
- Schemas do mapa das câmeras, da denúncia e da sessão do núcleo, com um exemplo de cada em `docs/contratos/exemplos/`.
- Uma amostra do JSON de busca gerada pelo código da 0.2.0, antes da mudança no `.proto`, com um teste que a lê e regrava igual.
- Glossário e referências.

## Critérios de aceite
| Id | Resultado | Como foi verificado |
|---|---|---|
| CA-05 | Verificado só na parte deste escopo | `buf lint`, `buf format --diff --exit-code` e `buf breaking` contra a `origin/main`, e `test_generated_types_are_the_ones_the_proto_file_produces` para os três arquivos em Python. Os tipos em C# são do escopo do núcleo, e o CI ainda não rodou |

Verificações pedidas pelo handoff:

| Pedido | Resultado | Teste |
|---|---|---|
| O serviço gerado é importado e uma chamada a um servidor falso em `127.0.0.1` vai e volta | Passa | `tests/contract/test_vision_service.py` |
| O JSON de busca da 0.2.0 continua válido | Passa | `test_the_search_json_of_0_2_0_is_still_read_and_written_the_same_way` |
| Cada schema aceita o exemplo e recusa campo desconhecido, obrigatório ausente, denúncia sem característica, distância negativa e `type` desconhecido | Passa | `test_camera_network_schema.py`, `test_report_schema.py` e `test_core_session_schema.py` |

## Saída dos comandos
Rodados no commit `0d5d378`, o último antes deste relatório.

```
uv sync --locked                      Resolved 170 packages, Checked 118 packages
uv run ruff format --check .          381 files already formatted
uv run ruff check .                   All checks passed!
uv run pyright                        0 errors, 25 warnings, 0 informations
uv run pytest --cov                   2213 passed, 21 skipped, cobertura total de 80%
uv run python tools/check_licenses.py all dependency licenses are accepted
buf lint                              sem saída, código 0
buf format --diff --exit-code         sem saída, código 0
buf breaking contra ff84d15           sem saída, código 0
```

Antes de qualquer mudança: 2154 testes passando, 21 pulados, cobertura de 80% e os mesmos 25 avisos do `pyright`, que vêm das bibliotecas do grupo `gpu`, não instalado aqui.

Os 21 pulados são os mesmos de antes: 10 sem o FFmpeg baixado, 9 sem as bibliotecas de GPU, 1 que pede a variável do caminho real em GPU e 1 sem a pasta de dados.

O Buf foi baixado para uma pasta temporária, com o hash igual ao do `sha256.txt` do release.

## Desvios do handoff e decisões tomadas
### Decisões do autor, diferentes do handoff ou que ele não cobria
| # | Assunto | Decisão |
|---|---|---|
| 1 | `time_seconds` nos comandos | No `advance_clock` é o novo horário. Nos outros tem de ser igual ao relógio atual, senão `rejected` com `clock_mismatch` |
| 2 | Câmera alcançável sem índice | Vai em `cameras_not_searched`. Só as duas listas vazias significam que nenhuma era alcançável. A janela vem sempre que alguma câmera era alcançável, mesmo com todas sem índice |
| 3 | `prediction` | Cada câmera traz a confiança, de 0 a 1. A ordem continua sendo a de preferência |
| 4 | `rejected` | Lista fechada: `invalid_message`, `clock_mismatch`, `clock_backwards`, `unknown_candidate`, `candidate_dismissed`, `already_confirmed`, `not_confirmed`, `unknown_passage`, `confirmed_passage` e `incident_closed` |
| 5 | Erro da visão | Mensagem nova, `vision_error`, com `incompatible_contract` ou `request_failed`, sem nova tentativa. `vision_unavailable` fica só para visão fora do ar ou lenta. A ocorrência continua aberta nos dois casos |
| 6 | Tipos do `grpc` | Stub mínimo em `vision/typings/grpc/`, com servidor e cliente síncronos, e `vision_pb2_grpc.pyi` |

Também aprovados pelo autor: a recusa de denúncia com característica vazia e a alteração de `vision/tests/platform/experiments/test_collectors.py`, fora do escopo, para incluir `grpcio` na lista de dependências de execução.

### Formatos que o handoff não detalhava
Os outros escopos dependem destes nomes.

| Onde | Escolha |
|---|---|
| Denúncia | `region` obrigatória onde o `.proto` tem posição. `cargo` exige `region` e `present`. `time_seconds` não é negativo |
| Mapa | Identificadores com letras, números, ponto, hífen e sublinhado. `exits` e `routes` podem ser listas vazias |
| `candidates` | `candidates`, `cameras_searched`, `cameras_not_searched` e `window`, com `start_seconds` e `end_seconds`. A ordem da lista é a classificação |
| Candidato | `passage_id`, `camera_id`, `start_seconds`, `end_seconds`, `confidence` e `comparisons`, sem valor de característica |
| `trajectory` | `passages`, com `status` `confirmed` ou `suggested`, e `cameras_not_searched` |
| `prediction` | `made_at_seconds` e `cameras`, cada uma com `camera_id`, `confidence` e `arrival_window` |
| `closed` | `decisions`, no mesmo formato dos comandos `confirm`, `dismiss`, `undo_confirmation`, `remove_passage` e `close` |

### Ferramentas
- `vision_pb2_grpc.py` fica fora do `ruff` e do `pyright`, como os outros dois gerados.
- A regra `N802` está desligada só no `vision_pb2_grpc.pyi`, porque `Search` e `add_VisionServiceServicer_to_server` são nomes do gRPC.
- O teste de comparação com o `VehicleDescription` acessa o descritor como `Any`, porque os stubs locais de `google.protobuf` não o declaram.

## O que não foi verificado
- O CI no Linux, o CodeQL, o gitleaks do CI e o Trivy. O gitleaks dos hooks de git rodou em cada commit.
- Os tipos em C# e a leitura dos exemplos em C#.
- O `VisionService` real. Só existe o servidor falso do teste.
- O stub do `grpc` contra um servidor completo. Ele cobre o que o teste usa e o que o handoff da visão descreve.
- O `vision_pb2_grpc.pyi` é escrito à mão, e o teste de arquivo desatualizado não o cobre. Um método novo no serviço pede a mudança nele.
- O que o JSON Schema não expressa e o código de quem lê precisa garantir: câmeras e saídas sem repetição, rotas para câmeras que existem, início não maior que o fim, horários em ordem, janela e `status` coerentes com a ocorrência.

## Pendências para o autor ou para a orquestradora
- **Núcleo:** a spec e o handoff não dizem como a confiança de cada câmera prevista é calculada. O núcleo precisa definir.
- **Núcleo:** `vision_error`, `clock_mismatch` e a lista de `code` não estão no handoff dele. Atualizar o handoff ou mandar a sessão ler este relatório.
- **Visão:** se o servidor precisar de mais membros do `grpc` do que o stub tem, o handoff dela não inclui `vision/typings/`.
- **Avaliação:** o operador simulado precisa enviar o relógio atual em todo comando que não seja `advance_clock`.
