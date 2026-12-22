# Pré-registro da validação, spec 0.2.0

Escrito antes de qualquer medição nos cenários de validação. A versão legível por máquina está em `vision/validation-plan.json`. Mudar uma regra ou uma grade depois exige a aprovação do autor.

`argos validate-models` é uma ferramenta de validação do projeto. Não é uma função do produto.

## Dados
- Só `val01` a `val08` de `data/carla-probe/session-20261221T235820Z/results/scenarios/`.
- Nenhum arquivo de `eval01` a `eval20` e do `showcase01` é aberto, lido ou processado. A ferramenta decide pelo campo `usage` do manifesto e pelo nome do cenário, antes de abrir qualquer arquivo, e recusa `evaluation` e `showcase`.
- Os vídeos antigos de depuração da sessão `20261221T222441Z` não servem de base para nenhuma escolha.
- A amostra é de 8 cenários. A grade dos limites é grossa de propósito. O relatório diz as duas coisas.

## Quais veículos contam
- Largura da caixa de pelo menos 64 pixels, em pixels do vídeo original, e `visible_share` de pelo menos 0,5.
- Os demais ficam como ignorados: nunca viram falso positivo e saem à parte no relatório.

## Métricas
- **Detecção:** AP50, com IoU 0,5 e 101 pontos de revocação, como no COCO. Car, motorcycle, bus e truck do RF-DETR viram uma classe "veículo". O AP usa as detecções de confiança 0,05 ou mais, porque o AP precisa da curva inteira. O pipeline e o rastreamento usam o limiar de 0,5, o padrão da biblioteca. O passo 8 usa as mesmas duas regras.
- **Rastreamento:** HOTA pela definição do TrackEval, com alfa de 0,05 a 0,95 de 0,05 em 0,05, mais trocas de identidade e fragmentação. Os parâmetros dos rastreadores ficam nos padrões das bibliotecas, sem ajuste.
- **Passagens:** cada caixa da passagem vai para a melhor caixa do gabarito que conta, no mesmo quadro, com IoU de pelo menos 0,5. A identidade principal é a que mais recebe caixas.
  - Misturada: a identidade principal tem menos de 0,8 das caixas casadas.
  - Partida: a identidade principal tem outra passagem.
  - A taxa é de passagens partidas ou misturadas sobre passagens com identidade principal. As sem identidade principal saem à parte.
- **Características:** acerto quando observada e taxa de não observada, para tipo, carroceria só em carro, cor e carga com e sem carga, em média das duas. À parte: carga em carro de passeio contra veículo grande, van, dia contra noite e clima.

## Como cada escolha é feita
Ordem fixa: tamanho e precisão do RF-DETR, rastreador, limites de formação, limites de recorte, frases do SigLIP, limites de confiança e, por fim, velocidade e memória.

| Escolha | Regra |
|---|---|
| Eliminatória | Pelo menos 10 quadros por segundo no fluxo completo e pico de até 7 GB de memória de vídeo na RTX 4060. Quem não passa sai |
| Tamanho do RF-DETR | Maior AP50, depois HOTA. Diferença menor que 0,01 é empate, e vence o mais rápido, depois o de menor memória |
| Precisão, RF-DETR e SigLIP 2 | fp16 só se o AP50 perder no máximo 0,005 e o acerto de cada característica não ficar abaixo do fp32. Senão fp32 |
| Rastreador | Maior HOTA. Diferença menor que 0,01 é empate, e vence quem tem menos passagens partidas ou misturadas, depois menos trocas de identidade |
| Formação: `track_close_delay_seconds` {0,5, 1, 2, 3} e `min_track_frames` {3, 5, 10} | Menor taxa de passagens partidas ou misturadas, depois mais passagens com identidade principal |
| Recorte: `border_margin_pixels` {0, 8, 16, 32}, `min_crop_width_pixels` {32, 48, 64, 96}, `min_crop_interval_seconds` {0,2, 0,5, 1} | Maior fração de leituras certas das quatro características sobre as passagens que contam, sem aplicar a confiança. Passagem sem recorte conta como errada. Diferença menor que 0,01 é empate, e vencem os valores maiores |
| Frases do SigLIP 2 | Duas ou três formulações por característica, listadas no arquivo JSON. Vence a de maior acerto, com os recortes já escolhidos. Empate fica com a atual |
| Confiança de tipo, carroceria, cor e carga, de 0,3 a 0,9 em passos de 0,1 | O menor valor com acerto quando observada de pelo menos 0,85 e não observada de no máximo 0,2. Se nenhum servir, o de maior acerto entre os que têm não observada de no máximo 0,2, registrado como meta não atingida na validação |

Cada combinação roda uma vez. As finalistas rodam três, e a variação entre as execuções é registrada.

## O que a medição não prova
- Oito cenários, todos simulados, não mostram o que acontece numa rua de verdade.
- Os limites escolhidos aqui valem para esta amostra. O acerto na avaliação pode ser menor.
