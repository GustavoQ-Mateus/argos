from pathlib import Path

from argos.vision.adapters import gpu_memory
from argos.vision.adapters.ffmpeg_reader import FfmpegReader
from argos.vision.adapters.frame_source import FfmpegFrameSource
from argos.vision.adapters.limits_file import ResolvedLimits
from argos.vision.adapters.rfdetr_detector import RfdetrDetector
from argos.vision.adapters.siglip_observer import SiglipObserver
from argos.vision.adapters.tracker_adapter import TrackerAdapter
from argos.vision.domain.process import process_video
from argos.vision.domain.records import ProcessResult

MODELS_FOLDER = "models"


def run_process(
    data_dir: Path,
    video: Path,
    camera: str,
    detector_size: str,
    tracker_name: str,
    precision: str,
    siglip_precision: str,
    resolved: ResolvedLimits,
) -> tuple[ProcessResult, int | None]:
    reader = FfmpegReader.from_data_dir(data_dir)
    source = FfmpegFrameSource(reader, video, camera, display_path_of(video, data_dir))
    frames_per_second = source.info().frames_per_second
    detector = RfdetrDetector.load(data_dir / MODELS_FOLDER, detector_size, precision, resolved.detection_threshold)
    observer = SiglipObserver.load(data_dir / MODELS_FOLDER, siglip_precision)
    tracker = TrackerAdapter.build(tracker_name, frames_per_second, resolved.tracker_parameters)
    gpu_memory.reset_peak_video_memory()
    result = process_video(source, detector, tracker, observer, resolved.limits)
    return result, gpu_memory.peak_video_memory_bytes()


def display_path_of(video: Path, data_dir: Path) -> str:
    try:
        return video.resolve().relative_to(data_dir.resolve()).as_posix()
    except ValueError:
        return video.name
