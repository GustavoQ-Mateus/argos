# ADR 0003, licença

Status: Aceita
Data: 2026-12-17

## Contexto
O Argos é um projeto aberto, de estudo, sem fins comerciais. A licença precisa ser fácil de entender e combinar com a de tudo o que o projeto usa. O que mais pesa nessa escolha são as bibliotecas de visão:

| Biblioteca | Para quê | Licença |
|---|---|---|
| Ultralytics | Detecção com YOLO | AGPL-3.0 |
| BoxMOT | Rastreamento | AGPL-3.0 |
| YOLO-World | Detecção por texto | GPL-3.0 |
| RF-DETR, de Nano a Large | Detecção | Apache-2.0 |
| `trackers` | Rastreamento | Apache-2.0 |
| OpenCLIP | Comparação entre texto e imagem | MIT |
| `fast-plate-ocr` | Leitura de placa | MIT |

Com as três primeiras, o projeto combinado teria de seguir a GPL ou a AGPL. Existem opções permissivas para as mesmas funções.

## Decisão
**O código e a documentação do Argos usam a licença MIT**, em nome de Gustavo Queiroz Mateus.

### O que não é código do projeto
| Item | Licença |
|---|---|
| Biblioteca de terceiros | A própria, com os avisos mantidos quando for redistribuída |
| Pesos treinados a partir do RF-DETR | Apache-2.0, a mesma do modelo de origem |
| Outros pesos publicados | Definida na ficha do modelo, compatível com o modelo de origem e com os dados |
| Vídeos e imagens gerados no CARLA | CC-BY, como o CARLA declara, sem versão, com crédito ao CARLA |
| Vídeo do autor | Definida em cada publicação |

A ADR 0007 decide quais dados e pesos podem ser publicados.

### Regra para dependência nova
| Licença | Pode entrar? |
|---|---|
| MIT, Apache-2.0, BSD, ISC, Zlib e PSF | Sim |
| LGPL e MPL-2.0 | Sim, como biblioteca separada e sem modificação |
| GPL e AGPL | Não no código nem como biblioteca. Uma ferramenta de desenvolvimento executada à parte é avaliada na spec |
| Só para uso não comercial, só para pesquisa ou sem licença declarada | Não, em código ou em modelo |
| Biblioteca proprietária de execução de hardware, como o CUDA da NVIDIA | Só opcional e não redistribuída, nas condições da ADR 0013 |

A regra vale para o código e para os pesos, porque os dois podem ter licenças diferentes. Os tamanhos do RF-DETR fora da Apache-2.0 ficam de fora por isso.

O CI verifica a licença das dependências a partir da 0.1.0, e a spec escolhe a ferramenta. Cada item também é registrado em `docs/referencias.md`.

## Alternativas descartadas
- **AGPL-3.0.** Obrigaria quem oferecesse uma versão modificada pela rede a abrir o código. Permitiria usar Ultralytics e BoxMOT, mas restringiria o reuso, e o projeto não precisa dessas bibliotecas.
- **Apache-2.0.** Também é permissiva e inclui uma cláusula de patentes. É uma boa opção, mas a MIT é mais curta e basta para um projeto de estudo.
- **Licença que proíbe vigilância.** Combinaria com o propósito do projeto, mas deixaria de ser código aberto pela definição da OSI, que não aceita restrição de uso. O aviso contra uso real fica no README.

## Consequências
- Qualquer pessoa pode usar, modificar e distribuir o código, até comercialmente, mantendo o aviso de licença.
- **A licença não impede o uso para vigilância real.** O README diz que o projeto não foi feito para isso.
- A busca por texto precisa de uma alternativa ao YOLO-World, que é escolhida na ADR 0005.
- O FFmpeg pode ser LGPL ou GPL, conforme a compilação. A variante é conferida na spec que publicar uma imagem Docker com ele.
- O arquivo `LICENSE` entra na 0.1.0.

## Referências
- MIT, https://opensource.org/license/mit
- Apache-2.0, https://www.apache.org/licenses/LICENSE-2.0
- AGPL-3.0, https://www.gnu.org/licenses/agpl-3.0.html
- Definição de código aberto da OSI, https://opensource.org/osd
- Licença dos recursos do CARLA, CC-BY sem versão declarada, https://github.com/carla-simulator/carla
- Licença do RF-DETR, https://github.com/roboflow/rf-detr
- Licença do `trackers`, https://github.com/roboflow/trackers
- Licença do OpenCLIP, https://github.com/mlfoundations/open_clip
- Licença do `fast-plate-ocr`, https://github.com/ankandrew/fast-plate-ocr
- Licença do Ultralytics, https://github.com/ultralytics/ultralytics
- Licença do BoxMOT, https://github.com/mikel-brostrom/boxmot
- Licença do YOLO-World, https://github.com/AILab-CVC/YOLO-World
- Licenças do FFmpeg, https://ffmpeg.org/legal.html
