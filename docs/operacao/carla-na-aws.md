# Runbook, CARLA na AWS

Sobe uma máquina g6.2xlarge sob demanda para rodar o CARLA, baixa o resultado e apaga tudo. Segue a ADR 0008 e a spec 0.2.0. Os comandos são para PowerShell, na raiz do repositório, salvo indicação.

Nenhuma credencial de longa duração é usada, nem o perfil `default`. Número de conta, ARN e e-mail não entram no repositório.

## Perfis
| Perfil | O que é |
|---|---|
| `autor` | O usuário IAM do autor, com MFA e sem chave de acesso, aberto com `aws login` |
| `autor-processo` | Entrega a credencial temporária do `autor` ao Terraform e a outras ferramentas, por `credential_process` |
| `argos` | Assume o papel `argos-operator` a partir do `autor-processo` |

## Pré-requisitos
| Ferramenta | Versão usada | Para quê |
|---|---|---|
| Terraform | 1.17.3 | Criar e apagar os recursos. O código não usa recurso exclusivo do Terraform e pede 1.10 ou mais novo |
| AWS CLI | 2.44.2, no mínimo 2.32.0 por causa do `aws login` | Os comandos `argos cloud` e o acesso ao papel |
| uv | 0.13.14 | Rodar o `argos` |
| Plugin do Session Manager | o mais recente | Só para entrar na máquina e investigar. [Instalação](https://docs.aws.amazon.com/systems-manager/latest/userguide/install-plugin-windows.html), pede administrador |

É preciso ter cota de 8 vCPUs para máquinas G sob demanda em `us-east-1`.

O usuário IAM do autor precisa de acesso ao console, MFA ligado, nenhuma chave de acesso, a política [`SignInLocalDevelopmentAccess`](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sign-in.html), que o `aws login` exige, e permissão para criar os recursos da base.

Na conta, antes da primeira sessão, o autor cria pelo console um monitor de anomalia de custo com uma assinatura de alerta, em Billing and Cost Management, Cost Anomaly Detection. É uma proteção da conta, fora do Terraform. [Passo a passo](https://docs.aws.amazon.com/cost-management/latest/userguide/getting-started-ad.html).

## Conta esperada
O `argos cloud` e o Terraform recusam agir em uma conta diferente da esperada. No arquivo `.env` da raiz, que o git ignora, ponha os 12 dígitos da conta, sem traços:

```
ARGOS_AWS_ACCOUNT_ID=
```

O `argos cloud` recusa se a variável faltar ou divergir, e só mostra os quatro últimos dígitos. O Terraform, quando recusa, mostra o número inteiro na mensagem de erro: não copie essa mensagem nem tire print dela.

## Entrar na AWS
Configure o encadeamento uma vez:

```powershell
aws configure set region us-east-1 --profile autor
aws configure set credential_process "aws configure export-credentials --profile autor --format process" --profile autor-processo
aws configure set region us-east-1 --profile autor-processo
```

O `export-credentials` só aparece dentro do `credential_process`. Não o rode na janela, porque ele imprime a credencial.

A cada sessão de trabalho, ou quando a anterior expirar:

```powershell
aws login --profile autor
```

Confira que não entrou como root. O comando precisa responder `False`, e não mostra o número da conta:

```powershell
aws sts get-caller-identity --profile autor --query "ends_with(Arn, ':root')" --output text
```

Se responder `True`, rode `aws logout --profile autor`, saia da conta root no console do navegador e entre de novo com o usuário IAM. O root nunca é usado para rodar Terraform ou a CLI.

## O que fica na conta
A base é criada uma vez e não tem custo relevante. Tudo o mais é apagado no `down`.

| Permanente | Nome |
|---|---|
| Bucket de estado do Terraform | começa com `argos-tfstate-` |
| Alerta de orçamento de US$ 20 por mês, sem descontar créditos | `argos-monthly` |
| Papel de acesso | `argos-operator` |
| Política mínima da máquina | `argos-session-manager` |

## Criar a base, uma vez
Este é o único passo com as permissões do usuário. O papel `argos-operator` passa a confiar só em quem fizer este `apply`.

```powershell
$env:AWS_PROFILE = "autor-processo"
$env:TF_VAR_expected_account_id = "<os 12 dígitos da conta>"
$env:TF_VAR_budget_email = "<seu e-mail>"
terraform -chdir=infra/base init
terraform -chdir=infra/base apply
```

Leia o plano antes de confirmar. São o bucket, o alerta, o papel com três políticas embutidas e a política mínima.

Depois, mova o estado da base para o próprio bucket:

```powershell
Copy-Item infra/base/backend.tf.example infra/base/backend.tf
Copy-Item infra/base/backend.hcl.example infra/base/backend.hcl
terraform -chdir=infra/base output -raw state_bucket
```

Ponha o nome mostrado em `bucket`, dentro de `infra/base/backend.hcl`, que o git ignora. Então:

```powershell
terraform -chdir=infra/base init -migrate-state "-backend-config=backend.hcl"
terraform -chdir=infra/base state list
```

A lista, lida do bucket, precisa trazer todos os recursos da base: o bucket e as quatro configurações dele, a política do bucket, o alerta, o papel com as três políticas embutidas e a política mínima. Só com a lista completa, apague os arquivos locais. Antes disso eles são a única cópia do estado:

```powershell
Remove-Item infra/base/terraform.tfstate, infra/base/terraform.tfstate.backup -ErrorAction SilentlyContinue
```

## Sessão temporária
Crie o perfil que assume o papel, uma vez, ainda com `AWS_PROFILE` em `autor-processo`:

```powershell
aws configure set role_arn (terraform -chdir=infra/base output -raw operator_role_arn) --profile argos
aws configure set source_profile autor-processo --profile argos
aws configure set region us-east-1 --profile argos
Remove-Item Env:TF_VAR_budget_email, Env:TF_VAR_expected_account_id
```

A cada sessão de trabalho, depois do `aws login`:

```powershell
$env:AWS_PROFILE = "argos"
```

A AWS CLI e o Terraform pedem a credencial temporária sozinhos. O `argos cloud` recusa qualquer credencial que não seja do papel `argos-operator`. A opção `--profile` faz o mesmo que a variável.

## Ciclo de uma sessão
A partir de `vision/`:

```powershell
uv run argos cloud estimate
uv run argos cloud up --run smoke
uv run argos cloud fetch
uv run argos cloud down
uv run argos cloud leftovers
```

| Comando | Faz |
|---|---|
| `estimate` | Mostra o custo por hora e o teto da sessão, com a fonte e a data do preço |
| `up` | Mostra a conta mascarada, a região, o custo e as zonas, pede confirmação e cria a sessão. Recusa se já houver uma ou se já existir uma máquina do projeto |
| `fetch` | Baixa os resultados e os logs para `data/carla-probe/`, confere o hash e registra os resultados no manifesto. Avisa e sai com erro se a sessão falhou ou não terminou, mesmo com tudo baixado |
| `down` | Apaga a sessão. Recusa se um arquivo não foi baixado ou tem hash diferente, se a máquina ainda trabalha ou se a sessão falhou ou não terminou |
| `leftovers` | Lista o que existe do projeto, separando a base permanente das sobras. Sai com erro se houver sobra |

Opções do `up`: `--run` com os testes separados por vírgula, ou `none`; `--max-minutes`, de 5 a 360; e `--idle-minutes`, de 3 a 360.

O `down --delete-unfetched` apaga mesmo perdendo arquivos, depois de listar o que será perdido e pedir nova confirmação. É para quando a sessão falhou, não terminou ou nem chegou a criar a máquina, depois de conferir com o `fetch` que não falta nada.

## Falta de capacidade
A AWS pode não ter uma g6.2xlarge livre numa zona. O `up` tenta as zonas que oferecem o tipo, em ordem alfabética, e mostra qual está usando. Uma confirmação vale para as tentativas, e só uma máquina é criada: antes de cada nova zona ele confere que não existe nenhuma do projeto. Só a falta de capacidade passa para a zona seguinte. Qualquer outra falha para na hora. Se todas as zonas estiverem cheias, rode `argos cloud down --delete-unfetched` e tente mais tarde.

## Se o `up` falhar ou for cortado
A mensagem de erro diz o que ficou. O `up` corta o Terraform depois de 20 minutos, ou quando você aperta Ctrl+C: ele pede a parada, espera até 2 minutos e encerra o Terraform com tudo o que ele abriu.

Quando a máquina foi só recusada, rode `argos cloud down --delete-unfetched` e depois `argos cloud leftovers`.

Depois de um corte, ou quando a mensagem disser que existe uma máquina do projeto, faça nesta ordem:

1. Confira que não sobrou processo do Terraform. O comando precisa não listar nada. Se listar, espere terminar. Se for sobra da execução cortada, encerre pelo id com `Stop-Process -Id <id>`:

```powershell
Get-Process terraform* -ErrorAction SilentlyContinue
```

2. Rode `argos cloud leftovers`.
3. Se aparecer uma máquina e `terraform -chdir=infra state list` não mostrar `aws_instance.machine`, ela ficou fora do estado e o `down` não a apaga. Pegue o id e encerre:

```powershell
aws ec2 describe-instances --filters Name=tag:project,Values=argos --query "Reservations[].Instances[].[InstanceId,State.Name]" --output table
aws ec2 terminate-instances --instance-ids <id-da-máquina> --query "TerminatingInstances[].CurrentState.Name"
```

4. Se o próximo comando disser que o estado está travado, libere a trava, só depois do passo 1:

```powershell
terraform -chdir=infra force-unlock <id-da-trava>
```

5. Rode `argos cloud down`, com `--delete-unfetched` se a sessão não terminou, e `argos cloud leftovers`.

## Gerar cenários
O `--run` também aceita `samples`, que são as amostras do vídeo de divulgação, `paint`, que é a calibração de cor, e o nome de um cenário de `vision/scenarios/`, como `val01`. A partir de `vision/`:

```powershell
uv run argos cloud up --run val01,samples --max-minutes 75 --idle-minutes 10
uv run argos cloud fetch
uv run argos cloud down
uv run argos cloud leftovers
```

O `--max-minutes` precisa cobrir o preparo, de uns 10 minutos, mais a soma dos limites dos itens pedidos.

Os itens rodam na ordem escrita. Cada um é enviado ao bucket assim que termina, e o `report.json` de um cenário só sobe depois de todos os outros arquivos dele. Uma sessão cortada no meio não perde o que já foi enviado. Depois de um item que falha, o CARLA é reiniciado antes do próximo.

| Item | Limite de tempo | Onde fica depois do `fetch` |
|---|---|---|
| `samples` | 30 minutos | `data/carla-probe/<sessão>/results/samples/` |
| `paint` | 10 minutos | `data/carla-probe/<sessão>/results/paint/` |
| Cenário de validação ou de avaliação | 25 minutos | `data/scenarios/<id>/` |
| Cenário de divulgação | 40 minutos | `data/scenarios/<id>/` |

Cada cenário conferido é registrado em `vision/data-manifest.json` com o nome, a semente e o uso. Um cenário recusado é copiado, mas não registrado, e o motivo fica em `report.json`. Para refazer só o que falta, `uv run argos scenarios pending` mostra a lista pronta para o `--run`, com a validação primeiro, depois a avaliação e por último o de divulgação. Um cenário recusado fica fora da lista, com o motivo, até a semente dele mudar em `vision/scenarios/`, somando 10000, num commit que diga o motivo.

O resultado vai para o bucket sozinho. Para investigar, com o plugin instalado, a partir da raiz:

```powershell
aws ssm start-session --target (terraform -chdir=infra output -raw instance_id)
sudo tail -f /var/log/argos.log
```

Os logs do preparo, de cada teste e do CARLA chegam ao bucket em `logs/`, e o `fetch` os baixa.

## Depois do `fetch`: processar, buscar, tocar e avaliar
Esta parte roda na máquina do autor, com a placa de vídeo, e não usa a AWS nem custa nada. A partir de `vision/`, com `uv sync --locked --group gpu`:

```powershell
uv run argos models fetch
uv run argos tools fetch
uv run argos process <vídeo> --camera <nome> --detector small --tracker bytetrack --precision fp32 --siglip-precision fp16
uv run argos search "<texto>" --json resultado.json --language pt-BR --index <nome>
uv run argos play resultado.json --candidate 1 --language pt-BR
```

O `process` grava o índice em `data/index/<nome>.sqlite`. Sem `--index`, o `search` olha todos os índices dessa pasta, então use `--index` para buscar só num vídeo. O `play` abre uma janela de 1920x1080, ou `--width 1600`, toca o vídeo original e mostra a tela de créditos no fim.

A avaliação dos 20 cenários:

```powershell
uv run argos evaluate
```

- Os arquivos precisam ser exatamente os do conjunto fixado, na pasta `data/carla-probe/session-20261221T235820Z/results/`, e bater com o hash de `vision/evaluation-set.json`. Arquivo diferente, faltando ou a mais é recusado antes de qualquer modelo abrir, e outra pasta de sessão é recusada. Cenário gerado de novo pela semente pode não dar vídeo idêntico (ADR 0007), então ele é um cenário novo e não serve para esta avaliação.
- Os limites vêm de `vision/limits.json`, que precisa estar com `status` `validated`.
- Os índices dos 20 cenários ficam em `data/index-evaluation/`, separados de `data/index/`, e o registro do MLflow em `data/mlflow/`, os dois fora do git.
- Com a árvore do git limpa, o resumo vai para `vision/evaluation-results/evaluation-<commit>.json`. Com alteração sem commit, ele vai para `data/evaluation/` com o sufixo `-not-publishable`, e nunca para a pasta pública.
- Depois de um resumo publicado, o comando só roda de novo com os mesmos limites e o mesmo commit, ou com `--new-spec-version`. Não rode de novo para ajustar um resultado.
- Se uma conta do próprio `evaluate` sair errada, o resumo publicado não é editado. O valor certo vai para um arquivo à parte na mesma pasta, com nome que não começa por `evaluation-`, dizendo qual resumo corrige, o valor publicado, o valor certo, a causa e o método. É o caso de `vision/evaluation-results/correction-36d759294c14.json`, que recalcula a taxa de passagens partidas a partir de cópias dos índices, sem rodar modelo.

Antes de gravar a tela do `play` para um vídeo de divulgação, confira que o cenário foi processado com os mesmos modelos e limites da avaliação, e que nenhum limite foi ajustado depois da primeira busca.

## Encerramento automático
O desligamento apaga a máquina e o disco.

| Limite | Regra |
|---|---|
| Tempo | 6 horas por padrão, contadas do início da máquina. Um temporizador desliga e avisa o motivo no bucket. Um segundo desligamento, agendado antes de qualquer outro passo para 5 minutos depois, cobre uma falha do primeiro ou do preparo |
| Ociosidade | 30 minutos por padrão sem trabalho. Há trabalho enquanto o preparo e os testes rodam, porque seguram uma trava, ou enquanto há uma sessão do Session Manager aberta, pelo processo `ssm-session-worker`. A conferência é feita a cada minuto |

O motivo e o horário ficam em `logs/shutdown.json`. Os horários de criação e de encerramento, sem id de máquina:

```powershell
aws ec2 describe-instances --filters Name=tag:project,Values=argos --query "Reservations[].Instances[].[LaunchTime,State.Name,StateTransitionReason]" --output table
```

A AWS para de listar uma máquina encerrada cerca de uma hora depois.

## Se o `down` falhar
1. Rode de novo. O Terraform continua de onde parou.
2. Se o erro for de estado travado por uma execução interrompida, confira antes que nenhum Terraform está rodando, com `Get-Process terraform*`, e só então rode `terraform -chdir=infra force-unlock <id-da-trava>`.
3. Rode `argos cloud leftovers`. Apague no console o que sobrar, começando pela máquina.
4. A máquina encerra sozinha mesmo que o `down` nunca rode, e os arquivos do bucket expiram em 7 dias.

## Apagar a base no fim do projeto
Depois de um `leftovers` sem sobras, com o usuário:

```powershell
$env:AWS_PROFILE = "autor-processo"
$env:TF_VAR_expected_account_id = "<os 12 dígitos da conta>"
$env:TF_VAR_budget_email = "<seu e-mail>"
Remove-Item infra/base/backend.tf
terraform -chdir=infra/base init -migrate-state
```

Esvazie o bucket de estado pelo console, incluindo as versões antigas, e rode `terraform -chdir=infra/base destroy`.
