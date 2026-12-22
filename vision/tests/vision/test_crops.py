import numpy as np
from tests.vision.support import FRAME_WIDTH, blank_frame, box, limits, noisy_frame

from argos.vision.domain.crops import CropSelector, laplacian_variance
from argos.vision.domain.features import NotObservedReason
from argos.vision.domain.limits import MAX_CROPS_PER_PASSAGE


def test_a_flat_image_has_no_sharpness_and_noise_has_a_lot() -> None:
    flat = np.full((20, 20, 3), 120, dtype=np.uint8)
    noise = noisy_frame(1)[:20, :20]

    assert laplacian_variance(flat) == 0.0
    assert laplacian_variance(noise) > 1000.0


def test_a_crop_smaller_than_the_laplacian_kernel_has_no_sharpness() -> None:
    assert laplacian_variance(np.zeros((2, 2, 3), dtype=np.uint8)) == 0.0


def test_a_sharper_crop_wins_the_place_of_a_blurrier_one_in_the_same_moment() -> None:
    selector = CropSelector(limits(min_crop_interval_seconds=1.0))

    selector.consider(blank_frame(), box(), 0, 0.0)
    selector.consider(noisy_frame(2), box(), 1, 0.1)

    kept = selector.crops()
    assert [crop.frame_index for crop in kept] == [1]


def test_a_blurrier_crop_does_not_replace_a_sharper_one_close_in_time() -> None:
    selector = CropSelector(limits(min_crop_interval_seconds=1.0))

    selector.consider(noisy_frame(2), box(), 0, 0.0)
    selector.consider(blank_frame(), box(), 1, 0.1)

    assert [crop.frame_index for crop in selector.crops()] == [0]


def test_crops_apart_by_the_minimum_interval_are_all_kept_in_time_order() -> None:
    selector = CropSelector(limits(min_crop_interval_seconds=0.5))

    for index in range(3):
        selector.consider(noisy_frame(index), box(), index * 10, index * 1.0)

    assert [crop.frame_index for crop in selector.crops()] == [0, 10, 20]


def test_at_most_five_crops_are_kept_and_the_sharpest_stay() -> None:
    selector = CropSelector(limits(min_crop_interval_seconds=0.5))

    for index in range(MAX_CROPS_PER_PASSAGE):
        selector.consider(blank_frame(), box(), index, index * 1.0)
    selector.consider(noisy_frame(3), box(), 99, 99.0)

    kept = selector.crops()
    assert len(kept) == MAX_CROPS_PER_PASSAGE
    assert 99 in [crop.frame_index for crop in kept]


def test_a_crop_is_a_copy_of_the_box_area() -> None:
    frame = noisy_frame(4)
    selector = CropSelector(limits())

    selector.consider(frame, box(left=100, top=120, width=80, height=50), 0, 0.0)

    pixels = selector.crops()[0].pixels
    assert pixels.shape == (50, 80, 3)
    assert np.array_equal(pixels, frame[120:170, 100:180])
    frame[120:170, 100:180] = 0
    assert pixels.any()


def test_a_box_that_touches_the_border_is_not_kept_and_the_reason_is_the_part_out_of_view() -> None:
    selector = CropSelector(limits(border_margin_pixels=4))

    selector.consider(noisy_frame(5), box(left=2, width=80), 0, 0.0)
    selector.consider(noisy_frame(5), box(left=FRAME_WIDTH - 60, width=80), 1, 0.1)

    assert selector.crops() == ()
    assert selector.missing_reason() == NotObservedReason.PART_OUT_OF_VIEW


def test_a_box_inside_but_narrower_than_the_minimum_gives_a_small_image() -> None:
    selector = CropSelector(limits(min_crop_width_pixels=40))

    selector.consider(noisy_frame(6), box(width=39), 0, 0.0)

    assert selector.crops() == ()
    assert selector.missing_reason() == NotObservedReason.SMALL_IMAGE


def test_a_track_never_seen_has_the_part_out_of_view_reason() -> None:
    assert CropSelector(limits()).missing_reason() == NotObservedReason.PART_OUT_OF_VIEW


def test_a_track_with_a_kept_crop_has_no_missing_reason() -> None:
    selector = CropSelector(limits())

    selector.consider(noisy_frame(7), box(), 0, 0.0)

    assert selector.missing_reason() is None


def test_a_new_sharp_crop_replaces_the_neighbour_while_other_crops_stay() -> None:
    selector = CropSelector(limits(min_crop_interval_seconds=0.5))

    selector.consider(noisy_frame(1), box(), 0, 0.0)
    selector.consider(blank_frame(), box(), 10, 1.0)
    selector.consider(noisy_frame(2), box(), 11, 1.1)

    assert [crop.frame_index for crop in selector.crops()] == [0, 11]
