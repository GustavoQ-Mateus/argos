import queue
import threading
import time
from collections.abc import Callable, Iterator

import numpy as np
import pytest

from argos.cli.player.frames import END, FrameQueue, QueuedFrame
from argos.vision.domain.video import Frame

WAIT = 5.0
POLL = 0.005


def frame(value: int) -> Frame:
    return np.full((2, 3, 3), value, dtype=np.uint8)


def wait_until(condition: Callable[[], bool]) -> bool:
    deadline = time.monotonic() + WAIT
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(POLL)
    return condition()


def next_frame(frames: FrameQueue) -> QueuedFrame:
    item = frames.get(WAIT)
    assert isinstance(item, QueuedFrame)
    return item


def test_the_frames_come_in_order_with_their_own_index_and_a_ppm_header() -> None:
    frames = FrameQueue([frame(10), frame(20)])
    frames.start()

    first = next_frame(frames)
    second = next_frame(frames)

    assert (first.index, second.index) == (0, 1)
    assert first.ppm == b"P6 3 2 255\n" + frame(10).tobytes()
    assert frames.get(WAIT) is END
    assert frames.error is None


def test_a_failure_of_the_reader_ends_the_queue_and_is_kept_for_the_window() -> None:
    def broken() -> Iterator[Frame]:
        yield frame(1)
        raise RuntimeError("the video broke")

    frames = FrameQueue(broken())
    frames.start()

    next_frame(frames)
    assert frames.get(WAIT) is END
    assert str(frames.error) == "the video broke"


def test_nothing_ready_in_time_is_a_timeout_and_not_the_end() -> None:
    release = threading.Event()

    def slow() -> Iterator[Frame]:
        release.wait(WAIT)
        yield frame(1)

    frames = FrameQueue(slow())
    frames.start()
    try:
        with pytest.raises(queue.Empty):
            frames.get(0.01)
    finally:
        release.set()
        frames.stop()


def test_stopping_closes_the_reader_so_the_decoder_is_released() -> None:
    closed = threading.Event()

    def endless() -> Iterator[Frame]:
        try:
            while True:
                yield frame(1)
        finally:
            closed.set()

    frames = FrameQueue(endless(), depth=2)
    frames.start()
    frames.get(WAIT)

    frames.stop()

    assert closed.wait(WAIT)


def test_the_window_can_wait_until_a_few_frames_are_ready_or_the_video_is_over() -> None:
    frames = FrameQueue([frame(1), frame(2), frame(3)], depth=8)
    frames.start()

    assert wait_until(lambda: frames.has_buffered(3))
    assert wait_until(lambda: frames.has_buffered(50))


def test_stopping_a_reading_that_never_started_does_nothing() -> None:
    frames = FrameQueue([frame(1)])

    frames.stop()

    assert frames.error is None
