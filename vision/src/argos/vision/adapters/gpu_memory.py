import torch


def reset_peak_video_memory() -> None:
    if torch.cuda.is_available():
        torch.cuda.reset_peak_memory_stats()


def peak_video_memory_bytes() -> int | None:
    if not torch.cuda.is_available():
        return None
    return torch.cuda.max_memory_allocated()
