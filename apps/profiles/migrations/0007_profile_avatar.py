# AV1: the built avatar's five part names; an addition with an empty default, so no page changes until a member builds one.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('profiles', '0006_profile_look'),
    ]

    operations = [
        migrations.AddField(
            model_name='profile',
            name='avatar',
            field=models.JSONField(blank=True, default=dict),
        ),
    ]
