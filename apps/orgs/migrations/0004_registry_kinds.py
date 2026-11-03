# H6: four more kinds of register entry (US subordinates and churches, Israeli companies and endowments).
# Only the list of allowed values changes; the column and its rows are untouched and no SQL runs.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('orgs', '0003_claim_documents'),
    ]

    operations = [
        # data-safe: choices only (four values added to the list the column accepts); no SQL runs, no row is read, rewritten or removed
        migrations.AlterField(
            model_name='registryentry',
            name='kind',
            field=models.PositiveSmallIntegerField(choices=[(1, 'Public charity'), (2, 'Registered association (amuta)'), (3, 'Group-ruling subordinate'), (4, 'Church'), (5, 'Public-benefit company'), (6, 'Public endowment')]),
        ),
    ]
