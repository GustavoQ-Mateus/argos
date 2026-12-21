# Relatório da spec 0.2.0, parte 1: CARLA e AWS

Situação: em andamento. As sessões 1 (teste de fumaça) e 2 (limite de tempo) rodaram de ponta a ponta na AWS. Na sessão 3, só o T-05 publicou relatório e passou. O T-02 não terminou nas duas horas, e o T-01, o T-03, o T-04 e o T-06 não chegaram a rodar. A sessão 4 repete só o que faltou.

## Testes no CARLA
| Teste | Medida | Resultado | Passou | Evidência |
|---|---|---|---|---|
| T-01 | não rodou na sessão 3 | não rodou na sessão 3 | não rodou na sessão 3 | a sessão 4 |
| T-02 | não terminou na sessão 3 | sem relatório, causa do atraso não confirmada | não | a sessão 4 |
| T-03 | não rodou na sessão 3 | não rodou na sessão 3 | não rodou na sessão 3 | a sessão 4 |
| T-04 | não rodou na sessão 3 | não rodou na sessão 3 | não rodou na sessão 3 | a sessão 4 |
| T-05 | diferença máxima entre duas execuções com a mesma semente: 0,000 m em 600 quadros, 20 veículos, 30 s, tolerância de 0,10 m, e com outra semente a diferença chega a 246,19 m em todos os quadros | diferença máxima de 0,000 m em 600 quadros | sim | `results/t05/report.json` da sessão 3, com `deterministic_collisions` ligado |
| T-06 | não rodou na sessão 3 | não rodou na sessão 3 | não rodou na sessão 3 | a sessão 4 |

Situação dos programas:
- **Teste de fumaça** (`smoke`): passou na sessão 1. Sobe o CARLA sem tela, grava um quadro e lista o catálogo.
- **T-02, classificação:** escrita e testada. A regra está em `vision/src/argos/evaluation/probe/roof_cargo.py` e o modelo em `vision/src/argos/evaluation/adapters/siglip_scorer.py`. O modelo real passou na RTX 4060 com duas imagens sintéticas, uma vermelha e uma azul, o que confere o carregamento e o pré-processamento, e não diz nada sobre caixas em teto.
- **T-02, recorte no simulador,** T-01, T-03, T-04, T-05 e T-06: escritos e testados contra um simulador falso, e conferidos contra os nomes do cliente real. Só o T-05 rodou no CARLA, e passou.

Para classificar os recortes, depois do `fetch`, a partir de `vision/`:

```powershell
uv sync --locked --group gpu
uv run --group gpu python -m argos.evaluation.probe.classify --crops <pasta dos recortes> --output <pasta de saída>
uv sync --locked
```

O teste do modelo real também exige o grupo `gpu`: `uv sync --locked --group gpu`, `uv run pytest tests/evaluation/test_siglip_scorer.py` e, no fim, `uv sync --locked`. Volte sempre ao estado do CI: com o grupo instalado, o teste das licenças das dependências falha, pelos pacotes do item 2 dos achados. Sem o grupo, o teste do modelo real é pulado.

A pasta dos recortes traz um `crops.json` com o arquivo, a presença da caixa e a largura do veículo de cada recorte. O programa recusa a amostra que não tiver 100 recortes, metade com caixa, todos com veículo a partir de 96 pixels.

## Critérios de aceite
| Id | Situação | Evidência até agora |
|---|---|---|
| CA-02 | Testado, e a execução real mostrou o custo e esperou a confirmação do autor | `test_up_shows_account_region_and_cost_before_applying`, `test_up_without_confirmation_creates_nothing` e `test_up_has_no_option_to_skip_the_confirmation`. Na sessão 1, o `up` mostrou conta mascarada, região, US$ 1,00 por hora e o limite, e criou a máquina só depois do "sim" do autor |
| CA-03 | Verificado nos dois limites, cada um com uma sessão real | `logs/shutdown.json` da sessão 1 diz `idle` e o da sessão 2 diz `max_time`. Ver "Sessão 1" e "Sessão 2" |
| CA-04 | Testado | `test_down_refuses_when_a_file_was_not_downloaded` e `test_down_refuses_when_a_local_file_has_another_hash`, em `vision/tests/platform/cloud/test_fetch_and_down.py` |
| CA-05 | Passou depois do `down` da sessão 1 | O `leftovers` listou só o bucket de estado, o papel, a política mínima e o alerta, e saiu com código 0 |

## Base na AWS
A base foi criada com o usuário IAM do autor, e o perfil `argos` assume o `argos-operator`.

Ocorrência na migração do estado: um comando apagou o arquivo de estado local antes de o `init -migrate-state` rodar. O estado foi recuperado sem perda, com `init` no backend remoto e `import` dos 11 recursos. Um `apply` in place só marcou o e-mail do alerta como sensível, e o plano final saiu sem mudanças. O runbook agora manda conferir `terraform state list` no backend novo antes de apagar o estado local.

Primeira conferência real, sem custo, com o perfil `argos`. A primeira tentativa falhou: o `budgets:ViewBudget` do papel vale só para orçamentos `argos-*`, e o `describe-budgets` lista todos. O `leftovers` passou a pedir o orçamento pelo nome, sem mudar a permissão. Saída seguinte, com o fim do nome do bucket mascarado:

```
permanent  bucket  argos-tfstate-********
permanent  role  argos-operator
permanent  policy  argos-session-manager
permanent  budget  argos-monthly
```

## Sessão 1, o teste de fumaça
Comando: `argos cloud up --run smoke --max-minutes 60 --idle-minutes 5`, rodado pelo autor depois de confirmar o custo.

| Item | Valor |
|---|---|
| Máquina criada | 2026-12-20 20:55:36 UTC |
| Fim do smoke | 21:02:16 UTC, em `done.json`, com `status: ok` |
| Desligamento por ociosidade | 21:06:49 UTC, em `logs/shutdown.json`, com `reason: idle` |
| Máquina em `terminated` | vista às 21:14:03 UTC. A AWS marcou `shutting-down` às 21:07:54 UTC, e o motivo foi `User initiated` |
| Tempo ligada | cerca de 12 minutos |
| Custo estimado | cerca de US$ 0,20, pelos US$ 1,00 por hora do `estimate` |
| Custo real | aguardando o Cost Explorer |

Resultado do smoke:
- o CARLA 1.0, imagem fixada pelo hash, subiu sem tela numa GPU NVIDIA L4 com driver 595.112.13, e o cliente e o servidor reportam a versão 1.0;
- o download das duas imagens do Docker levou 245 segundos, e o Docker 29.10.2 e a AWS CLI já vinham na imagem da máquina, sem instalar nada;
- o quadro de 1920x1080 foi gravado no mapa `Town10HD_Opt`;
- o catálogo tem 25 modelos de veículo, 18 com o atributo `color`, entre eles o Nissan Patrol e o Kia Niro, e 15 objetos estáticos que parecem caixas ou malas;
- ao nascer, o Nissan Patrol adicionou um único objeto à lista do mundo, sem objetos separados para placa ou rodas. Isso é só uma pista para os T-03 e T-04.

O desligamento por ociosidade funcionou como desenhado. O smoke acabou às 21:02:16, o último momento ocupado visto pela conferência de cada minuto foi pouco antes, e o desligamento veio 5 minutos depois. O temporizador de segurança estava marcado para 65 minutos depois do início da máquina, e não chegou a disparar.

O `fetch` baixou 9 arquivos e conferiu os hashes, o `down` apagou a sessão e o `leftovers` listou só as quatro peças permanentes.

Manifesto: o `fetch` registrou 4 arquivos de resultado em `vision/data-manifest.json`, e o teste da 0.1.0 que exigia o manifesto vazio foi trocado por dois: um confere que o manifesto é válido e que os caminhos da sessão não têm o nome do bucket, e outro confere que cada arquivo registrado existe com o hash certo, sendo pulado quando a pasta `data/` não está presente, como no CI. A pasta local de cada sessão passou a ser nomeada pela data de criação do bucket, e não pelo sufixo aleatório do nome dele, para nenhum identificador de sessão entrar no repositório.

## Sessão 2, o limite de tempo
Comando: `argos cloud up --run none --max-minutes 15 --idle-minutes 60`, rodado pelo autor. Sem teste rodando e com a ociosidade em 60 minutos, só o limite de tempo podia desligar a máquina.

| Item | Valor |
|---|---|
| Máquina criada | 2026-12-20 21:20:09 UTC |
| Fim da preparação | 21:21:06 UTC, em `done.json`, com `status: ok` e `run: none` |
| Desligamento por tempo | 21:36:32 UTC, em `logs/shutdown.json`, com `reason: max_time`, cerca de 15 minutos depois do início do script da máquina |
| Temporizador de segurança | marcado para 21:41:04 UTC, 20 minutos depois do início do script, e não chegou a disparar |
| Máquina em `terminated` | a AWS marcou `shutting-down` às 21:37:12 UTC, e o `terminated` foi visto às 21:43:34 UTC |
| Tempo ligada | cerca de 17 minutos |
| Custo estimado | cerca de US$ 0,28, pelos US$ 1,00 por hora do `estimate` |
| Custo real | aguardando o Cost Explorer |

O `fetch` baixou 3 arquivos e conferiu os hashes, o `down` apagou a sessão e o `leftovers` listou só as quatro peças permanentes, com código 0. O motivo gravado é `max_time`, e não `max`.

## Sessão 3, os testes de verdade
Comando: `argos cloud up --run t05,t02,t03,t04,t06,t01 --max-minutes 120 --idle-minutes 15`, rodado pelo autor, com o custo de até US$ 2,00 mostrado antes.

| Item | Valor |
|---|---|
| Máquina criada | 2026-12-20 21:53:45 UTC |
| Preparação | cerca de 8 minutos, com 245 s para baixar as imagens |
| T-05 publicado | 22:01 UTC, passou |
| T-02 | começou por volta de 22:01 e não publicou relatório até o desligamento |
| Desligamento por tempo | 23:54:37 UTC, `reason: max_time` em `logs/shutdown.json` |
| Máquina em `terminated` | `shutting-down` visto às 23:55 UTC e `terminated` às 00:01 UTC |
| Tempo ligada | cerca de 2 horas e 8 minutos |
| Custo estimado | cerca de US$ 2,00, pelos US$ 1,00 por hora do `estimate` |
| Custo real | aguardando o Cost Explorer |

O `fetch` baixou 5 arquivos e conferiu os hashes, o `down` apagou a sessão e o `leftovers` listou só as quatro peças permanentes.

Ambiente gravado em `results/environment.json`: GPU NVIDIA L4, imagens do CARLA e do executor fixadas por hash, e 245 s para baixar as imagens.

**T-05.** Duas execuções com a semente 20260101 dão posições iguais, com 20 veículos, 600 quadros e `deterministic_collisions` ligado. Uma execução com a semente 20260102 difere em todos os 600 quadros, até 246,19 m. O relatório publicado não prova que os veículos andaram. O programa agora grava também `largest_displacement_meters`, o maior deslocamento de um veículo na repetição.

**T-02.** Só chegou o `box-5.png`, de 1,5 MB, que fica fora do git e de `docs/midia/`. Nele aparece o teto de um micro-ônibus branco, coberto em parte por galhos e por um poste, e a caixa não se vê. Não há `crops.json` nem relatório.

**Causa do atraso do T-02: não confirmada.** O `logs/t02.log` não existe, porque os logs só subiam no fim do script, e o desligamento por tempo só enviava `shutdown.json` e `machine.log`. O papel `argos-operator` não tem SSM nem CloudWatch, então a máquina não pôde ser vista por dentro, e isso não foi contornado. Duas hipóteses, nenhuma provada:
1. O cliente esperou 60 s por tick ou por quadro, e o programa tratou cada falha como veículo pulado, até 150 tentativas, sem parar depois de falhas seguidas.
2. O teste terminou tarde, e o envio dos cerca de 100 recortes foi cortado pelo desligamento, o que combina com um único recorte ter chegado.

**T-01, T-03, T-04 e T-06** não rodaram, porque cada teste esperava o anterior sem limite de tempo.

**Correções feitas depois da sessão 3:**
- Cada teste agora tem limite de tempo: 12 minutos por padrão, 20 para o T-02 e 25 para o T-01. Passando do limite, o contêiner é parado, o log registra o estouro e o teste seguinte roda. Os valores ficam em constantes em `infra/machine/probes.sh`, e um teste local simula o estouro.
- Os logs e os resultados sobem logo depois de cada teste, e o desligamento por tempo tenta enviar a pasta de logs antes de desligar.
- T-02: para depois de 5 falhas seguidas ou de 15 minutos, grava cada tentativa com a hora, a etapa e a altura da caixa medida, e só fotografa de um ponto onde `cast_ray` não encontra nada entre a câmera e o teto, tentando as cinco direções.
- T-03 e T-04: o teste de controle com o corpo todo (`body`) não conta mais como item suportado.

Próxima sessão, a decidir pelo autor: `--run t03,t04,t06,t02,t01 --max-minutes 105`, com a soma dos limites em 81 minutos.

## API do cliente carla 1.0 conferida sem servidor
O cliente `carla==1.0` (roda do PyPI para Windows, instalada num ambiente descartável fora do repositório) foi inspecionado com `dir()`, sem servidor, antes da sessão 3. A documentação em `carla-ue5.readthedocs.io` não tem página por versão: a página `latest` se declara "CARLA 1.0, Unreal Engine 5.8", e as leituras dela batem com o cliente. A roda inspecionada é a do Windows, e a máquina da AWS usa a do Linux, da mesma versão.

| Nome usado nos testes | Existe no cliente 1.0 | Observação |
|---|---|---|
| `Actor.apply_texture(parameter, texture)` | sim | Sem argumento de parte: pinta o ator inteiro |
| `World.apply_color_texture_to_object(name, parameter, texture)` | sim | O nome vem de `get_names_of_all_objects` |
| `World.apply_textures_to_object` e as versões `float` | sim | Não usadas |
| `TextureColor(width, height)`, `.set`, `.get`, `Color(r, g, b, a)`, `MaterialParameter.Diffuse` | sim | |
| `WorldSettings.deterministic_collisions` | sim | Usado no T-05, e o `reload_world(False)` devolve o mundo novo |
| `Client.reload_world(reset_settings)` | sim | Devolve `World` |
| `TrafficManager.set_random_device_seed` e `set_synchronous_mode` | sim | |
| `World.set_pedestrians_seed` | sim | Sem semente geral do mundo |
| `Actor.get_component_names`, `get_bone_names`, `get_socket_names` e `get_component_world_transform` | sim | Não estavam na documentação lida. O T-03 e o T-04 passam a procurar nelas as peças do veículo, e a lista de cada modelo vai para o JSON |
| `World.spawn_custom_mesh(vertices, triangles, material)` | sim | Pista para adesivo e placa como malha à parte. Não usada ainda |
| `Vehicle.set_wheel_animation_override`, `set_wheel_*`, `apply_physics_control` | sim | Só pose e física. Não contam como mudar as rodas |
| `Vehicle.get_light_state`, `set_light_state`, `open_door`, `close_door` | sim | Portas e luzes existem, o porta-malas é `VehicleDoor.Trunk`. Não usados |
| atributo ou método de placa, fumê, sujeira ou adesivo em `Vehicle`, `Actor` ou `World` | não | Nenhum nome do cliente contém `plate`, `tint`, `dirt`, `sticker` ou `decal`. Só o servidor diz se os nomes de peça do veículo contêm algum |
| semente geral do mundo | não | Só a do Traffic Manager e a dos pedestres |
| bagageiro de teto | não | Só props avulsos, como `creasedbox01`, `travelcase` e `briefcase` |

Conferido também sem servidor: o inverso da matriz de uma `Transform` tem 4 por 4 e leva um ponto do mundo para o eixo da câmera com x para a frente, y para a direita e z para cima, como a projeção do T-02 supõe. Os nomes que existirem no cliente e falharem no servidor viram resultado real da sessão 3, com a mensagem de erro gravada no JSON.

## Custo
| Sessão | Estimado | Real |
|---|---|---|
| 1, teste de fumaça | cerca de US$ 0,20 | aguardando o Cost Explorer |
| 2, limite de tempo | cerca de US$ 0,28 | aguardando o Cost Explorer |
| 3, T-05 e T-02 | cerca de US$ 2,00 | aguardando o Cost Explorer |
| Total | cerca de US$ 2,50, de um teto de US$ 15 e de um ponto de parada em US$ 10 | aguardando o Cost Explorer |

O `argos cloud estimate` dá US$ 1,00 por hora para a máquina, o disco de 150 GB e o endereço público. As duas sessões do CA-03 já foram feitas. A sessão 4 roda só o que faltou da sessão 3.

## Decisões tomadas durante a implementação
| Assunto | Decisão |
|---|---|
| Alerta de orçamento | O `argos-monthly` não tem filtro, então já cobre a conta inteira |
| Alerta por projeto, pedido na seção 11 do `AGENTS.md` | Depende de ativar a tag `project` em Billing e fica para uma próxima spec |
| Monitor de anomalia de custo | Criado pelo autor no console, como proteção da conta. Está nos pré-requisitos do runbook |
| Conta esperada, seção 7 do `AGENTS.md` | `ARGOS_AWS_ACCOUNT_ID` no `.env`, conferida pelo `argos cloud`, e `allowed_account_ids` nas duas raízes do Terraform. Os programas que rodam na máquina ficam de fora |
| Hashes dos arquivos do modelo | Arquivo no formato do `sha256sum`, com o hash antes do nome. Em código, o gitleaks confundia os hashes públicos do tokenizer com credencial. Nenhuma barreira foi desligada |
| Vídeo do T-01 | FFmpeg LGPL como programa à parte, só na máquina da AWS, com VP9. AV1 pela GPU é a reserva. Aprovado pelo autor |

## FFmpeg escolhido
| Item | Valor |
|---|---|
| Arquivo | `ffmpeg-n8.1.3-1018-g945159fc5b-linux64-lgpl-8.1.tar.xz`, release `autobuild-2026-11-30-12-45` |
| Fonte | https://github.com/FFmpeg-Builds/FFmpeg-Builds |
| Hash | Fixado em `infra/machine/pins.env` e igual ao publicado na release |

Motivos:
- é uma compilação pública, com os scripts no mesmo repositório;
- a variante `lgpl` deixa de fora as bibliotecas só GPL, como `libx264` e `libx265`, segundo o README do repositório;
- o script `50-libvpx.sh` da release liga o `libvpx` no Linux;
- é estática, então basta um arquivo na máquina;
- a última compilação de cada mês fica publicada por dois anos.

Conferido sem executar o programa: nome, tamanho e hash pela API da release, e o `libvpx` pelo script. Na máquina, o T-01 precisa confirmar, pelo `ffmpeg -version` e pelo `ffmpeg -encoders`, que não há `--enable-gpl` nem `--enable-nonfree` e que existe o `libvpx-vp9`, e parar se não for assim.

## Versões
| Peça | Versão | Onde foi consultada |
|---|---|---|
| Terraform e provedor da AWS | 1.17.3 e 6.75.0 | https://developer.hashicorp.com/terraform/install e https://github.com/hashicorp/terraform-provider-aws/releases/tag/v6.75.0 |
| tflint | 0.66.0, a mesma do CI | https://github.com/terraform-linters/tflint/releases/tag/v0.66.0 |
| AWS CLI e uv | 2.44.2 e 0.13.14 | https://raw.githubusercontent.com/aws/aws-cli/v2/CHANGELOG.rst e https://github.com/astral-sh/uv/releases/tag/0.13.14 |
| `carla` | 1.0 | https://pypi.org/project/carla/ |
| `torch` e `torchvision` | 2.16.0 e 0.29.1, com CUDA 13.2 no Windows | https://docs.astral.sh/uv/guides/integration/pytorch/ |
| `transformers` | 5.27.1 | https://pypi.org/project/transformers/ |
| SigLIP 2 Base 256 | revisão `3f9f96cb90da5dbc758b01813f2f6f1aee24c1ab` | https://huggingface.co/google/siglip2-base-patch16-256 |

Em 2026-12-20, o OSV não apontava vulnerabilidade em nenhuma das versões da trava.

## Achados sobre licença
Decididos pelo autor na ADR 0013.

1. **Bibliotecas da NVIDIA.** O `torch` com CUDA instala 12 pacotes da NVIDIA e o `cuda-toolkit`, com licença proprietária ou sem licença no metadado. Entraram em `vision/license-exceptions.toml` por nome, cada um preso ao grupo `gpu`. Um teste lê a trava e falha se qualquer um deles, ou qualquer pacote `nvidia-*`, aparecer fora desse grupo. `torch`, `transformers` e `regex` têm exceção comum, com o motivo.
2. **Pacote `av`.** A roda oficial `av` 19.1.0 traz `libx264` e `libx265`, que são GPL, embora o `libavcodec` dela se declare LGPL 3, e a verificação de licenças não enxerga isso. O `av` saiu da spec, e a leitura de vídeo será feita pelo FFmpeg LGPL como programa à parte.

Para a parte 2:
- o README precisa do quarto aviso, sobre o software proprietário da NVIDIA na aceleração por GPU;
- `infra/machine/pins.env` já fixa o FFmpeg LGPL para Linux. Falta o do Windows e o comando que baixa e confere o hash;
- a trava traz pacotes da NVIDIA só de Linux (por exemplo `nvidia-cufile`, `nvidia-nccl-cu13` e `nvidia-nvshmem-cu13`) que não têm exceção, porque a ADR cita os 13 instalados no Windows. Quem instalar o grupo `gpu` no Linux vai precisar delas.

## Desvios do handoff
| Desvio | Motivo |
|---|---|
| `required_version` do Terraform é um intervalo, 1.10.0 ou mais novo | Compatibilidade com o OpenTofu, que não foi testada |
| Perfis `autor`, `autor-processo` e `argos`, sem o `default` | Padrão de credenciais do `AGENTS.md`, mais novo que o handoff |
| A máquina instala a AWS CLI e o Docker se faltarem | As notas da imagem da AWS não listam nenhum dos dois. Na sessão 1 não foi preciso, os dois já estavam lá |
| Saída liberada também na porta 80 | Pacotes do sistema |
| Download do modelo pela biblioteca padrão, e não pelo `huggingface_hub` | O `huggingface_hub` não está na tabela da spec |
| Duas supressões `# noqa: N801` em `vision/typings/torch/__init__.pyi` | Os stubs repetem nomes da biblioteca, `dtype` e `inference_mode` |

## Não verificado
- As permissões do `argos-operator` para criar e apagar a sessão. A leitura da conta, incluindo o orçamento, foi conferida pelo `leftovers`.
- O Session Manager com a política mínima, e a criação e a exclusão de uma sessão com um teste que roda mais de uma vez.

## Pendências do autor
1. Exceção de licença do `carla` em `vision/license-exceptions.toml`, que segue sem commit. O grupo `carla` em si já está commitado, porque a máquina precisa dele. Com o grupo instalado, o `check_licenses.py` falha até a exceção entrar.
2. A linha `ARGOS_AWS_ACCOUNT_ID=` no `.env.example`.
3. Criar o usuário IAM, o monitor de anomalia e a base, pelo runbook.
4. Depois do T-02 real, decidir sobre o plano B, se ele falhar.
