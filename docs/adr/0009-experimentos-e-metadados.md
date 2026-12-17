# ADR 0009, experimentos e metadados

Status: Aceita
Data: 2026-12-17

## Contexto
O Argos promete que todo acerto vem com a métrica e o método que o produziram. Para isso, cada resultado precisa apontar para o código, os dados, os modelos e a semente usados.

Três características do projeto pesam aqui:
- os vídeos são gerados pelo próprio projeto, e ninguém consegue baixá-los de uma fonte pública;
- a geração e parte do treino acontecem numa máquina da AWS que é apagada no fim;
- o registro fica na máquina do autor, mas quem lê o repositório precisa conferir os números.

## Decisão
### 1. MLflow local
As execuções ficam no MLflow, com banco SQLite e arquivos em `data/`, fora do git. A tela do MLflow só abre na própria máquina, e o envio de dados de uso para os criadores da ferramenta fica desligado.

São registradas três coisas: geração de cenário, treino e avaliação.

### 2. Campos obrigatórios
| Campo | Vale para |
|---|---|
| Semente, commit do git e se havia alteração sem commit | Todas |
| Versões do Python e das bibliotecas, GPU e driver | Todas |
| Parâmetros e duração | Todas |
| Versão do CARLA, cidade, clima, câmeras e veículos | Geração |
| Custo estimado e real | O que rodar na AWS |
| Hash do manifesto de dados | Treino e avaliação |
| Nome, versão e hash de cada modelo | Treino e avaliação |
| Versão do contrato da visão | Avaliação, a partir da 0.2.0 |

Sem um campo obrigatório, a execução não começa. Se houver alteração sem commit, ela roda e fica marcada, mas **não serve para promover modelo nem para divulgar número**.

### 3. Manifesto de dados
Cada arquivo de dados ou modelo tem uma entrada no manifesto, com caminho, hash SHA-256, origem, licença e data. Arquivo gerado no CARLA também leva o cenário e a semente. O hash do manifesto é a versão dos dados.

O manifesto marca cada cenário como treino, validação ou avaliação. A linha de comando recusa um treino que inclua cenário de avaliação.

### 4. O que roda na AWS
A máquina da nuvem não acessa o registro do autor. Ela grava uma pasta com os campos obrigatórios, as métricas e os arquivos. Depois de baixar a pasta e conferir o hash, a linha de comando a registra no MLflow. Assim, nada se perde com o `destroy`.

### 5. Resultado público
O resumo de cada avaliação citada na spec, no README ou em post entra no repositório em JSON, com as métricas e os campos obrigatórios. O MLflow completo continua local. Placa não entra no resumo.

### 6. Promoção de modelo
Um modelo novo só substitui o atual quando a spec mostra as métricas dele ao lado das do anterior e das de uma referência simples, no mesmo conjunto.

### 7. DVC a partir da etapa 1
Até a 0.2.0, poucos vídeos e o manifesto bastam. Na etapa 1 o projeto passa a ter versões diferentes do conjunto de treino, e o **DVC** entra para trocar de versão e manter a segunda cópia fora da máquina. A spec escolhe onde essa cópia fica. O manifesto continua com a origem e a licença, que o DVC não cobre.

## Alternativas descartadas
- **DVC desde a 0.1.0.** Ainda não há dado para versionar.
- **MLflow num servidor.** Com um autor só, seria custo e superfície de ataque sem função.
- **Weights & Biases.** É bom para comparar execuções, mas depende de conta em serviço externo.
- **Planilha ou arquivo escrito à mão.** Nada garante que os campos foram preenchidos.

## Consequências
- A 0.1.0 entrega o registro e o manifesto funcionando, com uma execução de exemplo e testes.
- Um número do README pode ser conferido pelo resumo em JSON e refeito por quem tiver os mesmos dados.
- O conjunto de vídeos não é publicado no MVP, então quem está de fora confere o método, mas precisa gerar vídeos próprios para repetir a medição.
- O registro local precisa de cópia de segurança, junto com os vídeos da avaliação.

## Referências
- MLflow Tracking, https://mlflow.org/docs/latest/ml/tracking/
- MLflow, banco do registro, https://mlflow.org/docs/latest/self-hosting/architecture/backend-store/
- MLflow, dados de uso, https://mlflow.org/docs/latest/community/usage-tracking/
- DVC, https://dvc.org/doc
- SHA-256, FIPS 180-4, https://csrc.nist.gov/pubs/fips/180-4/upd1/final
