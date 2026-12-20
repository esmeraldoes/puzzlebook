import io

import pytest
from pypdf import PdfReader

from books.pdf import PAGE_H, PAGE_W, BookPuzzle, render_book


@pytest.fixture(scope="module")
def book(generated):
    puzzles = [BookPuzzle(n, p.givens, p.solution, p.grade.score, p.grade.hardest)
               for n, p in enumerate(generated["easy"][:7], start=1)]
    return PdfReader(io.BytesIO(render_book("easy", puzzles)))


def test_pages_are_six_by_nine_inches(book):
    assert (PAGE_W, PAGE_H) == (432, 648)  # 72 points per inch
    for page in book.pages:
        assert (float(page.mediabox.width), float(page.mediabox.height)) == (432, 648)


def test_page_order(book):
    # title, how-to-play, 7 puzzles (pages 3-9), a blank page 10 so the solutions
    # start on a right-hand page, then 6 + 1 solutions on pages 11-12.
    texts = [page.extract_text() for page in book.pages]
    assert len(texts) == 12
    assert "Sudoku" in texts[0]
    assert "How to play" in texts[1]
    for n in range(1, 8):
        assert texts[n + 1].startswith(f"Puzzle {n}")
    assert texts[10].startswith("Solutions")
    assert "Puzzle 7" in texts[11]


def test_puzzle_and_solution_pages_are_numbered(book):
    for number in range(3, 13):
        assert book.pages[number - 1].extract_text().strip().endswith(str(number))


def test_fonts_are_embedded(book):
    fonts = {}
    for page in book.pages:
        for font in page["/Resources"]["/Font"].values():
            font = font.get_object()
            fonts[font["/BaseFont"]] = font
    assert fonts
    for font in fonts.values():
        descriptor = font["/FontDescriptor"].get_object()
        assert "/FontFile2" in descriptor  # TrueType program is in the file
