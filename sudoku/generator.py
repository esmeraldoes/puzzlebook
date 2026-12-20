"""Make puzzles of a chosen level.

1. Fill a random complete grid (the solution).
2. Remove givens in symmetric pairs (cell i and its mirror 80-i), in random
   order. A removal is kept only if the puzzle still has exactly one solution
   (exact solver) and can still be solved with the techniques allowed for the
   level (human-style solver). Otherwise the pair goes back.
3. Grade the result. Keep it only if its hardest needed technique is exactly
   the level asked for (e.g. a "Hard" puzzle must need X-Wing, XY-Wing or
   Swordfish); otherwise start again with a new grid.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from .grid import Grid, clue_count
from .logic import Grade, grade
from .solver import count_solutions, random_solved_grid

LEVELS = {
    # tier: hardest technique family allowed and required
    # min_clues: Easy keeps more givens so it feels like an easy book
    "easy": {"tier": 0, "min_clues": 34},
    "medium": {"tier": 1, "min_clues": 26},
    "hard": {"tier": 2, "min_clues": 22},
}


class GenerationError(Exception):
    pass


@dataclass
class Puzzle:
    givens: Grid
    solution: Grid
    level: str
    grade: Grade
    solutions_found: int  # from the exact solver; must be 1

    @property
    def clues(self) -> int:
        return clue_count(self.givens)


def _matches(level: str, g: Grade) -> bool:
    tier = LEVELS[level]["tier"]
    return g.solved and max(g.tier, 0) == tier


def generate(level: str, rng: random.Random | None = None, max_attempts: int = 400) -> Puzzle:
    if level not in LEVELS:
        raise ValueError(f"unknown level {level!r}")
    rng = rng or random.Random()
    tier, min_clues = LEVELS[level]["tier"], LEVELS[level]["min_clues"]

    for _ in range(max_attempts):
        solution = random_solved_grid(rng)
        puzzle = solution[:]
        order = list(range(41))  # 0..40: cell 40 is the centre, its own mirror
        rng.shuffle(order)
        for i in order:
            pair = {i, 80 - i}
            if clue_count(puzzle) - len(pair) < min_clues:
                continue
            trial = puzzle[:]
            for j in pair:
                trial[j] = 0
            if count_solutions(trial, 2) != 1:
                continue
            if not grade(trial, max_tier=tier).solved:
                continue
            puzzle = trial

        g = grade(puzzle)
        if _matches(level, g):
            found = count_solutions(puzzle, 2)
            if found != 1:  # can't happen: every removal was checked; re-checked as the proof
                continue
            return Puzzle(puzzle, solution, level, g, found)
    raise GenerationError(f"no {level} puzzle found in {max_attempts} attempts")
