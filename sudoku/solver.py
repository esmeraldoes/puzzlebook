"""Exact solver: backtracking over bitmasks, always branching on the cell with
the fewest candidates.

`count_solutions(grid, limit=2)` is the uniqueness proof. It explores the whole
search tree, stopping early only once it has found `limit` solutions. If it
returns 1, the tree was searched to the end and no second solution exists.
"""

from __future__ import annotations

import random

from .grid import ALL_CANDIDATES, Grid, box_of, col_of, row_of


def _masks(grid: Grid) -> tuple[list[int], list[int], list[int]] | None:
    rows, cols, boxes = [0] * 9, [0] * 9, [0] * 9
    for i, v in enumerate(grid):
        if v:
            bit = 1 << v
            r, c, b = row_of(i), col_of(i), box_of(i)
            if rows[r] & bit or cols[c] & bit or boxes[b] & bit:
                return None  # the givens already break a rule
            rows[r] |= bit
            cols[c] |= bit
            boxes[b] |= bit
    return rows, cols, boxes


def _search(grid: Grid, limit: int, rng: random.Random | None = None) -> tuple[int, Grid | None]:
    """Number of solutions found (up to `limit`) and the first one."""
    masks = _masks(grid)
    if masks is None:
        return 0, None
    rows, cols, boxes = masks
    cells = grid[:]
    empties = [i for i, v in enumerate(cells) if not v]
    found = 0
    first: Grid | None = None

    def step(n_left: int) -> bool:
        nonlocal found, first
        if n_left == 0:
            found += 1
            if first is None:
                first = cells[:]
            return found >= limit
        # Most constrained empty cell first: keeps the tree small.
        best, best_mask, best_count = -1, 0, 10
        for i in empties:
            if cells[i]:
                continue
            mask = ALL_CANDIDATES & ~(rows[i // 9] | cols[i % 9] | boxes[box_of(i)])
            count = mask.bit_count()
            if count < best_count:
                best, best_mask, best_count = i, mask, count
                if count <= 1:
                    break
        if best_count == 0:
            return False  # dead end
        digits = [d for d in range(1, 10) if best_mask >> d & 1]
        if rng is not None:
            rng.shuffle(digits)
        r, c, b = best // 9, best % 9, box_of(best)
        for d in digits:
            bit = 1 << d
            cells[best] = d
            rows[r] |= bit
            cols[c] |= bit
            boxes[b] |= bit
            done = step(n_left - 1)
            rows[r] &= ~bit
            cols[c] &= ~bit
            boxes[b] &= ~bit
            cells[best] = 0
            if done:
                return True
        return False

    step(len(empties))
    return found, first


def count_solutions(grid: Grid, limit: int = 2) -> int:
    return _search(grid, limit)[0]


def solve(grid: Grid) -> Grid | None:
    return _search(grid, 1)[1]


def has_unique_solution(grid: Grid) -> bool:
    return count_solutions(grid, limit=2) == 1


def random_solved_grid(rng: random.Random) -> Grid:
    """A complete valid grid, different for every rng state."""
    solution = _search([0] * 81, 1, rng)[1]
    assert solution is not None
    return solution
