# ADR 0015, desenho e antecipação do núcleo

Status: Aceita
Data: 2026-12-31
Complementa: ADR 0001, com o desenho de `incidents` e `routing`
Substitui em parte: ADRs 0001, 0002, 0006 e 0010, só no momento em que o núcleo entra, e ADRs 0013 e 0014, só no trabalho que elas marcam para a 0.3.0

## Contexto
O Argos existe para levar uma denúncia até a próxima câmera prevista. Até a 0.2.0, só a primeira parte funciona: achar o veículo num vídeo. O plano anterior deixava o núcleo para a etapa 3, depois de quatro specs que melhoram a leitura do veículo.

O que pesa agora:
- a ligação entre as duas aplicações da ADR 0001 nunca foi testada rodando;
- ninguém sabe se o acerto atual da visão basta para seguir um veículo entre câmeras. Na avaliação da 0.2.0, a cor acertou 62,8% e a carga no teto, 72,9%;
- sem o núcleo, não dá para dizer qual parte da visão mais atrapalha o resultado;
- a ADR 0001 escolheu o estilo, mas não disse quais agregados existem, quem é dono do caminho nem o que acontece quando a visão falha.

## Decisão
### 1. O núcleo entra na 0.3.0
O C# e o serviço gRPC da visão entram já na 0.3.0, na forma mais simples: linha de comando, 4 câmeras e a visão como está. O painel e o PostgreSQL ficam para a spec da API.

### 2. Desenho, item por item
| Item | Decisão |
|---|---|
| Divisão | Duas aplicações, cada uma um monólito modular, como na ADR 0001 |
| Organização interna | Hexagonal. A busca de passagens é uma porta do núcleo, e o gRPC é o adaptador |
| Domínio | Agregados `Incident` e `Trajectory`, objetos de valor e funções puras para os cálculos |
| Leitura e escrita | Um modelo só. CQRS volta a ser avaliado com o painel. Event Sourcing não entra |
| Comunicação | gRPC entre o núcleo e a visão, sempre com resposta. Chamada direta entre os módulos do núcleo |
| Dados | Cada aplicação é dona dos seus. Na 0.3.0, a ocorrência fica só na memória |
| Falha e concorrência | Uma falha da visão nunca muda nem encerra a ocorrência, conforme a seção 5 |
| Escala | Uma ocorrência por vez, sem cache. Os limites são revistos com o painel |
| Testes | TDD nas regras, teste de contrato entre as aplicações e um teste ponta a ponta sem GPU no CI |

### 3. Quem é dono de quê
- **`incidents`** é dono da denúncia, dos candidatos e das decisões do operador. O agregado `Incident` só aceita confirmar candidato apresentado nele, tem no máximo uma confirmação ativa e não muda depois de encerrado. Sem confirmação não há previsão.
- **`routing`** é dono do mapa das câmeras, do caminho e da previsão. O agregado `Trajectory` só aceita passagens em ordem de horário, com deslocamento possível entre elas e sem repetição.
- `incidents` usa `routing` pela interface pública e guarda só o identificador do caminho. `routing` não conhece `incidents`.

### 4. O papel do operador
- Ele confirma o veículo uma vez. As passagens seguintes entram sozinhas, marcadas como sugeridas e com a confiança.
- Ele pode remover uma passagem. Ela e as seguintes saem, e o caminho é refeito a partir da anterior.
- Ele pode desfazer a confirmação, e o histórico guarda as duas ações.
- Nenhum acionamento acontece sem ele, como já diz a visão do produto.

### 5. Quando a visão falha
- Toda chamada tem tempo limite e nova tentativa. Repetir é seguro, porque a busca só lê.
- Esgotadas as tentativas, a ocorrência fica como estava, e o operador vê que a visão está indisponível.
- Passagem repetida é ignorada pelo identificador. Resposta de um pedido antigo é descartada pelo número de revisão da ocorrência.
- Câmera não procurada nunca conta como câmera em que o veículo não passou.

### 6. Regra separada da visão na medição
O mesmo núcleo é medido com as passagens do gabarito e com as da visão, pelo mesmo contrato. A primeira medida mostra o erro da regra, e a diferença para a segunda, o erro da visão. O núcleo não sabe de onde vêm as respostas.

### 7. O que sai da 0.3.0
O que as ADRs 0013 e 0014 marcam para a 0.3.0 passa para as specs que tratarem de cada assunto, na ordem do roadmap:
- a decisão sobre a leitura do vídeo;
- o detector de peças, com o intervalo máximo da posição estimada e o tamanho mínimo da peça;
- a comparação das versões com e sem caixa nas características;
- a posição das peças no gabarito.

O conteúdo técnico das duas ADRs continua valendo.

## Alternativas descartadas
- **Treinar a visão antes do núcleo.** Melhoraria números que já se sabe que estão baixos, mas sem saber qual deles mais pesa no resultado, e deixaria a ligação entre as aplicações sem prova por mais tempo.
- **Primeira versão do núcleo em Python, dentro da visão.** Seria mais rápida de fazer, mas teria de ser reescrita em C# e não testaria a comunicação, que é parte da dúvida.
- **PostgreSQL já na 0.3.0.** Evitaria perder a ocorrência ao fechar, mas não ajuda a saber se a regra funciona e aumenta a primeira fatia.
- **Operador confirmando cada passagem.** Daria um caminho mais seguro, mas a previsão esperaria por ele em toda câmera.
- **Caminho dentro do agregado `Incident`.** Teria uma peça a menos, mas misturaria a decisão do operador com o cálculo de deslocamento e deixaria um agregado grande.
- **Fila entre o núcleo e a visão.** O operador espera a resposta, e com 4 câmeras na mesma máquina não há pico para absorver.

## Quando rever
| Sinal | O que rever |
|---|---|
| O painel precisa de consultas bem diferentes do modelo das regras | CQRS |
| Mais de uma ocorrência ou operador ao mesmo tempo | Controle de concorrência e banco |
| Passagens erradas desviam muitos caminhos na medição | Entrada automática das passagens seguintes |
| Muitas câmeras e mais de uma cópia da visão | Eventos, na etapa 4 |

## Consequências
- O roadmap muda de ordem, e o treino vem depois, guiado pela medição.
- O CI passa a compilar e testar C# desde a 0.3.0.
- A regra de caminho e previsão é testada sem GPU, vídeo nem banco.
- Uma passagem sugerida errada pode desviar o caminho até o operador remover.
- Até a spec da API, fechar o programa apaga a ocorrência.
- O glossário e o C4 mudam na 0.3.0: a trajetória passa a ser de `routing`, e o núcleo entra nessa spec.

## Referências
- Alistair Cockburn, Hexagonal Architecture, https://alistair.cockburn.us/hexagonal-architecture/
- Martin Fowler, DDD Aggregate, https://martinfowler.com/bliki/DDD_Aggregate.html
- Martin Fowler, CQRS, https://martinfowler.com/bliki/CQRS.html
- Microsoft, nova tentativa em gRPC no .NET, https://learn.microsoft.com/en-us/aspnet/core/grpc/retries
- Avaliação da 0.2.0, `vision/evaluation-results/evaluation-36d759294c14.json`
