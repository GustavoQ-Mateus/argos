import math
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from argos.evaluation.domain.ground_truth import CargoFit, VehicleAnnotation
from argos.evaluation.domain.planner import Role, ScenarioPlan
from argos.evaluation.domain.scenario import Usage
from argos.evaluation.domain.traffic import STOPPED_SECONDS, TrafficFailures

MINIMUM_WIDTH_PIXELS = 64
MINIMUM_VISIBLE_SHARE = 0.5
MINIMUM_VISIBLE_SECONDS = 0.5
MINIMUM_CARGO_PIXELS = 50
MINIMUM_CARGO_INSIDE_SHARE = 0.95
MAXIMUM_ROOF_GAP_METERS = 0.12
MINIMUM_CARGO_HEIGHT_SHARE = 0.7
MINIMUM_VEHICLES = 12
SHOWCASE_WIDTH_SHARE = 0.25
MINIMUM_UNCLAIMED_PIXELS = 1024
NO_TRAFFIC_FAILURES = TrafficFailures()


def is_countable(annotation: VehicleAnnotation) -> bool:
    return annotation.box.width >= MINIMUM_WIDTH_PIXELS and annotation.visible_share >= MINIMUM_VISIBLE_SHARE


def frames_with_unclaimed_vehicles(unclaimed_pixels: Sequence[int]) -> int:
    return sum(1 for pixels in unclaimed_pixels if pixels >= MINIMUM_UNCLAIMED_PIXELS)


@dataclass(frozen=True, slots=True)
class CargoPlacement:
    share_inside_box: float
    roof_gap_meters: float
    height_share: float


def cargo_placement(fits: Sequence[CargoFit], identity: str) -> CargoPlacement | None:
    judged = [fit for fit in fits if fit.identity == identity and fit.pixels >= MINIMUM_CARGO_PIXELS]
    if not judged:
        return None
    share = sum(fit.pixels_inside for fit in judged) / sum(fit.pixels for fit in judged)
    gap = min(fit.roof_gap_meters for fit in judged)
    return CargoPlacement(share, gap, max(fit.height_share for fit in judged))


def misplacement(placement: CargoPlacement) -> str | None:
    if placement.roof_gap_meters > MAXIMUM_ROOF_GAP_METERS:
        centimeters = round(placement.roof_gap_meters * 100)
        return f"does not rest on the roof: its lowest point is {centimeters} cm above it"
    if placement.height_share < MINIMUM_CARGO_HEIGHT_SHARE:
        shown = round(placement.height_share * 100)
        return f"is sunk into the roof: only {shown}% of its height shows"
    if placement.share_inside_box < MINIMUM_CARGO_INSIDE_SHARE:
        share = round(placement.share_inside_box * 100)
        return f"is not where it should be: only {share}% of its pixels fall inside its box"
    return None


def cargo_complaint(cargo_fits: Sequence[CargoFit], identity: str) -> str | None:
    placement = cargo_placement(cargo_fits, identity)
    return None if placement is None else misplacement(placement)


def traffic_problems(plan: ScenarioPlan, traffic: TrafficFailures) -> list[str]:
    roles = {vehicle.identity: vehicle.role for vehicle in plan.vehicles}
    unplaced = [
        f"{identity} ({roles[identity]}) was never placed: its entry stayed blocked"
        for identity in traffic.never_placed
    ]
    stopped = [
        f"{identity} ({roles[identity]}) stood still for {STOPPED_SECONDS:.0f} seconds or more"
        for identity in traffic.stopped
    ]
    light = [] if traffic.light is None else [traffic.light]
    return light + unplaced + stopped


def recording_problems(
    plan: ScenarioPlan,
    frame_count: int,
    unclaimed_pixels: Sequence[int],
    traffic: TrafficFailures,
) -> list[str]:
    definition = plan.definition
    expected_frames = definition.duration_seconds * definition.frames_per_second
    problems: list[str] = []
    if frame_count != expected_frames:
        problems.append(f"the recording has {frame_count} frames, not {expected_frames}")
    unclaimed = frames_with_unclaimed_vehicles(unclaimed_pixels)
    if unclaimed:
        problems.append(f"a vehicle without ground truth is visible in {unclaimed} frames")
    return problems + traffic_problems(plan, traffic)


def problems_without_visibility(
    plan: ScenarioPlan,
    frame_count: int,
    unclaimed_pixels: Sequence[int],
    cargo_fits: Sequence[CargoFit],
    traffic: TrafficFailures,
) -> list[str]:
    problems = recording_problems(plan, frame_count, unclaimed_pixels, traffic)
    for vehicle in plan.vehicles:
        if vehicle.role == Role.FILLER or vehicle.cargo is None:
            continue
        complaint = cargo_complaint(cargo_fits, vehicle.identity)
        if complaint is not None:
            problems.append(f"the cargo of {vehicle.identity} ({vehicle.role}) {complaint}")
    return problems


def check_scenario(
    plan: ScenarioPlan,
    frames: Sequence[Sequence[VehicleAnnotation]],
    frame_width: int,
    unclaimed_pixels: Sequence[int] = (),
    cargo_fits: Sequence[CargoFit] = (),
    traffic: TrafficFailures = NO_TRAFFIC_FAILURES,
) -> list[str]:
    definition = plan.definition
    needed = math.ceil(MINIMUM_VISIBLE_SECONDS * definition.frames_per_second)
    seen = Counter(item.identity for frame in frames for item in frame if is_countable(item))
    loaded = Counter(
        item.identity
        for frame in frames
        for item in frame
        if is_countable(item) and item.cargo_pixels >= MINIMUM_CARGO_PIXELS
    )
    problems = recording_problems(plan, len(frames), unclaimed_pixels, traffic)
    for vehicle in plan.vehicles:
        if vehicle.role == Role.FILLER:
            continue
        name = f"{vehicle.identity} ({vehicle.role})"
        if seen[vehicle.identity] < needed:
            problems.append(f"{name} is not clearly seen")
        elif vehicle.cargo is not None:
            placement = cargo_placement(cargo_fits, vehicle.identity)
            complaint = None if placement is None else misplacement(placement)
            if complaint is not None:
                problems.append(f"the cargo of {name} {complaint}")
            elif loaded[vehicle.identity] < needed:
                problems.append(f"the cargo of {name} is not clearly seen")
            elif placement is None:
                problems.append(f"the cargo of {name} is never found above the roof")
    clearly_seen = sum(1 for count in seen.values() if count >= needed)
    if definition.usage == Usage.SHOWCASE:
        target = next(vehicle.identity for vehicle in plan.vehicles if vehicle.role == Role.TARGET)
        widest = max((item.box.width for frame in frames for item in frame if item.identity == target), default=0)
        if widest < SHOWCASE_WIDTH_SHARE * frame_width:
            problems.append("the target never fills a quarter of the frame width")
    elif clearly_seen < MINIMUM_VEHICLES:
        problems.append(f"only {clearly_seen} vehicles are clearly seen, at least {MINIMUM_VEHICLES} are needed")
    return problems
