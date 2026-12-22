from argos.evaluation.probe.png import changed_share

STABLE_SCENE_LIMIT = 0.05


def is_stable_scene(first: bytes, second: bytes, limit: float = STABLE_SCENE_LIMIT) -> bool:
    return changed_share(first, second) <= limit
