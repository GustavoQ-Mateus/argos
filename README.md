# Argos

Finds a reported vehicle across nearby surveillance cameras by its visible features and follows its path from one camera to the next.

> Status: foundation only (spec 0.1.0). There is no detection, search or tracking yet.

Open source study project, with no client and no real-world use. It does not identify people. Plates and faces are covered in every real video that is published, and simulated videos use fictitious plates.

> **Warning:** this project must not be used for real surveillance. The MIT license does not prevent that use, so this notice does.

## What exists today
- Python project in `vision/`, with the empty contexts `vision`, `matching` and `evaluation`, the `platform` module and the `argos` command line.
- Configuration validated at startup, and structured JSON logs on standard error.
- Experiment registry on MLflow, with an example run (`argos experiment smoke`) and a local-only MLflow screen.
- Manifest of data files with hash, origin and license (`argos data add`, `argos data verify`), described by [the contract](docs/contratos/data-manifest.schema.json).
- Architecture test with import-linter, and a CI with lint, types, tests, license check, secret scan, vulnerability scan and CodeQL.

## Requirements
- [uv](https://docs.astral.sh/uv/) and git. uv installs the pinned Python version.
- Optional: `nvidia-smi`, to record the GPU of a run. Without it the value `none` is recorded.

## Install
```
cd vision
uv sync --locked
```

## Run
From `vision/`:
```
uv run argos experiment smoke --seed 7
uv run argos experiment ui
uv run argos data add data/<file> --origin "<where it came from>" --license "<license>"
uv run argos data verify
```
`experiment ui` opens the MLflow screen on `127.0.0.1` only. Files and records live under the data folder, which git ignores.

## Configuration
Optional. Copy [.env.example](.env.example) to `.env` at the repository root, or set the variables in the environment. An invalid value or an unknown `ARGOS_` variable stops the command with the variable name.

| Variable | Default | Rule |
|---|---|---|
| `ARGOS_DATA_DIR` | `data` | Existing folder, or one that can be created. A relative path starts at the repository root |
| `ARGOS_LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING` or `ERROR` |

## Verify
From `vision/`:
```
uv run ruff format --check .
uv run ruff check .
uv run pyright
uv run pytest --cov
uv run python tools/check_licenses.py
```

## Documentation
The documentation is in Portuguese, in [docs/](docs/): product vision, architecture decisions, specs, contracts and the threat model.

## Contributing and security
See [CONTRIBUTING.md](CONTRIBUTING.md), the [code of conduct](CODE_OF_CONDUCT.md) and [SECURITY.md](SECURITY.md).

## License
[MIT](LICENSE), in the name of Gustavo Queiroz Mateus.

[Versão em português](README.pt-BR.md)
