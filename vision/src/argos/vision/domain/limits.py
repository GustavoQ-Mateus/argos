from dataclasses import dataclass

MAX_CROPS_PER_PASSAGE = 5


@dataclass(frozen=True, slots=True)
class Limits:
    track_close_delay_seconds: float
    min_track_frames: int
    border_margin_pixels: int
    min_crop_width_pixels: int
    min_crop_interval_seconds: float
    type_confidence: float
    body_style_confidence: float
    color_confidence: float
    cargo_confidence: float

    def __post_init__(self) -> None:
        for name in ("track_close_delay_seconds", "min_crop_interval_seconds"):
            if getattr(self, name) < 0:
                raise ValueError(f"{name} cannot be negative")
        for name in ("min_track_frames", "min_crop_width_pixels"):
            if getattr(self, name) < 1:
                raise ValueError(f"{name} must be at least 1")
        if self.border_margin_pixels < 0:
            raise ValueError("border_margin_pixels cannot be negative")
        for name in ("type_confidence", "body_style_confidence", "color_confidence", "cargo_confidence"):
            if not 0.0 <= getattr(self, name) <= 1.0:
                raise ValueError(f"{name} must be between 0 and 1")
