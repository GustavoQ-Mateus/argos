# Relatório da sessão, spec 0.2.0, parte 3, fechamento

Cobre os itens 1 a 7 do pedido da orquestradora e o novo visual do `argos play`, aprovado pelo autor num protótipo. A gravação do vídeo e do GIF, o resultado nos READMEs e a conferência final ficam para depois da decisão do autor.

## Commits desta parte
Todos locais, sem push, PR ou tag.

| Commit | O que fez |
|---|---|
| e6d7fb7 | `measure()` julga as passagens por cenário e soma com `PassageQuality.plus` |
| 5256b88 | Licença do CARLA como `CC-BY`, sem versão, no manifesto, em `RESULT_LICENSE` e nos testes |
| 14f2662 | Arquivo de correção da taxa de passagens |
| 1eaa782 | Bloco do Unreal Engine nos créditos do player |
| afdac05, 7d64651 | README em inglês e em português |
| a1bf4e0 | Vitrine |
| a40d8eb | Referências: `tkinter` e o artigo do CARLA |
| 67940dc | Runbook: do `fetch` até a avaliação |
| 2682f32, 2652966, ac14a82, c2bd03f, f9ae83f | Ajustes dos documentos depois da revisão |
| 9bb1f8f | Créditos do player por 15 segundos |
| df28a96 | Painel do player num canto fixo por passagem, substituído pelo visual novo |
| cb9d156 | Ícones do player desenhados a partir dos traçados do Lucide |
| 02f0c8f | Foto do veículo, posição das etiquetas e colunas de atividade |
| 93729a0 | Player redesenhado com o layout aprovado e a foto do veículo |
| 96fa9e4 | Todas as caixas desenhadas antes de todas as etiquetas |

## Taxa de passagens partidas ou misturadas
O resumo da avaliação oficial traz 100%. O erro estava em `measure()`, que juntava as passagens dos 20 cenários antes de julgar, e os nomes `vehicle-NN` se repetem entre cenários. A correção julga por cenário e soma. Dois testes novos reproduzem o erro: dois cenários com os mesmos nomes de veículo, e um deles com uma passagem partida de verdade (esperado 2 de 5, saía 1,0).

O valor certo, recalculado dos 20 índices gravados pela avaliação, sem modelo e sem GPU, está em `vision/evaluation-results/correction-36d759294c14.json`: 17 passagens ruins em 281 com identidade, 6,05%, dentro da meta de 10%. Por cenário: eval14 com 1, eval16 com 14 e eval18 com 2. As contagens de passagens com e sem identidade (281 e 6) são iguais às do resumo publicado, e juntar tudo reproduz os 281 de 281 publicados. O resumo original não mudou. O hash do manifesto que ele guarda (`5ba0a14d...`) deixou de bater com o manifesto atual (`f7f85648...`) porque só o campo `license` das 721 entradas do CARLA mudou. Nenhum hash de arquivo mudou.

## Licença do CARLA
Troca de `CC-BY-4.0` para `CC-BY` nas 721 entradas do manifesto (as 10 de Apache-2.0 não mudaram), em `RESULT_LICENSE` e em seis arquivos de teste. `test_data_commands` ficou como estava, porque ali o valor é só um texto qualquer de `--license`. O verificador de licenças (`tools/check_licenses.py`) só olha dependências Python. A trava do conjunto de avaliação compara o caminho e o hash de cada arquivo, e a trava do resumo compara o hash dos limites e o commit, então nenhuma dependia do hash do manifesto. `docs/roadmap.md` ainda cita CC-BY e está certo, porque fala de modelos 3D de terceiros em geral.

## Créditos
Bloco do Unreal Engine com os dois avisos literais em inglês, nas duas línguas, com ® e o traço U+2013 do original, sem logo, e em pt-BR com uma linha de apoio dizendo que é o texto original. Medido com a fonte real: 43 px a 1920x1080 e 36 px a 1600x900, nas duas línguas, e o texto cabe. Os créditos têm 65 palavras em inglês e 78 em português, e o autor decidiu passar de 8 para 15 segundos.

## showcase01, resultado da busca
Processado com os mesmos modelos e limites da avaliação (`small`, `bytetrack`, `fp32`, SigLIP 2 em `fp16`, `vision/limits.json` do HEAD, sem `--set`), depois de conferir o hash do vídeo contra o manifesto. 19 passagens em 1200 quadros. Só como informação, fora das metas: 34,6 quadros por segundo contando o carregamento dos modelos, 50,7 contando só as etapas, e pico de memória de vídeo de 1,149 GB.

As frases saíram do gabarito pela regra da avaliação (`search_phrase`), e não do texto do relatório da parte 2, que dizia "SUV branco" e estava errado: o procurado, `vehicle-07`, é um Nissan Patrol cinza com uma mala de teto.

| Idioma | Frase | Posição do procurado |
|---|---|---|
| pt-BR | SUV cinza com carga no teto | 1 |
| en | gray SUV with roof cargo | 1 |

Os dois JSONs foram gravados antes de comparar com o gabarito, e nenhuma frase, limite ou modelo mudou depois. O procurado tem uma passagem só (`showcase01-7-473`, de 15,8 s a 30,6 s), então não foi dividido. Candidato 1, igual nos dois idiomas, confiança 0,49: carroceria bateu (SUV, 0,96), cor bateu (cinza, 0,53) e **carga no teto não observada, por confiança baixa**. Ele ficou em primeiro sem a característica que o separa dos dois SUVs cinza sem carga, e isso fica registrado como saiu.

Os candidatos seguintes, iguais nos dois idiomas até a 11ª posição: 2º `vehicle-06` (SUV prata com carga, confiança 0,14), 3º `vehicle-03` (mesmo modelo e cor, sem carga, cor lida como preto), 4º `vehicle-06` de novo (carga lida como "sem carga", mas o carro tem carga), 5º uma passagem sem identidade, 6º `vehicle-13` (cinza sem carga, tudo não observado), 7º `vehicle-03` de novo. Dos 14 veículos, 5 foram divididos em duas passagens (02, 03, 06, 09 e 11), nenhum deles o procurado.

Arquivos fora do git: `data/showcase01-search-pt-BR.json`, `data/showcase01-search-en.json`, `data/index/showcase01.sqlite` e `data/index/showcase01.debug.json`.

## Player
### O que mudou
O painel sobre o vídeo saiu. A janela passou a ter barra superior de 48 px, vídeo de 1520x855 sem nada por cima além de caixas e etiquetas, coluna à direita de 400 px, linha do tempo de 133 px e aviso do produto de 44 px, tudo proporcional em 1600x900. A medida e as cores vêm do protótipo aprovado pelo autor, sem cantos arredondados, sem vão entre blocos e sem sombra.

- Antes de o veículo aparecer, a coluna mostra só "Em cena agora". Quando ele aparece, o alerta entra por cima da lista em 0,3 s e fica depois que ele sai. O alerta traz título, foto do veículo, texto da denúncia, confiança com barra, carroceria, cor e carga, e o horário com o id da passagem. O que não foi observado aparece como "Não confirmada", em âmbar, sem percentual.
- A foto é recortada do quadro da passagem em que a caixa é maior e está inteira, e fica pronta antes de o vídeo começar.
- Nada é escrito à mão: texto da denúncia, valores vistos, confiança, horários e id vêm do JSON da busca. Os textos de interface estão nos arquivos de tradução.
- Caixa com traço fino, cantos marcados e contorno escuro. Etiqueta com o tipo e a cor, sem confiança, que tenta quatro posições e some se colidir com outra etiqueta ou com a área do procurado. A cor concorda em gênero com o tipo em pt-BR ("Moto vermelha", "Perua branca"), pelo arquivo de tradução.
- Linha do tempo "Veículos em cena": colunas de meio segundo reveladas só até o instante atual, vermelhas no trecho do procurado, com a legenda só depois que ele aparece.
- Créditos no mesmo estilo, texto legal intacto, 15 s.
- Divergência de característica, desenho aprovado pela orquestradora: ícone `circle-x`, valor visto na cor de alerta e rótulo "Cor · diverge da denúncia".
- O motivo de "não observado" deixou de aparecer no player. Continua em `argos search` e no JSON. Aceito pela orquestradora.

### Estrutura do código
`painter.py` tinha 652 linhas. Hoje cada bloco tem o seu módulo: `toolbox.py` (fontes, ícones, texto e retângulos), `marks.py` (caixas e etiquetas), `column.py` (alerta e lista), `bars.py` (barra superior, rodapé e linha do tempo) e `painter.py` (fachada, 84 linhas). As medidas repetidas têm nome em `style.py` e `geometry.py`, e `LEADING` e `LINE_HEIGHT` viraram uma só constante. Os ícones são o traçado SVG do Lucide 0.468.0, lido e rasterizado por amostragem 4x4 pelo código do projeto, sem dependência nova. O aviso de licença (ISC, com MIT nos ícones derivados do Feather) fica em `vision/src/argos/cli/player/LICENSE-lucide.txt`, e a origem está em `docs/referencias.md`.

### Prova de que a refatoração não mudou um pixel
Um roteiro fora do git desenha o player quadro a quadro, sem tempo real (vídeo decodificado no tamanho da tela, cenas pintadas em ordem, captura da janela com `PIL.ImageGrab`), e compara os PNGs. São 38 imagens: pt-BR e en a 1920 e a 1600 nos quadros 180, 420, 475, 500, 600, 840 e 1020 e nos créditos, mais pt-BR e en a 1920 com o texto longo e a cor divergente nos quadros 600 e 750.

| Comparação | Resultado |
|---|---|
| Duas rodadas do mesmo código | 0 pixels diferentes, ignorando os 12 px dos quatro cantos da janela, que o Windows arredonda e que variam entre rodadas |
| Antes da refatoração contra depois dela e do "Moto vermelha" (que o showcase01 não usa) | 0 pixels diferentes nas 38 imagens |
| Antes contra depois de desenhar todas as caixas antes das etiquetas | 4 imagens diferentes, de 27 a 57 pixels cada, em faixas de 2 a 4 px de largura onde a linha de uma caixa cruzava uma etiqueta ("Carro preto" a 6 s em pt-BR, "Blue car" a 34 s em inglês). As outras 34 imagens, idênticas |

### Medida de quadros perdidos
A medida é o `shown` do próprio player, sem capturas na mesma thread, em 1200 quadros de 55,3 s.

| Condição | 1920x1080 | 1600x900 |
|---|---|---|
| Prioridade normal, rodada final do código desta parte | 1 e 1 perdidos (pt-BR e en) | 0 e 0 |
| Prioridade normal, rodadas anteriores desta parte | de 0 a 22 | de 0 a 1 |
| Prioridade alta no processo, só no meu script de medida | de 0 a 3 | 0 em todas |
| Player anterior (HEAD), no mesmo dia e na mesma máquina, prioridade normal | 18 e 0 | 0 e 0 |

Os quadros perdidos aparecem espalhados, sem repetir de uma rodada para a outra. O custo de pintar cada quadro não mudou com a refatoração: média de 2,7 ms e p99 de 9,4 ms, contra 33 ms de orçamento. O custo grande está em `update_idletasks`, que cola a imagem e redesenha (média de 5,6 ms, p99 de 18 ms). A máquina estava com o VS Code e várias sessões abertas. O `argos play` não sobe a prioridade do processo, por decisão da orquestradora. O número de 0 em 1200 não ficou estável em 1920x1080 nesta máquina, incluindo o player anterior.

Para chegar a esse custo, o alerta é desenhado uma vez e a entrada de 0,3 s só o desloca com `move`, fontes e ícones são aquecidos antes de o vídeo começar, sem tocar a linha do tempo, e a foto é decodificada antes de o vídeo começar.

### O que o tkinter não reproduz
- Sem transparência: a entrada do alerta é um deslize, sem esmaecer.
- Sem suavização de linhas e diagonais: caixas e cantos ficam retos, e os ícones são rasterizados pelo código.
- Só fontes do sistema, sem o eixo de peso da Segoe UI Variable: o semibold vem de uma família separada. Peso e espaçamento ficam muito próximos do protótipo, mas não idênticos.
- Etiquetas de fundo sólido, sem sombra. A foto do veículo sai de outro quadro que a da referência.

### Contraste da caixa do procurado
Com a paleta aprovada, o pior caso da caixa do procurado é 2,67:1 contra cinza médio (nível 79), abaixo dos 3:1 de elemento gráfico. O contorno escuro mitiga, e a orquestradora aceitou. Os testes conferem o par vermelho sobre o contorno escuro (3:1 ou mais) e, para as outras caixas, o melhor entre a linha clara e o contorno escuro sobre qualquer cinza (pior caso 4,45:1).

### Como o Impeccable guiou o trabalho
Usei a skill `impeccable` na tela do player. O projeto não tem `PRODUCT.md` nem `DESIGN.md`, e não criei nenhum. A DIREÇÃO da orquestradora, com o protótipo aprovado pelo autor, foi tratada como o resumo de forma já confirmado. Li o piso de qualidade da skill (contraste, estados, nada de decoração sem função) antes de editar. O `critique` formal não foi feito, porque o autor aprovou o protótipo, e conferi as capturas direto contra as imagens de referência. Os tamanhos de fonte do protótipo, de 17 a 28 px, substituem os mínimos de 40 e 26 px da versão recusada.

### Capturas
Em `data/captures/`, fora do git: `showcase01-<idioma>-<largura>-t<segundo>.png` a 6, 16, 20, 28, 34 e 45 s (créditos) em 1920, a 6, 20, 28 e 45 s em pt-BR e a 20, 34 e 45 s em en a 1600, e `mismatch-<idioma>-1920-t24.png` com o texto longo e a cor divergente. A comparação quadro a quadro fica em `data/captures/pixel/`. As capturas da versão recusada e as do painel de canto ficaram em subpastas `before-*`.

## Verificação, seção 15
A partir de `vision/`, com `uv sync --locked --group gpu` e a GPU livre.

| Comando | Resultado |
|---|---|
| `uv run ruff format --check .` | 372 arquivos já formatados |
| `uv run ruff check .` | All checks passed |
| `uv run pyright` | 0 erros, 6 avisos (o `carla` não está no ambiente) |
| `uv run python tools/check_licenses.py` | all dependency licenses are accepted |
| `uv run pytest --cov` | 2101 passaram, 2 pulados, 0 falhas, 4 min 10 s |

Sem exclusões, com os testes de GPU incluídos, e com `ARGOS_REAL_EVALUATION_TEST` sem definir. Os dois pulados, conferidos com `-rs` nos arquivos que têm `skip` (não repeti a suíte inteira para listar), são `tests/evaluation/assessment/test_evaluate_real.py`, pulado por falta de `ARGOS_REAL_EVALUATION_TEST=1`, e `tests/evaluation/test_validation_scenarios.py:272`, pulado porque esta máquina não permite criar links. Outros testes com `skip` condicional passaram nessa conferência: tela para abrir janela, leitura de vídeo e pastas de dados presentes.

Antes, os seis arquivos de teste que usam a GPU passaram um por vez (`test_model_adapters` 12, `test_siglip_text` 8, `test_models_offline` 4, `test_siglip_scorer` 1, `test_live_against_recording` 1 e `test_process_flow` 2).

`tests/cli/test_player_frames.py::test_the_window_can_wait_until_a_few_frames_are_ready_or_the_video_is_over` falhou uma vez em cinco rodadas de `tests/cli`. Ele esperava `has_buffered(3)` num laço sem prazo (o `Event` nunca era acionado) e logo conferia `has_buffered(50)`, que só fica verdadeiro quando a thread de leitura termina. O defeito era só do teste, e o código do player não mudou. Corrigido num commit próprio: cada condição é esperada separadamente por até 5 s, com `wait_until`. Nenhum outro teste do arquivo tinha a mesma suposição (os outros esperam com prazo ou conferem uma fila já terminada). Prova: o arquivo rodou 50 vezes seguidas, um processo por vez, sem nenhuma falha, e `tests/cli` inteiro 5 vezes sem falha (175 passaram em três, 174 passaram e 1 foi pulado em duas; não conferi qual).

Depois, nesta parte, vi outra vez um pulo intermitente de teste de janela, com a mensagem `Can't find a usable init.tcl` do Tk, ao criar um `Tk()` depois de outros testes. A causa continua desconhecida: criar e destruir `Tk()` em laço, com `mainloop`, funciona fora do pytest. A fixture `root`, em `tests/cli/conftest.py`, tenta cinco vezes antes de pular. Nas últimas rodadas de `tests/cli` e da suíte inteira, nenhum teste de Tk pulou.

## O que não foi verificado
- A medida do player com o gravador real do autor e o DPI no monitor dele. A máquina desta sessão tem tela de 2560x1600.
- A conferência a olho do player foi minha, em capturas de poucos instantes, comparadas com as imagens de referência do protótipo. O autor revê o vídeo quadro a quadro (CA-18).
- O encadeamento `process`, `search` e `play` foi rodado de verdade só no showcase01.

## Para o autor decidir
- O que publicar do showcase01: o procurado ficou em primeiro nos dois idiomas, com a carga no teto não observada, e a caixa mostrada no vídeo não inclui a mala.
- Se o `README` ganha o resultado do showcase01 e quando entram o vídeo e o GIF.

## Correções da revisão e do PR #6, 2026-12-22

Cobre os 10 itens de `docs/handoff-0.2.0-parte3-revisao.md`, o item 11 (alerta do CodeQL) e o item 12 (testes que falham no Linux). Todos os commits são locais, sem push e sem merge. Cada correção de comportamento teve o teste falhando antes.

### Commits
| Item | Commit | O que mudou |
|---|---|---|
| 1 | 94336c5, 3787f6c, 44778dd | Placa com espaço ou hífen, com ou sem espaços em volta, e depois de "placa" ou "plate" com `:`, `=`, `#` ou `-`, é mascarada |
| 2 | 04bc846 | Vale a primeira cor, carroceria e tipo da frase, e as outras saem como não reconhecidas |
| 3 | daeb83a | `stop` só espera a leitura que começou |
| 4 | 7fc7150 | A busca recusa a mesma câmera em dois índices e manda escolher com `--index` |
| 5 | c1cbe81, f0f6551 | Cópia por pasta temporária (`data/scenarios.partial`), e só pula o cenário copiado por inteiro com o manifesto de acordo pelo hash |
| 6 | e4ff434 | `fetch` avisa sessão com falha ou sem `done.json`, e o `down` só segue pela confirmação do modo forçado |
| 7 | 7cd7cab | O limite de 900 segundos conta só o tempo de leitura |
| 8 | 147f20e | O JSON leva todos os candidatos, e `--limit` vale só para a lista do terminal |
| 9 | 56b7843 | Van e picape respondem não observado, "ainda não suportada" |
| 10 | 32b674c | Limite inválido vira `LimitsError`, e `sqlite3.Error` vira `IndexFileError` |
| 11 | 50e95e6 | O teste compara o crédito inteiro do CARLA em cada idioma |
| 12.1 | 7f8df46 | O docker falso ganha permissão de execução |
| 12.2 | b14091b | O teste lê a ajuda sem os códigos de cor |
| 12.3 | a09ae27 | Defeito do produto: a mensagem de tempo esgotado descartava a saída normal quando havia saída de erro |

### Verificação, no estado de 44778dd
| Comando | Resultado |
|---|---|
| `uv sync --locked --group gpu` | sem mudança no ambiente |
| `uv run ruff format --check .` | 373 arquivos já formatados |
| `uv run ruff check .` | All checks passed |
| `uv run pyright` | 0 erros, 6 avisos (o `carla` não está no ambiente) |
| `uv run python tools/check_licenses.py` | all dependency licenses are accepted |
| `uv run pytest --cov` | 2197 passaram, 3 pulados, 0 falhas, cobertura 83% |

Dois pulados são os de sempre: a avaliação real, sem `ARGOS_REAL_EVALUATION_TEST`, e o que precisa criar links. O terceiro foi a falha intermitente do Tk (`Can't find a usable tk.tcl`) em `test_player_never_records.py`. O arquivo, rodado sozinho em seguida, teve os 3 testes aprovados.

As duas buscas do `showcase01`, com `--index showcase01`, saíram iguais às de `data/showcase01-search-*.json`: o documento JSON inteiro é igual nos dois idiomas, com 19 candidatos e `showcase01-7-473` em primeiro (0,4941). Os dois arquivos originais não foram sobrescritos. `argos evaluate` não foi rodado, e modelos, frases, limites, catálogo, gabarito e resumo publicado não mudaram. As frases da avaliação e as duas do showcase01 agora estão fixadas em `tests/matching/test_published_phrases.py`, escrito antes da primeira correção.

### Escolhas feitas, para conferir
- Item 1: para "SUV 2020" não virar placa, uma lista de palavras de três letras (`suv`, `car`, `van`, `ano`, `rua` e outras) não conta como letras de placa quando vem seguida de espaço e quatro dígitos. Sobra uma brecha: uma placa antiga, só com dígitos, cujas letras são uma dessas palavras, escrita com espaço e sem "placa" antes, não é mascarada. No sentido contrário, nomes de três letras seguidos de ano, como "gol 2015", são mascarados.
- Item 1: depois de "placa", vírgula e ponto não contam, e "placa" ou "plate" logo depois de "sem", "no" ou "missing" não pede placa, para "sem placa - 4 portas" continuar sendo falta de placa. Uma placa completa nesses casos segue mascarada pelo segundo padrão.
- Item 2: "pickup truck" é uma expressão só.
- Item 5: o `showcase01` tem relatório reprovado e está registrado no manifesto. Cenário reprovado é pulado quando nenhum registro dele difere dos arquivos, e assim esses registros ficam. Conferido nos dados reais, só de leitura: nenhum dos 29 cenários seria copiado de novo.
- Item 6: sessão sem `done.json` exige `--delete-unfetched` mesmo sem nada a perder, o que inclui o `up` recusado por falta de capacidade. Por isso mudei também o conselho na mensagem de erro do `up`. A confirmação continua dizendo "These would be lost", e a ajuda de `--delete-unfetched` fala só em perder arquivos.
- Item 7: os 900 segundos são a soma das leituras de um vídeo, e não um limite por leitura.
- Item 8: o campo `candidates` do registro `search_finished` passa a contar todos os candidatos, e não só os listados.

### Textos que ficaram desatualizados, sem edição
Em `docs/operacao/carla-na-aws.md`:
- A linha do `down` na tabela de comandos e a frase "É para quando a máquina falha sem gerar nada": o `down` agora também recusa sessão que falhou ou não terminou.
- A linha do `fetch`: ele agora avisa e sai com erro nesses casos.
- "Falta de capacidade" e "Se o `up` falhar ou for cortado" mandam rodar `down`, que nesses casos precisa de `--delete-unfetched`.

Fora da lista e sem mudança: `platform/cloud/terraform.py` usa o mesmo "erro ou saída normal" quando um comando falha, então um aviso na saída de erro esconderia a saída normal. No tempo esgotado, que era o caso do item 12.3, isso está corrigido.

No README e na spec 0.2.0 não achei texto que tenha ficado errado. O cabeçalho do handoff ainda diz que está à espera da decisão do autor.

### O que não foi verificado
- Linux: esta máquina não tem distribuição WSL. O item 12.1 não foi rodado em Linux. O 12.2 foi reproduzido e corrigido no Windows com `GITHUB_ACTIONS=true`. O 12.3 tem um teste que falhava no Windows, mas o caso `polite` original depende do sinal no Linux e só o CI confirma.
- O CodeQL não foi rodado aqui.
- `cloud fetch`, `down` e `up` só foram testados com a nuvem falsa.
- O player não foi aberto na tela. A mensagem de janela grande demais foi testada com uma tela falsa.
- O limite de leitura foi testado com um vídeo de 2 segundos e consumidor lento, não com um vídeo longo. Ele agora cria um temporizador por quadro, e esse custo não foi medido.
- Item 10: um índice com SQLite válido e valor inválido dentro, como uma característica desconhecida, ainda termina em erro bruto, porque o pedido cobre `sqlite3.Error`.
