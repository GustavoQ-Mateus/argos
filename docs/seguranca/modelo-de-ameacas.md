# Modelo de ameaças

Status: Aprovada
Data: 2026-12-17

Cobre o que pode dar errado com a segurança e a privacidade do Argos, da 0.1.0 ao fim do MVP, e antecipa o que a etapa 4 traz. É um planejamento. Hoje já existem o gitleaks e o Trivy no CI, os hooks locais e a proteção da `main`, e o resto entra com as specs. Cada spec que cria uma parte confirma as mitigações dela e indica o arquivo ou teste que as comprova.

As ameaças seguem o STRIDE. A parte de privacidade usa os princípios da LGPD, mesmo com dados fictícios, porque o domínio envolve placas e imagens de rua.

## O que precisa de proteção
| Ativo | Por que importa |
|---|---|
| Placas, trajetórias e imagens de veículos | Juntas, mostram por onde alguém andou. É o dado mais sensível do projeto |
| Vídeo real do autor | Pode mostrar a placa dele e, sem querer, outras pessoas e veículos |
| Gabarito, conjunto de avaliação e registro de experimentos | Sustentam todo número divulgado |
| Modelos publicados e código na `main` | É o que outras pessoas baixam e executam |
| Conta da AWS | Qualquer máquina criada nela é cobrada do autor |
| Máquina do autor | Guarda as sessões do GitHub e da AWS e executa as dependências |

## Fronteiras de confiança
1. Contribuição externa que entra por PR.
2. Pacotes, imagens Docker, ações do CI, modelos e datasets de terceiros.
3. Arquivos de vídeo e foto entregues à visão.
4. Navegador, painel, núcleo e visão, todos na máquina local.
5. Sessão do autor com a AWS e a máquina criada lá.
6. Tudo o que sai para o público, como README, vídeos, modelos e posts.

## Privacidade
### Dados e por quanto tempo ficam
Os prazos valem para o produto e são propostas. A spec que cria cada armazenamento confirma o prazo e testa o descarte automático.

| Dado | Prazo máximo | Motivo |
|---|---|---|
| Veículo não procurado: leitura de placa, recortes e vetores | **1 hora** | A busca imediata precisa olhar um pouco para trás, porque a denúncia chega depois do roubo. Passada a hora, tudo é apagado |
| Vídeo original das câmeras | **1 hora** | Mostra todos os veículos que passaram, então segue o prazo dos não procurados. Só os trechos da ocorrência são mantidos, e seguem o prazo dela |
| Candidato descartado pelo operador | 24 horas | Permite desfazer um descarte por engano |
| Ocorrência encerrada: placa, imagens e trajetória | 30 dias | Permite revisar o caso. Depois, ficam só contagens, sem placa nem imagem |
| Veículo na lista de procurados, etapa 4 | Até a retirada da lista, com revisão a cada 90 dias | Evita que um veículo recuperado continue procurado |
| Vídeo real do autor e tudo o que saiu dele | 30 dias depois da publicação, ou logo após o teste se não for publicado | O original fica fora do repositório |
| Logs | 14 dias | Nunca contêm placa |

**Exceção:** vídeos, gabaritos e resultados da avaliação feitos no CARLA não têm prazo, porque são simulados e precisam ser repetidos. A exceção não vale para imagem real.

**O prazo de 1 hora vale para o MVP**, em que a denúncia chega logo depois do roubo. A spec da etapa 4 revê esse prazo, porque o dono pode demorar a perceber o roubo, e registra o motivo do valor escolhido.

### Regras
- **Só o necessário, e só pelo tempo necessário**, como pedem os artigos 6º e 16 da LGPD. O sistema não pede nome, documento nem contato de quem faz a denúncia. O campo de texto avisa para não incluir dados de pessoas.
- **Placa nunca vai** para log, métrica, mensagem de erro, endereço de página, registro de experimento ou resumo público.
- **Vetor de aparência tem o mesmo cuidado da placa**, porque também serve para reencontrar um veículo.
- **Nenhuma identificação de pessoa.** Uma pessoa só pode ser detectada para ter o rosto coberto em vídeo real publicado. A posição é usada na hora e não é gravada.
- **Conexão com base externa é proibida**, seja de placas, proprietários ou órgão público.
- **Pedido de remoção.** O README indica como pedir a retirada de uma mídia publicada.

### Onde a placa aparece
- **Leitura e painel do operador:** sempre visível.
- **Vídeo do CARLA, inclusive publicado:** visível, com placas claramente fictícias.
- **Vídeo real publicado, inclusive o do autor:** placas e rostos cobertos.

A decisão está na ADR 0011.

### Borrão do vídeo real
- É feito só na exportação e entra na spec que publicar o primeiro vídeo real.
- A área é coberta por inteiro e o vídeo é gravado de novo. Um borrão leve não basta, porque há estudo mostrando que modelos conseguem reconhecer imagens borradas ou pixeladas.
- O arquivo publicado não leva metadados, como local e horário da gravação.
- **Na dúvida, cobre.** Se a placa não foi localizada, a região provável dela é coberta, com base na caixa do veículo.
- O para-brisa e as janelas também são cobertos quando alguém aparece.
- Antes de publicar, o autor confere o vídeo **quadro a quadro**. Nenhum detector acerta sempre.

## Ameaças
O risco combina chance e impacto. A coluna "Entra em" diz quando a mitigação precisa existir.

### Uso indevido e privacidade
| Id | STRIDE | Ameaça | Risco | Mitigação | Entra em |
|---|---|---|---|---|---|
| P-01 | Divulgação | Vídeo real publicado mostra placa ou rosto | Alto | Regras do borrão e conferência quadro a quadro | Primeiro vídeo real |
| P-07 | Divulgação | Placa de um vídeo do CARLA coincide com uma real | Baixo | Placas claramente fictícias e conferência das que já vêm nos veículos do simulador. **Feito na 0.2.0:** o teste T-06 fotografou a traseira dos 18 modelos de quatro rodas (`vision/src/argos/evaluation/probe/factory_plates.py`, teste em `vision/tests/evaluation/test_probes.py`) e as imagens foram conferidas a olho, sem medida. Nenhuma tem formato brasileiro, e várias são painéis em branco ou a palavra `CARLA`. Um modelo mostra um telefone norte-americano e dois não deram para julgar, e os três ficam fora de todo cenário por `EXCLUDED_MODELS` (`vision/src/argos/evaluation/domain/catalogue.py`), com teste em `vision/tests/evaluation/generator/test_planner.py` (`test_no_excluded_model_is_used_and_cargo_only_goes_on_suvs`). As quatro imagens de exemplo em `docs/midia/` não mostram placa de formato brasileiro, e a da traseira de um carro traz a palavra `CARLA` na placa. O risco que sobra é a conferência ser a olho, e os dois modelos sem julgamento podem voltar depois de novas fotos | 0.2.0 |
| P-02 | Divulgação | Histórico de veículos não procurados vira vigilância de todos | Alto | Prazo de 1 hora, descarte automático com teste e nenhuma busca por veículo sem ocorrência | Etapa 3 |
| P-03 | Divulgação | Placa aparece em log, erro ou registro de experimento | Médio | Tipo próprio para placa, que se mostra mascarado, e teste que procura a placa do cenário nas saídas. **Feito na 0.2.0 no `argos search` e no `argos play`:** `LicensePlate` (`vision/src/argos/matching/domain/query.py`) mostra só asteriscos em `str`, `repr` e `masked`. A busca manda ao codificador de texto só o texto já mascarado (`vision/src/argos/matching/domain/search.py`), e o JSON do contrato grava a placa mascarada (`vision/src/argos/matching/adapters/search_contract.py`). O player lê esse JSON e nunca recebe os caracteres. Testes: `test_the_plate_never_appears_in_any_output_and_is_answered_as_not_supported` e `test_the_logs_of_a_search_never_carry_the_text_or_the_plate` em `vision/tests/cli/test_search_command.py` (saída, erro, log, JSON e texto do codificador), `test_the_text_sent_to_the_encoder_has_the_plate_masked` e `test_a_text_with_nothing_but_a_plate_does_not_call_the_encoder` em `vision/tests/matching/test_search.py`, `test_a_search_with_a_plate_answers_not_supported_yet_and_never_writes_the_plate` em `vision/tests/matching/test_search_contract.py` e `test_the_overlay_never_carries_a_plate` em `vision/tests/cli/test_player_overlay.py`. O registro de experimento é coberto no `argos evaluate`, ainda nesta spec, e esta linha é completada quando ele existir | 0.2.0 |
| P-04 | Falsificação | Alguém usa o Argos com câmeras e pessoas reais | Alto | Aviso no README e na tela. Nenhuma integração pronta com câmera real ou base pública. **O risco não some, porque o código é aberto.** **Feito na 0.2.0 na linha de comando e na janela:** `show_product_notice` (`vision/src/argos/cli/notice.py`) escreve o aviso nas duas línguas na saída de erro de `process`, `search` e `play`, nunca na saída do resultado. O texto está só nos arquivos de tradução (`vision/src/argos/cli/messages/pt-BR.json` e `en.json`). O rodapé da janela repete o aviso em todo quadro e na tela de créditos (`vision/src/argos/cli/player/overlay.py` e `window.py`). Testes: `test_the_notice_goes_to_the_error_stream_and_never_to_the_result` em `vision/tests/cli/test_search_command.py`, `test_the_notice_goes_to_the_error_stream` em `vision/tests/cli/test_play_command.py`, `test_the_notice_of_the_project_is_always_in_the_window_in_the_language_asked` em `vision/tests/cli/test_player_overlay.py` e `test_both_translation_files_have_exactly_the_same_keys` em `vision/tests/cli/test_texts.py`. O leitor de mídia só abre arquivo `webm` (C-04), e o projeto não tem entrada de câmera. O aviso no README entra no fechamento da spec | 0.2.0 |
| P-05 | Adulteração | Placa clonada faz o sistema apontar o veículo errado | Médio | Placa nunca decide sozinha, aviso de clonagem e confirmação do operador | Etapa 3 |
| P-06 | Repúdio | Operador confirma ou busca algo, e não há registro | Médio | Confirmação com horário no MVP. Na etapa 4, trilha de auditoria que não se altera, com quem buscou e por quê | Etapas 3 e 4 |
| P-08 | Elevação | Caminho de arquivo de uma opção ou de um JSON adulterado faz o comando ler fora da pasta de dados | Baixo | Nome de índice só com letras, números, ponto, hífen e sublinhado (`check_identity` em `vision/src/argos/cli/process_command.py`), e caminho de vídeo do resultado que sai da pasta de dados é recusado (`resolve_video` em `vision/src/argos/cli/play_command.py`). O JSON do `search` só é aceito com a versão do contrato e com o vídeo da câmera do candidato (`vision/src/argos/cli/player/selection.py`), e o vídeo ainda passa pelos limites de C-04. O vídeo dado de propósito em `--video` é escolha de quem roda e não passa pela pasta de dados. Testes: `test_an_index_name_that_could_leave_the_folder_is_refused` em `vision/tests/cli/test_search_command.py`, `test_a_path_in_the_result_that_leaves_the_data_folder_is_refused` e `test_a_video_that_is_not_in_the_data_folder_stops_the_command_and_says_how_to_point_to_it` em `vision/tests/cli/test_play_command.py`, `test_a_result_of_another_version_of_the_contract_is_refused` e `test_a_candidate_whose_camera_has_no_video_is_refused` em `vision/tests/cli/test_player_selection.py` | 0.2.0 |

### Código, dependências e modelos
| Id | STRIDE | Ameaça | Risco | Mitigação | Entra em |
|---|---|---|---|---|---|
| C-01 | Adulteração | Pacote, imagem ou ação do CI malicioso | Alto | Versões fixadas, lockfile, imagens por hash, ações por SHA, Trivy e Renovate. **Feito na 0.1.0:** versões exatas em `vision/pyproject.toml` e `vision/uv.lock`, ações por SHA e imagem do gitleaks por hash em `.github/workflows/`, verificados por `vision/tests/repository/test_workflows.py`, Trivy no job `vulnerabilidades` e licenças das dependências por `vision/tools/check_licenses.py` | 0.1.0 |
| C-02 | Elevação | Arquivo de modelo executa código ao ser aberto | Alto | Pesos fixados por SHA-256 e conferidos antes de abrir (`platform/models.py`, `vision/adapters/pinned_models.py`, teste `test_models.py`). O SigLIP 2 é aberto em `safetensors`. O RF-DETR só é publicado em `.pth`, então o hash é a barreira principal | 0.2.0 |
| C-03 | Adulteração | Dataset de terceiro com imagens erradas ou licença trocada | Médio | Conferência da ADR 0007 e manifesto com hash | Etapa 1 |
| C-04 | Elevação | Vídeo ou foto malformado explora o leitor de mídia | Médio | Só `webm` com VP9, com limite de tamanho, duração, resolução e quadros por segundo, tempo máximo de leitura, demultiplexador fixo e só o protocolo de arquivo. FFmpeg fixado por hash no código, o do pacote e o de cada programa, conferido antes de usar, e recusado se tiver parte GPL ou não livre (`vision/adapters/ffmpeg_reader.py`, `platform/tools.py`, testes `test_ffmpeg_reader.py` e `test_tools.py`) | 0.2.0 no vídeo, etapa 2 na foto |
| C-05 | Elevação | PR externo altera o CI para ganhar acesso | Médio | Sem `pull_request_target`, permissões mínimas e proteção da `main`. **Feito na 0.1.0:** permissões vazias no workflow e `contents: read` por job, `security-events: write` só nos jobs do CodeQL, checkout sem credencial guardada e tempo máximo em todo job, verificados por `vision/tests/repository/test_workflows.py`. A proteção da `main` é configurada depois do merge com `scripts/configurar-repo.sh` | 0.1.0 |
| C-06 | Divulgação | Segredo enviado ao repositório | Alto | gitleaks no CI, hooks locais e `.env` fora do git. **Feito na 0.1.0:** job `segredos` com a imagem do gitleaks por hash, `.env` no `.gitignore` e `.env.example` só com variáveis documentadas, sem valor secreto | 0.1.0 |
| C-07 | Repúdio | Número divulgado sem origem, ou medido com dado do treino | Alto | Campos obrigatórios, recusa de treino com cenário de avaliação e resumo no repositório, pela ADR 0009. **Momentos:** 0.1.0, campos obrigatórios e marca de não publicável (`vision/src/argos/platform/experiments/metadata.py`, testes em `vision/tests/platform/experiments/test_metadata.py` e `test_tracker.py`) e manifesto com hash (`vision/src/argos/platform/manifest/`); 0.2.0, resumo público da avaliação; 0.3.0, recusa de treino com cenário de avaliação | 0.1.0, 0.2.0 e 0.3.0 |
| C-08 | Adulteração | Modelo publicado é trocado | Médio | Hash na ficha e no repositório. Conta do Hugging Face com autenticação em duas etapas | Etapa 1 |

### Serviços na máquina local
| Id | STRIDE | Ameaça | Risco | Mitigação | Entra em |
|---|---|---|---|---|---|
| L-01 | Divulgação | Outro aparelho da rede acessa painel, API, visão, banco ou MLflow | Médio | Todos escutam só em `127.0.0.1`. **Feito na 0.1.0 para o MLflow:** `vision/src/argos/platform/experiments/ui.py`, com `--host 127.0.0.1` e sem desligar o middleware de segurança, testado em `vision/tests/platform/experiments/test_ui.py` e `vision/tests/cli/test_experiment_commands.py` | 0.1.0 e etapa 3 |
| L-02 | Falsificação | Um site aberto no navegador do autor envia comandos à API local | Médio | API confere origem e endereço pedidos, sem CORS aberto, e exige JSON | Etapa 3 |
| L-03 | Adulteração | Texto da denúncia injeta código na tela ou no banco | Médio | Validação na entrada, consultas parametrizadas e texto sempre escapado | Etapa 3 |
| L-04 | Negação | Vídeo longo ou muitas buscas esgotam memória ou disco | Baixo | Limites de tamanho, duração, resolução e quantidade de quadros na leitura do vídeo (`vision/adapters/ffmpeg_reader.py`, teste `test_ffmpeg_reader.py`) | 0.2.0 |

### AWS
| Id | STRIDE | Ameaça | Risco | Mitigação | Entra em |
|---|---|---|---|---|---|
| N-01 | Falsificação | Credencial vazada cria recursos na conta | Alto | Nenhuma chave de longa duração: o perfil `argos` assume o papel `argos-operator` por `role_arn`. O `argos cloud` recusa conta diferente da esperada (`vision/src/argos/platform/cloud/service.py`, teste `test_expected_account.py`) e mascara conta e identificadores em toda saída (`redaction.py`, teste `test_redaction.py`). O `.gitignore` cobre estado, variáveis e plano do Terraform, e o gitleaks roda no commit e no CI | 0.2.0 |
| N-02 | Negação | Máquina esquecida gera custo | Médio | Temporizadores na máquina: limite de tempo (padrão de 6 horas) e de ociosidade (padrão de 30 minutos), com desligamento de reserva 5 minutos depois do limite (`infra/user_data.sh.tftpl`). Limite de tempo por teste (`infra/machine/probes.sh`, teste `test_machine_probes.py`). `argos cloud leftovers` lista sobras (`test_leftovers.py`) e `down` recusa apagar trabalho não baixado (`test_fetch_and_down.py`). O alerta de orçamento é só um aviso | 0.2.0 |
| N-03 | Elevação | Programa na máquina usa a permissão dela para mexer na conta | Médio | O papel da máquina só ganha a política mínima do Session Manager e, no bucket da sessão, ler `bundle/` e gravar `results/` e `logs/`. Serviço de metadados só com IMDSv2 e limite de salto 1 (`infra/main.tf`) | 0.2.0 |
| N-04 | Adulteração | Alguém acessa o CARLA pela internet | Médio | Grupo de segurança sem nenhuma regra de entrada, e acesso só pelo Session Manager (`infra/main.tf`). O CARLA fica numa rede interna do Docker, sem porta publicada | 0.2.0 |
| N-05 | Divulgação | Bucket exposto | Médio | Bloqueio de acesso público, criptografia, política que nega tráfego sem TLS e expiração por regra de ciclo de vida (`infra/main.tf`). O `fetch` confere o hash de cada arquivo. Vídeo real nunca vai para a AWS | 0.2.0 |

## O que a etapa 4 traz
A spec da etapa 4 revisa este documento antes do código. Os temas já conhecidos são:
- login por OIDC, perfis de acesso e permissão conferida no servidor em cada operação;
- câmera falsa ou vídeo repetido enviado à ingestão;
- mensagem falsa, repetida ou fora de ordem no Kafka;
- operador que usa a busca para seguir alguém, com justificativa obrigatória e auditoria;
- segredos e rede no Kubernetes.

Na etapa 5, o assistente com IA traz a injeção de instruções pelo texto da denúncia. Ele terá acesso só de leitura e não poderá confirmar nem acionar nada.

## Riscos aceitos
- **O MVP não tem login.** Quem usa a máquina do autor acessa tudo. Por isso, o MVP não deve ser exposto na internet, e o README avisa.
- **O código é aberto e pode ser mal usado.** A licença não impede, conforme a ADR 0003.
- **O borrão pode falhar.** A conferência manual reduz o risco, mas não o elimina.
- **O registro de experimentos não é assinado.** Quem acessa a máquina do autor pode alterá-lo.
- **Modelos de terceiros foram treinados com dados que o projeto não consegue conferir**, conforme a ADR 0007.

## Verificação e revisão
- O documento é revisto em toda spec que mudar a superfície de ataque.
- O checklist do OWASP ASVS entra na etapa 3, com a primeira API e o painel.
- Falha de segurança é relatada em privado, pelo canal do `SECURITY.md`, que entra na 0.1.0.

## Referências
- STRIDE, https://learn.microsoft.com/en-us/azure/security/develop/threat-modeling-tool-threats
- OWASP, modelagem de ameaças, https://owasp.org/www-community/Threat_Modeling
- OWASP ASVS, https://owasp.org/www-project-application-security-verification-standard/
- OWASP, proteção contra CSRF, https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html
- GitHub Actions, uso seguro, https://docs.github.com/en/actions/reference/security/secure-use
- LGPD, Lei 13.709 de 2018, https://www2.camara.leg.br/legin/fed/lei/2018/lei-13709-14-agosto-2018-787077-normaatualizada-pl.html
- LINDDUN, ameaças de privacidade, https://linddun.org/
- Reconhecimento de imagens borradas e pixeladas, https://arxiv.org/abs/1609.00408
