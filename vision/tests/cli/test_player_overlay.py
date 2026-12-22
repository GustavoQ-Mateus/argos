import pytest

from argos.cli.notice import PRODUCT_NOTICE, message
from argos.cli.player.geometry import Geometry
from argos.cli.player.overlay import SceneBuilder
from argos.cli.player.selection import OtherPassage, PlayerComparison, Selection, Traits
from argos.cli.player.timeline import track_by_frame
from argos.matching.domain.comparison import Outcome
from argos.vision import BodyStyle, BoundingBox, Color, Feature, NotObservedReason, TrackedBox, VehicleType

FULL_HD = (1920, 1080)
FRAMES_PER_SECOND = 10.0
SUSPECT_FRAMES = (40, 41, 42, 43, 44, 45)


def tracked(index: int, left: float = 100) -> TrackedBox:
    return TrackedBox(index, index / FRAMES_PER_SECOND, BoundingBox(left + index, 200, 400, 300), 0.9)


def comparisons() -> tuple[PlayerComparison, ...]:
    return (
        PlayerComparison(Feature.BODY_STYLE, Outcome.MATCHED, 0.96, None, BodyStyle.SUV),
        PlayerComparison(Feature.COLOR, Outcome.MISMATCHED, 0.62, None, Color.RED),
        PlayerComparison(Feature.CARGO, Outcome.NOT_OBSERVED, None, NotObservedReason.LOW_CONFIDENCE),
    )


def other(
    passage_id: str, traits: Traits, frames: tuple[int, ...], start: float = 1.0, end: float = 9.0
) -> OtherPassage:
    return OtherPassage(passage_id, traits, start, end, track_by_frame(tuple(tracked(index, 900) for index in frames)))


def selection(others: tuple[OtherPassage, ...] = ()) -> Selection:
    return Selection(
        "scenarios/val01/video.webm",
        "cam0",
        FRAMES_PER_SECOND,
        FULL_HD,
        "cam0-p1",
        1,
        0.49,
        tuple(tracked(index) for index in SUSPECT_FRAMES),
        comparisons(),
        query_text="gray SUV with roof cargo",
        others=others,
        traits=Traits(VehicleType.CAR, BodyStyle.SUV, Color.GRAY),
        start_seconds=4.0,
        end_seconds=4.5,
        duration_seconds=10.0,
    )


def builder(language: str = "pt-BR", others: tuple[OtherPassage, ...] = ()) -> SceneBuilder:
    return SceneBuilder(selection(others), language, Geometry(FULL_HD))


def test_before_the_suspect_appears_there_is_no_alert_and_the_others_are_listed() -> None:
    others = (
        other("cam0-p2", Traits(VehicleType.TRUCK, None, Color.RED), (5,), start=2.0),
        other("cam0-p3", Traits(VehicleType.CAR, None, None), (5,), start=1.0),
    )

    scene = builder(others=others).at(5)

    assert scene.alert is None
    assert [entry.label for entry in scene.live] == ["Carro", "Caminhão vermelho"]
    assert [entry.since for entry in scene.live] == ["desde 00:01", "desde 00:02"]
    assert not any(mark.suspect for mark in scene.marks)


def test_each_other_vehicle_is_marked_with_its_type_and_color_and_only_the_type_when_the_color_was_not_seen() -> None:
    others = (
        other("a", Traits(VehicleType.CAR, None, Color.RED), (5,)),
        other("b", Traits(VehicleType.TRUCK, None, None), (5,)),
        other("c", Traits(None, None, Color.RED), (5,)),
    )

    portuguese = builder("pt-BR", others).at(5).marks
    english = builder("en", others).at(5).marks

    assert [mark.label for mark in portuguese] == ["Carro vermelho", "Caminhão", ""]
    assert [mark.label for mark in english] == ["Red car", "Truck", ""]


def test_a_mark_is_there_only_while_its_vehicle_has_a_box() -> None:
    others = (other("a", Traits(VehicleType.CAR, None, None), (3, 4, 5)),)

    assert len(builder(others=others).at(4).marks) == 1
    assert builder(others=others).at(9).marks == ()


def test_the_suspect_is_the_last_mark_so_it_is_drawn_over_the_others() -> None:
    others = (other("a", Traits(VehicleType.CAR, None, None), (41,)),)

    marks = builder(others=others).at(41).marks

    assert [mark.suspect for mark in marks] == [False, True]
    assert marks[-1].label == "SUV cinza"


def test_the_suspect_label_is_the_body_style_and_the_color_in_each_language() -> None:
    assert builder("pt-BR").at(41).marks[-1].label == "SUV cinza"
    assert builder("en").at(41).marks[-1].label == "Gray SUV"


def test_the_alert_leads_with_the_report_then_the_confidence_then_the_comparisons_then_the_time_and_the_id() -> None:
    alert = builder("pt-BR").at(41).alert

    assert alert is not None
    assert (alert.title, alert.subtitle) == ("Veículo suspeito detectado", "Compatível com uma denúncia")
    assert (alert.report_label, alert.report_text) == ("Denúncia", "gray SUV with roof cargo")
    assert (alert.confidence_label, alert.confidence_value) == ("Confiança", "49%")
    assert alert.confidence_fraction == pytest.approx(0.49)
    assert (alert.since, alert.passage_id) == ("Desde 00:04", "cam0-p1")


def test_each_row_shows_the_value_the_system_saw_and_the_percent_of_that_reading() -> None:
    alert = builder("pt-BR").at(41).alert

    assert alert is not None
    assert next((row.label, row.value, row.percent) for row in alert.rows) == ("Carroceria", "SUV", "96%")
    assert [row.icon for row in alert.rows] == ["car", "palette", "package"]


def test_a_feature_that_could_not_be_confirmed_says_so_without_a_percent_and_without_denying_it() -> None:
    portuguese = builder("pt-BR").at(41).alert
    english = builder("en").at(41).alert

    assert portuguese is not None
    assert english is not None
    cargo = portuguese.rows[2]
    assert (cargo.value, cargo.percent, cargo.outcome) == ("Não confirmada", "", Outcome.NOT_OBSERVED)
    assert english.rows[2].value == "Not confirmed"


def test_a_mismatch_shows_what_was_seen_and_says_that_it_differs_from_the_report_in_each_language() -> None:
    portuguese = builder("pt-BR").at(41).alert
    english = builder("en").at(41).alert

    assert portuguese is not None
    assert english is not None
    assert (portuguese.rows[1].label, portuguese.rows[1].value) == ("Cor \u00b7 diverge da denúncia", "Vermelho")
    assert (english.rows[1].label, english.rows[1].value) == ("Color \u00b7 differs from the report", "Red")
    assert portuguese.rows[1].outcome == Outcome.MISMATCHED


def test_the_alert_stays_after_the_suspect_leaves_and_shows_the_range_of_the_passage() -> None:
    during = builder().at(44).alert
    after = builder().at(80).alert

    assert during is not None
    assert after is not None
    assert after.since == "00:04 a 00:04"
    assert after.rows == during.rows
    assert builder().at(80).marks == ()


def test_the_alert_enters_in_a_third_of_a_second_and_is_settled_afterwards() -> None:
    scenes = builder()

    assert scenes.at(39).alert is None
    assert scenes.at(40).entering == 0.0
    assert 0.0 < scenes.at(41).entering < 1.0
    assert scenes.at(43).entering == 1.0
    assert scenes.at(90).entering == 1.0


def test_the_suspect_comes_first_in_the_list_of_the_vehicles_in_view() -> None:
    others = (other("a", Traits(VehicleType.TRUCK, None, Color.RED), (41,), start=1.0),)

    live = builder(others=others).at(41).live

    assert [(entry.label, entry.suspect) for entry in live] == [("SUV cinza", True), ("Caminhão vermelho", False)]
    assert live[0].since == "desde 00:04"


def test_the_clock_and_the_seconds_follow_the_frame() -> None:
    scene = builder().at(155)

    assert scene.clock == "00:15"
    assert scene.seconds == pytest.approx(15.5)


def test_a_passage_with_no_box_never_raises_an_alert() -> None:
    empty = Selection("v.webm", "cam0", FRAMES_PER_SECOND, FULL_HD, "p", 1, 0.5, (), ())

    scene = SceneBuilder(empty, "en", Geometry(FULL_HD)).at(10)

    assert scene.alert is None
    assert scene.marks == ()


def test_the_decor_has_the_words_of_the_language_and_one_column_per_half_second() -> None:
    portuguese = builder("pt-BR").decor()
    english = builder("en").decor()

    assert (portuguese.camera, portuguese.demo, portuguese.timeline) == (
        "Câmera cam0",
        "Demonstração",
        "Veículos em cena",
    )
    assert (english.camera, english.demo, english.timeline, english.legend) == (
        "Camera cam0",
        "Demo",
        "Vehicles in view",
        "Suspect vehicle",
    )
    assert (portuguese.live, english.live) == ("Em cena agora", "In view now")
    assert portuguese.duration == 10.0
    assert len(portuguese.columns) == 20


def test_the_notice_of_the_project_is_in_the_decor_in_the_language_asked() -> None:
    assert builder("en").decor().notice == message("en", PRODUCT_NOTICE)
    assert builder("pt-BR").decor().notice == message("pt-BR", PRODUCT_NOTICE)


def test_the_overlay_never_carries_a_plate() -> None:
    alert = builder("pt-BR").at(41).alert

    assert alert is not None
    shown = " ".join([alert.report_text, alert.passage_id, *(f"{row.label} {row.value}" for row in alert.rows)])
    assert "ABC" not in shown


def test_a_color_agrees_in_gender_with_a_feminine_type_in_portuguese_and_stays_the_same_in_english() -> None:
    others = (
        other("a", Traits(VehicleType.MOTORCYCLE, None, Color.RED), (5,)),
        other("b", Traits(VehicleType.CAR, None, Color.RED), (5,)),
        other("c", Traits(VehicleType.MOTORCYCLE, None, Color.GRAY), (5,)),
        other("d", Traits(VehicleType.MOTORCYCLE, None, Color.WHITE), (5,)),
    )

    portuguese = builder("pt-BR", others).at(5).marks
    english = builder("en", others).at(5).marks

    assert [mark.label for mark in portuguese] == ["Moto vermelha", "Carro vermelho", "Moto cinza", "Moto branca"]
    assert [mark.label for mark in english][:2] == ["Red motorcycle", "Red car"]


def test_the_suspect_label_agrees_in_gender_with_a_wagon_in_portuguese() -> None:
    wagon = Selection(
        "v.webm",
        "cam0",
        FRAMES_PER_SECOND,
        FULL_HD,
        "p",
        1,
        0.5,
        (tracked(1),),
        (),
        traits=Traits(VehicleType.CAR, BodyStyle.WAGON, Color.YELLOW),
    )

    marks = SceneBuilder(wagon, "pt-BR", Geometry(FULL_HD)).at(1).marks

    assert marks[-1].label == "Perua amarela"
