import hashlib
import json
from collections.abc import Mapping
from pathlib import Path

import pytest

from argos.evaluation.adapters.evaluation_set import (
    EvaluationSet,
    EvaluationSetError,
    admit_evaluation,
    load_evaluation_set,
    verify_evaluation_set,
)
from argos.evaluation.adapters.validation_scenarios import SESSION, ScenarioRefusedError
from argos.platform.manifest.model import Manifest, ManifestFile

FILES = ("video.webm", "ground-truth.json", "report.json", "sensors/frame-0150.npz")


def sha256_of(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def write_scenario(results: Path, name: str) -> dict[str, str]:
    hashes: dict[str, str] = {}
    for file in FILES:
        path = results / "scenarios" / name / file
        path.parent.mkdir(parents=True, exist_ok=True)
        content = f"{name}/{file}".encode()
        path.write_bytes(content)
        hashes[f"scenarios/{name}/{file}"] = sha256_of(content)
    return hashes


def manifest_of(hashes: Mapping[str, str]) -> Manifest:
    entries = tuple(
        ManifestFile(
            path=path,
            sha256=sha256,
            origin="test",
            license="CC-BY-4.0",
            recorded_at="2026-12-22T00:00:00Z",
            scenario=path.split("/")[1],
            seed=1,
            usage="evaluation",
        )
        for path, sha256 in hashes.items()
    )
    return Manifest(schema_version="1.0.0", files=entries)


def build(tmp_path: Path, names: tuple[str, ...] = ("eval01", "eval02")) -> tuple[Path, EvaluationSet, Manifest]:
    results = tmp_path / SESSION / "results"
    scenarios = {name: write_scenario(results, name) for name in names}
    everything = {path: sha256 for files in scenarios.values() for path, sha256 in files.items()}
    return results, EvaluationSet(SESSION, scenarios), manifest_of(everything)


def test_a_set_whose_files_are_exactly_the_listed_ones_with_the_listed_hashes_is_accepted(tmp_path: Path) -> None:
    results, evaluation_set, manifest = build(tmp_path)

    verify_evaluation_set(evaluation_set, results, manifest)

    assert evaluation_set.names == ("eval01", "eval02")


def test_a_file_with_another_content_is_refused_by_its_hash(tmp_path: Path) -> None:
    results, evaluation_set, manifest = build(tmp_path)
    (results / "scenarios" / "eval02" / "video.webm").write_bytes(b"changed")

    with pytest.raises(EvaluationSetError) as caught:
        verify_evaluation_set(evaluation_set, results, manifest)

    assert caught.value.code == "hash_mismatch"


def test_a_missing_file_is_refused(tmp_path: Path) -> None:
    results, evaluation_set, manifest = build(tmp_path)
    (results / "scenarios" / "eval01" / "sensors" / "frame-0150.npz").unlink()

    with pytest.raises(EvaluationSetError) as caught:
        verify_evaluation_set(evaluation_set, results, manifest)

    assert caught.value.code == "file_missing"


def test_a_file_that_is_not_in_the_set_is_refused(tmp_path: Path) -> None:
    results, evaluation_set, manifest = build(tmp_path)
    (results / "scenarios" / "eval01" / "extra.json").write_text("{}", encoding="utf-8")

    with pytest.raises(EvaluationSetError) as caught:
        verify_evaluation_set(evaluation_set, results, manifest)

    assert caught.value.code == "file_unexpected"


def test_a_hash_that_the_manifest_does_not_confirm_is_refused_before_any_file_is_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    results, evaluation_set, manifest = build(tmp_path)
    other = EvaluationSet(
        SESSION,
        {
            name: {path: ("0" * 64 if path.endswith("report.json") else sha256) for path, sha256 in files.items()}
            for name, files in evaluation_set.scenarios.items()
        },
    )

    def forbidden(*_: object, **__: object) -> None:
        raise AssertionError("a file was read")

    monkeypatch.setattr(Path, "open", forbidden)
    monkeypatch.setattr(Path, "read_bytes", forbidden)

    with pytest.raises(EvaluationSetError) as caught:
        verify_evaluation_set(other, results, manifest)

    assert caught.value.code == "manifest_disagrees"


def test_a_file_missing_from_the_manifest_is_refused(tmp_path: Path) -> None:
    results, evaluation_set, manifest = build(tmp_path)
    shorter = Manifest(schema_version="1.0.0", files=manifest.files[1:])

    with pytest.raises(EvaluationSetError) as caught:
        verify_evaluation_set(evaluation_set, results, shorter)

    assert caught.value.code == "manifest_disagrees"


def test_a_folder_of_another_session_is_refused(tmp_path: Path) -> None:
    results, evaluation_set, manifest = build(tmp_path)

    with pytest.raises(EvaluationSetError) as caught:
        verify_evaluation_set(evaluation_set, tmp_path / "session-20261221T222441Z" / "results", manifest)

    assert caught.value.code == "wrong_session"
    assert results.exists()


def document(**changes: object) -> dict[str, object]:
    base: dict[str, object] = {
        "schema_version": "1.0.0",
        "session": SESSION,
        "scenarios": {
            "eval01": {
                f"scenarios/eval01/{file}": "a" * 64 for file in ("video.webm", "ground-truth.json", "report.json")
            }
        },
    }
    base.update(changes)
    return base


def written(tmp_path: Path, content: object) -> Path:
    path = tmp_path / "evaluation-set.json"
    path.write_text(json.dumps(content), encoding="utf-8")
    return path


def test_the_set_file_is_read_with_its_scenarios(tmp_path: Path) -> None:
    loaded = load_evaluation_set(written(tmp_path, document()))

    assert loaded.session == SESSION
    assert loaded.names == ("eval01",)


def broken_scenarios(files: dict[str, str]) -> dict[str, object]:
    return document(scenarios={"eval01": files})


@pytest.mark.parametrize(
    ("content", "code"),
    [
        (document(session="session-other"), "wrong_session"),
        (document(scenarios={}), "set_invalid"),
        (document(scenarios={"val01": {"scenarios/val01/video.webm": "a" * 64}}), "set_invalid"),
        (document(scenarios={"showcase01": {"scenarios/showcase01/video.webm": "a" * 64}}), "set_invalid"),
        (broken_scenarios({"scenarios/eval01/video.webm": "a" * 64}), "set_invalid"),
        (
            broken_scenarios(
                {
                    "scenarios/eval01/video.webm": "a" * 64,
                    "scenarios/eval01/ground-truth.json": "a" * 64,
                    "scenarios/eval01/report.json": "not-a-hash",
                }
            ),
            "set_invalid",
        ),
        (
            broken_scenarios(
                {
                    "scenarios/eval01/video.webm": "a" * 64,
                    "scenarios/eval01/ground-truth.json": "a" * 64,
                    "scenarios/eval01/report.json": "a" * 64,
                    "scenarios/eval01/../eval02/video.webm": "a" * 64,
                }
            ),
            "set_invalid",
        ),
        (
            broken_scenarios(
                {
                    "scenarios/eval01/video.webm": "a" * 64,
                    "scenarios/eval01/ground-truth.json": "a" * 64,
                    "scenarios/eval01/report.json": "a" * 64,
                    "scenarios/eval02/video.webm": "a" * 64,
                }
            ),
            "set_invalid",
        ),
        ({"schema_version": "1.0.0"}, "set_invalid"),
    ],
)
def test_a_set_file_that_is_not_the_expected_shape_is_refused(tmp_path: Path, content: object, code: str) -> None:
    with pytest.raises(EvaluationSetError) as caught:
        load_evaluation_set(written(tmp_path, content))

    assert caught.value.code == code


def test_a_set_file_that_is_missing_or_not_json_is_refused(tmp_path: Path) -> None:
    with pytest.raises(EvaluationSetError) as missing:
        load_evaluation_set(tmp_path / "nothing.json")
    broken = tmp_path / "broken.json"
    broken.write_text("{", encoding="utf-8")
    with pytest.raises(EvaluationSetError) as invalid:
        load_evaluation_set(broken)

    assert (missing.value.code, invalid.value.code) == ("set_invalid", "set_invalid")


def test_the_scenarios_of_a_verified_set_are_admitted_as_evaluation(tmp_path: Path) -> None:
    results, evaluation_set, manifest = build(tmp_path)

    admitted = admit_evaluation(evaluation_set, results, manifest)

    assert [(scenario.name, scenario.usage) for scenario in admitted] == [
        ("eval01", "evaluation"),
        ("eval02", "evaluation"),
    ]


def test_a_manifest_that_marks_the_set_as_validation_is_refused_before_any_file_is_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    results, evaluation_set, manifest = build(tmp_path)
    validation = Manifest(
        schema_version="1.0.0", files=tuple(file.model_copy(update={"usage": "validation"}) for file in manifest.files)
    )

    def forbidden(*_: object, **__: object) -> None:
        raise AssertionError("a file was read")

    monkeypatch.setattr(Path, "open", forbidden)
    monkeypatch.setattr(Path, "read_bytes", forbidden)

    with pytest.raises(ScenarioRefusedError) as caught:
        admit_evaluation(evaluation_set, results, validation)

    assert caught.value.code == "usage_is_not_evaluation"


def test_a_tampered_file_stops_the_admission(tmp_path: Path) -> None:
    results, evaluation_set, manifest = build(tmp_path)
    (results / "scenarios" / "eval01" / "report.json").write_bytes(b"changed")

    with pytest.raises(EvaluationSetError) as caught:
        admit_evaluation(evaluation_set, results, manifest)

    assert caught.value.code == "hash_mismatch"
