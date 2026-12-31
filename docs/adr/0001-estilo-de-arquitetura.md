# ADR 0001, estilo de arquitetura

Status: Aceita
Data: 2026-12-16
Substituída em parte por: ADR 0015, no momento em que o núcleo entra

## Contexto
O Argos junta dois problemas diferentes. Um é visão computacional, que depende de GPU e de bibliotecas de modelos. O outro é a regra da busca: denúncia, confirmação do operador, câmeras alcançáveis, trajetória e previsão. Essa regra precisa ser testada sem GPU, vídeo nem banco.

Estas condições pesam na escolha:
- o projeto tem um autor só, e o MVP roda inteiro numa máquina, com 8 câmeras;
- a visão nasce na 0.2.0, e o núcleo só na etapa 3;
- a visão não pode ler o gabarito, para a medição ser honesta;
- na etapa 4, a ingestão das câmeras entra em outro processo, sem reescrever a visão.

## Decisão
Duas aplicações, o serviço de visão em Python e o núcleo em C#. Cada uma é um **monólito modular, dividido por contexto, com arquitetura hexagonal**. Elas conversam só por um contrato versionado.

Na arquitetura hexagonal, a regra de negócio fica no centro e define portas, que são interfaces. Modelo de IA, banco, vídeo e rede ficam nos adaptadores, do lado de fora.

### Contextos
| Aplicação | Contexto | Forma |
|---|---|---|
| Visão | `vision` | Sequência de etapas: ler o quadro, detectar, rastrear, extrair características e formar a passagem. Cada modelo fica atrás de uma porta |
| Visão | `matching` | Regra pura. Compara o que foi informado com o que foi observado e ordena os candidatos |
| Visão | `evaluation` | Cenário, gabarito e métricas. Fica fora do produto |
| Núcleo | `incidents` | DDD tático. A ocorrência é um agregado e protege regras como "nada é acionado sem confirmação" |
| Núcleo | `routing` | DDD tático. Grafo de câmeras, tempo de deslocamento, trajetória e previsão |
| Núcleo | `surveillance` | Entra na etapa 4 |

A descrição do veículo, do contexto `vehicles`, e a passagem aparecem nas duas aplicações. O formato delas é definido no contrato, e cada lado gera os próprios tipos. Não há código compartilhado.

### Regras de dependência
1. A regra de negócio não importa biblioteca de modelo, vídeo, banco, rede nem nuvem.
2. `vision` e `matching` nunca importam `evaluation`, e por isso não alcançam o gabarito.
3. `matching` usa `vision` só pela interface pública, e `vision` não conhece `matching`.
4. `incidents` e `routing` conversam por interface pública, e nenhum lê as tabelas do outro.
5. Uma aplicação nunca lê o armazenamento da outra.

Um teste de arquitetura no CI verifica as regras 1 a 4 na aplicação a que cada uma se aplica. A regra 5 é garantida pela configuração, porque cada aplicação só recebe o acesso ao próprio armazenamento.

### Estrutura do repositório
Cada pasta nasce com o primeiro código dela.

| Pasta | Conteúdo | Entra em |
|---|---|---|
| `vision/` | Projeto Python, com um módulo por contexto e os testes | 0.1.0 |
| `infra/` | Terraform da AWS | 0.2.0 |
| `core/` | Solução C#, com um módulo por contexto e os testes | Etapa 3 |
| `web/` | Painel em TypeScript e React | Etapa 3 |
| `ingestion/` | Ingestão das câmeras em Go | Etapa 4 |
| `data/` | Vídeos, gabaritos e modelos, fora do git | 0.2.0 |
| `docs/` | Documentação e contratos | Já existe |

## O que fica para depois
- **Eventos e Kafka** entram na etapa 4, quando houver muitas câmeras e mais de uma cópia da visão. No MVP, o núcleo chama a visão direto.
- **CQRS** é avaliado na etapa 3 e só entra se leitura e escrita precisarem de modelos diferentes.
- **Event Sourcing** não está previsto. A auditoria da etapa 4 pede um registro que não se altera, e não a reconstrução de todo o estado.

## Alternativas descartadas
- **Uma aplicação só, em Python.** Seria a mais simples de operar. Foi descartada porque prenderia a regra da ocorrência ao mesmo processo dos modelos, com GPU e bibliotecas pesadas, e impediria escalar a visão sozinha na etapa 4.
- **Um serviço para cada contexto.** Traria rede, implantação e falha parcial entre partes que mudam juntas, sem equipe nem carga que justifiquem.
- **Orientada a eventos desde o início.** Com 8 câmeras na mesma máquina, a fila não resolve nenhum problema do MVP e dificulta repetir a avaliação com o mesmo resultado.
- **Pastas por tipo técnico**, como `models/` e `services/`. Espalha cada contexto por várias pastas e contraria a seção 3 do `AGENTS.md`.

## Consequências
- A comparação, a trajetória e a previsão são testadas em unidade, sem GPU.
- Trocar o detector ou o leitor de placa muda um adaptador, não a regra.
- O contrato entre visão e núcleo vira peça central, e mudá-lo exige versão nova.
- São duas aplicações para subir e observar a partir da etapa 3, e o núcleo precisa tratar a visão fora do ar.
- A busca por candidatos passa pela rede local, o que consome parte da meta de 2 segundos.
- Levar a visão para eventos na etapa 4 pede um adaptador novo e uma ADR própria.

## Referências
- Alistair Cockburn, Hexagonal Architecture, https://alistair.cockburn.us/hexagonal-architecture/
- Martin Fowler, Monolith First, https://martinfowler.com/bliki/MonolithFirst.html
- Martin Fowler, Bounded Context, https://martinfowler.com/bliki/BoundedContext.html
