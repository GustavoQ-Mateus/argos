import numpy as np
import pytest

from argos.evaluation.domain.validation.box import Box
from argos.evaluation.domain.validation.overlap import intersection_over_union, overlap_matrix


def test_identical_boxes_overlap_completely() -> None:
    box = Box(10, 20, 30, 40)

    assert intersection_over_union(box, box) == 1.0


def test_boxes_that_do_not_touch_do_not_overlap() -> None:
    assert intersection_over_union(Box(0, 0, 10, 10), Box(50, 50, 10, 10)) == 0.0


def test_a_box_inside_another_has_the_ratio_of_the_areas() -> None:
    iou = intersection_over_union(Box(0, 0, 10, 10), Box(0, 0, 6, 10))

    assert iou == pytest.approx(0.6)


def test_half_shifted_boxes_overlap_one_third() -> None:
    iou = intersection_over_union(Box(0, 0, 10, 10), Box(5, 0, 10, 10))

    assert iou == pytest.approx(1 / 3)


def test_an_empty_box_overlaps_nothing() -> None:
    assert intersection_over_union(Box(0, 0, 0, 0), Box(0, 0, 0, 0)) == 0.0


def test_the_matrix_has_one_row_per_first_box_and_one_column_per_second_box() -> None:
    firsts = [Box(0, 0, 10, 10), Box(100, 100, 10, 10)]
    seconds = [Box(0, 0, 10, 10), Box(0, 0, 5, 10), Box(100, 100, 10, 10)]

    matrix = overlap_matrix(firsts, seconds)

    assert matrix.shape == (2, 3)
    assert np.allclose(matrix, [[1.0, 0.5, 0.0], [0.0, 0.0, 1.0]])


def test_the_matrix_of_no_boxes_is_empty() -> None:
    assert overlap_matrix([], [Box(0, 0, 1, 1)]).shape == (0, 1)
