import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass

from argos.matching.domain import vocabulary
from argos.vision import BodyStyle, Color, Feature, VehicleType

MASK_CHARACTER = "*"
CONSUMED_CHARACTER = "\x00"
WORD = re.compile(r"[^\W_]+(?:[-'][^\W_]+)*")


@dataclass(frozen=True, slots=True, repr=False)
class LicensePlate:
    characters: str

    @property
    def masked(self) -> str:
        return MASK_CHARACTER * len(self.characters)

    def __repr__(self) -> str:
        return f"LicensePlate({self.masked})"

    def __str__(self) -> str:
        return self.masked


@dataclass(frozen=True, slots=True)
class RequestedFeatures:
    vehicle_type: VehicleType | None = None
    body_style: BodyStyle | None = None
    color: Color | None = None
    roof_cargo: bool | None = None
    license_plate: LicensePlate | None = None
    unsupported: frozenset[Feature] = frozenset()


@dataclass(frozen=True, slots=True)
class ParsedQuery:
    masked_text: str
    requested: RequestedFeatures
    unrecognized: tuple[str, ...]


class Reading:
    def __init__(self, text: str) -> None:
        self.text = unicodedata.normalize("NFC", text)
        self._remaining = list(plain(self.text))
        self._masked = list(self.text)
        self._unrecognized: list[tuple[int, int]] = []
        self.vehicle_type: VehicleType | None = None
        self.body_style: BodyStyle | None = None
        self.color: Color | None = None
        self.roof_cargo: bool | None = None
        self.license_plate: LicensePlate | None = None
        self.unsupported: set[Feature] = set()

    def take(self, pattern: re.Pattern[str], handle: Callable[[re.Match[str]], None]) -> None:
        for match in pattern.finditer("".join(self._remaining)):
            handle(match)
            start, end = match.span()
            self._remaining[start:end] = CONSUMED_CHARACTER * (end - start)

    def hide(self, start: int, end: int) -> None:
        self._masked[start:end] = MASK_CHARACTER * (end - start)

    def keep_as_unrecognized(self, start: int, end: int) -> None:
        self._unrecognized.append((start, end))

    def parsed(self) -> ParsedQuery:
        requested = RequestedFeatures(
            self.vehicle_type,
            self.body_style,
            self.color,
            self.roof_cargo,
            self.license_plate,
            frozenset(self.unsupported),
        )
        spans = sorted([*self._unrecognized, *self._leftover_spans()])
        return ParsedQuery("".join(self._masked), requested, tuple(self.text[start:end] for start, end in spans))

    def _leftover_spans(self) -> list[tuple[int, int]]:
        remaining = "".join(self._remaining)
        spans: list[tuple[int, int]] = []
        previous_end: int | None = None
        for match in WORD.finditer(remaining):
            if match.group() in vocabulary.STOP_WORDS:
                previous_end = None
                continue
            if previous_end is not None and remaining[previous_end : match.start()].isspace():
                spans[-1] = (spans[-1][0], match.end())
            else:
                spans.append(match.span())
            previous_end = match.end()
        return spans


def plain(text: str) -> str:
    return "".join(plain_character(character) for character in text)


def plain_character(character: str) -> str:
    base = [part for part in unicodedata.normalize("NFKD", character) if not unicodedata.combining(part)]
    return base[0].lower()[:1] if base else character


def read_plate_number(reading: Reading, match: re.Match[str]) -> None:
    start, end = match.span("plate")
    reading.license_plate = LicensePlate("".join(reading.text[start:end].upper().replace("-", "").split()))
    reading.hide(start, end)


def read_cargo(reading: Reading, match: re.Match[str]) -> None:
    groups = match.groupdict()
    reading.roof_cargo = not groups.get("negation")
    if groups.get("item_color"):
        reading.keep_as_unrecognized(*match.span("item_color"))


def read_empty_roof(reading: Reading, _: re.Match[str]) -> None:
    reading.roof_cargo = False


def parse_query(text: str) -> ParsedQuery:
    reading = Reading(text)
    for pattern in vocabulary.PLATE_NUMBERS:
        reading.take(pattern, lambda match: read_plate_number(reading, match))
    for pattern in vocabulary.ROOF_CARGO:
        reading.take(pattern, lambda match: read_cargo(reading, match))
    for pattern in vocabulary.EMPTY_ROOF:
        reading.take(pattern, lambda match: read_empty_roof(reading, match))
    for feature, pattern in vocabulary.UNSUPPORTED:
        reading.take(pattern, lambda _, found=feature: reading.unsupported.add(found))
    for body_style, pattern in vocabulary.BODY_STYLES:
        reading.take(pattern, lambda _, found=body_style: setattr(reading, "body_style", found))
    for vehicle_type, pattern in vocabulary.VEHICLE_TYPES:
        reading.take(pattern, lambda _, found=vehicle_type: setattr(reading, "vehicle_type", found))
    for color, pattern in vocabulary.COLORS:
        reading.take(pattern, lambda _, found=color: setattr(reading, "color", reading.color or found))
    return reading.parsed()
