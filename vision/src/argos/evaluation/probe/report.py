import json
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class ProbeReport:
    test: str
    question: str
    measure: Mapping[str, object]
    result: str
    passed: bool
    versions: Mapping[str, str]


def write_report(folder: Path, report: ProbeReport) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    destination = folder / "report.json"
    destination.write_text(json.dumps(asdict(report), indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return destination
