# H1: two additive columns, nothing altered. Notes written before H1 were never offered the box "Send to the team
# when it joins", so they get False and their volunteer sends them by hand as before; new notes get True from the code.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('hours', '0003_self_reported_hours'),
    ]

    operations = [
        migrations.AddField(
            model_name='hourentry',
            name='noted_on',
            field=models.DateField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='selfreportedhours',
            name='send_on_join',
            field=models.BooleanField(default=False),
        ),
    ]
