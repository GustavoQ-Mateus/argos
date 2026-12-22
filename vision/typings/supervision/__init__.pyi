import numpy as np
import numpy.typing as npt

class Detections:
    xyxy: npt.NDArray[np.float64]
    confidence: npt.NDArray[np.float64] | None
    class_id: npt.NDArray[np.int64] | None
    tracker_id: npt.NDArray[np.int64] | None
    def __init__(
        self,
        xyxy: npt.NDArray[np.float64],
        confidence: npt.NDArray[np.float64] | None = None,
        class_id: npt.NDArray[np.int64] | None = None,
    ) -> None: ...
    @staticmethod
    def empty() -> Detections: ...
