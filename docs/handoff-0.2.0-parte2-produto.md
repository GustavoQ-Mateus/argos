# Handoff 0.2.0, parte 2, o produto

Status: Aprovado
Spec: `docs/specs/spec-v0.2.0.md`, aprovada, seções 3 a 8
Sessão: implementadora única
Relatório de fechamento: `docs/relatorio-0.2.0-parte2-produto.md`

## Antes de começar
Leia, nesta ordem: `AGENTS.md`, a spec 0.2.0 inteira, com a decisão registrada no changelog, as ADRs 0001, 0003 a 0007, 0009 e 0011 a 0014, `docs/produto/glossario.md`, `docs/relatorio-0.2.0-parte1-carla.md` e as linhas P-03, P-04, P-07, C-02, C-04 e L-04 de `docs/seguranca/modelo-de-ameacas.md`.

Este handoff completa a spec e não a substitui. Se os dois divergirem, ou se algo estiver ambíguo, pare e pergunte.

## Escopo
Gerador de cenários, visão, busca, contrato, avaliação, `argos play` e documentação de divulgação.

Fica fora: treino de modelo, detector de peças e caixa em característica, que são da 0.3.0, ONNX, leitura de placa, busca entre câmeras, serviço gRPC e painel.

## Onde trabalhar
- Na branch `feature/primeiro-veiculo`, que já existe.
- Commits locais pequenos, conforme as seções 12 e 13 do `AGENTS.md`. `git add` só com caminhos escritos por extenso.
- **Sem push, PR, merge ou tag.** A orquestradora revisa antes.
- Não altere specs, ADRs, visão, roadmap, `.claude/`, `renovate.json` nem `scripts/`. O glossário já tem os termos desta parte. Se faltar algum, avise.
- Dependência fora da tabela da spec não entra sem o autor aprovar. Isso inclui biblioteca para calcular métricas.

## Quatro paradas
A sessão para em cada uma, manda o resumo à orquestradora e espera a resposta.

| Parada | Quando | O que o autor decide |
|---|---|---|
| A | Amostras do cenário de divulgação e um cenário de validação prontos | Aprova o visual |
| B | Os 28 cenários gerados e conferidos, com o conjunto de avaliação fixado em commit | Segue para as medições |
| C | Combinação de modelos e limites escolhida na validação | Libera a avaliação, que roda sobre esses valores |
| D | Avaliação, player e documentação prontos | Revisa o vídeo e o fechamento |

## Ordem sugerida
1. Contrato em Protocol Buffers, com o Buf no CI.
2. Regra da busca e vocabulário, com o teste antes do código. Não precisam de GPU nem de vídeo.
3. FFmpeg do Windows fixado, leitura de vídeo e pesos.
4. Gerador, testado contra o simulador falso. Primeira sessão na AWS e **parada A**.
5. Os 28 cenários e o vídeo de divulgação. **Parada B**.
6. Detecção, rastreamento, passagens, características e índice.
7. Comparações e limites, só na validação. **Parada C**.
8. Avaliação, `argos play` e documentação. **Parada D**.

O `argos play` tem um risco de desempenho descrito abaixo. Faça o teste dele cedo, no passo 3.

## Detalhes que a spec deixa em aberto
### Contrato
- `docs/contratos/vision/v1/`, pacote `argos.vision.v1`, com as mensagens da ADR 0006.
- Cada característica observada tem a lista opcional de regiões da ADR 0014, com instante, caixa, confiança e peça. Nesta spec ela volta sempre vazia. Um teste confere que vazia não vira "não observada".
- Os tipos gerados ficam só na borda. O domínio usa os próprios tipos.
- O `buf breaking` compara com a `main`. Na primeira versão não há com o que comparar, e o CI precisa tratar isso sem desligar a conferência.
- O manifesto de dados ganha o valor `showcase` no campo `usage`, para o cenário de divulgação. É valor novo e não quebra arquivo existente. A linha de comando recusa `showcase` na validação e na avaliação.

### Gerador
- Fica em `argos.evaluation`. O `carla` só é importado pelo adaptador de simulação.
- Reaproveite da parte 1 o que servir e mova para o gerador. O que era só teste da parte 1 continua separado, em `probe`.
- **Clima e luz:** 2 cenários de cada na validação e 5 de cada na avaliação.
- **Modelos fora:** `vehicle.taxi.ford`, `vehicle.ue4.audi.tt` e `vehicle.ue4.mercedes.ccc`, pelo T-06.
- **Carga:** varie o objeto, com `travelcase` deitado, `guitarcase` e `briefcase`. O `creasedbox01` não serve, porque tem 6 centímetros de altura. A carga fica apoiada no teto e gira com o veículo.
- **Semente:** use os mesmos ajustes do T-05. A semente de cada cenário fica no arquivo de definição.
- **Gabarito:** a caixa e a parte visível vêm da câmera de segmentação por instância do simulador. Se o CARLA 1.0 não a oferecer, pare e pergunte antes de estimar.
- **Conferência antes de aceitar um cenário:** o veículo aparece de fato na imagem, a carga aparece no teto do procurado e a tabela da seção 3 é cumprida. Na parte 1, dois pares saíram sem o carro, e um teste passou sem a caixa visível.
- **Encerramento:** o cliente do CARLA já travou depois de gravar o resultado. Cada cenário é enviado assim que termina, e o programa tem limite de tempo.
- Queda da máquina perde no máximo um cenário, e a geração retoma do seguinte.

### Cenário de divulgação
- Siga a ordem da spec: de 3 a 5 amostras, aprovação do autor, gravação, busca.
- As amostras variam posição da câmera, luz e carga, em 1920x1080, sem compressão com perda. O autor recebe cada arquivo em tamanho original, e não reduzido.
- O autor achou as imagens da parte 1 lavadas e com pouca nitidez. Trate a exposição, o contraste e a qualidade de renderização nos ajustes da câmera do simulador, e registre os valores usados.
- Rode o SigLIP 2 nas amostras e informe se ele reconhece a carga deitada. É só informação, e nenhum limite muda por causa disso.
- A gravação usa 30 quadros por segundo e o VP9 em modo de qualidade. Registre os parâmetros.

### Visão
- Etapas da ADR 0001, cada modelo atrás de uma porta do contexto `vision`. Tipo de biblioteca não passa da porta.
- O download e a conferência de pesos hoje ficam em `argos.evaluation`. A visão não pode importar esse contexto, então eles passam para `argos.platform`.
- Os pesos do RF-DETR têm origem, licença e hash no manifesto e são conferidos **antes** de abrir. A biblioteca baixa pesos sozinha, e esse caminho precisa ficar desligado, pelo CA-10.
- Confira a licença de cada dependência que `rfdetr` e `trackers` trazem. Se alguma for GPL ou AGPL, pare.
- A visão lê só o vídeo. O CA-09 roda com o gabarito ausente.
- Limites de tamanho, duração e tempo de leitura do vídeo, pelas linhas C-04 e L-04.
- Meça memória e velocidade no fluxo completo, com o tempo por etapa. A ADR 0014 traz números só dos modelos, com imagem sintética.

### Busca
- Regra pura em `argos.matching`, sem GPU nem banco.
- Confiança baixa, imagem pequena ou parte escondida resulta em "não observada", com o motivo.
- Na parte 1, os 9 erros de carga no teto foram em caminhão, ônibus e ambulância. Informe o acerto de carga separado entre carro de passeio e veículo grande.
- O CA-17 usa uma placa de exemplo na busca, porque o T-03 não permitiu placa por veículo.

### `argos play`
- Só `tkinter` e o FFmpeg à parte. Lê o vídeo original e o JSON da busca, e nunca grava vídeo.
- O FFmpeg entrega os quadros já no tamanho da janela.
- **Risco:** o `tkinter` pode não acompanhar 30 quadros por segundo. Meça cedo, com um vídeo qualquer. Se ficar abaixo, traga a medida e as opções, sem acrescentar dependência.
- A caixa vale para o quadro certo. Um teste confere a ligação entre o instante do vídeo e o do JSON.
- Texto da tela em português e em inglês, por arquivo de tradução.

### Avaliação
- O conjunto de avaliação é fixado em commit, com os hashes, antes da primeira medição.
- Modelo, rastreador, precisão numérica e limites são escolhidos **só** na validação.
- As metas valem sobre a primeira avaliação completa. A segunda execução é só para o CA-15. Se uma meta falhar, registre e pare. Não ajuste e rode de novo.
- AP50 e HOTA seguem a definição publicada, com teste sobre um caso pequeno calculado à mão.
- As duas referências simples usam as mesmas passagens.
- O resumo em `vision/evaluation-results/` diz o tamanho da amostra e não traz placa.

### Sessões na AWS
- **Só o autor confirma cada `up`.** Antes de pedir, mostre o custo máximo e o acumulado, que está em cerca de US$ 4,62.
- Ao chegar a US$ 10 acumulados, pare e pergunte. O teto é US$ 15, já com o vídeo de divulgação.
- Toda sessão termina com `fetch`, `down` e `leftovers`.
- Junte trabalho por sessão, porque a preparação leva cerca de 10 minutos.
- Teste tudo contra o simulador falso antes de pedir a sessão.

### Documentação
- `docs/midia/`: imagens de exemplo do T-01 ao T-06, que o CA-01 pede e ainda faltam, com no máximo 500 KB cada e sem nada que identifique um país. O vídeo e o GIF da tela entram depois da aprovação do autor.
- READMEs nos dois idiomas, com os quatro avisos, e `docs/vitrine.md` e `docs/referencias.md` atualizados.
- O README diz que o vídeo do post é de um cenário de demonstração, fora dos números.
- Modelo de ameaças: só as linhas que esta parte cumpre.
- Nenhum arquivo público traz conta da AWS, ARN, e-mail, usuário do sistema ou caminho pessoal.

## Como trabalhar
- Documentação da versão fixada, pelo Context7 ou pela página oficial, antes de escrever código que dependa dela.
- Teste antes do código no domínio de `matching` e nas métricas.
- Consulte o advisor antes de começar, quando travar e antes de dar o trabalho como pronto.
- Se um hook ou uma permissão bloquear algo, não contorne. Pare e diga o comando exato.
- Nunca leia, imprima ou copie credencial.

## Verificação
- A da seção 15 do `AGENTS.md` e a da seção "Verificação" da spec.
- `argos cloud leftovers` depois da última sessão.
- `git status --short` vazio no fim.

## Relatório
- Cada critério, do CA-07 ao CA-21, com o comando e o resultado, e o CA-01 e o CA-06 completados.
- Tabela das metas com o valor medido, na validação e na avaliação, em colunas separadas.
- Custo estimado e real de cada sessão.
- Versões e dependências novas, com a página consultada.
- Desvios, o que não foi verificado e o que o autor precisa decidir.

## Lista de fechamento, conferida contra a spec em 2026-12-21
Itens que a spec exige e que ainda não estavam prontos nessa data.

| Item | Onde a spec pede | Dono |
|---|---|---|
| Imagens de exemplo da parte 1 em `docs/midia/`, citadas no changelog | Seção 1 | Implementadora 2 |
| Conferência do cenário de divulgação contra a tabela da seção 3, feita sobre o vídeo e o gabarito baixados, porque o gerador não a rodou nessa gravação | CA-21 | Implementadora 2 |
| Cópia da avaliação para o Google Drive do autor, antes da primeira medição | Seção 3 e CA-08 | Autor |
| Conjunto de avaliação fixado em commit antes da primeira medição | CA-08 | Implementadora 2 |
| Aviso de que o projeto não é para uso real na saída de todos os comandos, vindo de arquivo de tradução | Impacto em segurança, P-04 | Terminal 3 |
| Modelo de ameaças com as linhas P-03, P-04, P-07, C-02, C-04, L-04 e N-01 a N-05 | Impacto em segurança | Terminal 3 |
| Precisão numérica e tamanhos do RF-DETR, rastreador, limites e frases do SigLIP 2 escolhidos só na validação | Seção 4 e parada C | Terminal 3 |
| `argos search`, `argos play` e `argos evaluate`, com o MLflow e o resumo em `vision/evaluation-results/` | Seções 5 e 7 | A definir |
| Relatório da avaliação com vans à parte, veículos com menos de 64 px, acerto por clima e luz, abertura do `search`, p95 de 100 buscas e comparação com os 80 quadros por segundo | Metas e O que observar | A definir |
| Duas execuções da avaliação com a mesma ordem e as mesmas métricas | CA-15 | A definir |
| Divulgação processada e buscada com os mesmos modelos e limites da avaliação, sem ajuste depois da primeira busca | Seção 3 e CA-21 | A definir |
| Créditos do CARLA, em CC-BY 4.0, e aviso da seção 7(a) do Unreal Engine também no vídeo | Seção 8 | A definir |
| Vídeo curto e GIF da tela do `argos play` em `docs/midia/`, revistos pelo autor quadro a quadro | Seção 8 e CA-18 | Autor e a definir |
| README em inglês e em português com os quatro avisos, vitrine, referências e runbook | Seção 8 e CA-19 | A definir |
| Custo real de cada sessão, pelo console de custos, no changelog | CA-06 | Autor |
| Changelog com o resultado de cada critério, status `Entregue`, PR com checks verdes, tag e release | CA-20 e AGENTS.md | Orquestradora |
