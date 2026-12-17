# Requisitos não funcionais

Status: Aprovada

Cada número aqui é uma meta ainda não medida. Ele só vira afirmação no README depois de medido no teste ou no benchmark indicado. Meta que a medição mostrar irreal é revista em versão nova da spec, antes da avaliação e com o motivo registrado. As metas de acerto do MVP estão na [visão do produto](../produto/visao.md).

## Máquina de referência
As metas de desempenho do MVP valem para esta máquina, com o produto inteiro rodando nela: GPU RTX 4060 de notebook com 8 GB, processador i9-14900HX e 32 GB de memória.

Ela roda o produto, mas não gera vídeo. O CARLA 1.0 recomenda 16 GB de memória de vídeo, e por isso a geração usa a AWS.

## Tamanho do cenário
| Item | Valor no MVP |
|---|---|
| Câmeras simultâneas | 8 |
| Vídeo de cada câmera | 1920x1080, a 10 quadros por segundo |
| Duração | Até 5 minutos |
| Veículos | 30 |
| Espaço em disco | Até 2 GB por cenário e 60 GB nos 30 cenários |

A 50 km/h, um veículo anda cerca de 1,4 metro entre dois quadros, distância menor que o comprimento de um carro. A spec 0.2.0 confirma se 10 quadros por segundo bastam para o rastreamento.

## Desempenho do MVP
| Requisito | Meta | Como verificar |
|---|---|---|
| Vazão da visão | Pelo menos 80 quadros por segundo somando as 8 câmeras, ou seja, tempo real, com detecção, rastreamento, características e leitura de placa ligados | Benchmark com um cenário completo |
| Memória de vídeo | Pico de até 7 GB com todos os modelos carregados | Medição no mesmo benchmark |
| Passagem até a previsão | Até 5 segundos no p95, do último quadro da passagem até a previsão aparecer no painel | Teste ponta a ponta |
| Passagem até o aviso de clonagem | Até 5 segundos no p95 | Teste ponta a ponta |
| Busca por características ou texto | Até 2 segundos no p95, sobre passagens já processadas | Benchmark da busca |
| Busca por foto | Até 3 segundos no p95, sobre passagens já processadas | Benchmark da busca |
| Leitura na API do núcleo | Até 300 ms no p95 | Teste de carga |
| Avaliação completa | Até 3 horas a partir dos vídeos e até 10 minutos a partir das passagens já processadas | Tempo registrado na execução |

Como ponto de partida, os autores do RF-DETR informam 4,4 ms por imagem no tamanho Medium, numa GPU T4 com TensorRT. Esse número é só da detecção, em outra GPU, e não vale como medição do Argos.

### Como a previsão a tempo é medida
A previsão está a tempo quando sai antes de o veículo entrar na câmera prevista, no relógio do cenário. Na avaliação, ela sai no fim da passagem mais um atraso fixo de 5 segundos, igual à meta da tabela. Na primeira previsão somam-se 10 segundos, que representam a decisão do operador.

O atraso é fixo para a avaliação dar sempre o mesmo resultado. Ele só vale se o teste ponta a ponta mostrar que o tempo real fica dentro da meta. Se não ficar, a avaliação usa o p95 medido.

## Reprodutibilidade
| Requisito | Meta | Como verificar |
|---|---|---|
| Mesmo cenário avaliado de novo | Mesma ordem de candidatos, mesmas trajetórias, mesmas previsões e mesmas métricas, na máquina de referência | Teste que roda duas vezes e compara |
| Registro de cada execução | 100% das execuções de geração, treino e avaliação com semente, commit, hash dos dados, versão dos modelos e parâmetros | Teste que falha sem esses campos |
| Conjunto de avaliação fora do treino | Nenhum cenário em comum | Teste que compara os manifestos |
| Quadros futuros | Nenhum resultado usa quadro posterior ao relógio do cenário | Teste que corta o vídeo no instante e compara |
| Ambiente de desenvolvimento | Sobe com um comando, com versões fixadas | Comando do README, rodado no CI |

## Geração de vídeo e custo
| Requisito | Meta | Como verificar |
|---|---|---|
| Velocidade da geração | Até 5 vezes a duração do cenário, com as 8 câmeras | Medição no começo da spec 0.2.0 |
| Custo dos 30 cenários | Até US$ 15 | Estimativa antes do `apply` e custo real depois, na spec |
| Gasto mensal na AWS | Alerta em US$ 20 | Alerta de orçamento no Terraform |
| Queda ou fim da sessão na nuvem | Perde no máximo um cenário na geração e 15 minutos no treino | Teste de retomada descrito no runbook |
| Nada ligado depois do uso | Nenhum recurso do projeto ativo após o `destroy` | Comando de verificação no runbook |

Os 30 cenários somam 2 horas e meia de simulação. Com a geração 5 vezes mais lenta, são 12 horas e meia de máquina, cerca de US$ 12 pelo preço sob demanda de US$ 0,98 por hora da g6.2xlarge, mais o disco. Se a geração for mais lenta que isso, o custo passa da meta, e o tamanho do cenário é revisto antes de fixar o conjunto de avaliação.

## Segurança e privacidade
| Requisito | Meta | Como verificar |
|---|---|---|
| Segredo no repositório | Nenhum | gitleaks no CI |
| Credencial da AWS | Nenhuma chave de longa duração no repositório nem no CI | Revisão do Terraform e do CI |
| Vídeo, dataset e modelo no git | Nenhum | Teste que falha se houver arquivo rastreado nessas pastas |
| Placa em log | Nenhuma | Teste que procura a placa do cenário nos logs |
| Placas e rostos em vídeo real publicado | Todos cobertos | Conferência quadro a quadro antes de publicar |
| Placas em vídeo simulado publicado | Todas claramente fictícias | Conferência das placas dos veículos do cenário |
| Acesso ao MVP | Só pela própria máquina, porque o login entra na etapa 4 | Teste que confere o endereço em que os serviços escutam |

O modelo de ameaças define a retenção e o descarte dos dados.

## Painel
| Requisito | Meta | Como verificar |
|---|---|---|
| Acessibilidade | WCAG 2.2 AA | Auditoria automática e revisão manual |
| Confiança e comparação | Sempre em texto, nunca só por cor | Revisão da tela |
| Idiomas | Português do Brasil e inglês, por arquivo de tradução | Teste que falha com texto solto no componente |
| Temas | Claro e escuro | Conferência no navegador |

## Etapa 4, metas provisórias
Elas orientam a arquitetura, não contam para o MVP e são revistas na spec da etapa 4.

| Requisito | Meta | Como verificar |
|---|---|---|
| Câmeras simuladas na ingestão | 100 ao mesmo tempo, a 10 quadros por segundo, com até 1% dos quadros perdidos | Teste de carga |
| Passagem até o alerta | Até 10 segundos no p95 | Teste ponta a ponta |
| Volta de uma câmera que caiu | Até 30 segundos depois de ela responder de novo | Teste que derruba a câmera |
| Crescimento da visão | Dobrar as cópias aumenta a vazão em pelo menos 1,7 vez | Teste de carga |

As 100 câmeras valem para a ingestão. Quantas a visão processa ao mesmo tempo depende das GPUs disponíveis e sai da medição. O SLO do alerta, com monitoramento, entra nessa etapa, porque o MVP é uma demonstração local.
