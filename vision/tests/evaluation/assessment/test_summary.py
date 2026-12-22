import json
from pathlib import Path
from typing import Any

import pytest

from argos.evaluation.assessment.measures import FeatureRates, Measures, ScenarioMeasurement, SearchCounts
from argos.evaluation.assessment.search_hits import MethodRanks
from argos.evaluation.assessment.summary import SummaryInputs, metrics_of, summary_document, write_summary
from argos.evaluation.assessment.targets import Performance, target_rows
from argos.evaluation.domain.validation.scenario_truth import FrameTruth, ScenarioTruth, VehicleTruth
from argos.platform.experiments.metadata import EvaluationFields, ModelFingerprint, RunMetadata

COMMIT = "0123456789abcdef0123456789abcdef01234567"
HASH = "a" * 64
RATES = FeatureRates(0.9, 0.1, 90, 100)


def metadata(dirty: bool = False) -> RunMetadata:
    return RunMetadata(
        run_type="evaluation",
        seed=7,
        git_commit=COMMIT,
        git_dirty=dirty,
        python_version="3.13.1",
        libraries={"mlflow": "3.18.2", "torch": "2.11.0"},
        gpu="NVIDIA GeForce RTX 4060",
        gpu_driver="595.79",
        data_manifest_sha256="f" * 64,
        parameters={"scenarios": 20},
        evaluation=EvaluationFields((ModelFingerprint("rf-detr", "medium", HASH),), "argos.vision.v1"),
    )


def measures() -> Measures:
    counts = {
        "search": SearchCounts(17, 19, 20),
        "features_only": SearchCounts(12, 18, 20),
        "text_only": SearchCounts(9, 15, 20),
    }
    return Measures(
        scenarios=20,
        counted_vehicles=200,
        small_boxes=10,
        detection_ap50=0.95,
        hota=0.8,
        identity_switches=3,
        fragmentations=2,
        passages_with_identity=100,
        passages_without_identity=5,
        bad_passage_rate=0.05,
        features=dict.fromkeys(("type", "body_style", "color", "cargo"), RATES),
        groups={"night": {"color": RATES}},
        vans={"truck": 1},
        search={"pt-BR": counts, "en": counts},
    )


def scenario(name: str) -> ScenarioMeasurement:
    target = VehicleTruth("vehicle-01", "car", "suv", "gray", True, False, "target")
    truth = ScenarioTruth(name, "night", 10, 1920, 1080, {"vehicle-01": target}, (FrameTruth({}, ()),))
    return ScenarioMeasurement(truth, (), {"pt-BR": MethodRanks(1, 2, None), "en": MethodRanks(2, 1, 3)})


def inputs(**changes: Any) -> SummaryInputs:
    values: dict[str, Any] = {
        "metadata": metadata(),
        "limits_sha256": "b" * 64,
        "evaluation_set_sha256": "c" * 64,
        "measures": measures(),
        "rows": target_rows(measures(), Performance(12.0, 6.5, 0.4)),
        "performance": Performance(12.0, 6.5, 0.4),
        "search_opening_seconds": 9.5,
        "timed_searches": 100,
        "scenarios": (scenario("eval01"), scenario("eval02")),
    }
    values.update(changes)
    return SummaryInputs(**values)


def test_the_summary_carries_the_required_fields_of_the_run() -> None:
    document = summary_document(inputs())

    assert document["run"] == {
        "run_type": "evaluation",
        "seed": 7,
        "git_commit": COMMIT,
        "git_dirty": False,
        "publishable": True,
        "python_version": "3.13.1",
        "libraries": {"mlflow": "3.18.2", "torch": "2.11.0"},
        "gpu": "NVIDIA GeForce RTX 4060",
        "gpu_driver": "595.79",
        "data_manifest_sha256": "f" * 64,
    }
    assert document["inputs"]["contract_version"] == "argos.vision.v1"
    assert document["inputs"]["models"] == [{"name": "rf-detr", "version": "medium", "sha256": HASH}]
    assert document["inputs"]["limits_sha256"] == "b" * 64
    assert document["inputs"]["evaluation_set_sha256"] == "c" * 64
    assert document["inputs"]["new_spec_version"] is False


def test_the_sample_size_is_in_the_summary() -> None:
    sample = summary_document(inputs())["sample"]

    assert sample["scenarios"] == 20
    assert sample["counted_vehicles"] == 200
    assert sample["small_boxes_ignored"] == 10


def test_every_target_is_listed_with_its_measured_value_and_whether_it_was_met() -> None:
    rows = summary_document(inputs())["targets"]

    first = next(row for row in rows if row["name"] == "search_first" and row["language"] == "pt-BR")
    assert first == {
        "name": "search_first",
        "language": "pt-BR",
        "target": 16,
        "direction": "at_least",
        "measured": 17,
        "met": True,
    }
    assert all(set(row) == {"name", "language", "target", "direction", "measured", "met"} for row in rows)


def test_the_search_is_set_beside_the_two_simple_references() -> None:
    comparison = summary_document(inputs())["search_vs_references"]

    assert comparison["pt-BR"]["search"] == {"first": 17, "top_five": 19, "scenarios": 20}
    assert comparison["pt-BR"]["features_only"]["first"] == 12
    assert comparison["pt-BR"]["text_only"]["first"] == 9
    assert comparison["pt-BR"]["search_beats_both"] is True


def test_the_speed_is_compared_with_the_eighty_frames_per_second_of_the_mvp() -> None:
    performance = summary_document(inputs())["performance"]

    assert performance["frames_per_second"] == 12.0
    assert performance["mvp_frames_per_second"] == 80
    assert performance["share_of_the_mvp_speed"] == pytest.approx(0.15)
    assert performance["search_opening_seconds"] == 9.5
    assert performance["timed_searches"] == 100


def test_without_a_performance_measure_the_summary_says_so_instead_of_inventing_one() -> None:
    document = summary_document(
        inputs(performance=None, search_opening_seconds=None, timed_searches=None, rows=target_rows(measures(), None))
    )

    assert document["performance"] is None
    assert next(row for row in document["targets"] if row["name"] == "frames_per_second")["measured"] is None


def test_each_scenario_lists_only_the_positions_of_the_target_and_never_the_text_searched() -> None:
    scenarios = summary_document(inputs())["scenarios"]

    assert scenarios[0] == {
        "name": "eval01",
        "weather": "night",
        "target": "vehicle-01",
        "ranks": {
            "pt-BR": {"search": 1, "features_only": 2, "text_only": None},
            "en": {"search": 2, "features_only": 1, "text_only": 3},
        },
    }


def test_the_summary_has_no_path_of_the_machine_and_is_plain_json() -> None:
    text = json.dumps(summary_document(inputs()))

    assert "C:" not in text
    assert "\\\\" not in text
    assert "Users" not in text


def test_a_run_with_a_new_spec_version_is_marked() -> None:
    assert summary_document(inputs(new_spec_version=True))["inputs"]["new_spec_version"] is True


def test_the_reproducibility_of_the_second_run_is_kept_when_there_is_one() -> None:
    comparison: dict[str, Any] = {"identical": True, "differences": [], "max_similarity_difference": 0.0}

    assert summary_document(inputs(reproducibility=comparison))["reproducibility"] == comparison
    assert summary_document(inputs())["reproducibility"] is None


def test_a_publishable_summary_goes_to_the_public_folder_named_after_the_commit(tmp_path: Path) -> None:
    public, private = tmp_path / "evaluation-results", tmp_path / "data"

    written = write_summary(summary_document(inputs()), public, private)

    assert written == public / "evaluation-0123456789ab.json"
    assert json.loads(written.read_text(encoding="utf-8"))["run"]["publishable"] is True
    assert written.read_text(encoding="utf-8").endswith("}\n")
    assert not private.exists()


def test_a_summary_with_uncommitted_changes_never_goes_to_the_public_folder(tmp_path: Path) -> None:
    public, private = tmp_path / "evaluation-results", tmp_path / "data"

    written = write_summary(summary_document(inputs(metadata=metadata(dirty=True))), public, private)

    assert written == private / "evaluation-0123456789ab-not-publishable.json"
    assert json.loads(written.read_text(encoding="utf-8"))["run"]["publishable"] is False
    assert not public.exists()


def test_the_same_summary_is_written_with_the_same_bytes(tmp_path: Path) -> None:
    document = summary_document(inputs())

    first = write_summary(document, tmp_path / "a", tmp_path / "b").read_bytes()
    second = write_summary(document, tmp_path / "c", tmp_path / "d").read_bytes()

    assert first == second


def test_the_metrics_for_the_experiment_record_are_the_numbers_of_the_targets_and_of_the_characteristics() -> None:
    metrics = metrics_of(inputs())

    assert metrics["search_first.pt-BR"] == 17
    assert metrics["search_first.en"] == 17
    assert metrics["detection_ap50"] == 0.95
    assert metrics["frames_per_second"] == 12.0
    assert metrics["color.accuracy"] == 0.9
    assert metrics["color.not_observed_rate"] == 0.1
    assert metrics["search_first.pt-BR.features_only"] == 12
    assert metrics["search_first.pt-BR.text_only"] == 9


def test_the_metrics_leave_out_what_was_not_measured_instead_of_recording_zero() -> None:
    metrics = metrics_of(inputs(performance=None, rows=target_rows(measures(), None)))

    assert "frames_per_second" not in metrics
    assert "detection_ap50" in metrics
