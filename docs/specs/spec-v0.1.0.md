# Spec v0.1.0, alicerce

Status: Entregue
Classificação: Interno
Data: 2026-12-17
Branch: `feature/alicerce`

## Objetivo
Deixar o repositório pronto para a 0.2.0, sem nenhuma funcionalidade de produto. Só entra o que a próxima spec vai usar de verdade.

## Escopo
### 1. Projeto Python em `vision/`
Gerenciado por `uv`, com Python 3.13 e o pacote `argos` em `src/argos/`:

| Módulo | Conteúdo na 0.1.0 |
|---|---|
| `vision`, `matching`, `evaluation` | Só o pacote e o subpacote `domain`, vazios. Existem para o teste de arquitetura valer desde o primeiro código |
| `platform` | Configuração, logs, registro de experimentos e manifesto de dados |
| `cli` | Linha de comando `argos` |

Módulo vazio não ganha teste de exemplo, porque não há comportamento para testar. O teste de arquitetura já o cobre.

### 2. Ambiente com um comando
`uv sync --locked`, dentro de `vision/`, instala o Python fixado e todas as dependências. Não há outro passo obrigatório.

**Docker não entra na 0.1.0.** Ainda não existe serviço nem banco de servidor para subir: o MLflow usa um arquivo SQLite. O Docker Compose, previsto na seção 11 do `AGENTS.md`, entra na 0.9.0, com o PostgreSQL e o núcleo. O CI roda em Linux, então o projeto é verificado também fora do Windows.

### 3. Configuração validada na subida
| Variável | Padrão | Regra |
|---|---|---|
| `ARGOS_DATA_DIR` | `data`, na raiz do repositório | Pasta existente ou que possa ser criada. Caminho relativo parte da raiz |
| `ARGOS_LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING` ou `ERROR` |

Valor inválido, ou variável `ARGOS_` desconhecida, encerra a linha de comando com código diferente de zero e diz qual é a variável. O `.env.example` documenta cada uma.

### 4. Logs estruturados
Uma linha de JSON por evento, na saída de erro, com nível, horário em UTC, nome do evento e o id da execução quando houver. Como a linha de comando é um processo curto, esse id faz o papel do id de trace. O OpenTelemetry entra na 0.9.0, com o primeiro serviço.

### 5. Registro de experimentos, pela ADR 0009
- MLflow com banco em `data/mlflow/mlflow.db` e arquivos em `data/mlflow/artifacts`.
- Envio de dados de uso do MLflow desligado pelo próprio código.
- **Campos obrigatórios desta spec:** tipo da execução, semente, commit, indicação de alteração sem commit, versões do Python e das bibliotecas, GPU e driver, parâmetros, duração e hash do manifesto. Sem GPU, o valor gravado é `none`.
- Os campos próprios de geração, treino e avaliação entram com a spec que criar cada tipo.
- Sem um campo obrigatório, a execução não começa.
- Com alteração sem commit, a execução roda e fica marcada como não publicável.

### 6. Manifesto de dados
Arquivo `vision/data-manifest.json`, versionado no git, com o formato definido em `docs/contratos/data-manifest.schema.json`.

| Campo de cada arquivo | Obrigatório |
|---|---|
| Caminho dentro de `data/`, hash SHA-256, origem, licença e data em UTC | Sim |
| Endereço de onde foi baixado | Não |
| Cenário e semente | Só para arquivo gerado no CARLA |
| Uso: treino, validação ou avaliação | Só para cenário |

O hash do manifesto é calculado sobre uma forma única do conteúdo, para não mudar com a ordem dos campos nem com a quebra de linha do sistema.

### 7. Comandos
| Comando | O que faz |
|---|---|
| `argos experiment smoke --seed <n>` | Faz um cálculo pequeno e repetível e registra a execução. Testa a base de ponta a ponta |
| `argos experiment ui` | Abre a tela do MLflow só em `127.0.0.1` |
| `argos data add <arquivo>` | Acrescenta um arquivo de `data/` ao manifesto, com origem e licença informadas |
| `argos data verify` | Confere o hash de cada arquivo do manifesto e falha se algum faltar ou tiver mudado |

### 8. Teste de arquitetura
Com o `import-linter`, conforme as regras 1 a 3 da ADR 0001:
- `domain` de qualquer contexto não importa `platform`, `cli`, MLflow, PyTorch, OpenCV, CARLA nem biblioteca de rede ou banco;
- `vision` e `matching` não importam `evaluation`;
- `vision` não importa `matching`, e `matching` só importa a interface pública de `vision`;
- nenhum contexto importa `cli`.

A regra 4 é do núcleo em C# e entra na 0.9.0.

### 9. CI
- `ci-python.yml`, com o job `lint-test`: formatação, lint, tipos, testes com cobertura e licenças das dependências, rodando em `vision/`.
- Job de CodeQL no `seguranca.yml`, para Python e GitHub Actions, com os nomes `codeql-python` e `codeql-actions`.
- Todas as ações fixadas por SHA e a imagem do gitleaks por hash, com a versão em comentário, inclusive nos jobs que já existem.
- Permissões mínimas por job, sem credencial guardada depois do checkout e com tempo máximo.
- **Licenças, pela ADR 0003.** O `pip-licenses` falha se uma dependência tiver licença fora da lista aceita. Exceção fica num arquivo versionado, com o pacote e o motivo.
- Depois do merge, o autor roda `scripts/configurar-repo.sh` com a lista explícita de checks, para os novos virarem obrigatórios.

### 10. Projeto aberto
- `LICENSE` MIT, em nome de Gustavo Queiroz Mateus.
- `SECURITY.md`, com relato privado de falhas pelo GitHub.
- `CONTRIBUTING.md`, com o fluxo de spec, branch, PR e verificação.
- `CODE_OF_CONDUCT.md`, a partir do Contributor Covenant, com o mesmo contato que o autor já publica no projeto Neural Delta.
- Modelos de issue para erro e sugestão, com o link do relato privado de segurança.

### 11. Documentação
- READMEs em inglês e português com o estado atual, como instalar, rodar e verificar, e a licença.
- `docs/vitrine.md` preenchida só com o que existe.
- Seção 15 do `AGENTS.md` com os comandos de verificação desta spec.
- `docs/referencias.md` com uma linha por dependência nova.

## Avisos do README
Cada aviso entra quando passa a valer:

| Aviso | Origem | Entra em |
|---|---|---|
| Projeto de estudo, sem cliente, sem uso real e sem identificação de pessoas | Visão | Já está no README e é mantido |
| O projeto não deve ser usado para vigilância real | ADR 0003 e modelo de ameaças | 0.1.0, porque é quando a licença MIT passa a valer |
| Medir em simulação não prova que funcionaria na rua | ADR 0007 | 0.2.0, com o primeiro número |
| Crédito ao CARLA e aviso do Unreal Engine | ADRs 0003 e 0007 | 0.2.0, com o primeiro vídeo |
| Treinar em simulação não prova que funcionaria na rua | ADR 0007 | 0.3.0, com o primeiro treino |
| A leitura de placa é medida só em placas fictícias | ADR 0011 | 0.6.0, com a primeira leitura |
| O MVP não tem login e não deve ser exposto na internet | Modelo de ameaças | 0.9.0, com o primeiro serviço |

## Fora do escopo
- CARLA, vídeo, modelo de IA, GPU, Terraform e AWS, que entram na 0.2.0.
- Contrato da visão em Protocol Buffers e Buf, que entram na 0.2.0.
- Código em C#, TypeScript ou Go.
- Resumo público de avaliação em JSON, que entra na 0.2.0, com a primeira avaliação.
- Recusa de treino com cenário de avaliação, que entra na 0.3.0, com o primeiro treino. O campo de uso já existe no manifesto.
- DVC, que entra na 0.3.0.

## Dependências novas
| Dependência | Uso | Por quê |
|---|---|---|
| `uv` | Ambiente | Lockfile e versão do Python, pela seção 14 do `AGENTS.md` |
| `pydantic` e `pydantic-settings` | Execução | Configuração e manifesto validados |
| `structlog` | Execução | Log em JSON com o id da execução |
| `typer` | Execução | Linha de comando com tipos |
| `mlflow` | Execução | Registro de experimentos, pela ADR 0009 |
| `ruff`, `pyright`, `pytest` e `pytest-cov` | Desenvolvimento | Lint, formatação, tipos, testes e cobertura |
| `import-linter` | Desenvolvimento | Teste de arquitetura |
| `jsonschema` | Desenvolvimento | Confere o manifesto contra o contrato nos testes |
| `pip-licenses` | Desenvolvimento | Confere as licenças no CI |

As versões exatas ficam no `uv.lock`, escolhidas na implementação depois de consultar a documentação de cada uma.

## Critérios de aceite
| Id | Critério | Como verificar |
|---|---|---|
| CA-01 | Num clone novo, `uv sync --locked` em `vision/` prepara o ambiente, e `uv run argos experiment smoke --seed 7` funciona sem `.env` | Rodar num clone novo |
| CA-02 | Variável inválida ou `ARGOS_` desconhecida encerra com código diferente de zero e o nome dela na mensagem | Teste |
| CA-03 | Cada linha de log é JSON válido, com nível, horário em UTC, evento e id da execução quando houver | Teste que lê a saída |
| CA-04 | O `smoke` grava no MLflow todos os campos obrigatórios da seção 5 | Teste de integração que lê o registro |
| CA-05 | A mesma semente dá métricas idênticas, e sementes diferentes dão métricas diferentes | Teste |
| CA-06 | Sem qualquer um dos campos obrigatórios, a execução é recusada e nada é gravado | Teste com um caso por campo |
| CA-07 | Com alteração sem commit, a execução fica marcada como não publicável | Teste com repositório temporário |
| CA-08 | `data add` grava todos os campos obrigatórios, recusa arquivo fora de `data/`, e o manifesto é válido pelo contrato | Teste |
| CA-09 | `data verify` falha quando um arquivo muda ou some e diz qual | Teste |
| CA-10 | O hash do manifesto é o mesmo com campos em outra ordem e com quebra de linha do Windows ou do Linux | Teste |
| CA-11 | Cada regra de arquitetura da seção 8 falha diante de um import proibido | Teste com um caso por regra |
| CA-12 | A tela do MLflow só responde em `127.0.0.1`, e o envio de dados de uso fica desligado | Teste dos argumentos e da variável, e conferência manual do endereço |
| CA-13 | Nenhum arquivo de `data/` está no git | Teste |
| CA-14 | Uma licença fora da lista faz a verificação falhar | Teste com lista reduzida |
| CA-15 | Formatação, lint, tipos e testes passam em `vision/`, no Windows e no CI | Comandos da verificação e página do PR |
| CA-16 | O PR mostra verdes `lint-test`, `segredos`, `vulnerabilidades`, `codeql-python` e `codeql-actions`. Depois do merge, todos são obrigatórios na `main` | Página do PR e consulta da proteção da `main` |
| CA-17 | Nenhuma ação do CI é usada só por tag | Busca nos workflows |
| CA-18 | `LICENSE`, `SECURITY.md`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, modelos de issue, READMEs com a mesma estrutura e o aviso desta spec, vitrine, seção 15 do `AGENTS.md` e referências estão completos, sem campo `< >` para preencher | Revisão no PR |

## Impacto em contrato e schema
- Novo: `docs/contratos/data-manifest.schema.json`, versão 1.0.0.
- Sem banco de servidor e sem API.

## Impacto em segurança
| Ameaça | O que esta spec faz |
|---|---|
| C-01, dependência maliciosa | Lockfile, versões fixadas, ações por SHA e Trivy |
| C-05, PR que altera o CI | Permissões mínimas e nenhum `pull_request_target` |
| C-06, segredo no repositório | gitleaks mantido e `.env.example` sem segredo |
| C-07, número sem origem | Campos obrigatórios e marca de não publicável. A recusa de treino com avaliação fica para a 0.3.0, e o resumo público, para a 0.2.0 |
| L-01, acesso pela rede | Tela do MLflow só em `127.0.0.1` |

O modelo de ameaças é atualizado com os arquivos e testes que comprovam cada item e com os momentos da C-07.

## O que observar
Não há produção. O sinal é o CI, e teste instável é tratado como erro.

## Verificação
Em `vision/`:
```
uv sync --locked
uv run ruff format --check .
uv run ruff check .
uv run pyright
uv run pytest --cov
uv run argos experiment smoke --seed 7
uv run argos data verify
uv run python tools/check_licenses.py
```
O comando de licenças foi definido na implementação e também está na seção 15 do `AGENTS.md`.

## Ações do autor
1. Antes do PR: ligar o relato privado de vulnerabilidades no GitHub, em Settings, Security.
2. Fazer o merge por squash.
3. Depois do merge: rodar o script que torna os checks obrigatórios, com o comando que a orquestradora entregar.
4. Criar a tag `v0.1.0` e a release, ou autorizar a orquestradora a criar.

## Changelog
Entrega de 2026-12-18, pela sessão orquestradora com uma implementadora. Handoff em `docs/handoff-0.1.0-vision.md` e relatório em `docs/relatorio-0.1.0-vision.md`.

### O que entrou
- `vision/`: projeto `uv` em Python 3.13, contextos `vision`, `matching` e `evaluation` vazios, `platform` com configuração, logs em JSON, registro de experimentos e manifesto de dados, e a linha de comando `argos`.
- Raiz: `docs/contratos/data-manifest.schema.json`, `ci-python.yml`, jobs de CodeQL no `seguranca.yml`, `.env.example`, `LICENSE`, `SECURITY.md`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, modelos de issue, READMEs, vitrine, referências, seção 15 do `AGENTS.md` e modelo de ameaças.

### Decisões tomadas na implementação
- A duração é medida pelo próprio registro e gravada no fim, também numa execução que falha. A recusa do CA-06 vale para os outros campos.
- `nvidia-smi` instalado que falha ou estoura o tempo recusa a execução. Só a falta do programa grava `none`.
- `matching` só importa o pacote `argos.vision`, nunca um submódulo dele.
- Exceções de licença, por par pacote e licença, em `vision/license-exceptions.toml`: `cffi`, `huey`, `skops`, `pillow`, `waitress`, `matplotlib`, `numpy` e `scipy`. A GPL só passa nas bibliotecas do GCC embutidas no `numpy` e no `scipy`, que têm a exceção de uso do GCC.
- Menções à GPL em componentes embutidos, com licença dupla ou em arquivos de teste, ficam registradas no relatório sem exceção nova, por decisão do autor.
- `.env.example` criado pelo autor, porque a regra de permissão do Claude Code bloqueia esse arquivo para as sessões.

### Correções da revisão
Exemplo do `data add` nos READMEs com o caminho certo a partir de `vision/`. Pelo `/code-review`: `ARGOS_DATA_DIR` em branco é recusado; a execução sempre termina no MLflow, mesmo se gravar a duração falhar; o mesmo arquivo com outros metadados é recusado; erro de arquivo e `.env` fora de UTF-8 viram log em JSON com código estável; experimento apagado na tela do MLflow é recusado com aviso.

### Verificação dos critérios
Windows 11 e CI do PR #3, 257 testes passando, 95% de cobertura.

| Id | Resultado | Evidência |
|---|---|---|
| CA-01 | Passou | Clone novo, também com cache do `uv` e Python vazios: `uv sync --locked` e `smoke --seed 7` sem `.env` |
| CA-02 | Passou | `tests/platform/test_config.py` e `tests/cli/test_startup.py`, com variável vinda do ambiente e do `.env` |
| CA-03 | Passou | `tests/platform/test_logs.py` e processo real do `smoke`, com cada linha lida como JSON |
| CA-04 | Passou | `tests/platform/experiments/test_tracker.py`, com MLflow e SQLite reais |
| CA-05 | Passou | `test_smoke.py` e `test_service.py` |
| CA-06 | Passou | `test_metadata.py`, um caso por campo, sem nada gravado |
| CA-07 | Passou | `test_collectors.py` com repositório temporário e tags conferidas em `test_tracker.py` |
| CA-08 | Passou | `tests/platform/manifest/test_service.py` e `tests/cli/test_data_commands.py`, com validação pelo contrato |
| CA-09 | Passou | `data verify` aponta o caminho e o motivo de cada problema |
| CA-10 | Passou | `test_model.py`, com outra ordem de campos, LF e CRLF |
| CA-11 | Passou | `tests/architecture/test_import_rules.py`: 5 contratos no pacote real, 17 casos proibidos e o caso permitido |
| CA-12 | Passou | `test_ui.py` e `test_privacy.py`. Conferência manual: só `127.0.0.1` escutando |
| CA-13 | Passou | `tests/repository/test_tracked_files.py` |
| CA-14 | Passou | `tests/licenses/test_check_licenses.py` |
| CA-15 | Passou | Verificação completa em `vision/` no Windows e job `lint-test` verde no PR #3 |
| CA-16 | Passou no PR. Proteção pendente | `lint-test`, `segredos`, `vulnerabilidades`, `codeql-python` e `codeql-actions` verdes no PR #3. A proteção da `main` é ligada pelo autor depois do merge, com `scripts/configurar-repo.sh` |
| CA-17 | Passou | `tests/repository/test_workflows.py` e busca nos workflows |
| CA-18 | Passou | Arquivos presentes, READMEs com as mesmas seções e o aviso, nenhum `< >` para preencher. Conferido na revisão do PR |
