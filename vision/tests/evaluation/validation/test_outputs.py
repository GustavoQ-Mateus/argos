import json
import shutil
from pathlib import Path

import pytest
from tests.evaluation.validation.test_runner import HASHES, TRUTHS, Clock, ports_of

from argos.evaluation.validation.outputs import LIMITS_FILE, PROVISIONAL_FILE, SUMMARY_FILE, write_outputs
from argos.evaluation.validation.plan import load_plan
from argos.evaluation.validation.runner import Outcome, run_validation
from argos.vision.adapters.limits_file import resolve_limits

PLAN = load_plan()
VISION = Path(__file__).resolve().parents[3]
COMMIT = "c" * 40
VEHICLES = 28
WITH_CARGO = 0
PASS_LABEL = "refit on the chosen detector"


@pytest.fixture(scope="module")
def outcome(tmp_path_factory: pytest.TempPathFactory) -> Outcome:
    return run_validation(TRUTHS, HASHES, PLAN, ports_of(Clock(), []), tmp_path_factory.mktemp("cache"))


def written(outcome: Outcome, tmp_path: Path) -> tuple[Path, Path]:
    folder = tmp_path / "vision"
    folder.mkdir()
    shutil.copy(VISION / PROVISIONAL_FILE, folder / PROVISIONAL_FILE)
    results = folder / "validation-results"
    write_outputs(outcome, PLAN, folder, results, COMMIT, VEHICLES, WITH_CARGO, PASS_LABEL)
    return folder / LIMITS_FILE, results / SUMMARY_FILE


def test_the_limits_file_is_read_back_by_the_resolver_with_every_limit_filled(outcome: Outcome, tmp_path: Path) -> None:
    limits_path, _ = written(outcome, tmp_path)

    resolved = resolve_limits(limits_path, "ocsort", [])

    assert resolved.provisional is False
    assert resolved.limits == outcome.limits
    assert resolved.detection_threshold == PLAN.pipeline_threshold
    assert all(COMMIT[:12] in origin for name, origin in resolved.origins.items() if name in resolved.limits.__slots__)


def test_the_limits_file_names_the_chosen_models_and_phrases(outcome: Outcome, tmp_path: Path) -> None:
    limits_path, _ = written(outcome, tmp_path)

    models = json.loads(limits_path.read_text(encoding="utf-8"))["models"]

    assert models["detector_size"] == outcome.detector.size
    assert models["tracker"] == outcome.tracker.name
    assert set(models["phrases"]) == {"body_style", "color", "cargo"}


def test_the_summary_carries_aggregates_and_nothing_per_frame_or_per_plate(outcome: Outcome, tmp_path: Path) -> None:
    _, summary_path = written(outcome, tmp_path)

    text = summary_path.read_text(encoding="utf-8")
    summary = json.loads(text)

    assert summary["sample"] == {"scenarios": 8, "vehicles": VEHICLES, "vehicles_with_cargo": WITH_CARGO}
    assert len(summary["crops"]) == 48
    assert "plate" not in text.lower()
    assert len(text) < 200_000


def test_the_summary_has_the_groups_the_truth_counts_and_the_pass(outcome: Outcome, tmp_path: Path) -> None:
    _, summary_path = written(outcome, tmp_path)

    summary = json.loads(summary_path.read_text(encoding="utf-8"))

    assert summary["pass"] == PASS_LABEL
    assert set(summary["by_group"]["color"]) >= {"all", "day", "sunny", "car"}
    assert (
        summary["by_group"]["cargo"]["all"]["count"] == summary["by_group_without_confidence"]["cargo"]["all"]["count"]
    )
    assert "silver" in summary["by_truth"]["color"]


def test_the_origin_of_every_limit_names_the_pass(outcome: Outcome, tmp_path: Path) -> None:
    limits_path, _ = written(outcome, tmp_path)

    limits = json.loads(limits_path.read_text(encoding="utf-8"))["limits"]

    assert all(PASS_LABEL in entry["origin"] for entry in limits.values())
