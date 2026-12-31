# ADR 0014, características localizadas no vídeo

Status: Aceita
Data: 2026-12-20
Substituída em parte por: ADR 0015, no trabalho marcado para a 0.3.0
Complementa: ADR 0004, com o detector de peças, ADR 0005, com a posição das características, e ADR 0006, com a região opcional no contrato

## Contexto
Até aqui, o plano era localizar só o veículo e dizer as características dele em texto. A ideia original do produto vai além: cada característica que tem lugar no veículo, como roda, placa, carga no teto, acessório e dano, deve aparecer no vídeo com a própria caixa. Assim o operador vê onde está o que o sistema afirma.

O que pesa na escolha:
- a meta de 80 quadros por segundo somando 8 câmeras, na RTX 4060 de 8 GB;
- peças pequenas, porque uma roda ocupa poucos pixels num quadro em 1080p;
- a ADR 0012, que proíbe marcação gravada no vídeo;
- as ADRs 0003 e 0007, que limitam as licenças de modelos e de dados.

## Decisão
### 1. Um segundo detector procura as peças
Um segundo **RF-DETR** procura as peças **dentro do recorte de cada veículo**, 2 vezes por segundo. O tamanho Nano é o ponto de partida. Ele é ajustado pelo projeto, porque o modelo publicado não conhece essas peças.

### 2. Cada peça pertence a um rastro
A peça fica ligada ao rastro do veículo de onde veio o recorte.

### 3. O player desenha as caixas
O player desenha por cima do vídeo original, pela ADR 0012. Entre duas observações próximas da mesma peça, ele estima a posição e usa linha tracejada. O intervalo máximo da estimativa é definido na spec 0.3.0.

### 4. O que tem caixa e o que é só texto
| Forma | Características |
|---|---|
| Caixa própria e texto | Rodas, vidros, placa, carga, acessórios, adesivos, danos e peças divergentes |
| Só texto | Cor, marca e modelo, observados pelo SigLIP 2 |

Característica vista sem posição continua valendo, só que sem caixa.

### 5. O contrato prevê a região desde a 0.2.0
Cada característica observada tem uma lista opcional de regiões. Cada região traz o instante, a caixa, a confiança e qual peça é, como a roda dianteira esquerda. Lista vazia quer dizer "sem posição", e não "não observada". Na 0.2.0, a lista volta vazia.

### 6. Suporte só com dado e medida
Uma peça só é dada como suportada com dado de licença conferida, pela ADR 0007, e com o acerto medido.

### 7. As duas versões são comparadas na 0.3.0
A versão 1 tem caixa só no veículo. A versão 2 tem caixa também nas características. As duas rodam nos mesmos vídeos, e o autor escolhe pelo acerto da busca, pelo acerto das caixas, pela velocidade e pela gravação do player lado a lado. Se a versão 2 perder, a versão 1 continua valendo, e o contrato não muda.

## Medição na RTX 4060
Feita em 2026-12-20, na RTX 4060 de notebook, com PyTorch 2.16.0, `rfdetr` 1.13.2 e meia precisão automática. O detector de veículos é o RF-DETR Medium.

| Modelo | Lote | Tempo por imagem |
|---|---|---|
| RF-DETR Medium, quadro inteiro | 8 | 5,79 ms |
| RF-DETR Nano, recorte | 16 | 2,39 ms |
| RF-DETR Small, recorte | 16 | 4,92 ms |
| SigLIP 2 Base | 5 | 2,32 ms |

O uso da GPU abaixo é **calculado** a partir desses tempos, supondo 8 câmeras a 10 quadros por segundo e 4 veículos visíveis em cada uma. O pico de memória foi medido, sem contar o que o sistema operacional ocupa.

| Configuração | Uso da GPU | Pico de memória |
|---|---|---|
| Versão 1 | 47% | 1,3 GB |
| Versão 2, Nano, 2 vezes por segundo | 62% | 1,6 GB |
| Versão 2, Small, 2 vezes por segundo | 79% | 1,8 GB |
| Versão 2, Nano, em todo quadro | 124%, não cabe | 1,6 GB |

As imagens eram sintéticas, e os modelos, os publicados, sem ajuste. A medição não cobre leitura do vídeo, rastreamento, leitura de placa nem perda de acerto em meia precisão. A spec 0.3.0 mede o fluxo completo.

## Alternativas descartadas
- **Um detector só, no quadro inteiro.** Na entrada de 576 pixels do Medium, uma roda de 14 pixels fica com cerca de 4.
- **Procurar peças em todo quadro.** Não cabe na placa, pela conta acima.
- **YOLO da Ultralytics.** Usa AGPL-3.0, fora da regra da ADR 0003.
- **Grounding DINO e OWLv2.** Localizam objetos a partir de texto e dispensam treino, mas são mais pesados. Podem servir de comparação.

## Riscos
- **Peças em veículos distantes.** A spec 0.3.0 define o tamanho mínimo que conta.
- **Limites do CARLA.** Nos testes da 0.2.0, a API não mudou placa, rodas, vidros, sujeira nem adesivos. Localizar as rodas ainda é possível, porque os modelos informam as peças. Placa e adesivos dependem de uma peça 3D própria, ainda não testada.
- **Danos.** Dependem de dataset com licença compatível. Sem ele, saem do MVP.
- **Imagem simulada.** O acerto pode cair em vídeo real.

## Consequências
- A 0.2.0 só muda no contrato.
- A 0.3.0 passa a treinar dois detectores e a comparar as duas versões.
- A placa vira uma classe do detector de peças na 0.6.0, sem um modelo próprio para achá-la.
- O gabarito dos cenários passa a trazer a posição das peças a partir da 0.3.0.

## Referências
- RF-DETR, https://github.com/roboflow/rf-detr
- SigLIP 2, https://arxiv.org/abs/2502.14786
- CARLA, API do Python, https://carla-ue5.readthedocs.io/en/latest/python_api/
- Grounding DINO, https://huggingface.co/IDEA-Research/grounding-dino-tiny
- OWLv2, https://huggingface.co/google/owlv2-base-patch16-ensemble
- Testes do CARLA, `docs/relatorio-0.2.0-parte1-carla.md`
