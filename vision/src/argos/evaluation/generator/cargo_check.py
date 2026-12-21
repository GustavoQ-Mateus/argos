from dataclasses import dataclass

from argos.evaluation.domain.acceptance import MINIMUM_WIDTH_PIXELS, cargo_placement, misplacement
from argos.evaluation.domain.framing import MINIMUM_UNOBSTRUCTED_SHARE
from argos.evaluation.domain.ground_truth import CameraModel, observe
from argos.evaluation.domain.planner import PlannedVehicle, ScenarioPlan
from argos.evaluation.generator.ports import CargoTrial, Recording

MINIMUM_START_METERS = 1.0


@dataclass(frozen=True, slots=True)
class CargoCheck:
    problems: list[str]
    entries: list[dict[str, object]]


def cargo_problem(trial: CargoTrial, camera: CameraModel, identity: str) -> str | None:
    observation = observe(trial.shot.sensors, camera, trial.shot.vehicles, MINIMUM_WIDTH_PIXELS)
    placement = cargo_placement(observation.cargo_fits, identity)
    if placement is not None:
        complaint = misplacement(placement)
        return None if complaint is None else f"the cargo of {identity} {complaint}"
    item = next((found for found in observation.annotations if found.identity == identity), None)
    if item is None or item.visible_share < MINIMUM_UNOBSTRUCTED_SHARE:
        return None
    return f"the cargo of {identity} is not above the roof of the car seen whole"


def trial_problems(trial: CargoTrial, camera: CameraModel, vehicle: PlannedVehicle) -> list[str]:
    problem = cargo_problem(trial, camera, vehicle.identity)
    found = [] if problem is None else [problem]
    if trial.moved_meters < MINIMUM_START_METERS:
        found.append(f"{vehicle.identity} ({vehicle.role}) did not move with its cargo")
    return found


def check_the_cargo(recording: Recording, plan: ScenarioPlan) -> CargoCheck:
    problems: list[str] = []
    entries: list[dict[str, object]] = []
    for vehicle in plan.vehicles:
        if vehicle.cargo is None:
            continue
        trial = recording.try_cargo(vehicle)
        entry: dict[str, object] = {"identity": vehicle.identity, "prop": vehicle.cargo, "placed": trial is not None}
        entries.append(entry)
        if trial is None:
            continue
        entry["moved_meters"] = round(trial.moved_meters, 2)
        problems.extend(trial_problems(trial, recording.camera, vehicle))
    return CargoCheck(problems, entries)
