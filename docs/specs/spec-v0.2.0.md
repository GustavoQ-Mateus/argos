# Spec v0.2.0, primeiro veículo encontrado

Status: Entregue
Classificação: Post, idealização
Data: 2026-12-17
Revisada em: 2026-12-18, pela ADR 0012, 2026-12-19, pelo papel de acesso à AWS e pela política mínima da máquina, 2026-12-20, pelas ADRs 0013 e 0014, e 2026-12-21, pelo cenário de divulgação e pelas decisões do plano da parte 2, todas sem código escrito na parte afetada. Também em 2026-12-21, com o gerador já escrito, pelo semáforo no cenário de divulgação, pelos tons de cinza e prata e pelo marrom no lugar do amarelo e pela gravação aceita do cenário de divulgação. Em 2026-12-22, pelos dois cenários noturnos mantidos e pela cópia da sessão 7 para o Drive, e pela licença do CARLA escrita como CC-BY, sem versão, e pelas seções do contrato da Epic na atualização 23, e pela exceção para abrir o PR com o CA-13 e o CA-14 registrados como falha
Branch: `feature/primeiro-veiculo`
Depende de: spec 0.1.0 entregue e cota de GPU liberada na AWS

## Objetivo
Encontrar, num vídeo simulado, um SUV com carga no teto a partir de uma frase como "SUV cinza com caixa no teto". O resultado é o vídeo original tocado num player que destaca o veículo e explica o que bateu, o que divergiu e o que não foi observado. A gravação da tela desse player é o vídeo do post de idealização.

A spec também responde cedo ao que pode mudar o resto do projeto: o que o CARLA consegue simular e quanto custa.

## Ordem do trabalho
1. **Parte 1, teste do CARLA.** Sobe a AWS, responde às perguntas da seção 1 e **para**. O autor vê o resultado e decide se segue, usa o plano B ou muda a spec.
2. **Parte 2, o produto.** Gera os cenários, processa, busca, mede e publica.

A parte 2 não começa sem a decisão do autor.

## Escopo
### 1. Teste do CARLA
| Id | Pergunta | Passa se | Se não passar |
|---|---|---|---|
| T-01 | Quanto tempo leva gravar 8 câmeras em 1080p, a 10 quadros por segundo? | Até 5 vezes a duração do cenário | Mede com 4 e 2 câmeras, e o tamanho do cenário do MVP é revisto |
| T-02 | Uma caixa presa ao teto aparece bem, e o SigLIP 2 a distingue do teto vazio? | Acerta 85% em 100 recortes, metade com caixa, com o veículo a partir de 96 pixels de largura | Plano B |
| T-03 | Dá para pôr uma placa fictícia diferente em cada veículo e lê-la a olho de perto? | Funciona em pelo menos 10 modelos | Registra, e a 0.6.0 e a meta de placa do MVP são revistas |
| T-04 | Dá para mudar rodas, fumê, sujeira e adesivos? | Registra quais funcionam e em quais modelos | O roadmap muda |
| T-05 | A mesma semente repete as rotas? | Posição de cada veículo igual, com diferença de até 10 centímetros em todo quadro | Cenário é gravado de uma vez só, sem repetir partes |
| T-06 | As placas que já vêm nos veículos podem ser confundidas com reais? | Nenhuma segue os formatos brasileiros nem identifica um país | O modelo fica fora dos vídeos publicados |

O resultado entra no changelog com imagens de exemplo em `docs/midia/`.

**Plano B.** Se a T-02 falhar, a busca fica em carroceria e cor, como "SUV cinza". Os parecidos passam a diferir do procurado em uma das duas, e a referência de tipo e cor sai da comparação, porque seria o próprio sistema. As demais metas não mudam.

### 2. AWS, em `infra/`
Conforme a ADR 0008:
- Terraform com a máquina g6.2xlarge sob demanda, bucket temporário, permissões mínimas, e estado remoto num bucket próprio;
- um papel da AWS, permanente, que o autor assume a cada sessão para ter credencial temporária. Ele não tem custo e só o usuário do autor pode assumi-lo;
- uma política mínima, permanente e sem custo, só com as ações que o Session Manager exige da máquina. O papel do autor só pode anexá-la, sem criar nem editar políticas;
- imagem oficial do CARLA fixada pelo hash, sem porta aberta para a internet;
- encerramento automático em 6 horas ou após 30 minutos sem trabalho;
- alerta de orçamento de US$ 20 por mês, contando o gasto antes de créditos, para um crédito na conta não esconder o consumo;
- comandos `argos cloud estimate`, `up`, `fetch`, `down` e `leftovers`. O `up` mostra a conta e o custo e só segue com confirmação. O `down` recusa apagar antes de o `fetch` conferir os hashes;
- runbook em `docs/operacao/carla-na-aws.md`.

**Teto de gasto desta spec: US$ 15.** Ao se aproximar dele, o trabalho para e o autor decide.

### 3. Gerador de cenários, no contexto `evaluation`
A definição de cada cenário é um arquivo versionado, e a semente decide o resto.

| Item | Valor |
|---|---|
| Câmera | 1, fixa, 1920x1080, 10 quadros por segundo |
| Duração | 60 segundos |
| Veículos | Pelo menos 12 |
| Procurado | Um Nissan Patrol ou Kia Niro com uma caixa ou mala no teto |
| Parecidos | Pelo menos 2 do mesmo modelo e cor, sem carga, 1 SUV de outra cor com carga e 1 carro da mesma cor que não é SUV |
| Clima e luz | Sol, nublado, chuva e noite, em partes iguais |
| Validação | 8 cenários, para ajustar limites |
| Avaliação | 20 cenários, fixados antes da primeira medição |
| Segunda cópia | Os vídeos e o gabarito da avaliação são copiados pelo autor para uma pasta privada do Google Drive dele, pela ADR 0007, antes da primeira medição |

O gabarito traz, por quadro, a caixa, a identidade, a parte visível, o modelo, a cor e a carga de cada veículo.

**Cenário de divulgação.** Um cenário a mais, só para o vídeo do post. Ele fica fora da validação e da avaliação e não conta em nenhuma meta.

| Item | Valor |
|---|---|
| Câmera | 1, fixa, 1920x1080, 30 quadros por segundo |
| Duração | De 30 a 60 segundos |
| Enquadramento | O procurado ocupa pelo menos 25% da largura do quadro no ponto mais próximo |
| Carga | Caixa ou mala deitada, apoiada no teto |
| Cena | O procurado para no sinal vermelho, com o semáforo no quadro, e segue no verde. Se nenhum cruzamento servir, vale o ponto de rua aprovado na amostra |
| Luz | Dia, sem áreas estouradas ou lavadas |
| Compressão | VP9 no modo de qualidade, e não no de velocidade |

O trabalho segue esta ordem:
1. gerar de 3 a 5 quadros de amostra;
2. o autor aprova o visual;
3. gravar o vídeo inteiro;
4. processar e buscar, com os mesmos modelos e limites da avaliação.

O semáforo vale só para a divulgação. Nos cenários de validação e de avaliação, os veículos não obedecem a sinais, e a câmera fica longe de cruzamentos.

Depois da primeira busca, nenhum limite é ajustado para esse vídeo. Se o sistema errar nele, o erro é registrado, e o autor decide o que publicar.

### 4. Visão, no contexto `vision`
- Leitura do vídeo pelo FFmpeg LGPL como programa à parte, conforme a ADR 0013, e RF-DETR sem ajuste, OC-SORT e formação de passagens, conforme a ADR 0004.
- Comparação dos tamanhos Nano, Small e Medium, e do OC-SORT com o ByteTrack, **só nos cenários de validação**. A avaliação usa a combinação escolhida.
- Até 5 recortes por passagem e o SigLIP 2 para observar carroceria, cor e carga no teto, conforme a ADR 0005. A precisão numérica de cada modelo é escolhida medindo o acerto.
- Índice em SQLite, em `data/`.
- Pesos baixados por comando, com origem, licença e hash no manifesto. O hash é conferido antes de abrir o arquivo.

### 5. Busca, no contexto `matching`
- Vocabulário em português e inglês para tipo, carroceria, cor e carga no teto.
- Cada característica sai como bateu, divergiu ou não observada, com a confiança e o motivo. Parte do texto não reconhecida é mostrada à parte.
- A semelhança do texto inteiro só desempata.
- Comando `argos search "<texto>"`, com a lista de candidatos no terminal e em JSON, com as caixas e identidades de cada passagem.
- Comando `argos play`, uma janela local feita com o `tkinter`, da biblioteca padrão do Python. Ela toca o vídeo original e desenha por cima a caixa, a identidade, a confiança e as três comparações, a partir do JSON da busca. Sem dependência nova. Nenhum comando grava a marcação num vídeo, pela ADR 0012.
- A gravação de tela do `argos play` é o vídeo do post, então ele precisa ficar apresentável:
  - janela de tamanho fixo, no formato do vídeo;
  - nenhum elemento de depuração na tela;
  - fonte legível para quem assiste no celular;
  - caixa e textos com contraste sobre qualquer fundo do vídeo.

### 6. Contrato
`docs/contratos/vision/v1/`, em Protocol Buffers, com as mensagens da ADR 0006 e **todas** as características da visão do produto. Uma característica ainda sem suporte volta como não observada, com esse motivo.

Cada característica observada tem uma lista opcional de regiões, pela ADR 0014. Cada região traz o instante, a caixa, a confiança e qual peça é. Nesta spec a lista volta vazia, o que quer dizer "sem posição", e não "não observada".

O Buf confere estilo e compatibilidade no CI, e o CI falha se os tipos gerados estiverem desatualizados.

### 7. Avaliação
- `argos evaluate` processa os 20 cenários, faz a busca em português e em inglês e compara com o gabarito.
- As mesmas buscas são feitas pelas duas referências simples: só tipo, carroceria e cor, e só a semelhança do texto inteiro.
- Cada execução vai para o MLflow com os campos obrigatórios de geração e de avaliação, e o resumo público entra no repositório em `vision/evaluation-results/`.

### 8. Divulgação
- Vídeo curto e GIF em `docs/midia/`, gravados da tela do `argos play` sobre o cenário de divulgação, sem montagem no resultado. O README e o post dizem que esse cenário foi feito para demonstração e não entra nos números.
- READMEs com o que o projeto já faz, os números medidos, como repetir e a origem dos modelos.
- Vitrine e referências atualizadas.

**Avisos que entram no README nesta spec:**
1. Medir em simulação não prova que o sistema funcionaria numa rua de verdade.
2. Os vídeos são gerados no CARLA, com crédito e licença CC-BY, como o CARLA declara, sem versão.
3. O aviso de uso e de direitos do Unreal Engine, com o texto da seção 7(a) da atualização 22 do contrato da Epic, igual ao da seção 9(a) da atualização 23. Ele também aparece nos créditos do vídeo.
4. A aceleração pela placa de vídeo usa software proprietário da NVIDIA, opcional e não redistribuído pelo projeto, com o link da licença, pela ADR 0013.

O aviso sobre treino fica para a 0.3.0, porque esta spec não treina nada, e o das placas fictícias, para a 0.6.0, com a primeira leitura.

## Fora do escopo
- Treino ou ajuste de modelo, ONNX e DVC, que entram na 0.3.0.
- Van como tipo próprio. Nesta spec ela pode sair como carro ou caminhão, e o relatório mostra isso à parte.
- Leitura de placa, danos, rodas e as demais características.
- Busca entre câmeras, foto, serviço gRPC e painel.
- Borrão, que entra com o primeiro vídeo real, pela ADR 0011.
- Os 30 cenários do MVP.

## Metas
São propostas, ainda sem medição. Depois da aprovação, só mudam em versão nova da spec, antes da avaliação.

Contam os veículos com pelo menos 64 pixels de largura e metade visível. Os menores aparecem no relatório, sem meta. Na busca contam todos os cenários.

| Medida | Meta |
|---|---|
| Busca, veículo certo em primeiro lugar | 16 de 20 cenários, em cada idioma |
| Busca, veículo certo entre os cinco primeiros | 19 de 20 cenários, em cada idioma |
| Detecção de veículo, AP50 | 0,90 |
| Rastreamento, HOTA | 0,70 |
| Passagens partidas ou misturadas | No máximo 10% |
| Carroceria, quando observada | 85% de acerto |
| Cor, quando observada | 85% de acerto |
| Carga no teto, quando observada | 85% de acerto, na média entre com e sem carga |
| Características não observadas | No máximo 20% em cada uma |
| Velocidade na RTX 4060 | Pelo menos 10 quadros por segundo, tempo real para uma câmera |
| Memória de vídeo | Pico de até 7 GB |
| Tempo da busca, sobre vídeo já processado e com os modelos já carregados | Até 2 segundos no p95, em 100 buscas |

O tempo de abertura do `argos search`, que inclui carregar os modelos, é medido e informado à parte, no relatório e no README, sem meta.

A velocidade também é comparada com os 80 quadros por segundo do MVP, que é o alvo das próximas specs e não desta. Vinte cenários são poucos: um erro muda o resultado em 5 pontos, e o README diz o tamanho da amostra.

## Critérios de aceite
| Id | Critério | Como verificar |
|---|---|---|
| CA-01 | As perguntas T-01 a T-06 têm resposta, com evidência, e a decisão do autor está registrada antes da parte 2 | Changelog |
| CA-02 | O custo aparece antes do `up`, que só segue com confirmação | Teste e execução registrada |
| CA-03 | A máquina se encerra sozinha por tempo e por ociosidade | Teste real com limites curtos |
| CA-04 | O `down` recusa apagar se um arquivo não foi baixado ou tem hash diferente | Teste |
| CA-05 | Depois do `down`, só restam o bucket de estado, o alerta de orçamento, o papel de acesso e a política mínima da máquina, que não têm custo | `argos cloud leftovers` |
| CA-06 | O gasto total da spec fica em até US$ 15, com estimado e real no changelog | Console de custos |
| CA-07 | Cada cenário tem vídeo, gabarito e entrada no manifesto, e cumpre a tabela da seção 3 | Teste que lê os 28 cenários |
| CA-08 | Nenhum cenário aparece em mais de um grupo, entre validação, avaliação e divulgação, e o conjunto de avaliação foi fixado em commit anterior à primeira medição | Teste e histórico do git |
| CA-09 | A visão não lê o gabarito | Teste de arquitetura e execução com o gabarito ausente |
| CA-10 | Modelo com hash diferente é recusado | Teste |
| CA-11 | Frases em português e em inglês viram as mesmas características, e o trecho não reconhecido é informado | Teste com pelo menos 20 frases |
| CA-12 | Uma busca com placa ou dano responde não observado, com o motivo "ainda não suportada" | Teste |
| CA-13 | As metas da tabela são atingidas no conjunto de avaliação | `argos evaluate` |
| CA-14 | A busca coloca o veículo certo em primeiro lugar em mais cenários que cada referência simples | `argos evaluate` |
| CA-15 | Repetir a avaliação dá a mesma ordem de candidatos e as mesmas métricas de acerto | Duas execuções comparadas |
| CA-16 | O contrato passa no Buf, e o JSON da busca é válido por ele. A região de cada característica é opcional, e um resultado sem região é válido | CI e teste |
| CA-17 | Nenhuma placa do gabarito aparece em log, erro, MLflow ou resumo público. Se a T-03 não permitir placa própria, o teste usa uma placa de exemplo na busca | Teste |
| CA-18 | A gravação de tela publicada mostra o player com o veículo destacado, a confiança e as três comparações, sem placa que pareça real. O player cumpre os requisitos de apresentação da seção 5: janela fixa no formato do vídeo, sem elementos de depuração, fonte legível no celular e contraste sobre qualquer fundo. Nenhum arquivo de vídeo gerado pelo Argos tem marcação gravada nos quadros | Revisão do autor, quadro a quadro, e teste que confere que nenhum comando grava vídeo com marcação |
| CA-19 | O README tem os quatro avisos, os números com o tamanho da amostra e o caminho do resumo que os comprova | Revisão no PR |
| CA-20 | A verificação completa passa, e o PR está com todos os checks verdes | Comandos e página do PR |
| CA-21 | O cenário de divulgação cumpre a tabela da seção 3, o autor aprovou as amostras antes da gravação, e o resultado usa os mesmos modelos e limites da avaliação | Teste, histórico do git e revisão do autor |

**Se uma meta não for atingida**, o resultado é registrado como está, e o autor decide entre corrigir, escrever uma versão nova da spec ou aceitar por escrito. A avaliação não é repetida com limites ajustados sobre ela.

## Dependências novas
| Dependência | Uso | Licença |
|---|---|---|
| `rfdetr` e `trackers` | Detecção e rastreamento | Apache-2.0 |
| `supervision` | Exigida pelo `rfdetr` e pelo `trackers`. Fica abaixo da 0.30.0, e o `trackers` abaixo da 2.7.0, porque as versões seguintes trazem o `av`, com partes GPL, contra a ADR 0013 | MIT |
| `opencv-python`, no grupo `gpu` | Exigida pelo `trackers`. O Argos não lê vídeo por ela | Apache-2.0, com FFmpeg e Qt em LGPL dentro do pacote |
| `torch` e `torchvision` | Execução dos modelos | BSD-3-Clause |
| Bibliotecas CUDA da NVIDIA, trazidas pelo `torch` no grupo `gpu` | Execução na placa de vídeo | Proprietária da NVIDIA, aceita só como execução opcional e não redistribuída, pela ADR 0013 |
| `transformers` | SigLIP 2 | Apache-2.0 |
| FFmpeg LGPL, versões para Windows e Linux | Leitura de vídeo e gravação do T-01, como programa à parte, fixado pelo hash e baixado por comando, pela ADR 0013 | LGPL, com o `libvpx` em BSD-3-Clause |
| `numpy` | Comparação de vetores | BSD-3-Clause |
| `protobuf` e `grpcio-tools` | Tipos do contrato | BSD-3-Clause e Apache-2.0 |
| `carla` | Só no gerador, em grupo separado | MIT |
| Buf e Terraform | Ferramentas executadas à parte | Apache-2.0 e BUSL-1.1 |

As bibliotecas de GPU ficam num grupo próprio do `uv`. O CI roda os testes de unidade com falsos controlados nas portas. Os testes com modelos reais levam o marcador `integration` e rodam na máquina do autor.

## Impacto em contrato e schema
- Novo: `docs/contratos/vision/v1/`, primeira versão.
- O manifesto de dados passa a usar os campos de cenário, semente e uso, já previstos na 0.1.0.
- Novo esquema do índice em SQLite, com versão gravada no arquivo.
- O glossário ganha o termo carroceria, `body_style`.

## Impacto em segurança
Entram as mitigações P-03, P-04, P-07, C-02, C-04, L-04 e N-01 a N-05 do modelo de ameaças, que é atualizado com os arquivos e testes. A P-04 traz ao README e à saída da linha de comando o aviso de que o projeto não é para uso real.

## O que observar
- Gasto e máquina ligada, pelo `argos cloud leftovers` ao fim de cada sessão.
- Tempo por etapa do processamento, para saber o que otimizar na 0.3.0.
- Acerto separado por clima e luz.

## Verificação
A verificação da 0.1.0, mais:
```
uv run pytest -m integration
uv run argos evaluate
buf lint
buf format --diff --exit-code
terraform -chdir=infra fmt -check -recursive
terraform -chdir=infra validate
```
O fluxo real: buscar "SUV cinza com caixa no teto" num cenário de avaliação, conferir o vídeo e repetir em inglês.

## Ações do autor
1. Entrar na AWS com sessão temporária antes de cada sessão de geração.
2. Confirmar o custo de cada `up`.
3. Decidir depois da parte 1.
4. Conferir quadro a quadro o vídeo antes de publicar.

## Changelog
Entrega preparada em 2026-12-22. O fechamento, com o resultado de cada critério, está no fim desta seção.

### 2026-12-21, decisão do autor depois da parte 1
A parte 2 segue com a carga no teto, sem o plano B. O detalhe de cada teste está em `docs/relatorio-0.2.0-parte1-carla.md`.

| Teste | Resultado | Decisão |
|---|---|---|
| T-01 | 8 câmeras: 7,82 vezes a duração do cenário. 4 câmeras: 1,53 vez | Não afeta esta spec, que usa uma câmera. O tamanho do cenário do MVP é revisto antes da 1.0.0 |
| T-02 | 87 de 96 recortes certos, 90,6%. Dois pares foram excluídos antes da classificação, porque saíram sem o veículo. Com os 100, 91% | Aceito com 96 recortes, sem repetir. Outras cargas, deitadas, são testadas nas amostras da parte 2 |
| T-03 | Placa própria em 0 de 18 modelos | Fica para a 0.6.0. O CA-17 usa uma placa de exemplo na busca |
| T-04 | Rodas, fumê, sujeira e adesivos em 0 de 18 modelos | Fora dos cenários desta spec |
| T-05 | Diferença de 0,000 m com a mesma semente | Cenários são repetidos pela semente |
| T-06 | 1 modelo reprovado e 2 sem como julgar | `taxi.ford`, `audi.tt` e `mercedes.ccc` ficam fora dos cenários. Os dois últimos podem voltar depois de novas fotos |

Gasto estimado da parte 1: cerca de US$ 4,62. O valor real entra quando o console de custos o mostrar.

### 2026-12-21, decisões do autor depois das amostras
- O cenário de divulgação mostra o procurado parado no semáforo. A segunda opção é o ponto de rua da amostra `b` da sessão de conferência.
- A pintura cinza passa a (125, 125, 125) e a prata a (200, 205, 215). Nas fotos de calibração, o cinza anterior ficava perto do preto. Com os novos valores, preto, cinza, prata e branco ficam mais separados. A troca vem antes da fixação do conjunto de avaliação.
- O amarelo sai da pintura dos veículos. Nas fotos de calibração, ele ficava bege ou verde-limão claro. Cada veículo amarelo passa a marrom (150, 85, 35), na mesma posição, e os outros veículos dos planos não mudam. O laranja também foi fotografado e ficou cor de tijolo, perto do vermelho, por isso não entrou. A troca vem antes da fixação do conjunto de avaliação.
- A parada A fica com as amostras `a`, `b`, `d` e `e`. A amostra `c` foi recusada porque, no único cruzamento que serviria, galhos e um poste tapam o carro ou o semáforo em todos os ângulos.
- O cenário de divulgação da sessão 7 foi aceito pelo autor. O gerador o recusou só porque mediria 323 posições de veículos sozinhos, acima do teto de 100. Essa medição define quais veículos contam nas métricas, e o cenário de divulgação não entra em métrica nenhuma. O vídeo, a carga e o semáforo estão corretos. O cenário de divulgação deixa de exigir essa medição, e o relatório dele registra que ela não foi feita.

### 2026-12-22, decisão do autor antes de fixar o conjunto de avaliação
- Os noturnos `val04` e `eval20` ficam como estão. Eles saíram bem mais escuros que os outros noturnos, mas os dados ainda marcam o procurado como visível em 39 e 24 quadros. Esse é o caso difícil que a avaliação deve medir.
- A sessão 7 inteira foi copiada para o Drive privado do autor antes da primeira medição. O conjunto de avaliação, de `eval01` a `eval20`, é fixado em commit logo depois.

### 2026-12-22, decisão do autor sobre a licença do CARLA
- O README e o LICENSE do CARLA dizem só "CC-BY", sem versão. A spec, a ADR 0003 e as referências diziam "CC-BY 4.0" sem fonte para a versão. Passa a valer "CC-BY", como a fonte declara, na spec, na ADR 0003, nas referências, na tela de créditos e no manifesto de dados.

### 2026-12-22, decisão do autor sobre o contrato da Epic
- O texto dos dois avisos foi conferido na atualização 22, seção 7(a), e na 23, a atual, seção 9(a). É o mesmo nas duas. Nenhuma exige logo nem autoriza o uso dos logos da Epic, então os créditos levam só texto.
- A ADR 0007 e as referências passam a citar as seções da atualização 23. A decisão da ADR não muda.

### 2026-12-22, decisão do autor depois da avaliação oficial
- A avaliação oficial rodou uma vez, no commit `36d7592`, com o resumo em `vision/evaluation-results/evaluation-36d759294c14.json`. As duas execuções deram a mesma ordem e as mesmas métricas de acerto. As metas não mudam, e nada é ajustado para rodar de novo, porque o conjunto de avaliação já foi visto.
- O CA-13 falha em cinco metas: carroceria com 81,2%, cor com 62,8% e carga no teto com 72,9%, todas com meta de 85%, cor não observada em 24,1%, com máximo de 20%, e veículo certo em primeiro lugar em português em 15 de 20, com meta de 16.
- O CA-14 falha: a busca acerta o primeiro lugar em 15 cenários em português e 16 em inglês, e a referência que usa só a semelhança do texto acerta 16 em cada idioma.
- A taxa de passagens partidas ou misturadas saiu como 100% no resumo por erro de cálculo. A conta juntou os 20 cenários, e os nomes dos veículos se repetem entre eles. Contada por cenário, como na validação, sobre os índices gravados pela própria avaliação, são 17 passagens em 281, ou 6,0%, dentro da meta de 10%. O código é corrigido com um teste que reproduz o erro. O resumo original fica como saiu, e o valor certo entra num arquivo de correção à parte, sem repetir a avaliação.
- O autor aceita entregar a 0.2.0 com o CA-13 e o CA-14 registrados como falha. É uma exceção, só desta spec, à regra da seção 15 do `AGENTS.md` de não abrir PR com critério que falhou. O README e a vitrine mostram as falhas junto com os acertos. O treino próprio das características é o escopo da 0.3.0.

### 2026-12-22, decisão do autor sobre o visual do player
- O autor escolheu o visual do `argos play` num protótipo, antes do código. O painel sobre o vídeo dá lugar a uma tela de central de monitoramento: o vídeo com as caixas, uma coluna à direita e uma linha do tempo embaixo. A janela continua fixa em 1920x1080 ou 1600x900, e o vídeo ocupa parte dela, na mesma proporção.
- A coluna mostra os veículos em cena. Quando o procurado aparece, ela mostra também o alerta, a foto recortada do vídeo, o texto da denúncia, que é a frase da busca, a confiança e as três comparações.
- Todos os veículos detectados ganham caixa e etiqueta com tipo e cor. O procurado se distingue pela cor da caixa e pelo painel. A confiança sai da caixa e fica só no painel.
- A característica não observada aparece na tela como "Não confirmada". O resultado da busca, o contrato e os JSONs não mudam.
- As letras da coluna ficam menores que as do painel anterior. O autor aceita que elas sejam difíceis de ler no celular em pé. A fonte legível no celular, pedida na seção 5 e no CA-18, passa a ser conferida com o celular deitado.
- A mudança é só de apresentação e não toca em busca, modelo, frase ou limite.

### 2026-12-22, carga acima do teto nos vídeos
- O autor viu que a mala do cenário de divulgação flutua um pouco acima do teto. O mesmo foi visto a olho em `val01` e `val07`. A entrada de 2026-12-21 dizia que a carga do cenário de divulgação estava correta, e esta entrada a corrige.
- Causa: `vision/src/argos/evaluation/domain/roof.py` apoia a carga no topo da caixa que envolve o veículo, e não na lataria. A trava do gerador mede contra a mesma caixa, por isso aprovou os cenários. O mesmo gerador fez os 20 cenários de avaliação.
- O recorte que o SigLIP 2 lê, em `vision/src/argos/vision/domain/crops.py`, segue a caixa do detector, que pode deixar a carga de fora. No cenário de divulgação, ela deixa.
- O peso de cada causa no acerto da carga não foi medido. A avaliação não é repetida, e nada é ajustado nesta spec.
- A correção entra na 0.3.0, antes de gerar o conjunto de treino, e está no roadmap: a carga é apoiada na lataria, com conferência pela imagem, e o recorte passa a incluir o espaço acima do teto.

### 2026-12-22, fechamento
O autor aprovou os dois vídeos, em português e em inglês, e pediu o encerramento da spec. Handoffs em `docs/handoff-0.2.0-parte1-carla.md` e `docs/handoff-0.2.0-parte2-produto.md`, e relatórios em `docs/relatorio-0.2.0-*.md`.

**O que entrou**
- `infra/` e `argos cloud`: máquina com GPU na AWS por sessão, com custo confirmado, encerramento automático e limpeza conferida.
- Contexto `evaluation`: gerador de cenários do CARLA, 8 cenários de validação, 20 de avaliação e 1 de divulgação, escolha dos limites na validação e `argos evaluate`.
- Contexto `vision`: leitura do vídeo pelo FFmpeg LGPL, RF-DETR Small, ByteTrack, passagens, recortes, SigLIP 2 e índice em SQLite.
- Contexto `matching`: vocabulário em português e inglês, comparação por característica e `argos search`.
- `argos play`: tela de monitoramento em `tkinter`, com alerta, foto, comparações, linha do tempo e créditos.
- `docs/contratos/vision/v1/`, conferido pelo Buf no CI, ADRs 0013 e 0014, modelo de ameaças, runbook, READMEs, vitrine e referências.
- `docs/midia/`: vídeo e GIF do player nos dois idiomas. O vídeo do repositório é a gravação de tela inteira, recomprimida a 30 quadros por segundo para ficar menor. O GIF é um trecho contínuo de 9 segundos.

**Resultado no cenário de divulgação.** Com os mesmos modelos e limites da avaliação, o procurado ficou em primeiro entre 19 candidatos nos dois idiomas, com 0,49 de confiança. Carroceria e cor bateram, e a carga no teto saiu como não observada. O autor decidiu publicar assim.

**Gasto na AWS, estimado pelos horários a US$ 1,00 por hora**

| Sessões | Estimado |
|---|---|
| Parte 1, cinco sessões | US$ 4,62 |
| Parte 2, sessão 6 | US$ 0,53 |
| Parte 2, sessão de conferência | US$ 0,70 |
| Parte 2, sessão curta | de US$ 0,80 a US$ 0,95 |
| Parte 2, sessão 7 | US$ 1,96 |
| Total | cerca de US$ 8,70, de um teto de US$ 15 |

O valor real, informado pelo autor em 2026-12-22, foi de cerca de US$ 9.

**Verificação dos critérios**

| Id | Resultado | Evidência |
|---|---|---|
| CA-01 | Passou | T-01 a T-06 respondidas em `docs/relatorio-0.2.0-parte1-carla.md`, com a decisão do autor de 2026-12-21 neste changelog |
| CA-02 | Passou | `tests/cli/test_cloud_commands.py` e execução real registrada no relatório da parte 1 |
| CA-03 | Passou | Duas sessões reais: `shutdown.json` com `idle` na primeira e `max_time` na segunda |
| CA-04 | Passou | `tests/platform/cloud/test_fetch_and_down.py`. Na sessão 7, o `down` recusou de verdade até os dois últimos logs serem baixados |
| CA-05 | Passou | `argos cloud leftovers` depois do `down` da sessão 7, a última, em 2026-12-21 às 23h26: só o bucket de estado, o papel, a política mínima e o orçamento |
| CA-06 | Passou | Estimado em cerca de US$ 8,70 e real em cerca de US$ 9, informado pelo autor em 2026-12-22. Teto de US$ 15 |
| CA-07 | Passou com ressalva | `tests/evaluation/generator/test_definitions.py` e `test_evaluation_set.py`, e conferência dos 28 cenários na sessão 7. Ressalva: a carga pode aparecer um pouco acima do teto |
| CA-08 | Passou | `test_no_scenario_appears_in_more_than_one_group`. Conjunto fixado em `67082d8`, às 0h46 de 2026-12-22, antes da avaliação oficial, publicada em `5f6b0b2`, às 9h37 |
| CA-09 | Passou | `tests/architecture/test_import_rules.py` e `tests/vision/test_without_ground_truth.py` |
| CA-10 | Passou | `tests/platform/test_models.py`, com arquivo trocado no download e no disco |
| CA-11 | Passou | `tests/matching/test_vocabulary.py`, com 26 pares de frases em português e inglês e casos de trecho não reconhecido |
| CA-12 | Passou | `tests/matching/test_search_contract.py`, com placa e com dano |
| CA-13 | **Falhou**, aceito por exceção | Cinco metas não atingidas: primeiro lugar em português, carroceria, cor, carga no teto e cor não observada. `vision/evaluation-results/evaluation-36d759294c14.json` |
| CA-14 | **Falhou**, aceito por exceção | Contra a referência só pelo texto, empate em inglês, 16 a 16, e derrota em português, 15 a 16 |
| CA-15 | Passou | Duas execuções com a mesma ordem de candidatos e as mesmas métricas de acerto |
| CA-16 | Passou | `tests/contract/test_search_result_json.py`, `tests/repository/test_generated_contract.py` e `buf lint` e `buf format`, nesta máquina e no CI do PR. A comparação com a versão anterior não tinha com o que comparar, porque a `main` ainda não tinha contrato |
| CA-17 | Passou | `tests/evaluation/assessment/test_evaluate.py` e `tests/cli/test_search_command.py`, com placa de exemplo, porque a T-03 não permitiu placa própria |
| CA-18 | Passou | Os dois vídeos revistos por completo e aprovados pelo autor em 2026-12-22, e `tests/cli/test_player_never_records.py` |
| CA-19 | Passou | Os quatro avisos, os números com o tamanho da amostra e o caminho do resumo estão nos dois READMEs, revistos no PR #6 |
| CA-20 | Passou | No Windows, com o grupo `gpu`: `ruff format` e `ruff check` limpos, `pyright` sem erros, 2198 testes passando e 2 pulados conhecidos, com os de integração incluídos, 84% de cobertura, licenças aceitas, Buf e Terraform limpos. O `argos evaluate` não foi rodado de novo, pela regra da avaliação única. No PR #6, os sete checks verdes em `ff6dded`, o último commit de código, com 2133 testes passando e 41 pulados no Linux, que não tem os modelos, a tela nem os vídeos. Depois dele só mudou documentação, e o merge exige os checks verdes de novo |
| CA-21 | Passou com ressalva | `tests/evaluation/generator/test_acceptance.py`, amostras aprovadas pelo autor em 2026-12-21 e mesmos modelos e limites da avaliação. Ressalva: a tabela da seção 3 pede a carga apoiada no teto, e ela flutua um pouco |

**Fluxo real.** "SUV cinza com caixa no teto" e "gray SUV with a box on the roof" foram buscadas pela linha de comando no `eval09`, o cenário de avaliação em que o procurado é cinza, sobre o índice gravado pela avaliação oficial, sem processar de novo. O procurado, `vehicle-04`, ficou em primeiro nos dois idiomas, com 0,85 de confiança e as três características confirmadas. A busca foi repetida depois das correções da revisão, com o mesmo resultado, e as duas do cenário de divulgação saíram idênticas às do vídeo publicado. O player foi conferido só no cenário de divulgação.

**Commits citados.** Os commits citados nesta spec e nos relatórios estão no histórico do [PR #6](https://github.com/GustavoQ-Mateus/argos/pull/6), porque o merge por squash junta todos em um só na `main`.

**Entrega.** O autor autorizou o PR e o merge em 2026-12-22, com as ressalvas do CA-07 e do CA-21 à vista. As metas não atingidas voltam a ser perseguidas nas próximas specs.

### 2026-12-22, revisão do código antes do PR
- O `/code-review` da branch achou 11 problemas. Dez foram corrigidos, com o pedido em `docs/handoff-0.2.0-parte3-revisao.md` e o resultado em `docs/relatorio-0.2.0-parte3-fechamento.md`. Nenhum muda modelo, limite, frase ou número da avaliação.
- Limitação registrada: o gabarito marca a única van do catálogo, a Mercedes Sprinter, como carro. São 9 no conjunto de avaliação. Por isso o relatório à parte sobre vans, previsto em "Fora do escopo", saiu vazio no resumo, e cada uma conta como acerto quando é lida como carro. O tipo não tem meta de acerto. O gabarito não muda, porque o conjunto já foi medido, e a van ganha tipo próprio na 0.3.0.
- O CI do PR mostrou mais três pontos, também corrigidos: um alerta do CodeQL num teste, testes que só falhavam no Linux e um defeito do produto, em que a mensagem de tempo esgotado perdia a saída normal do comando.
- As quatro exceções do Trivy, em `infra/main.tf` e `infra/base/main.tf`, foram aprovadas pelo autor, com o motivo em N-04 e N-05 do modelo de ameaças.
- Limitações que ficaram: uma placa antiga cujas letras formam uma palavra comum, como "rua 1234", não é mascarada quando vem com espaço e sem "placa" antes. No sentido contrário, três letras seguidas de um ano, como "gol 2015", são lidas como placa. Um índice com SQLite válido e um valor inválido dentro ainda termina em erro sem mensagem própria.
- Não verificado: o `argos cloud` corrigido só rodou contra a nuvem falsa, e o custo do novo limite de leitura não foi medido num vídeo longo.
