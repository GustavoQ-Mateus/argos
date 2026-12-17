# ADR 0005, busca por texto e busca vetorial

Status: Aceita
Data: 2026-12-17

## Contexto
Na 0.2.0, quem busca escreve algo como "SUV cinza com caixa no teto" e recebe os veículos mais parecidos. A [visão do produto](../produto/visao.md) exige que o resultado mostre o que bateu, o que divergiu e o que não foi observado. Um número único de semelhança não atende a isso.

O que mais pesa na escolha:
- o texto é em português ou inglês;
- a resposta sai em até 2 segundos no p95, sobre passagens já processadas;
- código e pesos têm licença permissiva, pela ADR 0003;
- os modelos dividem 8 GB de memória de vídeo;
- no MVP são poucos dados: 8 câmeras e 30 veículos por cenário.

## Decisão
### 1. O texto vira características
A busca combina dois caminhos:

| Caminho | Como funciona | Para que serve |
|---|---|---|
| Características | Um vocabulário em português e inglês reconhece tipo, cor e carga no texto. Cada item é comparado com o que foi observado na passagem | Define a ordem e explica o resultado |
| Semelhança | O texto inteiro é comparado com as imagens do veículo | Desempata e cobre o que o vocabulário não conhece |

"SUV cinza com caixa no teto" vira tipo SUV, cor cinza e carga no teto. O que o vocabulário não reconhece é mostrado como "comparado só por semelhança", nunca como "bateu".

Essa divisão existe por causa de uma limitação publicada: modelos que comparam texto e imagem erram ao ligar cada atributo ao objeto certo. Para eles, "SUV cinza com caixa marrom" e "SUV marrom com caixa cinza" podem parecer quase iguais.

### 2. O modelo é o SigLIP 2
O **SigLIP 2 Base, com entrada de 256 pixels**, transforma imagem e texto em vetores comparáveis. Ele é Apache-2.0, foi treinado em vários idiomas e faz os dois trabalhos:
- **observar características**, comparando a imagem com frases como "a car with a box on the roof" e "a car with an empty roof";
- **medir a semelhança** do texto inteiro.

Na 0.2.0, ele é usado sem treino. A partir da etapa 1, modelos treinados para cada característica podem substituí-lo onde a medição mostrar ganho.

Uma característica fica como **não observada** quando a imagem é pequena demais, a parte do veículo não aparece ou a confiança não passa do mínimo. A spec 0.2.0 define esses limites com vídeos que ficam fora do conjunto de avaliação.

### 3. Cada passagem guarda as melhores imagens
A visão escolhe até 5 recortes nítidos de cada passagem, em momentos diferentes, e calcula o vetor de cada um. Assim, o modelo não roda em todo quadro, e uma imagem ruim não decide sozinha.

### 4. O índice do MVP é SQLite com comparação exata
Passagens, características e vetores ficam num arquivo **SQLite**. A busca filtra por câmera e horário, carrega os vetores e compara todos com NumPy.

Um cenário tem no máximo algumas centenas de passagens. Com 480 passagens e 5 recortes, são 2.400 vetores, cerca de 7 MB. Comparar todos é rápido e não perde resultado, e um banco vetorial seria mais um serviço para manter sem necessidade.

### 5. Banco vetorial só na etapa 4
Com 100 câmeras em vigilância contínua, o volume muda. O **Qdrant** é o candidato, e o pgvector é a comparação, porque o PostgreSQL já estará no projeto. Um benchmark com o volume da etapa 4 e uma ADR nova decidem.

## Como a escolha é medida
- **Busca:** primeiro lugar e cinco primeiros, contra o gabarito.
- **Características:** acerto de tipo, cor e carga no teto, com a parcela de não observadas.
- **Idioma:** a mesma busca em português e em inglês.
- **Referências a superar:** só tipo e cor, e só a semelhança do texto inteiro.

A spec 0.2.0 fixa as metas antes da medição.

## Alternativas descartadas
**Busca**
- **Só a semelhança do texto inteiro.** É a mais simples, mas não explica o resultado e confunde atributos. Fica como referência a superar.
- **Modelo de linguagem para interpretar o texto.** Entende frases mais livres, mas pesa na GPU e pode variar a resposta. O vocabulário basta para as características previstas.
- **Modelo de visão e linguagem respondendo sobre cada veículo**, como o Qwen3-VL. Pode ser melhor em detalhes, mas é bem maior. Pode ser reavaliado na etapa 1 se o SigLIP 2 falhar.

**Modelos**
- **YOLO-World.** Usa GPL-3.0, fora da regra da ADR 0003.
- **Grounding DINO e OWLv2.** São Apache-2.0 e localizam objetos a partir de texto. O uso comum é passar imagem e texto juntos, o que repetiria o processamento das imagens a cada busca. O Argos precisa buscar em passagens já processadas.
- **CLIP da OpenCLIP.** É MIT e continua como substituto. A versão em vários idiomas é mais antiga que o SigLIP 2.
- **MobileCLIP 2 e Jina CLIP v2.** Os pesos têm licença restrita a pesquisa ou a uso não comercial.

**Índice**
- **Qdrant, Milvus ou pgvector desde o início.** Resolvem um volume que o MVP não tem.
- **Arquivos JSON soltos.** São simples, mas não têm filtro nem gravação segura se o processo cair.

## Riscos
- **A carga no teto pode ocupar poucos pixels.** O teste do começo da 0.2.0 mostra se o modelo a enxerga. Se não enxergar, a busca da 0.2.0 fica em tipo e cor, como já decidido.
- **Imagem simulada.** O SigLIP 2 foi treinado com imagens da internet e pode render menos no CARLA.
- **Cor muda com a luz.** Noite, chuva e sombra confundem cinza, prata e branco. O resultado é medido por clima.

## Consequências
- A 0.2.0 busca por texto sem treinar modelo e sem subir banco.
- Característica nova exige entrada no vocabulário e uma forma de observá-la.
- O índice fica atrás de uma porta, e trocar o SQLite não muda a regra da comparação.
- A busca por foto, na etapa 2, usa a assinatura de aparência de um modelo próprio, decidido na spec dela.

## Referências
- SigLIP 2, artigo, https://arxiv.org/abs/2502.14786
- SigLIP 2 Base, pesos, https://huggingface.co/google/siglip2-base-patch16-256
- Limitação com atributos e relações, https://arxiv.org/abs/2210.01936
- CLIP, https://arxiv.org/abs/2103.00020
- SQLite, https://www.sqlite.org/
- NumPy, https://numpy.org/
- Qdrant, https://github.com/qdrant/qdrant
- pgvector, https://github.com/pgvector/pgvector
- Grounding DINO, https://huggingface.co/IDEA-Research/grounding-dino-tiny
- OWLv2, https://huggingface.co/google/owlv2-base-patch16-ensemble
- Qwen3-VL, https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct
- MobileCLIP 2, https://huggingface.co/apple/MobileCLIP2-S2
- Jina CLIP v2, https://huggingface.co/jinaai/jina-clip-v2
