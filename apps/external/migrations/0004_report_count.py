"""OF4: a count of reports on an imported day (additive; a count only, never who or why)."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("external", "0003_opportunity_fields")]

    operations = [
        migrations.AddField(
            model_name="externalday",
            name="report_count",
            field=models.PositiveSmallIntegerField(default=0),
        ),
    ]
