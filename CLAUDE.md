@AGENTS.md

## Específico do Claude Code
A linha `@AGENTS.md` acima importa as regras do projeto para toda sessão do Claude Code, seja a orquestradora ou a implementadora. O `AGENTS.md` fica separado porque é o padrão aberto que outras ferramentas e pessoas também leem. Aqui fica só o que é próprio do Claude Code.

- Mudança que atravessa mais de um módulo, contexto ou repositório começa em modo de planejamento, e o plano é aprovado antes de editar.
- Revisão antes do PR com `/code-review` sobre o diff da branch, comparando com a spec e com o `AGENTS.md`.
- Documentação de biblioteca consultada pelo Context7 na versão em uso, antes de escrever código que dependa dela.

## Skills de design
Trabalho de interface usa as skills instaladas, nesta ordem, e a spec do front registra qual skill guiou cada decisão.

| Momento | Skill | Para quê |
|---|---|---|
| Direção visual | `taste-skill` | Direção de arte, composição, tipografia e paleta a partir de referências reais, sem cara de template |
| Desenho e revisão da tela | `impeccable:impeccable` | `shape` para desenhar, `critique` e `audit` para revisar hierarquia, acessibilidade e estados, `polish` para fechar |
| Acabamento | `emil-design-eng` | Detalhes de componente, microinteração e o polimento que faz a interface parecer bem feita |
| Dados extremos | `break-ui` | Testa a tela com nome longo, lista vazia, número enorme e texto em outra língua |
| Celular | `mobile-native` | Ajustes para a web parecer app no celular, como área segura, toque e teclado |
| Movimento | `animate`, `improve-animations` e `animation-performance` | Animação com propósito, revisão do movimento existente e desempenho sem perder quadro |

## Hooks
Configurados em `.claude/settings.json`, com os scripts em `.claude/hooks/`. Eles garantem as regras mecânicas, para não depender da memória do agente. Precisam de Python 3.11 ou mais novo no PATH.

| Evento | Script | O que faz |
|---|---|---|
| `PreToolUse` em `Bash` e `PowerShell` | `guard_bash.py` | Bloqueia commit e push na `main`, troca e criação de branch no checkout principal, worktree criada fora de `.worktrees/` ou com `--force`, commit e push com `--no-verify`, troca do `core.hooksPath`, commit, PR e release com `Co-Authored-By` ou linha de IA, force push, `git add`, leitura e cópia de arquivo sensível, como `.env`, chave, certificado, `~/.aws`, tfstate, tfvars e tfplan, comandos que mostram, criam ou gravam credencial, como `aws configure get`, `export-credentials`, `create-access-key`, `terraform state pull` e `env`, e credencial escrita no comando |
| `PreToolUse` em `Edit` e `Write` | `guard_write.py` | Bloqueia escrita em arquivo sensível, conteúdo com chave da AWS, de provedor de LLM, token do GitHub ou chave privada, e conteúdo com travessão |
| `PostToolUse` em `Edit` e `Write` | `format_file.py` | Roda o formatador do arquivo alterado, como `ruff format`, `dotnet format whitespace`, `gofmt` ou o `prettier` do projeto. Ferramenta ausente é ignorada |
| `Stop` | `quick_check.py` | Roda lint e testes de unidade dos projetos .NET, Python, Node, Go e Kotlin com arquivo alterado, e `fmt` e `validate` no Terraform, e devolve a falha ao agente, no máximo três vezes seguidas por sessão. `QUICK_CHECK=0` desliga |
| `SessionStart` | `active_spec.py` | Mostra a branch de cada repositório, a última spec e o status dela, se a sessão está no checkout principal ou numa worktree, as outras worktrees ativas, worktree fora de `.worktrees/` e se a conta ativa do `gh` é a errada |

Os testes de integração e ponta a ponta ficam fora do `Stop` e rodam no CI. Em .NET eles levam o trait `Category` com `Integration` ou `E2E`, e em Python os marcadores `integration` ou `e2e`.

Os scripts leem o JSON do evento pela entrada padrão e saem com código 2 para bloquear, explicando o motivo na saída de erro.

Os hooks do agente valem só para o Claude Code. Para o Codex, para outras ferramentas e para commit feito à mão, a barreira são os hooks de git em `.githooks/`, ligados por `git config core.hooksPath .githooks`. O `pre-commit` recusa commit na `main`, arquivo sensível, arquivo acima de 10 MB e credencial. O `commit-msg` recusa crédito a ferramenta de IA. O `pre-push` recusa push na `main` e credencial. O uso de worktree não tem como ser barrado por hook de git, então nessas ferramentas ele depende do handoff, que traz a pasta e o comando de conferência.
