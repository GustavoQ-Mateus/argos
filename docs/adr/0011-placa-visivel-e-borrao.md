# ADR 0011, placa visível no sistema e borrão só no vídeo real publicado

Status: Aceita
Data: 2026-12-17
Substitui em parte: ADR 0006, só o trecho que diz que o resultado aponta para um arquivo já borrado, e ADR 0007, só o cuidado com as placas dos cenários, na seção 5, e o borrão nos trechos do CARLA, na seção 6

## Contexto
A placa é a pista mais forte da busca. A visão precisa lê-la, e o operador precisa vê-la para confirmar o veículo. As ADRs 0006 e 0007 previam vídeo borrado já na saída da visão e também na publicação dos vídeos do CARLA. Isso tiraria do operador a informação de que ele mais precisa e esconderia, sem motivo, uma placa inventada.

O cuidado com a privacidade continua necessário no vídeo real, em que a placa e os rostos são de pessoas de verdade.

## Decisão
| Onde | Placa | Rosto |
|---|---|---|
| Leitura pela visão e painel do operador | Sempre visível | Sem tratamento. O sistema não identifica pessoas |
| Vídeo do CARLA, inclusive publicado | Visível | Visível. As pessoas são personagens do simulador |
| Vídeo real publicado, inclusive o do autor | Coberta | Coberto |

### Placa fictícia
As placas dos cenários são **claramente fictícias**. Elas não usam os formatos brasileiros em vigor, `ABC1234` e `ABC1D23`, e trazem a palavra "SIMULADO" no lugar do nome do país. A spec da placa define o desenho final, depois de testar se o CARLA permite trocar a placa de cada veículo.

Até lá, o autor confere as placas que já vêm nos veículos do CARLA antes de publicar. Se alguma puder ser confundida com uma real, o veículo é trocado.

### Borrão
- É feito só na exportação de vídeo real para publicação. O arquivo original e o painel não mudam.
- O autor confere o resultado quadro a quadro antes de publicar.
- Entra na spec que publicar o primeiro vídeo real, e não mais na 0.2.0.

## Alternativas descartadas
- **Borrar tudo, como estava.** O operador não conseguiria conferir a placa.
- **Borrar no painel e mostrar a placa só em texto.** O operador dependeria da leitura automática, que é justamente o que ele precisa conferir.
- **Publicar também o vídeo real sem borrão.** Exporia placas e pessoas que não autorizaram.

## Consequências
- O painel mostra placas, então os prazos de descarte e o acesso restrito à própria máquina ficam mais importantes.
- A 0.2.0 fica menor, sem o borrão.
- A meta de leitura de placa é medida em placas fictícias. O resultado **não prova** que o sistema lê placas brasileiras reais, e o README diz isso.
- A placa continua fora de logs, mensagens de erro e registros, mesmo quando é fictícia, para o sistema tratar todas do mesmo jeito.

## Referências
- LGPD, Lei 13.709 de 2018, https://www2.camara.leg.br/legin/fed/lei/2018/lei-13709-14-agosto-2018-787077-normaatualizada-pl.html
- CARLA, licenças, https://github.com/carla-simulator/carla
