import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Self

import numpy as np
from numpy.typing import NDArray

from argos.evaluation.domain.validation.assignment import best_assignment
from argos.evaluation.domain.validation.box import Box
from argos.evaluation.domain.validation.overlap import overlap_matrix

ALPHAS = tuple(round(step * 0.05, 2) for step in range(1, 20))
CONTINUITY_ALPHA = 0.5
CLEANING_IOU = 0.5
TOLERANCE = 1e-10

Matrix = NDArray[np.float64]
Indexes = NDArray[np.int64]
FrameMatches = list[tuple[int, int]]


@dataclass(frozen=True, slots=True)
class TrackingFrame:
    truths: Mapping[str, Box]
    ignored: tuple[Box, ...]
    tracks: Mapping[str, Box]


@dataclass(frozen=True, slots=True)
class TrackingCounts:
    true_positives: tuple[int, ...]
    false_negatives: tuple[int, ...]
    false_positives: tuple[int, ...]
    association_sums: tuple[float, ...]
    identity_switches: int
    fragmentations: int

    @property
    def detection_accuracy(self) -> float:
        return _mean(self._detection_by_alpha())

    @property
    def association_accuracy(self) -> float:
        return _mean(self._association_by_alpha())

    @property
    def hota(self) -> float:
        pairs = zip(self._detection_by_alpha(), self._association_by_alpha(), strict=True)
        return _mean([math.sqrt(detection * association) for detection, association in pairs])

    def plus(self, other: Self) -> Self:
        return replace(
            self,
            true_positives=_added(self.true_positives, other.true_positives),
            false_negatives=_added(self.false_negatives, other.false_negatives),
            false_positives=_added(self.false_positives, other.false_positives),
            association_sums=_added(self.association_sums, other.association_sums),
            identity_switches=self.identity_switches + other.identity_switches,
            fragmentations=self.fragmentations + other.fragmentations,
        )

    def _detection_by_alpha(self) -> list[float]:
        return [
            true / max(1, true + missed + extra)
            for true, missed, extra in zip(self.true_positives, self.false_negatives, self.false_positives, strict=True)
        ]

    def _association_by_alpha(self) -> list[float]:
        return [total / max(1, true) for total, true in zip(self.association_sums, self.true_positives, strict=True)]


@dataclass(frozen=True, slots=True)
class _Prepared:
    truth_positions: list[Indexes]
    track_positions: list[Indexes]
    similarities: list[Matrix]
    truth_totals: Matrix
    track_totals: Matrix


class _Continuity:
    def __init__(self) -> None:
        self.identity_switches = 0
        self.fragmentations = 0
        self._last_track: dict[int, int] = {}
        self._interrupted: set[int] = set()

    def observe(self, truth: int, track: int | None) -> None:
        if track is None:
            self._lose(truth)
            return
        if truth in self._interrupted:
            self.fragmentations += 1
            self._interrupted.discard(truth)
        if self._last_track.get(truth, track) != track:
            self.identity_switches += 1
        self._last_track[truth] = track

    def _lose(self, truth: int) -> None:
        if truth in self._last_track:
            self._interrupted.add(truth)


def score_tracking(frames: Sequence[TrackingFrame]) -> TrackingCounts:
    prepared = _prepare([_without_ignored_tracks(frame) for frame in frames])
    alignment = _global_alignment(prepared)
    matches = [_alpha_matches(prepared, alignment[position], alpha) for position, alpha in enumerate(ALPHAS)]
    continuity = _continuity(prepared, matches[ALPHAS.index(CONTINUITY_ALPHA)])
    return _counts(prepared, matches, continuity)


def _mean(values: Sequence[float]) -> float:
    return sum(values) / len(values)


def _added[Number: (int, float)](first: tuple[Number, ...], second: tuple[Number, ...]) -> tuple[Number, ...]:
    return tuple(left + right for left, right in zip(first, second, strict=True))


def _without_ignored_tracks(frame: TrackingFrame) -> TrackingFrame:
    if not frame.tracks or not frame.ignored:
        return frame
    track_ids = list(frame.tracks)
    track_boxes = [frame.tracks[track_id] for track_id in track_ids]
    similarity = overlap_matrix(list(frame.truths.values()), track_boxes)
    matched = {track_ids[column] for _, column in _pairs_above(similarity, CLEANING_IOU)}
    over_ignored = (overlap_matrix(list(frame.ignored), track_boxes) >= CLEANING_IOU).any(axis=0)
    kept = {
        track_id: frame.tracks[track_id]
        for position, track_id in enumerate(track_ids)
        if track_id in matched or not over_ignored[position]
    }
    return replace(frame, tracks=kept)


def _pairs_above(similarity: Matrix, threshold: float) -> FrameMatches:
    return [(row, column) for row, column in best_assignment(similarity) if similarity[row, column] >= threshold]


def _index_of(groups: Sequence[Mapping[str, Box]]) -> dict[str, int]:
    identities = sorted({identity for group in groups for identity in group})
    return {identity: position for position, identity in enumerate(identities)}


def _prepare(frames: Sequence[TrackingFrame]) -> _Prepared:
    truth_index = _index_of([frame.truths for frame in frames])
    track_index = _index_of([frame.tracks for frame in frames])
    truth_totals = np.zeros(len(truth_index))
    track_totals = np.zeros(len(track_index))
    truth_positions: list[Indexes] = []
    track_positions: list[Indexes] = []
    similarities: list[Matrix] = []
    for frame in frames:
        truth_positions.append(np.asarray([truth_index[identity] for identity in frame.truths], dtype=np.int64))
        track_positions.append(np.asarray([track_index[identity] for identity in frame.tracks], dtype=np.int64))
        similarities.append(overlap_matrix(list(frame.truths.values()), list(frame.tracks.values())))
        truth_totals[truth_positions[-1]] += 1
        track_totals[track_positions[-1]] += 1
    return _Prepared(truth_positions, track_positions, similarities, truth_totals, track_totals)


def _global_alignment(prepared: _Prepared) -> Matrix:
    alphas = np.asarray(ALPHAS)
    potential = np.zeros((len(ALPHAS), len(prepared.truth_totals), len(prepared.track_totals)))
    for truths, tracks, similarity in zip(
        prepared.truth_positions, prepared.track_positions, prepared.similarities, strict=True
    ):
        above = similarity[None, :, :] >= alphas[:, None, None] - TOLERANCE
        potential[np.ix_(np.arange(len(ALPHAS)), truths, tracks)] += above
    union = prepared.truth_totals[None, :, None] + prepared.track_totals[None, None, :] - potential
    return potential / np.maximum(1.0, union)


def _alpha_matches(prepared: _Prepared, alignment: Matrix, alpha: float) -> list[FrameMatches]:
    return [
        _frame_matches(truths, tracks, similarity, alignment, alpha)
        for truths, tracks, similarity in zip(
            prepared.truth_positions, prepared.track_positions, prepared.similarities, strict=True
        )
    ]


def _frame_matches(
    truths: Indexes, tracks: Indexes, similarity: Matrix, alignment: Matrix, alpha: float
) -> FrameMatches:
    if similarity.size == 0:
        return []
    allowed = similarity >= alpha - TOLERANCE
    score = alignment[np.ix_(truths, tracks)] * similarity * allowed
    return [
        (int(truths[row]), int(tracks[column]))
        for row, column in best_assignment(score)
        if score[row, column] > TOLERANCE
    ]


def _continuity(prepared: _Prepared, matches: list[FrameMatches]) -> _Continuity:
    continuity = _Continuity()
    for truths, frame_matches in zip(prepared.truth_positions, matches, strict=True):
        matched = dict(frame_matches)
        for truth in truths:
            continuity.observe(int(truth), matched.get(int(truth)))
    return continuity


def _counts(prepared: _Prepared, matches: list[list[FrameMatches]], continuity: _Continuity) -> TrackingCounts:
    truth_count = int(prepared.truth_totals.sum())
    track_count = int(prepared.track_totals.sum())
    true_positives: list[int] = []
    association_sums: list[float] = []
    for per_frame in matches:
        pair_counts = np.zeros((len(prepared.truth_totals), len(prepared.track_totals)))
        for frame_matches in per_frame:
            for truth, track in frame_matches:
                pair_counts[truth, track] += 1
        union = prepared.truth_totals[:, None] + prepared.track_totals[None, :] - pair_counts
        true_positives.append(int(pair_counts.sum()))
        association_sums.append(float((pair_counts * pair_counts / np.maximum(1.0, union)).sum()))
    return TrackingCounts(
        true_positives=tuple(true_positives),
        false_negatives=tuple(truth_count - true for true in true_positives),
        false_positives=tuple(track_count - true for true in true_positives),
        association_sums=tuple(association_sums),
        identity_switches=continuity.identity_switches,
        fragmentations=continuity.fragmentations,
    )
