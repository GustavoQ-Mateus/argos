from argos.evaluation.domain.traffic import STOPPED_SECONDS, stopped_vehicles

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
