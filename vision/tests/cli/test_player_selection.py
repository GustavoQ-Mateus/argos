import json
from pathlib import Path

import pytest
from google.protobuf import json_format

from argos.cli.player.selection import PlayerInputError, load_selection
from argos.contract.vision.v1 import vision_pb2
from argos.matching.domain.comparison import Outcome
from argos.vision import Feature, NotObservedReason


def result_with(*candidates: vision_pb2.Candidate) -> vision_pb2.SearchResult:
    return vision_pb2.SearchResult(
        contract_version="argos.vision.v1",
        videos=[
            vision_pb2.VideoInfo(
                camera_id="cam0", path="scenarios/val01/video.webm", frames_per_second=10.0, width=1920, height=1080
            ),
            vision_pb2.VideoInfo(
                camera_id="cam1", path="scenarios/val02/video.webm", frames_per_second=30.0, width=1280, height=720
            ),
        ],
        candidates=list(candidates),
    )


def candidate(position: int, camera: str = "cam0") -> vision_pb2.Candidate:
    boxes = [
        vision_pb2.TrackedBox(
            frame_index=index,
            time_seconds=index / 10,
            box=vision_pb2.BoundingBox(left=10 + index, top=20, width=100, height=60),
            confidence=0.9,
        )
        for index in (4, 5, 6)
    ]
    comparisons = [
        vision_pb2.Comparison(feature="FEATURE_COLOR", outcome="COMPARISON_OUTCOME_MATCHED", confidence=0.91),
        vision_pb2.Comparison(feature="FEATURE_CARGO", outcome="COMPARISON_OUTCOME_MISMATCHED", confidence=0.7),
        vision_pb2.Comparison(
            feature="FEATURE_LICENSE_PLATE",
            outcome="COMPARISON_OUTCOME_NOT_OBSERVED",
            not_observed_reason="NOT_OBSERVED_REASON_NOT_SUPPORTED_YET",
        ),
    ]
    passage = vision_pb2.Passage(
        passage_id=f"{camera}-p{position}", camera_id=camera, track_id=f"t{position}", boxes=boxes
    )
    return vision_pb2.Candidate(passage=passage, position=position, confidence=0.55, comparisons=comparisons)


def written(tmp_path: Path, result: vision_pb2.SearchResult) -> Path:
    path = tmp_path / "result.json"
    path.write_text(json_format.MessageToJson(result), encoding="utf-8")
    return path


def test_the_first_candidate_is_chosen_by_default_with_its_video_and_comparisons(tmp_path: Path) -> None:
    path = written(tmp_path, result_with(candidate(1), candidate(2)))

    selection = load_selection(path, 1)

    assert selection.passage_id == "cam0-p1"
    assert selection.camera_id == "cam0"
    assert selection.video_path == "scenarios/val01/video.webm"
    assert (selection.frames_per_second, selection.frame_size) == (10.0, (1920, 1080))
    assert selection.confidence == pytest.approx(0.55)
    assert [box.frame_index for box in selection.boxes] == [4, 5, 6]
    assert selection.boxes[0].box.left == 14


def test_the_position_picks_the_candidate_and_the_video_of_its_camera(tmp_path: Path) -> None:
    path = written(tmp_path, result_with(candidate(1), candidate(2, "cam1")))

    selection = load_selection(path, 2)

    assert selection.passage_id == "cam1-p2"
    assert selection.video_path == "scenarios/val02/video.webm"
    assert selection.frame_size == (1280, 720)


def test_the_comparisons_keep_their_feature_outcome_confidence_and_reason(tmp_path: Path) -> None:
    selection = load_selection(written(tmp_path, result_with(candidate(1))), 1)

    assert [(item.feature, item.outcome) for item in selection.comparisons] == [
        (Feature.COLOR, Outcome.MATCHED),
        (Feature.CARGO, Outcome.MISMATCHED),
        (Feature.LICENSE_PLATE, Outcome.NOT_OBSERVED),
    ]
    assert selection.comparisons[0].confidence == pytest.approx(0.91)
    assert selection.comparisons[1].reason is None
    assert selection.comparisons[2].confidence is None
    assert selection.comparisons[2].reason == NotObservedReason.NOT_SUPPORTED_YET


def test_a_position_that_is_not_in_the_result_is_refused(tmp_path: Path) -> None:
    path = written(tmp_path, result_with(candidate(1)))

    with pytest.raises(PlayerInputError, match="candidate 3"):
        load_selection(path, 3)


def test_a_candidate_whose_camera_has_no_video_is_refused(tmp_path: Path) -> None:
    path = written(tmp_path, result_with(candidate(1, "cam9")))

    with pytest.raises(PlayerInputError, match="video"):
        load_selection(path, 1)


@pytest.mark.parametrize("content", ["not json", "[]", json.dumps({"candidates": [{"position": "x"}]})])
def test_a_file_that_is_not_a_search_result_is_refused(tmp_path: Path, content: str) -> None:
    path = tmp_path / "result.json"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(PlayerInputError, match="search result"):
        load_selection(path, 1)


def test_a_missing_file_is_refused(tmp_path: Path) -> None:
    with pytest.raises(PlayerInputError, match="read"):
        load_selection(tmp_path / "nothing.json", 1)


def test_a_result_of_another_version_of_the_contract_is_refused(tmp_path: Path) -> None:
    result = result_with(candidate(1))
    result.contract_version = "argos.vision.v2"

    with pytest.raises(PlayerInputError, match="search result"):
        load_selection(written(tmp_path, result), 1)
