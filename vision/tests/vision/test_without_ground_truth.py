import subprocess
import sys
from pathlib import Path

VISION_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = """
import sys

sys.modules["argos.evaluation"] = None
from argos.vision.domain.process import process_video
from tests.vision.support import FakeDetector, FakeObserver, FakeSource, FakeTracker, box, limits
from argos.vision.domain.detection import Detection
from argos.vision.domain.features import VehicleType

detector = FakeDetector(lambda _: [Detection(box(), 0.9, VehicleType.CAR)])
result = process_video(FakeSource(20), detector, FakeTracker(), FakeObserver(), limits())
assert len(result.indexed.passages) == 1
assert not any(name.startswith("argos.evaluation") and module is not None for name, module in sys.modules.items())
print("ok")
"""


def test_the_use_case_runs_when_the_evaluation_context_cannot_be_imported() -> None:
    result = subprocess.run(
        [sys.executable, "-c", SCRIPT], cwd=VISION_ROOT, capture_output=True, text=True, check=False
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "ok"
