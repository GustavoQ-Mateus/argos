# ADR 0002, linguagem de cada parte

Status: Aceita
Data: 2026-12-17
Substituída em parte por: ADR 0015, no momento em que o núcleo entra

## Contexto
A ADR 0001 separa o Argos em serviço de visão e núcleo, com um painel no navegador e, na etapa 4, a ingestão das câmeras. Cada parte tem uma necessidade diferente:
- a visão depende de bibliotecas de modelos e do cliente do CARLA;
- o núcleo tem regras de negócio, banco, API e atualização ao vivo;
- o painel roda no navegador;
- a ingestão da etapa 4 mantém 100 câmeras simuladas conectadas ao mesmo tempo e reconecta as que caírem.

O projeto também é de estudo, e usar mais de uma linguagem em papéis claros faz parte do objetivo. Isso não basta para justificar uma linguagem: cada uma precisa de um papel que faça sentido no Argos.

## Decisão
| Parte | Linguagem | Entra em | Motivo |
|---|---|---|---|
| Visão, treino, avaliação e gerador de cenários | Python | 0.1.0 | RF-DETR, PyTorch, `fast-plate-ocr` e o cliente do CARLA são bibliotecas Python |
| Núcleo | C# com ASP.NET Core | Etapa 3 | Tipos fortes para proteger as regras da ocorrência, com API, acesso a banco e atualização ao vivo na mesma plataforma |
| Painel | TypeScript estrito com React | Etapa 3 | Roda no navegador, e os tipos gerados do contrato apontam erro antes de executar |
| Ingestão das câmeras | Go | Etapa 4 | Muitas conexões simultâneas com pouca memória por conexão, num executável único e pequeno |
| Infraestrutura | HCL do Terraform | 0.2.0 | Exigido pela seção 11 do `AGENTS.md` |

### Python faz toda a visão
Detecção, rastreamento, características, leitura de placa e busca por texto e foto ficam em Python, tanto no treino quanto em uso. O mesmo código prepara a imagem nos dois momentos, o que evita diferença de resultado entre eles.

### O papel do Go
Na etapa 4, o Go conecta às câmeras, reconecta, distribui os quadros e publica os eventos no Kafka. Ele não executa modelos.

Levar a inferência para o Go exige uma ADR nova e um benchmark com o mesmo modelo, os mesmos vídeos e a mesma máquina, com duas condições:
- ganho de vazão ou de memória que faça diferença numa meta dos requisitos não funcionais;
- mesmo acerto da versão em Python.

### Versões
- **Python 3.13.** É a versão mais nova que todas as bibliotecas previstas declaram suportar, e tem correções de segurança até outubro de 2029.
- **.NET 10.** É a versão de suporte longo, até novembro de 2028.
- **Go, Node.js e TypeScript.** São fixadas na spec em que entram.

A spec que cria cada parte fixa a versão exata.

## Alternativas descartadas
- **Python só no treino e inferência em Go desde o início.** Obrigaria a reescrever em Go o preparo da imagem, o rastreamento e o pós-processamento, e a provar que o resultado é igual. Nenhuma medição mostra que isso é necessário.
- **Tudo em Python, inclusive o núcleo.** Reduziria o projeto a uma linguagem no servidor e é a alternativa mais simples. Foi descartada porque o núcleo já é uma aplicação separada pela ADR 0001, e os tipos do C# são verificados na compilação. O custo aceito é manter dois ambientes.
- **Núcleo em Go.** Dispensaria o C#, mas o núcleo é mais regra de negócio e banco do que concorrência, que é o ponto forte do Go.
- **Ingestão em Python ou C#.** As duas conseguiriam. O Go foi escolhido pelo modelo de concorrência da linguagem e pelo executável único, e a meta de 100 câmeras da etapa 4 confirma ou não a escolha.
- **C# desde a 0.1.0.** Criaria um projeto vazio até a etapa 3, contra o YAGNI.

## Consequências
- O CI cresce por etapa: Python na 0.1.0, C# e TypeScript na etapa 3 e Go na etapa 4.
- Os tipos do contrato são gerados em cada linguagem, para não divergirem.
- O MVP usa três linguagens, e quem contribui pode mexer em uma parte sem conhecer as outras.
- Se uma biblioteca não funcionar no Python 3.13, a versão é revista na spec 0.1.0, antes do código de visão.

## Referências
- Versões do Python, https://devguide.python.org/versions/
- Suporte do .NET, https://dotnet.microsoft.com/en-us/platform/support/policy/dotnet-core
- RF-DETR no PyPI, https://pypi.org/project/rfdetr/
- PyTorch no PyPI, https://pypi.org/project/torch/
- `trackers` no PyPI, https://pypi.org/project/trackers/
- `fast-plate-ocr` no PyPI, https://pypi.org/project/fast-plate-ocr/
- Cliente do CARLA no PyPI, https://pypi.org/project/carla/
- Concorrência em Go, https://go.dev/doc/effective_go#concurrency
- React com TypeScript, https://react.dev/learn/typescript
