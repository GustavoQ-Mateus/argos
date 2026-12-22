import itertools
from pathlib import Path

import pytest

from argos.platform.config import REPOSITORY_ROOT
from argos.vision.domain.detection import Detection
from argos.vision.domain.recorded import above_threshold

DATA_DIR = REPOSITORY_ROOT / "data"
SESSION_RESULTS = DATA_DIR / "carla-probe" / "session-20261221T235820Z" / "results"
FRAMES = 16
BATCH = 8
THRESHOLD = 0.5
FLOOR = 0.05
TOLERANCE = 1e-3


def comparable(found: Detection) -> tuple[float, float, float, float, float, str]:
    box = found.box
    return (box.left, box.top, box.width, box.height, found.confidence, found.vehicle_type.value)


@pytest.mark.integration
def test_the_detector_at_the_pipeline_threshold_equals_the_recording_filtered_at_the_same_threshold() -> None:
    pytest.importorskip("rfdetr")
    if not (SESSION_RESULTS / "scenarios" / "val01" / "video.webm").is_file():
        pytest.skip("the validation scenarios are not on this machine")
    from argos.evaluation.adapters.validation_scenarios import admit_scenarios
    from argos.platform.manifest.store import read_manifest
    from argos.vision.assembly import load_detector, open_source

    admitted = admit_scenarios(["val01"], SESSION_RESULTS, read_manifest(), ["val01"])[0]
    source = open_source(DATA_DIR, Path(admitted.video.path), "val01")
    frames = list(itertools.islice(source.frames(), FRAMES))
    live = load_detector(DATA_DIR, "small", "fp32", THRESHOLD)
    recorder = load_detector(DATA_DIR, "small", "fp32", FLOOR)

    for start in range(0, FRAMES, BATCH):
        batch = frames[start : start + BATCH]
        expected = live.detect(batch)
        recorded = recorder.detect(batch)
        for live_found, floor_found in zip(expected, recorded, strict=True):
            filtered = above_threshold(tuple(floor_found), THRESHOLD)
            assert len(filtered) == len(live_found)
            for left, right in zip(sorted(map(comparable, live_found)), sorted(map(comparable, filtered)), strict=True):
                assert left[5] == right[5]
                assert left[:5] == pytest.approx(right[:5], abs=TOLERANCE)
