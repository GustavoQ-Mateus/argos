import pytest

from argos.vision.domain.limits import Limits


def build(**changes: float) -> Limits:
    values: dict[str, float] = {
        "track_close_delay_seconds": 1.0,
        "min_track_frames": 3,
        "border_margin_pixels": 4,
        "min_crop_width_pixels": 40,
        "min_crop_interval_seconds": 0.5,
        "type_confidence": 0.5,
        "body_style_confidence": 0.5,
        "color_confidence": 0.5,
        "cargo_confidence": 0.5,
    }
    values.update(changes)
    return Limits(
        values["track_close_delay_seconds"],
        int(values["min_track_frames"]),
        int(values["border_margin_pixels"]),
        int(values["min_crop_width_pixels"]),
        values["min_crop_interval_seconds"],
        values["type_confidence"],
        values["body_style_confidence"],
        values["color_confidence"],
        values["cargo_confidence"],
    )


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("track_close_delay_seconds", -0.1),
        ("min_crop_interval_seconds", -1),
        ("min_track_frames", 0),
        ("min_crop_width_pixels", 0),
        ("border_margin_pixels", -1),
        ("type_confidence", 1.1),
        ("body_style_confidence", -0.1),
        ("color_confidence", 2),
        ("cargo_confidence", -1),
    ],
)
def test_a_limit_outside_its_range_is_refused(name: str, value: float) -> None:
    with pytest.raises(ValueError, match=name):
        build(**{name: value})


def test_limits_inside_their_ranges_are_accepted() -> None:
    assert build().min_track_frames == 3
