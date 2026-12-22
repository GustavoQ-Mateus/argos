MILLISECONDS = 1000
MINIMUM_WAIT_MILLISECONDS = 1


def is_late(frame_index: int, elapsed_seconds: float, frames_per_second: float) -> bool:
    return elapsed_seconds >= (frame_index + 1) / frames_per_second


def delay_milliseconds(frame_index: int, elapsed_seconds: float, frames_per_second: float) -> int:
    left = frame_index / frames_per_second - elapsed_seconds
    return max(MINIMUM_WAIT_MILLISECONDS, round(left * MILLISECONDS))
