import pytest
from tools.measure_search import SearchTiming, measure, percentile, vocabulary_phrases

MINIMUM_PHRASES = 40


class Clock:
    def __init__(self, steps: list[float]) -> None:
        self._steps = iter(steps)
        self.now = 0.0

    def __call__(self) -> float:
        self.now += next(self._steps)
        return self.now


def test_the_phrases_are_cycled_until_the_count_is_reached() -> None:
    asked: list[str] = []

    measure(asked.append, ["a", "b", "c"], 7, Clock([0.1] * 14))

    assert asked == ["a", "b", "c", "a", "b", "c", "a"]


def test_every_search_is_timed_on_its_own() -> None:
    steps = [0.0, 1.0, 0.0, 3.0, 0.0, 2.0]

    timing = measure(lambda text: None, ["a"], 3, Clock(steps))

    assert timing.seconds == (1.0, 3.0, 2.0)


@pytest.mark.parametrize(("fraction", "expected"), [(0.5, 3.0), (0.95, 5.0), (1.0, 5.0), (0.0, 1.0)])
def test_the_percentile_is_the_smallest_value_that_covers_the_fraction(fraction: float, expected: float) -> None:
    assert percentile((5.0, 1.0, 3.0, 2.0, 4.0), fraction) == expected


def test_the_p95_of_a_hundred_searches_skips_the_five_slowest() -> None:
    seconds = tuple(float(value) for value in range(1, 101))

    assert SearchTiming(seconds).p95 == 95.0
    assert SearchTiming(seconds).maximum == 100.0


def test_an_empty_list_of_phrases_is_refused() -> None:
    with pytest.raises(ValueError, match="phrase"):
        measure(lambda text: None, [], 3, Clock([0.1] * 6))


def test_the_phrases_are_the_pairs_of_the_vocabulary_check_in_both_languages() -> None:
    phrases = vocabulary_phrases()

    assert len(phrases) >= MINIMUM_PHRASES
    assert len(phrases) % 2 == 0
    assert "SUV cinza com caixa no teto" in phrases
    assert "gray SUV with a box on the roof" in phrases
