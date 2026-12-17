# Handoff 0.1.0, alicerce

Status: Aprovado
Spec: `docs/specs/spec-v0.1.0.md`, aprovada
Sessão: implementadora única, com toda a spec
Relatório de fechamento: `docs/relatorio-0.1.0-vision.md`

## Antes de começar
Leia, nesta ordem: `AGENTS.md`, a spec 0.1.0, as ADRs 0001, 0002, 0003 e 0009, `docs/produto/glossario.md` e as linhas C-01, C-05, C-06, C-07 e L-01 de `docs/seguranca/modelo-de-ameacas.md`.

Este handoff completa a spec e não a substitui. Se os dois divergirem, ou se algo estiver ambíguo, pare e pergunte ao autor.

## Onde trabalhar
- Na pasta do repositório, na branch `feature/alicerce`, que já existe. Confira com `git branch --show-current`.
- Commits locais pequenos, um por unidade lógica, conforme as seções 12 e 13 do `AGENTS.md`. `git add` só com caminhos escritos por extenso.
- **Sem push, PR, merge ou tag.** A orquestradora revisa o diff antes.
- Não altere specs, ADRs, visão, glossário, roadmap, `.claude/`, `renovate.json` nem `scripts/`. Se achar algo errado neles, escreva no relatório.
- Dependência fora da tabela da spec não entra sem o autor aprovar.

## Ordem sugerida
1. Projeto `uv`, pacotes vazios, ferramentas de qualidade e teste de arquitetura.
2. Configuração e logs.
3. Contrato do manifesto, depois o código dele e os comandos `data`.
4. Registro de experimentos e os comandos `experiment`.
5. CI e verificação de licenças.
6. Arquivos de projeto aberto e documentação.
7. Verificação completa e relatório.

## Detalhes que a spec deixa em aberto
### Projeto
- Arquivos: `vision/pyproject.toml`, `vision/uv.lock`, `vision/.python-version`, `vision/src/argos/` e `vision/tests/`, com os testes espelhando os pacotes.
- `ruff` com linha de 120 colunas e `pyright` em modo strict, inclusive nos testes. Supressão só na linha em que a biblioteca não tem tipos, com o motivo no relatório.
- Marcadores do `pytest` registrados, com `--strict-markers`. `integration` é para o que usa o MLflow com SQLite de verdade. O hook `Stop` pula esses testes, e o CI roda todos.
- O `.gitignore` ignora qualquer pasta chamada `data`, `build`, `cache`, `runs` ou `dist`, em qualquer nível. **Não dê esses nomes a pacote ou pasta de teste**, porque o código sumiria do git sem aviso. Confira com `git status --ignored` antes do primeiro commit.

### Configuração
- O `.env` e o `.env.example` ficam na raiz do repositório, e o `.env` é opcional.
- A raiz é achada a partir do próprio pacote, e não da pasta em que o comando roda.
- A biblioteca pode ignorar em silêncio uma variável `ARGOS_` desconhecida que venha do ambiente, e não do arquivo. O CA-02 exige recusar nos dois casos, então teste os dois.
- A mensagem traz o nome da variável e nunca o valor.
- As permissões do Claude Code podem impedir a leitura do `.env.example`. Crie o arquivo de uma vez. Se for bloqueado, não contorne: avise o autor.

### Logs
- Campos `level`, `timestamp`, `event` e `run_id`. O horário é ISO 8601 em UTC.
- Nada de conteúdo de variável de ambiente, nome do usuário do sistema ou caminho da pasta pessoal.

### Manifesto
- O contrato `docs/contratos/data-manifest.schema.json` vem antes do código. Ele usa JSON Schema 2020-12, recusa campo desconhecido e tem a versão do formato no arquivo.

| Campo | Regra |
|---|---|
| `schema_version` | `1.0.0` |
| `files` | Lista, que pode ser vazia |
| `path` | Relativo a `data/`, com `/`, sem `..` e sem repetição |
| `sha256` | 64 caracteres hexadecimais minúsculos |
| `origin`, `license` | Texto não vazio |
| `recorded_at` | Data e hora em UTC |
| `source_url` | Opcional |
| `scenario`, `seed` | Opcionais, e sempre os dois juntos |
| `usage` | `training`, `validation` ou `evaluation`. Só aceito com `scenario` |

- O JSON Schema não consegue impedir `path` repetido. Essa regra fica no código, com teste.
- Para o hash, os arquivos são ordenados por `path`, e o JSON é gravado em UTF-8, com as chaves ordenadas e sem espaços.
- `data add` com um caminho que já existe e conteúdo diferente é recusado. Trocar um arquivo registrado tem de ser uma ação visível no git.
- O repositório começa com o manifesto vazio e versionado, e o `data verify` passa com ele.

### Registro de experimentos
- Nomes no MLflow: parâmetro `seed` e os demais parâmetros com o próprio nome. O resto vai em tags com prefixo `argos.`: `run_type`, `git_commit`, `git_dirty`, `publishable`, `python_version`, `library.<nome>`, `gpu`, `gpu_driver` e `data_manifest_sha256`. A duração é a métrica `duration_seconds`.
- `library.<nome>` cobre as dependências diretas de execução.
- GPU e driver vêm do `nvidia-smi`, com tempo limite. Sem o programa, o valor é `none`.
- Sem git, falta o commit, e a execução é recusada.
- **Duração.** Ela só existe no fim, então não pode impedir o começo. O próprio registro a mede, e quem chama não a informa. O CA-06 vale para todos os outros campos. Uma execução que falha fica marcada como falha no MLflow, também com a duração.
- O tipo da execução de exemplo é `smoke`.
- O `smoke` é um cálculo com o gerador de números da biblioteca padrão. NumPy não está na lista de dependências diretas.
- Os arquivos do MLflow ficam em `ARGOS_DATA_DIR/mlflow/`. Nenhuma pasta `mlruns/` pode aparecer em outro lugar.
- O envio de dados de uso é desligado antes de o MLflow ser importado, e também no processo que abre a tela.

### Testes
- Nenhum teste escreve no `data/` real, altera o manifesto versionado ou lê o `.env` real.
- O teste de arquitetura tem dois lados: os contratos passam no pacote real, e cada regra falha num pacote temporário com o import proibido.
- Se o `import-linter` não cobrir um caso da seção 8 da spec, registre e pergunte. Não invente contorno.

### CI
- O check aparece pelo id do job, então não use `name`. Os ids são `lint-test`, `codeql-python` e `codeql-actions`.
- Sem filtro de caminho no gatilho, porque um check obrigatório que não roda trava o PR.
- Hoje o `seguranca.yml` dá `security-events: write` ao arquivo inteiro. Essa permissão passa a existir só nos jobs que precisam dela.
- Os ids `segredos` e `vulnerabilidades` não mudam, porque já são obrigatórios na `main`.
- O SHA de cada ação e o hash da imagem do gitleaks saem do repositório oficial, conferidos na hora. Nunca de memória.

### Licenças
- A lista aceita é a da ADR 0003, e cobre também as dependências indiretas. O MLflow traz muitas.
- A exceção vai num arquivo em `vision/`, com pacote, licença e motivo. Ela serve para metadado escrito de outro jeito ou ausente, depois de ler a licença no repositório do pacote.
- **Pacote GPL ou AGPL não vira exceção.** Pare e avise o autor.

### Projeto aberto e documentação
- O contato do código de conduta é o do arquivo público https://github.com/GustavoQ-Mateus/neural-delta/blob/main/CODE_OF_CONDUCT.md. Não use outro e-mail.
- Nos dois READMEs, o aviso de que o projeto não deve ser usado para vigilância real entra nesta spec. Os avisos das próximas specs não entram ainda.
- README e vitrine só dizem o que existe. Ainda não há detecção, busca nem número medido.
- Na seção 15 do `AGENTS.md`, troque só a linha com `< >` pelos comandos de verificação.
- O modelo de ameaças muda só nas linhas citadas na seção "Impacto em segurança" da spec.

## Como trabalhar
- Antes de usar uma biblioteca, leia a documentação da versão que vai fixar, pelo Context7. Se ele não estiver conectado, use a documentação oficial.
- Configuração, manifesto e campos obrigatórios são feitos com o teste antes do código.
- Consulte o advisor antes de começar, quando travar e antes de dar o trabalho como pronto.
- Se um hook ou uma permissão bloquear algo, não contorne. Pare e diga ao autor o comando exato.

## Verificação
Os comandos da seção "Verificação" da spec, mais:
- o comando de licenças;
- os passos do CA-01 num clone novo, fora da pasta do projeto, criado a partir da branch local;
- `uv run argos experiment ui` aberto, com a conferência de que a porta só escuta em `127.0.0.1`. Encerre o processo depois;
- `git status --short` vazio no fim.

O CA-16 só fecha no PR. O CA-15 fecha a parte do Windows agora e a do CI no PR.

## Relatório
Em `docs/relatorio-0.1.0-vision.md`:
- cada critério, de CA-01 a CA-18, com o comando rodado e o resultado. O que não foi verificado é dito assim;
- versão de cada dependência direta, com a página consultada;
- exceções de licença e supressões de tipo, com o motivo;
- desvios deste handoff e o motivo;
- o que ficou em aberto ou precisa do autor.

O relatório é público. Não ponha nome de usuário do sistema, caminho da pasta pessoal nem e-mail.
