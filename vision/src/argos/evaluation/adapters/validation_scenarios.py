import hashlib
import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from pydantic import BaseModel, ConfigDict, ValidationError

from argos.evaluation.domain.validation.box import Box
from argos.evaluation.domain.validation.scenario_truth import FrameTruth, ScenarioTruth, VehicleTruth, is_counted
from argos.platform.manifest.model import Manifest

SESSION: Final = "session-20261221T235820Z"
SCENARIO_PATTERN: Final = re.compile(r"^val\d{2}$")
VALIDATION_USAGE: Final = "validation"
EVALUATION_PATTERN: Final = re.compile(r"^eval\d{2}$")
EVALUATION_USAGE: Final = "evaluation"
SCENARIOS_FOLDER: Final = "scenarios"
VIDEO_FILE: Final = "video.webm"
TRUTH_FILE: Final = "ground-truth.json"
REPORT_FILE: Final = "report.json"
HASH_CHUNK_BYTES: Final = 1 << 20


class ScenarioRefusedError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(f"scenario refused: {code}")


@dataclass(frozen=True, slots=True)
class ScenarioKind:
    pattern: re.Pattern[str]
    usage: str


VALIDATION: Final = ScenarioKind(SCENARIO_PATTERN, VALIDATION_USAGE)
EVALUATION: Final = ScenarioKind(EVALUATION_PATTERN, EVALUATION_USAGE)


@dataclass(frozen=True, slots=True)
class ScenarioFile:
    path: Path
    sha256: str


@dataclass(frozen=True, slots=True)
class AdmittedScenario:
    name: str
    video: ScenarioFile
    ground_truth: ScenarioFile
    report: ScenarioFile
    usage: str = VALIDATION_USAGE


class _Box(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    left: float
    top: float
    width: float
    height: float


class _FrameVehicle(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    identity: str
    box: _Box
    visible_share: float


class _Frame(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    frame_index: int
    vehicles: list[_FrameVehicle]
    unclaimed: list[object]


class _Vehicle(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    identity: str
    vehicle_type: str
    body_style: str | None
    color: str | None
    cargo: bool
    large: bool
    role: str


class _GroundTruth(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    scenario: str
    usage: str
    frames_per_second: int
    width: int
    height: int
    vehicles: list[_Vehicle]
    frames: list[_Frame]


class _Report(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    weather: str


def admit_scenarios(
    names: Sequence[str],
    results_dir: Path,
    manifest: Manifest,
    allowed: Sequence[str],
    kind: ScenarioKind = VALIDATION,
) -> tuple[AdmittedScenario, ...]:
    for name in names:
        _check_name(name, allowed, kind)
    if SESSION not in results_dir.resolve().parts:
        raise ScenarioRefusedError("wrong_session")
    return tuple(_admit(name, results_dir, manifest, kind) for name in names)


def verify_file(file: ScenarioFile) -> None:
    digest = hashlib.sha256()
    with file.path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(HASH_CHUNK_BYTES), b""):
            digest.update(chunk)
    if digest.hexdigest() != file.sha256:
        raise ScenarioRefusedError("hash_mismatch")


def load_truth(scenario: AdmittedScenario) -> ScenarioTruth:
    verify_file(scenario.ground_truth)
    verify_file(scenario.report)
    document = _read_truth(scenario.ground_truth.path)
    if document.usage != scenario.usage:
        raise ScenarioRefusedError("ground_truth_usage")
    if document.scenario != scenario.name:
        raise ScenarioRefusedError("ground_truth_scenario")
    frames = tuple(_frame_of(frame, index) for index, frame in enumerate(document.frames))
    return ScenarioTruth(
        name=scenario.name,
        weather=_read_weather(scenario.report.path),
        frames_per_second=document.frames_per_second,
        width=document.width,
        height=document.height,
        vehicles={vehicle.identity: VehicleTruth(**vehicle.model_dump()) for vehicle in document.vehicles},
        frames=frames,
    )


def _check_name(name: str, allowed: Sequence[str], kind: ScenarioKind) -> None:
    if kind.pattern.fullmatch(name) is None or name not in allowed:
        raise ScenarioRefusedError("not_in_the_plan")


def _admit(name: str, results_dir: Path, manifest: Manifest, kind: ScenarioKind) -> AdmittedScenario:
    folder = (results_dir / SCENARIOS_FOLDER / name).resolve()
    if folder.parent != (results_dir / SCENARIOS_FOLDER).resolve():
        raise ScenarioRefusedError("not_in_the_plan")
    files = {file: _manifest_file(manifest, name, file, folder, kind) for file in (VIDEO_FILE, TRUTH_FILE, REPORT_FILE)}
    return AdmittedScenario(name, files[VIDEO_FILE], files[TRUTH_FILE], files[REPORT_FILE], kind.usage)


def _manifest_file(manifest: Manifest, name: str, file_name: str, folder: Path, kind: ScenarioKind) -> ScenarioFile:
    wanted = f"{SCENARIOS_FOLDER}/{name}/{file_name}"
    entries = [entry for entry in manifest.files if entry.path == wanted]
    if not entries:
        raise ScenarioRefusedError("not_in_the_manifest")
    entry = entries[0]
    if entry.usage != kind.usage or entry.scenario != name:
        raise ScenarioRefusedError(f"usage_is_not_{kind.usage}")
    return ScenarioFile(folder / file_name, entry.sha256)


def _read_truth(path: Path) -> _GroundTruth:
    try:
        return _GroundTruth.model_validate_json(path.read_bytes())
    except (OSError, ValidationError) as error:
        raise ScenarioRefusedError("ground_truth_invalid") from error


def _read_weather(path: Path) -> str:
    try:
        return _Report.model_validate(json.loads(path.read_bytes())).weather
    except (OSError, ValueError) as error:
        raise ScenarioRefusedError("report_invalid") from error


def _frame_of(frame: _Frame, position: int) -> FrameTruth:
    if frame.frame_index != position:
        raise ScenarioRefusedError("frame_index")
    if frame.unclaimed:
        raise ScenarioRefusedError("unclaimed_vehicles")
    boxes = [(vehicle.identity, _box_of(vehicle.box), vehicle.visible_share) for vehicle in frame.vehicles]
    return FrameTruth(
        counted={identity: box for identity, box, share in boxes if is_counted(box, share)},
        ignored=tuple(box for _, box, share in boxes if not is_counted(box, share)),
    )


def _box_of(box: _Box) -> Box:
    return Box(box.left, box.top, box.width, box.height)
