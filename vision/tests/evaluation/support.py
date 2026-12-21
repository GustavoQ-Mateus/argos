from collections.abc import Mapping, Sequence
from pathlib import Path

from argos.evaluation.probe.crops import Crop
from argos.evaluation.probe.ports import (
    AppearanceTrial,
    BuildInfo,
    Catalogue,
    FrameSink,
    Recording,
    RoofCapture,
    TrafficRun,
)

GOOD_VERSION = "ffmpeg version n8.1 Copyright\nconfiguration: --enable-version3 --disable-debug"
GOOD_ENCODERS = " V....D libvpx-vp9           libvpx VP9 (codec vp9)"


class FakeSimulator:
    def __init__(self, writes_frame: bool = True, recording_seconds: float = 100.0, fails: bool = False) -> None:
        self.writes_frame = writes_frame
        self.recording_seconds = recording_seconds
        self.fails = fails
        self.recorded: list[int] = []

    def versions(self) -> Mapping[str, str]:
        return {"carla_server": "1.0", "carla_client": "1.0"}

    def catalogue(self) -> Catalogue:
        return Catalogue("Town10HD", {"vehicle.nissan.patrol": ["color"]}, ["static.prop.travelcase"])

    def capture_frame(self, destination: Path) -> None:
        if self.fails:
            raise RuntimeError("the server went away")
        if self.writes_frame:
            destination.write_bytes(b"png")

    def objects_added_by_vehicle(self, model: str) -> Sequence[str]:
        return [f"{model}_body"]

    def record_scenario(self, cameras: int, seconds: float, sink: FrameSink, wall_limit_seconds: float) -> Recording:
        self.recorded.append(cameras)
        sink.write(0, b"frame")
        return Recording(cameras, 600, 0, self.recording_seconds * cameras / 8, False)

    def capture_roof_pairs(self, pairs: int, folder: Path, props: Sequence[str]) -> RoofCapture:
        folder.mkdir(parents=True, exist_ok=True)
        crops = [Crop(f"{kind}-{index}.png", kind == "box", 150) for index in range(pairs) for kind in ("empty", "box")]
        sizes = dict.fromkeys(props, (0.5, 0.7, 0.4))
        return RoofCapture(props[0], "rigid", 0.4, sizes, 7.2, crops, [0.8] * pairs, ["vehicle.a: did not fit"])

    def models_with_four_wheels(self) -> Sequence[str]:
        return ["vehicle.b", "vehicle.a"]

    def trial_appearance(self, model: str, items: Sequence[str], folder: Path) -> Sequence[AppearanceTrial]:
        trials = [AppearanceTrial(model, "body", [], "actor.apply_texture", 0.6, None)]
        for item in items:
            if item == "tint":
                trials.append(
                    AppearanceTrial(model, item, ["glass_tint"], "world.apply_color_texture_to_object", 0.1, None)
                )
            else:
                trials.append(AppearanceTrial(model, item, [], "none", None, "no blueprint attribute names this item"))
        return trials

    def drive_traffic(self, seed: int, seconds: float, vehicles: int) -> TrafficRun:
        shift = 0.0 if seed == 20260101 else 5.0
        frames = [
            tuple((float(vehicle) + shift, float(frame), 0.0) for vehicle in range(vehicles)) for frame in range(3)
        ]
        return TrafficRun(frames, True)

    def capture_plate_views(self, model: str, folder: Path) -> Sequence[str]:
        return [f"{model}-rear.png", f"{model}-front.png"]


class FakeSink:
    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.finished = False

    @property
    def blocked_seconds(self) -> float:
        return 12.5

    def write(self, camera: int, frame: bytes) -> None:
        return None

    def finish(self) -> None:
        self.finished = True

    def output_sizes(self) -> Mapping[str, int]:
        return {"camera-0.webm": 1000}


class FakeVideo:
    def __init__(self, version: str = GOOD_VERSION, encoders: str = GOOD_ENCODERS) -> None:
        self.version = version
        self.encoders = encoders
        self.sinks: list[FakeSink] = []

    def build_info(self) -> BuildInfo:
        return BuildInfo(self.version, self.encoders, ["-c:v", "libvpx-vp9"])

    def open_sink(self, cameras: int, folder: Path) -> FakeSink:
        sink = FakeSink(folder)
        self.sinks.append(sink)
        return sink
