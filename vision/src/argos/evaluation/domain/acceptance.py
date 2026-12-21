import math
from collections import Counter
from collections.abc import Sequence

from argos.evaluation.domain.ground_truth import VehicleAnnotation
from argos.evaluation.domain.planner import Role, ScenarioPlan
from argos.evaluation.domain.scenario import Usage

MINIMUM_WIDTH_PIXELS = 64
MINIMUM_VISIBLE_SHARE = 0.5
MINIMUM_VISIBLE_SECONDS = 0.5
MINIMUM_CARGO_PIXELS = 50
MINIMUM_VEHICLES = 12
SHOWCASE_WIDTH_SHARE = 0.25
MINIMUM_UNCLAIMED_PIXELS = 1024


def is_countable(annotation: VehicleAnnotation) -> bool:
    return annotation.box.width >= MINIMUM_WIDTH_PIXELS and annotation.visible_share >= MINIMUM_VISIBLE_SHARE


def frames_with_unclaimed_vehicles(unclaimed_pixels: Sequence[int]) -> int:
    return sum(1 for pixels in unclaimed_pixels if pixels >= MINIMUM_UNCLAIMED_PIXELS)


def check_scenario(
    plan: ScenarioPlan,
    frames: Sequence[Sequence[VehicleAnnotation]],
    frame_width: int,
    unclaimed_pixels: Sequence[int] = (),
) -> list[str]:
    definition = plan.definition
    expected_frames = definition.duration_seconds * definition.frames_per_second
    needed = math.ceil(MINIMUM_VISIBLE_SECONDS * definition.frames_per_second)
    seen = Counter(item.identity for frame in frames for item in frame if is_countable(item))
    loaded = Counter(
        item.identity
        for frame in frames
        for item in frame
        if is_countable(item) and item.cargo_pixels >= MINIMUM_CARGO_PIXELS
    )
    problems: list[str] = []
    if len(frames) != expected_frames:
        problems.append(f"the recording has {len(frames)} frames, not {expected_frames}")
    unclaimed = frames_with_unclaimed_vehicles(unclaimed_pixels)
    if unclaimed:
        problems.append(f"a vehicle without ground truth is visible in {unclaimed} frames")
    for vehicle in plan.vehicles:
        if vehicle.role == Role.FILLER:
            continue
        name = f"{vehicle.identity} ({vehicle.role})"
        if seen[vehicle.identity] < needed:
            problems.append(f"{name} is not clearly seen")
        elif vehicle.cargo is not None and loaded[vehicle.identity] < needed:
            problems.append(f"the cargo of {name} is not clearly seen")
    clearly_seen = sum(1 for count in seen.values() if count >= needed)
    if definition.usage == Usage.SHOWCASE:
        target = next(vehicle.identity for vehicle in plan.vehicles if vehicle.role == Role.TARGET)
        widest = max((item.box.width for frame in frames for item in frame if item.identity == target), default=0)
        if widest < SHOWCASE_WIDTH_SHARE * frame_width:
            problems.append("the target never fills a quarter of the frame width")
    elif clearly_seen < MINIMUM_VEHICLES:
        problems.append(f"only {clearly_seen} vehicles are clearly seen, at least {MINIMUM_VEHICLES} are needed")
    return problems
