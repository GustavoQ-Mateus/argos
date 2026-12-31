# Handoff 0.3.0, núcleo

Status: Aprovado
Spec: `docs/specs/spec-v0.3.0.md`, aprovada e já na `main`
Branch: `feature/nucleo-ocorrencia`
Worktree: `.worktrees/nucleo-ocorrencia`
Relatório de fechamento: `docs/relatorio-0.3.0-nucleo.md`

Começa depois que o contrato estiver na `main`. Pode andar junto com o serviço de visão e com o gerador de cenários. Não usa AWS, GPU nem vídeo.

## Antes de começar
Leia, nesta ordem: `AGENTS.md`, a spec, as ADRs 0001, 0006 e 0015, `docs/produto/glossario.md` e os contratos `vision.proto`, `camera-network.schema.json`, `report.schema.json` e `core-session.schema.json`.

Este handoff completa a spec e não a substitui. Se os dois divergirem, ou se algo estiver ambíguo, pare e pergunte ao autor.

Antes de escrever, mostre ao autor um plano curto, com os arquivos, a ordem e como cada item será verificado, e espere a aprovação.

## Onde trabalhar
- Só dentro da worktree acima. Confira com `git rev-parse --show-toplevel` e `git branch --show-current` antes de editar.
- Pastas deste escopo:
  - `core/`;
  - `.github/workflows/ci-dotnet.yml` e o job de C# em `.github/workflows/seguranca.yml`;
  - a seção 15 do `AGENTS.md`, só para os comandos de `core/`;
  - `docs/referencias.md` e `docs/seguranca/modelo-de-ameacas.md`, só as linhas deste escopo, porque outras sessões mexem nos mesmos arquivos.
- Não altere `vision/`, contratos, specs, ADRs nem `.claude/`. Achou algo errado neles, escreva no relatório.
- Commits locais pequenos. Sem push, PR, merge ou tag até a orquestradora revisar.

## Ordem sugerida
1. Solução vazia, CI de .NET e teste de arquitetura.
2. `routing`: mapa, funções puras e `Trajectory`, em TDD.
3. `incidents`: `Report` e `Incident`, em TDD.
4. Cliente da visão, com os testes de falha.
5. Terminal e modo `--json`.
6. Documentos e relatório.

Nas etapas 2 e 3, o teste entra em commit próprio, antes do código que o faz passar. O relatório traz a saída dos dois momentos, porque o CA-18 pede isso.

## Detalhes que a spec deixa em aberto
### Estrutura
| Projeto | Papel | Depende de |
|---|---|---|
| `core/src/Argos.Routing` | Mapa, caminho, previsão e cálculos | Nenhum |
| `core/src/Argos.Incidents` | Denúncia, ocorrência, casos de uso e a porta `IPassageSearch` | `Argos.Routing` |
| `core/src/Argos.VisionClient` | Adaptador gRPC da porta | `Argos.Incidents` |
| `core/src/Argos.Cli` | Terminal, leitura de arquivos, logs e montagem | Todos |
| `core/tests/Argos.Core.Tests` | Unidade, integração e arquitetura | Todos |

- `Argos.slnx`, `global.json` e `Directory.Build.props` ficam em `core/`, com `Nullable`, avisos como erro e lockfile do NuGet.
- O projeto de testes leva `IsTestingPlatformApplication` como `false`. Sem isso, o `dotnet test` do .NET 10 recusa rodar com as versões de xUnit da spec, e o filtro por `Category` do CI e do hook não funciona.
- Os tipos do contrato são gerados na compilação, a partir de `docs/contratos/`. Nada gerado entra no git.
- O log usa o que já vem no .NET, pela referência ao framework do ASP.NET Core. Nenhum pacote novo por isso.
- O domínio tem a própria descrição do veículo, e o adaptador converte. Um teste falha se o contrato ganhar uma característica que a conversão não conhece.

### Relógio do cenário
- Todo horário do domínio vem do relógio do cenário, nunca do relógio da máquina.
- Ele começa no horário da denúncia e só anda por comando do operador. Voltar é recusado.
- A primeira busca sai na abertura. A cada avanço, o núcleo busca de novo: antes da confirmação, atualiza os candidatos; depois dela, atualiza o caminho e a previsão.
- Só entra na busca a câmera que o veículo já poderia ter alcançado até o relógio atual, antes e depois da confirmação. Se não houver nenhuma, **a visão não é chamada**, porque no contrato a lista de câmeras vazia quer dizer todas. O terminal diz que nenhuma câmera é alcançável ainda, e não que nada foi encontrado. Um teste cobre os dois casos.
- O pedido leva um início de janela só. Vai o menor deles, e o núcleo aplica o limite de cada câmera na resposta.
- O fim da janela de toda busca é o relógio atual, então nada do futuro entra.
- O atraso de 5 e de 10 segundos da medição é do operador simulado, no escopo da avaliação. O núcleo não o conhece.

### Regras de cálculo
| Função | Regra |
|---|---|
| Câmeras próximas | O tempo mínimo sai da distância em linha reta e da velocidade máxima, porque a rua nunca é mais curta. Vale a passagem que terminou depois dessa chegada mais cedo |
| Deslocamento possível | Usa o caminho mais curto pelas ruas, inclusive passando por câmeras que não viram o veículo. Só o tempo mínimo torna impossível, porque o veículo pode ter parado |
| Folga da câmera | Distância configurada, descontada dos cálculos, porque o veículo aparece antes de chegar ao ponto da câmera |
| Direção de saída | A saída cuja região contém o centro das últimas caixas. Fora de todas, a resposta é "desconhecida" |
| Próxima passagem | A nota junta a confiança da visão, o tempo e a saída. Abaixo da nota mínima, nenhuma entra. A saída só pesa, nunca elimina |
| Previsão | Até duas câmeras, pela saída, pela distância e pelas janelas que já venceram |
| Janela de chegada | Do tempo na velocidade máxima ao tempo na velocidade mínima, mais uma folga para paradas |

- Empate se resolve pelo horário de início e depois pelo identificador da passagem, para o resultado se repetir.
- O caminho começa na passagem confirmada. As anteriores a ela não entram.
- Limites, folgas, pesos e nota mínima ficam em `core/tracking-parameters.json`, validado na abertura. Os valores daqui são provisórios, e o relatório diz isso. Quem ajusta é o escopo da avaliação, só com a validação.

### Ocorrência
- Candidato descartado não volta à lista. Os cinco mostrados são os cinco primeiros que sobram depois dos filtros do núcleo.
- Passagem confirmada não sai por `remove_passage`. Para isso existe `undo_confirmation`.
- Desfazer a confirmação apaga o caminho e a previsão, volta a mostrar candidatos e mantém o histórico.
- Remover uma passagem tira também as seguintes. O caminho é refeito a partir da anterior, com o que já se conhece até o relógio. Só a removida fica proibida. As seguintes podem voltar, se ainda forem possíveis.
- Cada mudança aumenta a revisão. Resultado de busca pedido em revisão antiga é descartado.
- Cada decisão guarda o horário do cenário, e o histórico sai ao encerrar.

### Cliente da visão
- A nova tentativa é escrita no adaptador, como diz a spec. A do cliente gRPC fica desligada.
- São até 3 tentativas, cada uma com 5 segundos. Entre elas, espera de até 0,5 e até 1 segundo, com variação aleatória. O tempo e o sorteio são injetados, para o teste não esperar.
- Só repete em `UNAVAILABLE` e `DEADLINE_EXCEEDED`. Outro erro, ou `contract_version` diferente de `argos.vision.v1`, vira erro claro na hora.
- A resposta pode ter até 16 MB. O padrão do .NET é 4 MB, e 80 passagens longas com todas as caixas chegaram a 8,4 MB num cálculo com o contrato atual.
- Cada chamada leva o identificador da ocorrência, um UUID, no metadado `argos-incident-id`, para os logs das duas aplicações se ligarem.
- O endereço vem de `ARGOS_VISION_ADDRESS`, com padrão `http://127.0.0.1:50051`. Endereço fora da própria máquina é recusado na abertura. O serviço de visão usa a mesma porta padrão.
- Os testes sobem um servidor gRPC falso em `127.0.0.1`, em porta livre, que atrasa, cai, repete e responde fora do contrato. Levam o trait `Category` com `Integration`.
- O servidor falso usa o `Grpc.AspNetCore.Server` 2.85.0, Apache-2.0, só no projeto de testes.

### Terminal
- Comando `run`, com `--report`, `--network`, `--parameters`, `--language` e `--json`. O idioma padrão é `pt-BR`, e o outro é `en`.
- Sem `--json`, os comandos do operador têm as mesmas ações do contrato da sessão. O avanço sem valor anda 5 segundos.
- Com `--json`, a saída padrão tem só as linhas do contrato. O log sai em JSON na saída de erro, nos dois modos.
- Linha inválida responde `rejected` com um `code` e não derruba a sessão. Fim da entrada encerra a ocorrência.
- Denúncia, mapa e linha de comando têm limite de 64 KB, e campo desconhecido é recusado.
- Na abertura, o terminal avisa que a ocorrência se perde ao fechar.
- Texto que veio de arquivo ou da visão perde os caracteres de controle antes de ir para a tela.

### Placa e frase
- `LicensePlate` se mostra só com asteriscos, em qualquer conversão para texto.
- A placa vai para a visão no pedido, que responde "ainda não suportada". Fora do pedido, nunca aparece.
- A frase da denúncia pode conter uma placa. Por isso ela não vai para log, erro nem saída do núcleo, e exceção do gRPC é registrada só com o código.

### CI
- `ci-dotnet.yml` parte do modelo do padrão, com `core` como pasta de trabalho, `global.json` de `core/` e as actions fixadas por SHA. O `--collect` de cobertura sai, porque pede um pacote que a spec não lista.
- O filtro `Category!=E2E` fica, então os testes de integração rodam no CI.
- O job novo se chama `codeql-csharp`, no formato do `codeql-python`. O autor roda `scripts/configurar-repo.sh` depois do merge.

## Verificação
Dentro de `core/`, porque da raiz o .NET ignora o `core/global.json`:
```
dotnet restore --locked-mode
dotnet format --verify-no-changes
dotnet build -warnaserror
dotnet test
```

Critérios da spec neste escopo:

| Id | O que mostrar |
|---|---|
| CA-05 | Tipos em C# gerados do contrato atual |
| CA-08 e CA-09 | Um teste por regra da tabela do domínio, mais desfazer e remover |
| CA-10 | Um teste por linha da tabela de fluxo e falhas |
| CA-11 | Teste de arquitetura, que falha com uma dependência proibida colocada de propósito |
| CA-12 | O núcleo só abre a denúncia, o mapa e os parâmetros |
| CA-15 | Duas sessões iguais, com saídas idênticas |
| CA-17 | Placa e frase procuradas em log, erro, tela e JSON |
| CA-18 | Commits e saídas dos testes, antes e depois |
| CA-19 | Comandos acima, na parte de C# |

Além dos testes, rode uma sessão completa contra o servidor falso, nos dois idiomas e no modo `--json`, e ponha a saída no relatório. A ligação com a visão real é do escopo da avaliação, e o relatório registra que ela ainda não foi verificada.
