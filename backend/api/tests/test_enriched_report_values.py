from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase

from api.clinical_serializers import enriched_report_values
from api.models import Patient, Registration, Report, ReportValue, Test, TestParameter, User


class EnrichedReportValuesTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username='calc_report_tester',
            password='x',
            role=User.ROLE_ADMIN,
        )
        self.test = Test.objects.create(name='Liver Function Test', price=Decimal('100.00'))
        self.total_protein = TestParameter.objects.create(
            test=self.test,
            parameter_name='TOTAL PROTEIN',
            unit='g/dL',
            reference_range_male='6.0-8.0',
            sort_order=1,
        )
        self.albumin = TestParameter.objects.create(
            test=self.test,
            parameter_name='ALBUMIN',
            unit='g/dL',
            reference_range_male='3.5-5.5',
            sort_order=2,
        )
        self.globulin = TestParameter.objects.create(
            test=self.test,
            parameter_name='GLOBULIN',
            unit='g/dL',
            reference_range_male='2.0-4.0',
            sort_order=3,
        )
        self.patient = Patient.objects.create(
            patient_name='Calc Patient',
            patient_id='CALC001',
            gender='male',
            age_years=30,
        )
        self.registration = Registration.objects.create(
            lab_code='CALC-LAB-001',
            patient=self.patient,
            created_by=self.user,
        )
        self.registration.tests.create(test=self.test, price=Decimal('100.00'))
        self.report = Report.objects.create(registration=self.registration)
        ReportValue.objects.create(
            report=self.report,
            parameter=self.total_protein,
            value='7.00',
        )
        ReportValue.objects.create(
            report=self.report,
            parameter=self.albumin,
            value='4.00',
        )

    def test_enriched_values_include_calculated_globulin(self):
        parameters = [self.total_protein, self.albumin, self.globulin]
        rows = enriched_report_values(self.report, parameters, self.patient)
        by_name = {row['parameter_name']: row['value'] for row in rows}
        self.assertEqual(by_name['TOTAL PROTEIN'], '7.00')
        self.assertEqual(by_name['ALBUMIN'], '4.00')
        self.assertEqual(by_name['GLOBULIN'], '3.00')

    def test_enriched_values_keep_saved_calculated_result(self):
        ReportValue.objects.create(
            report=self.report,
            parameter=self.globulin,
            value='3.20',
        )
        parameters = [self.total_protein, self.albumin, self.globulin]
        rows = enriched_report_values(self.report, parameters, self.patient)
        by_name = {row['parameter_name']: row['value'] for row in rows}
        self.assertEqual(by_name['GLOBULIN'], '3.20')