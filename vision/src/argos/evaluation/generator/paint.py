import time
import traceback
from collections.abc import Callable, Mapping
from dataclasses import asdict
from pathlib import Path

import numpy as np

from argos.evaluation.domain.ground_truth import CameraModel, owners, vehicle_pixels
from argos.evaluation.domain.paint import (
    REFERENCE_PAINTS,
    Mask,
    PaintCandidate,
    Picture,
    calibration_candidates,
    measured_paint,
    paint_mask,
)
from argos.evaluation.domain.planner import plan_scenario
from argos.evaluation.domain.png import encode_png
from argos.evaluation.domain.scenario import ScenarioDefinition, Usage, Weather
from argos.evaluation.domain.views import MEASURED_VIEW
from argos.evaluation.generator.ports import Recording, Shot, Simulator
from argos.evaluation.generator.records import REPORT_NAME, write_json
from argos.evaluation.generator.samples import rgb_of

PAINT_FOLDER = "paint"
PAINT_SEED = 1001
PAINT_PLAN_SECONDS = 60
PAINT_PLAN_FRAMES_PER_SECOND = 10
PAINT_MODELS = ("vehicle.nissan.patrol", "vehicle.kia.niro")
PAINT_WEATHERS = (Weather.SUNNY, Weather.CLOUDY)
MINIMUM_BODYWORK_PIXELS = 500
ROAD_TAG = 1
CROP_MARGIN_PIXELS = 20


def picture_of(shot: Shot, camera: CameraModel) -> Picture:
    return np.frombuffer(rgb_of(shot.bgra, camera.width, camera.height), dtype=np.uint8).reshape(
        camera.height, camera.width, 3
    )


def bodywork_of(recording: Recording, model: str) -> Mask:
    first, second = (recording.portrait(model, rgb) for rgb in REFERENCE_PAINTS)
    labels = owners(first.sensors, recording.camera, first.vehicles, vehicle_pixels(first.sensors))
    mask = paint_mask(picture_of(first, recording.camera), picture_of(second, recording.camera), labels == 0)
    if np.count_nonzero(mask) < MINIMUM_BODYWORK_PIXELS:
        raise RuntimeError(f"the bodywork of {model} could not be told apart in the picture")
    return mask


def save_crop(picture: Picture, bodywork: Mask, path: Path) -> None:
    rows, columns = np.nonzero(bodywork)
    top, left = max(0, int(rows.min()) - CROP_MARGIN_PIXELS), max(0, int(columns.min()) - CROP_MARGIN_PIXELS)
    crop = picture[top : int(rows.max()) + CROP_MARGIN_PIXELS, left : int(columns.max()) + CROP_MARGIN_PIXELS]
    path.write_bytes(encode_png(crop.tobytes(), crop.shape[1], crop.shape[0]))


def file_name(weather: Weather, model: str, candidate: PaintCandidate) -> str:
    red, green, blue = candidate.rgb
    return f"{weather}-{model.rsplit('.', 1)[-1]}-{candidate.color}-{red}-{green}-{blue}.png"


def road_median(picture: Picture, shot: Shot) -> list[int]:
    road = picture[shot.sensors.tags == ROAD_TAG]
    return [round(float(value)) for value in np.median(road, axis=0)]


def measure_candidate(
    recording: Recording, weather: Weather, model: str, candidate: PaintCandidate, bodywork: Mask, folder: Path
) -> Mapping[str, object]:
    shot = recording.portrait(model, candidate.rgb)
    picture = picture_of(shot, recording.camera)
    name = file_name(weather, model, candidate)
    save_crop(picture, bodywork, folder / name)
    return {
        "weather": weather,
        "model": model,
        "color": candidate.color,
        "rgb": list(candidate.rgb),
        "current": candidate.current,
        "file": name,
        "road_median": road_median(picture, shot),
    } | asdict(measured_paint(picture, bodywork))


def photograph_weather(
    simulator: Simulator,
    weather: Weather,
    folder: Path,
    measurements: list[Mapping[str, object]],
    errors: list[dict[str, object]],
) -> Mapping[str, object]:
    definition = ScenarioDefinition(
        PAINT_FOLDER, Usage.VALIDATION, PAINT_SEED, weather, PAINT_PLAN_SECONDS, PAINT_PLAN_FRAMES_PER_SECOND
    )
    with simulator.record(plan_scenario(definition), MEASURED_VIEW) as recording:
        for model in PAINT_MODELS:
            try:
                bodywork = bodywork_of(recording, model)
                for candidate in calibration_candidates():
                    measurements.append(measure_candidate(recording, weather, model, candidate, bodywork, folder))
            except Exception as error:
                traceback.print_exc()
                errors.append({"weather": weather, "model": model, "error": str(error)})
        return dict(recording.details)


def capture_paint(
    simulator: Simulator, results: Path, clock: Callable[[], float] = time.monotonic
) -> Mapping[str, object]:
    started = clock()
    folder = results / PAINT_FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    (folder / REPORT_NAME).unlink(missing_ok=True)
    measurements: list[Mapping[str, object]] = []
    errors: list[dict[str, object]] = []
    recording_details: Mapping[str, object] = {}
    for weather in PAINT_WEATHERS:
        try:
            recording_details = photograph_weather(simulator, weather, folder, measurements, errors)
        except Exception as error:
            traceback.print_exc()
            errors.append({"weather": weather, "model": "every model", "error": str(error)})
    report: dict[str, object] = {
        "passed": not errors,
        "problems": [f"{item['model']} in {item['weather']}: {item['error']}" for item in errors],
        "measurements": measurements,
        "errors": errors,
        "profile": MEASURED_VIEW.profile,
        "recording": recording_details,
        "wall_seconds": round(clock() - started, 1),
    }
    write_json(folder / REPORT_NAME, report)
    return report
