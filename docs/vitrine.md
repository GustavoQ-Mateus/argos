# Vitrine, Argos

Ficha de divulgação. Atualizada ao fechar cada spec, é a base dos posts no LinkedIn e das frases de currículo. Só fatos que existem no código, com o arquivo que comprova quando for afirmação técnica.

## Estado atual
- **Em uma frase:** projeto de estudo, ainda só com o alicerce, que vai encontrar um veículo denunciado nas câmeras próximas e seguir o caminho dele de câmera em câmera.
- **Última spec entregue:** 0.1.0, Alicerce, com entrega no merge do PR.
- **Spec em andamento:** 0.2.0, Primeiro veículo encontrado, aprovada e ainda sem código.
- **Situação do projeto:** ativo.

## O que mudou na última spec
O repositório ganhou a base sobre a qual o resto será construído, sem nenhuma funcionalidade de busca ainda. Cada execução de um experimento agora fica registrada com o código, os dados e o computador que a produziram, e uma execução com código não commitado é marcada como não publicável. Os arquivos de dados têm um manifesto com hash, origem e licença. Testes e uma verificação automática no GitHub conferem as regras de arquitetura, as licenças aceitas e a segurança do CI.

## O que dá para mostrar agora
| Mídia | Arquivo | O que mostra |
|---|---|---|
| Nenhuma ainda | | A spec é interna e não tem tela nem vídeo |

## Números medidos
| Medida | Valor | Onde foi medido |
|---|---|---|
| Nenhum ainda | | Ainda não há detecção, busca nem avaliação |

## Stack atual
- **Linguagem e ambiente:** Python 3.13 e uv 0.13, com lockfile e versões exatas.
- **Aplicação:** Pydantic 2.14, pydantic-settings 2.16, structlog 26.1 e Typer 0.29.
- **Experimentos:** MLflow 3.18, com banco SQLite local.
- **Qualidade:** Ruff 0.17, Pyright 1.1 em modo strict, pytest 9.2, pytest-cov 7.1, import-linter 2.18, jsonschema 4.26 e pip-licenses 6.0.
- **CI e segurança:** GitHub Actions com ações fixadas por SHA, CodeQL para Python e para as Actions, gitleaks e Trivy.

**Removido ou substituído:** nada até agora.

## Partes mais difíceis
- **Registro que se recusa a começar incompleto.** O registro monta todos os campos obrigatórios antes de tocar no MLflow. Sem um deles, a execução não começa e nada é gravado. A duração é a exceção, porque só existe no fim: o próprio registro a mede e a grava também quando a execução falha.
- **Logs em JSON de ponta a ponta.** O MLflow instala o próprio formato de log em texto. A linha de comando desliga isso no processo e leva os logs da biblioteca para o mesmo formato JSON, e um teste lê cada linha da saída de erro de uma execução real.
- **Um hash do manifesto que não muda à toa.** O hash vem de uma forma canônica do conteúdo, com arquivos ordenados e chaves ordenadas. Ordem dos campos e quebra de linha do Windows ou do Linux não alteram o resultado.
- **Regras de arquitetura que falham de verdade.** Cada regra tem um teste que cria um pacote temporário com o import proibido e confere que a verificação quebra.

## Para o currículo e o LinkedIn
- **Competências do LinkedIn,** com os nomes como existem lá, a mais forte primeiro: Python, GitHub Actions, Integração contínua, Testes automatizados, Arquitetura de software, MLflow, Segurança de aplicações
- **Frases de currículo,** verbo de ação mais tecnologia mais resultado comprovado:
  1. Estruturei um projeto Python 3.13 com uv, Ruff, Pyright em modo strict e pytest, com ambiente reproduzível por um comando.
  2. Implementei um teste de arquitetura com import-linter que quebra o CI quando uma regra de dependência entre módulos é violada.
  3. Construí um CI no GitHub Actions com ações fixadas por SHA, CodeQL, gitleaks, Trivy e verificação das licenças das dependências.

## Divulgação
| Spec | Classificação | Post | Data | Link |
|---|---|---|---|---|
| 0.1.0 | Interno | Não vira post | | |
