# Handoff 0.2.0, parte 1, teste do CARLA

Status: Aprovado
Spec: `docs/specs/spec-v0.2.0.md`, aprovada
Sessão: implementadora única, só com a parte 1 da spec
Relatório de fechamento: `docs/relatorio-0.2.0-parte1-carla.md`

## Antes de começar
Leia, nesta ordem: `AGENTS.md`, a spec 0.2.0, as ADRs 0003, 0007, 0008, 0011 e 0012, `docs/produto/glossario.md`, `docs/relatorio-0.1.0-vision.md` e as linhas P-07 e N-01 a N-05 de `docs/seguranca/modelo-de-ameacas.md`.

Ferramentas já instaladas na máquina do autor, conferidas em 2026-12-19: Terraform 1.17.3 e AWS CLI 2.44.2. O plugin do Session Manager para a AWS CLI precisa ser conferido.

Este handoff completa a spec e não a substitui. Se os dois divergirem, ou se algo estiver ambíguo, pare e pergunte ao autor.

## Escopo desta sessão
Só a parte 1 da spec: a seção 1, teste do CARLA, e a seção 2, AWS. **No fim, a sessão para.** O autor lê o relatório e decide se a parte 2 segue, se usa o plano B ou se a spec muda. A parte 2 terá outro handoff.

Fica fora desta sessão: gerador dos 28 cenários, visão, busca, contrato, `argos play`, avaliação, README e vitrine.

## Onde trabalhar
- Na pasta do repositório, na branch `feature/primeiro-veiculo`, que já existe. Confira com `git branch --show-current`.
- Commits locais pequenos, um por unidade lógica, conforme as seções 12 e 13 do `AGENTS.md`. `git add` só com caminhos escritos por extenso.
- **Sem push, PR, merge ou tag.** A orquestradora revisa o diff antes.
- Não altere specs, ADRs, visão, glossário, roadmap, `.claude/`, `renovate.json` nem `scripts/`. Se achar algo errado neles, escreva no relatório.
- Dependência fora da tabela da spec não entra sem o autor aprovar.

## Ordem sugerida
1. Terraform da base: bucket de estado, alerta de orçamento e papel `argos-operator`.
2. Terraform da sessão, em `infra/`: máquina, bucket temporário, permissões e encerramento automático.
3. Comandos `argos cloud`, com os testes de unidade primeiro.
4. Runbook.
5. Teste real de encerramento, com limites curtos, para o CA-03.
6. Programas de teste do CARLA, T-01 a T-06.
7. Sessões na AWS, com o autor confirmando cada `up`.
8. Relatório, e a sessão para.

## Detalhes que a spec deixa em aberto
### Chamadas à AWS
- Os comandos `argos cloud` chamam o `terraform` e a AWS CLI (`aws`) como programas à parte, por uma porta com falso controlado nos testes. Assim, nenhuma biblioteca nova entra no Python. O `boto3` não está na tabela da spec e não entra.
- Cada chamada tem tempo limite. A mensagem de erro não traz credencial nem o número da conta.
- Região `us-east-1`. O perfil é o que o autor indicar na hora, nunca escrito no código.

### Sessão temporária do autor
- O perfil `default` do autor é um usuário com chave fixa. Ele só roda o `apply` da base, uma vez.
- A base cria o papel `argos-operator`, com só as permissões que a sessão usa. O autor o assume por um perfil da AWS CLI com `role_arn` e `source_profile`. Os comandos estão no runbook.
- O `up` confere o `Arn` do `aws sts get-caller-identity`. Só aceita `:assumed-role/argos-operator/`, e recusa `:user/` com a mensagem de como assumir o papel. Nenhum segredo é lido.

### Terraform, em `infra/`
- Duas raízes, para o comando da spec, `terraform -chdir=infra validate`, valer como está:
  - `infra/`, temporária, com a máquina, o bucket da sessão e as permissões. Estado remoto no bucket da base, com trava pelo próprio S3.
  - `infra/base/`, permanente, com o bucket de estado, o alerta de orçamento e o papel `argos-operator`. Criada uma vez, com estado local, e depois migrada para o próprio bucket com `terraform init -migrate-state`. O passo fica no runbook.
- Versões do Terraform e do provedor fixadas, com o `.terraform.lock.hcl` commitado.
- Tag `project = argos` em todos os recursos, pelo `default_tags` do provedor.
- Nenhum arquivo de estado, plano ou variável com o número da conta entra no git. Confira com `git status --ignored`.
- Código compatível com o OpenTofu, pela ADR 0008.

### Máquina
- g6.2xlarge sob demanda. A imagem do sistema é a Deep Learning Base AMI da AWS com driver NVIDIA e Docker, achada pelo parâmetro público do SSM, e não por id escrito no código.
- Imagem `carlasim/carla:1.0` fixada pelo hash, conferido no Docker Hub oficial na hora. Se a etiqueta não existir, pare e avise.
- Disco gp3 com o tamanho que o CARLA e os vídeos pedem, justificado no relatório, porque entra no custo.
- Nenhuma regra de entrada no grupo de segurança. Acesso só pelo Session Manager. IMDSv2 obrigatório.
- A máquina só lê e escreve no bucket da sessão.
- Bucket da sessão privado, com bloqueio de acesso público, criptografia, só HTTPS e expiração dos arquivos em 7 dias.

### Encerramento automático
- `instance_initiated_shutdown_behavior = "terminate"`, para o desligamento apagar a máquina e o disco.
- Limite de tempo de 6 horas e de ociosidade de 30 minutos, como variáveis com esses padrões.
- **Ociosidade** é nenhum programa de geração ou de teste rodando e nenhuma sessão do Session Manager aberta. A regra exata entra no runbook.
- O CA-03 roda de verdade com limites curtos, por exemplo 15 minutos de tempo e 5 de ociosidade, um teste para cada limite. O relatório traz o horário de criação e de encerramento de cada máquina.

### Alerta de orçamento
- US$ 20 por mês, com aviso em 50%, 80% e 100%.
- Conta o custo **sem descontar créditos**, conforme a spec. Confira na documentação do provedor como o `aws_budgets_budget` faz isso.
- O e-mail do aviso é variável, informada pelo autor. Nunca no repositório.

### Comandos `argos cloud`
| Comando | Faz | Recusa quando |
|---|---|---|
| `estimate` | Mostra o custo por hora e o de uma sessão completa, com a fonte e a data do preço | |
| `up` | Mostra a conta, a região e o custo estimado, pede confirmação e roda o `apply` da sessão | A credencial é de longa duração, ou a confirmação não vem |
| `fetch` | Baixa os arquivos do bucket para `data/`, confere o hash de cada um e registra no manifesto | Um hash não bate |
| `down` | Roda o `destroy` da sessão | Algum arquivo do bucket não foi baixado ou tem hash diferente |
| `leftovers` | Lista os recursos com a tag do projeto que ainda existem | |

- A conta aparece mascarada, só com os quatro últimos dígitos.
- O `up` não tem opção de pular a confirmação.
- O `down` tem a opção explícita de apagar mesmo assim, com a lista do que será perdido e nova confirmação. Ela existe para o caso de a máquina falhar sem gerar nada.
- O CA-05 passa quando o `leftovers`, depois do `down`, lista só o bucket de estado e o alerta de orçamento.
- O código fica em `argos.platform.cloud`, com os comandos em `argos/cli/`. Nenhum contexto de domínio importa esse pacote, e o teste de arquitetura confere.

### Programas de teste do CARLA
- Rodam na máquina, dentro de um contêiner com o cliente Python do CARLA, e mandam o resultado para o bucket.
- Chegam à máquina pelo bucket: o `up` envia o pacote com os programas e a lista de testes, e o `user_data` baixa, confere o hash, roda e envia o resultado. O Session Manager fica só para acompanhar e investigar.
- O pacote `carla` fica no grupo próprio do `uv` chamado `carla` e só é importado pelo adaptador de simulação, dentro de `argos.evaluation`. O teste de arquitetura confere.
- Modo síncrono e passo de 0,05 segundo, conforme a ADR 0008.
- Cada programa grava um JSON com a pergunta, a medida, o resultado e a versão de cada peça.

| Teste | Como medir |
|---|---|
| T-01 | Cenário de 60 segundos, 8 câmeras, 1920x1080, 10 quadros por segundo. Mede o tempo de relógio. Se passar de 5 vezes, repete com 4 e com 2 câmeras |
| T-02 | 100 recortes a partir das caixas do próprio simulador, metade com caixa no teto, todos com pelo menos 96 pixels de largura. A classificação com o SigLIP 2 roda na RTX 4060 do autor, sobre os recortes baixados pelo `fetch`. O peso tem revisão e hash fixados, conforme a ADR 0007 |
| T-03 | Tenta uma placa fictícia diferente em cada modelo disponível e registra em quais funciona, com um recorte de perto de cada |
| T-04 | Tenta rodas, fumê, sujeira e adesivos e monta a tabela de modelo por item |
| T-05 | Roda a mesma semente duas vezes e compara a posição de cada veículo em todos os quadros |
| T-06 | Recorta a placa de fábrica de cada modelo e registra o formato. O relatório lista os modelos reprovados |

- No T-02, `torch` e `transformers` já estão na tabela da spec. Eles ficam no grupo de GPU do `uv`, que o CI não instala. O teste que usa o modelo real leva o marcador `integration`.
- Se o CARLA 1.0 não oferecer um recurso pela API, o resultado é "não suportado", com a página da documentação que mostra isso. Não contorne editando a imagem oficial.

### Sessões na AWS
- Antes de cada `up`, a sessão mostra ao autor o custo estimado e o gasto acumulado da spec.
- **Teto de US$ 15.** Ao chegar a US$ 10 acumulados, a sessão para e pergunta antes do próximo `up`.
- Toda sessão termina com `fetch`, `down` e `leftovers`, mesmo quando um teste falha.
- O gasto real vem do Cost Explorer, que pode atrasar até um dia. O relatório traz o estimado e o real conhecido até a data.

### Dados e mídia
- O que o `fetch` baixa vai para `data/carla-probe/`, registrado no manifesto com origem e licença do CARLA.
- As imagens de exemplo do relatório vão para `docs/midia/`, só as necessárias, com no máximo 500 KB cada.
- Nenhuma imagem com placa que siga formato brasileiro ou identifique um país entra em `docs/midia/`, pela P-07.

### Documentação
- Runbook em `docs/operacao/carla-na-aws.md`: pré-requisitos, sessão temporária, criação da base, ciclo de uma sessão, encerramento automático, sobras, o que fazer se o `down` falhar e como apagar a base no fim do projeto.
- Referências novas em `docs/referencias.md`, com link, licença e data da consulta.
- O modelo de ameaças muda só nas linhas N-01 a N-05, com os arquivos e testes que as cumprem.

## Como trabalhar
- Antes de usar uma biblioteca ou um recurso do provedor, leia a documentação da versão que vai fixar, pelo Context7. Se ele não estiver conectado, use a documentação oficial.
- Comandos `argos cloud` são feitos com o teste antes do código.
- Consulte o advisor antes de começar, quando travar e antes de dar o trabalho como pronto.
- Se um hook ou uma permissão bloquear algo, não contorne. Pare e diga ao autor o comando exato.
- Nunca leia, imprima ou copie credencial, nem o arquivo de credenciais da AWS.

## Verificação
- A verificação da 0.1.0, da seção 15 do `AGENTS.md`.
- Os dois comandos de Terraform da spec, mais `terraform -chdir=infra/base validate`.
- `argos cloud leftovers` depois da última sessão, com a saída no relatório.
- `git status --short` vazio no fim.

## Relatório
Em `docs/relatorio-0.2.0-parte1-carla.md`:
- T-01 a T-06, cada um com a medida, o resultado, se passou e a evidência, com imagens em `docs/midia/`;
- CA-02 a CA-05, com o comando rodado e o resultado;
- custo estimado e real de cada sessão e o total, para o CA-06;
- versão de cada ferramenta e dependência nova, com a página consultada;
- desvios deste handoff e o motivo;
- o que o autor precisa decidir para a parte 2, incluindo o plano B se o T-02 falhar.

O relatório é público. Não ponha nome de usuário do sistema, caminho da pasta pessoal, e-mail nem número da conta.
