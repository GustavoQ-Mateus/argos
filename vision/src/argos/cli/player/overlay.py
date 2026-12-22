from dataclasses import dataclass

from argos.cli.notice import PRODUCT_NOTICE
from argos.cli.player.geometry import Geometry, to_window, video_rectangle
from argos.cli.player.selection import PlayerComparison, Selection, Traits
from argos.cli.player.style import ENTRANCE_SECONDS
from argos.cli.player.timeline import activity_columns, box_for_frame, clock
from argos.cli.texts import feature_name, text, value_name
from argos.matching.domain.comparison import Outcome
from argos.vision import BodyStyle, BoundingBox, Color, Feature, VehicleType

PERCENT = 100
FEATURE_ICONS = {
    Feature.VEHICLE_TYPE: "car",
    Feature.BODY_STYLE: "car",
    Feature.COLOR: "palette",
    Feature.CARGO: "package",
}
DEFAULT_ICON = "scan-search"


@dataclass(frozen=True, slots=True)
class BoxMark:
    box: BoundingBox
    label: str
    suspect: bool


@dataclass(frozen=True, slots=True)
class LiveEntry:
    label: str
    since: str
    suspect: bool


@dataclass(frozen=True, slots=True)
class FeatureRow:
    icon: str
    label: str
    value: str
    percent: str
    outcome: Outcome


@dataclass(frozen=True, slots=True)
class Alert:
    title: str
    subtitle: str
    report_label: str
    report_text: str
    confidence_label: str
    confidence_value: str
    confidence_fraction: float
    rows: tuple[FeatureRow, ...]
    since: str
    passage_id: str


@dataclass(frozen=True, slots=True)
class Decor:
    camera: str
    demo: str
    timeline: str
    legend: str
    live: str
    more: str
    notice: str
    duration: float
    columns: tuple[tuple[int, bool], ...]


@dataclass(frozen=True, slots=True)
class Scene:
    marks: tuple[BoxMark, ...]
    live: tuple[LiveEntry, ...]
    alert: Alert | None
    entering: float
    clock: str
    seconds: float


def capital(content: str) -> str:
    return content[:1].upper() + content[1:]


def percent(confidence: float) -> int:
    return round(confidence * PERCENT)


class SceneBuilder:
    def __init__(self, selection: Selection, language: str, geometry: Geometry) -> None:
        self._selection = selection
        self._language = language
        self._video = video_rectangle(geometry.video_area, selection.frame_size)
        self._first_frame = min((box.frame_index for box in selection.boxes), default=None)
        self._suspect_label = self.suspect_label()
        self._others = tuple((other, self.other_label(other.traits)) for other in selection.others)
        self._rows = tuple(self.row_of(comparison) for comparison in selection.comparisons)

    def decor(self) -> Decor:
        selection = self._selection
        language = self._language
        last = max([selection.end_seconds, *(other.end_seconds for other in selection.others)])
        duration = selection.duration_seconds or last
        passages = [(other.start_seconds, other.end_seconds) for other in selection.others]
        passages.append((selection.start_seconds, selection.end_seconds))
        return Decor(
            text(language, "player.camera").format(camera=selection.camera_id),
            text(language, "player.demo"),
            text(language, "player.timeline"),
            text(language, "player.suspect"),
            text(language, "player.live"),
            text(language, "player.more"),
            text(language, PRODUCT_NOTICE),
            duration,
            activity_columns(passages, (selection.start_seconds, selection.end_seconds), duration),
        )

    def at(self, frame_index: int) -> Scene:
        selection = self._selection
        seconds = frame_index / selection.frames_per_second
        tracked = box_for_frame(selection.boxes, frame_index)
        marks: list[BoxMark] = []
        waiting: list[tuple[float, LiveEntry]] = []
        for other, label in self._others:
            found = other.track.get(frame_index)
            if found is not None:
                marks.append(BoxMark(self.window_box(found.box), label, False))
                waiting.append((other.start_seconds, LiveEntry(label, self.since(other.start_seconds), False)))
        live = [entry for _, entry in sorted(waiting, key=lambda item: item[0])]
        if tracked is not None:
            marks.append(BoxMark(self.window_box(tracked.box), self._suspect_label, True))
            live.insert(0, LiveEntry(self._suspect_label, self.since(selection.start_seconds), True))
        appeared = self._first_frame is not None and frame_index >= self._first_frame
        alert = self.alert(tracked is not None) if appeared else None
        entering = 1.0
        if appeared and self._first_frame is not None:
            entering = min(1.0, (frame_index - self._first_frame) / (ENTRANCE_SECONDS * selection.frames_per_second))
        return Scene(tuple(marks), tuple(live), alert, entering, clock(seconds), seconds)

    def window_box(self, box: BoundingBox) -> BoundingBox:
        return to_window(box, self._selection.frame_size, self._video)

    def since(self, seconds: float) -> str:
        return text(self._language, "player.since").format(time=clock(seconds))

    def alert(self, here: bool) -> Alert:
        selection = self._selection
        language = self._language
        start = clock(selection.start_seconds)
        since = (
            text(language, "player.from_time").format(time=start)
            if here
            else text(language, "player.time_range").format(start=start, end=clock(selection.end_seconds))
        )
        return Alert(
            text(language, "player.title"),
            text(language, "player.subtitle"),
            text(language, "player.report"),
            selection.query_text,
            text(language, "player.confidence_label"),
            f"{percent(selection.confidence)}%",
            min(max(selection.confidence, 0.0), 1.0),
            self._rows,
            since,
            selection.passage_id,
        )

    def row_of(self, comparison: PlayerComparison) -> FeatureRow:
        language = self._language
        label = capital(feature_name(language, comparison.feature))
        icon = FEATURE_ICONS.get(comparison.feature, DEFAULT_ICON)
        if comparison.outcome == Outcome.NOT_OBSERVED:
            return FeatureRow(icon, label, text(language, "player.unconfirmed"), "", comparison.outcome)
        if comparison.outcome == Outcome.MISMATCHED:
            label = f"{label} \u00b7 {text(language, 'player.differs')}"
        shown = f"{percent(comparison.confidence)}%" if comparison.confidence is not None else ""
        value = capital(value_name(language, comparison.observed)) if comparison.observed is not None else ""
        return FeatureRow(icon, label, value, shown, comparison.outcome)

    def suspect_label(self) -> str:
        traits = self._selection.traits
        return self.label_of(traits.body_style or traits.vehicle_type, traits.color)

    def other_label(self, traits: Traits) -> str:
        return self.label_of(traits.vehicle_type, traits.color) if traits.vehicle_type is not None else ""

    def label_of(self, kind: VehicleType | BodyStyle | None, color: Color | None) -> str:
        if kind is None:
            return ""
        shown = value_name(self._language, kind)
        if color is None:
            return capital(shown)
        pair = text(self._language, "player.other_label").format(type=shown, color=self.color_for(kind, color))
        return capital(pair)

    def color_for(self, kind: VehicleType | BodyStyle, color: Color) -> str:
        if kind.value in text(self._language, "player.feminine_kinds").split():
            return text(self._language, f"value.{color.value}.feminine")
        return value_name(self._language, color)
