# Spec v0.3.0, da denúncia à próxima câmera

Status: Aprovada
Classificação: Agrupa
Data: 2026-12-31
Depende de: spec 0.2.0 entregue e ADR 0015 aceita

## Objetivo
Fazer o núcleo do Argos funcionar de ponta a ponta pela primeira vez, em cenários simulados com 4 câmeras. O operador registra uma denúncia, vê os candidatos, confirma o veículo, acompanha o caminho dele e recebe a próxima câmera prevista com a janela de chegada.

A visão é a que já existe, sem treino. A saída é o terminal, sem painel.

## Lugar no roadmap
- **O que do núcleo faz funcionar:** tudo, na forma mais simples: denúncia, candidatos, confirmação, caminho e previsão. As duas aplicações da ADR 0001 conversam pela primeira vez.
- **Maior dúvida:** com o acerto atual de cor, 62,8%, e de carga no teto, 72,9%, dá para seguir o veículo entre câmeras? A resposta vem de duas medições com o mesmo núcleo, uma com as passagens do gabarito e outra com as da visão. A diferença entre elas é o que a visão atrapalha, e define o que treinar primeiro.
- **Segunda dúvida:** a regra de previsão supera o palpite simples da câmera mais próxima?

## Ordem do trabalho
1. **Contrato e regras.** O contrato ganha o serviço. O núcleo e a visão são feitos e testados com passagens sintéticas, sem AWS.
2. **Parada A, sessão curta na AWS.** Responde às perguntas da seção 1. O autor vê o resultado e decide se segue.
3. **Parada B, conjunto gerado e fixado.** As regras são ajustadas só na validação. O autor autoriza a medição.
4. **Medição única** no conjunto de avaliação e fechamento.

## Escopo
### 1. Sessão curta na AWS
| Id | Pergunta | Passa se | Se não passar |
|---|---|---|---|
| T-07 | Quanto tempo leva gravar 4 câmeras de um cenário e tirar o gabarito das posições? | Até 3 vezes a duração do cenário | Grava 2 câmeras por vez, se o T-08 passar, ou reduz a duração |
| T-08 | A mesma semente repete as rotas quando mudam as câmeras? | Diferença de até 10 centímetros em todo quadro, com veículos que andaram pelo menos 50 metros | Cada cenário é gravado de uma vez só |
| T-09 | O mapa tem 4 pontos de câmera com pelo menos uma bifurcação entre eles, e a direção de saída aparece no vídeo? | Dois caminhos diferentes a partir de uma mesma câmera, com a saída visível nas caixas. A distância pela rua entre as câmeras também é medida, porque abaixo de 130 metros a primeira previsão pode sair atrasada por causa do mapa | A posição das câmeras é revista. Sem bifurcação, a previsão não é medida, e a spec volta ao autor |
| T-10 | A carga encosta na lataria? | Folga de até 3 centímetros, medida na imagem e conferida a olho, nos dois SUVs e nas três cargas | A carga sai dos cenários, e o procurado difere dos parecidos na cor |
| T-11 | Dá para prender uma placa própria no veículo, num objeto plano com a imagem da placa? | Placa legível de perto em pelo menos um modelo | Registra. A spec de placa e as metas de placa do MVP são revistas |

O T-11 não afeta esta spec. Ele aproveita a sessão, porque a resposta muda a visão do produto e o roadmap.

### 2. Cenários com 4 câmeras, no contexto `evaluation`
| Item | Valor |
|---|---|
| Câmeras | 4, fixas, 1920x1080, 10 quadros por segundo, sem sobreposição |
| Duração | 180 segundos, revista na parada A |
| Veículos | 20 |
| Procurado | Um Nissan Patrol ou Kia Niro com carga no teto, que passa por pelo menos 3 câmeras |
| Parecidos | Pelo menos 2 do mesmo modelo e cor, sem carga, que passam por pelo menos 2 câmeras |
| Bifurcação | Procurado e parecidos tomam caminhos diferentes em pelo menos metade dos cenários |
| Clima e luz | Sol, nublado, chuva e noite |
| Validação | 4 cenários, para ajustar as regras |
| Avaliação | 10 cenários novos, com uma denúncia cada, fixados em commit antes da primeira medição |

- **Um vídeo por câmera.** O `camera_id` junta o cenário e a câmera, como `core01-cam02`, para nunca se repetir no índice.
- **Só a imagem colorida é gravada.** O gabarito vem da posição de cada veículo, com a caixa 3D projetada em cada câmera. A parte escondida por prédio, poste ou outro veículo é aproximada por raios lançados no simulador. Essa limitação vai para o relatório.
- **Mapa das câmeras.** O gerador grava `camera-network.json`, com a posição de cada câmera, as saídas dela e a distância pela rua de cada saída até as outras câmeras. São dados do mapa, e não das rotas do cenário.
- **Carga no teto.** O gerador apoia a carga na lataria, e a trava mede a folga pela imagem, e não pela caixa do veículo.
- Os cenários da 0.2.0 não são usados, e a avaliação dela não se repete.

### 3. Contrato
Em `docs/contratos/vision/v1/`, sem quebrar o que existe:
- serviço `VisionService`, com o método `Search`, que recebe `SearchRequest` e devolve `SearchResponse`. As duas envolvem `SearchQuery` e `SearchResult`;
- significado do horário: só entram passagens que **terminaram** até `end_seconds`. Assim, nenhum resultado usa imagem do futuro;
- lista das câmeras pedidas que não têm índice, para "não procurei" nunca parecer "não passou".

### 4. Serviço de visão
- `argos serve` atende por gRPC, só em `127.0.0.1`, sobre vídeos já processados pelo `argos process`.
- A busca passa a aceitar a descrição estruturada, e a filtrar por câmera e horário, como a ADR 0005 prevê.
- A frase é opcional e só desempata. Sem frase, o serviço não carrega modelo e roda sem GPU.
- Característica ainda não suportada volta como não observada, como na 0.2.0.
- Modelos, limites e recorte não mudam.

### 5. Núcleo, em `core/`
Solução em C# com .NET 10 e um comando de terminal:
1. lê a denúncia de um arquivo JSON, com local, horário, características e frase opcional;
2. calcula as câmeras próximas e a janela de horário, e pede os candidatos;
3. mostra até cinco candidatos, com o que bateu, divergiu e não foi observado;
4. recebe a decisão do operador: confirmar, descartar, desfazer, remover passagem ou encerrar;
5. depois da confirmação, avança o relógio do cenário, junta novas passagens ao caminho e mostra a próxima câmera prevista, com a segunda opção e a janela de chegada.

O modo `--json` troca as mesmas mensagens em linhas de JSON. É por ele que o operador simulado da avaliação responde.

Textos em português e inglês, por arquivo de tradução. A ocorrência fica na memória e **se perde ao fechar o programa**. O terminal avisa isso.

### 6. Avaliação
- `argos evaluate-tracking` roda as denúncias pelo núcleo, com o operador simulado da visão do produto: ele confirma o procurado só se estiver entre os cinco primeiros.
- São duas rodadas, com o mesmo núcleo:
  - **Regra:** um servidor em `evaluation` responde pelo mesmo contrato, com as passagens e características do gabarito.
  - **Sistema:** o serviço de visão real responde.
- O núcleo não sabe em qual rodada está.
- Referências simples: a câmera mais próxima em linha reta, para a previsão, e só a aparência, sem o tempo de deslocamento, para o caminho.
- A previsão sai no fim da passagem, mais 5 segundos, e mais 10 na primeira, como nos requisitos não funcionais.
- Resumo público em `vision/evaluation-results/` e registro no MLflow, com os campos da ADR 0009.

## Fora do escopo
- Painel, mapa, API HTTP e PostgreSQL.
- Treino de modelo, van, detector de peças, ONNX e DVC.
- O recorte com o espaço do teto. Ele muda a visão, e aqui ela fica igual para a medição dizer o quanto atrapalha.
- Placa e aviso de clonagem. A denúncia aceita a placa, e a resposta é "ainda não suportada".
- Reconhecimento pela aparência entre câmeras e busca por foto.
- Acionamento simulado, Kafka, login e câmeras ao vivo.

## Desenho
### Módulos
| Módulo | Papel | Depende de |
|---|---|---|
| `incidents` | Denúncia, ocorrência e decisões do operador | Interface pública de `routing` |
| `routing` | Mapa das câmeras, caminho e previsão | Nenhum |
| Cliente da visão | Adaptador gRPC da porta de busca | Contrato |
| Terminal | Entrada e saída, sem regra | `incidents` e `routing` |

O domínio de `incidents` e de `routing` não conhece gRPC, JSON nem terminal. Um teste de arquitetura confere.

### Domínio
| Objeto | Tipo | Regra que protege |
|---|---|---|
| `Report` | Objeto imutável | Tem local, horário e pelo menos uma característica |
| `Incident` | Agregado | Só confirma candidato apresentado nela e não descartado. Tem no máximo uma confirmação ativa. Sem confirmação não há previsão. Desfazer guarda o histórico. Encerrada, não muda |
| `CameraGraph` | Objeto de valor | Só liga câmeras que existem, com distância positiva |
| `TravelTime` | Objeto de valor | Mínimo nunca maior que o máximo |
| `Trajectory` | Agregado, dono do caminho | Passagens em ordem de horário, com deslocamento possível entre elas e sem repetição. Passagem removida não volta |

A ocorrência guarda só o identificador do caminho.

**Passagens seguintes.** Depois da confirmação, as novas entram sozinhas, marcadas como sugeridas e com a confiança. Se o operador remove uma, ela e as que vieram depois saem, e o caminho é refeito a partir da anterior.

### Funções puras, em TDD
| Função | O que decide |
|---|---|
| Câmeras próximas | Quais câmeras o veículo já poderia ter alcançado desde o local e o horário da denúncia |
| Deslocamento possível | Se dá para ir de uma passagem a outra no tempo que passou, mesmo pulando uma câmera que não o viu |
| Direção de saída | Por qual saída o veículo deixou a câmera, pelas últimas caixas da passagem |
| Próxima passagem | Qual candidato possível entra no caminho, ou nenhum. Sem candidato aceitável, nada é forçado |
| Previsão | As duas câmeras mais prováveis, pela direção de saída, pela distância na rua e pelas janelas que já venceram |
| Janela de chegada | O intervalo de horário, pela distância e pelos limites de velocidade |

As regras do `Incident` e do `Trajectory` também começam pelo teste. Limites de velocidade, nota mínima e pesos são escolhidos na validação e gravados num arquivo de configuração.

### Porta
`IPassageSearch`, definida pelo núcleo, recebe descrição, câmeras e janela, e devolve candidatos. É implementada pelo cliente gRPC e, nos testes, por um falso controlado.

### Fluxo e falhas
| Situação | O que acontece |
|---|---|
| Visão fora do ar ou lenta | Cada chamada espera até 5 segundos e é tentada até 3 vezes, com intervalo crescente e variação. Repetir é seguro, porque a busca só lê |
| As três tentativas falham | A ocorrência continua aberta e como estava. O terminal diz que a visão está indisponível, e a última previsão aparece com o horário em que foi feita. A busca volta no próximo passo do relógio |
| Resposta repetida | A passagem já conhecida é ignorada, pelo identificador |
| Resposta atrasada | Cada pedido leva o número de revisão da ocorrência. Se ela mudou, a resposta é descartada |
| Câmera sem índice | Aparece como "não procurada" e não conta como "não passou" |
| Nenhum candidato | "Nenhum veículo encontrado", com as câmeras e a janela procuradas |
| Veículo some | Vencidas todas as janelas, o caminho fica como "sem novas passagens", e a busca segue até o operador encerrar |
| Resposta fora do contrato ou versão diferente | Erro claro, sem nova tentativa |

### Dados e concorrência
Um processo, uma ocorrência por vez e um comando de cada vez. O operador espera a primeira busca. As seguintes acontecem a cada passo do relógio. Cada aplicação só lê os próprios dados.

## Decisões
Aprovadas pelo autor em 2026-12-31, antes do Draft:
- o núcleo vem antes do treino;
- as passagens seguintes não pedem nova confirmação;
- a confirmação pode ser desfeita;
- `routing` é dono do caminho;
- os cálculos são funções puras, em TDD.

**Aprovadas junto com esta spec, em 2026-12-31:**

| Assunto | Decisão | Motivo | Custo |
|---|---|---|---|
| Núcleo em C# e gRPC já nesta spec | Sim | Prova a ligação entre as duas aplicações, que nunca rodaram juntas | Uma linguagem e um CI a mais agora |
| PostgreSQL | Fica para a spec da API e do painel | A regra é a dúvida, e o banco não ajuda a respondê-la | A ocorrência se perde ao fechar o programa |
| CQRS e Event Sourcing | Não entram | Um modelo só atende leitura e escrita | Nenhum agora. CQRS volta a ser avaliado com o painel |
| Falhas da visão | Como na tabela de fluxo | A ocorrência não pode sumir nem mudar por falha de rede | Mais testes de falha |
| Escala | Uma ocorrência por vez, sem cache | 4 câmeras cabem com folga | O limite é revisto com o painel |
| Testes | TDD na regra, contrato entre as duas aplicações e um teste ponta a ponta sem GPU no CI | A ligação é a parte nova | O CI fica mais longo |
| Metas | Obrigatórias na rodada da regra e só publicadas na do sistema | O acerto da visão é a dúvida medida, e não uma promessa | O sistema pode sair com número baixo, à vista |
| Gasto na AWS | Teto de US$ 10, com parada em US$ 8 | Ver a estimativa abaixo | Cada sessão pede autorização do autor |

A **ADR 0015** registra os nove itens de desenho e a antecipação do núcleo, que as ADRs 0001, 0002, 0006 e 0010 põem na etapa 3. Ela também diz que o trabalho que as ADRs 0013 e 0014 marcam para a 0.3.0 passa para a spec de treino. Nenhuma ADR aceita é reescrita.

### Estimativa de gasto
| Item | Estimativa |
|---|---|
| Sessão curta, de 1 hora a 1 hora e meia | US$ 1 a 1,50 |
| 14 cenários de 3 minutos, supondo de 2 a 3 vezes a duração, mais o preparo | US$ 2 a 3 |
| Refazer parte dos cenários | até US$ 2,50 |
| **Total** | **US$ 3 a 7** |

A única medida que existe é de 4 câmeras coloridas, sem gabarito: 1,53 vez a duração. O gerador atual usa três sensores por câmera e levou 2,15 vezes com uma câmera só. Por isso esta spec grava só a imagem colorida, e o T-07 confirma o tempo antes do conjunto.

## Dependências novas
Versões e licenças conferidas no NuGet e no PyPI em 2026-12-31.

| Dependência | Para quê | Licença |
|---|---|---|
| `Grpc.Net.Client` 2.85.0 | Cliente da visão | Apache-2.0 |
| `Google.Protobuf` 3.37.1 | Mensagens do contrato | BSD-3-Clause |
| `Grpc.Tools` 2.86.0 | Gerar os tipos, só na compilação | Apache-2.0 |
| `xunit.v3` 4.0.4, `xunit.runner.visualstudio` 4.0.2 e `Microsoft.NET.Test.Sdk` 18.13.0 | Testes | Apache-2.0 e MIT |
| `TngTech.ArchUnitNET.xUnitV3` 0.13.5 | Teste de arquitetura | Apache-2.0 |
| `Grpc.AspNetCore.Server` 2.85.0 | Servidor falso dos testes do cliente, só no projeto de testes | Apache-2.0 |
| `grpcio` 1.86.1 | Servidor da visão. Hoje só há o `grpcio-tools`, de desenvolvimento | Apache-2.0 |

A compatibilidade entre elas é confirmada na implementação. O Polly, previsto no roadmap, não entra. A nova tentativa é um laço curto no adaptador. A do próprio cliente gRPC não serve, porque o tempo limite dela soma todas as tentativas, e uma visão lenta nunca seria chamada de novo.

## Metas
São propostas, ainda sem medição. Só mudam antes da avaliação, com o motivo registrado.

| Medida | Rodada da regra | Rodada do sistema |
|---|---|---|
| Caminho, precisão | 90% | Publicada, sem meta |
| Caminho, cobertura | 80% | Publicada, sem meta |
| Previsão, primeira opção | Mais acertos que a câmera mais próxima | Publicada, sem meta |
| Previsão, duas opções | Publicada, sem meta | Publicada, sem meta |
| Previsão a tempo | 90% das certas | Publicada, sem meta |
| Procurado em primeiro e entre os cinco primeiros | Publicada, sem meta | Publicada, sem meta |

Precisão e cobertura são as da visão do produto. São 10 denúncias, e um erro numa delas muda muito o resultado. O README diz isso.

## Critérios de aceite
| Id | Critério | Como verificar |
|---|---|---|
| CA-01 | T-07 a T-11 têm resposta com evidência, e a decisão do autor vem antes da geração do conjunto | Changelog |
| CA-02 | O gasto fica em até US$ 10, e depois de cada `down` só resta a base permanente | `argos cloud leftovers` e console de custos |
| CA-03 | Cada cenário cumpre a tabela da seção 2 | Teste que lê os 14 cenários |
| CA-04 | O conjunto de avaliação foi fixado em commit anterior à primeira medição e não repete semente da validação nem da 0.2.0 | Teste e histórico do git |
| CA-05 | O contrato passa no Buf sem mudança incompatível, e os tipos em Python e C# estão atualizados | CI |
| CA-06 | A busca nunca devolve passagem que terminou depois do horário pedido, nem de câmera não pedida | Teste |
| CA-07 | Uma denúncia roda do registro ao encerramento, com as duas aplicações reais conversando por gRPC | Teste ponta a ponta no CI, com índice sintético e sem GPU |
| CA-08 | As regras de `Report`, `Incident` e `Trajectory` recusam cada violação da tabela do domínio | Testes de unidade |
| CA-09 | Desfazer a confirmação e remover uma passagem refazem o caminho, e o histórico mostra as duas ações | Testes de unidade e execução registrada |
| CA-10 | Com a visão fora do ar, lenta, repetindo ou respondendo atrasada, a ocorrência se comporta como na tabela de fluxo | Um teste por linha da tabela |
| CA-11 | O domínio do núcleo não depende de gRPC, JSON nem terminal, e `routing` não conhece `incidents` | Teste de arquitetura |
| CA-12 | A visão e o núcleo não leem o gabarito | Teste de arquitetura e execução sem o gabarito |
| CA-13 | As metas da rodada da regra são atingidas no conjunto de avaliação | `argos evaluate-tracking` |
| CA-14 | A rodada do sistema está publicada ao lado da rodada da regra e das referências, com o tamanho da amostra | Resumo no repositório e README |
| CA-15 | Repetir a avaliação dá os mesmos candidatos, caminhos e previsões | Duas execuções comparadas |
| CA-16 | O serviço de visão só escuta em `127.0.0.1` | Teste |
| CA-17 | Placa informada na denúncia não aparece em log, erro, terminal nem resumo | Teste |
| CA-18 | O relatório mostra os testes de regra falhando antes e passando depois | Revisão do relatório |
| CA-19 | A verificação completa passa em Python e em C#, e o PR está com todos os checks verdes | Comandos e página do PR |

Se uma meta não for atingida, o resultado é registrado como está, e o autor decide. A avaliação não é repetida com regras ajustadas sobre ela.

## Impacto em contrato e schema
- Serviço e mensagens novas em `docs/contratos/vision/v1/`, compatíveis com a versão atual.
- Formato novo de `camera-network.json`, com schema em `docs/contratos/`.
- Formatos novos da denúncia e da sessão do núcleo, no modo `--json`, com schema em `docs/contratos/`. A avaliação é em Python e o núcleo em C#, e os dois precisam do mesmo formato. Acréscimo aprovado pelo autor em 2026-12-31, antes do código.
- O índice em SQLite não muda.
- **Glossário:** entram a saída da câmera e a passagem sugerida, e a trajetória passa para `routing` também na definição de ocorrência.
- **C4:** o núcleo e o serviço de visão passam a entrar na 0.3.0.

## Impacto em segurança
- **L-01:** o serviço de visão escuta só na própria máquina. Não há login, como já é aceito no MVP.
- **L-03:** a denúncia em JSON é validada na entrada, com limite de tamanho.
- **P-02:** a ocorrência não é gravada, e nada fica guardado depois de fechar. Os vídeos são simulados.
- **P-03:** a máscara da placa vale também no núcleo.
- **P-06:** cada decisão do operador sai com o horário no resultado.
- **C-07:** a recusa de treino com cenário de avaliação passa para a spec de treino.

O modelo de ameaças é atualizado com os arquivos e testes.

## O que observar
- Tempo de cada busca pelo gRPC, com o p95, contra a meta de 2 segundos do produto.
- Quantas novas tentativas e quantas falhas definitivas houve.
- Em cada denúncia perdida, em qual etapa ela se perdeu: candidato, confirmação, caminho ou previsão. É essa conta que diz o que melhorar primeiro.

Logs em JSON nas duas aplicações, com o identificador da ocorrência. O OpenTelemetry entra com a API.

## Verificação
A verificação da 0.2.0, sem repetir o `argos evaluate`, mais:
```
dotnet format --verify-no-changes
dotnet build -warnaserror
dotnet test
uv run argos evaluate-tracking
```
Os comandos `dotnet` rodam dentro de `core/`, e o `uv`, dentro de `vision/`.
O CI ganha o `ci-dotnet.yml` do padrão e o CodeQL de C#. A seção 15 do `AGENTS.md` ganha os comandos de `core/`. A aprovação desta spec autoriza essas duas mudanças.

O fluxo real: registrar no terminal uma denúncia de um cenário de avaliação, confirmar o procurado, remover uma passagem, desfazer a confirmação e encerrar.

## Divisão do trabalho
| Ordem | Escopo | Branch | Worktree | Depende de |
|---|---|---|---|---|
| 1 | Contrato e tipos gerados em Python | `feature/nucleo-contrato` | `.worktrees/nucleo-contrato` | Spec e ADR 0015 na `main` |
| 2 | Núcleo em C# e CI de .NET | `feature/nucleo-ocorrencia` | `.worktrees/nucleo-ocorrencia` | 1 |
| 2 | Serviço de visão, filtros e busca estruturada | `feature/nucleo-visao` | `.worktrees/nucleo-visao` | 1 |
| 2 | Gerador com 4 câmeras e testes do CARLA | `feature/nucleo-cenarios` | `.worktrees/nucleo-cenarios` | 1 |
| 3 | Avaliação e teste ponta a ponta | `feature/nucleo-avaliacao` | `.worktrees/nucleo-avaliacao` | Os três da ordem 2 |

Os três da ordem 2 podem andar ao mesmo tempo. O núcleo não espera a AWS.

## Ações do autor
1. Aprovar a ADR 0015.
2. Autorizar cada sessão na AWS, com `aws login` antes.
3. Decidir na parada A e liberar a medição na parada B.
4. Copiar os cenários de avaliação para o Drive privado antes da medição.
5. Depois do merge do CI de .NET, rodar `scripts/configurar-repo.sh` com os checks novos.

## Referências
- gRPC, nova tentativa no .NET, https://learn.microsoft.com/en-us/aspnet/core/grpc/retries
- gRPC, tempo limite no .NET, https://learn.microsoft.com/en-us/aspnet/core/grpc/deadlines-cancellation
- Buf, regras de lint, https://buf.build/docs/lint/rules/
- CARLA, API do Python, https://carla-ue5.readthedocs.io/en/latest/python_api/
- Agregados, https://martinfowler.com/bliki/DDD_Aggregate.html
- Testes do CARLA, `docs/relatorio-0.2.0-parte1-carla.md`

## Changelog
