# Argos

Encontra um veículo denunciado nas câmeras de monitoramento próximas pelas características visíveis dele e acompanha o caminho de uma câmera para a outra.

> Estado: só o alicerce (spec 0.1.0). Ainda não há detecção, busca nem rastreamento.

Projeto open source de estudo, sem cliente e sem uso real. Não identifica pessoas. Placas e rostos são cobertos em todo vídeo real publicado, e os vídeos simulados usam placas fictícias.

> **Aviso:** este projeto não deve ser usado para vigilância real. A licença MIT não impede esse uso, então este aviso impede.

## O que existe hoje
- Projeto Python em `vision/`, com os contextos vazios `vision`, `matching` e `evaluation`, o módulo `platform` e a linha de comando `argos`.
- Configuração validada na subida e logs estruturados em JSON na saída de erro.
- Registro de experimentos no MLflow, com uma execução de exemplo (`argos experiment smoke`) e a tela do MLflow só na máquina local.
- Manifesto dos arquivos de dados com hash, origem e licença (`argos data add`, `argos data verify`), descrito pelo [contrato](docs/contratos/data-manifest.schema.json).
- Teste de arquitetura com import-linter e um CI com lint, tipos, testes, verificação de licenças, busca de segredos, busca de vulnerabilidades e CodeQL.

## Requisitos
- [uv](https://docs.astral.sh/uv/) e git. O uv instala a versão fixada do Python.
- Opcional: `nvidia-smi`, para registrar a GPU da execução. Sem ele, o valor gravado é `none`.

## Instalar
```
cd vision
uv sync --locked
```

## Rodar
Dentro de `vision/`:
```
uv run argos experiment smoke --seed 7
uv run argos experiment ui
uv run argos data add data/<arquivo> --origin "<de onde veio>" --license "<licença>"
uv run argos data verify
```
O `experiment ui` abre a tela do MLflow só em `127.0.0.1`. Os arquivos e registros ficam na pasta de dados, que o git ignora.

## Configuração
Opcional. Copie o [.env.example](.env.example) para `.env` na raiz do repositório, ou defina as variáveis no ambiente. Valor inválido ou variável `ARGOS_` desconhecida encerra o comando com o nome da variável.

| Variável | Padrão | Regra |
|---|---|---|
| `ARGOS_DATA_DIR` | `data` | Pasta existente ou que possa ser criada. Caminho relativo parte da raiz do repositório |
| `ARGOS_LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING` ou `ERROR` |

## Verificar
Dentro de `vision/`:
```
uv run ruff format --check .
uv run ruff check .
uv run pyright
uv run pytest --cov
uv run python tools/check_licenses.py
```

## Documentação
A documentação está em português, em [docs/](docs/): visão do produto, decisões de arquitetura, specs, contratos e modelo de ameaças.

## Contribuir e segurança
Veja o [CONTRIBUTING.md](CONTRIBUTING.md), o [código de conduta](CODE_OF_CONDUCT.md) e o [SECURITY.md](SECURITY.md).

## Licença
[MIT](LICENSE), em nome de Gustavo Queiroz Mateus.

[English version](README.md)
