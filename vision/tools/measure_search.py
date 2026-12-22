import argparse
import json
import math
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

DEFAULT_COUNT = 100
P95 = 0.95
ROUNDING_DIGITS = 9


@dataclass(frozen=True, slots=True)
class SearchTiming:
    seconds: tuple[float, ...]

    @property
    def p95(self) -> float:
        return percentile(self.seconds, P95)

    @property
    def median(self) -> float:
        return percentile(self.seconds, 0.5)

    @property
    def maximum(self) -> float:
        return max(self.seconds)


def percentile(values: Sequence[float], fraction: float) -> float:
    ordered = sorted(values)
    rank = math.ceil(round(fraction * len(ordered), ROUNDING_DIGITS)) - 1
    return ordered[min(max(rank, 0), len(ordered) - 1)]


def measure(
    run: Callable[[str], object], phrases: Sequence[str], count: int, clock: Callable[[], float]
) -> SearchTiming:
    if not phrases:
        raise ValueError("there is no phrase to search for")
    seconds: list[float] = []
    for position in range(count):
        started = clock()
        run(phrases[position % len(phrases)])
        seconds.append(clock() - started)
    return SearchTiming(tuple(seconds))


def vocabulary_phrases() -> list[str]:
    from tests.matching.test_vocabulary import TWIN_PHRASES

    return [phrase for portuguese, english, _ in TWIN_PHRASES for phrase in (portuguese, english)]


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Times the searches over the indexes already built")
    parser.add_argument("--count", type=int, default=DEFAULT_COUNT)
    parser.add_argument("--index-folder", type=Path, default=None, help="Where the indexes are, data/index by default")
    parser.add_argument("--index", action="append", help="An index name, repeatable. All of them by default")
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--aggregation", default="max")
    parser.add_argument("--precision", default=None)
    options = parser.parse_args(arguments)
    from argos.cli.search_command import MODELS_FOLDER, LoadedIndex, index_paths, load_encoder, recorded_precision
    from argos.matching.domain.search import Aggregation, SearchParameters, search
    from argos.platform.config import load_settings
    from argos.vision.adapters.sqlite_index import SqliteIndex

    data_dir = load_settings().data_dir
    index_folder = options.index_folder or data_dir / "index"
    phrases = vocabulary_phrases()
    started = time.perf_counter()
    sources = [LoadedIndex(SqliteIndex(path).load()) for path in index_paths(index_folder, options.index)]
    encoder = load_encoder(data_dir / MODELS_FOLDER, options.precision or recorded_precision(sources))
    opening = time.perf_counter() - started
    parameters = SearchParameters(Aggregation(options.aggregation), options.limit)
    warming = time.perf_counter()
    encoder.encode(phrases[0])
    first_encode = time.perf_counter() - warming
    timing = measure(lambda text: search(text, sources, encoder, parameters), phrases, options.count, time.perf_counter)
    print(
        json.dumps(
            {
                "searches": options.count,
                "phrases": len(phrases),
                "opening_seconds": round(opening, 3),
                "first_encode_seconds": round(first_encode, 3),
                "median_seconds": round(timing.median, 4),
                "p95_seconds": round(timing.p95, 4),
                "max_seconds": round(timing.maximum, 4),
            }
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
