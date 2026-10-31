# H3 (edit with history): one nullable column on hours_hourentry (`corrects`, empty for every existing row: no backfill,
# no row rewritten), two choice additions (status "corrected", trail actions "edited", "asked", "corrected": Django records
# a choice list as an AlterField, which changes no column and no row) and two partial unique indexes: the old one that allows
# one active entry per volunteer day is dropped and re-added so a correction can sit beside the entry it replaces, and a new
# one allows one waiting correction per entry. Nothing an owner or a volunteer entered is touched.

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('events', '0001_initial'),
        ('hours', '0005_hourentry_start_end_tz'),
        ('orgs', '0003_claim_documents'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name='hourentry',
            name='hours_one_entry_per_day_joined',
        ),
        migrations.AddField(
            model_name='hourentry',
            name='corrects',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='corrections', to='hours.hourentry'),
        ),
        # data-safe: only the list of allowed values of `action` grows; no column or row changes
        migrations.AlterField(
            model_name='houraudit',
            name='action',
            field=models.CharField(choices=[('submitted', 'Submitted'), ('flagged', 'Flagged for review'), ('verified', 'Verified'), ('declined', 'Declined'), ('withdrawn', 'Withdrawn'), ('edited', 'Edited'), ('asked', 'Asked to correct'), ('corrected', 'Corrected')], max_length=10),
        ),
        # data-safe: only the list of allowed values of `status` grows; no column or row changes
        migrations.AlterField(
            model_name='hourentry',
            name='status',
            field=models.CharField(choices=[('pending', 'Waiting'), ('verified', 'Verified'), ('declined', 'Declined'), ('withdrawn', 'Withdrawn'), ('corrected', 'Corrected')], default='pending', max_length=10),
        ),
        migrations.AddConstraint(
            model_name='hourentry',
            constraint=models.UniqueConstraint(condition=models.Q(('corrects__isnull', True), ('event__isnull', False), ('status__in', ('pending', 'verified'))), fields=('user', 'event'), name='hours_one_entry_per_day_joined'),
        ),
        migrations.AddConstraint(
            model_name='hourentry',
            constraint=models.UniqueConstraint(condition=models.Q(('corrects__isnull', False), ('status', 'pending')), fields=('corrects',), name='hours_one_open_correction'),
        ),
    ]
