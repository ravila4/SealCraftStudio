from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = (("seals", "0002_sharing"),)

    operations = (
        migrations.AddField(
            model_name="seal",
            name="preview",
            field=models.TextField(blank=True, default=""),
            preserve_default=False,
        ),
    )
