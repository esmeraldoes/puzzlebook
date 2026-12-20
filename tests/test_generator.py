import random

import pytest

from sudoku.generator import LEVELS, generate
from sudoku.grid import is_valid_solution
from sudoku.solver import count_solutions

LEVEL_NAMES = list(LEVELS)


def _all(generated):
    return [p for puzzles in generated.values() for p in puzzles]


def test_every_puzzle_has_exactly_one_solution(generated):
    for p in _all(generated):
        assert count_solutions(p.givens, limit=2) == 1
        assert p.solutions_found == 1


def test_solution_is_valid_and_matches_the_givens(generated):
    for p in _all(generated):
        assert is_valid_solution(p.solution)
        assert all(g in (0, s) for g, s in zip(p.givens, p.solution))


@pytest.mark.parametrize("level", LEVEL_NAMES)
def test_puzzles_are_graded_at_their_level(generated, level):
    for p in generated[level]:
        assert p.level == level
        assert p.grade.solved
        assert p.grade.level == level


@pytest.mark.parametrize("level", LEVEL_NAMES)
def test_clue_count_respects_the_minimum(generated, level):
    for p in generated[level]:
        assert p.clues >= LEVELS[level]["min_clues"]


def test_givens_are_symmetric(generated):
    for p in _all(generated):
        assert all(bool(p.givens[i]) == bool(p.givens[80 - i]) for i in range(81))


def test_harder_levels_score_higher_on_average(generated):
    avg = {lvl: sum(p.grade.score for p in ps) / len(ps) for lvl, ps in generated.items()}
    assert avg["easy"] < avg["medium"] < avg["hard"]


def test_same_seed_gives_same_puzzle():
    a = generate("medium", random.Random(42))
    b = generate("medium", random.Random(42))
    assert a.givens == b.givens


def test_unknown_level_is_rejected():
    with pytest.raises((KeyError, ValueError)):
        generate("expert", random.Random(1))
