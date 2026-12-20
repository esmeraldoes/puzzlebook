from django import forms
from django.conf import settings

from .models import Book


class BookForm(forms.Form):
    level = forms.ChoiceField(choices=Book.Level.choices, initial=Book.Level.MEDIUM, widget=forms.RadioSelect)
    quantity = forms.IntegerField(min_value=1, max_value=settings.MAX_PUZZLES_PER_BOOK, initial=30)
