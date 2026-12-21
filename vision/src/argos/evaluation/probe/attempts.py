import time
from collections.abc import Callable
from dataclasses import dataclass, field


@dataclass
class AttemptGuard:
    max_consecutive_failures: int
    time_budget_seconds: float
    clock: Callable[[], float] = time.monotonic
    consecutive_failures: int = 0
    started_at: float = field(init=False)

    def __post_init__(self) -> None:
        self.started_at = self.clock()

    def record(self, succeeded: bool) -> None:
        self.consecutive_failures = 0 if succeeded else self.consecutive_failures + 1

    def stop_reason(self) -> str | None:
        if self.consecutive_failures >= self.max_consecutive_failures:
            return f"stopped after {self.consecutive_failures} failed attempts in a row"
        elapsed = self.clock() - self.started_at
        if elapsed >= self.time_budget_seconds:
            return f"stopped after {elapsed:.0f} s, over the budget of {self.time_budget_seconds:.0f} s"
        return None
