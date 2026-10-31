# H2: three additive nullable columns on hours_hourentry, nothing altered. Entries logged before H2 keep all three empty:
# no backfill, no row rewritten, and `minutes` stays the truth for every row.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('hours', '0004_noted_hours_send_on_join'),
    ]

    operations = [
        migrations.AddField(
            model_name='hourentry',
            name='ends_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='hourentry',
            name='starts_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='hourentry',
            name='tz',
            field=models.CharField(blank=True, max_length=40, null=True),
        ),
    ]
