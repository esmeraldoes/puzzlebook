import uuid

from django.db import models


class Book(models.Model):
    class Level(models.TextChoices):
        EASY = "easy", "Easy"
        MEDIUM = "medium", "Medium"
        HARD = "hard", "Hard"

    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        RUNNING = "running", "Generating"
        DONE = "done", "Ready"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    level = models.CharField(max_length=10, choices=Level.choices)
    quantity = models.PositiveIntegerField()
    seed = models.BigIntegerField(help_text="Random seed: the same seed and level give the same book.")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.QUEUED)
    progress = models.PositiveIntegerField(default=0, help_text="Puzzles generated so far.")
    puzzles = models.JSONField(default=list, blank=True)
    pdf = models.FileField(upload_to="books/", blank=True)
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.get_level_display()} × {self.quantity} ({self.get_status_display()})"

    @property
    def filename(self) -> str:
        return f"sudoku-{self.level}-{self.quantity}-{str(self.id)[:8]}.pdf"
