import time
from collections.abc import Callable, Generator, Iterable
from contextlib import contextmanager


class Stopwatch:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._seconds: dict[str, float] = {}

    @property
    def seconds(self) -> dict[str, float]:
        return {step: round(spent, 1) for step, spent in self._seconds.items()}

    @contextmanager
    def measure(self, step: str) -> Generator[None]:
        started = self._clock()
        try:
            yield
        finally:
            self._seconds[step] = self._seconds.get(step, 0.0) + self._clock() - started

    def each[T](self, step: str, items: Iterable[T]) -> Generator[T]:
        iterator = iter(items)
        while True:
            with self.measure(step):
                try:
                    item = next(iterator)
                except StopIteration:
                    return
            yield item
