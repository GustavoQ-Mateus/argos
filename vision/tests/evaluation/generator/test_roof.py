import pytest

from argos.evaluation.domain.ground_truth import OrientedBox
from argos.evaluation.domain.roof import ROOF_CLEARANCE_METERS, PropSize, box_on_roof, roof_load

TRAVELCASE = PropSize(0.56, 0.32, 1.26)
BODY = OrientedBox((10.0, 1.0, 0.0), ((0.0, 2.5, 0.0), (-1.0, 0.0, 0.0), (0.0, 0.0, 0.9)))


def test_a_standing_prop_is_attached_by_its_base_just_above_the_roof() -> None:
    load = roof_load(TRAVELCASE, lying=False)

    assert load.attach == pytest.approx((0.0, 0.0, ROOF_CLEARANCE_METERS))
    assert load.size == pytest.approx((0.56, 0.32, 1.26))


def test_a_lying_prop_is_centred_with_its_height_along_the_vehicle_and_rests_on_the_roof() -> None:
    load = roof_load(TRAVELCASE, lying=True)

    assert load.attach == pytest.approx((-0.63, 0.0, ROOF_CLEARANCE_METERS + 0.16))
    assert load.size == pytest.approx((1.26, 0.56, 0.32))


def test_the_box_of_the_cargo_sits_on_the_top_face_of_the_vehicle_and_turns_with_it() -> None:
    cargo = box_on_roof(BODY, (1.26, 0.56, 0.32))

    assert cargo.center == pytest.approx((10.0, 1.0, 0.9 + ROOF_CLEARANCE_METERS + 0.16))
    assert cargo.half_axes[0] == pytest.approx((0.0, 0.63, 0.0))
    assert cargo.half_axes[1] == pytest.approx((-0.28, 0.0, 0.0))
    assert cargo.half_axes[2] == pytest.approx((0.0, 0.0, 0.16))
