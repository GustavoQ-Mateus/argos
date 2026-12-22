from argos.evaluation.probe.scene import is_stable_scene

PIXELS = 100


def test_two_shots_of_the_same_scene_are_stable() -> None:
    shot = bytes([120, 100, 80] * PIXELS)

    assert is_stable_scene(shot, shot)


def test_small_render_noise_between_shots_is_still_stable() -> None:
    first = bytes([120, 100, 80] * PIXELS)
    second = bytes([125, 100, 80] * PIXELS)

    assert is_stable_scene(first, second)


def test_vehicle_appearing_between_two_shots_is_not_stable() -> None:
    street = bytes([120, 100, 80] * PIXELS)
    with_vehicle = bytes([20, 20, 20] * (PIXELS // 2) + [120, 100, 80] * (PIXELS // 2))

    assert not is_stable_scene(street, with_vehicle)
