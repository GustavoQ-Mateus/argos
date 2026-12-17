# ADR 0008, CARLA e computação na AWS

Status: Aceita
Data: 2026-12-17

## Contexto
O Argos precisa de vídeo de várias câmeras com gabarito exato, e nenhum vídeo real oferece isso. O simulador também permite escolher o veículo procurado, os parecidos, a rota e o clima.

As condições são estas:
- o CARLA 1.0 recomenda pelo menos 16 GB de memória de vídeo e pede 225 GB de disco, e a máquina do autor tem 8 GB de vídeo;
- o autor tem conta na AWS com acesso a máquinas maiores;
- o gasto tem alerta em US$ 20 por mês;
- nada pode ficar ligado depois do uso;
- o MVP precisa rodar sem nuvem, sobre vídeos já gerados.

## Decisão
### 1. CARLA 1.0, na imagem oficial
O gerador usa a imagem Docker `carlasim/carla:1.0`, fixada pelo hash e sem alteração. Ela roda sem tela, e o cliente Python fica na mesma máquina.

- **Passo fixo e modo síncrono.** O simulador só avança quando o gerador manda, com passo de 0,05 segundo. As câmeras gravam um a cada dois passos, o que dá 10 quadros por segundo. A lentidão da máquina não muda o vídeo.
- **Semente única por cenário**, usada para veículos, rotas, clima e trânsito.
- **O que sai de cada cenário:** um vídeo por câmera, o gabarito por quadro e um manifesto com versões, semente e hash.

### 2. A máquina é uma g6.2xlarge, só enquanto gera ou treina
| Item | Valor |
|---|---|
| GPU | NVIDIA L4, 24 GB |
| Processador e memória | 8 vCPUs e 32 GB |
| Preço consultado | US$ 0,98 por hora, sob demanda |
| Região | `us-east-1`, confirmada com a cota e o preço na spec 0.2.0 |

- **Só sob demanda.** A máquina fica disponível até o fim da sessão, sem interrupção pela AWS.
- A geração salva por cenário, e o treino salva checkpoint a cada 15 minutos. Se a sessão cair ou chegar ao limite de horas, o trabalho continua do último ponto salvo.
- O treino usa a mesma máquina. Testes curtos de treino rodam na RTX 4060 do autor.

### 3. Ciclo de uma sessão
1. A linha de comando mostra o custo estimado, e o autor confirma.
2. O Terraform cria a máquina, um bucket S3 temporário e as permissões mínimas.
3. A máquina gera os cenários e envia cada um ao bucket.
4. Os arquivos são baixados para `data/`, e o hash de cada um é conferido.
5. Só depois da conferência, o `destroy` apaga tudo, inclusive o bucket.
6. Um comando confirma que nenhum recurso do projeto ficou ativo.

O estado do Terraform fica num bucket próprio, permanente e pequeno, descrito no runbook.

### 4. Proteção contra gasto esquecido
O alerta de orçamento avisa em 50%, 80% e 100% de US$ 20, mas **não desliga nada**. A própria AWS informa que os dados de custo são atualizados no máximo três vezes ao dia, então o aviso pode chegar horas depois.

Por isso, a proteção principal fica na máquina: ela **se encerra sozinha depois de 6 horas**, ou antes, se ficar 30 minutos sem trabalho. No pior caso, uma sessão esquecida custa cerca de US$ 6. O encerramento apaga a máquina e o disco dela. O bucket continua até o `destroy`, com expiração automática dos arquivos em 7 dias.

### 5. Segurança da máquina
- Nenhuma porta aberta para a internet. O acesso é pelo Session Manager da AWS, e as portas do CARLA só respondem dentro da máquina.
- O autor entra com sessão temporária. Não há chave de longa duração no repositório nem no CI.
- A máquina só acessa o bucket do projeto.
- Bucket privado e criptografado.

## Alternativas descartadas
- **Máquina spot.** A AWS pode tomá-la de volta com dois minutos de aviso. Na consulta, custava cerca de US$ 0,82 por hora, só 16% menos, e a economia não compensa a interrupção.
- **CARLA 0.9.16 na máquina do autor.** Caberia em 8 GB, mas o projeto do CARLA não atualiza mais essa versão, e a imagem é menos realista.
- **CARLA 1.0 na máquina do autor.** Tem metade da memória de vídeo recomendada. Poderia abrir com qualidade baixa, mas 8 câmeras ao mesmo tempo são o caso mais pesado.
- **Vídeo com licença livre.** Parece mais real, mas não tem gabarito nem o mesmo veículo em várias câmeras.
- **g5.2xlarge.** Também tem 24 GB, com GPU de geração anterior. Fica como reserva se faltar g6.
- **Nuvem gratuita**, como Colab ou Kaggle. Tem limite de sessão e não garante rodar o simulador.
- **Máquina ligada o tempo todo.** Proibida pela seção 11 do `AGENTS.md`.

## Riscos
- **Velocidade com 8 câmeras.** É a maior incerteza. A meta é levar até 5 vezes a duração do cenário. A spec 0.2.0 mede isso primeiro. Se falhar, as saídas são gravar menos câmeras por vez, repetindo o cenário, ou reduzir a resolução ou a duração.
- **Cenário repetido pode sair diferente.** Gravar em partes só vale se o teste mostrar que as rotas se repetem.
- **Cota da AWS.** As máquinas G têm cota própria, que pode começar em zero. São necessárias 8 vCPUs sob demanda, pedidas antes da 0.2.0. Se a AWS recusar, uma ADR nova escolhe outro provedor de GPU.
- **Tempo de preparo.** A imagem do CARLA tem 14,3 GB compactados e é baixada a cada sessão. O tempo entra na medição de custo.

## Consequências
- A 0.2.0 traz o Terraform, o alerta de orçamento e o runbook de subir e derrubar em `docs/operacao/`.
- O custo estimado e o real de cada campanha ficam na spec.
- Quem clonar o projeto precisa de uma GPU de 16 GB ou de uma conta na nuvem para gerar vídeos. Para só rodar o produto, não.
- A conta da AWS entra no modelo de ameaças.
- O Terraform usa a licença BUSL-1.1, que não é de código aberto. Ele é só uma ferramenta executada à parte, então a ADR 0003 permite. O código fica compatível com o OpenTofu, que é aberto, para quem preferir.

## Referências
- CARLA 1.0, requisitos, https://carla-ue5.readthedocs.io/en/latest/start_quickstart/
- CARLA 1.0, Docker, https://carla-ue5.readthedocs.io/en/latest/build_docker/
- CARLA 1.0, passo fixo e modo síncrono, https://carla-ue5.readthedocs.io/en/latest/core_synchrony/
- Instâncias G6, https://aws.amazon.com/ec2/instance-types/g6/
- Preço da g6.2xlarge, https://instances.vantage.sh/aws/ec2/g6.2xlarge
- Interrupção do spot, https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/spot-interruptions.html
- Cotas do EC2, https://docs.aws.amazon.com/ec2/latest/instancetypes/ec2-instance-quotas.html
- AWS Budgets, https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-managing-costs.html
- Session Manager, https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager.html
- Terraform, provedor da AWS, https://registry.terraform.io/providers/hashicorp/aws/latest/docs
- OpenTofu, https://github.com/opentofu/opentofu
