import logging
import random

from celery import shared_task
from django.core.files.base import ContentFile
from django.utils import timezone

from sudoku.generator import generate

from .models import Book
from .pdf import BookPuzzle, render_book

log = logging.getLogger(__name__)


@shared_task
def generate_book(book_id: str) -> None:
    book = Book.objects.get(pk=book_id)
    book.status, book.progress, book.error = Book.Status.RUNNING, 0, ""
    book.save(update_fields=["status", "progress", "error"])
    try:
        rng = random.Random(book.seed)
        made = []
        for n in range(book.quantity):
            p = generate(book.level, rng)
            made.append({
                "givens": p.givens,
                "solution": p.solution,
                "clues": p.clues,
                "score": p.grade.score,
                "hardest": p.grade.hardest,
                "techniques": dict(p.grade.uses),
                "solutions_found": p.solutions_found,
            })
            Book.objects.filter(pk=book.pk).update(progress=n + 1)

        made.sort(key=lambda p: p["score"])  # easier first within the level
        for number, p in enumerate(made, start=1):
            p["number"] = number
        pages = [BookPuzzle(p["number"], p["givens"], p["solution"], p["score"], p["hardest"]) for p in made]
        pdf_bytes = render_book(book.level, pages)

        book.puzzles = made
        book.pdf.save(book.filename, ContentFile(pdf_bytes), save=False)
        book.status, book.progress, book.finished_at = Book.Status.DONE, book.quantity, timezone.now()
        book.save()
        log.info("book %s: %d %s puzzles, %d bytes", book.pk, book.quantity, book.level, len(pdf_bytes))
    except Exception as exc:
        log.exception("book %s failed", book.pk)
        Book.objects.filter(pk=book.pk).update(status=Book.Status.FAILED, error=str(exc), finished_at=timezone.now())
        raise
