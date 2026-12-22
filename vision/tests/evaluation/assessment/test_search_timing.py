import pytest

from argos.evaluation.assessment.search_timing import percentile, time_searches


class Clock:
    def __init__(self, steps: list[float]) -> None:
        self._steps = iter(steps)
        self.now = 0.0

    def __call__(self) -> float:
        self.now += next(self._steps)
        return self.now


def test_the_percentile_of_one_hundred_values_is_the_ninety_fifth_value() -> None:
    values = [float(number) for number in range(1, 101)]

    assert percentile(values, 0.95) == 95.0


def test_the_percentile_does_not_depend_on_the_order_of_the_values() -> None:
    assert percentile([5.0, 1.0, 3.0], 0.5) == 3.0
    assert percentile([1.0, 3.0, 5.0], 0.5) == 3.0


def test_a_single_value_is_its_own_percentile() -> None:
    assert percentile([2.5], 0.95) == 2.5


def test_the_searches_are_timed_one_by_one_and_the_phrases_repeat_until_the_count_is_reached() -> None:
    searched: list[str] = []
    clock = Clock([0.0, 0.1] * 5)

    timing = time_searches(searched.append, ["a", "b"], 5, clock)

    assert searched == ["a", "b", "a", "b", "a"]
    assert timing.count == 5
    assert timing.p95 == pytest.approx(0.1)
    assert timing.maximum == pytest.approx(0.1)


def test_the_slow_search_shows_in_the_p95_and_not_in_the_median() -> None:
    durations = [0.01] * 94 + [3.0] * 6
    steps = [step for duration in durations for step in (0.0, duration)]

    timing = time_searches(lambda text: None, ["a"], 100, Clock(steps))

    assert timing.median == pytest.approx(0.01)
    assert timing.p95 == pytest.approx(3.0)


def test_without_phrases_there_is_nothing_to_time() -> None:
    with pytest.raises(ValueError, match="phrase"):
        time_searches(lambda text: None, [], 100, Clock([]))
