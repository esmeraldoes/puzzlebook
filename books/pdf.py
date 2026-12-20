"""The print-ready book: 6 × 9 inch pages, mirrored margins, page numbers,
one puzzle per page, all solutions at the back.

Page 1 is a right-hand page, so odd pages have the binding (inside margin) on
the left and even pages on the right. Fonts are TrueType and embedded, and all
drawing is vector, which is what print-on-demand services ask for.
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path

import reportlab
from reportlab.lib.colors import Color, black
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

PAGE_W, PAGE_H = 6 * inch, 9 * inch
INSIDE, OUTSIDE = 0.75 * inch, 0.5 * inch  # binding side gets more room
TOP, BOTTOM = 0.6 * inch, 0.75 * inch
TEXT_W = PAGE_W - INSIDE - OUTSIDE
SOLUTIONS_PER_PAGE = 6  # 2 columns × 3 rows

GREY = Color(0.45, 0.45, 0.45)
LIGHT = Color(0.6, 0.6, 0.6)

_FONT_DIR = Path(reportlab.__file__).parent / "fonts"
pdfmetrics.registerFont(TTFont("Vera", str(_FONT_DIR / "Vera.ttf")))
pdfmetrics.registerFont(TTFont("Vera-Bold", str(_FONT_DIR / "VeraBd.ttf")))


@dataclass
class BookPuzzle:
    number: int
    givens: list[int]
    solution: list[int]
    score: float
    hardest: str


def _left_edge(page: int) -> float:
    """x of the text block's left edge; odd pages are right-hand pages."""
    return INSIDE if page % 2 == 1 else OUTSIDE


def _grid(c: Canvas, x: float, y_top: float, size: float, givens, solution=None) -> None:
    """A sudoku grid with its top-left corner at (x, y_top). With `solution`,
    the answers are filled in grey so the original givens still stand out."""
    cell = size / 9
    for k in range(10):
        thick = k % 3 == 0
        c.setLineWidth(1.6 if thick else 0.5)
        c.setStrokeColor(black if thick else GREY)
        c.line(x + k * cell, y_top, x + k * cell, y_top - size)
        c.line(x, y_top - k * cell, x + size, y_top - k * cell)
    font_size = cell * 0.58
    for i in range(81):
        given = givens[i]
        value = given or (solution[i] if solution else 0)
        if not value:
            continue
        r, col = divmod(i, 9)
        c.setFont("Vera-Bold" if given else "Vera", font_size)
        c.setFillColor(black if given else GREY)
        cx = x + (col + 0.5) * cell
        cy = y_top - (r + 0.5) * cell - font_size * 0.36  # baseline that centres the digit
        c.drawCentredString(cx, cy, str(value))
    c.setFillColor(black)


def _page_number(c: Canvas, page: int) -> None:
    c.setFont("Vera", 9)
    c.setFillColor(GREY)
    c.drawCentredString(_left_edge(page) + TEXT_W / 2, BOTTOM / 2, str(page))
    c.setFillColor(black)


def _title_page(c: Canvas, level: str, count: int) -> None:
    mid = PAGE_W / 2 + (INSIDE - OUTSIDE) / 2
    c.setFont("Vera-Bold", 34)
    c.drawCentredString(mid, PAGE_H * 0.62, "Sudoku")
    c.setFont("Vera", 15)
    c.drawCentredString(mid, PAGE_H * 0.62 - 34, f"{level.title()} · {count} puzzles")
    c.setFont("Vera", 9)
    c.setFillColor(GREY)
    c.drawCentredString(mid, BOTTOM + 20, "Every puzzle has exactly one solution.")
    c.setFillColor(black)


def _intro_page(c: Canvas, page: int, level: str) -> None:
    x = _left_edge(page)
    y = PAGE_H - TOP - 20
    c.setFont("Vera-Bold", 14)
    c.drawString(x, y, "How to play")
    lines = [
        "Fill every empty square with a digit from 1 to 9 so that",
        "each row, each column and each 3 × 3 box contains every",
        "digit exactly once.",
        "",
        "Every puzzle in this book has exactly one solution, and can",
        "be solved by logic alone, without guessing. The puzzles are",
        f"ordered from easier to harder within the {level} level; the",
        "number under each title is its difficulty score.",
        "",
        "Solutions are at the back of the book.",
    ]
    c.setFont("Vera", 10)
    for k, line in enumerate(lines):
        c.drawString(x, y - 26 - k * 15, line)
    _page_number(c, page)


def _puzzle_page(c: Canvas, page: int, p: BookPuzzle, level: str) -> None:
    x = _left_edge(page)
    top = PAGE_H - TOP
    c.setFont("Vera-Bold", 16)
    c.drawString(x, top - 16, f"Puzzle {p.number}")
    c.setFont("Vera", 9.5)
    c.setFillColor(GREY)
    c.drawRightString(x + TEXT_W, top - 15, f"{level.title()} · difficulty {p.score:g}")
    c.setFillColor(black)
    size = TEXT_W
    grid_top = top - 16 - (PAGE_H - TOP - BOTTOM - 16 - size) / 2  # centred in the space below the title
    _grid(c, x, grid_top, size, p.givens)
    _page_number(c, page)


def _solutions_page(c: Canvas, page: int, batch: list[BookPuzzle], first: bool) -> None:
    x = _left_edge(page)
    top = PAGE_H - TOP
    if first:
        c.setFont("Vera-Bold", 16)
        c.drawString(x, top - 16, "Solutions")
    gap_x, label_h, gap_y = 0.3 * inch, 13, 12
    y = top - 30
    rows = SOLUTIONS_PER_PAGE // 2
    by_width = (TEXT_W - gap_x) / 2
    by_height = (y - BOTTOM - rows * (label_h + gap_y)) / rows
    size = min(by_width, by_height)
    x += (TEXT_W - (2 * size + gap_x)) / 2  # centre the two columns
    for k, p in enumerate(batch):
        row, col = divmod(k, 2)
        gx = x + col * (size + gap_x)
        gy = y - row * (size + label_h + gap_y)
        c.setFont("Vera-Bold", 8.5)
        c.drawString(gx, gy - 9, f"Puzzle {p.number}")
        _grid(c, gx, gy - label_h, size, p.givens, p.solution)
    _page_number(c, page)


def render_book(level: str, puzzles: list[BookPuzzle], title: str | None = None) -> bytes:
    buf = io.BytesIO()
    # initialFontName: otherwise every page also references an un-embedded Helvetica.
    c = Canvas(buf, pagesize=(PAGE_W, PAGE_H), pageCompression=1, initialFontName="Vera", initialFontSize=10)
    c.setTitle(title or f"Sudoku · {level.title()} · {len(puzzles)} puzzles")
    c.setAuthor("Puzzle Book Generator")
    c.setSubject("Sudoku puzzle book")

    _title_page(c, level, len(puzzles))
    c.showPage()
    page = 2
    _intro_page(c, page, level)
    c.showPage()
    page += 1

    for p in puzzles:
        _puzzle_page(c, page, p, level)
        c.showPage()
        page += 1

    if page % 2 == 0:  # solutions start on a right-hand page; leave a blank left page
        _page_number(c, page)
        c.showPage()
        page += 1

    for start in range(0, len(puzzles), SOLUTIONS_PER_PAGE):
        _solutions_page(c, page, puzzles[start : start + SOLUTIONS_PER_PAGE], first=start == 0)
        c.showPage()
        page += 1

    c.save()
    return buf.getvalue()
