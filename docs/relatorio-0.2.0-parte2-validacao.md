# Relatório da sessão, spec 0.2.0, parte 2, validação dos modelos e dos limites (parada C)

Implementadora 3. Tudo aqui foi medido só nos cenários `val01` a `val08`. Nenhum arquivo de `eval01` a `eval20` nem do `showcase01` foi aberto. Os vídeos de depuração antigos (`session-20261221T222441Z`) não entraram em nenhuma escolha. Os números finais são os da **segunda passagem** (refação sobre o detector escolhido, seção "As duas passagens"). Os números são da validação, com amostra pequena (8 cenários, 112 veículos, 16 com carga no teto, todos carros). O número oficial é o da avaliação.

## O que foi entregue
| Commit | Conteúdo |
|---|---|
| 93f31a4 | Pré-registro: `vision/validation-plan.json` e `docs/validacao-0.2.0-pre-registro.md` |
| 291284a | Métricas no domínio: AP50, HOTA, trocas de identidade, fragmentação |
| 22748c8 | Qualidade das passagens e pontuação das características |
| 9d3528d | Regras de seleção, com teste que compara as constantes com o plano |
| 32cca47 | Barreira de cenários (só `val01` a `val08`) e leitura do gabarito |
| 0ace766 | SigLIP 2: frases em minúsculas, frases e leitura de embeddings trocáveis |
| afb6dfa | Montagem dos modelos movida para `vision`, detector que repete uma gravação |
| e3d1f27 | Gravação, rastreio, variantes de recorte e leituras |
| 6a3a2aa | Leitor do plano e etapas da seleção |
| 3bb6c48 | Executor, saídas, comando `argos validate-models`, `"validation"` em `RUN_TYPES` |
| 924c827 | Opção `--refit-from` (mantém um detector escolhido), resultado por grupo e por verdade no resumo |

`validate-models` é uma ferramenta de validação, não uma função do produto.

## As duas passagens
A ordem do pré-registro põe a precisão do detector (que depende das características) depois da formação, dos recortes e das frases. Por isso a **primeira passagem** (commit 3bb6c4837c22) escolheu o rastreador, a formação, os recortes e as frases sobre as detecções `fp16` do small, e só então a regra (b) devolveu o detector a `fp32`. A orquestradora decidiu refazer, pelas mesmas regras pré-registradas, as etapas depois do detector sobre as gravações `fp32` do small. Não é um ajuste: é aplicar as regras ao detector que de fato foi escolhido. O resultado da refação é o final, qualquer que seja, e não se escolhe entre as duas.

A **segunda passagem** (commit **924c827f213be0c578a6b5330b78a45eaa99e429**, comando `validate-models --refit-from validation-results/summary-first-pass.json`) manteve o detector (small, `fp32`, com os valores medidos na primeira passagem), e repetiu rastreador, formação, recortes, frases, precisão do SigLIP 2, confiança e medida final. Rodou das 05:45 às 05:59 UTC, cerca de 14 minutos.

Resultado: **as escolhas não mudaram**. Rastreador, formação, recortes, precisão do SigLIP, frases e limites de confiança saíram os mesmos. O que mudou foi o acerto da carroceria com as frases novas (0,7532 na primeira passagem, 0,7792 na segunda), pois a primeira mediu sobre detecções `fp16`. Os números deste relatório são os da segunda passagem. Os da primeira ficam em `vision/validation-results/summary-first-pass.json`.

No MLflow as duas passagens ficam no experimento `argos`, tipo `validation`: as 97 execuções da primeira levam a etiqueta `argos.pass` = `first` e uma nota com a explicação da ordem; as 89 da segunda levam `argos.pass` = `refit` e o parâmetro `pass`. A segunda não repete o detector (6 execuções), por isso tem 89.

## Como a medição foi feita
- Cada passagem rodou de uma cópia limpa (`git worktree`) do commit indicado, com `git_dirty` falso, mesmo ambiente virtual, `PYTHONPATH` na cópia e `ARGOS_DATA_DIR` absoluto. As duas cópias foram removidas com `git worktree remove`, e a lista de worktrees confirma.
- Primeira passagem: das 05:02 às 05:31 UTC, cerca de 31 minutos (a estimativa era de 1,5 a 2,5 h).
- Máquina: RTX 4060 Laptop, 8188 MiB, com cerca de 1,2 GB já em uso por processos de janela do Windows antes de começar.
- Execuções no MLflow, por etapa, na primeira passagem: detector 6, rastreador 2, recortes 48, frases 6, precisão do SigLIP 2, características do detector 2, confiança 28, final 3. A etapa fica no parâmetro `stage`.
- As gravações do detector (limiar 0,05) ficam em `data/validation/recordings`, fora do git.

### Interpretações do pré-registro, feitas antes de qualquer medição e aceitas pela orquestradora
- (a) O HOTA do detector é o melhor HOTA entre os dois rastreadores para aquele detector. O rastreador é escolhido depois, com o detector já escolhido.
- (b) Precisão do RF-DETR: a primeira etapa decide `fp16` ou `fp32` só pelo AP50 (perda de até 0,005). A cláusula das características é conferida na combinação final. Se `fp16` piora alguma característica, o detector volta a `fp32` e a velocidade e a memória são as já medidas para `fp32`. A precisão do SigLIP usa a regra completa depois dos recortes.
- (c) No desempate de rastreador, a taxa de passagens ruins de cada um usa a melhor formação da grade de 12.
- (d) A eliminatória do detector (pelo menos 10 quadros por segundo, no máximo 7 GB) é checada em dois passos. Na seleção, fluxo parcial ao vivo (leitura, detecção, OC-SORT, limiar 0,5, SigLIP carregado só para contar a memória) nos 8 cenários. Na checagem final, fluxo completo com os limites escolhidos, 3 repetições. Falha na final é reportada, não reajustada.
- Detalhes de medição: um lote de aquecimento fica fora do tempo; o fps é o total de quadros sobre o tempo de parede; velocidade e memória nunca saem das gravações a 0,05; a memória é o pico de `torch.cuda.max_memory_allocated`.
- Trocas de identidade e fragmentação usam o pareamento por IoU 0,5 do HOTA. Caixas do rastreador sobre região ignorada são removidas, como no MOT17.
- Carroceria é medida só em carros. Vans não existem na amostra (não há van no gabarito).

## Resultado por etapa

### 1. Detector (tamanho e precisão)
AP50 com limiar de gravação 0,05 e IoU 0,5, HOTA o melhor dos dois rastreadores, velocidade no fluxo parcial a 0,5.

| Tamanho | Precisão | AP50 | HOTA | Quadros/s | Memória (GB) |
|---|---|---|---|---|---|
| nano | fp16 | 0,9367 | 0,7850 | 89,6 | 1,74 |
| nano | fp32 | 0,9366 | 0,7853 | 81,8 | 1,74 |
| small | fp16 | 0,9581 | 0,8289 | 78,2 | 1,78 |
| small | fp32 | 0,9581 | 0,8297 | 61,2 | 1,84 |
| medium | fp16 | 0,9581 | 0,8363 | 69,8 | 1,86 |
| medium | fp32 | 0,9579 | 0,8365 | 49,7 | 1,93 |

- Precisão por AP50 (perda máxima 0,005): `fp16` aceito nos três tamanhos (a perda foi de 0,0001 ou menos).
- Tamanho: todos passam a eliminatória. O AP50 do nano fica 0,02 abaixo do small e do medium, fora da margem de 0,01, e sai. Small e medium empatam no AP50 (0,9581) e no HOTA (diferença de 0,007, dentro da margem de 0,01). Vence o mais rápido: **small**.
- Conferência das características na combinação final (regra (b), primeira passagem): com `fp16` a carroceria caiu de 0,7792 para 0,7532, e as outras três ficaram iguais. Pela regra, o detector **voltou a fp32**. Escolhido: **RF-DETR small, fp32**, AP50 0,9581, HOTA 0,8297, 61,2 quadros/s no fluxo parcial.

### 2. Rastreador
Segunda passagem, com small `fp32`. Na primeira passagem, com `fp16`, os HOTA foram 0,7254 e 0,8289, DetA 0,6813 e 0,8038, AssA 0,7727 e 0,8552, 136 fragmentações nos dois, e as mesmas trocas e taxas.

| Rastreador | HOTA | DetA | AssA | Trocas de identidade | Fragmentações | Passagens ruins, melhor formação |
|---|---|---|---|---|---|---|
| OC-SORT | 0,7264 | sem registro | sem registro | 6 | sem registro | 9,4% |
| ByteTrack | 0,8297 | sem registro | sem registro | 3 | sem registro | 1,8% |

Diferença de HOTA de 0,10, muito fora da margem de 0,01. Escolhido: **ByteTrack**, com os parâmetros padrão da biblioteca (sem ajuste).

### 3. Formação das passagens
Taxa de passagens ruins (partidas ou misturadas) e passagens com identidade principal.

| Atraso para fechar (s) | Mínimo de quadros | Ruins | Com identidade |
|---|---|---|---|
| 0,5 | 3 | 7,1% | 112 |
| 0,5 | 5 | 7,3% | 110 |
| 0,5 | 10 | 3,8% | 106 |
| 1 | 3 | 1,83% | 109 |
| 1 | 5 | 1,87% | 107 |
| 1 | 10 | 1,90% | 105 |
| 2 | 3 | 1,83% | 109 |
| 2 | 5 | 1,87% | 107 |
| 2 | 10 | 1,90% | 105 |
| 3 | 3 | 1,83% | 109 |
| 3 | 5 | 1,87% | 107 |
| 3 | 10 | 1,90% | 105 |

Regra: menor taxa de ruins, depois mais passagens com identidade, depois os menores valores. Escolhido: **`track_close_delay_seconds` 1, `min_track_frames` 3**, com 2 passagens ruins em 109 (1,83%). A partir de 1 s o atraso deixa de importar nesta amostra (a taxa é igual para 1, 2 e 3 s).

### 4. Recortes (48 combinações)
Acerto das quatro características sobre as passagens contadas, sem confiança aplicada; passagem sem recorte conta como erro. O melhor foi 0,7560 e o pior 0,7294 (0,7268 na primeira passagem), uma faixa de 0,03. Seis combinações ficam dentro da margem de 0,01 do melhor. Desempate: valores maiores. Escolhido: **`border_margin_pixels` 32, `min_crop_width_pixels` 96, `min_crop_interval_seconds` 0,5** (0,7480).

Os recortes importam pouco nesta amostra. Na primeira passagem, o intervalo de 0,5 s foi o melhor nas três larguras (faixa 0,7374 a 0,7560), contra 0,7347 a 0,7427 para 0,2 s e 0,7268 a 0,7374 para 1 s.

### 5. Frases do SigLIP 2
Acerto da característica com os limites de recorte já escolhidos (carga em média balanceada).

| Característica | Candidata 0 (atual) | Candidata 1 | Escolhida |
|---|---|---|---|
| Carroceria | 0,7013 | 0,7792 (primeira passagem: 0,7532) | 1 |
| Cor | 0,5488 | 0,5122 | 0 (atual) |
| Carga | 0,7362 | 0,5312 | 0 (atual) |

Frases escolhidas para a carroceria: "an SUV", "a hatchback", "a sedan", "a coupe", "a station wagon". As de cor e de carga continuam as atuais ("a photo of a <cor> car", "a car with a box on the roof", "a car with an empty roof"). As frases escolhidas da carroceria foram levadas para `PHRASES` em `siglip_observer.py` depois desta medição (commit à parte).

### 6. Precisão do SigLIP 2
Acertos idênticos em `fp16` e em `fp32` nas quatro características (tipo 0,9083, carroceria 0,7792, cor 0,5488, carga 0,7362). Pela regra, **fp16**.

### 7. Limites de confiança
Regra: menor valor com acerto observado de pelo menos 0,85 e não observado de no máximo 0,2. Se nenhum alcança, o maior acerto entre os que têm não observado até 0,2, registrado como "meta não alcançada na validação".

| Característica | Valor | Acerto quando observada | Não observada | Meta de acerto |
|---|---|---|---|---|
| Tipo | 0,3 | 0,908 | 0% | alcançada |
| Carroceria | 0,3 | 0,781 | 5,2% | não alcançada |
| Cor | 0,5 | 0,618 | 17,1% | não alcançada |
| Carga | 0,6 | 0,739 | 11,0% | não alcançada |

Curvas completas em `vision/validation-results/summary.json` e no MLflow. Para a carroceria, só 0,3 respeita o teto de não observadas (0,4 já dá 27%). Para a cor, 0,5 é o último valor dentro do teto (17,1%), e 0,6 já dá 36,6%. Para chegar a 85% de acerto seria preciso subir muito o limite: na carroceria, 0,4 dá 87,5% de acerto com 27,3% não observadas, e na cor, 0,8 dá 83,3% com 63,4% não observadas e 0,9 dá 85,7% com 82,9%. Os dois tetos da meta (acerto de 85% e no máximo 20% não observadas) não fecham juntos com estes modelos e estas frases.

### 8. Medida final com os limites escolhidos
Fluxo completo (`process_video` com os modelos reais, SigLIP em `fp16`), 8 cenários, 4800 quadros, 3 repetições.

| Repetição | Quadros/s | Pico de memória (GB) | Passagens |
|---|---|---|---|
| 1 | 57,4 | 3,29 | 110 |
| 2 | 57,1 | 3,29 | 110 |
| 3 | 56,8 | 3,29 | 110 |

Variação entre repetições de 1% no tempo. Na primeira passagem foram 57,1, 56,2 e 56,0 quadros/s. O número de passagens do fluxo real (110) é igual ao do caminho da seleção com os mesmos limites, o que confere a equivalência entre os dois caminhos. O teste de integração (`test_live_against_recording.py`) confere que o detector ao vivo a 0,5 é igual à gravação a 0,05 filtrada com "maior que 0,5".

## Características com os limites escolhidos
Calculado pelo próprio `validate-models` na segunda passagem (detector small `fp32`, ByteTrack, limites escolhidos, SigLIP `fp16`, frases escolhidas) e gravado em `vision/validation-results/summary.json`, em `by_group`, `by_group_without_confidence` e `by_truth`. Acerto quando observada e fração não observada, `n` é o número de passagens com identidade principal (109, das quais 83 carros e 26 veículos grandes).

| Característica | Acerto | Não observada | n |
|---|---|---|---|
| Tipo | 0,908 | 0,0% | 109 |
| Carroceria (carros) | 0,781 | 5,2% | 77 |
| Cor | 0,618 | 17,1% | 82 |
| Carga (média com e sem carga) | 0,739 | 11,0% | 109 |

Por grupo, sem aplicar a confiança escolhida (para ver o modelo puro) e, entre parênteses, com ela:

| Característica | Sol | Nublado | Chuva | Noite | Carro | Grande |
|---|---|---|---|---|---|---|
| Tipo | 0,893 | 0,893 | 0,920 | 0,929 | 0,952 | 0,769 |
| Carroceria | 0,750 (0,737) | 0,905 (0,905) | 0,833 (0,867) | 0,611 (0,611) | 0,779 | sem dado |
| Cor | 0,524 (0,550) | 0,667 (0,765) | 0,636 (0,737) | 0,333 (0,333) | 0,564 (0,631) | 0,250 (0,333), n=4 |
| Carga, média | 0,896 (0,905) | 0,917 (0,952) | 0,679 (0,675) | 0,458 (0,348) | 0,844 (0,833) | 0,231 (0,238) |

Achados (os contadores por verdade vêm das leituras sem a confiança escolhida):
- A cor é o ponto fraco. Prata acerta 0 de 17, azul 5 de 12, cinza 6 de 9 e branco 12 de 16. À noite a cor cai para 0,33.
- A carga erra nos veículos grandes (acerto 0,24): a frase "a car with a box on the roof" vê caixa no teto de caminhão e ônibus. Em carros o acerto é 0,84 (média) e 0,94 (simples). À noite a carga cai para 0,46.
- O tipo erra mais nos veículos grandes (0,77): 5 de 22 caminhões saem errados, 1 de 4 ônibus.
- A carroceria erra mais em cupê (2 de 4), hatchback (0 de 3) e sedã (18 de 26) que em SUV (40 de 44). À noite cai para 0,61.
- A carga tem poucos casos com carga: 16 (11 certos e 5 errados) contra 93 sem carga (73 certos e 20 errados), sem a confiança escolhida.

## Comparação com as metas da spec (validação, não o número oficial)
| Medida | Meta | Na validação | Indício |
|---|---|---|---|
| Detecção AP50 | 0,90 | 0,958 | passa |
| Rastreamento HOTA | 0,70 | 0,830 | passa |
| Passagens partidas ou misturadas | até 10% | 1,83% | passa |
| Carroceria quando observada | 85% | 78,1% | falha |
| Cor quando observada | 85% | 61,8% | falha |
| Carga quando observada (média) | 85% | 73,9% | falha |
| Não observadas, cada uma | até 20% | 5,2%, 17,1%, 11,0%, tipo 0% | passa, mas a cor está perto |
| Velocidade na RTX 4060 | pelo menos 10 quadros/s | 57 | passa |
| Memória de vídeo | até 7 GB | 3,29 | passa |

A meta de acerto de carroceria, cor e carga não fecha junto com o teto de 20% de não observadas com estes modelos e estas frases. A spec diz que, se a meta não for atingida na avaliação, o autor decide entre corrigir, escrever versão nova ou aceitar por escrito. Aqui não há decisão, só o indício.

## Limitações e o que não foi verificado
- **Ordem das etapas.** A precisão do detector só pode ser decidida depois das características, então a primeira passagem escolheu formação, recortes e frases sobre `fp16`. A segunda passagem refez essas etapas sobre `fp32` e não mudou nenhuma escolha. Fica o registro de que a decisão de refazer veio depois de ver o resultado da primeira passagem, mas pela ordem de uma regra pré-registrada e não por um número que não agradou.
- Amostra de 8 cenários, 112 veículos, 16 com carga (todos carros). Um veículo muda o acerto da carga em vários pontos. As grades são grossas de propósito.
- A noite e os veículos grandes têm poucos casos por célula (4 a 28), então os números por grupo são indícios.
- O desempate "tamanho" entre small e medium decidiu pela velocidade com HOTA a 0,007 de distância, dentro da margem pré-registrada.
- Vans não existem na amostra, e a rotina que as separaria nunca foi exercida.
- `validation_runtime.py` e `validate_command.py` (a ligação com os modelos reais, o FFmpeg e o MLflow) não têm teste de unidade e foram verificados pela execução. O caminho completo foi exercitado com os modelos reais em 80 quadros antes da execução longa.
- O tempo de abertura (carregar os modelos) não foi medido aqui.
- Não foi medida a variação de uma execução inteira para outra. As duas passagens coincidem nas escolhas e nas curvas de confiança, o que é um indício de estabilidade, mas não uma medida (as etapas de detector e de confiança dependem das mesmas gravações em cache).

## Incidentes
- **Frases do SigLIP em minúsculas.** O modelo é treinado com texto em minúsculas e o processador não converte. Medi o cosseno entre "A Gray SUV" e "a gray suv" em 0,709 e entre "a photo of an SUV" e "a photo of an suv" em 0,845. O observador passou a converter todo texto para minúsculas (`prepare_text`). O texto das frases do plano não mudou.
- **Índice do git compartilhado.** O `git mv` de `cli/process_run.py` para `vision/assembly.py` ficou no índice e foi levado pelo commit 048d49c da outra sessão. Durante alguns minutos o HEAD teve `process_command.py` importando um módulo que não existia. O commit afb6dfa corrigiu. Desde então só uso caminhos explícitos no `git add` e não deixo nada no índice entre comandos.
- **Escorregão no manifesto.** Um filtro `'val01' in json.dumps(e)` casou com `eval01` e imprimiu uma entrada do manifesto (caminho, hash, semente: só metadados). Nenhum arquivo de cenário foi aberto, então a regra de não tocar na avaliação (CA-08) se mantém. Corrigi o filtro para igualdade exata.
- **Contrato de importação.** O contrato "o domínio da avaliação não importa a visão" não vale para todo o domínio (`catalogue`, `ground_truth` e `planner`, da implementadora 2, já importam `argos.vision`). O contrato `validation-metrics-without-vision` cobre só `argos.evaluation.domain.validation`.

## Para o changelog da spec
| Etapa | Escolhido | Valor na validação |
|---|---|---|
| Detector | RF-DETR small, `fp32` | AP50 0,958, HOTA 0,830 |
| Rastreador | ByteTrack, parâmetros padrão | HOTA 0,830, 3 trocas de identidade |
| Formação | fechar em 1 s, mínimo de 3 quadros | 1,83% de passagens ruins |
| Recortes | margem 32 px, largura mínima 96 px, intervalo 0,5 s | acerto 0,748 |
| Frases | carroceria: candidata 1; cor e carga: atuais | 0,779, 0,549, 0,736 |
| SigLIP 2 | `fp16` | igual ao `fp32` nas quatro |
| Confiança | tipo 0,3, carroceria 0,3, cor 0,5, carga 0,6 | meta de acerto alcançada só no tipo |
| Velocidade e memória | 57 quadros/s, 3,29 GB | meta de 10 quadros/s e 7 GB |

## Notas sobre as frases pré-registradas
Sem mudar nada no plano (pré-registro travado):
- A candidata de cor "a photo of a {color} car" produz "a photo of a orange car", com erro de gramática (seria "an orange"). A candidata 0 de cor foi a vencedora e continua assim.
- "yellow" continua na lista de cores, mesmo sem veículo amarelo nos cenários de validação, então essa cor nunca é acerto possível e só pode ser erro de leitura.

## Arquivos
- `vision/limits.json`: valor e origem de cada limite, os modelos escolhidos e as frases. As origens citam o commit 924c827f213b e a passagem. `vision/limits.provisional.json` fica como histórico.
- `vision/validation-results/summary.json` (segunda passagem, a final) e `summary-first-pass.json` (primeira passagem): agregados por etapa, curvas de confiança, resultado por grupo e por verdade. Sem placa e sem gabarito por quadro.
- Ainda por fazer depois da revisão: apontar o `process` para `limits.json` e as linhas de `docs/referencias.md` que faltarem.

Execuções finais da segunda passagem no MLflow: `887388bb9fe74a05b6c0478f56178b0e`, `78747e0bdaa84af2bf81a331b9e00493` e `dca83fe89f47459fbe2921d52ed5aa04`. Primeira passagem: `091f664a993b410ba019e7879a23986c` (e as demais pela busca em `argos.pass` = `first`).
