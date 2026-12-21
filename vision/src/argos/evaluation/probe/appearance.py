from collections.abc import Mapping, Sequence

from argos.evaluation.probe.ports import AppearanceTrial

ITEM_KEYWORDS: Mapping[str, Sequence[str]] = {
    "plate": ("plate", "license", "licence"),
    "wheels": ("wheel", "tire", "tyre", "rim"),
    "tint": ("tint", "glass", "window"),
    "dirt": ("dirt", "dust", "mud"),
    "stickers": ("sticker", "decal", "livery"),
}
BODY_ITEM = "body"
LOCALIZED_SHARE_LIMIT = 0.25
REQUIRED_PLATE_MODELS = 10


def matching_names(item: str, names: Sequence[str]) -> list[str]:
    keywords = ITEM_KEYWORDS[item]
    return sorted(name for name in names if any(keyword in name.lower() for keyword in keywords))


def is_supported(trial: AppearanceTrial) -> bool:
    if trial.item == BODY_ITEM or trial.mechanism == "none" or trial.error is not None or trial.changed_share is None:
        return False
    return 0.0 < trial.changed_share <= LOCALIZED_SHARE_LIMIT
