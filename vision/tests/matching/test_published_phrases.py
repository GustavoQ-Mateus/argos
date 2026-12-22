import pytest

from argos.matching.domain.query import RequestedFeatures, parse_query
from argos.vision import BodyStyle, Color

EVALUATION_PHRASES: list[tuple[str, str, str, Color]] = [
    ("eval01", "SUV azul com carga no teto", "blue SUV with roof cargo", Color.BLUE),
    ("eval02", "SUV azul com carga no teto", "blue SUV with roof cargo", Color.BLUE),
    ("eval03", "SUV prata com carga no teto", "silver SUV with roof cargo", Color.SILVER),
    ("eval04", "SUV prata com carga no teto", "silver SUV with roof cargo", Color.SILVER),
    ("eval05", "SUV branco com carga no teto", "white SUV with roof cargo", Color.WHITE),
    ("eval06", "SUV preto com carga no teto", "black SUV with roof cargo", Color.BLACK),
    ("eval07", "SUV preto com carga no teto", "black SUV with roof cargo", Color.BLACK),
    ("eval08", "SUV verde com carga no teto", "green SUV with roof cargo", Color.GREEN),
    ("eval09", "SUV cinza com carga no teto", "gray SUV with roof cargo", Color.GRAY),
    ("eval10", "SUV marrom com carga no teto", "brown SUV with roof cargo", Color.BROWN),
    ("eval11", "SUV vermelho com carga no teto", "red SUV with roof cargo", Color.RED),
    ("eval12", "SUV marrom com carga no teto", "brown SUV with roof cargo", Color.BROWN),
    ("eval13", "SUV branco com carga no teto", "white SUV with roof cargo", Color.WHITE),
    ("eval14", "SUV verde com carga no teto", "green SUV with roof cargo", Color.GREEN),
    ("eval15", "SUV branco com carga no teto", "white SUV with roof cargo", Color.WHITE),
    ("eval16", "SUV vermelho com carga no teto", "red SUV with roof cargo", Color.RED),
    ("eval17", "SUV marrom com carga no teto", "brown SUV with roof cargo", Color.BROWN),
    ("eval18", "SUV branco com carga no teto", "white SUV with roof cargo", Color.WHITE),
    ("eval19", "SUV prata com carga no teto", "silver SUV with roof cargo", Color.SILVER),
    ("eval20", "SUV marrom com carga no teto", "brown SUV with roof cargo", Color.BROWN),
    ("showcase01", "SUV cinza com carga no teto", "gray SUV with roof cargo", Color.GRAY),
]


@pytest.mark.parametrize(
    ("portuguese", "english", "color"),
    [row[1:] for row in EVALUATION_PHRASES],
    ids=[row[0] for row in EVALUATION_PHRASES],
)
def test_a_published_phrase_is_read_as_it_was_in_the_evaluation(portuguese: str, english: str, color: Color) -> None:
    for text in (portuguese, english):
        parsed = parse_query(text)

        assert parsed.requested == RequestedFeatures(body_style=BodyStyle.SUV, color=color, roof_cargo=True), text
        assert parsed.masked_text == text
        assert parsed.unrecognized == (), text
