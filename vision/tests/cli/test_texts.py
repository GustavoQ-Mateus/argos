import json
from importlib.resources import files

import pytest

from argos.cli.notice import LANGUAGES
from argos.cli.texts import feature_name, outcome_name, reason_name, value_name
from argos.matching.domain.comparison import Outcome
from argos.vision import BodyStyle, Color, Feature, NotObservedReason, VehicleType

ALL_VALUES = [*VehicleType, *BodyStyle, *Color, True, False]


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_name_the_screens_show_exists_in_each_language(language: str) -> None:
    names = [
        *(feature_name(language, feature) for feature in Feature),
        *(outcome_name(language, outcome) for outcome in Outcome),
        *(reason_name(language, reason) for reason in NotObservedReason),
        *(value_name(language, value) for value in ALL_VALUES),
    ]

    assert all(name.strip() for name in names)


def test_the_names_are_in_the_language_asked_for() -> None:
    assert outcome_name("pt-BR", Outcome.MATCHED) == "bateu"
    assert outcome_name("en", Outcome.MATCHED) == "matched"
    assert value_name("pt-BR", Color.GRAY) == "cinza"
    assert value_name("en", True) == "with cargo"
    assert reason_name("pt-BR", NotObservedReason.NOT_SUPPORTED_YET) == "ainda não suportada"


def keys_of(language: str) -> set[str]:
    return set(json.loads(files("argos.cli.messages").joinpath(f"{language}.json").read_text(encoding="utf-8")))


def test_both_translation_files_have_exactly_the_same_keys() -> None:
    portuguese, english = (keys_of(language) for language in LANGUAGES)

    assert portuguese == english
