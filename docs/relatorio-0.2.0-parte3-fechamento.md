# Relatório da sessão, spec 0.2.0, parte 3, fechamento

Em andamento. Cobre os itens 1 a 7 do pedido da orquestradora, até a parada D. A gravação do vídeo e do GIF, o resultado nos READMEs e a conferência final ficam para depois da decisão do autor.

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
| df28a96 | Painel do player num canto fixo por passagem |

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
### Medida de quadros perdidos
Com os JSONs do showcase01 e o gravador do autor ainda sem uso: 0 de 1200 quadros perdidos em cada uma das quatro combinações (pt-BR e en, 1920x1080 e 1600x900), antes e depois da troca do painel. Cada rodada dura 55,3 s, e a medida é o `shown` do próprio player. Rodadas com capturas de tela na mesma thread perderam 16 a 21 quadros por causa das capturas, e não valem como medida. A medida com o gravador real do autor continua pendente.

### Painel sobre a carga
Na primeira versão, o painel ficava colado acima da caixa e cobria a mala amarela do procurado enquanto ele estava parado no sinal. Agora o painel fica parado num canto da janela, escolhido uma vez por passagem: o canto que menos cobre as caixas do procurado em todos os quadros, com uma folga acima de cada caixa de 25% da altura dela (`PROTECTED_ABOVE_FRACTION`), nunca sobre o rodapé, com empate resolvido pela ordem fixa baixo-direita, baixo-esquerda, alto-direita e alto-esquerda. No showcase01 o canto escolhido é o inferior direito, nas duas línguas e nas duas larguras.

Cobertura da caixa do procurado por esse painel, nos 446 quadros em que ele aparece:

| Idioma e janela | Quadros com alguma parte da caixa coberta | Maior parte da caixa coberta | Quadros tocando a metade de cima ou a folga acima |
|---|---|---|---|
| pt-BR 1920x1080 | 194 | 3,0% | 0 |
| en 1920x1080 | 10 | 0,2% | 0 |
| pt-BR 1600x900 | 192 | 2,6% | 0 |
| en 1600x900 | 8 | 0,1% | 0 |

Em pt-BR o painel é mais largo (982 px) e encosta no canto inferior direito da caixa quando o carro está parado, na altura da roda traseira. Nunca toca o teto nem a carga. A mala amarela aparece inteira acima da caixa nas capturas, ainda fora dela: a caixa do detector e a do gabarito não incluem a carga do teto.

Capturas em `data/captures/`, fora do git, a 17, 22 e 28 s: `showcase01-pt-BR-1920-t*.png`, `showcase01-en-1920-t*.png` e `showcase01-pt-BR-1600-t*.png`. As da primeira versão, com o painel sobre a carga, ficaram em `data/captures/before-panel-fix/`.

## Verificação, seção 15
A partir de `vision/`, com `uv sync --locked --group gpu` e a GPU livre.

| Comando | Resultado |
|---|---|
| `uv run ruff format --check .` | 360 arquivos já formatados |
| `uv run ruff check .` | All checks passed |
| `uv run pyright` | 0 erros, 6 avisos (o `carla` não está no ambiente) |
| `uv run python tools/check_licenses.py` | all dependency licenses are accepted |
| `uv run pytest --cov` | 1993 passaram, 2 pulados, 0 falhas, cobertura 82%, 3 min 55 s |

Sem exclusões, com os testes de GPU incluídos, e com `ARGOS_REAL_EVALUATION_TEST` sem definir. Os dois pulados, conferidos com `-rs` nos arquivos que têm `skip` (não repeti a suíte inteira para listar), são `tests/evaluation/assessment/test_evaluate_real.py`, pulado por falta de `ARGOS_REAL_EVALUATION_TEST=1`, e `tests/evaluation/test_validation_scenarios.py:272`, pulado porque esta máquina não permite criar links. Outros testes com `skip` condicional passaram nessa conferência: tela para abrir janela, leitura de vídeo e pastas de dados presentes.

Antes, os seis arquivos de teste que usam a GPU passaram um por vez (`test_model_adapters` 12, `test_siglip_text` 8, `test_models_offline` 4, `test_siglip_scorer` 1, `test_live_against_recording` 1 e `test_process_flow` 2).

`tests/cli/test_player_frames.py::test_the_window_can_wait_until_a_few_frames_are_ready_or_the_video_is_over` falhou uma vez em cinco rodadas de `tests/cli`. Ele esperava `has_buffered(3)` num laço sem prazo (o `Event` nunca era acionado) e logo conferia `has_buffered(50)`, que só fica verdadeiro quando a thread de leitura termina. O defeito era só do teste, e o código do player não mudou. Corrigido num commit próprio: cada condição é esperada separadamente por até 5 s, com `wait_until`. Nenhum outro teste do arquivo tinha a mesma suposição (os outros esperam com prazo ou conferem uma fila já terminada). Prova: o arquivo rodou 50 vezes seguidas, um processo por vez, sem nenhuma falha, e `tests/cli` inteiro 5 vezes sem falha (175 passaram em três, 174 passaram e 1 foi pulado em duas; não conferi qual, e os candidatos são os testes de janela, que pulam quando o Tk não abre uma tela).

## O que não foi verificado
- A medida do player com o gravador real do autor e o DPI no monitor dele. A máquina desta sessão tem tela de 2560x1600.
- A conferência a olho do player foi minha, em capturas de poucos instantes. O autor revê o vídeo quadro a quadro (CA-18).
- O encadeamento `process`, `search` e `play` foi rodado de verdade só no showcase01.

## Para o autor decidir
- O que publicar do showcase01: o procurado ficou em primeiro nos dois idiomas, com a carga no teto não observada, e a caixa mostrada no vídeo não inclui a mala.
- Se o `README` ganha o resultado do showcase01 e quando entram o vídeo e o GIF.
