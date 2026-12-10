"""Ensure Nashik demo login accounts exist after deploy (admin, hr, supreme, etc.)."""

from django.db import migrations, models


def ensure_login_accounts(apps, schema_editor):
    from api.trial_users import ensure_trial_users

    ensure_trial_users(reset_passwords=True)


class Migration(migrations.Migration):

    dependencies = [
        ('api', '0044_sample_rejection'),
    ]

    operations = [
        migrations.AddField(
            model_name='user',
            name='login_password',
            field=models.CharField(blank=True, default='', max_length=128),
        ),
        migrations.RunPython(ensure_login_accounts, migrations.RunPython.noop),
    ]
