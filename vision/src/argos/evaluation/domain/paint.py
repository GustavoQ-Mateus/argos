from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from argos.evaluation.domain.catalogue import PAINTS, Color

Rgb = tuple[int, int, int]
Picture = npt.NDArray[np.uint8]
Mask = npt.NDArray[np.bool_]

REFERENCE_PAINTS: tuple[Rgb, Rgb] = ((255, 0, 255), (0, 255, 0))
ALTERNATIVE_PAINTS: dict[Color, tuple[Rgb, ...]] = {
    Color.GRAY: ((125, 125, 125), (155, 155, 155)),
    Color.SILVER: ((200, 205, 215), (225, 230, 238)),
    Color.YELLOW: ((255, 215, 0), (255, 255, 0)),
}
MINIMUM_PAINT_DIFFERENCE = 80
LIGHTNESS_BAND_PERCENTILES = (15.0, 85.0)
QUARTILES = (50.0, 25.0, 75.0)
LUMINANCE_WEIGHTS = (0.2126, 0.7152, 0.0722)


@dataclass(frozen=True, slots=True)
class PaintCandidate:
    color: Color
    rgb: Rgb
    current: bool


@dataclass(frozen=True, slots=True)
class MeasuredPaint:
    median: Rgb
    darker: Rgb
    lighter: Rgb
    pixels: int


def calibration_candidates() -> list[PaintCandidate]:
    candidates: list[PaintCandidate] = []
    for color, rgb in PAINTS.items():
        candidates.append(PaintCandidate(color, rgb, True))
        candidates.extend(PaintCandidate(color, other, False) for other in ALTERNATIVE_PAINTS.get(color, ()))
    return candidates


def paint_mask(first: Picture, second: Picture, vehicle: Mask) -> Mask:
    difference = np.abs(first.astype(np.int16) - second.astype(np.int16)).sum(axis=2)
    return vehicle & (difference >= MINIMUM_PAINT_DIFFERENCE)


def measured_paint(picture: Picture, bodywork: Mask) -> MeasuredPaint:
    pixels = picture[bodywork].astype(np.float64)
    luminance = pixels @ np.asarray(LUMINANCE_WEIGHTS)
    lowest, highest = np.percentile(luminance, LIGHTNESS_BAND_PERCENTILES)
    band = pixels[(luminance >= lowest) & (luminance <= highest)]
    median, darker, lighter = (rgb_of_row(row) for row in np.percentile(band, QUARTILES, axis=0))
    return MeasuredPaint(median, darker, lighter, len(pixels))


def rgb_of_row(row: npt.NDArray[np.float64]) -> Rgb:
    red, green, blue = (round(float(value)) for value in row)
    return (red, green, blue)
