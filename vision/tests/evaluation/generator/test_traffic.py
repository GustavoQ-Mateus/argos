import math

import pytest

from argos.evaluation.domain.traffic import (
    LATE_SPAWN_LIMIT_SECONDS,
    QUEUE_GRACE_SECONDS,
    STOPPED_SECONDS,
    free_to_move,
    gives_up_on_the_entry,
    stopped_vehicles,
)

FRAMES_PER_SECOND = 10
WINDOW = round(STOPPED_SECONDS * FRAMES_PER_SECOND)


def drive(meters_per_frame: float, frames: int) -> list[tuple[float, float, float]]:
    return [(index * meters_per_frame, 0.0, 0.0) for index in range(frames)]


def recorded(**tracks: list[tuple[float, float, float]]) -> list[dict[str, tuple[float, float, float]]]:
    length = max(len(track) for track in tracks.values())
    return [{name: track[index] for name, track in tracks.items() if index < len(track)} for index in range(length)]


def test_a_vehicle_that_never_leaves_its_place_is_stopped() -> None:
    positions = recorded(parked=drive(0.0, 200), moving=drive(0.7, 200))

    assert stopped_vehicles(positions, FRAMES_PER_SECOND) == ("parked",)


def test_a_vehicle_that_stops_halfway_is_stopped() -> None:
    halting = drive(0.7, 60) + [(41.3, 0.0, 0.0)] * (WINDOW + 1)

    assert stopped_vehicles(recorded(halting=halting), FRAMES_PER_SECOND) == ("halting",)


def test_a_vehicle_seen_for_less_than_the_window_is_not_judged() -> None:
    assert stopped_vehicles(recorded(brief=drive(0.0, WINDOW)), FRAMES_PER_SECOND) == ()


GRACE = round(QUEUE_GRACE_SECONDS * FRAMES_PER_SECOND)


def lights(*spans: tuple[bool, int]) -> list[bool]:
    return [green for green, frames in spans for _ in range(frames)]


def test_without_a_red_light_every_frame_is_free_to_move() -> None:
    assert free_to_move(lights((True, 3)), FRAMES_PER_SECOND) == [True, True, True]


def test_the_queue_gets_a_grace_after_the_light_turns_green() -> None:
    free = free_to_move(lights((False, 2), (True, GRACE + 2)), FRAMES_PER_SECOND)

    assert free == [False] * (2 + GRACE) + [True, True]


def test_a_car_waiting_at_the_red_light_and_leaving_on_green_is_not_stopped() -> None:
    waiting = [(0.0, 0.0, 0.0)] * (WINDOW * 3)
    leaving = drive(0.7, 120)
    free = free_to_move(lights((False, len(waiting)), (True, len(leaving))), FRAMES_PER_SECOND)

    assert stopped_vehicles(recorded(queued=waiting + leaving), FRAMES_PER_SECOND, free) == ()


def test_a_car_that_is_still_there_long_after_the_light_turned_green_is_stopped() -> None:
    stuck = [(0.0, 0.0, 0.0)] * (WINDOW + GRACE + WINDOW + 1)
    free = free_to_move(lights((False, WINDOW), (True, len(stuck) - WINDOW)), FRAMES_PER_SECOND)

    assert stopped_vehicles(recorded(stuck=stuck), FRAMES_PER_SECOND, free) == ("stuck",)


@pytest.mark.parametrize(
    ("seconds", "green_since", "gives_up"),
    [
        (5.0 + LATE_SPAWN_LIMIT_SECONDS, -math.inf, True),
        (4.9 + LATE_SPAWN_LIMIT_SECONDS, -math.inf, False),
        (100.0, None, False),
        (100.0, 95.0, False),
        (95.0 + LATE_SPAWN_LIMIT_SECONDS, 95.0, True),
    ],
)
def test_the_wait_for_a_blocked_entry_only_counts_while_the_light_is_green(
    seconds: float, green_since: float | None, gives_up: bool
) -> None:
    assert gives_up_on_the_entry(seconds, 5.0, green_since) is gives_up
