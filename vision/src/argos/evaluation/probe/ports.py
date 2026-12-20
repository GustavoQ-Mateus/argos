from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True, slots=True)
class Catalogue:
    map_name: str
    vehicles: Mapping[str, Sequence[str]]
    box_props: Sequence[str]


class ImageTextScorer(Protocol):
    def versions(self) -> Mapping[str, str]: ...

    def score(self, images: Sequence[Path], texts: Sequence[str]) -> Sequence[Sequence[float]]: ...


class ProbeSimulator(Protocol):
    def versions(self) -> Mapping[str, str]: ...

    def catalogue(self) -> Catalogue: ...

    def capture_frame(self, destination: Path) -> None: ...

    def objects_added_by_vehicle(self, model: str) -> Sequence[str]: ...
