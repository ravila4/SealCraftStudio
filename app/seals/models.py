import uuid
from django.conf import settings
from django.db import models


class Seal(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    create_key = models.UUIDField()
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField(max_length=120)
    english_name = models.CharField(max_length=120, blank=True)
    chinese_name = models.CharField(max_length=120, blank=True)
    description = models.TextField(blank=True)
    status = models.CharField(
        max_length=8, choices=[("draft", "In progress"), ("finished", "Finished")]
    )
    inscription = models.CharField(max_length=64, blank=True)
    shape = models.CharField(max_length=24)
    document = models.TextField()
    revision = models.PositiveIntegerField(default=1)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "create_key"], name="unique_seal_create"
            )
        ]
        indexes = [models.Index(fields=["owner", "-updated", "id"])]
