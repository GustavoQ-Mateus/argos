# Relatório da implementação, spec 0.1.0, alicerce

Sessão implementadora única. Branch `feature/alicerce`, a partir do commit `b01d912`. Sem push, PR, merge ou tag.
Verificado em Windows 11, com Python 3.13.18 e uv 0.13.14. O CI no Linux só roda no PR.

## Decisões do autor registradas
1. **Licenças fora da lista da ADR 0003.** Entram como exceção, cada uma com o motivo: `waitress` (ZPL-2.1, só no Windows), `cffi` (MIT-0), `pillow` (MIT-CMU), `numpy` (0BSD e CC0-1.0) e `matplotlib` (licença própria baseada na PSF). Os casos de metadado ruim, `huey` e `skops` (UNKNOWN), foram lidos nos arquivos de licença instalados e são MIT.
2. **`nvidia-smi` instalado, mas com erro, código de saída diferente de zero ou estouro do tempo:** a execução é recusada. Só a falta do programa grava `none`.
3. **Interface pública de `vision`:** só o pacote `argos.vision`. `matching` não pode importar nenhum `argos.vision.*`.

Ajustes passados pela orquestradora:
- GPL: exceção autorizada só para a GPL-3.0-or-later WITH GCC-exception-3.1, das bibliotecas do GCC embutidas. O numpy tem o mesmo caso do scipy, no `LICENSE.txt` dele (`libgfortran`). Qualquer outra GPL ou AGPL pararia o trabalho.
- Cada exceção vale para o par pacote e licença. Se a licença do pacote mudar, a verificação falha. Pacote ausente no sistema, como o `waitress` no Linux, não é erro.
- CA-11 também testa o caso permitido: `matching` importa `argos.vision` e passa, mesmo com `argos.vision` importando os próprios submódulos.
- A duração é medida pelo próprio registro e gravada no fim, também quando a execução falha. A recusa do CA-06 vale para todos os outros campos.

## Critérios de aceite
Comandos a partir de `vision/`, salvo indicação. A suíte inteira tem 257 testes, e todos passaram, com 95% de cobertura. Sem os 18 de integração, que o hook `Stop` pula, são 239.

| Id | Resultado | Como foi verificado |
|---|---|---|
| CA-01 | Verificado | Clone novo fora da pasta do projeto, criado da branch local, sem `.env`. `uv sync --locked` instalou 116 pacotes, `uv run argos experiment smoke --seed 7` terminou com código 0 e `uv run argos data verify` também. No clone, `uv run pytest -q` deu 229 testes passando (antes das últimas correções). Repeti o clone com `UV_CACHE_DIR` e `UV_PYTHON_INSTALL_DIR` vazios e `UV_PYTHON_PREFERENCE=only-managed`: o uv baixou o CPython 3.13.18, instalou os 116 pacotes e o `smoke` terminou com código 0 |
| CA-02 | Verificado | `tests/platform/test_config.py` e `tests/cli/test_startup.py`: valor inválido e `ARGOS_` desconhecida, vindos do ambiente e do arquivo `.env`, encerram com código diferente de zero (2), com o nome da variável e sem o valor |
| CA-03 | Verificado | `tests/platform/test_logs.py` e `test_real_smoke_process_writes_only_json_lines_and_leaves_no_stray_folders` em `tests/cli/test_experiment_commands.py`: processo real do `smoke` num banco novo, sem `CI` nem `PYTEST_CURRENT_TEST`, e cada linha da saída de erro é JSON com `level`, `timestamp` em UTC, `event` e `run_id` quando há. **Limite:** isso vale para os comandos da própria linha de comando. O `experiment ui` repassa as linhas do servidor do MLflow, que não são JSON |
| CA-04 | Verificado | `tests/platform/experiments/test_tracker.py` (integração, MLflow e SQLite reais) lê a execução e confere parâmetros, tags `argos.*`, `library.<nome>`, `duration_seconds` e o estado. `test_service.py` roda o `smoke` inteiro |
| CA-05 | Verificado | `test_smoke.py` e `test_service.py`: mesma semente dá métricas idênticas, e sementes diferentes dão métricas diferentes. A duração fica fora da comparação |
| CA-06 | Verificado | `test_metadata.py`: 21 casos, um por campo e forma de falha, e a recusa lista o campo. `test_refused_run_creates_nothing` e `test_smoke_is_refused...` confirmam que nenhuma pasta de dados é criada. A duração não é campo que o chamador informe, e há teste disso |
| CA-07 | Verificado | `test_collectors.py` com repositório git temporário: arquivo alterado e arquivo novo contam como alteração. `test_tracker.py` confere as tags `git_dirty=true` e `publishable=false`, e que a execução termina normalmente. Uma execução que falha, inclusive ao começar (recusa real do MLflow para um nome de parâmetro inválido), fica `FAILED` e com `duration_seconds` |
| CA-08 | Verificado | `test_service.py` e `tests/cli/test_data_commands.py`: grava todos os campos obrigatórios, recusa arquivo fora de `data/` (inclusive `../` e pasta irmã com o mesmo prefixo), recusa o mesmo caminho com conteúdo diferente, e o manifesto passa pelo contrato |
| CA-09 | Verificado | `data verify` falha, com código 1, e diz o caminho e o motivo (`changed` ou `missing`) de cada arquivo |
| CA-10 | Verificado | `test_model.py`: mesmo hash com outra ordem de campos e de arquivos, e com LF ou CRLF. O hash do manifesto vazio bate com o SHA-256 da forma canônica escrita à mão no teste |
| CA-11 | Verificado | `tests/architecture/test_import_rules.py`: os 5 contratos passam no pacote real, 17 casos proibidos quebram o contrato certo num pacote temporário, e o caso permitido passa. O `import-linter` cobriu tudo, sem contorno |
| CA-12 | Verificado | `test_ui.py`, `test_privacy.py` e `test_experiment_commands.py` conferem os argumentos (`--host 127.0.0.1`) e as variáveis, em processo sem `CI`. Conferência manual: `uv run argos experiment ui --port 5057` abriu, `/health` respondeu 200 em `127.0.0.1`, e `Get-NetTCPConnection` mostrou um único `Listen`, em `127.0.0.1`. Encerrei a árvore de processos que abri |
| CA-13 | Verificado | `tests/repository/test_tracked_files.py`: `git ls-files -- data` vazio e `data/` ignorado em qualquer nível |
| CA-14 | Verificado | `tests/licenses/test_check_licenses.py`: lista reduzida rejeita o que a completa aceita, GPL, AGPL, UNKNOWN e não comercial falham, inclusive "MIT OR GPL" e "GPL; MIT", e a exceção deixa de valer se a licença muda. Sem o arquivo de exceções, o comando real sai com 1 e nomeia os 8 pacotes esperados (7 no Linux, sem o `waitress`) |
| CA-15 | Parcial | Windows: `ruff format --check`, `ruff check`, `pyright` (0 erros, strict, inclusive testes) e `pytest --cov` (95% de cobertura) passam. **Falta o CI**, que só roda no PR |
| CA-16 | Não verificável aqui | Só no PR. Conferi que os ids dos jobs são `lint-test`, `segredos`, `vulnerabilidades`, `codeql-python` e `codeql-actions`, sem `name`, em `test_workflows.py`. O CI não rodou, então não sei se o Trivy acha algo no lockfile |
| CA-17 | Verificado | `test_workflows.py` e busca nos workflows: toda ação por SHA de 40 caracteres, com a versão em comentário, e a imagem do gitleaks por hash. Nenhum `pull_request_target` |
| CA-18 | Verificado | Existem `LICENSE`, `SECURITY.md`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, os três modelos de issue, os dois READMEs com as mesmas 9 seções e o aviso de vigilância, `docs/vitrine.md`, a seção 15 do `AGENTS.md` e `docs/referencias.md`. Sobraram `< >` só como modelo do `pull_request_template.md`, que é o desenho dele, e em `internal/<dominio>` e na frase que descreve o campo, no `AGENTS.md`. Falta a revisão no PR |

Resto da verificação do handoff: `uv run python tools/check_licenses.py` passa (código 0), `uv run argos data verify` passa com o manifesto vazio, e `git status --short` está vazio. Nenhuma pasta `mlruns/` ou `mlartifacts/` apareceu fora de `data/mlflow/`.

## Comando de licenças
`uv run python tools/check_licenses.py`, em `vision/`. Roda o `pip-licenses` (`--from=mixed`) e avalia cada pacote. Qualquer menção a GPL ou AGPL no metadado falha, mesmo ao lado de uma licença aceita, a menos que haja exceção. Fora isso, "A OR B" e termos separados por `;` valem como alternativas, e "A AND B" exige as duas. Termo com mais de 120 caracteres é texto livre e nunca conta como licença aceita. O arquivo `vision/license-exceptions.toml` guarda as exceções. Entrou na seção 15 do `AGENTS.md`, nos READMEs e no CI.

## Dependências diretas
Versões resolvidas pelo `uv` no índice do PyPI e gravadas em `vision/uv.lock`, com `==` em `vision/pyproject.toml`.

| Dependência | Versão | Página |
|---|---|---|
| mlflow | 3.18.2 | https://pypi.org/project/mlflow/ |
| pydantic | 2.14.4 | https://pypi.org/project/pydantic/ |
| pydantic-settings | 2.16.4 | https://pypi.org/project/pydantic-settings/ |
| structlog | 26.1.0 | https://pypi.org/project/structlog/ |
| typer | 0.29.4 | https://pypi.org/project/typer/ |
| ruff | 0.17.8 | https://pypi.org/project/ruff/ |
| pyright | 1.1.414 | https://pypi.org/project/pyright/ |
| pytest | 9.2.0 | https://pypi.org/project/pytest/ |
| pytest-cov | 7.1.0 | https://pypi.org/project/pytest-cov/ |
| import-linter | 2.18 | https://pypi.org/project/import-linter/ |
| jsonschema | 4.26.0 | https://pypi.org/project/jsonschema/ |
| pip-licenses | 6.0.2 | https://pypi.org/project/pip-licenses/ |
| uv | 0.13.14 | https://docs.astral.sh/uv/ |
| uv_build | `>=0.13.14,<0.14.0`, só para montar o pacote | https://pypi.org/project/uv-build/ |

**Documentação.** O Context7 estava sem login, e eu não abri a documentação oficial das versões, como o handoff pede em "Como trabalhar". Li o comportamento no código e na ajuda das próprias versões instaladas: `mlflow ui --help`, a telemetria e a configuração de logs do MLflow, os contratos do `import-linter` e a validação de `format` do `jsonschema`. As páginas da tabela são a referência de cada pacote, não prova de que eu as li.

Ações do CI, conferidas no repositório oficial pela API do GitHub em 2026-12-18: `actions/checkout` v4.4.0 (`11d5960a...`), `astral-sh/setup-uv` v10.4.2 (`36300bab...`), `github/codeql-action` v4.39.7 (`536ab0cf...`, tag anotada seguida até o commit) e `aquasecurity/trivy-action` v0.36.0 (`ed142fd0...`, idem). A imagem `ghcr.io/gitleaks/gitleaks` v8.30.1 usa o digest do índice multiarquitetura, lido do registro. Mantive a linha v4 do checkout, que já era a usada. Há versões mais novas, como a v7.0.1, que o Renovate vai propor.

## Correções do /code-review
Cinco correções, cada uma em um commit, com o teste que reproduz escrito antes do código. Nada do que a orquestradora mandou deixar como está foi mexido: o `nvidia-smi` com erro continua recusando a execução, e o `redact_home` ficou igual.

| # | Problema | Correção | Commit |
|---|---|---|---|
| 1 | `ARGOS_DATA_DIR` vazio ou só com espaços, no ambiente ou no `.env`, virava a raiz do repositório | Valor em branco é recusado como inválido, com o nome da variável (`test_config.py`, 6 casos) | `cc3582f` |
| 2 | Se a gravação da duração falhasse, `set_terminated` não rodava, a execução ficava `RUNNING` e o erro original era trocado | O `set_terminated` roda sempre. Com erro no corpo, o erro original segue e a execução fica `FAILED`. Com corpo bom e duração que falha, a execução fica `FAILED` e o erro da duração sobe. O teste injeta a falha só na métrica de duração de uma execução real | `06174ea` |
| 3 | Mesmo caminho e mesmo hash com outra origem, licença, endereço, cenário, semente ou uso dizia que registrou e não mudava nada | Recusa com o código `path_already_registered_with_other_metadata`. Repetir com tudo igual continua aceito sem mudar nada | `3f3fcef` |
| 4 | Erro do sistema de arquivos em `data add`, `data verify` e `experiment ui`, e `.env` fora de UTF-8, saíam como traceback | `data add` devolve `file_unreadable` e `manifest_not_writable`, `data verify` marca o arquivo como `unreadable`, `experiment ui` registra `data_dir_not_writable`, e o `.env` ilegível vira `ConfigurationError` com a variável `.env`. Saída de erro diferente de zero, JSON e sem caminho absoluto | `cdd2021` |
| 5 | Com o experimento `argos` apagado pela tela do MLflow, todo `smoke` falhava | O rastreador recusa antes de criar a execução, com `ExperimentDeletedError`, e a linha de comando registra o evento `experiment_deleted`, que manda restaurar na tela. Nada é restaurado sozinho | `e96cb25` |

Limite do item 4: o arquivo de dados ilegível e a falha de leitura do manifesto são simulados nos testes, porque travar arquivo é diferente no Windows e no Linux. A escrita do manifesto somente leitura, o `.env` fora de UTF-8 e a pasta `mlflow` ocupada por um arquivo são reais.

## Exceções de licença
Cada uma está em `vision/license-exceptions.toml`, com o motivo.

| Pacote | Licença no metadado | Motivo |
|---|---|---|
| cffi | MIT-0 | Variante da MIT sem cláusula de atribuição |
| huey | UNKNOWN | Sem campo de licença. O arquivo de licença é MIT |
| skops | UNKNOWN | Idem, MIT |
| pillow | MIT-CMU | Id SPDX da licença histórica do Pillow, estilo MIT |
| waitress | ZPL 2.1 | Permissiva e compatível com a GPL. Só no Windows, exigida pelo MLflow |
| matplotlib | licença própria | Baseada na PSF, também declarada no classificador |
| numpy | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 | 0BSD e CC0-1.0 são permissivas. O `LICENSE.txt` cita ainda a `libgfortran`, GPL-3.0-or-later WITH GCC-exception-3.1 |
| scipy | BSD License, com o texto de avisos | O texto lista a `libgfortran`, GPL-3.0-or-later WITH GCC-exception-3.1, coberta pela GCC Runtime Library Exception. É o caso único que o autor autorizou |

## Menções à GPL que o verificador não vê
O verificador lê só o metadado do pacote, e qualquer GPL ou AGPL ali falha, salvo a exceção autorizada do scipy. As menções abaixo estão em avisos de componentes embutidos, fora do metadado, e **não são a licença do pacote**. Por decisão do autor, ficam registradas aqui, sem exceção nova, e ele vai revisar no terminal de planejamento:
- **numpy:** a `libgfortran`, no `LICENSE.txt`. É o mesmo caso do scipy.
- **matplotlib:** FreeType embutido, "FTL OR GPL-2.0-or-later". Vale a FTL. O texto do metadado cita a GPL, e por isso a exceção dele fala disso.
- **pillow:** avisos de bibliotecas embutidas, entre elas scripts do xz sob GPL.
- **pyarrow:** componente embutido com licença dupla "BSD ou GPLv2", aparentemente o zstd.
- **gitdb:** arquivos de teste do git, sob GPL.

Todos chegam por dependência indireta do MLflow.

## Supressões de tipo
Três, cada uma numa linha só, porque a biblioteca não tem tipos suficientes:
- `src/argos/platform/config.py`: `Settings(_env_file=...)`, o parâmetro especial do `pydantic-settings` não aparece na assinatura gerada.
- `tests/platform/manifest/support.py` e `test_contract.py`: `iter_errors` e `check_schema` do `jsonschema` têm tipo parcialmente desconhecido.

## Desvios do handoff e decisões minhas
- **`.env.example`.** A escrita foi bloqueada pela regra de negação de leitura de `.env.*`, que vale também para a escrita. Não contornei. O autor criou o arquivo no commit `204e98c`, e a regra continua igual.
- **Exceção do matplotlib.** O texto de licença dele é próprio, não bate com a lista aceita e cita a GPL por causa do FreeType embutido.
- **Documentação oficial não consultada**, como explicado na seção das dependências.
- **Telemetria.** Tirei um teste de controle que importava o MLflow sem desligar a telemetria, porque o `import mlflow` já cria o cliente de telemetria nesse caso, e o teste enviaria dados de uso da máquina. O teste que fica confere que, com o pacote importado, a telemetria está desligada.
- **Execução que falha ao começar.** O `try` do rastreador cobre os parâmetros e o `bind_run_id`, para a duração ser gravada e o estado ser `FAILED` também nesse caso. Isso nasceu da revisão final.
- **Texto longo de licença** é comparado pelos primeiros 120 caracteres, com espaços reduzidos a um.
- **Logs.** (Detalhe do CA-03.) O MLflow instala um formato de log em texto próprio, que quebraria o CA-03. O processo da linha de comando define `MLFLOW_CONFIGURE_LOGGING=false`, e os logs da biblioteca passam pelo mesmo JSON. O servidor da tela, que é outro processo, mantém os logs dele. As variáveis do MLflow são definidas quando `argos.platform.experiments` é importado, antes do `import mlflow`. Exceções em log viram só `error_type`, sem mensagem nem traceback, e o diretório pessoal é trocado por `~`.
- **Tela do MLflow** com `--no-serve-artifacts --default-artifact-root`, para não criar `mlartifacts/` e não abrir o proxy de artefatos.
- **`data add`** lê o caminho a partir da pasta onde o comando roda. Dentro de `vision/`, é `../data/<arquivo>`.
- **Exemplo do `data add` nos READMEs** dizia `data/<arquivo>` e falhava a partir de `vision/`. Corrigido para `../data/<arquivo>`, sem mudar o comando, e todos os comandos das seções Run e Verify foram rodados literalmente a partir de `vision/`.
- **Execução sem alteração.** Arquivo novo não rastreado conta como alteração sem commit.
- **Testes** usam `--import-mode=importlib` e `pythonpath = ["."]`, para a pasta `tests/platform` não esconder o módulo `platform` da biblioteca padrão.
- **Marcador `e2e`** registrado, mas ainda sem teste, porque o hook `Stop` já o menciona.
- **Avisos de bibliotecas.** Tirei o `warnings.simplefilter("default")`, que fazia o `smoke` imprimir um aviso de depreciação do SQLAlchemy a cada execução. O `ResourceWarning` que a suíte mostrava vinha de um teste meu, que não fechava a conexão SQLite, e foi corrigido.

## O que ficou em aberto ou precisa do autor
1. **Revisar as menções à GPL** da seção acima, e decidir se a lista da ADR 0003 ganha as licenças das exceções. Hoje a lista aceita não muda.
2. **O CI ainda não rodou.** O Trivy, o gitleaks e o CodeQL não foram executados aqui, porque não há Docker nem esses programas na máquina. O conjunto de pacotes do Linux também só será visto no PR. Só `gunicorn` (MIT, pela página do PyPI) tem marcador de plataforma e não está instalado no Windows. Se o `pip-licenses` achar outra licença no Linux, a exceção precisa ser acrescentada.
3. **Antes do PR:** ligar o relato privado de vulnerabilidades em Settings, Security, porque `SECURITY.md` e o link dos modelos de issue dependem disso.
4. **Depois do merge:** `scripts/configurar-repo.sh GustavoQ-Mateus/argos lint-test,segredos,vulnerabilidades,codeql-python,codeql-actions`. A lista é explícita, porque o script só detecta `lint-test`, `segredos` e `vulnerabilidades`. A conta ativa do `gh` conferida é `GustavoQ-Mateus`.
5. **Tag `v0.1.0`** e release, e o changelog da spec, que eu não alterei, como o handoff pede.
6. **Lista "Verificação" da spec.** A spec pede que o comando de licenças entre nela, mas eu não posso editar specs. O comando é `uv run python tools/check_licenses.py`, e a orquestradora precisa acrescentá-lo.
7. **Vitrine.** Escrevi "entrega no merge do PR" como data da última spec, porque a 0.1.0 só vira `Entregue` no merge.
8. Os problemas de formatação de fim de linha (CRLF) que o git avisa no Windows são tratados pelo `.gitattributes` com `eol=lf`.
