from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('api', '0061_reportvalue_locked'),
    ]

    operations = [
        migrations.AddField(
            model_name='test',
            name='is_active',
            field=models.BooleanField(
                db_index=True,
                default=True,
                help_text='False when removed from catalog but kept for past bookings/results.',
            ),
        ),
    ]