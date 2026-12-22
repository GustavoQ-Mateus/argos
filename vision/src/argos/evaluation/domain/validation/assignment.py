import numpy as np
from numpy.typing import NDArray

Scores = NDArray[np.float64]
Indexes = NDArray[np.int64]
INFINITY = float("inf")


def best_assignment(scores: Scores) -> list[tuple[int, int]]:
    rows, columns = scores.shape
    if rows == 0 or columns == 0:
        return []
    if rows > columns:
        return sorted((row, column) for column, row in best_assignment(scores.T))
    return _solve(-np.asarray(scores, dtype=np.float64))


def _solve(cost: Scores) -> list[tuple[int, int]]:
    rows, columns = cost.shape
    row_potential = np.zeros(rows + 1)
    column_potential = np.zeros(columns + 1)
    owner = np.zeros(columns + 1, dtype=np.int64)
    for row in range(1, rows + 1):
        _augment(cost, row, row_potential, column_potential, owner)
    return sorted((int(owner[column]) - 1, column - 1) for column in range(1, columns + 1) if owner[column] != 0)


def _augment(cost: Scores, row: int, row_potential: Scores, column_potential: Scores, owner: Indexes) -> None:
    columns = cost.shape[1]
    owner[0] = row
    current_column = 0
    minimum_slack = np.full(columns + 1, INFINITY)
    previous = np.zeros(columns + 1, dtype=np.int64)
    visited = np.zeros(columns + 1, dtype=bool)
    while owner[current_column] != 0:
        visited[current_column] = True
        current_row = int(owner[current_column])
        slack = np.concatenate(([INFINITY], cost[current_row - 1] - row_potential[current_row] - column_potential[1:]))
        improved = ~visited & (slack < minimum_slack)
        minimum_slack[improved] = slack[improved]
        previous[improved] = current_column
        candidates = np.where(visited, INFINITY, minimum_slack)
        next_column = int(np.argmin(candidates))
        delta = float(candidates[next_column])
        row_potential[owner[visited]] += delta
        column_potential[visited] -= delta
        minimum_slack[~visited] -= delta
        current_column = next_column
    _flip_path(previous, owner, current_column)


def _flip_path(previous: Indexes, owner: Indexes, end_column: int) -> None:
    column = end_column
    while column:
        before = int(previous[column])
        owner[column] = owner[before]
        column = before
