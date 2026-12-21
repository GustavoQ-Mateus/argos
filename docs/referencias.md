# Referências públicas

Origem de cada tecnologia, técnica, algoritmo, modelo, dataset e mídia de terceiros usada no projeto, conforme a seção 17 do `AGENTS.md`. Uma linha entra junto com a spec ou a ADR que passa a usar o item, nunca depois.

| Item | Onde é usado | Referência pública | Licença | Consultado em |
|---|---|---|---|---|
| CARLA 1.0, simulador de direção | `docs/produto/visao.md` e `docs/adr/0008-carla-e-aws.md`, ambiente simulado e gabarito | https://github.com/carla-simulator/carla e https://carla-ue5.readthedocs.io/en/latest/ | Código MIT, conteúdo CC-BY, Unreal Engine com termos próprios | 2026-12-16 |
| Modelo C4, diagramas de arquitetura | `docs/arquitetura/c4.md` | https://c4model.com/ | CC-BY 4.0 | 2026-12-16 |
| RF-DETR | `docs/arquitetura/requisitos-nao-funcionais.md` e `docs/adr/0004-detector-e-rastreador.md`, detector, e `docs/adr/0014-caracteristicas-localizadas-no-video.md`, detector de peças a partir da 0.3.0 | https://github.com/roboflow/rf-detr e https://rfdetr.roboflow.com/latest/learn/benchmarks/ | Apache-2.0 nos tamanhos Nano, Small, Medium e Large | 2026-12-16 |
| Preço da instância g6.2xlarge | `docs/arquitetura/requisitos-nao-funcionais.md` e `docs/adr/0008-carla-e-aws.md`, estimativa de custo | https://instances.vantage.sh/aws/ec2/g6.2xlarge | Só consulta | 2026-12-16 |
| Arquitetura hexagonal | `docs/adr/0001-estilo-de-arquitetura.md` | https://alistair.cockburn.us/hexagonal-architecture/ | Só consulta | 2026-12-16 |
| Monólito primeiro | `docs/adr/0001-estilo-de-arquitetura.md` | https://martinfowler.com/bliki/MonolithFirst.html | Só consulta | 2026-12-16 |
| Contexto delimitado | `docs/adr/0001-estilo-de-arquitetura.md` | https://martinfowler.com/bliki/BoundedContext.html | Só consulta | 2026-12-16 |
| Python 3.13 | `docs/adr/0002-linguagens.md` | https://devguide.python.org/versions/ | PSF License | 2026-12-17 |
| PyTorch | `docs/adr/0002-linguagens.md` e grupo `gpu` de `vision/pyproject.toml`, base dos modelos. `torch` 2.16.0, spec 0.2.0 | https://pypi.org/project/torch/ e https://docs.astral.sh/uv/guides/integration/pytorch/ | BSD-3-Clause no código próprio, com partes em Apache-2.0, MIT e outras permissivas | 2026-12-20 |
| `fast-plate-ocr`, leitura de placa | `docs/adr/0002-linguagens.md` | https://pypi.org/project/fast-plate-ocr/ | MIT | 2026-12-17 |
| .NET 10 e ASP.NET Core | `docs/adr/0002-linguagens.md`, núcleo | https://dotnet.microsoft.com/en-us/platform/support/policy/dotnet-core | MIT | 2026-12-17 |
| TypeScript e React | `docs/adr/0002-linguagens.md`, painel | https://react.dev/learn/typescript | TypeScript Apache-2.0, React MIT | 2026-12-17 |
| Go | `docs/adr/0002-linguagens.md`, ingestão | https://go.dev/doc/effective_go#concurrency | BSD-3-Clause | 2026-12-17 |
| Licença MIT | `docs/adr/0003-licenca.md`, licença do projeto | https://opensource.org/license/mit | Só consulta | 2026-12-17 |
| Definição de código aberto da OSI | `docs/adr/0003-licenca.md` | https://opensource.org/osd | Só consulta | 2026-12-17 |
| CC-BY 4.0 | `docs/adr/0003-licenca.md`, mídia gerada no CARLA | https://creativecommons.org/licenses/by/4.0/ | Só consulta | 2026-12-17 |
| `trackers` | `docs/adr/0004-detector-e-rastreador.md`, biblioteca de rastreamento | https://github.com/roboflow/trackers | Apache-2.0 | 2026-12-17 |
| OC-SORT | `docs/adr/0004-detector-e-rastreador.md`, rastreador | https://arxiv.org/abs/2203.14360 e https://github.com/noahcao/OC_SORT | MIT no código dos autores | 2026-12-17 |
| ByteTrack | `docs/adr/0004-detector-e-rastreador.md`, comparação | https://arxiv.org/abs/2110.06864 e https://github.com/FoundationVision/ByteTrack | MIT no código dos autores | 2026-12-17 |
| HOTA, métrica de rastreamento | `docs/adr/0004-detector-e-rastreador.md` | https://arxiv.org/abs/2009.07736 | Só consulta | 2026-12-17 |
| D-FINE | `docs/adr/0004-detector-e-rastreador.md`, substituto do detector | https://github.com/Peterande/D-FINE | Apache-2.0 | 2026-12-17 |
| SigLIP 2 Base, entrada de 256 pixels | `docs/adr/0005-busca-por-texto-e-vetorial.md`, busca por texto e observação de características | https://arxiv.org/abs/2502.14786 e https://huggingface.co/google/siglip2-base-patch16-256 | Apache-2.0 | 2026-12-17 |
| Estudo sobre atributos e relações em modelos de visão e linguagem | `docs/adr/0005-busca-por-texto-e-vetorial.md` | https://arxiv.org/abs/2210.01936 | Só consulta | 2026-12-17 |
| SQLite | `docs/adr/0005-busca-por-texto-e-vetorial.md`, índice de passagens | https://www.sqlite.org/ | Domínio público | 2026-12-17 |
| NumPy | `docs/adr/0005-busca-por-texto-e-vetorial.md`, comparação de vetores | https://numpy.org/ | BSD-3-Clause | 2026-12-17 |
| Qdrant | `docs/adr/0005-busca-por-texto-e-vetorial.md`, candidato da etapa 4 | https://github.com/qdrant/qdrant | Apache-2.0 | 2026-12-17 |
| pgvector | `docs/adr/0005-busca-por-texto-e-vetorial.md`, comparação da etapa 4 | https://github.com/pgvector/pgvector | PostgreSQL License | 2026-12-17 |
| Protocol Buffers | `docs/adr/0006-contrato-da-visao.md`, contrato da visão | https://protobuf.dev/ | BSD-3-Clause | 2026-12-17 |
| Buf | `docs/adr/0006-contrato-da-visao.md`, verificação do contrato no CI | https://github.com/bufbuild/buf | Apache-2.0 | 2026-12-17 |
| gRPC | `docs/adr/0006-contrato-da-visao.md`, visão como serviço na etapa 3 | https://github.com/grpc/grpc | Apache-2.0 | 2026-12-17 |
| OpenAPI | `docs/adr/0006-contrato-da-visao.md`, API do núcleo na etapa 3 | https://github.com/OAI/OpenAPI-Specification | Apache-2.0 | 2026-12-17 |
| ONNX e ONNX Runtime | `docs/adr/0006-contrato-da-visao.md`, execução dos modelos a partir da etapa 1 | https://github.com/onnx/onnx e https://github.com/microsoft/onnxruntime | ONNX Apache-2.0, ONNX Runtime MIT | 2026-12-17 |
| `safetensors` | `docs/adr/0006-contrato-da-visao.md`, formato dos pesos | https://github.com/huggingface/safetensors | Apache-2.0 | 2026-12-17 |
| Contrato do Unreal Engine, atualizações 22 e 23 | `docs/adr/0007-dados-e-pesos.md`, uso e publicação das imagens do CARLA | https://www.unrealengine.com/en-US/eula/unreal e https://www.unrealengine.com/en-US/eula-change-log/unreal | Termos próprios da Epic. A 22 foi lida pelo autor, e a 23 só pelo registro de mudanças | 2026-12-17 |
| VeRi-776 | `docs/adr/0007-dados-e-pesos.md`, avaliação opcional na etapa 2 | https://vehiclereid.github.io/VeRi/ | Uso não comercial, a pedido | 2026-12-17 |
| CARLA ReID, da Sekilab | `docs/adr/0007-dados-e-pesos.md`, treino opcional na etapa 2 | https://github.com/sekilab/VehicleReIdentificationDataset | Repositório Apache-2.0, imagens sem licença própria declarada | 2026-12-17 |
| Fichas de modelo | `docs/adr/0007-dados-e-pesos.md`, formato da publicação | https://arxiv.org/abs/1810.03993 | Só consulta | 2026-12-17 |
| Amazon EC2, S3, Budgets e Session Manager | `docs/adr/0008-carla-e-aws.md`, geração de vídeo e treino | https://docs.aws.amazon.com/ | Serviço pago, termos da AWS | 2026-12-17 |
| Terraform e provedor da AWS | `docs/adr/0008-carla-e-aws.md` e `infra/`, infraestrutura. Terraform 1.17.3 e provedor 6.75.0 | https://github.com/hashicorp/terraform e https://github.com/hashicorp/terraform-provider-aws | Terraform BUSL-1.1, provedor MPL-2.0 | 2026-12-17 |
| MLflow | `docs/adr/0009-experimentos-e-metadados.md`, registro de experimentos | https://github.com/mlflow/mlflow | Apache-2.0 | 2026-12-17 |
| DVC | `docs/adr/0009-experimentos-e-metadados.md`, versão dos dados a partir da etapa 1 | https://github.com/iterative/dvc | Apache-2.0 | 2026-12-17 |
| SHA-256, FIPS 180-4 | `docs/adr/0009-experimentos-e-metadados.md`, hash do manifesto | https://csrc.nist.gov/pubs/fips/180-4/upd1/final | Só consulta | 2026-12-17 |
| PostgreSQL | `docs/adr/0010-banco-do-nucleo.md`, banco do núcleo na etapa 3 | https://www.postgresql.org/ | PostgreSQL License | 2026-12-17 |
| PostGIS | `docs/adr/0010-banco-do-nucleo.md`, ruas do OpenStreetMap depois do MVP | https://postgis.net/ | GPL-2.0 ou posterior, usado como extensão do servidor | 2026-12-17 |
| Entity Framework Core e Npgsql | `docs/adr/0010-banco-do-nucleo.md`, acesso ao banco | https://github.com/dotnet/efcore e https://github.com/npgsql/efcore.pg | EF Core MIT, Npgsql PostgreSQL License | 2026-12-17 |
| Testcontainers para .NET | `docs/adr/0010-banco-do-nucleo.md`, testes de integração | https://github.com/testcontainers/testcontainers-dotnet | MIT | 2026-12-17 |
| STRIDE e modelagem de ameaças da OWASP | `docs/seguranca/modelo-de-ameacas.md` | https://learn.microsoft.com/en-us/azure/security/develop/threat-modeling-tool-threats e https://owasp.org/www-community/Threat_Modeling | Só consulta | 2026-12-17 |
| OWASP ASVS | `docs/seguranca/modelo-de-ameacas.md`, checklist da etapa 3 | https://owasp.org/www-project-application-security-verification-standard/ | CC-BY-SA, só consulta | 2026-12-17 |
| LGPD, Lei 13.709 de 2018 | `docs/seguranca/modelo-de-ameacas.md`, `docs/adr/0011-placa-visivel-e-borrao.md` e `docs/adr/0012-video-original-sem-marcacao.md`, privacidade | https://www2.camara.leg.br/legin/fed/lei/2018/lei-13709-14-agosto-2018-787077-normaatualizada-pl.html | Texto público | 2026-12-17 |
| LINDDUN | `docs/seguranca/modelo-de-ameacas.md`, ameaças de privacidade | https://linddun.org/ | Só consulta | 2026-12-17 |
| Reconhecimento de imagens borradas e pixeladas | `docs/seguranca/modelo-de-ameacas.md`, regra do borrão | https://arxiv.org/abs/1609.00408 | Só consulta | 2026-12-17 |
| uv | `vision/`, ambiente, lockfile e versão do Python, spec 0.1.0 | https://docs.astral.sh/uv/ | MIT ou Apache-2.0 | 2026-12-18 |
| Pydantic | `vision/src/argos/platform/manifest/`, validação do manifesto, spec 0.1.0 | https://docs.pydantic.dev/ | MIT | 2026-12-18 |
| pydantic-settings | `vision/src/argos/platform/config.py`, configuração validada, spec 0.1.0 | https://docs.pydantic.dev/latest/concepts/pydantic_settings/ | MIT | 2026-12-18 |
| structlog | `vision/src/argos/platform/logs.py`, logs em JSON, spec 0.1.0 | https://www.structlog.org/ | MIT ou Apache-2.0 | 2026-12-18 |
| Typer | `vision/src/argos/cli/`, linha de comando, spec 0.1.0 | https://typer.tiangolo.com/ | MIT | 2026-12-18 |
| Ruff | `vision/pyproject.toml`, formatação e lint, spec 0.1.0 | https://docs.astral.sh/ruff/ | MIT | 2026-12-18 |
| Pyright | `vision/pyproject.toml`, tipos em modo strict, spec 0.1.0 | https://microsoft.github.io/pyright/ | MIT | 2026-12-18 |
| pytest e pytest-cov | `vision/tests/`, testes e cobertura, spec 0.1.0 | https://docs.pytest.org/ e https://pytest-cov.readthedocs.io/ | MIT | 2026-12-18 |
| import-linter | `vision/.importlinter`, teste de arquitetura, spec 0.1.0 | https://import-linter.readthedocs.io/ | BSD-2-Clause | 2026-12-18 |
| jsonschema | `vision/tests/platform/manifest/`, confere o manifesto contra o contrato, spec 0.1.0 | https://python-jsonschema.readthedocs.io/ | MIT | 2026-12-18 |
| pip-licenses | `vision/tools/check_licenses.py`, licenças das dependências no CI, spec 0.1.0 | https://github.com/raimon49/pip-licenses | MIT | 2026-12-18 |
| JSON Schema 2020-12 | `docs/contratos/data-manifest.schema.json`, contrato do manifesto | https://json-schema.org/draft/2020-12 | Só consulta | 2026-12-18 |
| GitHub Actions: checkout, setup-uv e CodeQL | `.github/workflows/`, CI da spec 0.1.0 | https://github.com/actions/checkout, https://github.com/astral-sh/setup-uv e https://github.com/github/codeql-action | MIT | 2026-12-18 |
| gitleaks | `.github/workflows/seguranca.yml`, busca de segredos | https://github.com/gitleaks/gitleaks | MIT | 2026-12-18 |
| Trivy | `.github/workflows/seguranca.yml`, busca de vulnerabilidades | https://github.com/aquasecurity/trivy-action | Apache-2.0 | 2026-12-18 |
| Contributor Covenant 3.0 | `CODE_OF_CONDUCT.md` | https://www.contributor-covenant.org/version/3/0/ | CC BY-SA 4.0 | 2026-12-18 |
| HTTP Live Streaming, RFC 8216 | `docs/adr/0012-video-original-sem-marcacao.md`, vídeo só original na demonstração da 2.5.0 | https://www.rfc-editor.org/rfc/rfc8216 | Só consulta | 2026-12-18 |
| Playing for Data: Ground Truth from Computer Games, Richter, Vineet, Roth e Koltun, ECCV 2016 | `docs/roadmap.md`, base para treinar com dados de simulador a partir da 0.3.0. Usou imagens do GTA V, e o Argos usa o CARLA pela licença aberta | https://arxiv.org/abs/1608.02192 e https://download.visinf.tu-darmstadt.de/data/from_games/ | Só consulta. Os dados são só para pesquisa e ensino e não são usados no Argos, pela ADR 0003 | 2026-12-18 |
| Driving in the Matrix: Can Virtual Worlds Replace Human-Generated Annotations for Real World Tasks?, Johnson-Roberson e outros, ICRA 2017 | `docs/roadmap.md`, base para treinar com dados de simulador a partir da 0.3.0. Usou imagens do GTA V, e o Argos usa o CARLA pela licença aberta | https://arxiv.org/abs/1610.01983 | Só consulta. As imagens do GTA V só permitem uso não comercial e não são usadas no Argos, pela ADR 0003 | 2026-12-18 |
| Imagem `carlasim/carla:1.0` | `infra/machine/pins.env`, simulador na máquina, spec 0.2.0. Hash `sha256:39681ed1eff895b6a813587285c51b687d7739ef8eeabcf51e38771d7b5b0263` | https://hub.docker.com/r/carlasim/carla/tags e https://carla-ue5.readthedocs.io/en/latest/build_docker/ | Código MIT, conteúdo CC-BY, Unreal Engine com termos próprios | 2026-12-19 |
| Cliente Python `carla` 1.0 e a API dele | `vision/src/argos/evaluation/adapters/`, testes do simulador, spec 0.2.0 | https://pypi.org/project/carla/ e https://carla-ue5.readthedocs.io/en/latest/python_api/ | MIT | 2026-12-19 |
| Imagem do uv no GitHub Container Registry | `infra/machine/pins.env`, contêiner que roda os testes, spec 0.2.0 | https://github.com/astral-sh/uv/pkgs/container/uv | Apache-2.0, conforme a página do pacote | 2026-12-19 |
| AWS Deep Learning Base AMI (Ubuntu 22.04) e o parâmetro público do SSM | `infra/variables.tf`, imagem da máquina, spec 0.2.0 | https://docs.aws.amazon.com/dlami/latest/devguide/aws-deep-learning-x86-base-gpu-ami-ubuntu-22-04.html e https://docs.aws.amazon.com/dlami/latest/devguide/find-dlami-id.html | Termos da AWS | 2026-12-19 |
| Política mínima do Session Manager no perfil de instância | `infra/base/access.tf`, política `argos-session-manager`, spec 0.2.0 | https://docs.aws.amazon.com/systems-manager/latest/userguide/getting-started-create-iam-instance-profile.html | Só consulta | 2026-12-19 |
| Políticas gerenciadas do Systems Manager e limite de permissões do IAM | Alternativas descartadas no desenho do papel `argos-operator`, spec 0.2.0 | https://docs.aws.amazon.com/aws-managed-policy/latest/reference/AmazonSSMManagedInstanceCore.html, https://docs.aws.amazon.com/aws-managed-policy/latest/reference/AmazonSSMManagedEC2InstanceDefaultPolicy.html e https://docs.aws.amazon.com/IAM/latest/UserGuide/access_policies_boundaries.html | Só consulta | 2026-12-19 |
| Plugin do Session Manager | `docs/operacao/carla-na-aws.md`, acesso à máquina | https://docs.aws.amazon.com/systems-manager/latest/userguide/install-plugin-windows.html | Só consulta | 2026-12-19 |
| AWS CLI, `aws login` e `credential_process` | `vision/src/argos/platform/cloud/`, máquina e runbook, spec 0.2.0 | https://raw.githubusercontent.com/aws/aws-cli/v2/LICENSE.txt, https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sign-in.html e https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sourcing-external.html | Apache-2.0 | 2026-12-19 |
| Trava de estado do backend S3 do Terraform | `infra/` e `vision/src/argos/platform/cloud/service.py` | https://developer.hashicorp.com/terraform/language/backend/s3 | Só consulta | 2026-12-19 |
| Recurso de orçamento do provedor da AWS | `infra/base/main.tf`, alerta sem descontar créditos | https://github.com/hashicorp/terraform-provider-aws/blob/main/website/docs/r/budgets_budget.html.markdown | Só consulta | 2026-12-19 |
| Preços da AWS em `us-east-1`: máquina, disco gp3 e endereço IPv4 público | `vision/src/argos/platform/cloud/pricing.py`, comando `estimate` | https://aws.amazon.com/ec2/pricing/on-demand/, https://b0.p.awsstatic.com/pricing/2.0/meteredUnitMaps/ec2/USD/current/ebs.json, https://aws.amazon.com/ebs/pricing/ e https://aws.amazon.com/vpc/pricing/ | Só consulta | 2026-12-19 |
| AWS Cost Anomaly Detection | `docs/operacao/carla-na-aws.md`, proteção da conta criada no console | https://docs.aws.amazon.com/cost-management/latest/userguide/getting-started-ad.html | Só consulta | 2026-12-20 |
| torchvision | Grupo `gpu` de `vision/pyproject.toml`, leitura de imagem do processador do SigLIP 2, spec 0.2.0. Versão 0.29.1 | https://pypi.org/project/torchvision/ | BSD-3-Clause | 2026-12-20 |
| transformers, uso do SigLIP 2 | Grupo `gpu`, classificação dos recortes do teste T-02. Versão 5.27.1, pesos na revisão `3f9f96cb90da5dbc758b01813f2f6f1aee24c1ab` | https://github.com/huggingface/transformers, https://huggingface.co/docs/transformers/main/en/model_doc/siglip2 e https://pypi.org/project/transformers/ | Apache-2.0 | 2026-12-20 |
| Bibliotecas CUDA da NVIDIA | Instaladas pelo `torch` no grupo `gpu`, só na máquina do autor, spec 0.2.0 | https://developer.nvidia.com/cuda-toolkit e https://docs.nvidia.com/cuda/eula/index.html | Proprietária da NVIDIA, aceita pela ADR 0013 só como execução opcional no grupo `gpu`, sem redistribuição | 2026-12-20 |
| FFmpeg, variante LGPL, compilação do projeto FFmpeg-Builds | `infra/machine/pins.env`, gravação do vídeo do teste T-01, como programa à parte e só na máquina da AWS. Versão n8.1.3 | https://github.com/FFmpeg-Builds/FFmpeg-Builds e https://ffmpeg.org/legal.html | LGPL-3.0 nesta compilação | 2026-12-20 |
| libvpx e VP9 | Codificador do vídeo do teste T-01, dentro do FFmpeg | https://chromium.googlesource.com/webm/libvpx e https://www.webmproject.org/vp9/ | BSD-3-Clause | 2026-12-20 |
| Tabela de codecs do NVENC | Escolha do codec do T-01: a GPU L4 codifica H.264, HEVC e AV1, mas não VP9 | https://developer.nvidia.com/video-encode-and-decode-gpu-support-matrix-new | Só consulta | 2026-12-20 |
| AWS Price List e Cost Explorer | Preço estimado e gasto real das sessões, spec 0.2.0 | https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/price-changes.html e https://docs.aws.amazon.com/cost-management/latest/userguide/ce-what-is.html | Só consulta | 2026-12-20 |
| OSV, base de vulnerabilidades | Conferência das dependências novas antes do PR | https://osv.dev/ e https://google.github.io/osv.dev/post-v1-query/ | Só consulta | 2026-12-20 |
| Protocol Buffers, biblioteca do Python e mapeamento em JSON | `docs/contratos/vision/v1/`, `vision/src/argos/contract/`, spec 0.2.0. Versão 7.37.0 | https://pypi.org/project/protobuf/, https://protobuf.dev/programming-guides/proto3/ e https://protobuf.dev/programming-guides/json/ | BSD-3-Clause | 2026-12-21 |
| grpcio-tools, compilador `protoc` em pacote Python | `vision/tools/generate_contract.py`, grupo `dev`, spec 0.2.0. Versão 1.86.1 | https://pypi.org/project/grpcio-tools/ e https://grpc.io/docs/languages/python/basics/ | Apache-2.0 | 2026-12-21 |
| Buf, estilo, formato e compatibilidade do contrato | `buf.yaml` e `.github/workflows/ci-python.yml`, como programa à parte, fixado pelo hash, spec 0.2.0. Versão 1.76.0 | https://github.com/bufbuild/buf, https://buf.build/docs/lint/rules/ e https://buf.build/docs/breaking/ | Apache-2.0 | 2026-12-21 |
| `supervision` | Grupo `gpu`, exigida pelo `rfdetr` e pelo `trackers`, spec 0.2.0. Versão 0.29.1, abaixo da 0.30.0, que passa a trazer o `av` | https://pypi.org/project/supervision/0.29.1/ e https://github.com/roboflow/supervision | MIT | 2026-12-21 |
| `opencv-python` | Grupo `gpu`, exigida pelo `trackers`, spec 0.2.0. Versão 5.1.0.95. O Argos não lê vídeo por ela. Dentro do pacote há o FFmpeg em LGPL 2.1 ou mais novo, nas versões para Windows e Linux, e o Qt5 em LGPL 3 na de Linux. A conferência abriu as rodas baixadas do PyPI, sem instalar, listou as bibliotecas e procurou nelas a linha de configuração do FFmpeg e os nomes `libx264`, `libx265` e `libxvid`, sem nenhum resultado para os três | https://pypi.org/project/opencv-python/5.1.0.95/ e https://github.com/opencv/opencv-python#licensing | Apache-2.0 no pacote, com componentes LGPL e outras licenças em `LICENSE-3RD-PARTY.txt` | 2026-12-21 |
