import pytest

from sudoku.grid import parse
from sudoku.logic import grade

from .test_solver import INKALA, WIKIPEDIA, WIKIPEDIA_SOLUTION


def test_singles_only_puzzle_grades_easy():
    g = grade(WIKIPEDIA)
    assert g.solved and g.level == "easy"
    assert set(g.uses) <= {"Naked single", "Hidden single"}
    assert g.score > 0


def test_grader_never_guesses():
    # The grader only uses the listed techniques; this puzzle needs more than that,
    # so it reports "stuck" instead of guessing. The generator rejects such puzzles.
    g = grade(INKALA)
    assert not g.solved and g.level is None
    assert g.stuck_at is not None


def test_solved_grid_needs_nothing():
    g = grade(WIKIPEDIA_SOLUTION)
    assert g.solved and g.tier == -1 and g.score == 0


def test_max_tier_limits_the_techniques(generated):
    # A Hard puzzle is solvable with tier 2 techniques but not with tiers 0-1 alone,
    # and a Medium one needs tier 1 but not tier 2.
    for p in generated["hard"]:
        assert grade(p.givens, max_tier=2).solved
        assert not grade(p.givens, max_tier=1).solved
    for p in generated["medium"]:
        assert grade(p.givens, max_tier=1).solved
        assert not grade(p.givens, max_tier=0).solved


def test_invalid_text_is_rejected():
    with pytest.raises(ValueError):
        parse("123")
