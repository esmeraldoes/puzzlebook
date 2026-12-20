from django.contrib import admin

from .models import Book


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = ("created_at", "level", "quantity", "status", "progress")
    list_filter = ("level", "status")
    readonly_fields = ("puzzles",)
