from itertools import product

import numpy as np
import pytest

from argos.evaluation.domain.ground_truth import OrientedBox
from argos.evaluation.domain.roof import ROOF_CLEARANCE_METERS, PropBox, box_on_roof, roof_load

UPRIGHT = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
LYING = ((0.0, 0.0, -1.0), (1.0, 0.0, 0.0), (0.0, -1.0, 0.0))
TRAVELCASE = PropBox((0.284, 0.164, 0.631), (0.013, 0.142, -0.626))
BODY = OrientedBox((10.0, 1.0, 0.0), ((0.0, 2.5, 0.0), (-1.0, 0.0, 0.0), (0.0, 0.0, 0.9)))


def corners_over_the_roof(prop: PropBox, rotation: tuple[tuple[float, ...], ...]) -> np.ndarray:
    load = roof_load(prop, rotation)
    corners = [np.asarray(prop.center) + np.asarray(signs) * prop.extent for signs in product((-1, 1), repeat=3)]
    return np.array([load.attach + np.asarray(rotation) @ corner for corner in corners])


@pytest.mark.parametrize("rotation", [UPRIGHT, LYING], ids=["upright", "lying"])
def test_the_measured_box_of_a_prop_lands_centred_and_just_above_the_roof(
    rotation: tuple[tuple[float, ...], ...],
) -> None:
    corners = corners_over_the_roof(TRAVELCASE, rotation)

    middle = (corners.max(axis=0) + corners.min(axis=0)) / 2.0
    assert middle[:2] == pytest.approx((0.0, 0.0), abs=1e-9)
    assert corners[:, 2].min() == pytest.approx(ROOF_CLEARANCE_METERS)


def test_an_upright_travelcase_is_raised_because_its_origin_is_at_its_top() -> None:
    load = roof_load(TRAVELCASE, UPRIGHT)

    assert load.attach == pytest.approx((-0.013, -0.142, ROOF_CLEARANCE_METERS + 0.631 + 0.626))
    assert load.size == pytest.approx((0.568, 0.328, 1.262))


def test_a_lying_travelcase_has_its_height_along_the_vehicle_and_is_raised_by_its_side_offset() -> None:
    load = roof_load(TRAVELCASE, LYING)

    assert load.attach == pytest.approx((-0.626, -0.013, ROOF_CLEARANCE_METERS + 0.164 + 0.142))
    assert load.size == pytest.approx((1.262, 0.568, 0.328))


def test_the_box_of_the_cargo_sits_on_the_top_face_of_the_vehicle_and_turns_with_it() -> None:
    cargo = box_on_roof(BODY, (1.26, 0.56, 0.32))

    assert cargo.center == pytest.approx((10.0, 1.0, 0.9 + ROOF_CLEARANCE_METERS + 0.16))
    assert cargo.half_axes[0] == pytest.approx((0.0, 0.63, 0.0))
    assert cargo.half_axes[1] == pytest.approx((-0.28, 0.0, 0.0))
    assert cargo.half_axes[2] == pytest.approx((0.0, 0.0, 0.16))
