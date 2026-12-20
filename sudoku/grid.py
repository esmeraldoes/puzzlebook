"""A sudoku grid is a list of 81 ints, row by row; 0 means empty.

Units are the 27 groups that must each hold 1-9 once: 9 rows, 9 columns and
9 boxes. Peers of a cell are the 20 other cells that share a unit with it.
"""

from __future__ import annotations

Grid = list[int]

DIGITS = range(1, 10)
ALL_CANDIDATES = 0b11_1111_1110  # bits 1..9 set; bit d stands for digit d


def row_of(i: int) -> int:
    return i // 9


def col_of(i: int) -> int:
    return i % 9


def box_of(i: int) -> int:
    return (i // 27) * 3 + (i % 9) // 3


ROWS = [[r * 9 + c for c in range(9)] for r in range(9)]
COLS = [[r * 9 + c for r in range(9)] for c in range(9)]
BOXES = [[i for i in range(81) if box_of(i) == b] for b in range(9)]
UNITS = ROWS + COLS + BOXES
PEERS = [sorted({j for unit in UNITS if i in unit for j in unit} - {i}) for i in range(81)]


def parse(text: str) -> Grid:
    """'53..7....6..' style text (dots or zeros for blanks) to a grid."""
    cells = [ch for ch in text if ch in "0123456789."]
    if len(cells) != 81:
        raise ValueError(f"expected 81 cells, got {len(cells)}")
    return [0 if ch == "." else int(ch) for ch in cells]


def to_text(grid: Grid) -> str:
    return "".join(str(v) if v else "." for v in grid)


def clue_count(grid: Grid) -> int:
    return sum(1 for v in grid if v)


def is_valid_solution(grid: Grid) -> bool:
    return all(sorted(grid[i] for i in unit) == list(DIGITS) for unit in UNITS)


def bits(mask: int) -> list[int]:
    """Digits whose bits are set in a candidate mask."""
    return [d for d in DIGITS if mask >> d & 1]
