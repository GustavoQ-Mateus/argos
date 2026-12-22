# Relatório da sessão, spec 0.2.0, parte 2, produto

Rascunho em andamento.

## Player em `tkinter`, medida antecipada

Máquina do autor, tela 2560x1600, Tk 8.6. Vídeo sintético VP9 1920x1080 de 20 s, 600 quadros, com o FFmpeg fixado entregando os quadros já no tamanho da janela, leitura adiantada em outra thread, uma caixa e quatro linhas de texto por quadro e descarte de quadro atrasado. Três execuções por caso. A gravação é um substituto: o FFmpeg captura só a janela do teste com `gdigrab`, codifica em `h264_nvenc` e descarta a saída. O vídeo do CARLA e o gravador do autor ainda não foram medidos.

| Janela | Gravação | Quadros descartados | Custo por quadro, p95 das três execuções (ms) |
|---|---|---|---|
| 1280x720 | não | 0, 0, 0 | 31,0, 31,2, 11,7 |
| 1280x720 | sim | 0, 0, 0 | 10,9, 10,9, 11,9 |
| 1600x900 | não | 0, 0, 0 | 16,3, 16,1, 16,2 |
| 1600x900 | sim | 0, 0, 0 | 18,6, 17,3, 17,7 |
| 1920x1080 | não | 0, 0, 0 | 22,5, 22,3, 22,1 |
| 1920x1080 | sim | 0, 0, 0 | 28,0, 28,3, 29,0 |

O orçamento por quadro a 30 quadros por segundo é 33,3 ms. As duas primeiras execuções em 1280x720 ficaram mais lentas que a terceira sem que o motivo tenha sido investigado.

A troca de `PhotoImage.configure` por `photo put` baixou o carregamento do quadro, na mediana de 60 quadros, de 12,9 para 7,4 ms em 1280x720 e de 19,8 para 11,8 ms em 1600x900.

## Anotações para o fechamento
- O resumo público deve dizer que a caixa do gabarito não inclui a carga do teto.
- A troca de semente (a anterior mais 10000, porque mais 1000 cairia nas sementes da avaliação) só vale para recusa na geração, nunca por causa de um resultado de detecção ou de busca.
- O `val01` não precisa ser refeito se o visual do vídeo de divulgação mudar na parada A.
- Sessão 7: trazer a opção de calcular o gabarito em paralelo à gravação ou depois, na máquina do autor, se o tempo medido na sessão 6 pesar. Meta: menos de US$ 10 acumulados.
- Branch local `feature/primeiro-veiculo-sessao7` (faf0f59 e b3d1577), para juntar depois da sessão 6: gabarito só nos pixels dos veículos e ao lado da gravação, e o comando `argos scenarios pending`. Rodar os testes de integração na árvore principal ao juntar.
- Medida do gabarito nesta máquina, cena de 6 veículos a 1080p: 136 ms por quadro antes e 82 ms depois, com o mesmo resultado em 600 cenas sorteadas. Com simulador falso que espera 150 ms por quadro: 235 ms em sequência e 152 ms ao lado. A primeira medida do dia, em outra execução, tinha dado 205 ms.

### Sessão 6, primeira tentativa: a máquina não subiu
- O `up` ficou 20 minutos no `apply` e o limite de 1200 s cortou só o `terraform`. Nenhuma máquina apareceu. O processo do provedor ficou vivo, com a trava do estado presa. A orquestradora limpou as sobras.
- Causa provável, não confirmada: falta de g6.2xlarge na zona, que era sempre a mesma. O motivo se perdeu com o corte. O provedor 6.75.0 marca `InsufficientInstanceCapacity` como repetível e usa 25 tentativas com espera crescente de até 300 s, o que explica o silêncio.
- Correção: o corte pede a parada, espera até 2 minutos e encerra a árvore inteira; o `apply` usa 8 tentativas, e o `destroy` continua com o padrão; sem capacidade, o `up` passa para a próxima zona, em ordem alfabética, sem nunca tentar com uma máquina do projeto existindo; depois de falha ou corte, o `up` diz o que ficou e o runbook traz a limpeza.
- Pelo código do provedor e do SDK, as 8 tentativas são o total de chamadas, a falta de capacidade não conta como limitação de taxa, e a espera somada fica entre 8 e 15 s por zona, fora o tempo das chamadas. Esse tempo não foi medido na AWS.
- Limite conhecido no Windows: um processo aberto no instante entre a criação do `terraform` e a entrada dele no objeto de trabalho escaparia do corte. O `terraform` abre os provedores bem depois desse instante.
- Não verificado: o encerramento da árvore no Linux (só a checagem de tipos, porque não há Docker nem WSL nesta máquina; o CI roda o teste depois do push) e o sinal de parada no `terraform` de verdade (testado com processos Python).
- Páginas consultadas em 2026-12-21, na tag v6.75.0 do `terraform-provider-aws`: `website/docs/index.html.markdown`, `internal/service/ec2/service_package.go`, `internal/service/ec2/ec2_instance.go`, `internal/conns/config.go`, `internal/conns/backoff_delayer.go`; `aws_config.go` do `aws-sdk-go-base` v2.0.0-beta.76; e `aws/retry/standard.go` e `aws/retry/middleware.go` do `aws-sdk-go-v2` v1.48.0.

### Sessão 6, segunda tentativa: sem capacidade em nenhuma zona
- Com a correção, o `up` passou pelas cinco zonas em poucos minutos e voltou com `no_capacity` em todas. A orquestradora rodou `down` e `leftovers`, e só restou a base permanente.
- Isso confirma a falta de g6.2xlarge nesse dia. A causa da primeira tentativa segue como provável.
- Com o Terraform e a AWS de verdade, ficaram conferidos o filtro de zona, a pré-condição, a passagem para a zona seguinte e a falha rápida. O tempo por zona não foi medido. O corte por tempo não aconteceu, então o sinal de parada no `terraform` continua sem verificação.
- A orquestradora tenta de novo a cada 30 minutos, até seis vezes.
- Máquina reserva: a opção `--machine g5.2xlarge` ficou pronta na branch local `feature/primeiro-veiculo-g5` (353b947), sem juntar e sem aplicar `infra/base`, porque o autor decidiu esperar a g6.2xlarge.

### Sessão 6, terceira tentativa: rodou
- g6.2xlarge, `us-east-1c`. A máquina encerrou por ociosidade cerca de 10 minutos depois do `done.json`. `fetch` conferiu 29 arquivos, `down` rodou sem perda e `leftovers` mostrou só a base permanente.
- Custo estimado pelos horários, não pela fatura: 31,6 minutos, cerca de US$ 0,53. Acumulado: cerca de US$ 5,15.
- `val01` passou na conferência automática e as 5 amostras foram gravadas. O gabarito leu a profundidade como plana (resíduo no asfalto de 0,02 m, contra 0,19 m como radial) e 143 veículos do mapa foram desligados.
- Tempos: baixar a imagem 248 s, preparo e fim cerca de 8 min, `val01` 287 s com o envio (simulador 129 s, ou 215 ms por quadro; gabarito 81,5 s, ou 136 ms; preparo do cenário 31 s; vídeo 5 s), amostras 534 s.

### Defeito: a carga deitada flutua
- Nas 5 amostras e nos dois veículos com carga do `val01`, o adereço deitado fica acima do teto: 0,47 m a mais com o `travelcase`, e de 0,17 a 0,19 m com `briefcase` e `guitarcase`. Ele também começa no meio do veículo e se estende para a frente.
- A caixa da carga no gabarito também está errada: só de 28% a 60% dos pixels da carga caem dentro dela. `cargo_pixels` está subestimado, e esse número entra na aceitação do cenário.
- Medido nas 5 amostras: deitado, o adereço ocupa, a partir do ponto de fixação, a altura para a frente, o comprimento para os lados e a largura na vertical. O ponto de fixação ficou na altura do teto mais 0,02 m mais metade da altura do adereço, quando deveria ficar metade da largura acima. Uma caixa montada assim no referencial do veículo contém 100% dos pixels da carga nas 5 amostras, e de 63% a 90% do contorno dela é carga (o resto é o formato arredondado, a alça e o corpo do violão).
- A causa provável é a conta do ponto mais baixo e da caixa do adereço girado pela biblioteca do simulador. O mecanismo exato não foi confirmado.
- Adereço em pé: o `travelcase` em pé aparece apoiado no teto nos recortes do teste T-02. `briefcase` e `guitarcase` em pé nunca foram renderizados pelo gerador. Há adereço em pé em 26 dos 27 cenários que faltam.
- As notas do SigLIP 2 nas amostras não valem como resultado de reconhecimento, porque a cena não é "caixa no teto".

### Parte visível
- Causa: o gabarito conta como escondidos os pixels do contorno da caixa 3D que têm algo na frente, e o carro ocupa só parte desse contorno (de 59% a 91% sem nada na frente, nos 3 quadros de sensores do `val01`). O que cobre o ar em volta conta como escondido, então a estimativa erra para menos.
- No `val01`, 9 dos 1214 quadros de veículo com 64 px ou mais têm parte visível estimada entre 0,33 e 0,5, em 2 veículos. Pela razão medida nas duas conferências, de 4 a 9 deles têm na verdade metade ou mais à mostra. Não dá para contar ao certo, porque os sensores desses quadros não foram guardados. O efeito é a favor do detector: são quadros ignorados que deveriam contar. A aceitação dos cenários não muda.
- Correção proposta, sem mudar limite: nos quadros com 64 px ou mais e estimativa abaixo de 0,5, medir com o veículo sozinho, como a conferência já faz. No `val01` seriam 13 quadros. Só vale para oclusão por veículo; a oclusão por poste e vegetação tem o mesmo viés, que não foi medido.

### Player com o vídeo do CARLA
O `val01` tem 10 quadros por segundo, e foi tocado a 30, três vezes mais rápido que o original. Tela de 2560x1600, tk 8.6.

| Janela | Modo | Quadros perdidos | Mediana por quadro | p95 |
|---|---|---|---|---|
| 1920x1080 | só tocando | 0 de 600 | 19,9 ms | 23,1 ms |
| 1920x1080 | gravando a tela | 0 de 600 | 24,1 ms | 33,3 ms |
| 1600x900 | só tocando | 0 de 600 | 13,1 ms | 16,3 ms |
| 1600x900 | gravando a tela | 0 de 600 | 13,1 ms | 15,9 ms |

### Projeção da sessão 7
Projeção a partir de um cenário só, o `val01` (sol, dia). Noite e chuva não foram medidos. Todos os cenários de validação e avaliação têm os mesmos 14 veículos e 600 quadros.

| | Como estava | Com o gabarito ao lado da gravação, melhor caso |
|---|---|---|
| 27 cenários mais a divulgação, numa sessão | 2,3 h de itens, US$ 2,59 | 1,6 h, US$ 1,93 |
| Acumulado, com a sessão de conferência (US$ 0,70) | US$ 8,44 | US$ 7,78 |
| Quanto cada item pode demorar a mais antes de US$ 10 | 1,7 vez | 2,4 vezes |

- A branch `feature/primeiro-veiculo-sessao7` foi juntada (b1b791a). 1267 testes passaram, mais os 25 de integração.
- O cinza pintado aparece quase preto nas amostras `b`, `c` e `e`.
- O mapa do CARLA mostra cartazes com marcas reais, como Coca-Cola e nomes de museus. Vale o autor decidir antes de publicar o vídeo.

### Correções depois da sessão 6
Commits locais, sem nada na AWS. Verificação no commit 0be77d7: `ruff format --check`, `ruff check`, `pyright` em Windows e Linux sem erros, 1295 testes com cobertura, 25 de integração, licenças e 8 contratos de importação.

| Commit | O que muda |
|---|---|
| ed1d581 | O adereço é medido sem rotação e posto com a base no teto (deitado, centrado, com a altura ao longo do veículo). A caixa da carga no gabarito é montada a partir da caixa do veículo. `cargo_pixels` não conta mais pixel do próprio carro. Trava nova na geração e nas amostras |
| d1f7b7b | Quadros de 64 px ou mais com parte visível estimada abaixo de 0,5 são medidos contra o veículo sozinho. Poste e vegetação não entram nessa medida e continuam estimados pela caixa |
| 5f6bcef | O quadro da amostra exige o carro inteiro e a carga a pelo menos 3% das bordas |
| 0be77d7 | Câmeras das amostras mais de lado e com lente mais fechada, para o carro inteiro continuar grande |

**Trava (limites aprovados pela orquestradora):** o cenário é recusado quando o ponto mais baixo do adereço fica mais de 12 cm acima do teto, quando menos de 95% dos pixels do adereço caem na caixa, ou quando o adereço nunca é achado acima do teto. Só entram os quadros com 50 pixels ou mais do adereço. Os pixels do adereço são os de etiqueta 21 (`Dynamic`) do sensor.

**Conferida nos dados reais:** a trava recusa as 5 amostras antigas (17 a 49 cm de folga, 0% a 6% dos pixels na caixa). A caixa nova, posta onde o adereço está de fato, contém 100% dos pixels. No lugar planejado a folga calculada é de 2 a 4 cm.

**Não verificado:** o adaptador só roda com o simulador. A posição nova foi exercitada com a biblioteca do CARLA e um mundo falso. O adereço em pé nunca foi renderizado pelo gerador.

**Mecanismo do erro:** não confirmado. O código antigo pedia o ponto mais baixo do adereço girado à biblioteca. O novo não usa mais essa conta e grava em `recording.prop_boxes` o tamanho e o deslocamento que o simulador informa.

**Enquadramento:** largura do carro inteiro, calculada deslizando a caixa gravada ao longo da pista. Objetos do mapa que tapem a visão não dão para conferir sem o simulador.

| Amostra | Antes (cortado) | Inteiro, câmera antiga | Inteiro, câmera nova | Câmera nova (altura, lado, mira, abertura) |
|---|---|---|---|---|
| a | 49% | 45% | 66% | 3,5 / 6 / 9 / 40 |
| b | 35% | 25% | 36% | 4,5 / 8 / 14 / 40 |
| c | 81% | 33% | 41% | 3 / 6,5 / 13 / 45 |
| d | 42% | 35% | 50% | 5 / 7 / 13 / 40 |
| e | 68% | 31% | 42% | 2,5 / 7 / 11 / 55 |

**`val01`:** o que está registrado no manifesto é o antigo, com a carga no ar. O `fetch` de uma nova geração o substitui.

### Cor
Valores aplicados pelo atributo `color`, em todo modelo que o aceita: cinza (90,90,90), prata (175,180,185), amarelo (230,190,10), vermelho (170,15,15), verde (20,110,40), azul (15,45,150), branco (235,235,235), preto (12,12,12).

| Nome | Como aparece nos quadros da sessão 6 (mediana da metade iluminada) |
|---|---|
| cinza | quase preto (32,34,31) na amostra `a`, escuro em `b`, `c` e `e`, médio só em `d` (110,119,150) |
| prata | cinza médio (105,105,102) |
| amarelo | bege ou dourado (139,131,116) |
| verde | apagado (100,127,102), ainda verde |
| vermelho | vermelho |
| azul, branco, preto | não medidos |

Pelo vídeo inteiro do `val01` (sol, só quadros com o veículo grande e à mostra): prata de 91 a 213 conforme a luz, nos mesmos modelos em que o cinza deveria cair; branco 196; amarelo bege nos dois modelos (144,137,117 e 172,153,124); verde (102,139,106). Azul só foi visto de olho, escuro, nas amostras `a` e `d`. Preto não apareceu em nada renderizado.

Cinza nos 28 cenários: o alvo em 2 (`eval09`, `val07`), um distrator com papel em 8, algum veículo em 19. Modelos com cinza: Patrol, Niro, Sprinter, Mustang, Mini, Fuso, MKZ, Crown, Model 3 e Charger. A prata também erra o nome em parte dos quadros, parecendo cinza, o que afeta distratores além do alvo.

**Calibração (aprovada, sem mudar a paleta):** o item `paint` fotografa Patrol e Niro nas 8 cores, mais dois valores para cinza, prata e amarelo, com sol e nublado, na câmera medida. Trocar o valor não muda semente nem plano, porque o plano sorteia o nome da cor.

### Marcas no mapa
O mapa tem 7 pontos de câmera.

| Ponto | Visto em | Nomes reais legíveis |
|---|---|---|
| 6 | amostra `a` | Getty Center em letreiro grande. É o ponto do cenário de divulgação |
| 5 | amostra `c`, `val01` | The Rubin Museum of Art grande, Coca-Cola e Getty pequenos |
| 2 | amostras `b` e `d` | Getty pequeno |
| 3 | amostra `e` | The Rubin Museum of Art, médio |
| 0, 1, 4 | nunca vistos | o ponto 4 aparece em `val03` e `val04` |

Nenhum ponto visto está limpo. Há também cartazes com rostos de pessoas (amostra `c`, `val01`), e os carros trazem os emblemas reais (Nissan, Mercedes).

### Depois da revisão da orquestradora
Commits 1d09d7d a f564cc2. Verificação em f564cc2: `ruff`, `pyright` (Windows e Linux), 1309 testes com cobertura, 25 de integração, licenças, 8 contratos, `bash -n` nos scripts da máquina, `terraform fmt` e `validate`. Os commits intermediários não foram todos testados isolados.

- **Calibração de cor (`paint`):** 56 fotos para o autor, mais 8 de referência. A lataria é o que muda entre uma foto magenta e uma verde do mesmo carro, o que tira vidro, pneu e friso. A cor é a mediana dos pixels entre os percentis 15 e 85 de claridade, o que tira o reflexo. Saída: um recorte por foto e `report.json` em `results/paint/`, com a claridade do asfalto de cada foto, para ver se a exposição automática mudou entre elas. Valores testados além dos atuais: cinza 125 e 155, prata (200,205,215) e (225,230,238), amarelo (255,215,0) e (255,255,0).
- **Carga afundada:** recusa quando o adereço mostra menos de 70% da altura esperada acima do teto, em nenhum quadro mais que isso (limite proposto). Nos dados reais, com a caixa onde o adereço está, dá 100% nas 5 amostras. Carga deitada de pouca espessura afundada em menos de 30% passa.
- **Falha de um item:** já não parava os outros. Faltava o caso de o servidor do CARLA cair: agora ele é reiniciado depois de um item que quebra (saída 1 ou limite de tempo). Item recusado sai com 2 e não reinicia.
- **Amostras:** todas com GoPro, sol baixo (25 graus, 225 da câmera), trânsito e o plano do vídeo de divulgação (Patrol cinza). O vídeo de divulgação passou ao mesmo perfil e sol; o ponto e o enquadramento dele não mudaram.

A largura foi calculada na pista da amostra `d` da sessão 6 (ponto 2). Nos pontos 0, 1, 3 e 4 ela não foi calculada.

| Amostra | Ponto | Carga | Câmera (altura, lado, mira, abertura) | Maior carro inteiro |
|---|---|---|---|---|
| a | 0 | travelcase | 5 / 7 / 13 / 40 | 50% |
| b | 1 | guitarcase | 3,5 / 6 / 9 / 40 | 65% |
| c | 4 | briefcase | 4 / 6 / 11 / 40 | 57% |
| d | 3 | travelcase | 3 / 6,5 / 10 / 45 | 60% |
| e | 0 | guitarcase | 6 / 7 / 13 / 35 | 51% |

Os pontos 0, 1 e 4 nunca foram vistos: a câmera pode cair atrás de árvore, poste ou parede, e isso não dá para conferir sem o simulador.

### Sessão de conferência
Autorizada pelo autor até US$ 1,75 e 105 minutos. Quem sobe é a orquestradora.

`uv run argos cloud up --run val01,val03,samples,paint --max-minutes 105 --idle-minutes 10 --profile argos`, depois `fetch`, `down` e `leftovers`.

- `val04` saiu para cumprir a regra do runbook: preparo mais a soma dos limites dos itens dá 90 min (com ele, 115). O tempo de noite continua sem medida.
- Esperado: cerca de 46 min, US$ 0,77, acumulado US$ 5,92 (preparo 8, `val01` 5, `val03` 5, amostras 14, calibração 4, ociosidade 10). Teto: US$ 1,75, acumulado US$ 6,90.
- Não medido: tempo de chuva com este código, de noite, das amostras no estilo novo, da calibração e o passo de medir o veículo sozinho.
- Conferir a olho: os adereços em pé do `val03`, nunca renderizados. A trava de carga afundada deixa passar um adereço fino afundado em menos de 30%.

### Resultado da sessão de conferência (session-20261221T183620Z)
`fetch` (92 arquivos, hashes conferidos), `down` e `leftovers` rodados; sobrou só a base permanente. Máquina das 15:39 até cerca de 16:21, uns 42 min, cerca de US$ 0,70 (estimado pelo relógio, sem a fatura). Acumulado cerca de US$ 5,85.

| Item | Resultado | Tempo com envio |
|---|---|---|
| `val01` | recusado: carga afundada, um carro parado, 9 vistos | 235 s |
| `val03` | recusado: dois carros parados, 8 vistos; 169 s só na medição de veículo sozinho | 346 s |
| `samples` | `b`, `c`, `e` passaram; `a` e `d` recusadas (mala afundada) | 845 s |
| `paint` | 56 fotos, passou | 160 s |

**Causa da carga.** A origem do adereço fica no topo dele. A mala deitada ficava 12 cm dentro do teto e os adereços em pé, inteiros dentro do carro. Os três Niros com carga atravessando a lataria ficaram parados na entrada. No `val01`, o único par limpo, o Patrol com os mesmos 12 cm andou e o Niro não; no `val03` os adereços estavam inteiros dentro do carro. O mecanismo físico não foi medido.

**Correção** (commits 8b17af6 e 91684d3, mais 4bf7c8f para o quadro das amostras). Posição pelo centro medido da caixa, colisão do adereço desligada, carro que não nasce ou fica parado aparece em `problems`, cenário já recusado não mede veículo sozinho, a medição só roda quando pode mudar o resultado e tem teto. Verificado em 4bf7c8f: `ruff`, `pyright` (Windows e Linux), 1320 testes, 25 de integração, licenças, 8 contratos, `terraform fmt` e `validate`; posição das três cargas conferida com a geometria da biblioteca real do CARLA. Não verificado no simulador.

**Limites novos a aprovar:** parado = menos de 1 m em 5 s; teto de 100 medições por cenário; quadro de amostra com pelo menos 95% do alvo visível. Carro que não nasce ou fica parado passa a recusar o cenário.

**Pendente de decisão do autor:** cinza e prata; amarelo; borrão de movimento; ponto e enquadramento do vídeo de divulgação; checagem rápida da carga (não implementada); sessão que prova a correção.

### Semáforo, cores e checagem da carga
Aprovados pelo autor, sem nada na AWS. Só a divulgação (amostras e `showcase01`) usa o semáforo. Os planos dos 29 cenários definidos não mudaram, o que um teste fixa.

| Commit | O que muda |
|---|---|
| 88c15c9 | Um veículo parado é medido sozinho uma vez só, para todos os quadros dele. O teto de 100 passa a contar posições, não quadros |
| 3fff7cf | O gerador acha os cruzamentos pela API do mapa, controla o sinal e filma o alvo parado no vermelho. Os três relaxamentos de trânsito (parado, nunca colocado e medições) valem só com sinal |
| 430b811 | Cinza (125,125,125) e prata (200,205,215). O `paint` fotografa só 3 laranjas, 2 marrons e o branco (255,255,255) |
| 0182cfa | Antes de gravar, cada carro com carga é posto na pista, julgado em um quadro e acelerado por 2 s. A recusa sai sem gravar |
| af6a497 | Limite das amostras de 20 para 30 minutos |
| bbd88ed | A posição da carga só é julgada no quadro com o carro visto inteiro; o arranque vale sempre |
| b8779c1 | Câmera que veria as costas ou o lado do semáforo é recusada |
| 93d5051 | As amostras guardam a foto de cada cruzamento tentado em `samples/scouting/`, com cruzamento e câmera no nome. Falha ao salvar fica no relatório e não derruba a amostra |

**Amostras novas:** `a`, `b` e `c` paradas em três cruzamentos (mala, mala, maleta); `d` e `e` no ponto 1, no enquadramento da antiga `b` (mala) e mais perto (violão). O ganho do enquadramento mais perto é pequeno: 70% contra 66% da largura, calculado com a caixa gravada.

**Limites escolhidos antes de ver qualquer resultado:** vermelho quando o alvo chega a 20 m da linha; verde depois de 4 s parado; 8 s de folga depois do verde antes de acusar carro parado; 30 pixels de semáforo no quadro; saída 60 m depois do ponto; 6 câmeras tentadas por cruzamento; alvo "parado" no quadro da amostra quando anda menos de 2 cm entre quadros; carro com carga assenta por 1 s e precisa andar 1 m em 2 s com metade do acelerador; posição da carga julgada com o carro 95% visível; linha de parada a até 20 m do cruzamento; sinais a até 12 m um do outro, no mesmo sentido, andam juntos; a câmera vê a lâmpada a no máximo 60 graus da frente dela.

**As amostras não passam pela checagem da carga**, só os cenários, incluindo o `showcase01`.

**Tempo que a checagem acrescenta:** dois carros com carga por cenário, 3 s de simulação cada, cerca de 120 passos. Pela velocidade da última sessão, uns 15 s por cenário. Não medido; a sessão grava em `seconds_by_step.cargo_check`.

**Só o simulador confirma:** o trânsito automático parar no vermelho seguindo o trajeto dado; `set_state` com os sinais congelados; `get_light_boxes` em coordenadas do mundo; mover os sensores com `set_transform`; o carro arrancar com `apply_control`. Se nenhum cruzamento servir, o motivo e as tentativas ficam em `junction_scouting`, com a caixa dos pixels de semáforo ao lado da caixa projetada.

**Conferido sem simulador:** o adaptador rodou contra um mundo falso com os tipos da biblioteca real do CARLA 1.0 (rua reta, um cruzamento, três sinais).

### Sessão curta proposta
`uv run argos cloud up --run val01,val03,samples,paint --max-minutes 105 --idle-minutes 10 --profile argos`, depois `fetch`, `down` e `leftovers`.

| Parte | Esperado |
|---|---|
| Preparo | 8 min |
| `val01` | 5 min |
| `val03` | 5 min |
| `samples` | 17 min |
| `paint` (32 fotos) | 2 min |
| Ociosidade até desligar | 10 min |

Base do tempo das amostras: a sessão anterior gravou 5 em 845 s, ou 169 s cada. As três do semáforo não param quando o alvo sai e gravam perto dos 40 s inteiros, cerca de 210 s cada. `d` e `e` rodam por último: se o limite de 30 minutos cortar o item, são elas que faltam, incluindo a segunda opção do vídeo (`d`).

Esperado: cerca de 47 min, US$ 0,80, acumulado entre US$ 6,65 e US$ 6,80. Teto: 105 min, US$ 1,75, acumulado até US$ 7,75. Preparo mais os limites dos itens dá 100 min.

### Ordem da sessão 7
Um cenário de noite primeiro (`val04`), para medir o tempo cedo, e o resto na ordem de `argos scenarios pending`. `val01` e `val03` saem da lista se passarem na sessão curta.

`--run val04,val02,val05,val06,val07,val08,eval01,eval02,eval03,eval04,eval05,eval06,eval07,eval08,eval09,eval10,eval11,eval12,eval13,eval14,eval15,eval16,eval17,eval18,eval19,eval20,showcase01`

## Sessão curta de conferência e decisões do autor

- Sessão curta (val01, val03, samples, paint) rodou com o semáforo, a checagem da carga e as fotos de cruzamento. val01 e val03 passaram, com carga assentada e movimento conferido. Checagem da carga: 19 s e 13 s por cenário.
- Amostras a, b, d e e passaram, com o procurado parado no vermelho em a e b e sem divergência na leitura do estado do semáforo. A amostra c foi recusada: no único cruzamento possível, galhos e um poste tapam o carro ou a lâmpada em todos os ângulos. O autor manteve as quatro amostras para a parada A.
- Cores: o laranja sai salmão ou cor de tijolo nos três valores testados, e o motor desbota a cor. O autor tirou o amarelo e o laranja da paleta. O marrom (150, 85, 35) ocupa a posição do amarelo (commit 431e9df). O diff dos 29 planos tocou 47 campos de cor em 21 planos, todos de amarelo para marrom, e o digest fixado passou a 7fe0651c.
- val01 e val03 da sessão curta tinham veículos amarelos e entram de novo na sessão 7. Os dois ficam fora do manifesto até a nova gravação.

## Conferência do vídeo de divulgação

A spec exige luz de dia "sem áreas estouradas ou lavadas" e não traz número. Os limites abaixo foram escolhidos antes de ver o vídeo gravado da sessão 7 e aprovados pela orquestradora. Eles medem um quadro por segundo do vídeo já codificado.

| Item | Limite |
|---|---|
| Área estourada | No máximo 2% dos pixels com os três canais em 250 ou mais |
| Lavado | Faixa de luminância do percentil 1 ao 99 de pelo menos 110, e mediana de no máximo 190 |

Os demais pontos da tabela da seção 3 da spec vêm do ffprobe, do gabarito e do relatório: VP9 a 30 quadros por segundo, de 30 a 60 segundos, procurado com pelo menos 25% da largura, parada no vermelho com saída no verde, semáforo no quadro e carga deitada apoiada no teto. Parâmetros de codificação: libvpx-vp9, crf 31, b:v 0, deadline good, cpu-used 2, row-mt 1, tile-columns 2, yuv420p, quadro-chave a cada 2 segundos.

Ressalva, só como informação: no cenário de divulgação o gerador não mede os veículos sozinhos, por decisão do autor registrada na spec. A parte visível dos veículos que não são o procurado pode estar subestimada, e a parada no vermelho vem da trajetória da caixa e do relatório, porque a fase do semáforo quadro a quadro não é gravada.

## `argos search` e `argos play`

Commits locais, todos aprovados pela orquestradora: d601306 (serviço de busca e portas), 7d4f595 (codificador de texto do SigLIP 2), c2147c8 (comando `search`), 048d49c (partes puras do player), 9059fde (comando `play`, janela, fila de quadros e verificação de que não grava), f3041e4 (roteiro que mede 100 buscas).

### Medida do player, gravador substituto

Condições: 600 quadros do val01 com o JSON feito à mão (101 caixas, três comparações), gravador substituto (`gdigrab` a 30 quadros por segundo e `h264_nvenc`), orçamento de 33,3 ms por quadro. O val01 tem 10 quadros por segundo e 60 s. Só no script de medida o ritmo foi forçado a 30 por segundo, então ele toca em 20 s e o decodificador trabalha 3 vezes mais depressa do que no uso real. O `argos play` recusa vídeo com taxa diferente da do resultado.

| Janela | Rodada | p95 (ms) | Mediana (ms) | Máximo (ms) | Quadros descartados |
|---|---|---|---|---|---|
| 1920x1080 | 1 | 33,3 | 24,5 | 36,9 | 0% |
| 1920x1080 | 2 | 30,0 | 21,8 | 41,5 | 0% |
| 1920x1080 | 3 | 29,4 | 22,2 | 41,4 | 0% |
| 1600x900 | 1 | 21,6 | 16,4 | 34,2 | 0% |
| 1600x900 | 2 | 18,2 | 13,6 | 28,5 | 0% |
| 1600x900 | 3 | 19,2 | 14,1 | 31,7 | 0% |
| 1920x1080 sem gravador | 1 | 24,4 | 21,2 | 34,8 | 0% |

A 1920x1080 a folga é pequena (a primeira rodada encostou no orçamento). Nenhum quadro foi perdido. Padrão 1920x1080 com reserva de 1600x900, por decisão da orquestradora. Pendente para o autor: medir de novo com o gravador real dele.

### Medida das buscas, índice sintético

Sem índice real ainda e sem passar o val01 pela visão, a medida usou vetores aleatórios (o tempo não depende dos valores) com o codificador de texto verdadeiro, 28 vídeos e 8 recortes por passagem, 100 buscas com 32 frases (os 16 primeiros pares do vocabulário). O roteiro commitado usa os 25 pares inteiros (50 frases), então o número oficial vem de uma rodada nova sobre o índice real, na avaliação.

| Índice | Vetores | Abertura | Primeira codificação | Mediana | p95 | Máximo |
|---|---|---|---|---|---|---|
| 40 passagens por vídeo | 8.960 | 7,7 s | 0,18 s | 24,4 ms | 49,4 ms | 60,8 ms |
| 400 passagens por vídeo | 89.600 | 11,1 s | 0,20 s | 241 ms | 472 ms | 497 ms |

Meta da spec: até 2 s no p95.

### Pendências para a lista do autor

- Medir o player com o gravador real, a 1920x1080 e, se faltar folga, a 1600x900.
- Confirmar o comportamento de DPI da janela no monitor do autor.

### Créditos no fim do vídeo

Commit 698695f. Ao fim do vídeo, a janela do `argos play` troca o último quadro por uma tela cheia de fundo (16, 16, 16) com o título "Créditos" e o bloco do CARLA, durante 8 s (`CREDITS_SECONDS`), com o aviso do projeto no rodapé, e fecha sozinha. Fonte de 4% da altura, com piso de 2,4% se o texto não couber, quebra de linha pela largura da janela. Testes de encaixe com a fonte real a 1920x1080 e a 1600x900, nas duas línguas. Conferida a olho nas duas medidas e línguas: 43 px a 1080 e 36 px a 900. Se o vídeo falhar no meio, a janela fecha sem mostrar os créditos.

O texto do CARLA vem do README oficial do projeto: "CARLA assets are distributed under the CC-BY license", sem versão, com o pedido de citar o artigo de 2017 (Dosovitskiy e outros). A spec, a ADR 0003 e as referências dizem "CC-BY 4.0", e não achei a fonte oficial da versão. A correção entra no changelog da spec no fechamento. Quem decide a versão é o autor.

**O vídeo do post só pode ser gravado depois do commit do bloco da Epic.** O texto da seção 7(a) do contrato da Epic não foi obtido: a página oficial respondeu 403 em 2026-12-22. O autor cola o texto, com a data da consulta e a versão do contrato. O código aceita um segundo bloco: basta incluir o nome na lista `BLOCKS` de `credits.py` e as três chaves `credits.<bloco>.title` e `credits.<bloco>.text` nos dois arquivos de tradução, o texto da Epic igual nas duas línguas, com a linha de apoio em português dizendo que é o texto original. O teste de que o crédito cabe na tela cobre o bloco novo sem mudança. Faltam também a conferência de que a Epic exige só texto, e não logotipo.

Pendência para a lista do autor: a versão do CC-BY e o texto da 7(a).

### Modelo de ameaças

Commits 7634cca (dois testes novos) e db8301b (docs). Linhas P-03, P-04 e P-07 atualizadas com os arquivos e testes reais, e linha nova P-08 para o caminho de arquivo no `search` e no `play`. O teste do log da busca só confere o que existe: os eventos `search_finished` e `search_failed` na saída de erro sem a frase nem a placa. O registro de experimento não entra, porque nada disso grava experimento ainda.

## `argos evaluate`

Seis commits locais: 0d9ecf5 (a barreira de cenários recebe o padrão do nome e o uso), ca86019 (tipo de execução `evaluation` com modelos e versão do contrato obrigatórios), 989892e (leitura e conferência do conjunto fixo antes de abrir qualquer arquivo), 7c94058 (frases de busca do alvo e posição do alvo para a busca e as duas referências), 5801007 (medidas e tabela de metas), a9c2371 (resumo público, limites congelados e trinco), a7ae9f5 (execução, buscas cronometradas e comparação de duas execuções) e e897160 (o comando). Nenhum arquivo `eval01` a `eval20` nem o `showcase01` foi aberto, e a GPU não foi usada. Tudo foi testado com cenários sintéticos em pasta temporária e com detector e observador falsos.

### Definição de velocidade e memória

É a mesma da validação, em `evaluation/validation/runner.py` (`_full_flow`, relido em 2026-12-22 depois do commit 924c827 do terminal 3): fluxo completo de cada vídeo (leitura, detecção, rastreio, recortes e observação, por `process_video`), todos os cenários em sequência; a memória é liberada e os modelos são carregados antes; um lote de aquecimento do primeiro vídeo roda fora da conta; o pico de memória da GPU é zerado antes de começar o relógio; velocidade é a soma dos quadros sobre o tempo de parede de todos os cenários; memória é `max_memory_allocated` lido logo depois, em GB (1024 ao cubo). A diferença única é de propósito: o pico e a velocidade são lidos antes de qualquer outro trabalho (AP50, rastreio e busca), que roda depois, fora do tempo.

### Como a avaliação roda

- Limites congelados: `vision/limits.json` precisa ter `status` `validated`, nenhum valor nulo e os modelos escolhidos. O resumo guarda o sha256 do arquivo e o do `evaluation-set.json`.
- Trinco: com um resumo publicado em `vision/evaluation-results/`, só roda de novo com o mesmo hash dos limites e o mesmo commit (a repetição do CA-15), ou com `--new-spec-version`, que fica registrado no resumo. Resumo ilegível na pasta fecha a porta.
- Duas execuções completas (CA-15), recarregando os modelos em cada uma, com sementes e algoritmos determinísticos ligados (`CUBLAS_WORKSPACE_CONFIG`, cuDNN determinístico sem benchmark, `use_deterministic_algorithms` só avisando). Compara a ordem dos candidatos e todas as métricas de acerto, não tempos nem semelhanças. Se divergirem, o resumo registra as diferenças, o comando termina com falha e o número publicado é o da primeira execução.
- Cada cenário é buscado no próprio índice, gravado em `data/index-evaluation/` e reaberto do arquivo, com as frases montadas do gabarito pelas tabelas fixas, em português e em inglês. A busca é comparada com as duas referências simples (só características e só texto) no mesmo índice, e a posição do alvo é medida por identidade do gabarito.
- p95 de 100 buscas sobre todos os índices abertos, com as frases dos 20 alvos nas duas línguas repetidas em ciclo. A abertura da busca (ler os índices e carregar o codificador) é medida à parte. A velocidade é comparada com os 80 fps do MVP.
- Resumo sem texto de busca e sem caminho da máquina. Árvore com alteração sem commit vai para `data/evaluation/` com o sufixo `-not-publishable`, nunca para a pasta pública. O teste do CA-17 coloca uma placa de exemplo na frase de cada busca e confere que ela não aparece no registro do MLflow (todos os arquivos), no resumo nem no log.

### O que não foi verificado

O comando de verdade (`run` e `evaluation_runtime.py`) só roda com GPU, modelos e os 20 cenários, então não tem teste automático. Foi conferido por tipos, pelos contratos de importação e pelos testes do serviço com falsos. A primeira execução real é a prova.

Um índice antigo em `data/index-evaluation/` com o mesmo nome de câmera é substituído pela gravação nova (o `SqliteIndex.save` apaga a câmera e grava de novo).

### Rodada real do caminho do `evaluate` (sem publicar)

Commit 332fe27. O teste `tests/evaluation/assessment/test_evaluate_real.py` só roda com `ARGOS_REAL_EVALUATION_TEST=1`. Ele copia val01 e val02 para uma pasta temporária como eval01 e eval02 (com os JSONs reescritos), gera manifesto e `evaluation-set.json` próprios com os hashes das cópias, liga `models` e `tools` por junção e chama `evaluate_command.run` com o `vision/limits.json` do HEAD, na GPU real. Nenhum arquivo de `eval01` a `eval20` foi aberto e nada foi publicado.

Resultado em 2026-12-22, 127 s: terminou, resumo e MLflow completos, CA-15 idêntico (ordem dos candidatos e todas as métricas de acerto iguais nas duas execuções, com `use_deterministic_algorithms` só avisando). Velocidade 53,58 e 53,13 fps, pico de memória 1,15 GB, p95 das buscas 13,3 e 11,7 ms. Esses números são de dois cenários copiados da validação e só provam o caminho. Não são resultado da avaliação.

## Avaliação oficial

Rodada única, a pedido do autor, com a falha de carroceria, cor e carga já esperada e registrada. Nada foi ajustado e nada foi repetido por causa do resultado.

### Como foi rodada

- Cópia limpa por `git worktree` do commit 36d7592 (removida no fim), `uv sync --locked --group gpu`, `ARGOS_DATA_DIR=C:/Dev/Projetos/argos/data` e `uv run argos evaluate` sem nenhuma opção (limites de `vision/limits.json`, conjunto fixado em 67082d8). `git_dirty` saiu False e a execução saiu publicável.
- Modelos: `rfdetr-small` em fp32, `siglip2-base-patch16-256` em fp16, rastreador `bytetrack`, limiar de detecção 0,5. Placa de vídeo RTX 4060 Laptop, driver 621.40.
- Terminou sem erro técnico, em cerca de 25 minutos, com duas execuções completas.

### Onde estão os resultados

- Resumo público: `vision/evaluation-results/evaluation-36d759294c14.json`, commit 5f6b0b2.
- Registro do MLflow: run `986ea0cb4b2c4ec9ab60283ced1a8b64`, na pasta `data/mlflow/` (fora do git).
- Índices das 20 cenas: `data/index-evaluation/eval01.sqlite` a `eval20.sqlite` (fora do git).
- O hash de `limits.json` no resumo é `3e7fff21...` e o do conjunto de avaliação é `6ee13900...`. Com esse resumo publicado, o trinco só deixa rodar de novo com o mesmo hash e o mesmo commit, ou com `--new-spec-version`.

### Resultado de cada meta

CA-15: a repetição deu resultado idêntico (ordem dos candidatos e todas as métricas de acerto, sem diferenças). O número publicado é o da primeira execução.

| Meta | Alvo | Medido | Resultado |
|---|---|---|---|
| Busca, primeiro lugar, en | 16 de 20 | 16 | passou |
| Busca, primeiro lugar, pt-BR | 16 de 20 | 15 | FALHOU |
| Busca, entre os 5 primeiros, en e pt-BR | 19 de 20 | 20 e 20 | passou |
| AP50 da detecção | 0,90 | 0,976 | passou |
| HOTA do rastreio | 0,70 | 0,852 | passou |
| Passagens quebradas ou misturadas | até 10% | 100% | FALHOU por erro de cálculo, valor correto não calculado (ver abaixo) |
| Acerto de tipo | sem meta própria | 93,9% | informativo |
| Acerto de carroceria | 85% | 81,2% | FALHOU |
| Acerto de cor | 85% | 62,8% | FALHOU |
| Acerto de carga | 85% | 72,9% | FALHOU |
| Tipo não observado | até 20% | 0,0% | passou |
| Carroceria não observada | até 20% | 3,0% | passou |
| Cor não observada | até 20% | 24,1% | FALHOU |
| Carga não observada | até 20% | 10,3% | passou |
| Velocidade | 10 fps ou mais | 53,11 fps | passou (66% dos 80 fps do MVP) |
| Memória de pico da GPU | até 7 GB | 1,15 GB | passou |
| Busca, p95 de 100 buscas | até 2 s | 0,0145 s | passou |

A abertura da busca (ler os índices e carregar o codificador) foi medida à parte: 4,31 s. Segunda execução: 52,16 fps, mesma memória, p95 de 21,9 ms.

CA-14, busca contra as duas referências simples em primeiros lugares (empate não é vitória): em en, busca 16, só texto 16 e só características 8. Em pt-BR, busca 15, só texto 16 e só características 8. A busca não ganha das duas, em nenhuma das línguas.

Amostra: 20 cenas, 280 veículos contados, 7.559 caixas pequenas ignoradas, 281 passagens com identidade e 6 sem. Rastreio: 10 trocas de identidade e 260 fragmentações.

Passagens quebradas ou misturadas, 100%: registrado como saiu, mas é erro de cálculo do `argos evaluate`, não resultado do rastreio. Em `vision/src/argos/evaluation/assessment/measures.py`, `measure()` junta as correspondências dos 20 cenários antes de chamar `quality_of` (linha 70). Os nomes de veículo se repetem de um cenário para outro, então cada passagem parece ter vários veículos e toda passagem conta como quebrada. A validação julga por cenário e soma os resultados com `plus`. O valor correto ainda NÃO foi calculado. Não corrigi o código, não mexi no resumo publicado e não rodei de novo. Como registrar isso (nota no changelog, nova rodada com `--new-spec-version` ou outra forma) é decisão do autor. As outras metas não usam essa conta. A meta de passagens está nas falhas deste resumo por causa do erro, e não deve ser divulgada como está.

## Como abrir a busca e o player no showcase01

O `showcase01` ainda não foi processado (a rodada oficial não toca nele). Quando for liberado, a partir de `vision/` e com `ARGOS_DATA_DIR` apontando para a pasta `data`:

1. Processar o vídeo, com os limites validados (padrão do comando):
   `uv run argos process data/carla-probe/session-20261221T235820Z/results/scenarios/showcase01/video.webm --camera showcase01 --detector small --tracker bytetrack --precision fp32 --siglip-precision fp16`
   (o caminho do vídeo é relativo à raiz do repositório, onde fica a pasta `data`.)
2. Buscar e gravar o resultado: `uv run argos search "SUV branco com carga no teto" --json resultado.json --language pt-BR`. Em inglês: `"a white SUV with a box on the roof" --language en`. A busca olha todos os índices da pasta `data/index/`, ou só os dados em `--index`.
3. Tocar o candidato: `uv run argos play resultado.json --candidate 1 --language pt-BR`. A janela abre a 1920x1080 (`--width 1600` é a reserva), desenha as caixas e os rótulos, e no fim do vídeo mostra a tela de créditos por 8 s e fecha sozinha. `--video` indica o vídeo original se ele não estiver na pasta de dados.

Não confirmei esses três comandos contra o `showcase01` real (não foi processado). As opções saem do `--help` de cada comando e do `limits.json` validado. Os índices das 20 cenas de avaliação estão em `data/index-evaluation/`, separados de `data/index/`.

## Créditos da Epic, para a sessão nova

Ainda não feito. Texto conferido pela orquestradora, literal e em inglês nas duas línguas da tela. A atribuição está na seção 7(a) na atualização 22 do contrato e na seção 9(a) na atualização 23, a atual, de 10 de dezembro de 2026. Os dois avisos são idênticos nas duas versões:

1. `Argos uses Unreal® Engine. Unreal® is a trademark or registered trademark of Epic Games, Inc. in the United States of America and elsewhere.`
2. `Unreal® Engine, Copyright 1998 – 2026, Epic Games, Inc. All rights reserved.`

Instruções recebidas: o traço do segundo aviso é o U+2013 do original e o hook de escrita aceita. Sem logo, porque a 7(a) e a 9(a) não exigem e não dão direito sobre logos da Epic. Como aplicar: segundo bloco em `BLOCKS` de `vision/src/argos/cli/player/credits.py` (hoje `("carla",)`), com as chaves `credits.<bloco>.title` e `credits.<bloco>.text` nos dois arquivos `vision/src/argos/cli/messages/en.json` e `pt-BR.json`. Teste de que os dois textos aparecem iguais em pt-BR e en, conferir no print que o ® aparece e que nada é cortado a 1920x1080 e 1600x900, e que `CREDITS_SECONDS = 8.0` ainda dá para ler tudo. Se não der, propor outro tempo à orquestradora. Fazer só depois deste fechamento, com commit pequeno e separado e sem push.

## Estado para o fechamento

- Pronto e aprovado: busca, player com créditos do CARLA, modelo de ameaças, `argos evaluate` e a rodada oficial (commit 5f6b0b2).
- Sessão nova: bloco da Epic nos créditos (seção acima).
- Falta, depende de liberação ou do autor: processar o `showcase01`, vídeo do post, READMEs e vitrine (só no fechamento da spec), medida do player com o gravador real do autor a 1920x1080 (reserva 1600x900) e conferência de DPI no monitor dele. A versão do CC-BY foi decidida pelo autor (sem versão) e já corrigida em 152afd5. O manifesto e `RESULT_LICENSE` ficam com o terminal 3.
- Falhas registradas na avaliação, que o autor decide como tratar: busca em pt-BR (15 de 20), carroceria, cor, carga, cor não observada, passagens quebradas (100%, erro de cálculo do `evaluate` descrito acima, valor correto ainda não calculado) e o CA-14.
- Fora do git por decisão: nada. O relatório está commitado junto com este fechamento.
- Suíte completa não foi rodada depois do commit 332fe27. Na última vez, a única falha era `tests/vision/test_process_flow.py`, trabalho do terminal 3.

## Fechamento das duas últimas sessões na AWS
Registro acrescentado pela orquestradora no fechamento da spec, a partir das mensagens da implementadora e dos arquivos baixados.

| Item | Sessão curta | Sessão 7 |
|---|---|---|
| Pasta em `data/carla-probe/` | `session-20261221T222441Z` | `session-20261221T235820Z` |
| Arquivos com o hash conferido | 66 | 209 |
| Tempo de máquina | menos de 1 hora, sem medida exata | cerca de 117 minutos, com desligamento por ociosidade |
| Custo estimado | de US$ 0,80 a US$ 0,95 | US$ 1,96 |
| `leftovers` depois do `down` | Só a base permanente | Só a base permanente |

Na sessão 7, o primeiro `down` recusou apagar, porque `logs/machine.log` e `logs/shutdown.json` ainda não tinham sido baixados. Depois de um novo `fetch`, ele apagou a sessão. Os 28 cenários passaram na conferência automática, inclusive a da carga nos 58 veículos que a levam. Essa conferência mede a carga contra a caixa que envolve o veículo, e por isso não viu que ela pode ficar um pouco acima da lataria. O detalhe está no changelog da spec.
