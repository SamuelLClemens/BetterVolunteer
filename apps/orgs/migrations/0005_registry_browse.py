# L7: four more kinds of register entry (schools, libraries, authorities, institutions; their lists are off) and the partial index the browse pages read by country and city.
# Additive only: the kind change is a list of allowed values (no SQL runs) and the index adds about 10 MB, measured on 1.45 million rows.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('orgs', '0004_registry_kinds'),
    ]

    operations = [
        # data-safe: choices only (four values added to the list the column accepts); no SQL runs, no row is read, rewritten or removed
        migrations.AlterField(
            model_name='registryentry',
            name='kind',
            field=models.PositiveSmallIntegerField(choices=[(1, 'Public charity'), (2, 'Registered association (amuta)'), (3, 'Group-ruling subordinate'), (4, 'Church'), (5, 'Public-benefit company'), (6, 'Public endowment'), (7, 'Public school'), (8, 'Public library'), (9, 'Local authority'), (10, 'Educational institution')]),
        ),
        migrations.AddIndex(
            model_name='registryentry',
            index=models.Index(condition=models.Q(('status', 1)), fields=['country', 'city'], name='registry_by_city'),
        ),
    ]
