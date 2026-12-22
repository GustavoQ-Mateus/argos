from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

Frame = npt.NDArray[np.uint8]


@dataclass(frozen=True, slots=True)
class VideoInfo:
    camera_id: str
    path: str
    frames_per_second: float
    width: int
    height: int
    duration_seconds: float
