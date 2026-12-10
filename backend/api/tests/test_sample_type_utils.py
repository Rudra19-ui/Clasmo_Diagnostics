from django.test import TestCase

from api.sample_type_utils import canonical_sample_type_label, sample_type_key


class SampleTypeUtilsTests(TestCase):
    def test_serum_variants_share_key(self):
        self.assertEqual(sample_type_key('Serum'), sample_type_key('SERUM'))

    def test_edta_variants_share_key(self):
        self.assertEqual(sample_type_key('Edta'), sample_type_key('EDTA Blood'))
        self.assertEqual(sample_type_key('EDTA'), sample_type_key('Edta Blood'))
        self.assertEqual(sample_type_key('EDTA_PLASMA'), sample_type_key('Edta'))

    def test_canonical_edta_label(self):
        self.assertEqual(canonical_sample_type_label('Edta'), 'EDTA Blood')
        self.assertEqual(canonical_sample_type_label('EDTA Blood'), 'EDTA Blood')

    def test_numbered_fluoride_tubes_stay_separate(self):
        self.assertNotEqual(sample_type_key('Fluoride Plasma-01'), sample_type_key('Fluoride Plasma-05'))
        self.assertEqual(canonical_sample_type_label('Fluoride Plasma-01'), 'Fluoride Plasma-01')