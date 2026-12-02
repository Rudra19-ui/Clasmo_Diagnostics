from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('api', '0060_testparameter_sample_value_text'),
    ]

    operations = [
        migrations.AddField(
            model_name='reportvalue',
            name='locked',
            field=models.BooleanField(
                default=False,
                help_text='Set five seconds after the result is entered so it cannot be changed.',
            ),
        ),
    ]
