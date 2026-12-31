[Português](README.md) | **English**

# Argos

Finds a reported vehicle across nearby surveillance cameras by its visible features and follows its path from one camera to the next.

> Status: spec 0.2.0, first vehicle found, in simulation only. It finds a vehicle in a simulated video from a sentence such as "gray SUV with roof cargo". Five of the goals of the spec were missed, and the full search did not beat the simple search by text alone. See [Results](#results).

Open source study project, with no client and no real-world use. It does not identify people. Plates and faces are covered in every real video that is published, and simulated videos use fictitious plates.

> **Warning:** this project must not be used for real surveillance. It was not built for it.

## What exists today
- `argos process` reads a video through FFmpeg, detects vehicles with RF-DETR, follows them with a tracker, groups each vehicle's frames into a passage, observes body style, color and roof cargo from up to 5 crops per passage with SigLIP 2, and saves a SQLite index.
- `argos search "<text>"` takes a sentence in Portuguese or English and lists candidates. For each feature (type, body style, color and roof cargo) it says matched, diverged or not observed, with the confidence and the reason. Part of the text that is not recognized is shown apart. Plate and damage searches answer not observed, with the reason "not supported yet".
- `argos play` opens a local window (`tkinter`) that looks like a monitoring screen. It plays the original video and draws a box and a label with type and color on every vehicle. When the reported vehicle shows up, a side column shows the alert, its photo cropped from the video, the text of the report, the confidence and the comparisons of body style, color and roof cargo. A timeline below shows how many vehicles are in view. Everything comes from the JSON that the search wrote, and no Argos command records the marks into a video. At the end of the video it shows a credits screen.
- `argos evaluate` runs the 20 evaluation scenarios, searches in both languages, compares with the ground truth and with two simple references, and publishes a summary in [vision/evaluation-results/](vision/evaluation-results/).
- A scenario generator for the CARLA simulator, and `argos cloud` to rent a GPU machine on AWS, fetch the result and take everything down. See the [runbook](docs/operacao/carla-na-aws.md).
- The contract of the vision output, in [Protocol Buffers](docs/contratos/vision/v1/vision.proto), checked by Buf in the CI.
- From the foundation (spec 0.1.0): configuration validated at startup, structured JSON logs, experiment registry on MLflow, a manifest of data files with hash, origin and license, an architecture test with import-linter, and a CI with lint, types, tests, license check, secret scan, vulnerability scan and CodeQL.

## Demonstration
![The player finds the gray SUV with roof cargo in the simulated video and shows the alert](docs/midia/player-0.2.0-en.gif)

A stretch of a screen recording of `argos play`, at normal speed. The whole recording, with the credits, is in [docs/midia/player-0.2.0-en.mp4](docs/midia/player-0.2.0-en.mp4). Video generated in the CARLA simulator, content under CC-BY, on Unreal® Engine. See the [Notices](#notices).

The search was "gray SUV with roof cargo", with the same models and limits as the evaluation. The right vehicle came first in English and in Portuguese, with 49% confidence: body style matched (SUV, 96%), color matched (gray, 53%) and **roof cargo was not confirmed**, even though the suitcase is there. The result is shown as it came out, and nothing was adjusted after the first search. This scenario was made for demonstration and is outside every number below.

## Results
Measured once, on 20 simulated scenarios that were fixed before the first measurement, with 280 vehicles counted (the spec counts vehicles at least 64 pixels wide and half visible), 281 passages with an identity and 6 without. It is a small sample: one scenario is 5 points. Read the numbers as a guide, not as a guarantee. The summary that backs every number is [vision/evaluation-results/evaluation-36d759294c14.json](vision/evaluation-results/evaluation-36d759294c14.json). It was produced at commit `36d7592`, in the history of [PR #6](https://github.com/GustavoQ-Mateus/argos/pull/6), with RF-DETR Small, the ByteTrack tracker and SigLIP 2 Base, on an RTX 4060 laptop GPU.

| Measure | Goal | Measured | Met |
|---|---|---|---|
| Search, right vehicle first, English | 16 of 20 scenarios | 16 of 20 | yes |
| Search, right vehicle first, Portuguese | 16 of 20 scenarios | 15 of 20 | **no** |
| Search, right vehicle in the top five, each language | 19 of 20 scenarios | 20 of 20, in both | yes |
| Vehicle detection, AP50 | 0.90 | 0.976 | yes |
| Tracking, HOTA | 0.70 | 0.852 | yes |
| Passages split or mixed | at most 10% | 6.0% (17 of 281), corrected value | yes |
| Body style, when observed | 85% | 81.2% (223 observed of 230) | **no** |
| Color, when observed | 85% | 62.8% (183 observed of 241) | **no** |
| Roof cargo, when observed, average of with and without cargo | 85% | 72.9% (252 observed of 281) | **no** |
| Not observed, type | at most 20% | 0.0% | yes |
| Not observed, body style | at most 20% | 3.0% | yes |
| Not observed, color | at most 20% | 24.1% | **no** |
| Not observed, roof cargo | at most 20% | 10.3% | yes |
| Speed on the RTX 4060 | at least 10 frames per second | 53.1 frames per second | yes |
| Peak GPU memory | at most 7 GB | 1.15 GB | yes |
| Search time, 95th percentile of 100 searches on processed video | at most 2 s | 0.0145 s | yes |

Not part of the goals: type accuracy was 93.9% (the 9 vans of the set are counted as cars, because the detector has no van class yet), opening the search (reading the indexes and loading the text model) took 4.31 s, and the speed is 66% of the 80 frames per second that the MVP aims at.

**Passage rate.** The published summary shows 100% for passages split or mixed. That is a counting error of `argos evaluate`, not a result of the tracker: the count joined the 20 scenarios, and vehicle names repeat from one scenario to the next. Counted per scenario, as the validation does, it is 17 of 281, or 6.0%. The original summary was kept as it came out. The corrected value, with the cause and the method, is in [vision/evaluation-results/correction-36d759294c14.json](vision/evaluation-results/correction-36d759294c14.json), and it was computed from the saved indexes, without running any model again. In plain words: the tracking of a vehicle was interrupted and resumed 260 times and the identity switched 10 times, and 14 of the 17 bad passages are in a single scenario, eval16, a night one. No tracking goal failed.

### What failed
- **Two acceptance criteria of the spec were not met.** Criterion CA-13 asks that every goal in the table be met, and five were not: Portuguese first place, body style, color, roof cargo and color not observed. Criterion CA-14 asks that the full search put the right vehicle first in more scenarios than each simple reference, and it did not.
- **The full search did not beat the search by text alone.** First places: full search 16 in English and 15 in Portuguese, text similarity alone 16 in both, and features alone 8 in both. In English it tied with the text alone, and in Portuguese it lost by one scenario. Both are 20 of 20 in the top five.
- **Color is the weakest feature.** It is below the goal also by day (75.2%, 137 observed of 173) and much worse at night (26.1%, 46 observed of 68). Roof cargo is 88.5% by day and 47.5% at night.
- **Large vehicles are read much worse than cars.** Color 23.1% (13 observed) and roof cargo 51.3% (39 observed) for large vehicles, against 65.9% and 77.1% for cars. Body style is not measured on large vehicles, only on cars.
- **The roof cargo floats a little above the roof in the simulated videos.** The scenario generator rests the cargo on the top of the box that surrounds the vehicle, not on the bodywork. It was seen by eye in the demonstration scenario and in two validation ones, and the same generator made the 20 evaluation scenarios. The crop that the model reads also follows the box of the detector, which may leave the cargo out. How much each of these weighs on the roof cargo result was not measured. The fix for the generator is planned for spec 0.3.0, and the one for the crop for 0.4.0.

The author decided to deliver this version with the two criteria registered as failed, in plain sight, and the training of the features themselves is planned for 0.4.0. Before it, the next spec, 0.3.0, takes the search from the report to the prediction of the next camera.

## Notices
1. Measuring in simulation does not prove that the system would work on a real street.
2. The videos are generated in the CARLA simulator, with credit to CARLA and under the CC-BY license, as CARLA declares it, without a version. Dosovitskiy et al., CARLA: An Open Urban Driving Simulator, CoRL 2017.
3. Unreal Engine notice, required by the Epic Games agreement (section 9(a) of update 23, the same text as section 7(a) of update 22), also shown in the credits of the player:
   - Argos uses Unreal® Engine. Unreal® is a trademark or registered trademark of Epic Games, Inc. in the United States of America and elsewhere.
   - Unreal® Engine, Copyright 1998 – 2026, Epic Games, Inc. All rights reserved.
4. Acceleration by the graphics card uses proprietary NVIDIA software (the CUDA libraries that `torch` installs in the `gpu` group). It is optional, it is not redistributed by this project, and its license is at <https://docs.nvidia.com/cuda/eula/index.html>. See the [ADR 0013](docs/adr/0013-video-e-bibliotecas-de-gpu.md).

## Requirements
- [uv](https://docs.astral.sh/uv/) and git. uv installs the pinned Python version.
- To run the models: an NVIDIA graphics card and the `gpu` group of dependencies. The evaluation ran on an RTX 4060 laptop GPU.
- Optional: `nvidia-smi`, to record the GPU of a run. Without it the value `none` is recorded.

## Install
```
cd vision
uv sync --locked
```
With the graphics card, add the group: `uv sync --locked --group gpu`.

## Run
From `vision/`, with the weights and the FFmpeg that the project pins by hash:
```
uv run argos models fetch
uv run argos tools fetch
uv run argos process <video> --camera <camera name> --detector small --tracker bytetrack --precision fp32 --siglip-precision fp16
uv run argos search "gray SUV with roof cargo" --language en --json result.json
uv run argos play result.json --language en
```
`argos play` opens a window of 1920x1080, or `--width 1600` for the smaller one. The index goes to `data/index/`, and `argos search` looks in all of it, or only in what `--index` names.

The experiment registry and the manifest:
```
uv run argos experiment smoke --seed 7
uv run argos experiment ui
uv run argos data add ../data/<file> --origin "<where it came from>" --license "<license>"
uv run argos data verify
```
`experiment ui` opens the MLflow screen on `127.0.0.1` only. Files and records live under the data folder, which git ignores.

## Repeat the evaluation
Repeating it needs the exact files of the evaluation set, and they are not in the repository: the complete set of videos is not published, because of its size, and generating a scenario again from its seed may not give an identical video. The definition and the seed of each scenario are in [vision/scenarios/](vision/scenarios/), and [vision/evaluation-set.json](vision/evaluation-set.json) holds the hash of every file of the set. The command reads the files from the session folder fixed in the code, `data/carla-probe/session-20261221T235820Z/results/`, and refuses any file that is different, missing or extra. Scenarios generated again, as the [runbook](docs/operacao/carla-na-aws.md) describes, are new scenarios and cannot be used in this evaluation. With the exact files in that folder:
```
cd vision
uv run argos evaluate
```
The command runs the evaluation twice, with the same models and the limits frozen in [vision/limits.json](vision/limits.json), and compares the order of the candidates and the accuracy metrics of both runs. After a summary has been published, it only runs again with the same limits and the same commit, or with `--new-spec-version` when the spec has a new version.

## Where the models come from
| Model or program | Use | License |
|---|---|---|
| [RF-DETR Small](https://github.com/roboflow/rf-detr), weights trained on COCO | Vehicle detection, no fine tuning | Apache-2.0 |
| [`trackers`](https://github.com/roboflow/trackers), ByteTrack and OC-SORT | Tracking | Apache-2.0 |
| [SigLIP 2 Base, 256 pixels](https://huggingface.co/google/siglip2-base-patch16-256) | Text and image comparison for the features | Apache-2.0 |
| [FFmpeg, LGPL build](https://github.com/FFmpeg-Builds/FFmpeg-Builds) | Reads the video, as a separate program | LGPL-3.0 |
| [CARLA 1.0](https://github.com/carla-simulator/carla) | Simulated videos and ground truth | Code MIT, content CC-BY |

The weights are downloaded by command, with the origin, license and hash in [vision/data-manifest.json](vision/data-manifest.json), and the hash is checked before the file is opened. The full list is in [docs/referencias.md](docs/referencias.md).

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

[Versão em português](README.md)
