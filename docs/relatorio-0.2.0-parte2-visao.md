# Relatório 0.2.0, parte 2, passo 6, a visão

Sessão: argos implementador 3 0.2.0
Branch: `feature/primeiro-veiculo`, só local
Escopo: detecção, rastreamento, passagens, características e índice. Não toca AWS, `infra/`, `vision/scenarios`, o gerador, o `data-manifest.json` nem `data/carla-probe`.

## Commits
| Commit | O que entrega |
|---|---|
| `9830f7a` | Domínio da visão atrás de portas e contratos novos no `.importlinter` |
| `83fb25c` | Índice SQLite, arquivo de limites e JSON de depuração |
| `6f01cb1` | Adaptadores do RF-DETR, dos rastreadores e do SigLIP 2, com os stubs de tipos |
| `b190afc` | Comando `argos process` |
| `5782493` | Recusa vídeo inválido antes de carregar os modelos e confere as caixas no quadro original |

## O que foi feito
- **Domínio** em `vision/domain`, sem biblioteca de modelo: `ports.py` (FrameSource, Detector, Tracker com `reset`, FeatureObserver, PassageIndex), `tracks.py` (rastros por identidade, fechados depois de um atraso), `crops.py` (até 5 recortes por passagem), `observation.py`, `process.py` (`process_video`, que devolve quadros, passagens e segundos por etapa) e `limits.py`.
- **Adaptadores** em `vision/adapters`, os únicos que importam `rfdetr`, `trackers`, `supervision`, `torch` e `transformers`: `rfdetr_detector.py`, `tracker_adapter.py`, `siglip_observer.py`, `sqlite_index.py`, `frame_source.py` (FFmpeg), `gpu_memory.py`, `limits_file.py` e `debug_report.py`. Não há `cv2` em código nosso.
- **CLI**: `argos process <video> --camera --detector --tracker --precision`, com `--siglip-precision`, `--limits-file`, `--set nome=valor` e `--index-id`. Grava `data/index/<id>.sqlite` e `data/index/<id>.debug.json`.
- **Arquitetura**: dois contratos novos no `.importlinter` (agora 10). Um fecha as bibliotecas de modelo nos adaptadores da visão, outro proíbe `cv2` em qualquer código do projeto. Cada um tem casos negativos em `test_import_rules.py`.

## Decisões de desenho
| Ponto | Decisão |
|---|---|
| Limites | Objeto `Limits` passado de fora. `vision/limits.provisional.json` traz só os padrões das bibliotecas, cada um com a origem. O que não tem padrão de biblioteca é `null` e obrigatório por `--set`. O JSON de depuração marca tudo como provisório |
| 64 px | Não é constante de `small_image`. O limite de largura mínima do recorte fica em `Limits` para a parada C |
| Ordem dos motivos | Sem recorte utilizável: parte fora de vista (nenhuma caixa longe da borda) vem antes de imagem pequena. Abaixo do limite de confiança de cada grupo: confiança baixa |
| Tipo do veículo | Vem da classe do detector, por votação entre os quadros, com a confiança média do detector |
| Carroceria, cor e carga | SigLIP 2, com frases por grupo, softmax dentro de cada grupo e média sobre os recortes |
| Demais características | `not_supported_yet`. As regiões voltam sempre vazias e região vazia não vira não observada (teste) |
| Recortes | Descartados os que tocam a borda ou são mais estreitos que o limite. Entre os que ficam, vence a nitidez (variância do laplaciano em numpy), com intervalo mínimo no tempo. Memória limitada a 5 recortes por rastro |
| Classes do detector | O RF-DETR 1.13.0 devolve os IDs brutos do COCO (carro 3, moto 4, ônibus 6, caminhão 8). O mapeamento vem da tabela da biblioteca por nome, e um teste confere. Van fica fora |
| Índice | `user_version` = 1, consultas parametrizadas, transação curta, recusa abrir outra versão sem tocar no arquivo. Guarda caixas, vetores SigLIP de cada recorte, o vídeo (caminho, taxa, tamanho, duração) e os modelos com rastreador e precisão. Sem placa e sem gabarito |

## Verificação
| Comando, a partir de `vision/` | Resultado |
|---|---|
| `uv run ruff format --check .` | todos os arquivos já formatados |
| `uv run ruff check .` | sem avisos |
| `uv run pyright` | 0 erros, 6 avisos, todos do `carla` |
| `uv run pytest --cov`, no estado final da branch | 1471 passed. Domínio da visão com 100% de cobertura de linha e de ramo nos arquivos novos, e adaptadores entre 88% e 100% (o resto é o caminho de erro de bibliotecas de modelo) |
| `uv run python tools/check_licenses.py` | todas as licenças aceitas |
| Ambiente sem o grupo `gpu`, como o CI, em uma pasta à parte | `pytest tests/vision tests/cli tests/architecture`: 200 passed, 4 skipped (os módulos de adaptador, que pedem as bibliotecas de modelo), e `pyright` com 0 erros |

Critérios desta parte:
- **CA-09**: o contrato `no-evaluation` passa, e `test_without_ground_truth.py` roda o caso de uso num processo em que `argos.evaluation` não pode ser importado.
- **CA-10**: `test_models_offline.py` carrega o RF-DETR Medium e o SigLIP 2 e detecta com `socket.connect`, `connect_ex`, `create_connection` e `getaddrinfo` bloqueados, e nenhuma tentativa de rede foi feita. Peso com hash trocado, inclusive um peso real com um byte mudado, é recusado antes de abrir (o construtor do modelo não é chamado).
- **Fluxo completo**: `test_process_flow.py`, marcador `integration`, na RTX 4060, com o vídeo de depuração copiado para uma pasta sem gabarito. Passou, e confere o índice lido de volta, as caixas em pixels do quadro original (todas dentro de 1920x1080 e alguma passando de 640, o que separa do caso de caixas na escala da entrada do modelo) e o JSON de depuração, com os cinco tempos e o pico de memória de vídeo maior que zero.
- **Vídeo inexistente**: o comando recusa antes de carregar qualquer modelo (teste com o carregamento do detector proibido).

Nenhum número de acerto ou de velocidade dos vídeos de depuração entra neste relatório, e nenhum limite foi escolhido neles.

## Desvios e pontos de atenção
1. O `uv sync --locked` não foi rodado na pasta compartilhada, porque ele removeria o grupo `gpu` do ambiente que a outra sessão usa. O ambiente do CI foi imitado em uma pasta à parte.
2. Os stubs de `vision/typings` (`torch`, `transformers`) são compartilhados com o avaliador. Só acrescentei: `BatchFeature` passou a `Mapping[str, Tensor]` e os parâmetros do processador de texto e imagem ficaram opcionais. Entraram stubs novos para `rfdetr`, `supervision` e `trackers`.
3. As frases do SigLIP 2 (por exemplo "a car with a box on the roof") foram escritas antes da parada C e não foram validadas. Mudar a redação é uma escolha que muda o acerto, então conta como limite da parada C.
4. Os rastreadores da biblioteca só confirmam um rastro depois de `minimum_consecutive_frames`, e os primeiros quadros dele não entram nas caixas da passagem. É o padrão da biblioteca, não escolha nossa.
5. A carroceria também é observada em ônibus, caminhão e moto, porque a visão não filtra por tipo, e a comparação em `matching` já resolve esses casos pelo tipo. Pelo glossário, carroceria só vale para o tipo carro, então **no passo 8 a carroceria só é medida em carros**.
6. O mínimo de quadros por passagem e o atraso de fechamento ficam sem valor no arquivo provisório, por regra. Quem depura passa os valores por `--set`.

## Aviso da P-04
A spec pede o aviso de que o projeto não é para uso real na saída da linha de comando. Ele está em `vision/src/argos/cli/messages/pt-BR.json` e `en.json`, nunca no código, e `show_product_notice()` em `argos/cli/notice.py` o escreve nos dois idiomas no fluxo de erros, para não sujar a saída que o `search` terá em JSON. O `argos process` já o mostra. Todo comando de produto novo (`search`, `evaluate`, `play`) chama a mesma função no começo. Testes em `tests/cli/test_product_notice.py`: as duas línguas têm as mesmas chaves, o texto não aparece em nenhum `.py` e o `process` o mostra.

## Frases do SigLIP 2 usadas
Escritas antes da parada C e não validadas. Entram na parada C como limite.
| Grupo | Frases, na ordem dos valores |
|---|---|
| Carroceria | `a photo of an SUV`, `a photo of a hatchback car`, `a photo of a sedan car`, `a photo of a coupe car`, `a photo of a station wagon` |
| Cor | `a photo of a {cor} car`, com a cor em inglês: black, white, gray, silver, red, blue, green, yellow, orange, brown |
| Carga no teto | `a car with a box on the roof` e `a car with an empty roof` |

## Para os passos 7 e 8
A spec exige e é fácil esquecer:
- Atualizar o modelo de ameaças com as linhas P-03, P-04, P-07, C-02, C-04, L-04 e N-01 a N-05, apontando os arquivos e testes que as cumprem. Nesta parte, a P-04 cumpre-se pelo aviso acima, e a C-04 e a L-04 pelos limites de leitura de vídeo do `ffmpeg_reader.py`.
- O relatório da avaliação mostra à parte as vans (que saem como carro ou caminhão), os veículos com menos de 64 px, o acerto por clima e luz, o tempo de abertura do `search`, o p95 de 100 buscas e a velocidade comparada aos 80 quadros por segundo do MVP.
- Carroceria só é medida em carros.

## O que não foi verificado
- Velocidade, memória e acerto nos 8 vídeos de validação novos: são da parada C.
- O CI no GitHub: nada foi enviado.
