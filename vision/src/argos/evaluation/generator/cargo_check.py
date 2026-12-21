from dataclasses import dataclass

from argos.evaluation.domain.acceptance import MINIMUM_WIDTH_PIXELS, cargo_placement, misplacement
from argos.evaluation.domain.framing import MINIMUM_UNOBSTRUCTED_SHARE
from argos.evaluation.domain.ground_truth import Observation, observe
from argos.evaluation.domain.planner import PlannedVehicle, ScenarioPlan
from argos.evaluation.generator.ports import CargoTrial, Recording

MINIMUM_START_METERS = 1.0


@dataclass(frozen=True, slots=True)
class CargoCheck:
    problems: list[str]
    entries: list[dict[str, object]]


def seen_whole(observation: Observation, identity: str) -> bool:
    item = next((found for found in observation.annotations if found.identity == identity), None)
    return item is not None and item.visible_share >= MINIMUM_UNOBSTRUCTED_SHARE


def cargo_problem(observation: Observation, identity: str) -> str | None:
    placement = cargo_placement(observation.cargo_fits, identity)
    if placement is None:
        return f"the cargo of {identity} is not above the roof of the car seen whole"
    complaint = misplacement(placement)
    return None if complaint is None else f"the cargo of {identity} {complaint}"


def movement_problem(trial: CargoTrial, vehicle: PlannedVehicle) -> str | None:
    if trial.moved_meters >= MINIMUM_START_METERS:
        return None
    return f"{vehicle.identity} ({vehicle.role}) did not move with its cargo"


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
        observation = observe(trial.shot.sensors, recording.camera, trial.shot.vehicles, MINIMUM_WIDTH_PIXELS)
        judged = seen_whole(observation, vehicle.identity)
        entry |= {"moved_meters": round(trial.moved_meters, 2), "placement_judged": judged}
        found = (cargo_problem(observation, vehicle.identity) if judged else None, movement_problem(trial, vehicle))
        problems.extend(problem for problem in found if problem is not None)
    return CargoCheck(problems, entries)
