from functools import cache

from argos.cli.notice import message
from argos.matching.domain.comparison import Outcome
from argos.vision import Feature, FeatureValue, NotObservedReason


@cache
def text(language: str, key: str) -> str:
    return message(language, key)


def feature_name(language: str, feature: Feature) -> str:
    return text(language, f"feature.{feature.value}")


def outcome_name(language: str, outcome: Outcome) -> str:
    return text(language, f"outcome.{outcome.value}")


def reason_name(language: str, reason: NotObservedReason) -> str:
    return text(language, f"reason.{reason.value}")


def value_name(language: str, value: FeatureValue) -> str:
    if isinstance(value, bool):
        return text(language, "value.cargo_present" if value else "value.cargo_absent")
    return text(language, f"value.{value}")
