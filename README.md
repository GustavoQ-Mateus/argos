**Português** | [English](README.en.md)

# Argos

Encontra um veículo denunciado nas câmeras de monitoramento próximas pelas características visíveis dele e acompanha o caminho de uma câmera para a outra.

> Estado: spec 0.2.0, primeiro veículo encontrado, só em simulação. Ele encontra um veículo num vídeo simulado a partir de uma frase como "SUV cinza com carga no teto". Cinco das metas da spec não foram atingidas, e a busca completa não superou a busca só pela semelhança do texto. Veja os [Resultados](#resultados).

Projeto open source de estudo, sem cliente e sem uso real. Não identifica pessoas. Placas e rostos são cobertos em todo vídeo real publicado, e os vídeos simulados usam placas fictícias.

> **Aviso:** este projeto não deve ser usado para vigilância real. Ele não foi feito para isso.

## O que existe hoje
- O `argos process` lê um vídeo pelo FFmpeg, detecta veículos com o RF-DETR, segue cada um com um rastreador, junta os quadros de cada veículo numa passagem, observa carroceria, cor e carga no teto a partir de até 5 recortes por passagem com o SigLIP 2 e grava um índice em SQLite.
- O `argos search "<texto>"` recebe uma frase em português ou em inglês e lista candidatos. Para cada característica (tipo, carroceria, cor e carga no teto) diz se bateu, divergiu ou não foi observada, com a confiança e o motivo. A parte do texto que não é reconhecida aparece à parte. Busca por placa ou dano responde não observado, com o motivo "ainda não suportada".
- O `argos play` abre uma janela local (`tkinter`) no formato de uma tela de monitoramento. Ela toca o vídeo original e desenha uma caixa e uma etiqueta com tipo e cor em cada veículo. Quando o veículo da denúncia aparece, uma coluna ao lado mostra o alerta, a foto dele recortada do vídeo, o texto da denúncia, a confiança e as comparações de carroceria, cor e carga no teto. Uma linha do tempo embaixo mostra quantos veículos estão em cena. Tudo sai do JSON que a busca gravou, e nenhum comando do Argos grava a marcação num vídeo. No fim do vídeo ele mostra uma tela de créditos.
- O `argos evaluate` roda os 20 cenários de avaliação, busca nos dois idiomas, compara com o gabarito e com duas referências simples, e publica um resumo em [vision/evaluation-results/](vision/evaluation-results/).
- Um gerador de cenários para o simulador CARLA e o `argos cloud`, que aluga uma máquina com GPU na AWS, baixa o resultado e desmonta tudo. Veja o [runbook](docs/operacao/carla-na-aws.md).
- O contrato da saída da visão, em [Protocol Buffers](docs/contratos/vision/v1/vision.proto), conferido pelo Buf no CI.
- Do alicerce (spec 0.1.0): configuração validada na subida, logs estruturados em JSON, registro de experimentos no MLflow, manifesto dos arquivos de dados com hash, origem e licença, teste de arquitetura com import-linter e um CI com lint, tipos, testes, verificação de licenças, busca de segredos, busca de vulnerabilidades e CodeQL.

## Demonstração
![O player encontra o SUV cinza com carga no teto no vídeo simulado e mostra o alerta](docs/midia/player-0.2.0-pt-BR.gif)

Trecho de uma gravação de tela do `argos play`, em velocidade normal. A gravação inteira, com os créditos, está em [docs/midia/player-0.2.0-pt-BR.mp4](docs/midia/player-0.2.0-pt-BR.mp4). Vídeo gerado no simulador CARLA, conteúdo em CC-BY, sobre o Unreal® Engine. Veja os [Avisos](#avisos).

A busca foi "SUV cinza com carga no teto", com os mesmos modelos e limites da avaliação. O veículo certo ficou em primeiro em português e em inglês, com 49% de confiança: a carroceria bateu (SUV, 96%), a cor bateu (cinza, 53%) e **a carga no teto não foi confirmada**, embora a mala esteja lá. O resultado aparece como saiu, e nada foi ajustado depois da primeira busca. Este cenário foi feito para demonstração e fica fora de todos os números abaixo.

## Resultados
Medido uma vez, em 20 cenários simulados fixados antes da primeira medição, com 280 veículos contados (a spec conta veículos com pelo menos 64 pixels de largura e metade visível), 281 passagens com identidade e 6 sem. É uma amostra pequena: um cenário vale 5 pontos. Leia os números como uma indicação, não como garantia. O resumo que comprova cada número é [vision/evaluation-results/evaluation-36d759294c14.json](vision/evaluation-results/evaluation-36d759294c14.json). Ele foi gerado no commit `36d7592`, no histórico do [PR #6](https://github.com/GustavoQ-Mateus/argos/pull/6), com o RF-DETR Small, o rastreador ByteTrack e o SigLIP 2 Base, numa placa RTX 4060 de notebook.

| Medida | Meta | Medido | Atingida |
|---|---|---|---|
| Busca, veículo certo em primeiro lugar, inglês | 16 de 20 cenários | 16 de 20 | sim |
| Busca, veículo certo em primeiro lugar, português | 16 de 20 cenários | 15 de 20 | **não** |
| Busca, veículo certo entre os cinco primeiros, em cada idioma | 19 de 20 cenários | 20 de 20, nos dois | sim |
| Detecção de veículo, AP50 | 0,90 | 0,976 | sim |
| Rastreamento, HOTA | 0,70 | 0,852 | sim |
| Passagens partidas ou misturadas | no máximo 10% | 6,0% (17 de 281), valor corrigido | sim |
| Carroceria, quando observada | 85% | 81,2% (223 observadas de 230) | **não** |
| Cor, quando observada | 85% | 62,8% (183 observadas de 241) | **não** |
| Carga no teto, quando observada, média entre com e sem carga | 85% | 72,9% (252 observadas de 281) | **não** |
| Não observado, tipo | no máximo 20% | 0,0% | sim |
| Não observado, carroceria | no máximo 20% | 3,0% | sim |
| Não observado, cor | no máximo 20% | 24,1% | **não** |
| Não observado, carga no teto | no máximo 20% | 10,3% | sim |
| Velocidade na RTX 4060 | pelo menos 10 quadros por segundo | 53,1 quadros por segundo | sim |
| Pico de memória da GPU | até 7 GB | 1,15 GB | sim |
| Tempo da busca, percentil 95 de 100 buscas sobre vídeo já processado | até 2 s | 0,0145 s | sim |

Fora das metas: o acerto de tipo foi 93,9% (as 9 vans do conjunto contam como carro, porque o detector ainda não tem a classe van), a abertura da busca (ler os índices e carregar o modelo de texto) levou 4,31 s, e a velocidade é 66% dos 80 quadros por segundo a que o MVP mira.

**Taxa de passagens.** O resumo publicado mostra 100% de passagens partidas ou misturadas. Isso é um erro de conta do `argos evaluate`, não um resultado do rastreador: a conta juntou os 20 cenários, e os nomes dos veículos se repetem de um cenário para outro. Contada por cenário, como a validação faz, são 17 de 281, ou 6,0%. O resumo original foi mantido como saiu. O valor corrigido, com a causa e o método, está em [vision/evaluation-results/correction-36d759294c14.json](vision/evaluation-results/correction-36d759294c14.json), e foi calculado a partir dos índices gravados, sem rodar nenhum modelo de novo. Em palavras simples: o acompanhamento de um veículo foi interrompido e retomado 260 vezes e a identidade trocou 10 vezes, e 14 das 17 passagens ruins estão num cenário só, o eval16, que é noturno. Nenhuma meta de rastreamento falhou.

### O que falhou
- **Dois critérios de aceite da spec não foram cumpridos.** O critério CA-13 pede que toda meta da tabela seja atingida, e cinco não foram: primeiro lugar em português, carroceria, cor, carga no teto e cor não observada. O critério CA-14 pede que a busca completa ponha o veículo certo em primeiro lugar em mais cenários que cada referência simples, e ela não pôs.
- **A busca completa não superou a busca só pelo texto.** Primeiros lugares: busca completa 16 em inglês e 15 em português, semelhança só do texto 16 nos dois, e só as características 8 nos dois. Em inglês empatou com o texto sozinho, e em português perdeu por um cenário. Os dois ficam com 20 de 20 entre os cinco primeiros.
- **Cor é a característica mais fraca.** Ela fica abaixo da meta também de dia (75,2%, 137 observadas de 173) e muito pior à noite (26,1%, 46 observadas de 68). A carga no teto é 88,5% de dia e 47,5% à noite.
- **Veículos grandes são lidos bem pior que carros.** Cor com 23,1% (13 observadas) e carga no teto com 51,3% (39 observadas) nos grandes, contra 65,9% e 77,1% nos carros. A carroceria não é medida em veículos grandes, só em carros.
- **A carga flutua um pouco acima do teto nos vídeos simulados.** O gerador de cenários apoia a carga no topo da caixa que envolve o veículo, e não na lataria. Isso foi visto a olho no cenário de demonstração e em dois de validação, e o mesmo gerador fez os 20 cenários de avaliação. O recorte que o modelo lê também segue a caixa do detector, que pode deixar a carga de fora. Quanto cada uma dessas causas pesa no resultado da carga não foi medido. A correção do gerador está prevista para a spec 0.3.0, e a do recorte, para a 0.4.0.

O autor decidiu entregar esta versão com os dois critérios registrados como falha, à vista, e o treino das próprias características está previsto para a 0.4.0. Antes dele, a próxima spec, a 0.3.0, leva a busca da denúncia até a previsão da próxima câmera.

## Avisos
1. Medir em simulação não prova que o sistema funcionaria numa rua de verdade.
2. Os vídeos são gerados no simulador CARLA, com crédito ao CARLA e licença CC-BY, como o CARLA declara, sem versão. Dosovitskiy et al., CARLA: An Open Urban Driving Simulator, CoRL 2017.
3. Aviso do Unreal Engine, exigido pelo contrato da Epic Games (seção 9(a) da atualização 23, o mesmo texto da seção 7(a) da atualização 22), também mostrado nos créditos do player, no texto original em inglês:
   - Argos uses Unreal® Engine. Unreal® is a trademark or registered trademark of Epic Games, Inc. in the United States of America and elsewhere.
   - Unreal® Engine, Copyright 1998 – 2026, Epic Games, Inc. All rights reserved.
4. A aceleração pela placa de vídeo usa software proprietário da NVIDIA (as bibliotecas CUDA que o `torch` instala no grupo `gpu`). Ele é opcional, não é redistribuído por este projeto, e a licença está em <https://docs.nvidia.com/cuda/eula/index.html>. Veja a [ADR 0013](docs/adr/0013-video-e-bibliotecas-de-gpu.md).

## Requisitos
- [uv](https://docs.astral.sh/uv/) e git. O uv instala a versão fixada do Python.
- Para rodar os modelos: uma placa de vídeo NVIDIA e o grupo de dependências `gpu`. A avaliação rodou numa RTX 4060 de notebook.
- Opcional: `nvidia-smi`, para registrar a GPU da execução. Sem ele, o valor gravado é `none`.

## Instalar
```
cd vision
uv sync --locked
```
Com a placa de vídeo, acrescente o grupo: `uv sync --locked --group gpu`.

## Rodar
Dentro de `vision/`, com os pesos e o FFmpeg que o projeto fixa pelo hash:
```
uv run argos models fetch
uv run argos tools fetch
uv run argos process <vídeo> --camera <nome da câmera> --detector small --tracker bytetrack --precision fp32 --siglip-precision fp16
uv run argos search "SUV cinza com carga no teto" --language pt-BR --json resultado.json
uv run argos play resultado.json --language pt-BR
```
O `argos play` abre uma janela de 1920x1080, ou `--width 1600` para a menor. O índice vai para `data/index/`, e o `argos search` olha tudo o que há nela, ou só o que o `--index` indicar.

O registro de experimentos e o manifesto:
```
uv run argos experiment smoke --seed 7
uv run argos experiment ui
uv run argos data add ../data/<arquivo> --origin "<de onde veio>" --license "<licença>"
uv run argos data verify
```
O `experiment ui` abre a tela do MLflow só em `127.0.0.1`. Os arquivos e registros ficam na pasta de dados, que o git ignora.

## Repetir a avaliação
Repetir exige os arquivos exatos do conjunto de avaliação, e eles não estão no repositório: o conjunto completo de vídeos não é publicado, pelo tamanho, e gerar um cenário de novo pela semente pode não dar um vídeo idêntico. A definição e a semente de cada cenário estão em [vision/scenarios/](vision/scenarios/), e o [vision/evaluation-set.json](vision/evaluation-set.json) guarda o hash de cada arquivo do conjunto. O comando lê os arquivos da pasta da sessão fixada no código, `data/carla-probe/session-20261221T235820Z/results/`, e recusa qualquer arquivo diferente, faltando ou a mais. Cenários gerados de novo, como o [runbook](docs/operacao/carla-na-aws.md) descreve, são cenários novos e não servem para esta avaliação. Com os arquivos exatos nessa pasta:
```
cd vision
uv run argos evaluate
```
O comando roda a avaliação duas vezes, com os mesmos modelos e os limites congelados em [vision/limits.json](vision/limits.json), e compara a ordem dos candidatos e as métricas de acerto das duas. Depois que um resumo foi publicado, ele só roda de novo com os mesmos limites e o mesmo commit, ou com `--new-spec-version` quando a spec tem versão nova.

## De onde vêm os modelos
| Modelo ou programa | Uso | Licença |
|---|---|---|
| [RF-DETR Small](https://github.com/roboflow/rf-detr), pesos treinados no COCO | Detecção de veículo, sem ajuste fino | Apache-2.0 |
| [`trackers`](https://github.com/roboflow/trackers), ByteTrack e OC-SORT | Rastreamento | Apache-2.0 |
| [SigLIP 2 Base, 256 pixels](https://huggingface.co/google/siglip2-base-patch16-256) | Comparação entre texto e imagem para as características | Apache-2.0 |
| [FFmpeg, versão LGPL](https://github.com/FFmpeg-Builds/FFmpeg-Builds) | Lê o vídeo, como programa à parte | LGPL-3.0 |
| [CARLA 1.0](https://github.com/carla-simulator/carla) | Vídeos simulados e gabarito | Código MIT, conteúdo CC-BY |

Os pesos são baixados por comando, com origem, licença e hash em [vision/data-manifest.json](vision/data-manifest.json), e o hash é conferido antes de o arquivo ser aberto. A lista completa está em [docs/referencias.md](docs/referencias.md).

## Configuração
Opcional. Copie o [.env.example](.env.example) para `.env` na raiz do repositório, ou defina as variáveis no ambiente. Valor inválido ou variável `ARGOS_` desconhecida encerra o comando com o nome da variável.

| Variável | Padrão | Regra |
|---|---|---|
| `ARGOS_DATA_DIR` | `data` | Pasta existente ou que possa ser criada. Caminho relativo parte da raiz do repositório |
| `ARGOS_LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING` ou `ERROR` |

## Verificar
Dentro de `vision/`:
```
uv run ruff format --check .
uv run ruff check .
uv run pyright
uv run pytest --cov
uv run python tools/check_licenses.py
```

## Documentação
A documentação está em português, em [docs/](docs/): visão do produto, decisões de arquitetura, specs, contratos e modelo de ameaças.

## Contribuir e segurança
Veja o [CONTRIBUTING.md](CONTRIBUTING.md), o [código de conduta](CODE_OF_CONDUCT.md) e o [SECURITY.md](SECURITY.md).

## Licença
[MIT](LICENSE), em nome de Gustavo Queiroz Mateus.

[English version](README.en.md)
