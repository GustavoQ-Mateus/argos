from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from argos.evaluation.domain.validation.box import Box
from argos.evaluation.domain.validation.overlap import overlap_matrix

IOU_THRESHOLD = 0.5
RECALL_POINTS = 101


@dataclass(frozen=True, slots=True)
class ScoredBox:
    box: Box
    score: float


@dataclass(frozen=True, slots=True)
class DetectionFrame:
    truths: tuple[Box, ...]
    ignored: tuple[Box, ...]
    detections: tuple[ScoredBox, ...]


def average_precision(frames: Sequence[DetectionFrame], iou_threshold: float = IOU_THRESHOLD) -> float:
    truth_count = sum(len(frame.truths) for frame in frames)
    if truth_count == 0:
        raise ValueError("there is no counted vehicle to measure against")
    ranked = sorted((outcome for frame in frames for outcome in _outcomes(frame, iou_threshold)), key=_by_score)
    if not ranked:
        return 0.0
    hits = np.asarray([hit for _, hit in ranked], dtype=bool)
    return _area_under_curve(hits, truth_count)


def _by_score(outcome: tuple[float, bool]) -> float:
    return -outcome[0]


def _outcomes(frame: DetectionFrame, iou_threshold: float) -> list[tuple[float, bool]]:
    detections = sorted(frame.detections, key=lambda detection: -detection.score)
    boxes = [detection.box for detection in detections]
    against_truths = overlap_matrix(boxes, frame.truths)
    against_ignored = overlap_matrix(boxes, frame.ignored)
    taken: set[int] = set()
    outcomes: list[tuple[float, bool]] = []
    for position, detection in enumerate(detections):
        truth = _best_free_truth(against_truths[position], taken, iou_threshold)
        if truth is not None:
            taken.add(truth)
            outcomes.append((detection.score, True))
            continue
        if not _covers_ignored(against_ignored[position], iou_threshold):
            outcomes.append((detection.score, False))
    return outcomes


def _best_free_truth(overlaps: np.ndarray, taken: set[int], iou_threshold: float) -> int | None:
    best: int | None = None
    best_overlap = iou_threshold
    for truth, overlap in enumerate(overlaps):
        if truth in taken or overlap < best_overlap:
            continue
        best, best_overlap = truth, float(overlap)
    return best


def _covers_ignored(overlaps: np.ndarray, iou_threshold: float) -> bool:
    return bool(overlaps.size and overlaps.max() >= iou_threshold)


def _area_under_curve(hits: np.ndarray, truth_count: int) -> float:
    true_positives = np.cumsum(hits)
    false_positives = np.cumsum(~hits)
    recall = true_positives / truth_count
    precision = true_positives / (true_positives + false_positives)
    envelope = np.maximum.accumulate(precision[::-1])[::-1]
    points = np.arange(RECALL_POINTS) / (RECALL_POINTS - 1)
    indexes = np.searchsorted(recall, points, side="left")
    sampled = np.where(indexes < len(envelope), envelope[np.minimum(indexes, len(envelope) - 1)], 0.0)
    return float(sampled.mean())
