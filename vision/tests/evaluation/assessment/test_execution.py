from dataclasses import replace

import pytest
from tests.evaluation.assessment.synthetic import FRAMES, execute

from argos.evaluation.assessment.execution import compare
from argos.vision import Color


def test_the_speed_is_the_frames_over_the_wall_time_of_the_whole_flow_without_the_warm_up() -> None:
    execution = execute()

    assert execution.performance.frames_per_second == pytest.approx(2 * FRAMES / 0.8)


def test_the_peak_memory_is_read_in_gigabytes_after_the_run() -> None:
    assert execute().performance.peak_memory_gigabytes == pytest.approx(3.0)


def test_the_memory_is_released_and_warmed_up_before_the_peak_is_reset_and_the_clock_starts() -> None:
    log: list[str] = []

    execute(log=log)

    assert log[:5] == ["release", "warm_up eval01", "reset_memory", "process eval01", "process eval02"]


def test_the_opening_of_the_search_is_timed_apart_from_the_speed() -> None:
    execution = execute()

    assert execution.opening_seconds == pytest.approx(2.0)
    assert execution.performance.frames_per_second == pytest.approx(10.0)


def test_one_hundred_searches_are_timed_over_all_the_scenarios_with_the_phrases_of_the_targets() -> None:
    execution = execute()

    assert execution.timing.count == 100
    assert execution.performance.search_p95_seconds == pytest.approx(0.01)


def test_the_target_comes_first_for_the_search_in_each_scenario_and_language() -> None:
    execution = execute()

    for measurement in execution.measurements:
        assert measurement.ranks["pt-BR"].search == 1
        assert measurement.ranks["en"].search == 1
    assert execution.measures.search["pt-BR"]["search"].first == 2


def test_the_detection_and_the_tracking_are_scored_on_the_recordings() -> None:
    execution = execute()

    assert execution.detection_ap50 == pytest.approx(1.0)
    assert execution.measures.hota == pytest.approx(1.0)
    assert execution.measures.identity_switches == 0


def test_the_models_with_weights_are_listed_once_and_the_tracker_without_a_file_is_left_to_the_libraries() -> None:
    names = [model.name for model in execute().models]

    assert names == ["rf-detr", "siglip2"]


def test_the_order_of_the_candidates_is_kept_for_each_scenario_and_language() -> None:
    orders = execute().orders

    assert set(orders) == {"eval01/pt-BR", "eval01/en", "eval02/pt-BR", "eval02/en"}
    assert orders["eval01/pt-BR"][0] == "eval01-target"


def test_two_equal_executions_are_identical() -> None:
    comparison = compare(execute(), execute())

    assert comparison.identical
    assert comparison.differences == ()


def test_a_different_order_of_candidates_is_reported_with_where_it_changed() -> None:
    first = execute()
    changed = dict(first.orders)
    changed["eval02/en"] = tuple(reversed(changed["eval02/en"]))

    comparison = compare(first, replace(first, orders=changed))

    assert not comparison.identical
    assert comparison.differences == ("candidate order of eval02/en",)


def test_a_different_accuracy_is_reported_by_the_name_of_the_measure() -> None:
    first = execute()
    other = execute(other_color=Color.GRAY)

    comparison = compare(first, other)

    assert not comparison.identical
    assert any(difference.startswith("measure ") for difference in comparison.differences)


def test_the_speed_and_the_times_do_not_count_as_a_difference() -> None:
    first = execute()
    slower = replace(first, performance=replace(first.performance, frames_per_second=1.0), opening_seconds=99.0)

    assert compare(first, slower).identical


def test_the_stored_indexes_are_written_before_the_clock_of_the_opening_starts() -> None:
    log: list[str] = []

    execute(log=log)

    assert log.index("store") < log.index("open_search")
