import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

INDEX_NAME = "crops.json"


class SampleError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class Crop:
    file: str
    has_box: bool
    vehicle_width_px: int


def read_crops(folder: Path) -> Sequence[Crop]:
    try:
        entries: Any = json.loads((folder / INDEX_NAME).read_text(encoding="utf-8"))["crops"]
        crops = [to_crop(entry) for entry in entries]
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise SampleError(f"{INDEX_NAME} cannot be read as a list of crops") from error
    for crop in crops:
        if Path(crop.file).name != crop.file or not (folder / crop.file).is_file():
            raise SampleError(f"crop {crop.file!r} is not a file inside the crops folder")
    return crops


def pair_number(file: str) -> int:
    try:
        return int(Path(file).stem.rsplit("-", 1)[1])
    except (IndexError, ValueError) as error:
        raise SampleError(f"crop {file!r} has no pair number in its name") from error


def to_crop(entry: Any) -> Crop:
    file, has_box, width = entry["file"], entry["has_box"], entry["vehicle_width_px"]
    if not isinstance(file, str) or not isinstance(has_box, bool) or not isinstance(width, int):
        raise TypeError("a crop field has the wrong type")
    return Crop(file, has_box, width)
