import io

import pytest
from django.urls import reverse
from pypdf import PdfReader

from books.models import Book
from config.celery import app as celery_app
from sudoku.solver import count_solutions


@pytest.fixture
def eager(settings, tmp_path):
    """Run Celery tasks inline and keep PDFs in a temp folder."""
    settings.MEDIA_ROOT = tmp_path
    saved = celery_app.conf.task_always_eager, celery_app.conf.task_eager_propagates
    celery_app.conf.update(task_always_eager=True, task_eager_propagates=True)
    yield
    celery_app.conf.update(task_always_eager=saved[0], task_eager_propagates=saved[1])


@pytest.mark.django_db
def test_panel_page_shows_the_form(client):
    html = client.get(reverse("books:panel")).content.decode()
    assert "Generate book" in html and "Number of puzzles" in html


@pytest.mark.django_db
def test_generate_book_end_to_end(client, eager):
    response = client.post(reverse("books:panel"), {"level": "easy", "quantity": 3})
    assert response.status_code == 302

    book = Book.objects.get()
    assert book.status == Book.Status.DONE and book.progress == 3
    assert len(book.puzzles) == 3
    for p in book.puzzles:
        assert count_solutions(p["givens"]) == 1
    scores = [p["score"] for p in book.puzzles]
    assert scores == sorted(scores)

    status = client.get(reverse("books:status", args=[book.id])).json()
    assert status["status"] == "done" and status["pdf_url"]

    pdf = client.get(status["pdf_url"])
    assert pdf["Content-Type"] == "application/pdf"
    assert "attachment" in pdf["Content-Disposition"]
    reader = PdfReader(io.BytesIO(b"".join(pdf.streaming_content)))
    assert len(reader.pages) == 7  # title, intro, puzzles on 3-5, blank 6, solutions on 7


@pytest.mark.django_db
@pytest.mark.parametrize("quantity", [0, 201, "abc"])
def test_bad_quantity_is_rejected(client, quantity):
    response = client.post(reverse("books:panel"), {"level": "easy", "quantity": quantity})
    assert response.status_code == 200  # form shown again with an error
    assert not Book.objects.exists()


@pytest.mark.django_db
def test_unknown_level_is_rejected(client):
    client.post(reverse("books:panel"), {"level": "expert", "quantity": 5})
    assert not Book.objects.exists()


@pytest.mark.django_db
def test_pdf_is_not_served_before_it_is_ready(client):
    book = Book.objects.create(level="easy", quantity=5, seed=1)
    assert client.get(reverse("books:download", args=[book.id])).status_code == 404
    assert client.get(reverse("books:status", args=[book.id])).json()["pdf_url"] is None


@pytest.mark.django_db
def test_book_is_marked_failed_when_the_queue_is_down(client, monkeypatch):
    def broker_down(*args, **kwargs):
        raise ConnectionError("broker unreachable")

    monkeypatch.setattr("books.views.generate_book.delay", broker_down)
    client.post(reverse("books:panel"), {"level": "easy", "quantity": 5})
    book = Book.objects.get()
    assert book.status == Book.Status.FAILED and "broker unreachable" in book.error
