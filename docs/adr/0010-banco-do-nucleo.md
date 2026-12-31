# ADR 0010, banco de dados do núcleo

Status: Aceita
Data: 2026-12-17
Substituída em parte por: ADR 0015, no momento em que o núcleo entra

## Contexto
Na etapa 3, o núcleo em C# passa a guardar denúncias, ocorrências, candidatos, confirmações, câmeras, trajetórias e previsões. Esses dados precisam sobreviver a uma reinicialização e respeitar regras, como uma confirmação só existir para um candidato da mesma ocorrência.

O que pesa na escolha:
- o volume do MVP é pequeno, com 8 câmeras e uma ocorrência por vez;
- a descrição do veículo tem campos que variam de uma denúncia para outra;
- o banco divide a máquina com os modelos de visão;
- quem clonar o projeto precisa subir tudo com um comando;
- depois do MVP, o mapa passa a usar ruas reais do OpenStreetMap.

## Decisão
### 1. PostgreSQL, a partir da etapa 3
Só o núcleo acessa esse banco. A visão continua com o índice próprio, da ADR 0005, e a ligação entre os dois é pelo contrato. A versão é fixada na spec da etapa 3.

O acesso usa Entity Framework Core com o provedor Npgsql, e as migrations são versionadas no repositório. Consulta pesada é escrita em SQL, com o plano de execução registrado na spec.

### 2. Um esquema por contexto
| Esquema | Tabelas previstas |
|---|---|
| `incidents` | `reports`, `incidents`, `candidates`, `confirmations` |
| `routing` | `cameras`, `camera_links`, `trajectory_passages`, `predictions` |

Um contexto não consulta as tabelas do outro, como manda a ADR 0001. O desenho final das colunas sai na spec da etapa 3.

A descrição do veículo e o resultado da comparação ficam em `jsonb`, porque variam. O que participa de regra ou de busca, como estado, horário e câmera, fica em coluna própria, com as restrições no banco.

### 3. PostGIS só com o OpenStreetMap
No MVP, a câmera tem posição em metros na cidade simulada, e o que define as câmeras alcançáveis é o tempo de deslocamento, guardado em `camera_links`. O núcleo resolve isso sem extensão.

O PostGIS entra na spec que trouxer as ruas reais, para achar câmeras perto de um ponto e ligar cada uma à rua certa. A migration acrescenta a coluna geográfica e mantém as existentes.

O PostGIS usa GPL-2.0 ou posterior. O Argos só conversa com ele por SQL, como um programa separado dentro do servidor do banco, e não inclui o código dele. Pela ADR 0003, isso é avaliado na spec que o adotar, e os avisos de licença são mantidos se o projeto distribuir uma imagem com ele.

## Alternativas descartadas
- **SQL Server.** Tem edições gratuitas e bom suporte em C#, então custo não é o motivo. É proprietário, e quem clonasse o projeto teria de aceitar a licença dele. O projeto também não precisa de nada que só ele ofereça.
- **SQL Server para ocorrências e PostgreSQL para o mapa.** Dobraria migrations, cópias de segurança e testes, e dividiria dados que mudam juntos.
- **SQLite também no núcleo.** Bastaria para o volume do MVP, mas aceita uma escrita por vez e teria de ser trocado na etapa 4, com vigilância contínua e vários operadores.
- **Banco de documentos.** Guardaria bem a descrição do veículo, mas as relações entre ocorrência, candidato e confirmação são o centro do modelo.
- **Banco de grafos para as câmeras.** Oito câmeras, ou mesmo cem, cabem numa tabela de ligações.

## Consequências
- O projeto mantém um servidor de banco, e só a partir da etapa 3.
- Os testes de integração sobem um PostgreSQL real com Testcontainers, o que exige Docker.
- Mudar para o PostGIS não troca o banco nem o fluxo.
- O pgvector fica disponível para a comparação com o Qdrant na etapa 4, conforme a ADR 0005.
- A denúncia pode conter placa, que é dado pessoal. O modelo de ameaças define retenção e descarte.

## Referências
- PostgreSQL, versões e suporte, https://www.postgresql.org/support/versioning/
- PostgreSQL, `jsonb`, https://www.postgresql.org/docs/current/datatype-json.html
- PostgreSQL, esquemas, https://www.postgresql.org/docs/current/ddl-schemas.html
- PostGIS, busca por distância, https://postgis.net/docs/ST_DWithin.html
- PostGIS, licença, https://github.com/postgis/postgis/blob/master/LICENSE.TXT
- Npgsql para Entity Framework Core, https://www.npgsql.org/efcore/
- SQL Server, edições, https://www.microsoft.com/en-us/sql-server/sql-server-downloads
- Testcontainers para .NET, https://github.com/testcontainers/testcontainers-dotnet
