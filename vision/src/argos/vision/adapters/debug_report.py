import json
from dataclasses import asdict
from pathlib import Path

from argos.vision.adapters.limits_file import ResolvedLimits
from argos.vision.domain.records import ProcessResult

REPORT_SUFFIX = ".debug.json"


def write_debug_report(
    path: Path,
    result: ProcessResult,
    resolved: ResolvedLimits,
    peak_video_memory_bytes: int | None,
    wall_seconds: float,
) -> None:
    video = result.indexed.video
    document = {
        "provisional": resolved.provisional,
        "camera_id": video.camera_id,
        "video": {
            "path": video.path,
            "frames_per_second": video.frames_per_second,
            "width": video.width,
            "height": video.height,
            "duration_seconds": video.duration_seconds,
        },
        "frames": result.frames,
        "passages": len(result.indexed.passages),
        "seconds_by_stage": asdict(result.seconds),
        "wall_seconds": wall_seconds,
        "peak_video_memory_bytes": peak_video_memory_bytes,
        "models": [asdict(model) for model in result.indexed.models],
        "limits": {
            "detection_threshold": resolved.detection_threshold,
            **asdict(resolved.limits),
            "tracker": dict(resolved.tracker_parameters),
        },
        "limit_origins": dict(resolved.origins),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
