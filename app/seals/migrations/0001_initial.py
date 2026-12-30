import django.db.models.deletion
import uuid
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Seal",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("create_key", models.UUIDField()),
                ("title", models.CharField(max_length=120)),
                ("english_name", models.CharField(blank=True, max_length=120)),
                ("chinese_name", models.CharField(blank=True, max_length=120)),
                ("description", models.TextField(blank=True)),
                (
                    "status",
                    models.CharField(
                        choices=[("draft", "In progress"), ("finished", "Finished")],
                        max_length=8,
                    ),
                ),
                ("inscription", models.CharField(blank=True, max_length=64)),
                ("shape", models.CharField(max_length=24)),
                ("document", models.TextField()),
                ("revision", models.PositiveIntegerField(default=1)),
                ("created", models.DateTimeField(auto_now_add=True)),
                ("updated", models.DateTimeField(auto_now=True)),
                (
                    "owner",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(
                        fields=["owner", "create_key"], name="unique_seal_create"
                    )
                ],
                "indexes": [
                    models.Index(
                        fields=["owner", "-updated", "id"],
                        name="seals_seal_owner_i_5d9955_idx",
                    )
                ],
            },
        ),
    ]
