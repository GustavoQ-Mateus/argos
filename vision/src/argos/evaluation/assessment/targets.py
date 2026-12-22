from dataclasses import dataclass
from typing import Final

from argos.evaluation.assessment.measures import Measures

EVALUATION_SCENARIOS: Final = 20
FIRST_PLACE_MINIMUM: Final = 16
TOP_FIVE_MINIMUM: Final = 19
AP50_MINIMUM: Final = 0.90
HOTA_MINIMUM: Final = 0.70
BAD_PASSAGES_MAXIMUM: Final = 0.10
ACCURACY_MINIMUM: Final = 0.85
NOT_OBSERVED_MAXIMUM: Final = 0.20
FRAMES_PER_SECOND_MINIMUM: Final = 10.0
PEAK_MEMORY_MAXIMUM_GIGABYTES: Final = 7.0
SEARCH_P95_MAXIMUM_SECONDS: Final = 2.0
ACCURACY_FEATURES: Final = ("body_style", "color", "cargo")
NOT_OBSERVED_FEATURES: Final = ("type", "body_style", "color", "cargo")
SEARCH_METHOD: Final = "search"
REFERENCES: Final = ("features_only", "text_only")


@dataclass(frozen=True, slots=True)
class Performance:
    frames_per_second: float
    peak_memory_gigabytes: float
    search_p95_seconds: float


@dataclass(frozen=True, slots=True)
class TargetRow:
    name: str
    target: float
    at_least: bool
    measured: float | None
    language: str | None = None

    @property
    def met(self) -> bool:
        if self.measured is None:
            return False
        return self.measured >= self.target if self.at_least else self.measured <= self.target


def target_rows(
    measures: Measures, performance: Performance | None, expected_scenarios: int = EVALUATION_SCENARIOS
) -> tuple[TargetRow, ...]:
    if measures.scenarios != expected_scenarios:
        raise ValueError(f"the targets of the spec are for {expected_scenarios} scenarios")
    rows = [
        *_search_rows(measures),
        TargetRow("detection_ap50", AP50_MINIMUM, True, measures.detection_ap50),
        TargetRow("tracking_hota", HOTA_MINIMUM, True, measures.hota),
        TargetRow("bad_passages", BAD_PASSAGES_MAXIMUM, False, measures.bad_passage_rate),
        *(
            TargetRow(f"{name}_accuracy", ACCURACY_MINIMUM, True, measures.features[name].accuracy)
            for name in ACCURACY_FEATURES
        ),
        *(
            TargetRow(f"{name}_not_observed", NOT_OBSERVED_MAXIMUM, False, measures.features[name].not_observed_rate)
            for name in NOT_OBSERVED_FEATURES
        ),
        TargetRow("frames_per_second", FRAMES_PER_SECOND_MINIMUM, True, _of(performance, "frames_per_second")),
        TargetRow(
            "peak_memory_gigabytes", PEAK_MEMORY_MAXIMUM_GIGABYTES, False, _of(performance, "peak_memory_gigabytes")
        ),
        TargetRow("search_p95_seconds", SEARCH_P95_MAXIMUM_SECONDS, False, _of(performance, "search_p95_seconds")),
    ]
    return tuple(rows)


def search_beats_references(measures: Measures) -> dict[str, bool]:
    return {
        language: all(methods[SEARCH_METHOD].first > methods[reference].first for reference in REFERENCES)
        for language, methods in measures.search.items()
    }


def _search_rows(measures: Measures) -> list[TargetRow]:
    rows: list[TargetRow] = []
    for language, methods in measures.search.items():
        rows.append(TargetRow("search_first", FIRST_PLACE_MINIMUM, True, methods[SEARCH_METHOD].first, language))
        rows.append(TargetRow("search_top_five", TOP_FIVE_MINIMUM, True, methods[SEARCH_METHOD].top_five, language))
    return rows


def _of(performance: Performance | None, name: str) -> float | None:
    return None if performance is None else getattr(performance, name)
