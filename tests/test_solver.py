import random

from sudoku.grid import is_valid_solution, parse
from sudoku.solver import count_solutions, has_unique_solution, random_solved_grid, solve

# The example puzzle from the Wikipedia "Sudoku" article.
WIKIPEDIA = parse("530070000600195000098000060800060003400803001700020006060000280000419005000080079")
WIKIPEDIA_SOLUTION = parse("534678912672195348198342567859761423426853791713924856961537284287419635345286179")

# Arto Inkala's 2012 puzzle, published as the "world's hardest sudoku".
INKALA = parse("800000000003600000070090200050007000000045700000100030001000068008500010090000400")


def test_solves_a_known_puzzle():
    assert solve(WIKIPEDIA) == WIKIPEDIA_SOLUTION
    assert has_unique_solution(WIKIPEDIA)


def test_solves_a_very_hard_known_puzzle():
    solution = solve(INKALA)
    assert solution is not None and is_valid_solution(solution)
    assert count_solutions(INKALA) == 1


def test_empty_grid_has_more_than_one_solution():
    assert count_solutions([0] * 81) == 2  # stops at the limit


def test_removing_two_whole_digits_gives_two_solutions():
    # With every 3 and 7 blanked, swapping 3 and 7 in any solution gives another one.
    grid = [0 if v in (3, 7) else v for v in WIKIPEDIA_SOLUTION]
    assert count_solutions(grid) == 2
    assert not has_unique_solution(grid)


def test_conflicting_givens_have_no_solution():
    grid = list(WIKIPEDIA)
    grid[1] = 5  # a second 5 in the first row
    assert count_solutions(grid) == 0
    assert solve(grid) is None


def test_given_solution_counts_as_one():
    assert count_solutions(WIKIPEDIA_SOLUTION) == 1


def test_random_solved_grids_are_valid_and_vary():
    grids = [random_solved_grid(random.Random(seed)) for seed in range(5)]
    assert all(is_valid_solution(g) for g in grids)
    assert len({tuple(g) for g in grids}) == 5
