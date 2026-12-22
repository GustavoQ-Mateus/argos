import queue
import threading
from collections.abc import Iterable
from dataclasses import dataclass

from argos.vision.domain.video import Frame

DEFAULT_DEPTH = 8
PUT_TIMEOUT_SECONDS = 0.1
JOIN_TIMEOUT_SECONDS = 10.0


@dataclass(frozen=True, slots=True)
class QueuedFrame:
    index: int
    ppm: bytes


class EndOfVideo:
    pass


END = EndOfVideo()


class FrameQueue:
    def __init__(self, frames: Iterable[Frame], depth: int = DEFAULT_DEPTH) -> None:
        self._frames = frames
        self._queue: queue.Queue[QueuedFrame | EndOfVideo] = queue.Queue(maxsize=depth)
        self._stopped = threading.Event()
        self._thread = threading.Thread(target=self._read, daemon=True)
        self.error: Exception | None = None

    def start(self) -> None:
        self._thread.start()

    def get(self, timeout: float) -> QueuedFrame | EndOfVideo:
        return self._queue.get(timeout=timeout)

    def has_buffered(self, minimum: int) -> bool:
        return self._queue.qsize() >= minimum or not self._thread.is_alive()

    def stop(self) -> None:
        self._stopped.set()
        if self._thread.ident is not None:
            self._thread.join(JOIN_TIMEOUT_SECONDS)

    def _read(self) -> None:
        iterator = iter(self._frames)
        try:
            for index, frame in enumerate(iterator):
                height, width, _ = frame.shape
                header = f"P6 {width} {height} 255\n".encode("ascii")
                if not self._put(QueuedFrame(index, header + frame.tobytes())):
                    return
        except Exception as error:
            self.error = error
        finally:
            close = getattr(iterator, "close", None)
            if close is not None:
                close()
        self._put(END)

    def _put(self, item: QueuedFrame | EndOfVideo) -> bool:
        while not self._stopped.is_set():
            try:
                self._queue.put(item, timeout=PUT_TIMEOUT_SECONDS)
            except queue.Full:
                continue
            return True
        return False
