import logging
import secrets

from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET

from .forms import BookForm
from .models import Book
from .tasks import generate_book

log = logging.getLogger("books")


def _as_json(book: Book) -> dict:
    return {
        "id": str(book.id),
        "status": book.status,
        "status_label": book.get_status_display(),
        "progress": book.progress,
        "quantity": book.quantity,
        "error": book.error,
        "pdf_url": reverse("books:download", args=[book.id]) if book.status == Book.Status.DONE else None,
    }


def panel(request):
    form = BookForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        book = Book.objects.create(
            level=form.cleaned_data["level"],
            quantity=form.cleaned_data["quantity"],
            seed=secrets.randbits(48),
        )
        try:
            generate_book.delay(str(book.id))
        except Exception as exc:
            log.exception("could not queue book %s", book.id)
            book.status = Book.Status.FAILED
            book.error = f"Could not reach the task queue: {exc}"
            book.save(update_fields=["status", "error"])
        return redirect("books:panel")
    return render(request, "books/panel.html", {"form": form, "books": Book.objects.all()[:20]})


@require_GET
def status(request, book_id):
    return JsonResponse(_as_json(get_object_or_404(Book, pk=book_id)))


@require_GET
def download(request, book_id):
    book = get_object_or_404(Book, pk=book_id)
    if book.status != Book.Status.DONE or not book.pdf:
        raise Http404("This book is not ready yet.")
    return FileResponse(book.pdf.open("rb"), as_attachment=True, filename=book.filename, content_type="application/pdf")
