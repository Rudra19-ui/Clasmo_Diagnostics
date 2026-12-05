from django.db import migrations, models


DEFAULT_FORMULAS = {
    'bun': '(Urea) / 2.14',
    'bun_creatinine_ratio': '((Urea) / 2.14) / (CREATININE)',
    'bilirubin_indirect': '(BILIRUBIN - TOTAL) - (BILIRUBIN -DIRECT)',
    'globulin': '(TOTAL-PROTEIN) - (ALBUMIN - SERUM)',
    'ag_ratio': '(ALBUMIN - SERUM) / ((TOTAL-PROTEIN) - (ALBUMIN - SERUM))',
}


def seed_formulas(apps, schema_editor):
    TestParameter = apps.get_model('api', 'TestParameter')
    from api.calculated_parameters import parameter_formula_role

    for parameter in TestParameter.objects.all().only('id', 'parameter_name', 'formula'):
        if (parameter.formula or '').strip():
            continue
        role = parameter_formula_role(parameter.parameter_name)
        formula = DEFAULT_FORMULAS.get(role or '')
        if not formula:
            continue
        parameter.formula = formula
        parameter.save(update_fields=['formula'])


class Migration(migrations.Migration):

    dependencies = [
        ('api', '0062_test_is_active'),
    ]

    operations = [
        migrations.AddField(
            model_name='testparameter',
            name='formula',
            field=models.TextField(
                blank=True,
                help_text='Optional calculation using other parameter names, e.g. (Urea) / 2.14',
            ),
        ),
        migrations.RunPython(seed_formulas, migrations.RunPython.noop),
    ]
