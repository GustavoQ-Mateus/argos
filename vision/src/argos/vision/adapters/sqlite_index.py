import sqlite3
from collections.abc import Generator
from contextlib import closing, contextmanager
from pathlib import Path

import numpy as np

from argos.vision.domain.features import (
    BodyStyle,
    BoundingBox,
    Color,
    Feature,
    FeatureValue,
    NotObservedReason,
    ObservedFeature,
    VehicleType,
)
from argos.vision.domain.passage import Passage, TrackedBox
from argos.vision.domain.records import IndexedPassage, IndexedVideo, ModelVersion
from argos.vision.domain.video import VideoInfo

SCHEMA_VERSION = 1
BUSY_TIMEOUT_SECONDS = 10.0
SCHEMA = """
create table if not exists videos (
    camera_id text not null primary key,
    path text not null,
    frames_per_second real not null check (frames_per_second > 0),
    width integer not null check (width > 0),
    height integer not null check (height > 0),
    duration_seconds real not null check (duration_seconds > 0)
);
create table if not exists models (
    camera_id text not null references videos (camera_id) on delete cascade,
    position integer not null,
    name text not null,
    version text not null,
    sha256 text,
    precision text,
    primary key (camera_id, position)
);
create table if not exists passages (
    passage_id text not null primary key,
    camera_id text not null references videos (camera_id) on delete cascade,
    track_id text not null,
    start_seconds real not null,
    end_seconds real not null check (end_seconds >= start_seconds),
    embedding_count integer not null check (embedding_count >= 0),
    embedding_size integer not null check (embedding_size >= 0),
    embeddings blob not null
);
create index if not exists passages_by_camera_and_time on passages (camera_id, start_seconds);
create table if not exists boxes (
    passage_id text not null references passages (passage_id) on delete cascade,
    frame_index integer not null,
    time_seconds real not null,
    box_left real not null,
    box_top real not null,
    box_width real not null check (box_width >= 0),
    box_height real not null check (box_height >= 0),
    confidence real not null check (confidence between 0 and 1),
    primary key (passage_id, frame_index)
);
create table if not exists features (
    passage_id text not null references passages (passage_id) on delete cascade,
    feature text not null,
    value_kind text,
    value text,
    confidence real check (confidence between 0 and 1),
    not_observed_reason text,
    primary key (passage_id, feature),
    check ((value is null) != (not_observed_reason is null))
);
"""


class IndexFileError(Exception):
    pass


class SqliteIndex:
    def __init__(self, path: Path) -> None:
        self._path = path

    def save(self, indexed: IndexedVideo) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection, connection:
            camera_id = indexed.video.camera_id
            connection.execute("delete from videos where camera_id = ?", (camera_id,))
            self._insert_video(connection, indexed)
            for position, model in enumerate(indexed.models):
                connection.execute(
                    "insert into models (camera_id, position, name, version, sha256, precision) "
                    "values (?, ?, ?, ?, ?, ?)",
                    (camera_id, position, model.name, model.version, model.sha256, model.precision),
                )
            for entry in indexed.passages:
                self._insert_passage(connection, entry)

    def load(self) -> tuple[IndexedVideo, ...]:
        if not self._path.is_file():
            raise IndexFileError(f"there is no index at {self._path.name}")
        with self._connect() as connection:
            rows = connection.execute(
                "select camera_id, path, frames_per_second, width, height, duration_seconds from videos "
                "order by camera_id"
            ).fetchall()
            return tuple(self._load_video(connection, VideoInfo(*row)) for row in rows)

    @contextmanager
    def _connect(self) -> Generator[sqlite3.Connection]:
        try:
            with closing(sqlite3.connect(self._path, timeout=BUSY_TIMEOUT_SECONDS)) as connection:
                connection.execute("pragma foreign_keys = on")
                self._check_version(connection)
                yield connection
        except sqlite3.Error as error:
            raise IndexFileError(f"{self._path.name} could not be read or written as an index: {error}") from error

    def _check_version(self, connection: sqlite3.Connection) -> None:
        found = int(connection.execute("pragma user_version").fetchone()[0])
        if found == SCHEMA_VERSION:
            return
        if found != 0:
            raise IndexFileError(
                f"{self._path.name} has the schema version {found}, and this one reads {SCHEMA_VERSION}"
            )
        connection.executescript(SCHEMA)
        connection.execute(f"pragma user_version = {SCHEMA_VERSION}")

    @staticmethod
    def _insert_video(connection: sqlite3.Connection, indexed: IndexedVideo) -> None:
        video = indexed.video
        connection.execute(
            "insert into videos (camera_id, path, frames_per_second, width, height, duration_seconds) "
            "values (?, ?, ?, ?, ?, ?)",
            (video.camera_id, video.path, video.frames_per_second, video.width, video.height, video.duration_seconds),
        )

    @staticmethod
    def _insert_passage(connection: sqlite3.Connection, entry: IndexedPassage) -> None:
        passage = entry.passage
        count, size = entry.embeddings.shape if entry.embeddings.size else (0, 0)
        connection.execute(
            "insert into passages (passage_id, camera_id, track_id, start_seconds, end_seconds, embedding_count, "
            "embedding_size, embeddings) values (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                passage.passage_id,
                passage.camera_id,
                passage.track_id,
                passage.start_seconds,
                passage.end_seconds,
                count,
                size,
                entry.embeddings.astype(np.float32).tobytes(),
            ),
        )
        connection.executemany(
            "insert into boxes (passage_id, frame_index, time_seconds, box_left, box_top, box_width, box_height, "
            "confidence) values (?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    passage.passage_id,
                    tracked.frame_index,
                    tracked.time_seconds,
                    tracked.box.left,
                    tracked.box.top,
                    tracked.box.width,
                    tracked.box.height,
                    tracked.confidence,
                )
                for tracked in passage.boxes
            ],
        )
        connection.executemany(
            "insert into features (passage_id, feature, value_kind, value, confidence, not_observed_reason) "
            "values (?, ?, ?, ?, ?, ?)",
            [encode_feature(passage.passage_id, feature) for feature in passage.features],
        )

    @staticmethod
    def _load_video(connection: sqlite3.Connection, video: VideoInfo) -> IndexedVideo:
        models = connection.execute(
            "select name, version, sha256, precision from models where camera_id = ? order by position",
            (video.camera_id,),
        ).fetchall()
        passages = connection.execute(
            "select passage_id, track_id, start_seconds, end_seconds, embedding_count, embedding_size, embeddings "
            "from passages where camera_id = ? order by start_seconds, passage_id",
            (video.camera_id,),
        ).fetchall()
        return IndexedVideo(
            video,
            tuple(ModelVersion(*model) for model in models),
            tuple(SqliteIndex._load_passage(connection, video.camera_id, *row) for row in passages),
        )

    @staticmethod
    def _load_passage(
        connection: sqlite3.Connection,
        camera_id: str,
        passage_id: str,
        track_id: str,
        start_seconds: float,
        end_seconds: float,
        count: int,
        size: int,
        blob: bytes,
    ) -> IndexedPassage:
        boxes = connection.execute(
            "select frame_index, time_seconds, box_left, box_top, box_width, box_height, confidence from boxes "
            "where passage_id = ? order by frame_index",
            (passage_id,),
        ).fetchall()
        features = connection.execute(
            "select feature, value_kind, value, confidence, not_observed_reason from features "
            "where passage_id = ? order by feature",
            (passage_id,),
        ).fetchall()
        passage = Passage(
            passage_id,
            camera_id,
            track_id,
            start_seconds,
            end_seconds,
            tuple(TrackedBox(row[0], row[1], BoundingBox(row[2], row[3], row[4], row[5]), row[6]) for row in boxes),
            tuple(decode_feature(*row) for row in features),
        )
        embeddings = np.frombuffer(blob, dtype=np.float32).reshape(count, size).copy()
        return IndexedPassage(passage, embeddings)


def encode_feature(
    passage_id: str, feature: ObservedFeature
) -> tuple[str, str, str | None, str | None, float | None, str | None]:
    if feature.regions:
        raise IndexFileError("the index of this version keeps no feature regions")
    reason = feature.not_observed_reason.value if feature.not_observed_reason else None
    if feature.value is None:
        return passage_id, feature.feature.value, None, None, None, reason
    kind, text = encode_value(feature.value)
    return passage_id, feature.feature.value, kind, text, feature.confidence, None


def encode_value(value: FeatureValue) -> tuple[str, str]:
    if isinstance(value, bool):
        return "boolean", str(value).lower()
    if isinstance(value, VehicleType):
        return "vehicle_type", value.value
    if isinstance(value, BodyStyle):
        return "body_style", value.value
    if isinstance(value, Color):
        return "color", value.value
    return "text", value


def decode_feature(
    name: str, kind: str | None, value: str | None, confidence: float | None, reason: str | None
) -> ObservedFeature:
    feature = Feature(name)
    if value is None or kind is None:
        return ObservedFeature.not_observed(feature, NotObservedReason(reason))
    decoded: FeatureValue = {
        "vehicle_type": lambda: VehicleType(value),
        "body_style": lambda: BodyStyle(value),
        "color": lambda: Color(value),
        "boolean": lambda: value == "true",
        "text": lambda: value,
    }[kind]()
    return ObservedFeature.observed(feature, decoded, confidence if confidence is not None else 0.0)
