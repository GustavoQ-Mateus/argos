from collections.abc import Sequence

import numpy as np
import supervision as sv

class RFDETR:
    def __init__(self, *, pretrain_weights: str) -> None: ...
    def predict(
        self,
        images: Sequence[np.ndarray[tuple[int, ...], np.dtype[np.uint8]]],
        threshold: float,
        *,
        include_source_image: bool,
    ) -> list[sv.Detections]: ...

class RFDETRNano(RFDETR): ...
class RFDETRSmall(RFDETR): ...
class RFDETRMedium(RFDETR): ...
