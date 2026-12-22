# ADR 0007, dados, datasets e pesos publicados

Status: Aceita
Data: 2026-12-17
Substituída em parte por: ADR 0011, no cuidado com as placas dos cenários e no borrão dos trechos do CARLA

## Contexto
O Argos treina modelos próprios a partir da etapa 1 e publica os pesos. Para isso, cada imagem usada precisa permitir treino e publicação. Os datasets mais usados nessa área têm imagens de rua reais, com licença restrita a pesquisa ou a uso não comercial, e quase nunca dizem se os pesos treinados com eles podem ser publicados.

O projeto também precisa de gabarito exato, que o CARLA fornece, e não pode usar dado real de pessoa em teste.

## Decisão
### 1. O treino usa imagens do CARLA
Os pesos publicados são treinados com imagens geradas pelo projeto no CARLA 1.0. Imagem real entra no treino só nos casos da tabela, depois de conferida.

| Fonte | Uso | Condição |
|---|---|---|
| CARLA 1.0 | Treino, validação e avaliação | Conteúdo em CC-BY, com crédito. Ver os termos do Unreal na seção 3 |
| Roboflow Universe | Treino de danos, peças, rodas e acessórios, na etapa 1 | Só dataset com licença compatível, autor identificado e origem das imagens conferida. O site tem cópias com a licença trocada |
| VeRi-776 | Só avaliação com imagem real, opcional, na etapa 2 | Os autores liberam para uso não comercial, a pedido. Não entra no treino, e nenhuma imagem é publicada |
| CARLA ReID, da Sekilab | Treino, opcional, na etapa 2 | O repositório é Apache-2.0, mas as imagens são baixadas de outro endereço, sem licença própria declarada. Só entra se os autores confirmarem |
| Vídeo do autor | Só validação complementar | Nunca entra no treino e fica fora do repositório |

**CityFlow, UFPR-ALPR e RodoSol-ALPR ficam fora**, tanto do treino quanto da avaliação.

Se as imagens de danos do Roboflow Universe não passarem na conferência, a característica fica para depois. O projeto não usa imagem de origem duvidosa para cumprir prazo.

### 2. Os modelos de partida têm origem declarada
Treinar com dados do CARLA não significa que o modelo só viu o CARLA. O ponto de partida já foi treinado por terceiros com outras imagens:

| Modelo | Uso | O que se sabe do treino original |
|---|---|---|
| RF-DETR | Detector, ajustado na etapa 1 | COCO, Objects365 e a base DINOv2 |
| SigLIP 2 | Busca por texto, sem ajuste na 0.2.0 | WebLI, conjunto do Google que não é público |
| `fast-plate-ocr` | Leitura de placa, sem ajuste | Cerca de 600 mil placas, com imagens que não são públicas |

A licença desses pesos permite o uso, mas o Argos não consegue conferir cada imagem de origem. A ficha de cada modelo diz isso.

### 3. Termos do Unreal Engine
O CARLA 1.0 roda sobre o Unreal Engine 5, e o autor leu a atualização 22 do contrato da Epic. O resumo abaixo é a leitura do projeto, não um parecer jurídico.

| O que o contrato diz | Efeito no Argos |
|---|---|
| A lista de restrições gerais, seção 6(e), não traz limite ao uso para treinar IA. Essa atualização, de 30 de outubro de 2026, retirou o que existia sobre IA generativa | As imagens geradas podem ser usadas no treino |
| Vídeos e imagens renderizados podem ser distribuídos sem royalties, seção 4(a) | Trechos podem ser publicados |
| O motor não pode ser combinado com conteúdo em GPL ou CC-BY-SA, entre outras licenças, seção 6(c) | Modelo 3D acrescentado ao CARLA não pode usar essas licenças |
| Produto com créditos leva o aviso do Unreal Engine, seção 7(a) | O aviso entra no README e nos créditos dos vídeos |
| Conteúdo da loja Fab segue outro contrato, seção 1 | Item marcado como "NoAI" não é usado nos cenários |

A versão atual é a 23, de 10 de dezembro de 2026, lida por inteiro em 22 de dezembro de 2026. Ela reorganizou o contrato, e as seções da tabela, que são as da 22, mudaram de número: as restrições gerais ficam na seção 6, sem limite ao uso para treinar IA, o vídeo renderizado sem royalties fica na 17(a) e o aviso nos créditos fica na 9(a), com o mesmo texto da 7(a). Pela seção 8(a) da 23, cada versão do motor segue o contrato que a Epic forneceu com ela. O projeto usa o pacote oficial do CARLA, sem modificar nem redistribuir o motor.

**Antes do primeiro treino, na etapa 1**, o autor confere as restrições gerais da versão em vigor, e a lista de conteúdo do CARLA usado nos cenários é conferida contra itens de terceiros. O resultado fica na spec.

### 4. Separação entre treino e avaliação
- A separação é por cenário inteiro, nunca por quadro, porque quadros vizinhos são quase iguais.
- Treino, validação e avaliação usam sementes, rotas e posições de câmera diferentes. Se o catálogo permitir, a avaliação usa uma cidade que não aparece no treino.
- Limites e pesos da busca são ajustados na validação, nunca na avaliação.
- O conjunto de avaliação tem 30 denúncias e é fixado antes da primeira medição do MVP.

O catálogo tem poucos modelos, com 13 carros. Por isso, **os mesmos modelos aparecem no treino e na avaliação**. O resultado mostra se o sistema reconhece veículos em cenas novas, e não modelos que nunca viu.

### 5. Guarda dos dados
- Dados e pesos ficam fora do git. O repositório guarda a definição dos cenários e um manifesto com hash, origem e licença de cada arquivo.
- Gerar de novo o mesmo cenário pode não produzir vídeo idêntico. Os vídeos da avaliação têm uma segunda cópia fora da máquina, em local definido na spec.
- Placas dos cenários são fictícias, mas uma combinação sorteada pode existir de verdade. Elas recebem o mesmo cuidado de uma placa real.

### 6. O que é publicado
| Item | Publica? | Onde |
|---|---|---|
| Código de geração, treino e avaliação | Sim | Repositório |
| Definição dos cenários e manifestos | Sim | Repositório |
| Pesos treinados pelo projeto | Sim, com ficha e licença, conforme a ADR 0003 | Hugging Face Hub |
| Trechos de vídeo do CARLA | Sim, com placas e rostos borrados | README e posts |
| Conjunto completo de vídeos | Não no MVP, pelo tamanho de até 60 GB | |
| Imagens de datasets de terceiros | Não | |

A ficha de cada modelo traz dados de treino, modelo de partida, métricas, limitações e licença. Cada publicação de pesos passa pela aprovação do autor.

## Limitação principal
Treinar e medir em simulação **não prova que o sistema funcionaria numa rua de verdade**. Luz, sujeira, câmera ruim e variedade de veículos são diferentes. O README diz isso junto de qualquer número, e o vídeo real do autor mostra a diferença sem entrar nas metas.

## Alternativas descartadas
- **Treinar com VeRi-776 e CityFlow.** Provavelmente daria um modelo melhor em imagem real, mas os termos não deixam claro se os pesos podem ser publicados.
- **Publicar só o código de treino.** Evitaria a dúvida da licença, mas quem clonasse o projeto não conseguiria usá-lo sem treinar.
- **Coletar vídeos de câmeras da internet.** Traria placas e pessoas reais sem autorização.

## Consequências
- Os pesos publicados têm licença clara, e o acerto em imagem real tende a ser menor.
- Característica que o CARLA não mostra, como ferrugem, depende de imagem de terceiros aprovada ou de alteração visual dos veículos simulados.
- A geração de cenários vira parte central do projeto, com custo na AWS, conforme a ADR 0008.

## Referências
- CARLA, licenças, https://github.com/carla-simulator/carla
- Epic Games, registro de mudanças do contrato, https://www.unrealengine.com/en-US/eula-change-log/unreal
- Epic Games, contrato do Unreal Engine, https://www.unrealengine.com/en-US/eula/unreal
- Epic Games, anúncio sobre treino de IA, https://www.unrealengine.com/ue-devs-can-now-choose-to-train-ai-models-on-their-projects
- Game Developer, notícia da mudança, https://www.gamedeveloper.com/programming/epic-is-updating-the-eula-to-allow-ai-training-on-outputs-from-unreal-engine-and-metahuman
- RF-DETR, artigo, https://arxiv.org/abs/2511.09554
- SigLIP 2, artigo, https://arxiv.org/abs/2502.14786
- `fast-plate-ocr`, https://github.com/ankandrew/fast-plate-ocr
- VeRi-776, https://vehiclereid.github.io/VeRi/
- CARLA ReID, da Sekilab, https://github.com/sekilab/VehicleReIdentificationDataset
- Roboflow Universe, https://universe.roboflow.com/
- Fichas de modelo, https://arxiv.org/abs/1810.03993
