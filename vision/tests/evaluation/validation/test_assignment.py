import itertools

import numpy as np

from argos.evaluation.domain.validation.assignment import best_assignment

SEED = 20261222
RANDOM_CASES = 40


def total(scores: np.ndarray, pairs: list[tuple[int, int]]) -> float:
    return float(sum(scores[row, column] for row, column in pairs))


def brute_force_total(scores: np.ndarray) -> float:
    rows, columns = int(scores.shape[0]), int(scores.shape[1])
    if rows <= columns:
        return max(
            sum(float(scores[row, column]) for row, column in enumerate(chosen))
            for chosen in itertools.permutations(range(columns), rows)
        )
    return max(
        sum(float(scores[row, column]) for column, row in enumerate(chosen))
        for chosen in itertools.permutations(range(rows), columns)
    )


def test_a_matrix_without_rows_has_no_pairs() -> None:
    pairs = best_assignment(np.zeros((0, 3)))

    assert pairs == []


def test_the_diagonal_wins_when_it_has_the_highest_scores() -> None:
    scores = np.array([[0.9, 0.1], [0.2, 0.8]])

    pairs = best_assignment(scores)

    assert pairs == [(0, 0), (1, 1)]


def test_the_total_matters_more_than_the_best_single_score() -> None:
    scores = np.array([[0.9, 0.8], [0.8, 0.0]])

    pairs = best_assignment(scores)

    assert pairs == [(0, 1), (1, 0)]


def test_more_rows_than_columns_leaves_the_weakest_row_out() -> None:
    scores = np.array([[0.1], [0.7], [0.3]])

    pairs = best_assignment(scores)

    assert pairs == [(1, 0)]


def test_more_columns_than_rows_leaves_a_column_out() -> None:
    scores = np.array([[0.2, 0.9, 0.1]])

    pairs = best_assignment(scores)

    assert pairs == [(0, 1)]


def test_random_matrices_reach_the_total_of_the_exhaustive_search() -> None:
    generator = np.random.default_rng(SEED)
    for _ in range(RANDOM_CASES):
        rows, columns = int(generator.integers(1, 6)), int(generator.integers(1, 6))
        scores = generator.random((rows, columns))

        pairs = best_assignment(scores)

        assert np.isclose(total(scores, pairs), brute_force_total(scores))
        assert len(pairs) == min(rows, columns)
