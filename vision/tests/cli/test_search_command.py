import json
import shutil
from pathlib import Path

import numpy as np
import pytest
from google.protobuf import json_format
from typer.testing import CliRunner, Result

from argos.cli import search_command
from argos.cli.main import app
from argos.cli.notice import LANGUAGES, PRODUCT_NOTICE, message
from argos.cli.player.selection import load_selection
from argos.contract.vision.v1 import vision_pb2
from argos.vision import (
    BodyStyle,
    BoundingBox,
    Color,
    Feature,
    IndexedPassage,
    IndexedVideo,
    ModelVersion,
    ObservedFeature,
    Passage,
    TrackedBox,
    VehicleType,
    VideoInfo,
)
from argos.vision.adapters.pinned_models import SIGLIP2_BASE_256
from argos.vision.adapters.sqlite_index import SqliteIndex

runner = CliRunner()
WEIGHTS = next(file.sha256 for file in SIGLIP2_BASE_256.files if file.name == "model.safetensors")
TEXT_MODEL = ModelVersion(SIGLIP2_BASE_256.name, SIGLIP2_BASE_256.version, WEIGHTS, "fp16")
DETECTOR = ModelVersion("rf-detr", "nano", None, "fp16")
PLATE = "ABC1D23"


class FakeEncoder:
    def __init__(self, version: ModelVersion) -> None:
        self.version = version
        self.texts: list[str] = []

    def encode(self, text: str) -> np.ndarray:
        self.texts.append(text)
        return np.array([1.0, 0.0], dtype=np.float32)


@pytest.fixture
def encoder(monkeypatch: pytest.MonkeyPatch) -> FakeEncoder:
    fake = FakeEncoder(TEXT_MODEL)

    def load(models_dir: Path, precision: str) -> FakeEncoder:
        return fake

    monkeypatch.setattr(search_command, "load_encoder", load)
    return fake


def seen(feature: Feature, value: VehicleType | BodyStyle | Color | bool) -> ObservedFeature:
    return ObservedFeature.observed(feature, value, 0.9)


def passage(camera: str, name: str, color: Color) -> Passage:
    features = (
        seen(Feature.VEHICLE_TYPE, VehicleType.CAR),
        seen(Feature.BODY_STYLE, BodyStyle.SUV),
        seen(Feature.COLOR, color),
    )
    boxes = (
        TrackedBox(0, 0.0, BoundingBox(10, 20, 100, 60), 0.9),
        TrackedBox(1, 0.1, BoundingBox(12, 20, 100, 60), 0.9),
    )
    return Passage(f"{camera}-{name}", camera, name, 0.0, 5.0, boxes, features)


def write_index(project: Path, camera: str, models: tuple[ModelVersion, ...] = (DETECTOR, TEXT_MODEL)) -> None:
    info = VideoInfo(camera, f"scenarios/{camera}/video.webm", 10.0, 1920, 1080, 60.0)
    entries = (
        IndexedPassage(passage(camera, "gray", Color.GRAY), np.array([[1.0, 0.0]], dtype=np.float32)),
        IndexedPassage(passage(camera, "white", Color.WHITE), np.array([[0.0, 1.0]], dtype=np.float32)),
    )
    SqliteIndex(project / "data" / "index" / f"{camera}.sqlite").save(IndexedVideo(info, models, entries))


def run(*arguments: str) -> Result:
    return runner.invoke(app, ["search", *arguments])


def test_the_candidates_are_listed_best_first_with_the_three_comparisons_in_portuguese(
    project: Path, encoder: FakeEncoder
) -> None:
    write_index(project, "cam0")

    result = run("SUV cinza")

    lines = result.stdout.splitlines()
    assert result.exit_code == 0
    assert lines[0].startswith("1. cam0-gray | câmera cam0")
    assert any("carroceria: bateu" in line for line in lines)
    assert any("cor: bateu" in line for line in lines)
    assert any("cor: divergiu (viu branco" in line for line in lines)
    assert encoder.texts == ["SUV cinza"]


def test_the_language_option_changes_the_words_of_the_screen(project: Path, encoder: FakeEncoder) -> None:
    write_index(project, "cam0")

    result = run("gray SUV", "--language", "en")

    assert "color: matched" in result.stdout
    assert "color: mismatched (saw white" in result.stdout


def test_the_notice_goes_to_the_error_stream_and_never_to_the_result(project: Path, encoder: FakeEncoder) -> None:
    write_index(project, "cam0")

    result = run("SUV cinza")

    for language in LANGUAGES:
        assert message(language, PRODUCT_NOTICE) in result.stderr
        assert message(language, PRODUCT_NOTICE) not in result.stdout


def test_the_json_is_valid_by_the_contract_and_keeps_boxes_and_relative_paths(
    project: Path, encoder: FakeEncoder
) -> None:
    write_index(project, "cam0")
    target = project / "result.json"

    result = run("SUV cinza", "--json", str(target))

    text = target.read_text(encoding="utf-8")
    parsed = json_format.Parse(text, vision_pb2.SearchResult())
    assert result.exit_code == 0
    assert [candidate.passage.passage_id for candidate in parsed.candidates] == ["cam0-gray", "cam0-white"]
    assert len(parsed.candidates[0].passage.boxes) == 2
    assert parsed.videos[0].path == "scenarios/cam0/video.webm"
    assert str(project) not in text
    assert json.loads(text)["contract_version"] == "argos.vision.v1"


def test_the_limit_cuts_the_list_of_the_terminal_and_never_the_json(project: Path, encoder: FakeEncoder) -> None:
    write_index(project, "cam0")
    target = project / "result.json"

    result = run("SUV cinza", "--limit", "1", "--json", str(target))

    assert "cam0-gray" in result.stdout
    assert "cam0-white" not in result.stdout
    parsed = json_format.Parse(target.read_text(encoding="utf-8"), vision_pb2.SearchResult())
    assert [candidate.passage.passage_id for candidate in parsed.candidates] == ["cam0-gray", "cam0-white"]


def test_every_index_is_searched_by_default_and_the_option_picks_one(project: Path, encoder: FakeEncoder) -> None:
    write_index(project, "cam0")
    write_index(project, "cam1")

    everything = run("SUV cinza")
    one = run("SUV cinza", "--index", "cam1")

    assert "cam0-gray" in everything.stdout
    assert "cam1-gray" in everything.stdout
    assert "cam0-gray" not in one.stdout
    assert "cam1-gray" in one.stdout


def test_two_indexes_of_the_same_camera_stop_the_command_until_one_is_picked(
    project: Path, encoder: FakeEncoder
) -> None:
    write_index(project, "cam0")
    folder = project / "data" / "index"
    shutil.copyfile(folder / "cam0.sqlite", folder / "cam0-again.sqlite")

    everything = run("SUV cinza")
    one = run("SUV cinza", "--index", "cam0-again")

    assert everything.exit_code == 1
    assert everything.stdout == ""
    assert "--index" in everything.stderr
    assert one.exit_code == 0


def test_without_any_index_the_command_stops_and_says_so(project: Path, encoder: FakeEncoder) -> None:
    result = run("SUV cinza")

    assert result.exit_code == 1
    assert result.stdout == ""
    assert "no index" in result.stderr


@pytest.mark.parametrize("name", ["../outside", "a/b", ".hidden"])
def test_an_index_name_that_could_leave_the_folder_is_refused(project: Path, encoder: FakeEncoder, name: str) -> None:
    write_index(project, "cam0")

    result = run("SUV cinza", "--index", name)

    assert result.exit_code == 2
    assert encoder.texts == []


def test_the_plate_never_appears_in_any_output_and_is_answered_as_not_supported(
    project: Path, encoder: FakeEncoder
) -> None:
    write_index(project, "cam0")
    target = project / "result.json"

    result = run(f"SUV cinza placa {PLATE}", "--json", str(target))

    everything = result.stdout + result.stderr + target.read_text(encoding="utf-8")
    assert PLATE not in everything
    assert "placa: não observada (ainda não suportada)" in result.stdout
    assert all(PLATE not in text for text in encoder.texts)


def test_the_part_of_the_text_that_was_not_understood_is_shown_apart(project: Path, encoder: FakeEncoder) -> None:
    write_index(project, "cam0")

    result = run("SUV cinza zorblax")

    assert "Parte do texto não reconhecida: zorblax" in result.stdout


def test_a_text_that_became_no_feature_says_so(project: Path, encoder: FakeEncoder) -> None:
    write_index(project, "cam0")

    result = run("zorblax")

    assert "Nada do texto virou característica conhecida." in result.stdout


def test_the_precision_of_the_text_model_is_the_one_the_index_was_made_with(
    project: Path, monkeypatch: pytest.MonkeyPatch, encoder: FakeEncoder
) -> None:
    precisions: list[str] = []

    def load(models_dir: Path, precision: str) -> FakeEncoder:
        precisions.append(precision)
        return encoder

    monkeypatch.setattr(search_command, "load_encoder", load)
    write_index(project, "cam0")

    run("SUV cinza")
    run("SUV cinza", "--precision", "fp32")

    assert precisions == ["fp16", "fp32"]


def test_an_index_made_with_another_text_model_stops_the_command(project: Path, encoder: FakeEncoder) -> None:
    other = ModelVersion(SIGLIP2_BASE_256.name, SIGLIP2_BASE_256.version, "f" * 64, "fp16")
    write_index(project, "cam0", (DETECTOR, other))

    result = run("SUV cinza")

    assert result.exit_code == 1
    assert result.stdout == ""
    assert "another text model" in result.stderr


@pytest.mark.parametrize(("option", "value"), [("--language", "fr"), ("--aggregation", "min"), ("--precision", "int8")])
def test_an_option_outside_its_choices_is_refused_before_anything_loads(
    project: Path, encoder: FakeEncoder, option: str, value: str
) -> None:
    write_index(project, "cam0")

    result = run("SUV cinza", option, value)

    assert result.exit_code == 2
    assert encoder.texts == []


def test_a_limit_below_one_is_refused(project: Path, encoder: FakeEncoder) -> None:
    write_index(project, "cam0")

    assert run("SUV cinza", "--limit", "0").exit_code == 2


def test_the_json_of_the_search_is_what_the_player_reads(project: Path, encoder: FakeEncoder) -> None:
    write_index(project, "cam0")
    target = project / "result.json"
    run("SUV cinza", "--json", str(target))

    selection = load_selection(target, 1)

    assert selection.passage_id == "cam0-gray"
    assert selection.video_path == "scenarios/cam0/video.webm"
    assert selection.frame_size == (1920, 1080)
    assert [box.frame_index for box in selection.boxes] == [0, 1]
    assert [item.feature for item in selection.comparisons] == [Feature.BODY_STYLE, Feature.COLOR]


def test_the_logs_of_a_search_never_carry_the_text_or_the_plate(project: Path, encoder: FakeEncoder) -> None:
    write_index(project, "cam0")

    finished = run(f"SUV cinza placa {PLATE}")
    failed = run(f"SUV cinza placa {PLATE}", "--index", "missing")

    events = [
        json.loads(line)["event"] for line in (finished.stderr + failed.stderr).splitlines() if line.startswith("{")
    ]
    assert "search_finished" in events
    assert "search_failed" in events
    for output in (finished.stderr, failed.stderr):
        assert PLATE not in output
        assert "SUV cinza" not in output


def test_a_damaged_index_stops_the_command_with_a_message(project: Path, encoder: FakeEncoder) -> None:
    write_index(project, "cam0")
    (project / "data" / "index" / "cam0.sqlite").write_bytes(b"this is not a database " * 200)

    result = run("SUV cinza")

    assert result.exit_code == 1
    assert "search_failed" in result.stderr
    assert "cam0.sqlite" in result.stderr
