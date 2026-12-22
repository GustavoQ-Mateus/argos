# Relatório da spec 0.2.0, parte 1: CARLA e AWS

Situação: fechada, à espera da revisão da orquestradora. As cinco sessões na AWS rodaram de ponta a ponta, sempre com `fetch`, `down` e `leftovers`. Resultado dos seis testes: T-02 e T-05 passaram, o T-01 passou só com 4 câmeras, o T-03 e o T-04 não são suportados pela API de texturas e o T-06 teve 1 modelo reprovado e 2 sem julgamento. Detalhes no fechamento, ao fim deste arquivo.

## Testes no CARLA
| Teste | Medida | Resultado | Passou | Evidência |
|---|---|---|---|---|
| T-01 | 8 câmeras: 469,3 s para 60 s de cenário, 7,82 vezes; 4 câmeras: 91,5 s, 1,53 vez | não passou com 8 câmeras (limite de 5 vezes) e passou com 4 | não com 8, sim com 4 | `results/t01/report.json` da sessão 4 |
| T-02 | SigLIP 2 acertou 87 de 96 recortes, 90,6% (com caixa 46 de 48, sem caixa 41 de 48), contra 85% de critério. Com os 100 recortes, 91%. Com o veículo reduzido a 96 px, 86,5% | passou, com 96 recortes porque 2 pares saíram com defeito, e com as ressalvas da sessão 5 | sim, com ressalvas | `results/t02-capture/`, `logs/t02.log` e `classification/t02/report.json` da sessão 5 |
| T-03 | modelos com mudança localizada da placa: 0 de 18, pedido 10 | não suportado: a chamada de textura por nome falhou nos 6 modelos com soquete de placa | não | `results/t03/report.json` da sessão 4 |
| T-04 | rodas 0 de 18 modelos, vidro escuro 0 de 18, sujeira 0 de 18, adesivos 0 de 18 | não suportado pela API | não | `results/t04/report.json` da sessão 4 |
| T-05 | diferença máxima entre duas execuções com a mesma semente: 0,000 m em 600 quadros, 20 veículos, 30 s, tolerância de 0,10 m, e com outra semente a diferença chega a 246,19 m em todos os quadros | diferença máxima de 0,000 m em 600 quadros | sim | `results/t05/report.json` da sessão 3, com `deterministic_collisions` ligado |
| T-06 | 18 modelos fotografados por trás, conferidos a olho: 15 sem sinal de país, 1 reprovado (`taxi.ford`), 2 sem como julgar por reflexo | nenhuma placa de formato brasileiro, mas 1 modelo identifica um país | não | `results/t06/` da sessão 4, fora do git |

Situação dos programas:
- **Teste de fumaça** (`smoke`): passou na sessão 1. Sobe o CARLA sem tela, grava um quadro e lista o catálogo.
- **T-02, classificação:** escrita e testada. A regra está em `vision/src/argos/evaluation/probe/roof_cargo.py` e o modelo em `vision/src/argos/evaluation/adapters/siglip_scorer.py`. O modelo real passou na RTX 4060 com duas imagens sintéticas, uma vermelha e uma azul, o que confere o carregamento e o pré-processamento, e não diz nada sobre caixas em teto.
- **T-02, recorte no simulador,** T-01, T-03, T-04, T-05 e T-06: escritos e testados contra um simulador falso, conferidos contra os nomes do cliente real, e todos rodaram no CARLA, como contam as sessões 3 a 5.

Para classificar os recortes, depois do `fetch`, a partir de `vision/`:

```powershell
uv sync --locked --group gpu
uv run --group gpu python -m argos.evaluation.probe.classify --crops <pasta dos recortes> --output <pasta de saída> [--exclude-pairs <números> --exclusion-reason <motivo>]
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
| T-02 | SigLIP 2 acertou 87 de 96 recortes, 90,6% (com caixa 46 de 48, sem caixa 41 de 48), contra 85% de critério. Com os 100 recortes, 91%. Com o veículo reduzido a 96 px, 86,5% | passou, com 96 recortes porque 2 pares saíram com defeito, e com as ressalvas da sessão 5 | sim, com ressalvas | `results/t02-capture/`, `logs/t02.log` e `classification/t02/report.json` da sessão 5 |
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

## Sessão 4, o que faltou
Comando: `argos cloud up --run t03,t04,t06,t02,t01 --max-minutes 105 --idle-minutes 15`, rodado pela sessão orquestradora com a autorização direta do autor, com o custo de até US$ 1,75 mostrado antes.

| Item | Valor |
|---|---|
| Máquina criada | 2026-12-21 00:12:30 UTC |
| Preparação | 254 s para baixar as imagens, em `results/environment.json` |
| T-02 | SigLIP 2 acertou 87 de 96 recortes, 90,6% (com caixa 46 de 48, sem caixa 41 de 48), contra 85% de critério. Com os 100 recortes, 91%. Com o veículo reduzido a 96 px, 86,5% | passou, com 96 recortes porque 2 pares saíram com defeito, e com as ressalvas da sessão 5 | sim, com ressalvas | `results/t02-capture/`, `logs/t02.log` e `classification/t02/report.json` da sessão 5 |
| `done.json` | `status: failed`, às 01:20:30 UTC, porque o T-02 foi parado pelo limite |
| Desligamento | 01:39:49 UTC, `reason: idle` em `logs/shutdown.json`, 15 minutos depois do fim do trabalho |
| Máquina em `terminated` | `shutting-down` às 01:40 UTC e `terminated` visto às 01:46 UTC |
| Tempo ligada | cerca de 1 hora e 34 minutos |
| Custo estimado | cerca de US$ 1,57, pelos US$ 1,00 por hora do `estimate` |
| Custo real | aguardando o Cost Explorer |

Os cinco testes publicaram `report.json`, e dessa vez os logs de cada teste subiram. O `fetch` baixou 303 arquivos e conferiu os hashes, o `down` apagou a sessão e o `leftovers` listou só as quatro peças permanentes. Um segundo `down`, que rodei em paralelo por engano com outro que já estava em andamento, falhou com 404 num arquivo que o primeiro já tinha apagado. Não sobrou nada.

**T-01, gravar 8 câmeras em 1080p a 10 quadros por segundo.** Falhou com 8 câmeras e passou com 4. Cenário de 60 s, 600 quadros por câmera, nenhum quadro perdido.

| Câmeras | Gravando e codificando | Só a simulação | Razão |
|---|---|---|---|
| 8 | 469,3 s | 460,6 s | 7,82 vezes, acima do limite de 5 |
| 4 | 91,5 s | 90,2 s | 1,53 vez |

O gargalo é o CARLA renderizando as câmeras, e não a codificação: a simulação sozinha leva quase o mesmo tempo, e o codificador só segurou a gravação por 40 s com 8 câmeras. Cada vídeo de 60 s tem cerca de 18 MB. O FFmpeg usado foi o `n8.1.3-1018-g945159fc5b-20261130`, com `--enable-version3` e sem `--enable-gpl` nem `--enable-nonfree`, com `libvpx-vp9` presente, conferido pelo programa antes de gravar. Não foi preciso medir com 2 câmeras, porque a de 4 passou.

**T-02, caixa no teto.** A captura escreveu 100 recortes, 50 pares, com veículo de pelo menos 227 px de largura, e o JSON diz `passed: true`. Esse resultado é um falso positivo: a caixa não aparece nos recortes. Nos pares conferidos a olho (`box-2` e `empty-2`, `box-5` e `empty-5`) as duas imagens são iguais, e o log mostra `prop attached, height 0.06 m` em todas as 50 tentativas. Duas causas possíveis, nenhuma provada: o prop `creasedbox01` é de fato uma caixa achatada de 6 cm, e o código deslocava o prop com `set_transform` depois de preso ao veículo, que provavelmente usa coordenadas do mundo e o leva para longe do teto. A classificação do SigLIP 2 não foi rodada, porque sem caixa visível ela não mediria o que o critério pede.

**T-02, o travamento no encerramento.** O `logs/t02.log` mostra a captura terminando em cerca de 30 s (50 tentativas, 100 recortes, `wrote report.json for t02` às 00:29:16 UTC), e depois o processo não terminou, até o limite de 20 minutos o parar. Esta é a causa observada do atraso, com o log como evidência: o programa escreveu o relatório e ficou preso no encerramento. O que prende dentro do encerramento do cliente CARLA não foi identificado. A sessão 3 provavelmente teve o mesmo travamento, porque os resultados só sobem quando o processo termina, o que combina com o que se viu, mas não há log dela para provar. O T-01, o T-03, o T-04 e o T-06 saíram sozinhos. Correção: o programa agora termina com `os._exit` logo depois de gravar o relatório e de descarregar as saídas, e um teste confere que um programa com uma thread bloqueada termina com o código pedido.

**T-03, placa diferente por veículo.** Não suportado pela API de texturas. Dos 18 modelos com quatro rodas, 6 trazem soquetes chamados `plate-position-1` e `plate-position-2` (`mini.cooper`, `ue4.audi.tt`, `ue4.chevrolet.impala`, `ue4.ford.crown`, `ue4.ford.mustang`, `ue4.mercedes.ccc`) e os outros 12 não trazem nenhum nome de placa. Nos 6, `World.apply_color_texture_to_object` falhou com `unable to find Actor to apply the texture`: a chamada age em objetos do mapa, e não em partes de um veículo. `Actor.apply_texture` não recebe a parte e repinta o veículo inteiro (mais de 99% dos pixels). Modelos com mudança localizada: 0 de 18, e o critério pede 10. Página da documentação gravada no JSON: <https://carla-ue5.readthedocs.io/en/latest/python_api/>. Uma pista para a parte 2, sem teste: o cliente tem `World.spawn_custom_mesh`, que poderia pendurar uma placa própria no soquete.

**T-04, rodas, vidro escuro, sujeira e adesivos.** Não suportado: rodas 0 de 18 modelos, vidro 0 de 18, sujeira 0 de 18, adesivos 0 de 18. Para rodas e vidros há nomes de parte em todos os modelos (`Wheel_Front_Left`, `SM_..._Glass...`), e a chamada falha com o mesmo erro do T-03. Para sujeira e adesivos nenhum nome de objeto, componente, osso ou soquete combina. O que funciona é repintar o veículo inteiro, e a cor pelo atributo `color` do blueprint.

**Os números de mudança dos testes T-03 e T-04 estavam errados.** As tentativas que falharam com erro ainda traziam 76% a 91% de pixels mudados, que era ruído de renderização (a comparação exigia pixel idêntico). O veredicto não muda, porque cada chamada falhou, mas o código foi corrigido: a comparação ignora diferenças de até 16 níveis, e uma tentativa com erro nunca conta como suportada.

**T-06, placas de fábrica.** Não passou. Conferi a vista traseira dos 18 modelos, e a frontal só do `mini.cooper`, a olho. Nenhum mostra placa com formato brasileiro.
- Placa legível e claramente fictícia: `ue4.chevrolet.impala` e `ue4.ford.crown`, com a palavra `CARLA`.
- Sem placa legível, só painel em branco ou liso: `tesla.model3`, `dodge.charger`, `dodgecop.charger`, `kia.niro`, `lincoln.mkz`, `mini.cooper`, `nissan.patrol`, `sprinter.mercedes`, `fuso.mitsubishi`, `carlacola.actors`, `firetruck.actors`, `ambulance.ford`.
- `ue4.ford.mustang`: placa pequena com poucas letras, sem formato identificável.
- **Reprovado:** `taxi.ford`, que traz um número de telefone no formato norte-americano pintado (`1-800 711-TAXI`) e uma placa com a palavra `DIAL 636`, o que identifica um país.
- Sem como julgar, por reflexo do sol na região da placa: `ue4.audi.tt` e `ue4.mercedes.ccc`.

Resumo: 15 de 18 sem sinal de país, 1 reprovado e 2 sem julgamento. As imagens ficam fora do git e de `docs/midia/`, porque trazem marcas de fabricante.

**Correções feitas depois da sessão 4:** o T-02 agora mede cada prop candidato (`travelcase`, `guitarcase`, `creasedbox01`, `briefcase`), escolhe o primeiro com pelo menos 20 cm de altura, ou o mais alto, prende o prop com posição relativa ao veículo, e só passa se pelo menos 90% dos pares mostrarem a caixa, medida pela diferença dos pixels na área do prop acima do ruído de duas fotos sem caixa. O `run.py` termina logo depois do relatório.

## Sessão 5, o T-02 refeito
Comando: `argos cloud up --run t02 --max-minutes 30 --idle-minutes 15`, rodado pela sessão orquestradora com a autorização direta do autor, com o custo de até US$ 0,50 mostrado antes.

| Item | Valor |
|---|---|
| Máquina criada | 2026-12-21 02:22:07 UTC |
| Preparação | 251 s para baixar as imagens |
| Captura do T-02 | de 02:28:35 a 02:30:01 UTC, cerca de 90 s, 50 tentativas e 100 recortes |
| Fim do programa | relatório escrito às 02:30:01 UTC, e o processo foi parado pelo limite de 20 minutos |
| `done.json` | `status: failed` às 02:50:52 UTC, por causa do limite |
| Desligamento | 02:53:02 UTC, `reason: max_time`, no limite de 30 minutos |
| Máquina em `terminated` | `shutting-down` às 02:54 UTC e `terminated` visto às 03:00 UTC |
| Custo estimado | cerca de US$ 0,55, pelos US$ 1,00 por hora do `estimate` |
| Custo real | aguardando o Cost Explorer |

O `fetch` baixou 109 arquivos e conferiu os hashes, o `down` apagou a sessão e o `leftovers` listou só as quatro peças permanentes. Um primeiro `fetch` que eu tinha deixado rodando em segundo plano disputou os mesmos arquivos com o segundo e acusou `different_hash` em alguns. Os arquivos foram baixados de novo e o teste do manifesto confere todos os hashes.

**A captura agora mostra a caixa.** O programa mediu os quatro adereços do catálogo, escolheu o `travelcase` (o primeiro com pelo menos 20 cm) e o prendeu ao veículo. Medidas em metros, largura, comprimento e altura:

| Adereço | Largura | Comprimento | Altura |
|---|---|---|---|
| `travelcase` (usado) | 0,33 | 0,57 | 1,26 |
| `guitarcase` | 0,13 | 1,24 | 0,49 |
| `briefcase` | 0,18 | 0,54 | 0,43 |
| `creasedbox01` | 0,91 | 1,03 | 0,06 |

Isso explica a sessão 4: o `creasedbox01` é uma folha achatada de 6 cm, e por isso não aparecia. O programa mede a mudança de pixels na área do adereço, acima do ruído de duas fotos sem caixa. Nos 50 pares a menor mudança foi 0,35, e o limite é 0,30. Conferi a olho os pares 13 e 20 e a mala aparece no teto.

**Dois pares com defeito.** Em `empty-13.png` e `empty-16.png` o veículo não foi desenhado, e só há a rua, enquanto em `box-13.png` e `box-16.png` ele aparece com a mala. Isso combina com a foto ter saído antes de o veículo ser desenhado, o que não foi provado. A orquestradora decidiu, antes de qualquer classificação, tirar os pares 13 e 16 inteiros, e eu rodei uma única vez, sem mexer em limite nem em frase. O programa de captura foi corrigido depois: dois quadros de descarte em vez de um, e o par só vale se a foto vazia e uma segunda foto vazia forem iguais, com tolerância de 5% dos pixels. Isso não foi provado contra o servidor.

**Classificação com o SigLIP 2 (`google/siglip2-base-patch16-256`, na RTX 4060).** Frases fixas: `a car with a box on the roof` e `a car with an empty roof`. Um recorte conta como certo quando a nota da caixa é maior que a do teto vazio, e o critério é 85% de acerto.

| Amostra | Recortes | Acertos | Com caixa | Sem caixa |
|---|---|---|---|---|
| Critério, sem os pares 13 e 16 | 96 | **87, ou 90,6%** | 46 de 48 | 41 de 48 |
| Comparação, os 100 recortes | 100 | 91, ou 91% | 48 de 50 | 43 de 50 |
| Extra, não é o critério: os 96 com o veículo reduzido a 96 px de largura | 96 | 83, ou 86,5% | 43 de 48 | 40 de 48 |

**T-02 passou, com 96 recortes, e não com os 100 que o critério pede.** Os erros do critério, por modelo: `ambulance.ford` 3 (teto vazio visto como caixa), `carlacola.actors` 3 (teto vazio), `firetruck.actors` 2 (1 vazio e 1 com caixa) e `fuso.mitsubishi` 1 (com caixa). Todos os 9 erros são de caminhões, ônibus e ambulância, e nenhum de carro de passeio. Na medida extra, com 96 px, os erros sobem a 13, e entram também um `ue4.chevrolet.impala` e mais erros nos mesmos veículos grandes.

Ressalvas deste resultado:
1. É sempre o mesmo adereço, uma mala em pé da mesma cor, e ela tem 1,26 m de altura, o dobro de uma mala comum, o que a deixa mais fácil de ver do que uma caixa real.
2. O veículo tem pelo menos 227 px de largura nos recortes, bem acima dos 96 px do critério. A medida extra com 96 px é a que mais se parece com o uso na busca, e ficou em 86,5%, muito perto do limite.
3. Nos 9 erros do critério as duas notas ficam abaixo de 1%, e a regra só compara uma com a outra, sem limite fixo. Os outros recortes não foram examinados nota a nota.
4. A comparação dos 100 recortes e a medida extra são informativas, e só a amostra de 96 decide.

**O travamento no encerramento continua.** O `os._exit` da sessão 4 não resolveu, porque `main` devolvia o controle antes e o Python destruía o cliente CARLA antes da saída. Corrigi para a saída acontecer dentro de `main`, com o cliente ainda vivo, e o teste agora usa um simulador falso cujo `__del__` bloqueia por dois minutos, o que o teste anterior não pegava. Isso não foi provado contra o servidor, e o limite de 20 minutos por teste continua valendo para o caso de ele travar de novo. O que prende no cliente CARLA segue sem causa conhecida.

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
| 4, o que faltou | cerca de US$ 1,57 | aguardando o Cost Explorer |
| 5, o T-02 refeito | cerca de US$ 0,55 | aguardando o Cost Explorer |
| Total | cerca de US$ 4,62, de um teto de US$ 15 e de um ponto de parada em US$ 10 | aguardando o Cost Explorer |

O `argos cloud estimate` dá US$ 1,00 por hora para a máquina, o disco de 150 GB e o endereço público. As cinco sessões previstas já foram feitas, e nenhuma outra está planejada.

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
- As permissões do `argos-operator` para criar e apagar a sessão foram usadas cinco vezes sem erro. O papel não tem SSM nem CloudWatch, e por isso a máquina nunca foi vista por dentro durante uma sessão.
- O Session Manager com a política mínima, e a conexão a uma máquina por ele, nunca foram exercitados.
- O encerramento do programa do T-02 com o cliente CARLA vivo, o `AttemptGuard` e a espera da foto vazia estável estão testados só contra simuladores falsos. Nenhuma sessão rodou o código depois dessas correções.
- O T-06 foi conferido a olho, uma imagem por vez, só na vista traseira dos 18 modelos e na frontal do `mini.cooper`, e não tem medida.
- Os adaptadores `carla_*` e `ffmpeg_video` não têm teste de unidade, e a cobertura total do projeto é 69%. Eles foram exercitados pelas sessões reais.

## Pendências do autor
1. Dizer se vale repetir o T-02 com os 100 recortes que o critério pede, e com mais de um adereço. A repetição custaria cerca de US$ 0,55, e a sessão 5 já passou com 96 recortes.
2. Conferir o custo real no Cost Explorer, que costuma sair com um dia de atraso, e anotar o valor aqui.
3. Decidir as questões da parte 2 listadas no fechamento.

## Fechamento da parte 1
Tabela final dos testes, depois das cinco sessões:

| Teste | Resultado | Passou |
|---|---|---|
| T-01, gravar 8 câmeras em 1080p a 10 quadros por segundo | 8 câmeras: 7,82 vezes a duração do cenário, acima do limite de 5. 4 câmeras: 1,53 vez | Não com 8, sim com 4 |
| T-02, caixa no teto vista pelo SigLIP 2 | 87 de 96 recortes certos, 90,6%, contra 85% de critério. Com os 100, 91%. Com o veículo a 96 px, 86,5% | Sim, com 96 recortes e as ressalvas da sessão 5 |
| T-03, placa diferente por veículo | 0 de 18 modelos, pedido 10. A API de texturas não age em partes do veículo | Não, não suportado |
| T-04, rodas, vidro escuro, sujeira e adesivos | 0 de 18 modelos em cada item | Não, não suportado |
| T-05, mesma semente repete as rotas | Diferença máxima de 0,000 m em 600 quadros | Sim |
| T-06, placas de fábrica | 15 de 18 sem sinal de país, 1 reprovado (`taxi.ford`), 2 sem como julgar (`ue4.audi.tt`, `ue4.mercedes.ccc`) | Não, 1 reprovado |

Custo, em estimativa pelos US$ 1,00 por hora: sessão 1, US$ 0,20, sessão 2, US$ 0,28, sessão 3, US$ 2,00, sessão 4, US$ 1,57 e sessão 5, US$ 0,55, no total de cerca de US$ 4,60, de um teto de US$ 15 e de um ponto de parada em US$ 10. O custo real do Cost Explorer ainda não saiu.

### Decisões que ficam para a parte 2
1. **Variação de aparência do gerador.** Só há modelo, cor do atributo `color` do blueprint e repintura do corpo inteiro por `Actor.apply_texture`. Placa, rodas, vidro escuro, sujeira e adesivos não saem da API de texturas (T-03 e T-04). A única pista para a placa é `World.spawn_custom_mesh` pendurando uma malha própria no soquete `plate-position-1`, que existe em 6 modelos, e ela não foi testada.
2. **Placas de fábrica (T-06).** Nenhuma tem formato brasileiro, e várias são painéis em branco ou a palavra `CARLA`. Tirar o `taxi.ford` do gerador, que mostra um telefone norte-americano e a palavra `DIAL`, e refotografar o `ue4.audi.tt` e o `ue4.mercedes.ccc` com outra luz antes de decidir sobre eles.
3. **Gravação (T-01).** Planejar com 4 câmeras, que levam 1,5 vez a duração do cenário. Com 8 câmeras são quase 8 vezes, e o gargalo é a renderização do CARLA, e não o codificador, que custou só 40 s a mais. Cada vídeo de 60 s a 1080p tem cerca de 18 MB.
4. **Semente (T-05).** A semente repete as rotas com `deterministic_collisions` ligado, a semente do Traffic Manager e o modo síncrono. O gerador deve repetir exatamente esses ajustes.
5. **Carga no teto (T-02).** O plano B não é necessário. Mas a mala de 1,26 m é grande demais, e os erros são todos de veículos grandes. Para a parte 2, usar mais de um adereço (`guitarcase` e `briefcase` têm 0,49 e 0,43 m de altura, e o `creasedbox01` é achatado e não serve) e medir de novo com veículos de passeio e com caminhões em separado. Se a busca depender dessa característica em veículo grande, ela vai errar mais.
6. **Encerramento do programa.** O travamento depois do relatório não está resolvido, e o limite por teste de `infra/machine/probes.sh` limita o estrago a 20 minutos. O gerador da parte 2 não deve depender de o processo terminar sozinho.
7. **Sessão na AWS.** Contar cerca de 10 minutos de preparação por sessão, dos quais 4 a 4,5 são o download das imagens. Os logs e os resultados agora sobem depois de cada teste.

