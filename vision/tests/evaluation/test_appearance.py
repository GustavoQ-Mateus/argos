from argos.evaluation.probe.appearance import is_supported
from argos.evaluation.probe.ports import AppearanceTrial


def test_small_change_of_the_whole_body_is_not_a_supported_item() -> None:
    trial = AppearanceTrial("vehicle.a", "body", [], "actor.apply_texture", 0.1, None)

    assert not is_supported(trial)


def test_small_localized_change_of_an_item_is_supported() -> None:
    trial = AppearanceTrial("vehicle.a", "plate", ["plate"], "world.apply_color_texture_to_object", 0.1, None)

    assert is_supported(trial)


def test_change_larger_than_the_localized_limit_is_not_supported() -> None:
    trial = AppearanceTrial("vehicle.a", "plate", ["plate"], "world.apply_color_texture_to_object", 0.6, None)

    assert not is_supported(trial)


def test_change_measured_while_the_call_failed_is_not_supported() -> None:
    trial = AppearanceTrial("vehicle.a", "plate", ["plate"], "world.apply_color_texture_to_object", 0.1, "RuntimeError")

    assert not is_supported(trial)
