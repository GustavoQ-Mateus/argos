# Vitrine, Argos

Ficha de divulgação. Atualizada ao fechar cada spec, é a base dos posts no LinkedIn e das frases de currículo. Só fatos que existem no código, com o arquivo que comprova quando for afirmação técnica.

## Estado atual
- **Em uma frase:** projeto de estudo que encontra, num vídeo simulado, o veículo descrito por uma frase em português ou inglês, como "SUV cinza com carga no teto", e mostra num player o que bateu, o que divergiu e o que não foi observado.
- **Última spec entregue:** 0.1.0, Alicerce, com entrega no merge do PR.
- **Spec em andamento:** 0.2.0, Primeiro veículo encontrado, com o código e a avaliação oficial prontos e o fechamento ainda por fazer. Cinco metas e a comparação com a busca só por texto não foram atingidas, e isso está registrado na spec.
- **Situação do projeto:** ativo.

## O que mudou na última spec
Os números abaixo são da 0.2.0, ainda não entregue, e a última spec entregue segue sendo a 0.1.0. O projeto passou de alicerce para um fluxo completo em simulação: um gerador de cenários no simulador CARLA, que roda numa máquina da AWS alugada só durante a sessão, a leitura do vídeo, a detecção, o rastreamento, a observação de carroceria, cor e carga no teto com o SigLIP 2, o índice em SQLite, a busca por texto e o player que toca o vídeo original e desenha a marcação por cima, sem nunca gravá-la no vídeo. Entrou também uma avaliação em 20 cenários fixados antes da primeira medição, com resumo público. O resultado foi misto: a detecção e o rastreamento passaram, e a leitura de carroceria, cor e carga no teto ficou abaixo da meta.

## O que dá para mostrar agora
| Mídia | Arquivo | O que mostra |
|---|---|---|
| Imagem | `docs/midia/t02-suv-black-without-and-with-roof-box.png` | SUV preto sem e com caixa no teto, do teste T-02 |
| Imagem | `docs/midia/t02-suv-blue-without-and-with-roof-box.png` | SUV azul sem e com caixa no teto, do teste T-02 |
| Imagem | `docs/midia/t03-charger-before-and-after-own-plate-attempt.png` | Antes e depois da tentativa de pôr uma placa própria, do teste T-03 |
| Imagem | `docs/midia/t06-impala-rear-with-the-plate-it-comes-with.png` | Traseira de um veículo com a placa que já vem no modelo, do teste T-06 |
| Resumo | `vision/evaluation-results/evaluation-36d759294c14.json` | Todos os números da avaliação oficial |
| Correção | `vision/evaluation-results/correction-36d759294c14.json` | A taxa de passagens partidas, de 100% para 6,0% |

## Números medidos
Todos de uma avaliação só, em 20 cenários simulados, com 280 veículos contados e 281 passagens com identidade. Amostra pequena: um cenário vale 5 pontos. Fonte: `vision/evaluation-results/evaluation-36d759294c14.json`, e `vision/evaluation-results/correction-36d759294c14.json` para a taxa de passagens.

| Medida | Meta | Medido | Atingida |
|---|---|---|---|
| Veículo certo em primeiro lugar, inglês | 16 de 20 | 16 de 20 | sim |
| Veículo certo em primeiro lugar, português | 16 de 20 | 15 de 20 | não |
| Veículo certo entre os cinco primeiros, cada idioma | 19 de 20 | 20 de 20 | sim |
| Detecção de veículo, AP50 | 0,90 | 0,976 | sim |
| Rastreamento, HOTA | 0,70 | 0,852 | sim |
| Passagens partidas ou misturadas | até 10% | 6,0% (17 de 281), valor corrigido | sim |
| Carroceria, quando observada | 85% | 81,2% | não |
| Cor, quando observada | 85% | 62,8% | não |
| Carga no teto, quando observada | 85% | 72,9% | não |
| Cor não observada | até 20% | 24,1% | não |
| Velocidade na RTX 4060 | 10 quadros por segundo | 53,1 quadros por segundo, 66% dos 80 do MVP | sim |
| Pico de memória da GPU | até 7 GB | 1,15 GB | sim |
| Tempo da busca, p95 de 100 buscas | até 2 s | 0,0145 s | sim |

A busca completa também não superou a referência que usa só a semelhança do texto: 15 contra 16 em português e 16 contra 16 em inglês. As outras metas de não observado (tipo, carroceria e carga no teto) foram atingidas.

## Stack atual
- **Linguagem e ambiente:** Python 3.13 e uv 0.13, com lockfile e versões exatas.
- **Aplicação:** Pydantic 2.14, pydantic-settings 2.16, structlog 26.1 e Typer 0.29.
- **Experimentos:** MLflow 3.18, com banco SQLite local.
- **Qualidade:** Ruff 0.17, Pyright 1.1 em modo strict, pytest 9.2, pytest-cov 7.1, import-linter 2.18, jsonschema 4.26 e pip-licenses 6.0.
- **CI e segurança:** GitHub Actions com ações fixadas por SHA, CodeQL para Python e para as Actions, gitleaks e Trivy.
- **Visão:** RF-DETR 1.13 sem ajuste, `trackers` 2.6 com ByteTrack, `supervision` 0.29, PyTorch 2.16 e torchvision 0.29 no grupo `gpu`, `transformers` 5.27 com o SigLIP 2, e FFmpeg n8.1 em versão LGPL, como programa à parte.
- **Contrato e player:** Protocol Buffers 7.37 conferido pelo Buf 1.76, e o player em `tkinter`, da biblioteca padrão do Python.
- **Simulação e nuvem:** CARLA 1.0 na AWS, com Terraform 1.17 e sessões de uso temporário.

**Removido ou substituído:** o OC-SORT foi comparado com o ByteTrack só na validação, e a avaliação usou o ByteTrack. Nada mais foi removido.

## Partes mais difíceis
- **Registro que se recusa a começar incompleto.** O registro monta todos os campos obrigatórios antes de tocar no MLflow. Sem um deles, a execução não começa e nada é gravado. A duração é a exceção, porque só existe no fim: o próprio registro a mede e a grava também quando a execução falha.
- **Logs em JSON de ponta a ponta.** O MLflow instala o próprio formato de log em texto. A linha de comando desliga isso no processo e leva os logs da biblioteca para o mesmo formato JSON, e um teste lê cada linha da saída de erro de uma execução real.
- **Um hash do manifesto que não muda à toa.** O hash vem de uma forma canônica do conteúdo, com arquivos ordenados e chaves ordenadas. Ordem dos campos e quebra de linha do Windows ou do Linux não alteram o resultado.
- **Regras de arquitetura que falham de verdade.** Cada regra tem um teste que cria um pacote temporário com o import proibido e confere que a verificação quebra.
- **Um erro de conta achado no resumo público.** A avaliação oficial publicou 100% de passagens partidas, porque a conta juntou os 20 cenários e os nomes dos veículos se repetem entre eles. O resumo original foi mantido como saiu, um teste reproduz o erro, e o valor certo, 6,0%, foi recalculado dos índices gravados e publicado num arquivo de correção à parte, sem rodar nenhum modelo de novo.
- **Uma avaliação que não se deixa ajustar.** O conjunto dos 20 cenários foi fixado por hash antes da primeira medição, e o comando recusa rodar de novo, depois de um resumo publicado, com limites ou commit diferentes. Por isso o resultado ruim em cor e em carga no teto ficou registrado como falha, e não foi corrigido por ajuste.
- **Um player que acompanha o vídeo.** O player em `tkinter` toca o vídeo original a 1920x1080 e desenha a marcação por cima, sem gravar nada. No teste de medida, com 600 quadros e um gravador de tela substituto, o tempo por quadro no percentil 95 ficou entre 29,4 e 33,3 ms, para um limite de 33,3 ms, sem quadro descartado.
- **A visão não lê o gabarito.** Um teste de arquitetura e uma execução sem o gabarito garantem que a visão só recebe o vídeo, e os pesos têm o hash conferido antes de serem abertos.

## Para o currículo e o LinkedIn
- **Competências do LinkedIn,** com os nomes como existem lá, a mais forte primeiro: Python, GitHub Actions, Integração contínua, Testes automatizados, Arquitetura de software, Visão computacional, PyTorch, MLflow, Segurança de aplicações
- **Frases de currículo,** verbo de ação mais tecnologia mais resultado comprovado:
  1. Estruturei um projeto Python 3.13 com uv, Ruff, Pyright em modo strict e pytest, com ambiente reproduzível por um comando.
  2. Implementei um teste de arquitetura com import-linter que quebra o CI quando uma regra de dependência entre módulos é violada.
  3. Construí um CI no GitHub Actions com ações fixadas por SHA, CodeQL, gitleaks, Trivy e verificação das licenças das dependências.
  4. Construí um fluxo de visão computacional com RF-DETR, ByteTrack e SigLIP 2 que encontra um veículo em vídeo simulado a partir de uma frase em português ou inglês, medido em 20 cenários e com o resultado público, inclusive as metas não atingidas.
  5. Escrevi uma avaliação com conjunto fixado por hash e trava contra ajuste depois do resultado, e corrigi um erro de conta mantendo o resumo original e publicando a correção à parte.

## Divulgação
| Spec | Classificação | Post | Data | Link |
|---|---|---|---|---|
| 0.1.0 | Interno | Não vira post | | |
| 0.2.0 | Post, idealização | | | |
