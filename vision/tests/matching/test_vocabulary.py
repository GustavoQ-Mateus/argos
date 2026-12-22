import pytest

from argos.matching.domain.query import RequestedFeatures, parse_query
from argos.vision import BodyStyle, Color, Feature, VehicleType

Expected = tuple[VehicleType | None, BodyStyle | None, Color | None, bool | None, frozenset[Feature]]

NOTHING: frozenset[Feature] = frozenset()
TWIN_PHRASES: list[tuple[str, str, Expected]] = [
    (
        "SUV cinza com caixa no teto",
        "gray SUV with a box on the roof",
        (None, BodyStyle.SUV, Color.GRAY, True, NOTHING),
    ),
    ("carro preto", "black car", (VehicleType.CAR, None, Color.BLACK, None, NOTHING)),
    ("sedã branco", "white sedan", (None, BodyStyle.SEDAN, Color.WHITE, None, NOTHING)),
    ("hatch vermelho", "red hatchback", (None, BodyStyle.HATCHBACK, Color.RED, None, NOTHING)),
    ("moto azul", "blue motorcycle", (VehicleType.MOTORCYCLE, None, Color.BLUE, None, NOTHING)),
    ("caminhão verde", "green truck", (VehicleType.TRUCK, None, Color.GREEN, None, NOTHING)),
    ("ônibus amarelo", "yellow bus", (VehicleType.BUS, None, Color.YELLOW, None, NOTHING)),
    ("van branca", "white van", (VehicleType.VAN, None, Color.WHITE, None, NOTHING)),
    ("picape cinza", "grey pickup", (VehicleType.UTILITY, None, Color.GRAY, None, NOTHING)),
    ("perua marrom", "brown station wagon", (None, BodyStyle.WAGON, Color.BROWN, None, NOTHING)),
    ("cupê laranja", "orange coupe", (None, BodyStyle.COUPE, Color.ORANGE, None, NOTHING)),
    ("SUV prata com teto vazio", "silver SUV with an empty roof", (None, BodyStyle.SUV, Color.SILVER, False, NOTHING)),
    (
        "SUV cinza sem caixa no teto",
        "gray SUV with no box on the roof",
        (None, BodyStyle.SUV, Color.GRAY, False, NOTHING),
    ),
    ("carro com mala no teto", "car with a suitcase on the roof", (VehicleType.CAR, None, None, True, NOTHING)),
    ("SUV com bagagem no teto", "SUV with luggage on the roof", (None, BodyStyle.SUV, None, True, NOTHING)),
    ("carro com carga no teto", "car with roof cargo", (VehicleType.CAR, None, None, True, NOTHING)),
    ("SUV sem nada no teto", "SUV with nothing on the roof", (None, BodyStyle.SUV, None, False, NOTHING)),
    (
        "SUV preto com rodas prateadas",
        "black SUV with silver wheels",
        (None, BodyStyle.SUV, Color.BLACK, None, frozenset({Feature.WHEELS})),
    ),
    (
        "carro branco com amassado na porta",
        "white car with a dented door",
        (VehicleType.CAR, None, Color.WHITE, None, frozenset({Feature.DAMAGE})),
    ),
    (
        "carro vermelho com risco",
        "red car with a scratch",
        (VehicleType.CAR, None, Color.RED, None, frozenset({Feature.DAMAGE})),
    ),
    (
        "sedã preto com vidro fumê",
        "black sedan with tinted windows",
        (None, BodyStyle.SEDAN, Color.BLACK, None, frozenset({Feature.WINDOW_TINT})),
    ),
    (
        "carro azul com adesivo no vidro traseiro",
        "blue car with a sticker on the rear window",
        (VehicleType.CAR, None, Color.BLUE, None, frozenset({Feature.STICKER})),
    ),
    ("SUV cinza sujo", "dirty gray SUV", (None, BodyStyle.SUV, Color.GRAY, None, frozenset({Feature.CONDITION}))),
    (
        "hatch preto com lanterna traseira queimada",
        "black hatchback with a broken tail light",
        (None, BodyStyle.HATCHBACK, Color.BLACK, None, frozenset({Feature.DEFECT})),
    ),
    (
        "carro verde sem retrovisor",
        "green car with a missing mirror",
        (VehicleType.CAR, None, Color.GREEN, None, frozenset({Feature.PART_ANOMALY})),
    ),
    (
        "SUV branco com antena",
        "white SUV with an antenna",
        (None, BodyStyle.SUV, Color.WHITE, None, frozenset({Feature.ACCESSORY})),
    ),
]


def described(requested: RequestedFeatures) -> Expected:
    return (
        requested.vehicle_type,
        requested.body_style,
        requested.color,
        requested.roof_cargo,
        requested.unsupported,
    )


@pytest.mark.parametrize(("portuguese", "english", "expected"), TWIN_PHRASES, ids=[row[0] for row in TWIN_PHRASES])
def test_portuguese_and_english_phrases_become_the_same_features(
    portuguese: str, english: str, expected: Expected
) -> None:
    for text in (portuguese, english):
        parsed = parse_query(text)

        assert described(parsed.requested) == expected, text
        assert parsed.unrecognized == (), text


def test_accents_and_capital_letters_do_not_change_the_reading() -> None:
    assert parse_query("SUV CINZA com CAIXA no TETO").requested == parse_query("suv cinza com caixa no teto").requested
    assert parse_query("onibus amarelo").requested == parse_query("ônibus amarelo").requested


def test_the_color_of_the_cargo_is_not_taken_as_the_color_of_the_vehicle() -> None:
    for text, leftover in [
        ("SUV cinza com caixa marrom no teto", ("marrom",)),
        ("gray SUV with a brown box on the roof", ("brown",)),
    ]:
        parsed = parse_query(text)

        assert parsed.requested.color == Color.GRAY, text
        assert parsed.requested.roof_cargo is True, text
        assert parsed.unrecognized == leftover, text


@pytest.mark.parametrize(
    ("text", "leftover"),
    [
        ("SUV cinza com faixa esportiva", ("faixa esportiva",)),
        ("Nissan Patrol cinza", ("Nissan Patrol",)),
        ("carro cinza com adesivo de dinossauro", ("dinossauro",)),
        ("gray car near the bakery", ("near", "bakery")),
        ("qualquer coisa", ("qualquer coisa",)),
    ],
)
def test_the_part_the_vocabulary_does_not_know_is_reported_as_written(text: str, leftover: tuple[str, ...]) -> None:
    assert parse_query(text).unrecognized == leftover


@pytest.mark.parametrize(
    "text",
    [
        "carro cinza placa SIM0A00",
        "carro cinza com a placa SIM-0A00",
        "gray car with plate SIM0A00",
        "gray car, plate number SIM0A00",
        "carro cinza SIM0A00",
        "carro cinza com placa de final 00",
        "carro cinza placa SIM 0A00",
        "gray car with plate SIM 0A00",
    ],
)
def test_a_plate_is_requested_as_a_plate_and_never_repeated_in_the_text_kept(text: str) -> None:
    parsed = parse_query(text)

    assert parsed.requested.license_plate is not None
    assert parsed.requested.color == Color.GRAY
    assert "0A00" not in parsed.masked_text.upper()
    assert "0A00" not in repr(parsed).upper()
    assert "0A00" not in str(parsed.requested.license_plate).upper()
    assert not any("0A00" in part.upper() for part in parsed.unrecognized)


@pytest.mark.parametrize(
    ("text", "secret"),
    [
        ("carro cinza SIM 0A00", "0A00"),
        ("carro cinza SIM  0A00", "0A00"),
        ("carro cinza SEM 1A23", "1A23"),
        ("carro cinza SIM - 0A00", "0A00"),
        ("carro cinza placa SIM - 0A00", "0A00"),
        ("gray car ABC - 1234", "1234"),
        ("gray car BUS 4C56", "4C56"),
        ("gray car ABC 1234 downtown", "1234"),
        ("carro cinza placa: SIM 0A00", "0A00"),
        ("gray car, plate: SIM 0A00", "0A00"),
        ("gray car, plate number: SIM0A00", "0A00"),
        ("carro cinza placa: final 00", "00"),
        ("carro cinza placa - 00", "00"),
    ],
)
def test_a_plate_written_with_a_space_or_punctuation_is_hidden(text: str, secret: str) -> None:
    parsed = parse_query(text)

    assert parsed.requested.license_plate is not None
    assert secret not in parsed.masked_text
    assert not any(secret in part for part in parsed.unrecognized)


@pytest.mark.parametrize(
    "text",
    [
        "SUV 2020",
        "SUV - 2020",
        "gray car 2019",
        "van 2015",
        "bus 1200",
        "red 2020",
        "carro com 2024",
        "sedan do ano 2020",
        "carro na rua 1500",
        "white car from the 2020 line",
        "SUV until 2018 and 2020",
        "carro ate 2015",
        "carro sem placa, 4 portas",
        "gray car with no plate. 4 doors",
    ],
)
def test_a_common_phrase_with_a_number_is_not_read_as_a_plate(text: str) -> None:
    parsed = parse_query(text)

    assert parsed.requested.license_plate is None
    assert parsed.masked_text == text


@pytest.mark.parametrize(
    ("text", "expected", "leftover"),
    [
        ("white car with a black roof", (VehicleType.CAR, None, Color.WHITE), ("black", "roof")),
        ("carro branco com teto preto", (VehicleType.CAR, None, Color.WHITE), ("teto", "preto")),
        ("carro branco e preto", (VehicleType.CAR, None, Color.WHITE), ("preto",)),
        ("hatch or sedan", (None, BodyStyle.HATCHBACK, None), ("sedan",)),
        ("perua ou SUV", (None, BodyStyle.WAGON, None), ("SUV",)),
        ("bus or truck", (VehicleType.BUS, None, None), ("truck",)),
        ("van ou moto", (VehicleType.VAN, None, None), ("moto",)),
        ("black car, black", (VehicleType.CAR, None, Color.BLACK), ()),
        ("gray pickup truck", (VehicleType.UTILITY, None, Color.GRAY), ()),
        ("gray pick-up trucks", (VehicleType.UTILITY, None, Color.GRAY), ()),
        ("utilitário esportivo cinza", (None, BodyStyle.SUV, Color.GRAY), ()),
    ],
)
def test_the_first_value_of_the_phrase_wins_and_the_others_are_not_recognized(
    text: str, expected: tuple[VehicleType | None, BodyStyle | None, Color | None], leftover: tuple[str, ...]
) -> None:
    parsed = parse_query(text)

    requested = parsed.requested
    assert (requested.vehicle_type, requested.body_style, requested.color) == expected
    assert parsed.unrecognized == leftover


@pytest.mark.parametrize(
    "text",
    [
        "carro sem placa - 4 portas",
        "carro sem placa 4 portas",
        "gray car with no plate - 4 doors",
        "gray car with a missing plate: 4 doors",
    ],
)
def test_a_missing_plate_followed_by_a_number_is_still_a_part_anomaly(text: str) -> None:
    parsed = parse_query(text)

    assert parsed.requested.license_plate is None
    assert Feature.PART_ANOMALY in parsed.requested.unsupported
    assert parsed.masked_text == text


def test_a_black_plate_is_not_read_as_a_plate_number() -> None:
    parsed = parse_query("carro com placa preta")

    assert parsed.requested.license_plate is None


def test_masked_text_keeps_everything_but_the_plate() -> None:
    parsed = parse_query("SUV cinza placa SIM0A00 no centro")

    assert parsed.masked_text == "SUV cinza placa ******* no centro"


def test_an_empty_query_asks_for_nothing() -> None:
    parsed = parse_query("   ")

    assert parsed.requested == RequestedFeatures()
    assert parsed.unrecognized == ()
