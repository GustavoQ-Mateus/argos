# ADR 0004, detector e rastreador

Status: Aceita
Data: 2026-12-17

## Contexto
Toda busca começa por duas perguntas: onde há veículos em cada quadro, que é a detecção, e quais detecções são do mesmo veículo, que é o rastreamento. Um erro aqui passa para o resto. Se o rastreador parte uma passagem em duas, as características ficam divididas. Se ele troca dois veículos, mistura as características de ambos.

O que o Argos exige:
- pelo menos 80 quadros por segundo somando as 8 câmeras, na RTX 4060 de 8 GB, com todos os modelos ligados;
- câmeras fixas, a 10 quadros por segundo;
- carro, moto, caminhão, ônibus e van;
- licença permissiva para código e pesos, pela ADR 0003.

## Decisão
### Detector: RF-DETR
Entram em teste os tamanhos **Nano, Small e Medium**, todos Apache-2.0. A spec 0.2.0 mede os três nos vídeos do CARLA e fica com o menor que cumprir as metas de acerto e de vazão. O Medium é o ponto de partida.

Números publicados pelos autores, no conjunto COCO e numa GPU T4 com TensorRT:

| Tamanho | AP50:95 | Latência | Entrada |
|---|---|---|---|
| Nano | 48,4 | 2,3 ms | 384x384 |
| Small | 53,0 | 3,5 ms | 512x512 |
| Medium | 54,7 | 4,4 ms | 576x576 |

Na 0.2.0, o modelo é usado como foi publicado, sem treino. Ele reconhece carro, moto, ônibus e caminhão, mas **não tem a classe van**, porque ela não existe no COCO. O ajuste com dados do CARLA, na etapa 1, acrescenta a van.

### Rastreador: OC-SORT
Usado pela biblioteca `trackers`, Apache-2.0. Ele associa as detecções pela posição e pelo movimento, e foi feito para recuperar o rastro depois de uma oclusão, como um carro que passa atrás de um ônibus.

O ByteTrack, da mesma biblioteca, é a comparação. A spec 0.2.0 mede os dois com os mesmos vídeos e troca a escolha se o ByteTrack for melhor. Os resultados publicados não decidem isso, porque vêm de conjuntos com pessoas, e não com veículos.

### Como a escolha é medida
| Medida | O que mostra |
|---|---|
| AP50 por tipo de veículo e por tamanho na imagem | Se o detector acha os veículos, inclusive os distantes |
| HOTA | Qualidade do rastreamento, juntando detecção e associação |
| Passagens partidas ou misturadas | Passagens com mais de um rastro, e rastros com mais de um veículo |
| Quadros por segundo e memória de vídeo | Se cabe nas metas |

O gabarito do CARLA fornece a caixa e a identidade de cada veículo. As metas de acerto são fixadas na spec 0.2.0, antes da medição.

### Onde eles ficam
Cada um fica atrás de uma porta do contexto `vision`. A porta recebe quadro ou detecções e devolve tipos do domínio, nunca tipos da biblioteca.

## Alternativas descartadas
**Detectores**
- **YOLO11 e YOLO26, da Ultralytics.** São rápidos e populares, mas usam AGPL-3.0, fora da regra da ADR 0003.
- **D-FINE.** Também é Apache-2.0 e fica próximo do RF-DETR: 55,0 de AP no tamanho M, com 5,4 ms. É o substituto se o RF-DETR não cumprir as metas.
- **RF-DETR XLarge e 2XLarge.** Usam a licença PML 1.0 e têm latência bem maior.

**Rastreadores**
- **BoT-SORT.** O ganho principal vem de compensar o movimento da câmera, e as câmeras do Argos são fixas.
- **Rastreador que usa aparência em todo quadro.** Custa mais GPU. A aparência entra depois, para comparar passagens entre câmeras. Pode ser revisto se a medição mostrar muitas trocas entre veículos.
- **BoxMOT.** Reúne muitos rastreadores, mas usa AGPL-3.0.

## Riscos
- **Veículos distantes.** Um carro com 60 pixels de largura no vídeo em 1080p fica com cerca de 18 na entrada do Medium. A spec 0.2.0 define o tamanho mínimo que conta. Se for preciso ver mais longe, a primeira opção é recortar a área da rua antes de detectar.
- **Imagem simulada.** O modelo foi treinado com fotos reais e pode render menos no CARLA. A medição mostra se o ajuste com dados simulados precisa vir antes da etapa 1.
- **Carga no teto.** O detector encontra o veículo, mas não diz o que ele leva. Isso fica para a ADR 0005 e para a etapa 1.

## Consequências
- A 0.2.0 funciona sem treinar um detector.
- Trocar de detector ou de rastreador muda um adaptador e repete a mesma medição.
- A van só é reconhecida como tipo próprio a partir da etapa 1. Antes disso, pode aparecer como carro ou caminhão.

## Referências
- RF-DETR, repositório e resultados, https://github.com/roboflow/rf-detr
- RF-DETR, método da medição, https://rfdetr.roboflow.com/latest/learn/benchmarks/
- `trackers`, https://github.com/roboflow/trackers
- OC-SORT, https://arxiv.org/abs/2203.14360
- ByteTrack, https://arxiv.org/abs/2110.06864
- BoT-SORT, https://arxiv.org/abs/2206.14651
- HOTA, https://arxiv.org/abs/2009.07736
- D-FINE, https://github.com/Peterande/D-FINE
- COCO, https://cocodataset.org/
