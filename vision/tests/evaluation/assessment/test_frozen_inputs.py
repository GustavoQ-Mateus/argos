import json
from pathlib import Path
from typing import Any

import pytest

from argos.evaluation.assessment.frozen_inputs import (
    FrozenInputsError,
    check_lock,
    fingerprints_of,
    load_frozen_limits,
)
from argos.vision import ModelVersion

HASH = "a" * 64
COMMIT = "0123456789abcdef0123456789abcdef01234567"


def limits_document(**changes: Any) -> dict[str, Any]:
    document: dict[str, Any] = {
        "status": "validated",
        "models": {
            "detector_size": "small",
            "detector_precision": "fp32",
            "tracker": "bytetrack",
            "siglip_precision": "fp16",
            "phrases": {"body_style": ["an SUV", "a sedan"], "color": ["a gray car"], "cargo": ["a box", "empty"]},
        },
        "detector": {"detection_threshold": {"value": 0.5, "origin": "plan"}},
        "tracker": {"bytetrack": {"lost_track_buffer": {"value": 30, "origin": "default"}}},
        "limits": {
            "track_close_delay_seconds": {"value": 1.0, "origin": "x"},
            "min_track_frames": {"value": 3, "origin": "x"},
            "border_margin_pixels": {"value": 32, "origin": "x"},
            "min_crop_width_pixels": {"value": 96, "origin": "x"},
            "min_crop_interval_seconds": {"value": 0.5, "origin": "x"},
            "type_confidence": {"value": 0.4, "origin": "x"},
            "body_style_confidence": {"value": 0.5, "origin": "x"},
            "color_confidence": {"value": 0.5, "origin": "x"},
            "cargo_confidence": {"value": 0.6, "origin": "x"},
        },
    }
    document.update(changes)
    return document


def write(tmp_path: Path, document: dict[str, Any]) -> Path:
    path = tmp_path / "limits.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


def test_a_validated_limits_file_gives_the_limits_the_models_and_its_own_hash(tmp_path: Path) -> None:
    frozen = load_frozen_limits(write(tmp_path, limits_document()))

    assert frozen.resolved.limits.cargo_confidence == 0.6
    assert frozen.resolved.detection_threshold == 0.5
    assert (frozen.detector_size, frozen.detector_precision) == ("small", "fp32")
    assert (frozen.tracker, frozen.siglip_precision) == ("bytetrack", "fp16")
    assert frozen.phrases["cargo"] == ("a box", "empty")
    assert len(frozen.sha256) == 64


def test_the_hash_changes_when_one_byte_of_the_file_changes(tmp_path: Path) -> None:
    first = load_frozen_limits(write(tmp_path, limits_document())).sha256
    changed = limits_document()
    changed["limits"]["cargo_confidence"]["value"] = 0.61
    second = load_frozen_limits(write(tmp_path, changed)).sha256

    assert first != second


def test_a_provisional_limits_file_is_refused(tmp_path: Path) -> None:
    with pytest.raises(FrozenInputsError) as error:
        load_frozen_limits(write(tmp_path, limits_document(status="provisional")))

    assert error.value.code == "limits_not_validated"


def test_a_limit_without_a_value_is_refused(tmp_path: Path) -> None:
    document = limits_document()
    document["limits"]["cargo_confidence"]["value"] = None

    with pytest.raises(FrozenInputsError) as error:
        load_frozen_limits(write(tmp_path, document))

    assert error.value.code == "limits_invalid"


@pytest.mark.parametrize("missing", ["detector_size", "detector_precision", "tracker", "siglip_precision", "phrases"])
def test_a_file_without_the_chosen_models_is_refused(tmp_path: Path, missing: str) -> None:
    document = limits_document()
    del document["models"][missing]

    with pytest.raises(FrozenInputsError) as error:
        load_frozen_limits(write(tmp_path, document))

    assert error.value.code == "limits_invalid"


def test_a_file_that_is_not_there_is_refused(tmp_path: Path) -> None:
    with pytest.raises(FrozenInputsError) as error:
        load_frozen_limits(tmp_path / "limits.json")

    assert error.value.code == "limits_missing"


def test_the_models_of_the_run_become_fingerprints_with_their_hashes() -> None:
    models = (ModelVersion("rf-detr", "small", HASH, "fp32"), ModelVersion("siglip2", "base", "b" * 64, "fp16"))

    fingerprints = fingerprints_of(models)

    assert [(item.name, item.version, item.sha256) for item in fingerprints] == [
        ("rf-detr", "small", HASH),
        ("siglip2", "base", "b" * 64),
    ]


def test_a_model_without_a_hash_cannot_be_in_the_record_of_the_run() -> None:
    with pytest.raises(FrozenInputsError) as error:
        fingerprints_of((ModelVersion("bytetrack", "2.6.1"),))

    assert error.value.code == "model_without_hash"


def summary(folder: Path, name: str, limits_hash: str, commit: str, publishable: bool = True) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    document = {
        "run": {"git_commit": commit, "publishable": publishable},
        "inputs": {"limits_sha256": limits_hash},
    }
    (folder / name).write_text(json.dumps(document), encoding="utf-8")


def test_the_first_run_finds_the_door_open(tmp_path: Path) -> None:
    check_lock(tmp_path / "evaluation-results", HASH, COMMIT, new_spec_version=False)


def test_a_repeat_with_the_same_limits_and_the_same_commit_is_accepted(tmp_path: Path) -> None:
    summary(tmp_path, "evaluation-0123456789ab.json", HASH, COMMIT)

    check_lock(tmp_path, HASH, COMMIT, new_spec_version=False)


def test_other_limits_are_refused_after_a_run_was_published(tmp_path: Path) -> None:
    summary(tmp_path, "evaluation-0123456789ab.json", HASH, COMMIT)

    with pytest.raises(FrozenInputsError) as error:
        check_lock(tmp_path, "c" * 64, COMMIT, new_spec_version=False)

    assert error.value.code == "limits_changed_after_evaluation"


def test_another_commit_is_refused_after_a_run_was_published(tmp_path: Path) -> None:
    summary(tmp_path, "evaluation-0123456789ab.json", HASH, COMMIT)

    with pytest.raises(FrozenInputsError) as error:
        check_lock(tmp_path, HASH, "f" * 40, new_spec_version=False)

    assert error.value.code == "commit_changed_after_evaluation"


def test_the_explicit_option_for_a_new_spec_version_lifts_the_lock(tmp_path: Path) -> None:
    summary(tmp_path, "evaluation-0123456789ab.json", HASH, COMMIT)

    check_lock(tmp_path, "c" * 64, "f" * 40, new_spec_version=True)


def test_a_summary_that_cannot_be_read_closes_the_door_instead_of_being_ignored(tmp_path: Path) -> None:
    tmp_path.mkdir(exist_ok=True)
    (tmp_path / "evaluation-0123456789ab.json").write_text("not json", encoding="utf-8")

    with pytest.raises(FrozenInputsError) as error:
        check_lock(tmp_path, HASH, COMMIT, new_spec_version=False)

    assert error.value.code == "summary_unreadable"


def test_files_that_are_not_summaries_do_not_count(tmp_path: Path) -> None:
    (tmp_path / "notes.json").write_text("not json", encoding="utf-8")

    check_lock(tmp_path, HASH, COMMIT, new_spec_version=False)
