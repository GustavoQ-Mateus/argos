import math

from argos.evaluation.domain.framing import project
from argos.evaluation.domain.ground_truth import CameraModel
from argos.evaluation.domain.junction import (
    ARRIVAL_DISTANCE_METERS,
    MAXIMUM_LAMP_VIEW_DEGREES,
    MINIMUM_TARGET_WIDTH_SHARE,
    RED_HOLD_SECONDS,
    LightCycle,
    LightPhase,
    StopPoint,
    camera_poses,
    clear_the_lane,
    distinct_junctions,
    stopped_car_corners,
)
from argos.evaluation.domain.planner import Role, plan_scenario
from argos.evaluation.domain.scenario import ScenarioDefinition, Usage, Weather

CAMERA = CameraModel(1920, 1080, 60.0)
SHOWCASE = ScenarioDefinition("showcase01", Usage.SHOWCASE, 3032, Weather.SUNNY, 40, 30)


def light_box(forward: float, right: float, up: float) -> tuple[tuple[float, float, float], ...]:
    return tuple(
        (forward + step_forward, right + step_right, up + step_up)
        for step_forward in (-0.2, 0.2)
        for step_right in (-0.2, 0.2)
        for step_up in (-0.5, 0.5)
    )


def stop(
    *boxes: tuple[tuple[float, float, float], ...], junction: int = 1, x: float = 0.0, side: int = -1
) -> StopPoint:
    return StopPoint(7, junction, (x, 0.0, 0.0), (1.0, 0.0, 0.0), boxes, side)


FAR_SIDE = stop(light_box(25.0, 4.0, 5.0))


def test_every_camera_pose_shows_the_stopped_car_and_the_light_inside_the_margins() -> None:
    poses = camera_poses(FAR_SIDE, CAMERA)

    assert poses
    for pose in poses:
        columns, rows, depth = project(pose.position, pose.pitch_degrees, pose.yaw_degrees, CAMERA, pose.points)
        assert depth.min() > 0
        assert columns.min() >= CAMERA.width * 0.03
        assert columns.max() <= CAMERA.width * 0.97
        assert rows.min() >= CAMERA.height * 0.03
        assert rows.max() <= CAMERA.height * 0.97
        assert pose.target_width_share >= MINIMUM_TARGET_WIDTH_SHARE


def test_a_light_across_the_junction_is_filmed_from_behind_the_car() -> None:
    car = stopped_car_corners(FAR_SIDE)

    poses = camera_poses(FAR_SIDE, CAMERA)

    assert all(pose.position[0] < min(corner[0] for corner in car) for pose in poses)


def test_the_side_away_from_the_other_lane_comes_first() -> None:
    poses = camera_poses(FAR_SIDE, CAMERA)

    assert poses[0].position[1] > 0.0


def test_a_junction_whose_light_cannot_share_the_frame_with_the_car_has_no_pose() -> None:
    behind_every_camera = stop(light_box(-200.0, 0.0, 60.0))

    assert camera_poses(behind_every_camera, CAMERA) == []
    assert camera_poses(stop(), CAMERA) == []


def test_one_approach_of_each_junction_is_kept_in_the_order_of_the_map() -> None:
    points = [stop(junction=4, x=90.0), stop(junction=2, x=50.0), stop(junction=4, x=10.0), stop(junction=9, x=30.0)]

    chosen = distinct_junctions(points)

    assert [(point.junction_id, point.position[0]) for point in chosen] == [(4, 10.0), (9, 30.0), (2, 50.0)]


def test_the_light_turns_red_as_the_target_arrives_and_green_after_it_stood_still() -> None:
    cycle = LightCycle()

    assert cycle.step(0.0, ARRIVAL_DISTANCE_METERS + 5.0, 7.0) is LightPhase.APPROACHING
    assert cycle.step(1.0, ARRIVAL_DISTANCE_METERS, 7.0) is LightPhase.HOLDING
    assert cycle.step(5.0, 3.0, 0.0) is LightPhase.HOLDING
    assert cycle.step(5.0 + RED_HOLD_SECONDS - 0.1, 3.0, 0.0) is LightPhase.HOLDING
    assert cycle.step(5.0 + RED_HOLD_SECONDS, 3.0, 0.0) is LightPhase.RELEASED
    assert cycle.step(20.0, 30.0, 7.0) is LightPhase.RELEASED
    assert cycle.stopped


def test_the_wait_starts_again_if_the_target_creeps_forward() -> None:
    cycle = LightCycle()
    cycle.step(0.0, 10.0, 7.0)
    cycle.step(1.0, 3.0, 0.0)

    cycle.step(2.0, 3.0, 1.0)

    assert cycle.step(1.0 + RED_HOLD_SECONDS, 3.0, 0.0) is LightPhase.HOLDING


def test_nothing_drives_ahead_of_the_target_in_its_lane() -> None:
    plan = plan_scenario(SHOWCASE)

    cleared = clear_the_lane(plan)

    target = next(vehicle for vehicle in cleared.vehicles if vehicle.role == Role.TARGET)
    ahead = [vehicle for vehicle in cleared.vehicles if vehicle.entry_seconds < target.entry_seconds]
    assert ahead
    assert target.lane == 0
    assert {vehicle.lane for vehicle in ahead} == {1}
    assert [(vehicle.identity, vehicle.model, vehicle.cargo) for vehicle in cleared.vehicles] == [
        (vehicle.identity, vehicle.model, vehicle.cargo) for vehicle in plan.vehicles
    ]


NEAR_CORNER = stop(light_box(1.0, 4.0, 3.0))


def test_a_light_at_the_near_corner_is_never_filmed_from_behind_its_lamps() -> None:
    poses = camera_poses(NEAR_CORNER, CAMERA)

    assert poses
    assert all(pose.position[0] < 0.8 for pose in poses)


def test_a_light_seen_almost_from_its_side_is_refused() -> None:
    beside_the_camera = stop(light_box(-2.0, 4.0, 3.0))

    for pose in camera_poses(beside_the_camera, CAMERA):
        ahead = -2.0 - pose.position[0]
        aside = abs(4.0 - pose.position[1])
        assert math.degrees(math.atan2(aside, ahead)) <= MAXIMUM_LAMP_VIEW_DEGREES
