# Handoff da spec 0.2.0, parte 3: correções da revisão antes do PR

Situação: concluído em 2026-12-22, com o resultado em `docs/relatorio-0.2.0-parte3-fechamento.md`.

O `/code-review` da branch, em 2026-12-22, achou 11 problemas. A orquestradora conferiu cada um no código. Dez são corrigidos aqui, e o da van vira limitação registrada na spec.

## Regras
- Não rodar `argos evaluate`, nem mudar modelo, frase, `vision/limits.json`, catálogo de veículos ou gabarito. O resumo publicado não muda.
- As 20 frases da avaliação e as duas do cenário de divulgação precisam ser lidas exatamente como antes, com teste que comprove.
- Cada correção começa pelo teste que reproduz o erro. Um commit por correção, sem push.
- Fora desta lista, nada muda.

## Correções
| N | Onde | Erro | Correção |
|---|---|---|---|
| 1 | `matching/domain/vocabulary.py`, `PLATE_NUMBERS` | Placa com espaço, sem a palavra "placa" logo antes, e "placa: SIM 0A00" não são mascaradas. A placa sai no terminal e no JSON, contra a P-03 | Aceitar espaço ou hífen no padrão sem a palavra e pontuação depois de "placa" e "plate". Conferir que frase comum não vira placa |
| 2 | `matching/domain/query.py`, `parse_query` | Com duas cores, vale a ordem da lista interna, e não a da frase. "white car with a black roof" vira preto. O mesmo vale para carroceria e tipo | Vale a primeira da frase, e as outras saem como não reconhecidas |
| 3 | `cli/player/frames.py`, `stop` | Numa tela pequena, a mensagem para usar `--width` menor vira erro bruto, porque a leitura é encerrada sem ter começado | Só esperar a leitura se ela começou |
| 4 | `cli/player/selection.py`, `load_selection` | Dois índices da mesma câmera podem fazer o player abrir o vídeo errado | A busca recusa câmera repetida entre os índices, com mensagem clara. O contrato não muda |
| 5 | `evaluation/generator/collect.py` | Cópia interrompida pode ficar incompleta para sempre | Copiar para pasta temporária, renomear no fim e conferir o registro no manifesto antes de pular |
| 6 | `platform/cloud/service.py`, `fetch` e `unsaved_work` | O `down` não avisa que a sessão terminou com falha | Ler `done.json`. Com falha ou sem o arquivo, o `fetch` avisa, e o `down` só segue pela confirmação que já existe no modo forçado |
| 7 | `vision/adapters/ffmpeg_reader.py`, `frames` | O limite de 900 segundos conta também o tempo dos modelos, e um vídeo longo em máquina lenta perde todo o trabalho | Contar só o tempo de cada leitura |
| 8 | `cli/search_command.py`, `DEFAULT_LIMIT` | O JSON leva só 5 candidatos, e o player marca no máximo 5 veículos. O README diz que todos ganham caixa | O JSON leva todos os candidatos, e `--limit` vale só para a lista do terminal. O texto de ajuda acompanha |
| 9 | `matching/domain/comparison.py` | Procurar van ou picape diz que todo veículo divergiu, mas o detector ainda não separa esses tipos | Responder não observado, com o motivo "ainda não suportada" |
| 10 | `cli/process_command.py`, `cli/search_command.py` | Limite inválido ou índice danificado termina em erro bruto | `ValueError` dos limites vira `LimitsError`, e `sqlite3.Error` vira `IndexFileError` no adaptador |

Os caminhos partem de `vision/src/argos/`.

## Como fechar
Rodar a verificação da seção 15 do `AGENTS.md` com o grupo `gpu`, repetir as duas buscas do `showcase01` e comparar com os JSONs de `data/`: ordem, confiança e comparações iguais. Registrar o resultado em `docs/relatorio-0.2.0-parte3-fechamento.md`.
