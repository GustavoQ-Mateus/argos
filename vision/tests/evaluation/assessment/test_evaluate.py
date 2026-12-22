import json
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import pytest
from mlflow import MlflowClient
from structlog.testing import capture_logs
from tests.evaluation.assessment.synthetic import FRAMES, limits_document, ports, truth
from tests.platform.experiments.support import COMMIT, complete_collectors

from argos.evaluation.assessment import execution
from argos.evaluation.assessment.evaluate import EvaluationRequest, run_evaluation
from argos.evaluation.assessment.execution import Ports, SearchSettings
from argos.evaluation.assessment.frozen_inputs import FrozenInputsError, load_frozen_limits
from argos.evaluation.domain.validation.scenario_truth import VehicleTruth
from argos.matching.domain.query import parse_query
from argos.matching.domain.search import Aggregation
from argos.platform.experiments.tracker import ExperimentTracker, tracking_uri
from argos.vision import Color

pytestmark = pytest.mark.integration

NAMES = ("eval01", "eval02")
SAMPLE_PLATE = "ABC1D23"


def request(tmp_path: Path, new_spec_version: bool = False) -> EvaluationRequest:
    limits_path = tmp_path / "limits.json"
    limits_path.write_text(json.dumps(limits_document()), encoding="utf-8")
    return EvaluationRequest(
        names=NAMES,
        truths={name: truth(name) for name in NAMES},
        limits=load_frozen_limits(limits_path),
        evaluation_set_sha256="c" * 64,
        settings=SearchSettings(Aggregation.MAX, 5, 0.5),
        new_spec_version=new_spec_version,
        public_folder=tmp_path / "evaluation-results",
        private_folder=tmp_path / "data" / "evaluation",
        seed=0,
        expected_scenarios=len(NAMES),
    )


def same_ports(*colors: Color) -> Callable[[], Ports]:
    queue = list(colors or (Color.WHITE, Color.WHITE))

    def make() -> Ports:
        return ports(other_color=queue.pop(0))

    return make


def run(tmp_path: Path, make: Callable[[], Ports] | None = None, dirty: bool = False, new_spec_version: bool = False):
    return run_evaluation(
        request(tmp_path, new_spec_version),
        make or same_ports(),
        complete_collectors(git_dirty=lambda: dirty),
        ExperimentTracker(tmp_path / "data"),
    )


def recorded_runs(tmp_path: Path):
    client = MlflowClient(tracking_uri=tracking_uri(tmp_path / "data"), registry_uri=tracking_uri(tmp_path / "data"))
    experiment = client.get_experiment_by_name("argos")
    assert experiment is not None
    return client.search_runs([experiment.experiment_id])


def test_a_clean_run_publishes_the_summary_named_after_the_commit(tmp_path: Path) -> None:
    outcome = run(tmp_path)

    assert outcome.summary_path == tmp_path / "evaluation-results" / f"evaluation-{COMMIT[:12]}.json"
    document = json.loads(outcome.summary_path.read_text(encoding="utf-8"))
    assert document["run"]["publishable"] is True
    assert document["inputs"]["limits_sha256"] == load_frozen_limits(tmp_path / "limits.json").sha256
    assert document["inputs"]["evaluation_set_sha256"] == "c" * 64
    assert document["inputs"]["contract_version"] == "argos.vision.v1"
    assert [model["name"] for model in document["inputs"]["models"]] == ["rf-detr", "siglip2"]
    assert document["sample"]["scenarios"] == 2
    assert document["performance"]["frames_per_second"] == pytest.approx(2 * FRAMES / 0.8)
    assert document["reproducibility"] == {"identical": True, "differences": []}
    assert outcome.reproducible


def test_the_run_is_recorded_once_in_the_experiment_record_with_the_models_and_the_contract(tmp_path: Path) -> None:
    run(tmp_path)

    [recorded] = recorded_runs(tmp_path)
    assert recorded.data.tags["argos.run_type"] == "evaluation"
    assert recorded.data.tags["argos.contract_version"] == "argos.vision.v1"
    assert any(tag.startswith("argos.model.") for tag in recorded.data.tags)
    assert recorded.data.metrics["search_first.pt-BR"] == 2
    assert "frames_per_second" in recorded.data.metrics


def test_a_run_with_uncommitted_changes_is_kept_out_of_the_public_folder(tmp_path: Path) -> None:
    outcome = run(tmp_path, dirty=True)

    assert outcome.summary_path.parent == tmp_path / "data" / "evaluation"
    assert outcome.summary_path.name.endswith("-not-publishable.json")
    assert not (tmp_path / "evaluation-results").exists()


def test_two_executions_that_disagree_register_the_difference_and_publish_the_first_one(tmp_path: Path) -> None:
    outcome = run(tmp_path, same_ports(Color.WHITE, Color.GRAY))

    document = json.loads(outcome.summary_path.read_text(encoding="utf-8"))
    assert not outcome.reproducible
    assert outcome.differences
    assert document["reproducibility"]["identical"] is False
    assert document["reproducibility"]["differences"] == list(outcome.differences)
    assert document["characteristics"]["color"]["accuracy"] == 1.0


def test_the_models_are_loaded_again_for_each_of_the_two_executions(tmp_path: Path) -> None:
    built: list[int] = []

    def make() -> Ports:
        built.append(1)
        return ports()

    run(tmp_path, make)

    assert len(built) == 2


def test_other_limits_after_a_published_run_stop_everything_before_any_model_is_loaded(tmp_path: Path) -> None:
    run(tmp_path)
    base = request(tmp_path)
    changed = limits_document()
    changed["limits"]["cargo_confidence"]["value"] = 0.9
    (tmp_path / "limits.json").write_text(json.dumps(changed), encoding="utf-8")
    built: list[int] = []

    def make() -> Ports:
        built.append(1)
        return ports()

    with pytest.raises(FrozenInputsError) as error:
        run_evaluation(
            replace(base, limits=load_frozen_limits(tmp_path / "limits.json")),
            make,
            complete_collectors(),
            ExperimentTracker(tmp_path / "data"),
        )

    assert error.value.code == "limits_changed_after_evaluation"
    assert built == []


def test_the_same_limits_and_the_same_commit_can_run_again_as_the_repeat(tmp_path: Path) -> None:
    run(tmp_path)

    second = run(tmp_path)

    assert second.reproducible
    assert len(recorded_runs(tmp_path)) == 2


def test_a_new_spec_version_is_marked_in_the_summary_and_lifts_the_lock(tmp_path: Path) -> None:
    run(tmp_path)
    changed = limits_document()
    changed["limits"]["cargo_confidence"]["value"] = 0.9
    base = request(tmp_path, new_spec_version=True)
    (tmp_path / "limits.json").write_text(json.dumps(changed), encoding="utf-8")
    renewed = replace(base, limits=load_frozen_limits(tmp_path / "limits.json"))

    outcome = run_evaluation(renewed, same_ports(), complete_collectors(), ExperimentTracker(tmp_path / "data"))

    assert json.loads(outcome.summary_path.read_text(encoding="utf-8"))["inputs"]["new_spec_version"] is True


def test_a_sample_plate_in_the_search_never_reaches_the_record_the_summary_or_the_log(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    searched: list[str] = []
    original = execution.search_phrase

    def with_plate(target: VehicleTruth, language: str) -> str:
        text = f"{original(target, language)} placa {SAMPLE_PLATE}"
        searched.append(text)
        return text

    monkeypatch.setattr(execution, "search_phrase", with_plate)

    with capture_logs() as logs:
        outcome = run(tmp_path)

    assert searched
    assert all(parse_query(text).requested.license_plate is not None for text in searched)
    assert SAMPLE_PLATE not in outcome.summary_path.read_text(encoding="utf-8")
    assert SAMPLE_PLATE not in json.dumps(logs, default=str)
    assert SAMPLE_PLATE.lower() not in json.dumps(logs, default=str).lower()
    for path in (tmp_path / "data").rglob("*"):
        if path.is_file():
            assert SAMPLE_PLATE.encode() not in path.read_bytes(), path.name


def test_the_log_tells_how_the_run_went_without_any_search_text(tmp_path: Path) -> None:
    with capture_logs() as logs:
        run(tmp_path)

    events = [entry["event"] for entry in logs]
    assert events[0] == "evaluation_started"
    assert events[-1] == "evaluation_finished"
    assert events.count("execution_finished") == 2
    assert all("text" not in entry and "phrase" not in entry for entry in logs)
