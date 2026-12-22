import re

from argos.vision import BodyStyle, Color, Feature, VehicleType


def words(alternatives: str) -> re.Pattern[str]:
    return re.compile(rf"\b(?:{alternatives})\b")


COLOR_WORDS: dict[Color, str] = {
    Color.BLACK: "pret[oa]s?|black",
    Color.WHITE: "branc[oa]s?|white",
    Color.GRAY: "cinzent[oa]s?|cinzas?|gray|grey",
    Color.SILVER: "pratead[oa]s?|pratas?|silver",
    Color.RED: "vermelh[oa]s?|red",
    Color.BLUE: "azul|azuis|blue",
    Color.GREEN: "verdes?|green",
    Color.YELLOW: "amarel[oa]s?|yellow",
    Color.ORANGE: "laranjas?|orange",
    Color.BROWN: "marrom|marrons|brown",
}
ANY_COLOR = "|".join(COLOR_WORDS.values())

BODY_STYLES: tuple[tuple[BodyStyle, re.Pattern[str]], ...] = (
    (BodyStyle.SUV, words("utilitario esportivo|suvs?")),
    (BodyStyle.HATCHBACK, words("hatchbacks?|hatch")),
    (BodyStyle.SEDAN, words("sedans?|sedas?")),
    (BodyStyle.COUPE, words("cupes?|coupes?")),
    (BodyStyle.WAGON, words("station wagons?|wagons?|peruas?")),
)
VEHICLE_TYPES: tuple[tuple[VehicleType, re.Pattern[str]], ...] = (
    (VehicleType.MOTORCYCLE, words("motocicletas?|motos?|motorcycles?|motorbikes?")),
    (VehicleType.UTILITY, words("(?:pick-?up|pick up) trucks?")),
    (VehicleType.TRUCK, words("caminhoes|caminhao|trucks?|lorry|lorries")),
    (VehicleType.BUS, words("onibus|buses|bus")),
    (VehicleType.VAN, words("vans?")),
    (VehicleType.UTILITY, words("picapes?|pick-ups?|pickups?|utilitarios?|utility")),
    (VehicleType.CAR, words("carros?|cars?|automovel|automoveis")),
)
COLORS: tuple[tuple[Color, re.Pattern[str]], ...] = tuple(
    (color, words(alternatives)) for color, alternatives in COLOR_WORDS.items()
)

PLATE_TOKEN = r"(?P<plate>[a-z]{3}(?: | ?- ?)[0-9][a-z0-9]{3}|(?=[a-z?*-]*[0-9?*])[a-z0-9?*]+(?:-[a-z0-9?*]+)?)"
PLATE_SEPARATOR = r"(?:\s*[:=#-]\s*|\s+)"
WORDS_BEFORE_A_NUMBER = (
    "and|ano|ate|bus|car|com|das|dia|dos|for|has|its|mes|nas|new|nos|old|one|por|que|red|rua|sem|suv|tan|the|two|"
    "uma|van"
)
PLATE_NUMBERS: tuple[re.Pattern[str], ...] = (
    re.compile(
        rf"(?<!\bsem )(?<!\bno )(?<!\bmissing )\b(?:placa|plate){PLATE_SEPARATOR}"
        rf"(?:(?:de\s+)?(?:numero|number|final|terminada em|ending in|ends with){PLATE_SEPARATOR})?"
        rf"(?:(?:e|is){PLATE_SEPARATOR})?{PLATE_TOKEN}(?![a-z0-9?*-])"
    ),
    re.compile(
        rf"(?<![a-z0-9-])(?P<plate>(?!(?:{WORDS_BEFORE_A_NUMBER})(?:\s+(?:-\s*)?|-\s+)[0-9]{{4}})"
        r"[a-z]{3}(?:\s*-\s*|\s+)?[0-9][a-z0-9][0-9]{2})(?![a-z0-9-])"
    ),
)

PORTUGUESE_CARGO = r"(?:caixas?|malas?|cargas?|bagagem|bagagens|bau|maletas?)"
ENGLISH_CARGO = r"(?:boxes|box|suitcases?|luggage|cargo|cases?|bags?)"
ROOF_CARGO: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"(?:\b(?P<negation>sem|nenhuma?)\s+)?(?:\b(?:uma?|a|o)\s+)?"
        rf"\b{PORTUGUESE_CARGO}(?:\s+(?P<item_color>{ANY_COLOR}))?\s+(?:no|em cima do|sobre o|no alto do)\s+teto\b"
    ),
    re.compile(
        r"(?:\b(?P<negation>no|without)\s+)?(?:\b(?:a|an|the|any)\s+)?"
        rf"(?:\b(?P<item_color>{ANY_COLOR})\s+)?\b{ENGLISH_CARGO}\s+on\s+(?:(?:top\s+of\s+)?(?:the|its)\s+)?roof\b"
    ),
    re.compile(r"(?:\b(?P<negation>no|without)\s+)?(?:\b(?:a|the|any)\s+)?\broof\s+(?:box(?:es)?|cargo|luggage)\b"),
)
EMPTY_ROOF: tuple[re.Pattern[str], ...] = (
    words("teto vazio|(?:sem )?nada no teto"),
    words("empty roof|nothing on (?:the |its )?roof"),
)

PORTUGUESE_PART = r"(?:porta|para-choque|capo|paralama|vidro|para-brisa)(?:\s+(?:traseir[oa]|dianteir[oa]))?"
ENGLISH_PART = r"(?:(?:rear|back|front)\s+)?(?:door|bumper|hood|fender|window|windshield)"
UNSUPPORTED: tuple[tuple[Feature, re.Pattern[str]], ...] = (
    (Feature.LICENSE_PLATE, words(f"(?:placa|plate) (?:{ANY_COLOR})|(?:{ANY_COLOR}) plate")),
    (Feature.DEFECT, words("(?:lanterna|farol|pisca)(?: (?:traseir[oa]|dianteir[oa]))? (?:queimad[oa]|quebrad[oa])")),
    (Feature.DEFECT, words("broken (?:(?:tail|head) ?)?lights?")),
    (Feature.PART_ANOMALY, words("sem (?:para-choque|retrovisor|calota|porta|placa)")),
    (Feature.PART_ANOMALY, words("(?:missing|no) (?:bumper|mirror|hubcap|door|plate)")),
    (Feature.WHEELS, words(f"rodas?(?: (?:de liga(?: leve)?|{ANY_COLOR}))*")),
    (Feature.WHEELS, words(f"(?:(?:{ANY_COLOR}|alloy) )?(?:wheels?|rims?)")),
    (Feature.WINDOW_TINT, words("vidros? (?:fume|escurecidos?|escuros?)(?: escuro)?|fume(?: escuro)?")),
    (Feature.WINDOW_TINT, words("tinted (?:windows?|glass)|window tint")),
    (Feature.STICKER, re.compile(rf"\badesivos?\b(?:\s+(?:no|na)\s+{PORTUGUESE_PART}\b)?")),
    (Feature.STICKER, re.compile(rf"\bstickers?\b(?:\s+on\s+(?:the\s+)?{ENGLISH_PART}\b)?")),
    (
        Feature.DAMAGE,
        re.compile(
            r"\b(?:amassad[oa]s?|arranhad[oa]s?|arranhoes|arranhao|riscos?|riscad[oa]s?|ferrugem|enferrujad[oa]s?"
            rf"|trincad[oa]s?|batid[oa]s?)\b(?:\s+(?:no|na)\s+{PORTUGUESE_PART}\b)?"
        ),
    ),
    (
        Feature.DAMAGE,
        re.compile(
            r"\b(?:dents?|dented|scratch(?:es|ed)?|rust(?:y|ed)?|cracked)\b"
            rf"(?:\s+(?:on\s+(?:the\s+)?)?{ENGLISH_PART}\b)?"
        ),
    ),
    (Feature.CONDITION, words("suj[oa]s?|empoeirad[oa]s?|desbotad[oa]s?|desgastad[oa]s?|enlamead[oa]s?")),
    (Feature.CONDITION, words("dirty|dusty|muddy|faded|worn")),
    (Feature.ACCESSORY, words("(?:rack|bagageiro|antena|engate)(?: de teto)?")),
    (Feature.ACCESSORY, words("roof rack|antenna|tow hitch|trailer hitch")),
)

STOP_WORDS = frozenset(
    {
        "com",
        "e",
        "um",
        "uma",
        "o",
        "a",
        "os",
        "as",
        "de",
        "do",
        "da",
        "dos",
        "das",
        "no",
        "na",
        "nos",
        "nas",
        "em",
        "que",
        "ou",
        "veiculo",
        "with",
        "and",
        "an",
        "the",
        "on",
        "in",
        "of",
        "that",
        "or",
        "is",
        "has",
        "vehicle",
    }
)
