# Roadmap

Status: Aprovada

Specs da 0.1.0 até a etapa 5. Cada spec só começa depois que a anterior foi entregue, e o escopo é fechado quando ela é escrita. Até o MVP, a ordem é firme. Depois dele, a ordem e os números são previsão.

A classificação segue a seção 2 do `AGENTS.md`: `Post` vira publicação, `Agrupa` vai junto com a próxima e `Interno` não vira publicação. Cada etapa termina num post principal, e uma spec intermediária também pode ser `Post` quando entrega algo que se explica sozinho.

## Até o MVP
| Spec | Nome | Entrega | Classificação |
|---|---|---|---|
| 0.1.0 | Alicerce | Projeto Python em `vision/`, ambiente com um comando, configuração validada, logs estruturados, lint, tipos e testes, teste de arquitetura, CI, registro de experimentos, manifesto de dados e arquivos de projeto aberto | Interno |
| 0.2.0 | Primeiro veículo encontrado | Teste do CARLA na AWS, um cenário com gabarito, detecção, rastreamento e busca por texto de um SUV com carga no teto, com o veículo destacado pelo player sobre o vídeo original, pela ADR 0012 | Post, idealização |

**Etapa 1, busca completa num vídeo**

| Spec | Nome | Entrega | Classificação |
|---|---|---|---|
| 0.3.0 | Detector próprio e de peças | Conjunto de treino do CARLA, RF-DETR ajustado com a classe van, detector de peças com rodas e carga no teto, comparação das versões com e sem caixa nas características, pela ADR 0014, modelos em ONNX com teste de equivalência e DVC. Antes de gerar o conjunto de treino, a carga é apoiada na lataria, com conferência pela imagem, e o recorte do veículo passa a incluir o espaço acima do teto | Post |
| 0.4.0 | Características de aparência | Marca, modelo, rodas, fumê, acessórios, adesivos e outras cargas, informados por campo ou por texto, com caixa própria em vidros, acessórios, adesivos e outras cargas | Post |
| 0.5.0 | Danos e peças | Danos, peças faltando ou de outra cor, lanterna queimada e estado geral, com caixa própria em cada dano e peça divergente e dados que passem na conferência da ADR 0007 | Agrupa |
| 0.6.0 | Leitura de placa | Placa como classe do detector de peças, treinada no CARLA, leitura completa e parcial, e placa somada às outras características | Post, etapa 1 |

**Etapa 2, o mesmo veículo em duas câmeras**

| Spec | Nome | Entrega | Classificação |
|---|---|---|---|
| 0.7.0 | Reconhecimento entre câmeras | Cenários com duas câmeras, assinatura de aparência treinada no CARLA e acerto medido pelo gabarito | Agrupa |
| 0.8.0 | Busca por foto | Consulta a partir de uma foto do veículo, junto com texto e características. O post mostra também o reconhecimento entre câmeras da 0.7.0 | Post, etapa 2 |

**Etapa 3, busca imediata no mapa**

| Spec | Nome | Entrega | Classificação |
|---|---|---|---|
| 0.9.0 | Núcleo | Aplicação em C# com denúncia, ocorrência, candidatos e confirmação, PostgreSQL, API e a visão como serviço gRPC | Interno |
| 0.10.0 | Caminho e previsão | Grafo de câmeras, tempo de deslocamento, trajetória, próxima câmera e aviso de clonagem | Agrupa |
| 0.11.0 | Painel | Denúncia, candidatos com a comparação, mapa da cidade simulada e previsão ao vivo | Agrupa |
| 1.0.0 | **MVP** | As 30 denúncias da avaliação, geradas, fixadas e medidas, com as metas da visão do produto e as referências simples | Post, etapa 3 |

## Depois do MVP
**Validação e etapa 4, vigilância contínua**

| Spec | Nome | Entrega | Classificação |
|---|---|---|---|
| 1.1.0 | Vídeo real | Teste combinado com o veículo do autor, filmado por câmera parada enquanto ele passa, borrão de placas e rostos na exportação e comparação com a simulação. Nunca câmera presa num veículo em movimento, pela ADR 0012 | Post |
| 2.0.0 | Câmeras ao vivo | Ingestão em Go, com conexão, reconexão e distribuição de quadros, e eventos no Kafka. É versão principal porque muda a forma de conversar com a visão | Agrupa |
| 2.1.0 | Acesso e auditoria | Login por OIDC com Keycloak, perfis, permissão em cada operação e trilha de auditoria | Interno |
| 2.2.0 | Lista de procurados | Vigilância contínua, alertas, acionamento simulado, revisão do prazo de 1 hora e escolha do banco vetorial | Agrupa |
| 2.3.0 | Escala | Kubernetes com KEDA, métricas em painéis, SLO do alerta e teste de carga com 100 câmeras simuladas | Post, etapa 4 |

**Etapa 5, assistente e nuvem**

| Spec | Nome | Entrega | Classificação |
|---|---|---|---|
| 2.4.0 | Assistente | Resumo da ocorrência e respostas só com base nos registros, com avaliação das respostas. Só leitura | Agrupa |
| 2.5.0 | Nuvem | Demonstração na AWS, criada e destruída por Terraform, com implantação por GitOps e runbook de incidente. O HLS leva só o vídeo original, e o painel desenha as detecções por cima, pela ADR 0012 | Post, etapa 5 |

**Ainda sem ordem**
- **Ruas reais do OpenStreetMap**, com PostGIS, no grafo e no mapa.
- **Utilitários e picapes**, com modelo 3D em CC0, CC-BY ou feito pelo autor.
- **Acompanhamento de deriva**, para ver se o acerto cai com noite, chuva ou câmera nova.

## Em qual spec cada característica entra
O contrato aceita todas desde a 0.2.0. Antes da spec indicada, a resposta é "não observado", com o motivo "ainda não suportada".

| Característica | Spec | Depende de |
|---|---|---|
| Tipo, carroceria e cor | 0.2.0 | Van como tipo próprio só na 0.3.0 |
| Carga no teto | 0.2.0 | Teste no CARLA. Se falhar, passa para a 0.4.0 |
| Marca e modelo | 0.4.0 | Só os modelos do catálogo do CARLA |
| Rodas e fumê | 0.4.0 | O CARLA não documenta a troca. Testado na 0.2.0 |
| Acessórios, adesivos e outras cargas | 0.4.0 | Objetos presos ao veículo e troca de textura |
| Danos e peças divergentes | 0.5.0 | Dataset com licença conferida ou alteração visual no CARLA |
| Lanterna queimada | 0.5.0 | O CARLA não documenta lanterna individual |
| Sujeira, desgaste e pintura desbotada | 0.5.0 | Troca de textura ou dataset conferido |
| Placa completa e parcial | 0.6.0 | Placa fictícia por veículo, testada na 0.2.0 |
| Aparência geral, por foto | 0.8.0 | Assinatura da 0.7.0 |

Característica que não puder ser simulada nem tiver dado com licença conferida **não é dada como suportada**. A spec registra o motivo, e este roadmap muda.

## Riscos que podem mudar a ordem
| Risco | Quando se descobre | O que muda |
|---|---|---|
| AWS não libera a cota de GPU | Antes da 0.2.0 | ADR nova com outro provedor |
| CARLA lento com 8 câmeras | Começo da 0.2.0 | Cenário menor ou gravação em partes |
| Carga no teto não é reconhecida | Começo da 0.2.0 | A 0.2.0 fica em tipo e cor |
| CARLA não troca placa, rodas ou vidros | Começo da 0.2.0 | Textura própria. Se não der, a característica sai do MVP, e a visão do produto é revista, porque a placa tem meta |
| Não há dataset de danos com licença clara | 0.5.0 | Só danos simulados, ou depois do MVP |
| Três modelos não cabem em 8 GB | 0.6.0 | Modelos menores, ONNX ou TensorRT |

## Cobertura prevista
Momento em que cada tecnologia deve entrar. É previsão, não compromisso: cada item só entra pela spec que precisar dele.

**Visão e dados**

| Item | Entra em | Condição |
|---|---|---|
| RF-DETR, OC-SORT e SigLIP 2 | 0.2.0 | ADRs 0004 e 0005 |
| CARLA, Terraform e EC2 com GPU | 0.2.0 | Cota liberada |
| MLflow | 0.1.0 | ADR 0009 |
| DVC, ajuste de modelo e ONNX Runtime em Python | 0.3.0 | ADRs 0006 e 0009 |
| Label Studio | 0.5.0 | Só se houver imagem para rotular à mão |
| OCR de placa | 0.6.0 | `fast-plate-ocr` |
| Reidentificação, com Rank-1 e mAP | 0.7.0 | Treino só com CARLA |
| TensorRT e quantização INT8 | Quando a vazão falhar | Medição e perda de acerto dentro do limite |
| Evidently | Depois do MVP | Spec de deriva |

**Núcleo, painel e contrato**

| Item | Entra em | Condição |
|---|---|---|
| Protocol Buffers e Buf | 0.2.0 | ADR 0006 |
| .NET 10, ASP.NET Core, DDD tático, EF Core, PostgreSQL e gRPC | 0.9.0 | ADRs 0001, 0006 e 0010 |
| xUnit, NSubstitute, Testcontainers, TDD no domínio e SonarCloud | 0.9.0 | Docker instalado |
| Polly | 0.9.0 | Chamada à visão com tempo limite e nova tentativa |
| CQRS | 0.9.0 | Só se leitura e escrita precisarem de modelos diferentes |
| Teste de mutação | 0.10.0 | Regra de trajetória e previsão |
| React, TanStack Query, MapLibre, SignalR, Vitest e Playwright | 0.11.0 | Confirmados na spec |
| deck.gl e PostGIS | Com o OpenStreetMap | Muitas trajetórias ou ruas reais |
| SBOM e assinatura de imagem | 1.0.0 | Primeira imagem publicada |

**Escala, operação e assistente**

| Item | Entra em | Condição |
|---|---|---|
| OpenTelemetry | 0.9.0 | Primeiro serviço. Antes disso, só logs estruturados |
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
