import json
from pathlib import Path

import pytest

from argos.evaluation.validation.plan import PLAN_FILE, PlanError, load_plan
from argos.vision.domain.features import Feature

PIPELINE_THRESHOLD = 0.5
LIMITS_FILE = PLAN_FILE.with_name("limits.json")


def test_the_plan_of_the_repository_is_read_with_its_grids() -> None:
    plan = load_plan()

    assert plan.scenarios == tuple(f"val0{number}" for number in range(1, 9))
    assert plan.sizes == ("nano", "small", "medium")
    assert plan.precisions == ("fp16", "fp32")
    assert plan.trackers == ("ocsort", "bytetrack")
    assert plan.pipeline_threshold == PIPELINE_THRESHOLD
    assert plan.score_floor == 0.05
    assert len(plan.close_delays) * len(plan.minimum_frames) == 12
    assert len(plan.border_margins) * len(plan.crop_widths) * len(plan.crop_intervals) == 48
    assert plan.confidence_grid[0] == 0.3
    assert plan.minimum_frames_per_second == 10
    assert plan.maximum_memory_gigabytes == 7


def test_the_phrases_of_the_observer_are_the_candidates_chosen_in_the_limits_file() -> None:
    pytest.importorskip("transformers")
    from argos.vision.adapters.siglip_observer import PHRASES

    chosen = json.loads(LIMITS_FILE.read_text(encoding="utf-8"))["models"]["phrase_candidates"]
    candidates = load_plan().phrases

    for feature in (Feature.BODY_STYLE, Feature.COLOR, Feature.CARGO):
        assert candidates.phrases(feature, chosen[feature.value]) == PHRASES[feature]


def test_the_colour_template_is_filled_with_every_colour_in_order() -> None:
    phrases = load_plan().phrases.phrases(Feature.COLOR, 1)

    assert phrases[0] == "a black car"
    assert len(phrases) == 10


def test_every_feature_has_more_than_one_candidate() -> None:
    plan = load_plan()

    assert all(plan.phrases.count(feature) >= 2 for feature in (Feature.BODY_STYLE, Feature.COLOR, Feature.CARGO))


def test_a_plan_that_is_not_pre_registered_is_refused(tmp_path: Path) -> None:
    document = json.loads(PLAN_FILE.read_text(encoding="utf-8"))
    document["status"] = "draft"
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(document), encoding="utf-8")

    with pytest.raises(PlanError) as caught:
        load_plan(path)

    assert caught.value.code == "not_pre_registered"


def test_a_candidate_with_the_wrong_number_of_phrases_is_refused(tmp_path: Path) -> None:
    document = json.loads(PLAN_FILE.read_text(encoding="utf-8"))
    document["phrases_candidates"]["cargo"][1] = ["only one"]
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(document), encoding="utf-8")

    with pytest.raises(PlanError) as caught:
        load_plan(path)

    assert caught.value.code == "phrases_of_cargo"
