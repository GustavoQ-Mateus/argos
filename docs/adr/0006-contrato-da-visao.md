# ADR 0006, contrato da visão e formato de inferência

Status: Aceita
Data: 2026-12-17
Substituída em parte por: ADR 0011, no trecho sobre arquivo já borrado, e ADR 0015, no momento em que o núcleo entra

## Contexto
A visão é feita em Python e entrega resultados para partes em outras linguagens: o núcleo em C# na etapa 3 e os eventos do Kafka na etapa 4. O contrato existe desde a 0.2.0, quando só há a linha de comando, para essas partes entrarem sem reescrever a visão.

Ele precisa:
- aceitar todas as características da denúncia desde a primeira versão, mesmo as que a visão ainda não detecta;
- separar "divergiu" de "não observado";
- gerar tipos em Python, C# e Go;
- apontar mudança incompatível antes do merge.

Há uma segunda decisão, que anda junto: em qual formato os modelos são executados, já que a meta é processar 80 quadros por segundo numa GPU de 8 GB.

## Decisão
### 1. O contrato é escrito em Protocol Buffers
Os arquivos `.proto` ficam em `docs/contratos/vision/v1/` e são a única fonte do formato. Os tipos de cada linguagem são gerados a partir deles e ficam só na borda. A regra de negócio usa os próprios tipos.

| Momento | Como o contrato é usado |
|---|---|
| 0.2.0 | A linha de comando recebe a busca e grava o resultado em JSON, no formato definido pelo `.proto` |
| Etapa 3 | A visão vira um serviço gRPC, e o núcleo é o cliente |
| Etapa 4 | As mesmas mensagens viram eventos no Kafka, conforme a ADR dessa etapa |

A API entre o núcleo e o painel é HTTP, descrita em OpenAPI, e entra na etapa 3.

### 2. O que o contrato leva
| Mensagem | Conteúdo |
|---|---|
| `VehicleDescription` | Todas as características previstas na visão do produto, todas opcionais |
| `SearchQuery` | Descrição ou texto, câmeras e intervalo de horário. A foto entra na etapa 2 |
| `Passage` | Câmera, início, fim e características observadas |
| `Candidate` | Passagem, posição no resultado, confiança e comparações |
| `Comparison` | Característica, resultado e confiança |

Regras do formato:
- A comparação tem três resultados: `matched`, `mismatched` e `not_observed`.
- `not_observed` sempre traz o motivo: imagem pequena, parte fora da vista, confiança baixa ou **característica ainda não suportada**. Assim, uma denúncia completa é aceita desde a 0.2.0 e a resposta diz o que ainda não é verificado.
- Parte do texto que o vocabulário não reconhece volta numa lista própria.
- Todo horário é o instante do cenário.
- O resultado leva a versão do contrato e a dos modelos que o produziram.
- O gabarito nunca aparece no contrato.
- Vídeo não vai dentro das mensagens. Na 0.2.0, o resultado aponta para o arquivo já borrado. A spec da etapa 3 define como o trecho chega ao núcleo.

### 3. Versão e compatibilidade
- A versão principal fica no nome do pacote, como `argos.vision.v1`.
- Campo novo é mudança compatível. Remover, renomear ou mudar o tipo de um campo exige `v2`.
- A ferramenta Buf confere o estilo e a compatibilidade no CI, a partir da 0.2.0.

### 4. Os modelos começam em PyTorch e passam para ONNX
| Momento | Formato | Motivo |
|---|---|---|
| 0.2.0 | PyTorch, com a precisão escolhida por modelo depois de medir o acerto | É como o RF-DETR e o SigLIP 2 são publicados. O SigLIP 2 pode perder qualidade em meia precisão, conforme o artigo do RF-DETR. Serve de referência de acerto e de velocidade |
| A partir da etapa 1 | ONNX, executado pelo ONNX Runtime na GPU | É o formato dos modelos próprios que o projeto publica, e funciona em Python, C# e Go |
| Só se a meta de vazão falhar | TensorRT | Pode ser mais rápido, mas o arquivo depende da GPU e da versão instalada |

O `fast-plate-ocr`, que lê as placas, já usa ONNX Runtime.

Um modelo só muda de formato depois de passar por um teste de equivalência nos mesmos vídeos. A perda máxima de acerto é fixada na spec que faz a troca, e o ganho de velocidade e de memória é registrado nela.

Todo arquivo de modelo tem o hash conferido antes de ser carregado. Para os pesos em PyTorch, o formato preferido é o `safetensors`, porque o formato comum pode executar código ao abrir.

## Alternativas descartadas
**Contrato**
- **JSON Schema com HTTP e OpenAPI.** É mais fácil de ler e testar à mão, e serviria ao MVP. Foi descartado porque a etapa 4 pede um formato compacto para muitos eventos, e trocar de contrato no meio do projeto custaria mais. O JSON gerado a partir do `.proto` mantém a leitura fácil na 0.2.0.
- **Tipos escritos à mão em cada linguagem.** Acabam divergindo.
- **gRPC já na 0.2.0.** Não há outro serviço para chamar a visão.

**Inferência**
- **ONNX desde a 0.2.0.** Obrigaria a converter e validar dois modelos antes de saber se a busca funciona.
- **Ficar só em PyTorch.** Funciona, mas prende quem usar os modelos publicados ao Python e a uma instalação maior.
- **TensorRT desde o início.** Otimizaria antes de medir.

## Riscos
- **SigLIP 2 em ONNX.** A conversão ainda não foi testada. Se falhar, ele continua em PyTorch, e só os modelos próprios saem em ONNX.
- **Placa no contrato.** É dado pessoal. O modelo de ameaças define onde ela pode ser gravada, e ela nunca vai para o log.
- **Versões de CUDA.** PyTorch e ONNX Runtime precisam de versões compatíveis no mesmo ambiente. A spec 0.1.0 não instala os dois, e a spec que juntar os dois fixa as versões.

## Consequências
- O núcleo em C# e a ingestão em Go podem ser escritos e testados só com o contrato e um falso controlado.
- O contrato aceita mais do que a visão sabe verificar, e o painel precisa mostrar isso com clareza.
- O CI passa a gerar os tipos e falha se o código gerado estiver desatualizado.

## Referências
- Protocol Buffers em JSON, https://protobuf.dev/programming-guides/json/
- Boas práticas de Protocol Buffers, https://protobuf.dev/best-practices/dos-donts/
- Buf, mudança incompatível, https://buf.build/docs/breaking/
- gRPC, conceitos, https://grpc.io/docs/what-is-grpc/core-concepts/
- gRPC no ASP.NET Core, https://learn.microsoft.com/en-us/aspnet/core/grpc/
- OpenAPI, https://github.com/OAI/OpenAPI-Specification
- ONNX, https://github.com/onnx/onnx
- RF-DETR, artigo com o resultado do SigLIP 2 em meia precisão, https://arxiv.org/abs/2511.09554
- RF-DETR em ONNX, https://rfdetr.roboflow.com/latest/exports/onnx/
- ONNX Runtime em GPU, https://onnxruntime.ai/docs/execution-providers/CUDA-ExecutionProvider.html
- TensorRT, https://docs.nvidia.com/tensorrt/
- Segurança ao carregar pesos no PyTorch, https://docs.pytorch.org/docs/stable/generated/torch.load.html
- `safetensors`, https://github.com/huggingface/safetensors
