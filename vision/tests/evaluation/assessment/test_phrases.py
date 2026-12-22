import itertools

import pytest

from argos.evaluation.assessment.phrases import LANGUAGES, PhraseError, search_phrase, target_of
from argos.evaluation.domain.validation.scenario_truth import ScenarioTruth, VehicleTruth
from argos.matching.domain.query import parse_query
from argos.vision import BodyStyle, Color, VehicleType


def vehicle(
    vehicle_type: str = "car",
    body_style: str | None = "suv",
    color: str | None = "gray",
    cargo: bool = True,
    role: str = "target",
    identity: str = "vehicle-01",
) -> VehicleTruth:
    return VehicleTruth(identity, vehicle_type, body_style, color, cargo, False, role)


def truth_of(*vehicles: VehicleTruth) -> ScenarioTruth:
    return ScenarioTruth("eval01", "sunny", 10, 1920, 1080, {item.identity: item for item in vehicles}, ())


def test_the_phrase_of_a_gray_suv_with_cargo_in_the_two_languages() -> None:
    target = vehicle()

    assert search_phrase(target, "pt-BR") == "SUV cinza com carga no teto"
    assert search_phrase(target, "en") == "gray SUV with roof cargo"


def test_the_phrase_follows_the_gender_of_the_body_style_in_portuguese() -> None:
    assert search_phrase(vehicle(body_style="sedan", color="white"), "pt-BR") == "sedã branco com carga no teto"
    assert search_phrase(vehicle(body_style="wagon", color="white"), "pt-BR") == "perua branca com carga no teto"


def test_a_vehicle_without_cargo_says_so_and_a_vehicle_without_body_style_names_its_type() -> None:
    bus = vehicle(vehicle_type="bus", body_style=None, color="yellow", cargo=False)

    assert search_phrase(bus, "pt-BR") == "ônibus amarelo sem carga no teto"
    assert search_phrase(bus, "en") == "yellow bus with no cargo on the roof"


def test_a_vehicle_without_a_color_leaves_the_color_out() -> None:
    assert search_phrase(vehicle(color=None), "en") == "SUV with roof cargo"


def test_the_languages_are_the_two_of_the_product() -> None:
    assert LANGUAGES == ("pt-BR", "en")


def test_a_language_that_is_not_one_of_them_is_refused() -> None:
    with pytest.raises(PhraseError):
        search_phrase(vehicle(), "fr")


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_phrase_is_read_back_as_the_same_features_with_nothing_left_over(language: str) -> None:
    for vehicle_type, body_style, color, cargo in itertools.product(
        VehicleType, [None, *BodyStyle], [None, *Color], (True, False)
    ):
        target = vehicle(
            vehicle_type.value, body_style.value if body_style else None, color.value if color else None, cargo
        )

        parsed = parse_query(search_phrase(target, language))

        assert parsed.unrecognized == (), search_phrase(target, language)
        assert parsed.requested.body_style == body_style
        assert parsed.requested.color == color
        assert parsed.requested.roof_cargo is cargo
        assert parsed.requested.vehicle_type == (None if body_style else vehicle_type)


def test_the_target_is_the_vehicle_with_the_role_target() -> None:
    truth = truth_of(vehicle(role="filler", identity="a"), vehicle(identity="b"), vehicle(role="filler", identity="c"))

    assert target_of(truth).identity == "b"


@pytest.mark.parametrize("roles", [[], ["filler"], ["target", "target"]])
def test_a_scenario_without_exactly_one_target_is_refused(roles: list[str]) -> None:
    truth = truth_of(*(vehicle(role=role, identity=f"v{index}") for index, role in enumerate(roles)))

    with pytest.raises(PhraseError):
        target_of(truth)
