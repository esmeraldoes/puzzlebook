from django.urls import path

from . import views

app_name = "books"

urlpatterns = [
    path("", views.panel, name="panel"),
    path("books/<uuid:book_id>/status/", views.status, name="status"),
    path("books/<uuid:book_id>/pdf/", views.download, name="download"),
]
