# ADR 0012, vídeo original sem marcação gravada

Status: Aceita
Data: 2026-12-18

## Contexto
O Argos mostra um veículo procurado em vídeo. É o que aparece nos posts, no painel e na demonstração na nuvem. Há dois jeitos de mostrar o destaque:
- gravar a caixa e a identidade dentro de um vídeo novo;
- tocar o vídeo original e desenhar o destaque por cima, a partir dos dados que a visão entrega.

O primeiro jeito cria um arquivo que parece prova de que aquele veículo estava ali, separado dos dados e da confiança que o produziram. Isso contraria dois princípios da visão do produto: a confiança sempre visível e o veículo, nunca a pessoa. Também facilita tirar o vídeo de contexto quando ele circula fora do projeto.

Há um cuidado parecido no teste com o veículo do autor, previsto na 1.1.0. Uma câmera presa num veículo em movimento filmaria ruas, pessoas e outros veículos sem controle, e faria o teste parecer acompanhamento de alguém.

O autor pediu as duas regras por cuidado de compliance, sem mudar o escopo do projeto.

## Decisão
### 1. A visão nunca grava a marcação no vídeo
- A visão entrega caixas, identidades, passagens e comparações como dados, no contrato da ADR 0006.
- Quem mostra o destaque é um player ou o painel, que tocam o vídeo original e desenham por cima.
- Nenhum comando gera um vídeo novo com caixa, identidade, confiança ou comparação gravada nos quadros.
- **Gravar a tela do player ou do painel para um post é permitido.** A gravação mostra o sistema funcionando, não um arquivo produzido pela visão.

### 2. O borrão é a única mudança gravada num vídeo exportado
O vídeo real publicado sai com placas e rostos cobertos, pela ADR 0011. Esse borrão é a única alteração gravada nos quadros de um arquivo exportado, e ele não leva nenhuma marcação de detecção.

### 3. No teste com o veículo do autor, a câmera fica parada
Na 1.1.0, a câmera fica fixa, filmando o carro do autor passar. **Nunca** se usa câmera presa num veículo em movimento. A spec da 1.1.0 traz essa regra.

### 4. Na demonstração na nuvem, o HLS leva só o vídeo original
Na 2.5.0, o vídeo vai ao navegador por HLS, um formato de transmissão em partes. O HLS leva só o vídeo original. As detecções seguem como dados à parte, e o painel desenha por cima.

### Onde cada regra aparece
| Regra | Onde |
|---|---|
| 1 e 2 | Spec 0.2.0, roadmap, arquitetura C4 e toda spec que mostrar vídeo |
| 3 | Roadmap da 1.1.0, visão do produto e a spec da 1.1.0, quando for escrita |
| 4 | Roadmap da 2.5.0 e a spec da 2.5.0, quando for escrita |

## Alternativas descartadas
- **Gravar o destaque num vídeo novo.** É mais simples de publicar, mas cria o arquivo que parece prova, separado dos dados.
- **Gravar o destaque só nos vídeos do CARLA.** Seriam duas regras para manter, e o hábito passaria facilmente para o vídeo real.
- **Câmera no carro do autor, filmando a rua.** Daria mais variedade de ângulos, mas filmaria terceiros sem controle.
- **Mandar o vídeo já marcado pelo HLS.** Economizaria o desenho no navegador, mas repetiria o problema da regra 1.

## Consequências
- A 0.2.0 precisa de um player simples que toque o vídeo original e desenhe o destaque a partir do resultado da busca.
- O painel da 0.11.0 desenha o destaque por cima do vídeo, e o mesmo vale para a demonstração da 2.5.0.
- O vídeo dos posts passa a ser uma gravação da tela.
- O teste da 1.1.0 tem menos variedade de ângulos, porque a câmera fica parada.

## Referências
- LGPD, Lei 13.709 de 2018, https://www2.camara.leg.br/legin/fed/lei/2018/lei-13709-14-agosto-2018-787077-normaatualizada-pl.html
- HTTP Live Streaming, RFC 8216, https://www.rfc-editor.org/rfc/rfc8216
