# Handoff 0.3.0, cenários

Status: Aprovado
Spec: `docs/specs/spec-v0.3.0.md`, aprovada e já na `main`
Branch: `feature/nucleo-cenarios`
Worktree: `.worktrees/nucleo-cenarios`
Relatório de fechamento: `docs/relatorio-0.3.0-cenarios.md`

Começa depois que o contrato estiver na `main`. Pode andar junto com o núcleo e com o serviço de visão. É o único dos três que usa a AWS.

## Antes de começar
Leia, nesta ordem: `AGENTS.md`, a spec, as ADRs 0009 e 0015, `docs/contratos/camera-network.schema.json` e `report.schema.json`, `docs/relatorio-0.2.0-parte1-carla.md`, o runbook em `docs/operacao/`, `vision/src/argos/evaluation/generator/`, os adaptadores `carla_*` e `infra/machine/`.

Este handoff completa a spec e não a substitui. Se os dois divergirem, ou se algo estiver ambíguo, pare e pergunte ao autor.

Antes de escrever, mostre ao autor um plano curto, com os arquivos, a ordem e como cada item será verificado, e espere a aprovação.

## Onde trabalhar
- Só dentro da worktree acima. Confira com `git rev-parse --show-toplevel` e `git branch --show-current` antes de editar.
- Pastas deste escopo:
  - `vision/src/argos/evaluation/`, no gerador, nos testes do CARLA e nos adaptadores, com os testes deles;
  - `vision/scenarios/core/`, pasta nova, e o arquivo do conjunto novo;
  - `infra/machine/`, só para os itens novos;
  - `vision/data-manifest.json`, só pelo comando que já o escreve;
  - `docs/referencias.md` e `docs/seguranca/modelo-de-ameacas.md`, só as linhas deste escopo.
- Não altere `matching/`, `vision/src/argos/vision/`, `core/`, contratos, Terraform, specs, ADRs, CI nem `.claude/`. Achou algo errado neles, escreva no relatório.
- O gerador da 0.2.0 continua igual, e os testes dele passam sem edição. As definições novas ficam em pasta própria, porque o leitor atual abre todas as de `vision/scenarios/` e só aceita as de 60 segundos.
- **Os vídeos não podem ficar na worktree, que é apagada depois do merge.** `ARGOS_DATA_DIR` aponta para a pasta `data/` do checkout principal. O autor define essa variável e a da conta da AWS.
- Commits locais pequenos. Sem push, PR, merge ou tag até a orquestradora revisar.

## Regras da AWS
- Nenhum `argos cloud up` sem a autorização do autor para aquela sessão, com o custo mostrado antes. Ele faz o `aws login`.
- Toda sessão termina com `fetch`, `down` e `leftovers`, um de cada vez, e com o gasto acumulado no relatório. Teto de US$ 10 e parada em US$ 8, somando todas.
- Tudo o que vai rodar lá passa antes no simulador falso. Cada item tem limite de tempo e publica o resultado assim que acaba, como hoje.
- Nada de conta, ARN ou nome de bucket em arquivo do repositório.

## Ordem sugerida
1. Rede de câmeras e rotas no domínio, em TDD, com um mapa sintético.
2. Gabarito pela posição e carga apoiada, contra o simulador falso.
3. Testes T-07 a T-11 e os itens novos em `infra/machine/`.
4. Sessão curta, relatório dos testes e **parada A**. A decisão é do autor.
5. Ajustes da parada A e geração dos 4 cenários de validação.
6. Os 10 de avaliação, conferidos e fixados em commit, e **parada B**.

## Detalhes que a spec deixa em aberto
### Testes da sessão curta
| Id | Como fazer |
|---|---|
| T-07 | Um cenário completo, de 180 segundos, com 4 câmeras. O relatório separa simulação, vídeo e gabarito. Num trecho de 20 segundos com uma câmera, compara o gabarito novo com o dos sensores da 0.2.0 e publica a diferença da caixa e da parte visível |
| T-08 | Três execuções da mesma semente: câmeras em um lugar, câmeras em outro e nenhuma câmera |
| T-09 | Lista os pontos possíveis, a distância pela rua entre eles e as saídas. Começa pelo `Town10HD_Opt`. Se não servir, tenta o `Town15`, que também vem no pacote |
| T-10 | Dois SUVs e três cargas, com uma foto de lado de cada par |
| T-11 | Um objeto plano preso atrás do veículo, com a imagem da placa aplicada por `Actor.apply_texture`. Primeiro o `static.prop.mesh` com uma malha plana do próprio motor, depois um objeto plano do catálogo. O texto é `ARGOS01`, que não segue formato de nenhum país |

- **T-09 e o tempo da previsão.** A primeira previsão sai 15 segundos depois da passagem, e as outras, 5. A 30 km/h, o veículo anda 125 metros em 15 segundos. Se a câmera seguinte estiver mais perto que isso, a previsão chega atrasada por causa do mapa, e não da regra. O alvo é pelo menos 130 metros de rua entre a saída de uma câmera e a entrada da seguinte. O `Town10HD_Opt` é pequeno: as câmeras da 0.2.0 couberam em cerca de 105 por 218 metros. Por isso a distância medida vai para a parada A, mesmo que o resto passe.
- **T-11 mudou de meio.** Pela documentação, `World.spawn_custom_mesh` cria uma malha parada, que não se prende a nada e dura até o mundo ser recarregado.

### Rede de câmeras
- Os cálculos de rua ficam no domínio, sobre um grafo comum, testável sem o CARLA. O adaptador só converte `Map.get_topology()` nesse grafo.
- As 4 câmeras são as mesmas em todos os cenários do mesmo mapa, escolhidas depois do T-09. Uma imagem de cada uma vai para a parada A.
- `region` de cada saída é o retângulo que contém a rua daquela saída, projetada no quadro. Duas saídas da mesma câmera não podem se sobrepor em mais de 20%.
- `distance_meters` é o caminho mais curto pela rua, do ponto da câmera, por aquela saída, até o ponto da outra câmera.
- O `camera-network.json` é validado pelo schema e não depende da semente. Um teste confere que duas sementes dão o mesmo arquivo.

### Tráfego
- 20 veículos, cada um com rota própria por `set_path`, sem repetir ponto de partida ao mesmo tempo. Quem termina a rota sai do cenário.
- Velocidade própria de cada veículo, entre 20 e 30 km/h, tirada da semente. Com todos iguais, a janela de chegada seria fácil demais.
- Semáforos ignorados e colisão determinística ligada, como na 0.2.0.
- O que vale é por onde o veículo passou, e não a rota planejada. A aceitação usa as posições gravadas.

### Ensaio sem câmera
Se o T-08 passar nas três execuções, cada cenário roda antes sem câmera, só com as posições. O que descumprir a tabela da spec é recusado ali, sem pagar a gravação. Se não passar, o ensaio não é usado.

### Carga no teto
- A altura do teto é medida na lataria, com uma câmera de profundidade olhando de cima, no trecho em que a carga vai apoiar. A carga encosta no ponto mais alto desse trecho.
- A folga é a menor distância na imagem de lado entre o fundo da carga e a lataria logo abaixo. O limite é de 3 centímetros. A trava de carga afundada continua.
- Os sensores extras só existem nessa preparação. Na gravação há só a imagem colorida.

### Gabarito
- Por câmera e quadro: a caixa 3D projetada, a parte visível e a identidade do veículo. A parte escondida por outro veículo sai da geometria das caixas. A escondida por prédio ou poste sai de raios lançados da câmera, só para veículo dentro do quadro com pelo menos 64 pixels de largura.
- Se os raios passarem do tempo do T-07, eles são lançados a cada 5 quadros, e o valor se repete entre eles.
- A passagem começa e termina com o veículo contável pela regra da 0.2.0, 64 pixels e metade visível. Ausência de até 2 segundos não a divide.
- O arquivo traz também o papel, o modelo, a cor e a carga de cada veículo, e a posição dele em cada quadro. É lido só por `evaluation`.
- A caixa projetada é maior que a do veículo na imagem. O relatório diz isso.

### Definições, sementes e denúncia
- Nomes `coreval01` a `coreval04` e `core01` a `core10`. Sementes 4001 a 4004 e 5001 a 5010, que não aparecem na 0.2.0.
- Clima da validação: um de cada. Da avaliação: 3 de sol, 3 nublados, 2 de chuva e 2 de noite.
- Cenário recusado pela conferência automática troca de semente pela próxima livre da mesma faixa, e o relatório lista cada troca com o motivo. Nunca se troca por causa do resultado da busca ou do caminho, que nem são calculados aqui.
- A denúncia é escrita pelo gerador no formato do contrato: um ponto por onde o procurado passou antes da primeira câmera, o horário em que passou e as características dele. Sem frase e sem placa.
- `vision/core-evaluation-set.json` guarda o hash de cada arquivo dos 10 cenários, como o da 0.2.0. O manifesto marca cada cenário como validação ou avaliação.
- Os vídeos de avaliação só são abertos para conferir a gravação. Nenhum modelo roda neles neste escopo.

## Verificação
- A verificação de `vision/`, da seção 15 do `AGENTS.md`, e o `shellcheck` nos scripts alterados.

Critérios da spec neste escopo:

| Id | O que mostrar |
|---|---|
| CA-01 | Tabela dos cinco testes, com evidência, e a decisão do autor com a data |
| CA-02 | Gasto por sessão e a saída do `leftovers` depois de cada `down` |
| CA-03 | Teste que lê os 14 cenários e confere a tabela da spec, pulado no CI, onde os vídeos não existem. A saída local vai para o relatório |
| CA-04 | Commit do conjunto e teste das sementes, contra a validação e a 0.2.0 |
| CA-12 | O mapa das câmeras e a denúncia não trazem identidade, papel nem rota de veículo |
| CA-19 | Comandos acima, na parte de Python |

O relatório registra as limitações do gabarito e, na parada B, lembra o autor de copiar os cenários de avaliação para o Drive privado antes da medição.
