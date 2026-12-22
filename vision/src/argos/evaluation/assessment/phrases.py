from dataclasses import dataclass
from typing import Final

from argos.evaluation.domain.validation.scenario_truth import ScenarioTruth, VehicleTruth

LANGUAGES: Final = ("pt-BR", "en")
TARGET_ROLE: Final = "target"
PORTUGUESE: Final = "pt-BR"
ENGLISH: Final = "en"


class PhraseError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class Word:
    masculine: str
    feminine: str | None = None

    def agreeing_with(self, feminine: bool) -> str:
        return self.feminine if feminine and self.feminine is not None else self.masculine


PORTUGUESE_STYLES: Final = {
    "suv": ("SUV", False),
    "hatchback": ("hatch", False),
    "sedan": ("sedã", False),
    "coupe": ("cupê", False),
    "wagon": ("perua", True),
}
PORTUGUESE_TYPES: Final = {
    "car": ("carro", False),
    "motorcycle": ("moto", True),
    "truck": ("caminhão", False),
    "bus": ("ônibus", False),
    "van": ("van", True),
    "utility": ("picape", True),
}
PORTUGUESE_COLORS: Final = {
    "black": Word("preto", "preta"),
    "white": Word("branco", "branca"),
    "gray": Word("cinza"),
    "silver": Word("prata"),
    "red": Word("vermelho", "vermelha"),
    "blue": Word("azul"),
    "green": Word("verde"),
    "yellow": Word("amarelo", "amarela"),
    "orange": Word("laranja"),
    "brown": Word("marrom"),
}
ENGLISH_STYLES: Final = {
    "suv": "SUV",
    "hatchback": "hatchback",
    "sedan": "sedan",
    "coupe": "coupe",
    "wagon": "station wagon",
}
ENGLISH_TYPES: Final = {
    "car": "car",
    "motorcycle": "motorcycle",
    "truck": "truck",
    "bus": "bus",
    "van": "van",
    "utility": "pickup",
}
PORTUGUESE_CARGO: Final = {True: "com carga no teto", False: "sem carga no teto"}
ENGLISH_CARGO: Final = {True: "with roof cargo", False: "with no cargo on the roof"}


def search_phrase(target: VehicleTruth, language: str) -> str:
    if language == PORTUGUESE:
        return _portuguese(target)
    if language == ENGLISH:
        return _english(target)
    raise PhraseError(f"there is no phrase model for the language {language}")


def target_of(truth: ScenarioTruth) -> VehicleTruth:
    targets = [vehicle for vehicle in truth.vehicles.values() if vehicle.role == TARGET_ROLE]
    if len(targets) != 1:
        raise PhraseError(f"{truth.name} must have exactly one target, it has {len(targets)}")
    return targets[0]


def _portuguese(target: VehicleTruth) -> str:
    table = PORTUGUESE_STYLES if target.body_style is not None else PORTUGUESE_TYPES
    name, feminine = table[target.body_style or target.vehicle_type]
    parts = [name]
    if target.color is not None:
        parts.append(PORTUGUESE_COLORS[target.color].agreeing_with(feminine))
    parts.append(PORTUGUESE_CARGO[target.cargo])
    return " ".join(parts)


def _english(target: VehicleTruth) -> str:
    name = ENGLISH_STYLES[target.body_style] if target.body_style is not None else ENGLISH_TYPES[target.vehicle_type]
    parts = [target.color, name] if target.color is not None else [name]
    parts.append(ENGLISH_CARGO[target.cargo])
    return " ".join(parts)
