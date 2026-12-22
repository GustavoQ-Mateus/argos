import sqlite3
from collections.abc import Callable
from contextlib import closing
from pathlib import Path

import numpy as np
import pytest

from argos.vision.adapters.sqlite_index import SCHEMA_VERSION, IndexFileError, SqliteIndex
from argos.vision.domain.features import (
    BodyStyle,
    BoundingBox,
    Color,
    Feature,
    FeatureRegion,
    NotObservedReason,
    ObservedFeature,
    VehicleType,
)
from argos.vision.domain.passage import Passage, TrackedBox
from argos.vision.domain.records import IndexedPassage, IndexedVideo, ModelVersion
from argos.vision.domain.video import VideoInfo


def a_passage(passage_id: str = "cam-1-5", start: float = 2.0, regions: bool = False) -> IndexedPassage:
    region = (FeatureRegion(2.0, BoundingBox(1, 2, 3, 4), 0.5, "roof"),) if regions else ()
    features = (
        ObservedFeature.observed(Feature.VEHICLE_TYPE, VehicleType.CAR, 0.9),
        ObservedFeature.observed(Feature.BODY_STYLE, BodyStyle.SUV, 0.7),
        ObservedFeature.observed(Feature.COLOR, Color.GRAY, 0.8),
        ObservedFeature(Feature.CARGO, True, 0.6, None, region),
        ObservedFeature.not_observed(Feature.LICENSE_PLATE, NotObservedReason.NOT_SUPPORTED_YET),
        ObservedFeature.not_observed(Feature.MODEL, NotObservedReason.SMALL_IMAGE),
    )
    boxes = tuple(
        TrackedBox(index, start + index * 0.1, BoundingBox(10 + index, 20, 80, 50), 0.9) for index in range(3)
    )
    passage = Passage(passage_id, "cam", "5", start, start + 0.2, boxes, features)
    embeddings = np.arange(10, dtype=np.float32).reshape(2, 5)
    return IndexedPassage(passage, embeddings)


def a_video(*passages: IndexedPassage) -> IndexedVideo:
    video = VideoInfo("cam", "scenarios/val01/video.webm", 10.0, 1920, 1080, 60.0)
    models = (ModelVersion("detector", "1", "abc", "fp16"), ModelVersion("tracker", "2"))
    return IndexedVideo(video, models, passages)


def test_a_video_saved_in_the_index_comes_back_equal(tmp_path: Path) -> None:
    index = SqliteIndex(tmp_path / "cam.sqlite")
    index.save(a_video(a_passage()))

    [loaded] = index.load()

    assert loaded.video == VideoInfo("cam", "scenarios/val01/video.webm", 10.0, 1920, 1080, 60.0)
    assert loaded.models == (ModelVersion("detector", "1", "abc", "fp16"), ModelVersion("tracker", "2"))
    [entry] = loaded.passages
    original = a_passage()
    assert entry.passage.boxes == original.passage.boxes
    assert sorted(entry.passage.features, key=lambda item: item.feature.value) == sorted(
        original.passage.features, key=lambda item: item.feature.value
    )
    assert np.array_equal(entry.embeddings, original.embeddings)
    assert entry.passage.start_seconds == 2.0


def test_a_passage_without_embeddings_comes_back_without_them(tmp_path: Path) -> None:
    index = SqliteIndex(tmp_path / "cam.sqlite")
    bare = IndexedPassage(a_passage().passage, np.empty((0, 0), dtype=np.float32))
    index.save(a_video(bare))

    [loaded] = index.load()

    assert loaded.passages[0].embeddings.shape == (0, 0)


def test_the_boolean_cargo_keeps_its_value_when_false(tmp_path: Path) -> None:
    index = SqliteIndex(tmp_path / "cam.sqlite")
    original = a_passage()
    features = tuple(
        ObservedFeature.observed(Feature.CARGO, False, 0.7) if item.feature == Feature.CARGO else item
        for item in original.passage.features
    )
    passage = Passage("cam-1-5", "cam", "5", 2.0, 2.2, original.passage.boxes, features)
    index.save(a_video(IndexedPassage(passage, original.embeddings)))

    cargo = index.load()[0].passages[0].passage.feature(Feature.CARGO)

    assert cargo is not None
    assert cargo.value is False


def test_saving_the_same_camera_again_replaces_what_was_there(tmp_path: Path) -> None:
    index = SqliteIndex(tmp_path / "cam.sqlite")
    index.save(a_video(a_passage("first"), a_passage("second", start=5.0)))

    index.save(a_video(a_passage("third")))

    [loaded] = index.load()
    assert [entry.passage.passage_id for entry in loaded.passages] == ["third"]


def test_the_passages_come_in_time_order(tmp_path: Path) -> None:
    index = SqliteIndex(tmp_path / "cam.sqlite")
    index.save(a_video(a_passage("late", start=9.0), a_passage("early", start=1.0)))

    [loaded] = index.load()

    assert [entry.passage.passage_id for entry in loaded.passages] == ["early", "late"]


def test_the_schema_version_is_written_in_the_file(tmp_path: Path) -> None:
    path = tmp_path / "cam.sqlite"
    SqliteIndex(path).save(a_video(a_passage()))

    with sqlite3.connect(path) as connection:
        assert connection.execute("pragma user_version").fetchone()[0] == SCHEMA_VERSION


def test_a_file_with_another_schema_version_is_refused_and_left_alone(tmp_path: Path) -> None:
    path = tmp_path / "cam.sqlite"
    with sqlite3.connect(path) as connection:
        connection.execute(f"pragma user_version = {SCHEMA_VERSION + 1}")
    before = path.read_bytes()

    with pytest.raises(IndexFileError, match="schema version"):
        SqliteIndex(path).save(a_video(a_passage()))
    with pytest.raises(IndexFileError, match="schema version"):
        SqliteIndex(path).load()

    assert path.read_bytes() == before


def test_loading_a_missing_index_says_so(tmp_path: Path) -> None:
    with pytest.raises(IndexFileError, match="no index"):
        SqliteIndex(tmp_path / "missing.sqlite").load()


def test_a_feature_with_regions_is_refused_because_this_version_keeps_none(tmp_path: Path) -> None:
    index = SqliteIndex(tmp_path / "cam.sqlite")

    with pytest.raises(IndexFileError, match="regions"):
        index.save(a_video(a_passage(regions=True)))

    assert index.load() == ()


def test_a_failed_save_leaves_the_previous_content(tmp_path: Path) -> None:
    index = SqliteIndex(tmp_path / "cam.sqlite")
    index.save(a_video(a_passage("kept")))

    with pytest.raises(IndexFileError):
        index.save(a_video(a_passage("new"), a_passage("bad", regions=True)))

    [loaded] = index.load()
    assert [entry.passage.passage_id for entry in loaded.passages] == ["kept"]


def test_text_that_looks_like_sql_is_stored_as_text(tmp_path: Path) -> None:
    index = SqliteIndex(tmp_path / "cam.sqlite")
    video = a_video(a_passage("x'; drop table passages; --"))

    index.save(video)

    assert index.load()[0].passages[0].passage.passage_id == "x'; drop table passages; --"


def not_a_database(path: Path) -> None:
    path.write_bytes(b"this is not a database " * 200)


def database_without_tables(path: Path) -> None:
    with closing(sqlite3.connect(path)) as connection:
        connection.execute(f"pragma user_version = {SCHEMA_VERSION}")


@pytest.mark.parametrize("damage", [not_a_database, database_without_tables])
def test_a_damaged_index_is_refused_as_an_index_error(tmp_path: Path, damage: Callable[[Path], None]) -> None:
    path = tmp_path / "cam.sqlite"
    damage(path)

    with pytest.raises(IndexFileError, match=r"cam\.sqlite"):
        SqliteIndex(path).load()
    with pytest.raises(IndexFileError, match=r"cam\.sqlite"):
        SqliteIndex(path).save(a_video(a_passage()))

    path.unlink()
