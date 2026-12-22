import numpy as np
import pytest

from argos.matching.domain.search import Aggregation, SearchError, SearchParameters, search
from argos.vision import (
    BodyStyle,
    Color,
    Feature,
    IndexedPassage,
    IndexedVideo,
    ModelVersion,
    ObservedFeature,
    Passage,
    VehicleType,
    VideoInfo,
)

TEXT_MODEL = ModelVersion("siglip2", "base-256", "a" * 64, "fp16")
DETECTOR = ModelVersion("rf-detr", "nano", "b" * 64, "fp16")
PARAMETERS = SearchParameters(Aggregation.MAX, None)


class FakeEncoder:
    def __init__(self, vector: list[float], version: ModelVersion = TEXT_MODEL) -> None:
        self.version = version
        self.vector = np.array(vector, dtype=np.float32)
        self.texts: list[str] = []

    def encode(self, text: str) -> np.ndarray:
        self.texts.append(text)
        return self.vector


class FakeSource:
    def __init__(self, *videos: IndexedVideo) -> None:
        self.videos = videos

    def load(self) -> tuple[IndexedVideo, ...]:
        return self.videos


def seen(feature: Feature, value: VehicleType | BodyStyle | Color | bool) -> ObservedFeature:
    return ObservedFeature.observed(feature, value, 0.9)


def passage(name: str, body: BodyStyle, color: Color, camera: str = "camera-0") -> Passage:
    features = (
        seen(Feature.VEHICLE_TYPE, VehicleType.CAR),
        seen(Feature.BODY_STYLE, body),
        seen(Feature.COLOR, color),
    )
    return Passage(f"{camera}-{name}", camera, name, 0.0, 5.0, (), features)


def video(
    camera: str, *entries: tuple[Passage, list[list[float]]], models: tuple[ModelVersion, ...] = ()
) -> IndexedVideo:
    info = VideoInfo(camera, f"scenarios/{camera}/video.webm", 10.0, 1920, 1080, 60.0)
    indexed = tuple(IndexedPassage(item, np.array(rows, dtype=np.float32)) for item, rows in entries)
    return IndexedVideo(info, models or (DETECTOR, TEXT_MODEL), indexed)


def order(
    text: str, encoder: FakeEncoder, *sources: FakeSource, parameters: SearchParameters = PARAMETERS
) -> list[str]:
    outcome = search(text, sources, encoder, parameters)
    return [candidate.passage.track_id for candidate in outcome.candidates]


def test_the_candidates_come_ordered_by_the_features_that_matched() -> None:
    source = FakeSource(
        video(
            "camera-0",
            (passage("white", BodyStyle.SUV, Color.WHITE), [[1.0, 0.0]]),
            (passage("gray", BodyStyle.SUV, Color.GRAY), [[1.0, 0.0]]),
        )
    )

    assert order("a gray SUV", FakeEncoder([1.0, 0.0]), source) == ["gray", "white"]


def test_the_text_sent_to_the_encoder_has_the_plate_masked() -> None:
    encoder = FakeEncoder([1.0, 0.0])
    source = FakeSource(video("camera-0", (passage("a", BodyStyle.SUV, Color.GRAY), [[1.0, 0.0]])))

    outcome = search("gray SUV plate ABC1D23", [source], encoder, PARAMETERS)

    assert encoder.texts == [outcome.parsed.masked_text]
    assert "ABC1D23" not in encoder.texts[0]
    assert "ABC1D23" not in repr(outcome)


def test_similarity_only_breaks_ties_between_candidates_with_the_same_matches() -> None:
    source = FakeSource(
        video(
            "camera-0",
            (passage("far", BodyStyle.SUV, Color.GRAY), [[0.0, 1.0]]),
            (passage("near", BodyStyle.SUV, Color.GRAY), [[1.0, 0.0]]),
        )
    )

    assert order("gray SUV", FakeEncoder([1.0, 0.0]), source) == ["near", "far"]


def test_one_more_match_wins_over_any_similarity() -> None:
    source = FakeSource(
        video(
            "camera-0",
            (passage("looks-alike", BodyStyle.SUV, Color.WHITE), [[1.0, 0.0]]),
            (passage("matches", BodyStyle.SUV, Color.GRAY), [[0.0, 1.0]]),
        )
    )

    assert order("gray SUV", FakeEncoder([1.0, 0.0]), source) == ["matches", "looks-alike"]


def test_the_similarity_of_a_passage_is_the_best_of_its_crops_by_default() -> None:
    source = FakeSource(video("camera-0", (passage("a", BodyStyle.SUV, Color.GRAY), [[0.0, 1.0], [1.0, 0.0]])))

    outcome = search("gray SUV", [source], FakeEncoder([1.0, 0.0]), SearchParameters(Aggregation.MAX, None))

    assert outcome.candidates[0].similarity == pytest.approx(1.0)


def test_the_mean_of_the_crops_is_used_when_the_parameter_says_so() -> None:
    source = FakeSource(video("camera-0", (passage("a", BodyStyle.SUV, Color.GRAY), [[0.0, 1.0], [1.0, 0.0]])))

    outcome = search("gray SUV", [source], FakeEncoder([1.0, 0.0]), SearchParameters(Aggregation.MEAN, None))

    assert outcome.candidates[0].similarity == pytest.approx(0.5)


def test_the_similarity_does_not_depend_on_the_length_of_the_vectors() -> None:
    source = FakeSource(video("camera-0", (passage("a", BodyStyle.SUV, Color.GRAY), [[3.0, 0.0]])))

    outcome = search("gray SUV", [source], FakeEncoder([10.0, 0.0]), PARAMETERS)

    assert outcome.candidates[0].similarity == pytest.approx(1.0)


def test_a_text_with_nothing_but_a_plate_does_not_call_the_encoder() -> None:
    encoder = FakeEncoder([1.0, 0.0])
    source = FakeSource(video("camera-0", (passage("a", BodyStyle.SUV, Color.GRAY), [[1.0, 0.0]])))

    outcome = search("ABC1D23", [source], encoder, PARAMETERS)

    assert encoder.texts == []
    assert outcome.candidates[0].similarity is None


def test_a_passage_without_crops_has_no_similarity() -> None:
    source = FakeSource(video("camera-0", (passage("a", BodyStyle.SUV, Color.GRAY), np.empty((0, 2)).tolist())))

    outcome = search("gray SUV", [source], FakeEncoder([1.0, 0.0]), PARAMETERS)

    assert outcome.candidates[0].similarity is None


def test_the_limit_cuts_the_list_after_the_ranking_and_keeps_the_positions() -> None:
    source = FakeSource(
        video(
            "camera-0",
            (passage("white", BodyStyle.SUV, Color.WHITE), [[1.0, 0.0]]),
            (passage("gray", BodyStyle.SUV, Color.GRAY), [[1.0, 0.0]]),
            (passage("blue", BodyStyle.SUV, Color.BLUE), [[1.0, 0.0]]),
        )
    )

    outcome = search("a gray SUV", [source], FakeEncoder([1.0, 0.0]), SearchParameters(Aggregation.MAX, 2))

    assert [(item.position, item.passage.track_id) for item in outcome.candidates] == [(1, "gray"), (2, "blue")]


def test_the_search_reads_every_source_and_reports_the_videos_and_models_once() -> None:
    first = FakeSource(video("camera-0", (passage("a", BodyStyle.SUV, Color.GRAY, "camera-0"), [[1.0, 0.0]])))
    second = FakeSource(video("camera-1", (passage("b", BodyStyle.SUV, Color.GRAY, "camera-1"), [[1.0, 0.0]])))

    outcome = search("gray SUV", [first, second], FakeEncoder([1.0, 0.0]), PARAMETERS)

    assert {item.passage.camera_id for item in outcome.candidates} == {"camera-0", "camera-1"}
    assert [item.camera_id for item in outcome.videos] == ["camera-0", "camera-1"]
    assert outcome.models == (DETECTOR, TEXT_MODEL)


def test_the_text_that_was_not_understood_is_returned_as_written() -> None:
    source = FakeSource(video("camera-0", (passage("a", BodyStyle.SUV, Color.GRAY), [[1.0, 0.0]])))

    outcome = search("gray SUV with zorblax", [source], FakeEncoder([1.0, 0.0]), PARAMETERS)

    assert outcome.parsed.unrecognized == ("zorblax",)


def test_an_index_made_with_another_text_model_is_refused() -> None:
    other = ModelVersion("siglip2", "base-256", "c" * 64, "fp16")
    source = FakeSource(
        video("camera-0", (passage("a", BodyStyle.SUV, Color.GRAY), [[1.0, 0.0]]), models=(DETECTOR, other))
    )

    with pytest.raises(SearchError, match="another text model"):
        search("gray SUV", [source], FakeEncoder([1.0, 0.0]), PARAMETERS)


def test_an_index_without_the_text_model_is_refused() -> None:
    source = FakeSource(video("camera-0", (passage("a", BodyStyle.SUV, Color.GRAY), [[1.0, 0.0]]), models=(DETECTOR,)))

    with pytest.raises(SearchError, match="another text model"):
        search("gray SUV", [source], FakeEncoder([1.0, 0.0]), PARAMETERS)


def test_the_precision_of_the_model_does_not_make_an_index_incompatible() -> None:
    other_precision = ModelVersion("siglip2", "base-256", "a" * 64, "fp32")
    source = FakeSource(
        video("camera-0", (passage("a", BodyStyle.SUV, Color.GRAY), [[1.0, 0.0]]), models=(DETECTOR, other_precision))
    )

    assert order("gray SUV", FakeEncoder([1.0, 0.0]), source) == ["a"]


def test_vectors_of_different_sizes_are_refused() -> None:
    source = FakeSource(video("camera-0", (passage("a", BodyStyle.SUV, Color.GRAY), [[1.0, 0.0, 0.0]])))

    with pytest.raises(SearchError, match="size"):
        search("gray SUV", [source], FakeEncoder([1.0, 0.0]), PARAMETERS)


def test_the_same_passage_in_two_sources_is_refused() -> None:
    first = FakeSource(video("camera-0", (passage("a", BodyStyle.SUV, Color.GRAY), [[1.0, 0.0]])))
    second = FakeSource(video("camera-1", (passage("a", BodyStyle.SUV, Color.GRAY), [[1.0, 0.0]])))

    with pytest.raises(SearchError, match="twice"):
        search("gray SUV", [first, second], FakeEncoder([1.0, 0.0]), PARAMETERS)


def test_two_indexes_of_the_same_camera_are_refused_and_say_how_to_pick_one() -> None:
    first = FakeSource(video("camera-0", (passage("a", BodyStyle.SUV, Color.GRAY), [[1.0, 0.0]])))
    second = FakeSource(video("camera-0", (passage("b", BodyStyle.SUV, Color.GRAY), [[1.0, 0.0]])))

    with pytest.raises(SearchError, match=r"camera-0.*--index"):
        search("gray SUV", [first, second], FakeEncoder([1.0, 0.0]), PARAMETERS)


def test_no_source_gives_no_candidates() -> None:
    outcome = search("gray SUV", [], FakeEncoder([1.0, 0.0]), PARAMETERS)

    assert outcome.candidates == ()
    assert outcome.parsed.requested.color == Color.GRAY


def test_a_limit_below_one_is_refused() -> None:
    with pytest.raises(SearchError, match="limit"):
        search("gray SUV", [], FakeEncoder([1.0, 0.0]), SearchParameters(Aggregation.MAX, 0))


@pytest.mark.parametrize(("text_vector", "crops"), [([0.0, 0.0], [[1.0, 0.0]]), ([1.0, 0.0], [[0.0, 0.0]])])
def test_a_vector_with_no_length_is_refused_instead_of_ranking_by_nan(
    text_vector: list[float], crops: list[list[float]]
) -> None:
    source = FakeSource(video("camera-0", (passage("a", BodyStyle.SUV, Color.GRAY), crops)))

    with pytest.raises(SearchError, match="no length"):
        search("gray SUV", [source], FakeEncoder(text_vector), PARAMETERS)
