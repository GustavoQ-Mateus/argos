import pytest

from argos.evaluation.domain.validation.box import Box


def test_a_box_with_a_negative_size_is_refused() -> None:
    with pytest.raises(ValueError, match="negative size"):
        Box(0, 0, -1, 5)
