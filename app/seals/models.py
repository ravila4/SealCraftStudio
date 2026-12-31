import uuid
from datetime import timedelta

from allauth.account.models import EmailAddress
from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.crypto import salted_hmac


class Seal(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    create_key = models.UUIDField()
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True
    )
    share_key = models.UUIDField(null=True, unique=True)
    pending_address = models.CharField(max_length=64, blank=True, db_index=True)
    shared_by = models.CharField(max_length=60, blank=True)
    message = models.CharField(max_length=500, blank=True)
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
    # Card SVG drawn by Studio at save time. Empty when it was too large to keep.
    preview = models.TextField(blank=True)
    revision = models.PositiveIntegerField(default=1)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = (
            models.UniqueConstraint(
                fields=["owner", "create_key"], name="unique_seal_create"
            ),
        )
        indexes = (models.Index(fields=["owner", "-updated", "id"]),)


def address_key(email):
    return salted_hmac("seal-recipient", email.lower(), algorithm="sha256").hexdigest()


def collect_gifts(user):
    pending = Seal.objects.filter(owner=None)
    if not pending.exists():
        return
    pending.filter(created__lt=timezone.now() - timedelta(days=30)).delete()
    addresses = EmailAddress.objects.filter(user=user, verified=True)
    keys = [address_key(row.email) for row in addresses]
    if keys:
        pending.filter(pending_address__in=keys).update(owner=user, pending_address="")
