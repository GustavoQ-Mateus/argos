# Glossário do domínio

Status: Aprovada

Nomes de classes, módulos, tabelas, eventos e rotas vêm da coluna **No código**. Termo novo entra aqui antes de entrar no código. Os contextos seguem a ADR 0001.

## Pares que se confundem
| Use | Para | Não confunda com |
|---|---|---|
| Denúncia | O que o proprietário informou | Ocorrência, o trabalho de busca que a denúncia abre |
| Rastro | O veículo seguido quadro a quadro dentro de uma câmera | Trajetória, o caminho entre câmeras |
| Passagem | Uma travessia de um veículo por uma câmera | Candidato, uma passagem que talvez seja do procurado |
| Confiança | O quanto o sistema acredita num resultado | Acerto, que só existe quando medido contra o gabarito |
| Não observada | A câmera não permitiu ver a característica | Divergente, a câmera viu e é diferente |
| Alerta | Veículo da lista de procurados visto por uma câmera | Aviso de clonagem, placa igual em aparência diferente |

## Denúncia e ocorrência, contexto `incidents`
| Termo | No código | Definição |
|---|---|---|
| Denúncia | `Report` | Local, horário e características informados pelo proprietário. Exige pelo menos uma característica e não muda depois de registrada |
| Ocorrência | `Incident` | Busca aberta a partir de uma denúncia, com estado, candidatos e confirmação. Guarda só o identificador da trajetória, que é de `routing` |
| Proprietário | `owner` | Pessoa fictícia que faz a denúncia. O sistema não guarda dado de identificação dela |
| Operador | `Operator` | Pessoa fictícia que acompanha a ocorrência e confirma ou descarta o que o sistema sugere |
| Veículo procurado | `WantedVehicle` | Veículo descrito pela denúncia |
| Busca imediata | `immediate_search` | Procura logo depois do roubo, nas câmeras próximas do local e do horário da denúncia |
| Confirmação | `Confirmation` | Decisão do operador de que um candidato é o veículo procurado |
| Descarte | `Dismissal` | Decisão do operador de que um candidato ou alerta não é o veículo procurado |

## Características do veículo, contexto `vehicles`
| Termo | No código | Definição |
|---|---|---|
| Característica | `VehicleFeature` | Algo visível que ajuda a distinguir um veículo. Nenhuma é obrigatória e nenhuma decide sozinha |
| Descrição do veículo | `VehicleDescription` | Conjunto de características, informado na denúncia ou observado por uma câmera |
| Tipo | `VehicleType` | Carro, moto, caminhão, ônibus, van ou utilitário |
| Utilitário | `utility` | Picape ou veículo leve de carga. SUV conta como carro |
| Carroceria | `body_style` | Formato do carro, como SUV, hatch ou sedã. Só vale para o tipo carro |
| Marca, modelo e cor | `make`, `model`, `color` | Fabricante, nome do modelo e cor predominante |
| Dano | `Damage` | Alteração na forma ou na superfície, como risco, amassado, ferrugem ou vidro trincado, com a posição no veículo |
| Defeito | `Defect` | Algo que não funciona, como uma lanterna queimada |
| Peça divergente | `PartAnomaly` | Peça faltando ou de cor diferente do resto |
| Posição no veículo | `VehicleRegion` | Parte em que a característica está, como traseira direita ou teto |
| Roda | `wheels` | Cor e aspecto das rodas |
| Fumê | `window_tint` | Escurecimento dos vidros |
| Acessório | `Accessory` | Item instalado, como rack, bagageiro, antena ou engate |
| Adesivo | `Sticker` | Imagem ou texto colado no veículo |
| Carga | `Cargo` | O que o veículo leva à vista, como uma caixa no teto |
| Estado geral | `condition` | Sujeira, desgaste e pintura desbotada |

## Placa, contexto `vehicles`
| Termo | No código | Definição |
|---|---|---|
| Placa | `LicensePlate` | Identificação do veículo, tratada como dado pessoal. É a pista mais forte, mas não decide sozinha |
| Placa parcial | `PartialPlate` | Placa com caracteres desconhecidos, na denúncia ou na leitura |
| Leitura de placa | `PlateReading` | Texto lido de uma passagem, com a confiança de cada caractere |
| Placa legível | `legible_plate` | Placa que atende ao tamanho mínimo e ao ângulo máximo definidos na spec da placa |
| Placa fictícia | `fictitious_plate` | Placa dos cenários simulados, feita para não ser confundida com uma real |
| Placa trocada | `swapped_plate` | O veículo é o procurado, mas usa outra placa |
| Clonagem | `cloned_plate` | Outro veículo usa a placa do procurado |
| Aviso de clonagem | `CloningWarning` | Aviso de que a placa bate e a aparência diverge muito. É suspeita, não conclusão |

## Visão, contexto `vision`
| Termo | No código | Definição |
|---|---|---|
| Quadro | `Frame` | Uma imagem do vídeo, com a câmera e o instante |
| Detecção | `Detection` | Um veículo localizado num quadro, com a caixa, o tipo e a confiança |
| Rastro | `Track` | Detecções do mesmo veículo ligadas ao longo dos quadros de uma câmera |
| Característica observada | `ObservedFeature` | Característica extraída de um rastro, com a confiança, ou marcada como não observada |
| Região da característica | `FeatureRegion` | Lugar de uma característica na imagem, com o instante, a caixa, a confiança e a peça. É opcional. Não confunda com a posição no veículo, `VehicleRegion`, que diz a parte, como o teto |
| Assinatura de aparência | `AppearanceSignature` | Vetor numérico que resume a aparência do veículo e permite comparar passagens e fotos |
| Reidentificação | `reidentification` | Reconhecer o mesmo veículo em câmeras diferentes pela aparência |
| Borrão | `redaction` | Cobrir placas e rostos de um vídeo real na exportação para publicação. Não se aplica ao painel nem aos vídeos do CARLA |

## Busca e comparação, contexto `matching`
| Termo | No código | Definição |
|---|---|---|
| Consulta | `SearchQuery` | O que se procura, por características, texto ou foto |
| Foto de referência | `ReferencePhoto` | Imagem do veículo procurado usada na consulta |
| Candidato | `Candidate` | Passagem que pode ser do veículo procurado, com a posição no resultado e a comparação |
| Comparação | `Comparison` | Resultado de cada característica informada contra a observada, uma a uma |
| Bateu | `matched` | A característica foi vista e é compatível com a informada |
| Divergiu | `mismatched` | A característica foi vista e é diferente da informada |
| Não observada | `not_observed` | A característica não pôde ser vista. Não conta contra o candidato |
| Confiança | `confidence` | Número de 0 a 1 que diz o quanto o sistema acredita num resultado. Não é chance de acerto, a menos que tenha sido calibrado e medido |

## Câmeras e caminho, contexto `routing`
| Termo | No código | Definição |
|---|---|---|
| Câmera | `Camera` | Ponto de observação com posição, direção e área visível. No MVP é simulada |
| Câmeras próximas | `nearby_cameras` | Câmeras que o veículo poderia alcançar a partir do local e do horário da denúncia |
| Mapa das câmeras | `camera_network` | Posição de cada câmera, as saídas dela e a distância pela rua de cada saída até as outras câmeras. São dados do mapa, e não das rotas de um cenário |
| Saída da câmera | `CameraExit` | Região do quadro por onde um veículo deixa a câmera, ligada às câmeras alcançáveis por ela |
| Grafo de câmeras | `CameraGraph` | Câmeras ligadas pelas ruas, com o tempo de deslocamento entre elas |
| Tempo de deslocamento | `TravelTime` | Intervalo plausível para ir de uma câmera a outra, com mínimo e máximo |
| Passagem | `Passage` | Um veículo atravessando a área de uma câmera, com início, fim e rastro |
| Passagem sugerida | `SuggestedPassage` | Passagem que entra sozinha na trajetória depois da confirmação, com a confiança. O operador pode removê-la |
| Trajetória | `Trajectory` | Sequência de passagens atribuídas ao veículo procurado, em ordem de horário |
| Câmera prevista | `PredictedCamera` | Câmera em que o veículo deve aparecer em seguida, com a confiança e a janela de chegada |
| Janela de chegada | `ArrivalWindow` | Intervalo de horário em que o veículo deve chegar à câmera prevista |

## Vigilância contínua, contexto `surveillance`, etapa 4
| Termo | No código | Definição |
|---|---|---|
| Vigilância contínua | `continuous_surveillance` | Comparação de toda passagem com a lista de procurados |
| Lista de procurados | `WantedList` | Veículos procurados que a vigilância acompanha |
| Alerta | `Alert` | Aviso ao operador de que uma passagem bate com um veículo da lista |
| Acionamento simulado | `SimulatedDispatch` | Aviso fictício ao departamento, mostrado só na tela e só depois da confirmação do operador |
| Veículo não procurado | `unlisted_vehicle` | Veículo que passou por uma câmera e não está na lista. Os dados dele têm a menor retenção possível |
| Retenção | `retention_period` | Tempo máximo que um dado fica guardado antes do descarte |

## Simulação e avaliação, contexto `evaluation`
| Termo | No código | Definição |
|---|---|---|
| Cenário | `Scenario` | Simulação com cidade, câmeras, veículos, rotas, clima e semente definidos |
| Gabarito | `GroundTruth` | O que aconteceu de verdade no cenário, dado pelo simulador |
| Semente | `seed` | Número que faz o mesmo cenário ou treino se repetir |
| Conjunto de avaliação | `EvaluationSet` | Denúncias fixadas antes da medição, que nunca entram no treino |
| Parecido | `Lookalike` | Veículo do mesmo modelo e cor do procurado, separado dele por pelo menos uma característica visível |
| Idêntico | `IdenticalVehicle` | Veículo sem nenhuma diferença visível em relação ao procurado. Medido à parte, sem meta |
| Referência simples | `Baseline` | Versão básica que o sistema precisa superar, como usar só tipo e cor |
| Operador simulado | `SimulatedOperator` | Gabarito no papel do operador, que confirma o procurado só se ele estiver entre os cinco primeiros |
| Acerto | `accuracy` | Resultado medido contra o gabarito, com a métrica definida na visão ou na spec |
