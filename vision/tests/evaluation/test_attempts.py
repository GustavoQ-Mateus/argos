from argos.evaluation.probe.attempts import AttemptGuard


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_guard_keeps_going_while_attempts_succeed_inside_the_budget() -> None:
    clock = Clock()
    guard = AttemptGuard(3, 600.0, clock)

    guard.record(True)
    clock.now = 599.0

    assert guard.stop_reason() is None


def test_guard_stops_after_the_allowed_failures_in_a_row() -> None:
    guard = AttemptGuard(3, 600.0, Clock())

    for _ in range(3):
        guard.record(False)

    assert guard.stop_reason() == "stopped after 3 failed attempts in a row"


def test_guard_forgets_failures_after_a_success() -> None:
    guard = AttemptGuard(3, 600.0, Clock())

    guard.record(False)
    guard.record(False)
    guard.record(True)
    guard.record(False)

    assert guard.stop_reason() is None


def test_guard_stops_when_the_time_budget_is_over() -> None:
    clock = Clock()
    guard = AttemptGuard(3, 600.0, clock)

    clock.now = 600.0

    assert guard.stop_reason() == "stopped after 600 s, over the budget of 600 s"
