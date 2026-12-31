# Roadmap

Status: Aprovada
Revisado em: 2026-12-31, depois do fechamento da spec 0.2.0

**Núcleo:** a partir de uma denúncia, encontrar o veículo nas câmeras próximas, montar o caminho dele e prever a próxima câmera.

**O que do núcleo já funciona:** só a busca num vídeo de uma câmera, pela 0.2.0. Em 20 cenários simulados, o veículo certo ficou em primeiro em 15 com a frase em português e em 16 com a frase em inglês, e entre os cinco primeiros em todos. O resumo está em `vision/evaluation-results/evaluation-36d759294c14.json`. Denúncia, caminho e previsão ainda não existem.

Cada spec só começa depois que a anterior foi entregue e este roadmap foi revisto. O escopo é fechado quando a spec é escrita. A classificação segue a seção 2 do `AGENTS.md`.

## Até o núcleo funcionar inteiro
| Spec | Entrega | O que do núcleo faz funcionar | Maior dúvida | Pronta quando | Classificação |
|---|---|---|---|---|---|
| 0.1.0, entregue | Alicerce | Base para todas | Nenhuma | Entregue em 2026-12-18 | Interno |
| 0.2.0, entregue | Primeiro veículo encontrado num vídeo, por uma frase | Achar e descrever o veículo | O simulador e os modelos prontos bastam? Em parte: carroceria, cor e carga ficaram abaixo da meta | Entregue em 2026-12-22, com dois critérios registrados como falha | Post |
| 0.3.0 | Da denúncia à próxima câmera, com 4 câmeras, no terminal | Denúncia, candidatos, confirmação, caminho e previsão, com as duas aplicações conversando | O acerto atual da visão basta para seguir o veículo? | As metas da regra são atingidas, e o resultado com a visão real está publicado | Agrupa |

## Até o MVP
A 0.4.0 é a próxima depois do núcleo. As seguintes são previsão, e a medição da 0.3.0 pode mudar a ordem delas.

| Spec | Entrega | O que melhora no núcleo | Depende de | Classificação |
|---|---|---|---|---|
| 0.4.0 | Treino do que mais atrapalhar o resultado, provavelmente cor e carga no teto. **Primeiro passo:** procurar datasets prontos com licença conferida, e gerar no CARLA só o que faltar. Entram o recorte com o espaço do teto, a van, o DVC e a recusa de treino com cenário de avaliação | Descrever melhor o veículo | Medição da 0.3.0 e ADR sobre imagens de terceiros no treino | Post |
| 0.5.0 | API, PostgreSQL e painel com o mapa da cidade simulada | O operador usa pela tela, e a ocorrência fica guardada | Protótipo da tela aprovado antes do código | Post |
| 0.6.0 | Reconhecimento pela aparência entre câmeras e busca por foto | Seguir o veículo quando as características não bastam | Cenários com várias câmeras da 0.3.0 | Post |
| 0.7.0 | Detector de peças, com caixas de rodas e carga no player, comparação das duas versões da ADR 0014 e modelos em ONNX | Mostrar onde está cada característica | Dados com a posição das peças | Post |
| 0.8.0 | Marca, modelo e as características que os dados permitirem, como fumê, acessórios e adesivos | Mais pistas na denúncia | Datasets com licença conferida, porque o CARLA não troca essas peças | Agrupa |
| 0.9.0 | Danos, peças divergentes e lanterna queimada | Mais pistas na denúncia | Dataset com licença conferida | Agrupa |
| 0.10.0 | Leitura de placa e aviso de clonagem | A pista mais forte | Teste T-11, da placa própria no CARLA | Post |
| 1.0.0 | **MVP**, com as 30 denúncias geradas, fixadas e medidas | O conjunto inteiro, com as metas da visão | Todas as anteriores que forem mantidas, e o tempo de gravação de 8 câmeras | Post |

## Dúvidas que podem mudar a ordem
| Dúvida | Teste que responde | Resultado | O que depende dela |
|---|---|---|---|
| Dá para gravar 4 câmeras com gabarito a um custo aceitável? | T-07, na 0.3.0 | Sem resposta. Só com a imagem colorida, 1,53 vez a duração | 0.3.0 e 0.6.0 |
| Dá para gravar 8 câmeras? | T-01, na 0.2.0 | Reprovou: 7,82 vezes a duração, com limite de 5 | O tamanho do cenário do MVP |
| A semente repete as rotas quando mudam as câmeras? | T-08, na 0.3.0 | Sem resposta. Com as mesmas câmeras, passou no T-05 | Gravar as 8 câmeras do MVP em partes |
| O mapa tem bifurcações entre câmeras? | T-09, na 0.3.0 | Sem resposta | A previsão inteira |
| A carga encosta na lataria? | T-10, na 0.3.0 | Sem resposta. Na 0.2.0 ela flutuava | 0.3.0 e 0.4.0 |
| Dá para pôr placa própria no veículo? | T-03, na 0.2.0, e T-11, na 0.3.0 | Pela troca de textura, reprovou em 18 de 18 modelos. Com uma peça presa ao veículo, sem resposta | 0.10.0 e as metas de placa do MVP |
| Dá para trocar rodas, fumê, sujeira e adesivos no CARLA? | T-04, na 0.2.0 | Reprovou em 18 de 18 modelos | 0.8.0 e parte da 0.9.0, que passam a depender de datasets |
| Há datasets prontos com licença que permita publicar o modelo? | Pesquisa no começo da 0.4.0 | Sem resposta | 0.4.0, 0.7.0, 0.8.0 e 0.9.0 |
| O acerto da visão basta para seguir o veículo? | As duas rodadas de avaliação da 0.3.0 | Sem resposta | O escopo da 0.4.0 e a ordem entre 0.4.0 e 0.6.0 |
| Todos os modelos cabem em 8 GB? | Medição na 0.7.0 e na 0.10.0 | Sem resposta. O pico da 0.2.0 foi de 1,15 GB | Tamanho dos modelos, ONNX e TensorRT |

Reprovou, as linhas da última coluna mudam no mesmo PR.

Característica que não puder ser simulada nem tiver dado com licença conferida **não é dada como suportada**. A spec registra o motivo, e a visão do produto é revista. Até lá, a resposta é "não observado", com o motivo "ainda não suportada".

## Depois do MVP
A ordem e os números são previsão.

| Spec | Nome | Entrega |
|---|---|---|
| 1.1.0 | Vídeo real | Teste combinado com o veículo do autor, filmado por câmera parada enquanto ele passa, borrão de placas e rostos na exportação e comparação com a simulação. Nunca câmera presa num veículo em movimento, pela ADR 0012 |
| 2.0.0 | Câmeras ao vivo | Ingestão em Go, com conexão, reconexão e distribuição de quadros, e eventos no Kafka. É versão principal porque muda a forma de conversar com a visão |
| 2.1.0 | Acesso e auditoria | Login por OIDC com Keycloak, perfis, permissão em cada operação e trilha de auditoria |
| 2.2.0 | Lista de procurados | Vigilância contínua, alertas, acionamento simulado, revisão do prazo de 1 hora e escolha do banco vetorial |
| 2.3.0 | Escala | Kubernetes com KEDA, métricas em painéis, SLO do alerta e teste de carga com 100 câmeras simuladas |
| 2.4.0 | Assistente | Resumo da ocorrência e respostas só com base nos registros, com avaliação das respostas. Só leitura |
| 2.5.0 | Nuvem | Demonstração na AWS, criada e destruída por Terraform, com implantação por GitOps e runbook de incidente. O HLS leva só o vídeo original, e o painel desenha as detecções por cima, pela ADR 0012 |

**Ainda sem ordem**
- **Ruas reais do OpenStreetMap**, com PostGIS, no grafo e no mapa.
- **Utilitários e picapes**, com modelo 3D em CC0, CC-BY ou feito pelo autor.
- **Acompanhamento de deriva**, para ver se o acerto cai com noite, chuva ou câmera nova.

## Cobertura prevista
Momento em que cada tecnologia deve entrar. É previsão, não compromisso: cada item só entra pela spec que precisar dele.

**Visão e dados**

| Item | Entra em | Condição |
|---|---|---|
| RF-DETR, OC-SORT e SigLIP 2 | 0.2.0 | ADRs 0004 e 0005 |
| CARLA, Terraform e EC2 com GPU | 0.2.0 | Cota liberada |
| MLflow | 0.1.0 | ADR 0009 |
| DVC e ajuste de modelo | 0.4.0 | ADR 0009 |
| ONNX Runtime em Python | 0.7.0 | ADR 0006 |
| Label Studio | 0.4.0 ou depois | Só se houver imagem para rotular à mão |
| OCR de placa | 0.10.0 | `fast-plate-ocr` |
| Reidentificação, com Rank-1 e mAP | 0.6.0 | Treino só com CARLA, até uma ADR dizer outra coisa |
| TensorRT e quantização INT8 | Quando a vazão falhar | Medição e perda de acerto dentro do limite |
| Evidently | Depois do MVP | Spec de deriva |

**Núcleo, painel e contrato**

| Item | Entra em | Condição |
|---|---|---|
| Protocol Buffers e Buf | 0.2.0 | ADR 0006 |
| .NET 10, DDD tático, gRPC, xUnit e TDD nas regras | 0.3.0 | ADR 0015 |
| ASP.NET Core, EF Core e PostgreSQL | 0.5.0 | ADR 0010 |
| Testcontainers e SonarCloud | 0.5.0 | Docker em execução |
| NSubstitute | 0.5.0 | Só se um falso escrito à mão não bastar |
| Polly | Sem data | Um laço curto no adaptador já faz a nova tentativa. Só entra se faltar algo |
| CQRS | 0.5.0 | Só se leitura e escrita precisarem de modelos diferentes |
| Teste de mutação | 0.5.0 | Regra de trajetória e previsão |
| React, TanStack Query, MapLibre, SignalR, Vitest e Playwright | 0.5.0 | Confirmados na spec |
| deck.gl e PostGIS | Com o OpenStreetMap | Muitas trajetórias ou ruas reais |
| SBOM e assinatura de imagem | 1.0.0 | Primeira imagem publicada |

**Escala, operação e assistente**

| Item | Entra em | Condição |
|---|---|---|
| OpenTelemetry | 0.5.0 | Entra com a API. Antes disso, só logs estruturados |
| Go, Kafka e ffmpeg ou GStreamer | 2.0.0 | Um dos dois leitores de vídeo, escolhido na spec |
| Keycloak, OIDC e auditoria | 2.1.0 | |
| Qdrant | 2.2.0 | Benchmark contra o pgvector |
| Kubernetes, Helm, KEDA, Prometheus, Grafana e k6 | 2.3.0 | Em máquina local |
| Redis | 2.3.0 | Só se houver mais de uma cópia do núcleo e o PostgreSQL não bastar |
| LangGraph e Langfuse | 2.4.0 | |
| EKS, Karpenter, MSK, S3, ECR, Secrets Manager, CloudWatch, HLS e Argo CD | 2.5.0 | Custo estimado antes. Só durante a demonstração |

**Ficam fora**

| Item | Motivo |
|---|---|
| Ultralytics, YOLO-World e BoxMOT | Licença AGPL-3.0 ou GPL-3.0, pela ADR 0003 |
| VeRi-776 e CityFlow no treino, UFPR-ALPR e RodoSol-ALPR | Licença, pela ADR 0007. O VeRi-776 só pode entrar na avaliação |
| Inferência em Go ou C# | Só com benchmark que compense e ADR nova, pela ADR 0002 |
| SQL Server | Um banco basta, pela ADR 0010 |
| MediatR | Licença RPL-1.5 ou comercial. Se houver CQRS, ele é feito sem a biblioteca |
| Milvus | O Qdrant já é o candidato, e o pgvector é a comparação |
| Ambientes de homologação e produção permanentes | Nada fica ligado na nuvem |

## Revisões
| Data | Spec fechada | O que mudou na ordem | Motivo |
|---|---|---|---|
| 2026-12-31 | 0.2.0 | O núcleo saiu da 0.9.0 e 0.10.0 para a 0.3.0. O treino foi para a 0.4.0, a API e o painel para a 0.5.0, e o detector de peças para a 0.7.0. A placa foi para o fim, antes do MVP | Decisão do autor, pela ADR 0015. O núcleo só funcionaria inteiro na 0.10.0, e T-01, T-03 e T-04 reprovaram na 0.2.0 sem que o roadmap mudasse |
