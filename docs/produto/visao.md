# Visão do produto

Status: Aprovada

## Em uma frase
O Argos é um sistema de estudo para busca, identificação e acompanhamento de veículos procurados. A partir de uma denúncia com a placa e as características do veículo, ele o encontra nas câmeras próximas, monta o caminho e prevê em qual câmera ele deve aparecer em seguida.

## Problema
Procurar um veículo em câmeras de monitoramento costuma depender de duas coisas: ler a placa ou assistir às gravações uma por uma. A placa pode estar trocada, coberta, suja ou longe demais para ser lida. Assistir às gravações leva tempo, e o veículo continua andando enquanto isso.

O Argos estuda como juntar as pistas. A placa é a mais forte, e as outras características a confirmam ou sustentam a busca quando ela falta. O tempo de deslocamento entre as câmeras descarta o que não seria possível. A pergunta do projeto é quanto dá para acertar assim, e cada resposta vem com a métrica e o método que a produziram.

## Duas situações
| Situação | O que acontece | Quando entra |
|---|---|---|
| Busca imediata | O veículo acabou de ser roubado. O proprietário informa a placa e as características, e o sistema procura nas câmeras próximas, monta o caminho e prevê a próxima câmera | MVP |
| Vigilância contínua | O veículo foi roubado há semanas e está numa lista de procurados. Quando passa por qualquer câmera, o sistema compara a placa e as características e, se baterem, alerta o operador | Etapa 4 |

## Público
- **Quem lê o projeto:** desenvolvedores, recrutadores e pessoas curiosas sobre visão computacional e sistemas distribuídos.
- **Quem aparece nas histórias:** o proprietário, que informa a placa e as características, e o operador de monitoramento, que acompanha a busca, confirma o veículo e recebe os alertas. Os dois são fictícios e existem só para dar forma ao produto. Não há operador nem órgão real envolvido.

## Denúncia
A denúncia traz o local, o horário e o que se sabe do veículo. Ela aceita qualquer característica visível, em qualquer combinação:
- placa, completa ou parcial;
- tipo, marca, modelo e cor;
- danos e defeitos;
- peças faltando ou de outra cor;
- rodas, vidros, acessórios e adesivos;
- carga;
- estado geral, como sujeira e desgaste.

Nenhuma característica é obrigatória, mas a denúncia precisa de pelo menos uma. O contrato aceita todas desde a primeira versão, mesmo que a detecção de cada uma chegue em specs diferentes. O roadmap diz em qual spec cada uma entra.

**Exemplo:** HB20 preto, rodas prateadas, vidros com fumê escuro, lanterna traseira queimada e a placa. É um exemplo, não uma lista fechada. O CARLA não tem HB20, então a simulação usa um Mini Cooper preto, o hatch compacto do catálogo.

A busca aceita texto desde a 0.2.0 e foto do veículo a partir da 0.6.0.

## Regras da identificação
- A placa é a pista mais forte, mas nunca decide sozinha.
- Placa diferente não elimina o veículo, porque ela pode ter sido trocada.
- Placa igual com aparência muito diferente gera um aviso de possível clonagem.
- Característica que a câmera não consegue ver conta como "não observada", nunca como "não bate". Uma lanterna queimada, por exemplo, só aparece com a luz acesa.
- O resultado mostra o que bateu, o que divergiu e o que não foi observado, com a confiança de cada item.
- O sistema sugere, e uma pessoa confirma. Nenhum acionamento acontece sem o operador.

## Veículos
O projeto cobre carro, moto, caminhão, ônibus, van e utilitário. O que entra no MVP depende do catálogo do CARLA 1.0:

| Tipo | No catálogo do CARLA 1.0 | No MVP |
|---|---|---|
| Carro | 13 modelos, incluindo SUV, táxi e viatura | Sim |
| Moto | 4 modelos | Sim |
| Van | 1 modelo, Mercedes Sprinter | Sim |
| Ônibus | 1 modelo, Mitsubishi Fusorosa | Sim |
| Caminhão | 3 modelos: um de carga, um de bombeiros e uma ambulância | Sim, com pouca variedade |
| Utilitário e picape | Nenhum | Não. Depende de um modelo 3D ou de imagens de outra fonte com licença compatível |

## Como o projeto evolui
O núcleo vem primeiro: da denúncia à próxima câmera. Depois, cada parte é melhorada na ordem que a medição pedir. A ordem das specs está no [roadmap](../roadmap.md).

| Momento | Entrega |
|---|---|
| Spec 0.1.0 | Alicerce do repositório, sem funcionalidade de produto |
| Spec 0.2.0 | Um SUV com carga no teto encontrado num vídeo simulado por uma descrição em texto |
| Spec 0.3.0 | Denúncia, trajetória entre câmeras e previsão da próxima, no terminal |
| Da 0.4.0 à 0.10.0 | Treino das características, painel com o mapa, reconhecimento pela aparência entre câmeras, busca por foto, caixas nas peças, mais características e leitura de placa |
| Spec 1.0.0 | **Fim do MVP**, com o conjunto inteiro medido |
| Etapa 4 | Vigilância contínua com lista de procurados e alertas, ingestão das câmeras em Go, Kafka, Kubernetes e plataforma completa, com perfis de acesso e auditoria |
| Etapa 5 | Assistente com IA, operação completa e escala na nuvem |

Documentos anteriores a 2026-12-31 citam as etapas 1 a 3, da ordem antiga: a 1 era a busca completa num vídeo, com os treinos, a 2, o reconhecimento entre câmeras, e a 3, o núcleo com o painel, até o MVP.

## MVP
O MVP é a **busca imediata** e vai até a **spec 1.0.0**, em ambiente simulado no CARLA, com poucas câmeras. Nele, o operador:
1. registra uma denúncia com as características do veículo, o local e o horário;
2. vê os veículos mais parecidos nas câmeras próximas, com o que bateu, o que divergiu e o que não foi observado em cada um, e confirma qual é o procurado;
3. acompanha no mapa as passagens do veículo, com o horário e a confiança de cada uma;
4. vê a próxima câmera prevista e o horário estimado de chegada;
5. é avisado quando a placa bate e a aparência não, por possível clonagem.

O mapa do MVP é o da cidade simulada. O MVP roda numa máquina comum com GPU, sem AWS, sobre vídeos já gerados. Gerar vídeos novos exige uma GPU com 16 GB, conforme o CARLA 1.0.

### Quando o MVP está pronto
As metas abaixo são propostas e ainda não foram medidas.

**Conjunto de avaliação:** 30 denúncias com semente fixa numa cidade do CARLA, variando rota, horário e clima. Cada uma tem:
- 8 câmeras, pelo menos 4 delas sem sobreposição com as outras;
- 30 veículos, pelo menos 3 do mesmo modelo e cor do procurado;
- um procurado com pelo menos uma característica visível, além da placa, que o separa desses parecidos e que a denúncia cita.

As denúncias se dividem em três grupos de 10, e o resultado é mostrado no total e por grupo:
- a placa é informada e está legível em pelo menos uma câmera;
- a placa não foi informada, está coberta ou não dá para ler;
- a placa foi trocada depois do roubo.

| Medida | Como é contada | Meta |
|---|---|---|
| Busca, primeiro lugar | Denúncias em que o veículo certo é o primeiro resultado | 80% |
| Busca, cinco primeiros | Denúncias em que o veículo certo está entre os cinco primeiros | 95% |
| Placa, leitura completa | Passagens com placa legível em que todos os caracteres foram lidos certo | 90% |
| Placa, leitura errada | Leituras apresentadas como confiáveis que estavam erradas | No máximo 2% |
| Trajetória, precisão | Passagens atribuídas ao veículo que são mesmo dele | 90% |
| Trajetória, cobertura | Passagens reais do veículo que o sistema encontrou | 80% |
| Previsão, primeira opção | Previsões em que a primeira câmera sugerida é a próxima de verdade | 70% |
| Previsão, duas opções | Previsões em que a próxima câmera está entre as duas sugeridas | 90% |
| Previsão a tempo | Previsões certas emitidas antes de o veículo chegar à câmera | 90% |

Como a avaliação conta:
- **Operador.** O gabarito faz o papel dele e confirma o veículo só se ele estiver entre os cinco primeiros. Se não estiver, a denúncia falha também na trajetória e na previsão.
- **Placa legível.** O tamanho mínimo em pixels e o ângulo máximo são definidos na spec da placa, antes de medir.
- **Veículos idênticos.** Veículos sem nenhuma diferença visível entre si são medidos à parte, sem meta.

Para o MVP fechar:
- todas as metas são atingidas no conjunto de avaliação;
- a busca e a trajetória superam uma versão que usa só tipo e cor e outra que usa só a placa, e a previsão supera a escolha da câmera mais próxima;
- as 30 denúncias rodam de novo com um comando e chegam ao mesmo resultado;
- o fluxo do operador funciona do começo ao fim no mapa.

O conjunto de avaliação é fixado antes da primeira medição e nunca entra no treino. Se uma meta precisar mudar, ela muda numa versão nova da spec, antes da avaliação, com o motivo registrado.

### Validação complementar em vídeo real
O autor grava uma simulação com o próprio veículo para ver como o sistema se comporta fora do CARLA. A câmera fica parada, filmando o carro passar, e nunca presa num veículo em movimento, pela ADR 0012. É um teste combinado, sem denúncia nem investigação de verdade, e não conta nas metas do MVP. O vídeo original fica fora do repositório. O que for publicado desse vídeo sai com todas as placas e rostos cobertos, inclusive a placa do autor.

## Vigilância contínua
Entra na etapa 4. O veículo procurado fica numa lista, e cada passagem por uma câmera é comparada com ela, pela placa e pelas características. Se bater, o operador recebe um alerta e confirma ou descarta. Só depois da confirmação ele pode acionar o departamento, e esse acionamento é simulado na tela.

Essa situação passa por muitos veículos que ninguém procura. O modelo de ameaças define por quanto tempo os dados deles ficam guardados, com o menor prazo possível.

## Princípios
- **As pistas se somam.** Nenhuma característica decide sozinha, nem a placa.
- **Gabarito antes de opinião.** Acerto só é afirmado quando medido contra o gabarito do simulador.
- **Confiança sempre visível.** Todo resultado mostra o quanto o sistema tem certeza e por quê.
- **Limitações à vista.** Treinar e medir em simulação não prova que funcionaria em rua de verdade, e o README diz isso.
- **Veículo, nunca pessoa.** Nenhum modelo, campo ou tela trata de quem está no veículo ou na rua.

## Fora do escopo inicial
Ficam depois do MVP e continuam no roadmap:
- vigilância contínua, com lista de procurados e alertas, na etapa 4;
- ingestão de câmeras em Go, Kafka e Kubernetes, na etapa 4;
- plataforma completa, com perfis de acesso e trilha de auditoria, na etapa 4;
- assistente com IA, operação completa e escala na nuvem, na etapa 5;
- ruas reais do OpenStreetMap no grafo de câmeras;
- utilitários e picapes.

A AWS usada desde a 0.2.0 para gerar vídeo e treinar modelos é ferramenta de desenvolvimento. O produto do MVP não depende dela para rodar.

## Fora do projeto
Nunca entram, em nenhuma etapa:
- identificação de motorista, passageiro, pedestre ou qualquer outra pessoa;
- uso real, com câmera de monitoramento, denúncia ou investigação de verdade;
- conexão com a polícia ou com sistemas e bases de órgãos públicos.

## Privacidade
A placa fica visível dentro do sistema, porque a visão precisa lê-la e o operador precisa conferi-la. Ela é tratada como dado pessoal no prazo de descarte e nos logs, mesmo quando é fictícia.

Os vídeos do CARLA são publicados com a placa visível, porque tudo neles é simulado e as placas são claramente fictícias. O vídeo real, inclusive o do autor, só é publicado com placas e rostos cobertos, depois de uma conferência quadro a quadro. Vídeo de terceiros só é publicado se a licença permitir. O modelo de ameaças detalha o tratamento, a retenção e o descarte.

## Aviso
Projeto de estudo, de código aberto, sem cliente, sem fins comerciais e sem vínculo com órgão público ou empresa. Ele não deve ser usado para vigilância nem para decisões sobre pessoas ou veículos reais.
