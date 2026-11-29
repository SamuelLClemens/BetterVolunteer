# GM2: a sponsored community goal (kind goal, one metro id); additive: the new column is empty for every existing row

from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("events", "0006_fd1_repeating_index"),
        ("orgs", "0009_organization_logo"),
        ("sponsors", "0003_sponsoreditem"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name="sponsoreditem",
            name="sponsored_item_names_one_target",
        ),
        migrations.AddField(
            model_name="sponsoreditem",
            name="metro",
            field=models.CharField(blank=True, max_length=20),
        ),
        # data-safe: only the list of choices grows (a new kind); the column and its values do not change
        migrations.AlterField(
            model_name="sponsoreditem",
            name="kind",
            field=models.CharField(
                choices=[("day", "Volunteer day"), ("quest", "Quest"), ("goal", "Community goal")],
                max_length=5,
            ),
        ),
        migrations.AddConstraint(
            model_name="sponsoreditem",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    models.Q(
                        ("event__isnull", False), ("kind", "day"), ("metro", ""), ("quest", "")
                    ),
                    models.Q(
                        ("event__isnull", True),
                        ("kind", "quest"),
                        ("metro", ""),
                        models.Q(("quest", ""), _negated=True),
                    ),
                    models.Q(
                        ("event__isnull", True),
                        ("kind", "goal"),
                        ("quest", ""),
                        models.Q(("metro", ""), _negated=True),
                    ),
                    _connector="OR",
                ),
                name="sponsored_item_names_one_target",
            ),
        ),
        migrations.AddConstraint(
            model_name="sponsoreditem",
            constraint=models.UniqueConstraint(
                condition=models.Q(("active", True), ("kind", "goal")),
                fields=("metro",),
                name="one_active_sponsor_per_goal",
            ),
        ),
    ]
