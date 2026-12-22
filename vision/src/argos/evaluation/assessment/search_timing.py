import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Final

SEARCHES_TIMED: Final = 100
P95: Final = 0.95
MEDIAN: Final = 0.5
ROUNDING_DIGITS: Final = 9


@dataclass(frozen=True, slots=True)
class SearchTiming:
    seconds: tuple[float, ...]

    @property
    def count(self) -> int:
        return len(self.seconds)

    @property
    def p95(self) -> float:
        return percentile(self.seconds, P95)

    @property
    def median(self) -> float:
        return percentile(self.seconds, MEDIAN)

    @property
    def maximum(self) -> float:
        return max(self.seconds)


def percentile(values: Sequence[float], fraction: float) -> float:
    ordered = sorted(values)
    position = math.ceil(round(fraction * len(ordered), ROUNDING_DIGITS)) - 1
    return ordered[min(max(position, 0), len(ordered) - 1)]


def time_searches(
    search: Callable[[str], object], phrases: Sequence[str], count: int, clock: Callable[[], float]
) -> SearchTiming:
    if not phrases:
        raise ValueError("there is no phrase to search for")
    seconds: list[float] = []
    for position in range(count):
        started = clock()
        search(phrases[position % len(phrases)])
        seconds.append(clock() - started)
    return SearchTiming(tuple(seconds))
