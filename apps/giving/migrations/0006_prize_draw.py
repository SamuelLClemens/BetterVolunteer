"""Additive only: a false-default column on the pledge and three new tables of a prize draw (BZ9); no data is changed or removed."""
# data-safe: adds a false-default column and new tables; nothing is dropped or rewritten.

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('benefits', '0004_reservation_option_label'),
        ('giving', '0005_donation_cadence'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name='givingpledge',
            name='draw',
            field=models.BooleanField(default=False),
        ),
        migrations.CreateModel(
            name='Draw',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('opens_at', models.DateTimeField()),
                ('closes_at', models.DateTimeField()),
                ('method', models.CharField(max_length=40)),
                ('seed_commit', models.CharField(max_length=64)),
                ('seed', models.CharField(max_length=64)),
                ('state', models.CharField(choices=[('open', 'Open for entries'), ('drawn', 'Drawn, waiting for an answer'), ('awarded', 'Accepted'), ('unclaimed', 'Nobody accepted'), ('cancelled', 'Cancelled')], default='open', max_length=10)),
                ('drawn_at', models.DateTimeField(blank=True, null=True)),
                ('winners_count', models.PositiveSmallIntegerField(default=1)),
                ('entries_count', models.PositiveIntegerField(blank=True, null=True)),
                ('entries_digest', models.CharField(blank=True, max_length=64)),
                ('entries_deleted_at', models.DateTimeField(blank=True, null=True)),
                ('pledge', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='prize_draw', to='giving.givingpledge')),
            ],
            options={
                'ordering': ['closes_at', 'pk'],
            },
        ),
        migrations.CreateModel(
            name='DrawEntry',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('entered_at', models.DateTimeField()),
                ('draw', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='entries', to='giving.draw')),
                ('member', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='draw_entries', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'ordering': ['pk'],
            },
        ),
        migrations.CreateModel(
            name='DrawResult',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('round', models.PositiveSmallIntegerField()),
                ('state', models.CharField(choices=[('offered', 'Offered'), ('accepted', 'Accepted'), ('declined', 'Declined'), ('expired', 'Not answered in time')], default='offered', max_length=10)),
                ('offered_at', models.DateTimeField()),
                ('expires_at', models.DateTimeField()),
                ('answered_at', models.DateTimeField(blank=True, null=True)),
                ('draw', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='results', to='giving.draw')),
                ('member', models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='draw_results', to=settings.AUTH_USER_MODEL)),
                ('reservation', models.OneToOneField(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='draw_result', to='benefits.reservation')),
            ],
            options={
                'ordering': ['draw', 'round'],
            },
        ),
        migrations.AddConstraint(
            model_name='draw',
            constraint=models.CheckConstraint(condition=models.Q(('closes_at__gt', models.F('opens_at'))), name='giving_draw_window'),
        ),
        migrations.AddConstraint(
            model_name='draw',
            constraint=models.CheckConstraint(condition=models.Q(('winners_count', 1)), name='giving_draw_one_prize'),
        ),
        migrations.AddConstraint(
            model_name='drawentry',
            constraint=models.UniqueConstraint(fields=('draw', 'member'), name='giving_draw_one_entry'),
        ),
        migrations.AddConstraint(
            model_name='drawresult',
            constraint=models.UniqueConstraint(fields=('draw', 'round'), name='giving_draw_one_per_round'),
        ),
        migrations.AddConstraint(
            model_name='drawresult',
            constraint=models.UniqueConstraint(fields=('draw', 'member'), name='giving_draw_once_a_member'),
        ),
        migrations.AddConstraint(
            model_name='drawresult',
            constraint=models.UniqueConstraint(condition=models.Q(('state__in', ('offered', 'accepted'))), fields=('draw',), name='giving_draw_one_live_result'),
        ),
    ]
