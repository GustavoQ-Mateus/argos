# ADR 0013, leitura de vídeo e bibliotecas de GPU

Status: Aceita
Data: 2026-12-20
Substituída em parte por: ADR 0015, no trabalho marcado para a 0.3.0

## Contexto
A parte 2 da spec 0.2.0 precisa ler vídeo, para a visão processar os quadros e para o `argos play` tocar o original. Ela também roda modelos na placa de vídeo. As duas coisas trazem licenças que a ADR 0003 não previu.

**Vídeo.** A spec escolheu o pacote `av` para ler vídeo e deixou a variante do FFmpeg para conferir na implementação, pela ADR 0003. A conferência, registrada em `docs/relatorio-0.2.0-parte1-carla.md`, achou o seguinte:
- a roda oficial do `av` 19.1.0 traz dentro dela o `libx264` e o `libx265`, que são GPL;
- os metadados do pacote dizem BSD-3-Clause, então a verificação de licenças do CI não vê o problema.

A ADR 0003 não aceita GPL no código nem como biblioteca. O `av` não foi instalado.

**GPU.** O `torch` com suporte a CUDA, do grupo `gpu`, instala 12 pacotes da NVIDIA e o `cuda-toolkit`. Eles têm licença proprietária da NVIDIA ou nenhuma licença declarada no metadado. A ADR 0003 recusa os dois casos. Sem eles, os modelos rodam só no processador, e as metas de velocidade da spec 0.2.0 foram escritas para a RTX 4060.

A situação hoje:
- o grupo `gpu` está na trava, mas o CI não o instala;
- com o grupo instalado, a verificação de licenças acusa esses 13 pacotes;
- nenhuma exceção foi criada.

## Decisão
### 1. Vídeo pelo FFmpeg LGPL, como programa à parte
- **O mesmo programa nos dois lugares.** A visão e o `argos play` leem vídeo pelo mesmo programa FFmpeg LGPL já aprovado para o T-01, rodando à parte. O Python lê os quadros crus pela saída dele, sem ligar o FFmpeg como biblioteca. Em nenhum ponto o código do Argos se mistura ao FFmpeg.
- **Fixado pelo hash, nas duas plataformas.** A versão LGPL do mesmo repositório público é fixada pelo hash para Linux e para Windows, e é baixada por comando, como os pesos da ADR 0007. O hash é conferido antes do primeiro uso.
- **Só o FFmpeg baixado.** O Argos usa só o programa baixado e conferido, nunca o FFmpeg do PATH. Um FFmpeg com partes GPL instalado na máquina é ignorado.
- **Recusa na partida.** A leitura recusa um FFmpeg cuja configuração tenha `--enable-gpl` ou `--enable-nonfree`.
- **O `av` sai da tabela de dependências da 0.2.0.**

### 2. Bibliotecas da NVIDIA só como execução opcional, nunca redistribuídas
As bibliotecas proprietárias da NVIDIA são aceitas com estas condições, que valem juntas:
1. Ficam só no grupo `gpu` do `uv`, que é opcional. O produto roda sem elas, no processador e mais devagar.
2. Quem as instala é quem roda o projeto, direto do índice público. O Argos não as copia, não as embute e não as redistribui.
3. Nunca entram em imagem Docker, pacote publicado, release ou artefato do CI.
4. Cada pacote aparece por nome no arquivo de exceções, preso ao grupo `gpu`. A verificação falha se algum deles aparecer fora desse grupo na trava.
5. O README diz que a aceleração por GPU usa software proprietário da NVIDIA, com o link da licença.

O `torch`, o `transformers` e o `regex` são permissivos e só escrevem a licença num formato fora da lista. Eles seguem a regra comum de exceção da ADR 0003 e não dependem desta ADR.

### 3. A ADR 0003 continua valendo
Esta ADR só acrescenta um caso à tabela de dependências da ADR 0003: **biblioteca proprietária de execução de hardware, opcional e não redistribuída**. GPL e AGPL continuam fora.

## Alternativas descartadas
- **O `av` oficial, com os codificadores GPL dentro.** Contraria a ADR 0003, mesmo que o Argos só leia vídeo.
- **Compilar o `av` contra um FFmpeg LGPL.** Funciona, mas exige compilar no Windows e no CI a cada versão. É manutenção demais para o ganho.
- **OpenCV.** A biblioteca é Apache-2.0, mas o FFmpeg que vem dentro dela precisaria da mesma conferência. Ela também traria uma dependência grande só para ler vídeo.
- **CUDA instalado pelo instalador da NVIDIA, fora do `uv`.** A licença é a mesma, e o ambiente perde a trava e a reprodutibilidade.
- **Só processador.** Evita a licença, mas não atinge as metas de velocidade da spec 0.2.0, que foram escritas para a RTX 4060.

## Riscos
- **Velocidade do cano de dados.** Um quadro 1080p cru tem cerca de 6 MB. Isso é pouco para os 10 quadros por segundo da 0.2.0, mas pode limitar os 80 quadros por segundo do MVP. A 0.2.0 mede o tempo da leitura separado, e a 0.3.0 decide se precisa de outro caminho.
- **Licença da NVIDIA muda.** A revisão das dependências pelo Renovate passa a conferir também o metadado desses pacotes.
- **Duas versões do FFmpeg para manter.** A do Windows e a do Linux são do mesmo repositório e da mesma release, atualizadas juntas.

## Consequências
- A tabela de dependências da spec 0.2.0 troca o `av` pelo FFmpeg LGPL como programa à parte. Isso pede uma revisão da spec, sem código escrito na parte 2.
- O arquivo de exceções ganha os 13 pacotes da NVIDIA, cada um preso ao grupo `gpu`, e a verificação ganha um teste para essa regra.
- O README ganha o aviso sobre o software da NVIDIA.
- `docs/referencias.md` registra a licença da NVIDIA e as duas versões do FFmpeg.
- A ADR 0003 ganha uma linha que aponta para esta ADR.

## Referências
- Licenças do FFmpeg, https://ffmpeg.org/legal.html
- Versões LGPL do FFmpeg, https://github.com/FFmpeg-Builds/FFmpeg-Builds
- PyAV, https://github.com/PyAV-Org/PyAV
- Contrato de licença do CUDA, https://docs.nvidia.com/cuda/eula/index.html
- PyTorch com `uv` e índices de CUDA, https://docs.astral.sh/uv/guides/integration/pytorch/
- Conferência do `av` e das bibliotecas da NVIDIA, `docs/relatorio-0.2.0-parte1-carla.md`
