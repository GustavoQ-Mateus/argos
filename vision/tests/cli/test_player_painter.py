import tkinter

import pytest

from argos.cli.player.geometry import Geometry
from argos.cli.player.overlay import Alert, BoxMark, Decor, FeatureRow, LiveEntry, Scene
from argos.cli.player.painter import Painter, make_painter
from argos.cli.player.style import ALERT, hex_of
from argos.cli.player.toolbox import ALERT_TAG, LIVE_TAG, MARKS
from argos.matching.domain.comparison import Outcome
from argos.vision import BoundingBox

WINDOWS = [(1920, 1080), (1600, 900)]
FRAME = (1920, 1080)
MORE = "+{count}"
ROWS = (
    FeatureRow("car", "Body style", "SUV", "96%", Outcome.MATCHED),
    FeatureRow("palette", "Color", "Gray", "53%", Outcome.MATCHED),
    FeatureRow("package", "Roof cargo", "Not confirmed", "", Outcome.NOT_OBSERVED),
)


def decor() -> Decor:
    return Decor(
        "Camera cam0",
        "Demo",
        "Vehicles in view",
        "Suspect vehicle",
        "In view now",
        MORE,
        "Notice",
        10.0,
        ((1, False),) * 20,
    )


def alert(report: str = "gray SUV with roof cargo") -> Alert:
    return Alert(
        "Suspect vehicle detected",
        "Matches a report",
        "Report",
        report,
        "Confidence",
        "49%",
        0.49,
        ROWS,
        "Since 00:04",
        "p1",
    )


def live(count: int) -> tuple[LiveEntry, ...]:
    return tuple(LiveEntry(f"Car {index}", f"since 00:{index:02d}", index == 0) for index in range(count))


def scene(live_entries: tuple[LiveEntry, ...], with_alert: Alert | None, entering: float = 1.0) -> Scene:
    return Scene((), live_entries, with_alert, entering, "00:05", 5.0)


@pytest.fixture(params=WINDOWS)
def painter(root: tkinter.Tk, request: pytest.FixtureRequest) -> tuple[Painter, tkinter.Canvas, tuple[int, int]]:
    window: tuple[int, int] = request.param
    canvas = tkinter.Canvas(root, width=window[0], height=window[1])
    drawn = make_painter(root, canvas, window)
    drawn.prepare(decor(), FRAME, None)
    return drawn, canvas, window


def box_of(canvas: tkinter.Canvas, tag: str) -> tuple[int, int, int, int]:
    box = canvas.bbox(tag)
    assert box is not None
    return box


def bottom_of(canvas: tkinter.Canvas, tag: str) -> float:
    return box_of(canvas, tag)[3]


def hidden_items(canvas: tkinter.Canvas) -> list[int]:
    name = str(canvas)
    return [item for item in canvas.find_all() if str(canvas.tk.call(name, "itemcget", item, "-state")) == "hidden"]


def texts_of(canvas: tkinter.Canvas, tag: str) -> list[str]:
    name = str(canvas)
    items = [item for item in canvas.find_withtag(tag) if str(canvas.tk.call(name, "type", item)) == "text"]
    return [str(canvas.tk.call(name, "itemcget", item, "-text")) for item in items]


@pytest.mark.integration
def test_a_long_list_of_vehicles_never_goes_past_the_column(
    painter: tuple[Painter, tkinter.Canvas, tuple[int, int]],
) -> None:
    drawn, canvas, window = painter

    drawn.paint(scene(live(40), alert()))

    assert bottom_of(canvas, LIVE_TAG) <= Geometry(window).column.bottom


@pytest.mark.integration
def test_the_list_cut_by_the_height_says_how_many_vehicles_are_left_out(
    painter: tuple[Painter, tkinter.Canvas, tuple[int, int]],
) -> None:
    drawn, canvas, _ = painter

    drawn.paint(scene(live(40), alert()))

    assert any(content.startswith("+") for content in texts_of(canvas, LIVE_TAG))


@pytest.mark.integration
def test_before_the_suspect_appears_the_column_has_only_the_list(
    painter: tuple[Painter, tkinter.Canvas, tuple[int, int]],
) -> None:
    drawn, canvas, _ = painter

    drawn.paint(scene(live(3), None))

    assert canvas.find_withtag(ALERT_TAG) == ()
    assert canvas.find_withtag(LIVE_TAG)


@pytest.mark.integration
def test_the_alert_slides_down_to_its_place_while_it_enters_and_the_list_does_not_move(
    painter: tuple[Painter, tkinter.Canvas, tuple[int, int]],
) -> None:
    drawn, canvas, _ = painter
    drawn.paint(scene(live(3), alert(), 0.0))
    entering_top = box_of(canvas, ALERT_TAG)
    list_top = box_of(canvas, LIVE_TAG)

    drawn.paint(scene(live(3), alert(), 1.0))

    assert box_of(canvas, ALERT_TAG)[1] > entering_top[1]
    assert box_of(canvas, LIVE_TAG) == list_top


@pytest.mark.integration
def test_a_long_report_takes_at_most_one_more_line_than_a_short_one_and_stays_inside_the_column(
    painter: tuple[Painter, tkinter.Canvas, tuple[int, int]],
) -> None:
    drawn, canvas, window = painter
    drawn.paint(scene(live(2), alert()))
    short_bottom = bottom_of(canvas, ALERT_TAG)
    drawn.paint(scene(live(2), None))

    drawn.paint(scene(live(2), alert("very long report " * 30)))

    assert bottom_of(canvas, ALERT_TAG) - short_bottom <= Geometry(window).px(40)
    assert box_of(canvas, ALERT_TAG)[2] <= Geometry(window).column.right + 1


@pytest.mark.integration
def test_warming_up_leaves_no_trace_of_the_alert_the_list_or_the_marks(
    painter: tuple[Painter, tkinter.Canvas, tuple[int, int]],
) -> None:
    drawn, canvas, window = painter

    drawn.warm_up(scene(live(3), alert(), 0.4))

    assert canvas.find_withtag(ALERT_TAG) == ()
    assert canvas.find_withtag(LIVE_TAG) == ()
    drawn.paint(scene(live(3), None))
    assert canvas.find_withtag(ALERT_TAG) == ()
    assert box_of(canvas, LIVE_TAG)[1] < Geometry(window).column.top + Geometry(window).px(100)


@pytest.mark.integration
def test_warming_up_does_not_reveal_the_timeline_or_the_legend(
    painter: tuple[Painter, tkinter.Canvas, tuple[int, int]],
) -> None:
    drawn, canvas, _ = painter
    hidden_before = hidden_items(canvas)

    drawn.warm_up(scene(live(3), alert(), 0.4))

    assert hidden_items(canvas) == hidden_before
    assert hidden_before


def kinds_of(canvas: tkinter.Canvas, tag: str) -> list[tuple[str, str]]:
    name = str(canvas)
    return [
        (str(canvas.tk.call(name, "type", item)), str(canvas.tk.call(name, "itemcget", item, "-fill")))
        for item in canvas.find_withtag(tag)
    ]


@pytest.mark.integration
def test_every_box_is_drawn_before_every_label_and_the_label_of_the_suspect_is_the_last_thing(
    painter: tuple[Painter, tkinter.Canvas, tuple[int, int]],
) -> None:
    drawn, canvas, _ = painter
    marks = (
        BoxMark(BoundingBox(100, 300, 300, 200), "Car", False),
        BoxMark(BoundingBox(450, 300, 300, 200), "Truck", False),
        BoxMark(BoundingBox(800, 300, 300, 200), "SUV", True),
    )

    drawn.paint(Scene(marks, (), None, 1.0, "00:05", 5.0))

    items = kinds_of(canvas, MARKS)
    first_label = next(index for index, (kind, fill) in enumerate(items) if kind == "rectangle" and fill)
    assert all(kind == "line" or not fill for kind, fill in items[:first_label])
    assert sum(1 for kind, _ in items[:first_label] if kind == "rectangle") == 6
    assert items[-2] == ("rectangle", hex_of(ALERT))
    assert items[-1][0] == "text"
