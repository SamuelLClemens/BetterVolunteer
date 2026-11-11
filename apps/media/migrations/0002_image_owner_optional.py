"""A stored picture may have no member owner: a copy of an image from a nonprofit's own website (R3)."""

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("media", "0001_initial")]

    operations = [
        # data-safe: only drops the NOT NULL rule on one column, so every stored value stays as it is
        migrations.AlterField(
            model_name="image",
            name="owner",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="images",
                to=settings.AUTH_USER_MODEL,
            ),
        )
    ]
