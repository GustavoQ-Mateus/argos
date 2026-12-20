from dataclasses import dataclass
from pathlib import Path

from argos.evaluation.probe.ports import ProbeSimulator, VideoTool


@dataclass(frozen=True, slots=True)
class ProbeContext:
    simulator: ProbeSimulator
    output: Path
    video: VideoTool | None
