"""Import test report details (parameters + notes) matched by test name."""

from __future__ import annotations

import json
import re
from pathlib import Path

from django.db import transaction
from django.db.models import Q

from .models import Test, TestParameter

DEFAULT_JSON = (
    Path(__file__).resolve().parent / 'data' / 'report_formats' / 'sample_reports_batch_import.json'
)


_PLACEHOLDER_VALUES = {
    '.',
    '-',
    '- - -',
    '. - .',
    '–',
    '—',
    'N/A',
    'NA',
    '..',
    '. .',
}


def _norm(name: str) -> str:
    text = (name or '').lower()
    text = text.replace('&', ' and ')
    text = re.sub(r'[^a-z0-9]+', ' ', text)
    return re.sub(r'\s+', ' ', text).strip()


def _clean_field(value: str | None, max_len: int) -> str:
    text = (value or '').strip()
    if not text or text in _PLACEHOLDER_VALUES or re.fullmatch(r'[.\-\s–—]+', text):
        return ''
    return text[:max_len]


def _is_usable_parameter_name(name: str) -> bool:
    text = (name or '').strip()
    if len(text) < 2:
        return False
    # Parsed result fragments / range crumbs that are not real parameters.
    if re.fullmatch(r'[<>]=?\s*\d+(\.\d+)?', text):
        return False
    if re.fullmatch(r'\d+(\.\d+)?', text):
        return False
    if text.upper() in {
        'UNITS',
        'UNIT',
        'METHOD',
        'RANGE',
        'TEST DESCRIPTION',
        'BIOLOGICAL REFERENCE RANGE',
    }:
        return False
    return True


def _is_sulphate_assay(name_norm: str) -> bool:
    return bool(re.search(r'\b(sulphate|sulfate|dheas|dhea\s*s)\b', name_norm or ''))


def _cardiolipin_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'cardiolipin' not in text and 'acl' not in text:
        return 'other'
    if 'iga' in text and 'igg' in text:
        return 'combo'
    if re.search(r'\biga\b', text):
        return 'iga'
    if re.search(r'\bigg\b', text):
        return 'igg'
    if re.search(r'\bigm\b', text):
        return 'igm'
    return 'cardiolipin_other'


def _chlamydia_antibody_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'chlamydia' not in text:
        return 'other'
    has_igg = 'igg' in text
    has_igm = 'igm' in text
    if has_igg and not has_igm:
        return 'igg'
    if has_igm and not has_igg:
        return 'igm'
    return 'chlamydia_other'


def _typhi_dot_panel_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'typhi' not in text:
        return 'other'
    has_igg = bool(re.search(r'\bigg\b', text))
    has_igm = bool(re.search(r'\bigm\b', text))
    if has_igg and has_igm:
        return 'igg_igm'
    if has_igm and not has_igg:
        return 'igm_only'
    if has_igg and not has_igm:
        return 'igg_only'
    return 'typhi_other'


def _culture_sensitivity_kind(name_norm: str) -> str:
    text = name_norm or ''
    if not re.search(r'\bc\s+s\b', text):
        return 'other'
    if re.search(r'\bafb\b', text):
        return 'afb'
    if re.search(r'\bstool\b', text):
        return 'stool'
    if re.search(r'\bfluid\b', text):
        return 'fluid'
    return 'cs_other'


def _sputum_afb_assay_kind(name_norm: str) -> str:
    text = name_norm or ''
    if not re.search(r'\bafb\b', text):
        return 'other'
    if re.search(r'\bsputum\b', text):
        if 'culture' in text or re.search(r'\batt\b', text):
            return 'sputum_culture'
        if 'stain' in text:
            return 'sputum_stain'
        if text == 'sputum afb':
            return 'sputum_afb'
        return 'sputum_afb_other'
    return 'other'


def _hcv_assay_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'hcv' not in text and 'hepatitis c' not in text:
        return 'other'
    if re.search(r'\bigm\b', text):
        return 'igm'
    if 'elisa' in text:
        return 'elisa'
    if 'rapid' in text:
        return 'rapid'
    if 'clia' in text or 'cmia' in text:
        return 'clia'
    return 'hcv_other'


def _tb_pcr_specimen(name_norm: str) -> str:
    text = name_norm or ''
    if 'pcr' not in text:
        return 'other'
    if 'mycobacterium' not in text and 'tb' not in text:
        return 'other'
    for spec in (
        'menstruation', 'edta', 'fluid', 'pus', 'sputum',
        'tissue', 'urine', 'stool',
    ):
        if spec in text:
            return spec
    return 'tb_pcr_other'


def _g6pd_assay_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'g6pd' not in text and 'glucose 6 phosphate' not in text and 'glucose 6phosphate' not in text:
        return 'other'
    if 'quant' in text:
        return 'quant'
    if 'qual' in text:
        return 'qual'
    return 'g6pd_other'


def _bhcg_assay_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'bhcg' not in text and 'chorionic' not in text:
        return 'other'
    if 'free' in text:
        return 'free'
    if 'urine' in text:
        return 'urine'
    if 'fluid' in text:
        return 'fluid'
    return 'serum'


def _hsv_assay_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'herpes' not in text and not re.search(r'\bhsv\b', text):
        return 'other'
    type_no = '2' if re.search(r'\b2\b', text) else ('1' if re.search(r'\b1\b', text) else 'x')
    isotype = 'igm' if re.search(r'\bigm\b', text) else ('igg' if re.search(r'\bigg\b', text) else 'x')
    sample = 'csf' if re.search(r'\bcsf\b', text) else 'serum'
    return f'{isotype}-{type_no}-{sample}'


def _torch_panel_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'torch' not in text:
        return 'other'
    if 'avidity' in text:
        return 'avidity'
    if re.search(r'torch\s*10\b', text):
        return 'torch10'
    if re.search(r'torch\s*8\b', text):
        return 'torch8'
    return 'torch_other'


def _desmoglein_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'desmoglein' in text or re.search(r'\bdsg\b', text):
        return 'desmoglein'
    if 'antibody' in text or re.search(r'\banti\b', text):
        return 'other_antibody'
    return 'other'


def _pla2r_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'pla2r' in text or 'phospholipase a2 receptor' in text:
        return 'pla2r'
    if 'pla2' in text or 'phospholipase' in text:
        return 'pla2_other'
    if 'antibody' in text or 'receptor' in text:
        return 'other_antibody'
    return 'other'


def _dsdna_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'dsdna' in text or 'ds dna' in text:
        return 'dsdna'
    if 'antibody' in text or re.search(r'\banti\b', text):
        return 'other_antibody'
    return 'other'


def _triple_h_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'triple' not in text:
        return 'other'
    if 'rapid' in text:
        return 'rapid'
    if 'elisa' in text:
        return 'elisa'
    return 'triple_other'


def _gliadin_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'gliadin' not in text:
        return 'other'
    has_iga = bool(re.search(r'\biga\b', text))
    has_igg = bool(re.search(r'\bigg\b', text))
    if has_iga and not has_igg:
        return 'iga'
    if has_igg and not has_iga:
        return 'igg'
    return 'combo'


def _b2gp_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'glycoprotein' not in text:
        return 'other'
    if 'beta' not in text:
        if 'alpha' in text or 'acid' in text:
            return 'a1ag'
        if 'myelin' in text or re.search(r'\bmog\b', text):
            return 'mog'
        return 'glycoprotein_other'
    if re.search(r'\bigm\b', text):
        return 'igm'
    if re.search(r'\biga\b', text) and not re.search(r'\bigg\b', text):
        return 'iga'
    if re.search(r'\bigg\b', text):
        return 'igg'
    return 'b2gp_other'


def _rubella_panel_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'rubella' not in text:
        return 'other'
    if 'cmv' in text:
        return 'rubella_cmv'
    if 'avidity' in text:
        return 'avidity'
    if re.search(r'\bigm\b', text):
        return 'igm'
    if re.search(r'\bigg\b', text):
        return 'igg'
    return 'rubella_other'


def _metanephrine_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'metanephrine' not in text and 'metanepherin' not in text:
        return 'other'
    if re.search(r'\bnon\b', text):
        if 'plasma' in text or 'plzma' in text:
            return 'non_plasma'
        if 'urine' in text or '24' in text.split():
            return 'non_urine'
        if 'serum' in text:
            return 'non_serum'
        return 'non'
    if 'free' in text and 'serum' in text:
        return 'free_serum'
    if 'free' in text and ('plasma' in text or 'plzma' in text):
        return 'free_plasma'
    if '24' in text.split() or 'hrs' in text or 'hours' in text:
        return 'urine_24'
    if 'spot' in text:
        return 'spot'
    if 'stool' in text:
        return 'stool'
    if 'plasma' in text or 'plzma' in text:
        return 'plasma'
    if 'serum' in text:
        return 'serum'
    if 'free' in text:
        return 'free'
    return 'metanephrine_other'


def _chikungunya_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'chikungunya' not in text:
        return 'other'
    if 'rapid' in text:
        return 'rapid'
    has_igg = 'igg' in text
    has_igm = 'igm' in text
    if has_igg and has_igm:
        return 'igg_igm'
    if has_igm and not has_igg:
        return 'igm'
    if has_igg and not has_igm:
        return 'igg'
    return 'chik_other'


def _dengue_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'dengue' not in text:
        return 'other'
    rapid = 'rapid' in text
    elisa = 'elisa' in text
    ns1 = 'ns1' in text
    igg = 'igg' in text
    igm = 'igm' in text
    if rapid and ns1 and igg:
        return 'rapid_igg_igm_ns1'
    if rapid and igg and igm:
        return 'rapid_igg_igm'
    if rapid and ns1:
        return 'ns1_rapid'
    if elisa and ns1 and igg:
        return 'elisa_panel'
    if elisa and igm and not igg:
        return 'elisa_igm'
    if elisa and igg and not igm:
        return 'elisa_igg'
    if elisa:
        return 'elisa_other'
    return 'dengue_other'


def _toxic_element_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'toxic' not in text:
        return 'other'
    if 'urine' in text:
        return 'urine'
    if re.search(r'\b21\b', text):
        return 'blood21'
    if re.search(r'\b9\b', text):
        return 'blood9'
    return 'toxic_other'


def _fungus_culture_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'fungus' not in text and 'fungal' not in text:
        return 'other'
    if 'sputum' in text:
        return 'sputum'
    if 'pus' in text:
        return 'pus'
    if 'fluid' in text:
        return 'fluid'
    return 'fungus_other'


def _hepatitis_marker_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'psa' in text or 'prostate' in text or 'prostrate' in text:
        return 'psa'
    if 'hepatitis' not in text and not re.search(r'\b(hbs|hbc|hav|hbe|hcv)\b', text):
        return 'other'
    if 'hav' in text or 'hepatitis a' in text:
        if 'total' in text:
            return 'hav_total'
        if re.search(r'\bigg\b', text):
            return 'hav_igg'
        if re.search(r'\bigm\b', text):
            if 'hav igm' in text:
                return 'hav_igm'
            return 'hav_igm_plain'
        return 'hav'
    if 'hcv' in text or 'hepatitis c' in text:
        return 'hcv'
    if 'core' in text or re.search(r'\bhbc\b', text):
        return 'hbc_igm' if re.search(r'\bigm\b', text) else 'hbc_total'
    if 'envelope' in text or re.search(r'\bhbe\b', text):
        return 'hbe'
    if 'surface' in text or re.search(r'\bhbs\b', text):
        if re.search(r'\bigm\b', text):
            return 'hbs_igm'
        if re.search(r'\bigg\b', text):
            return 'hbs_igg'
        if 'rapid' in text:
            return 'hbs_rapid'
        if 'elisa' in text:
            return 'hbs_elisa'
        if 'clia' in text:
            return 'hbs_clia'
        return 'hbs'
    return 'hepb_other'


def _bactec_assay_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'bactec' not in text:
        return 'other'
    if 'anaerobic' in text:
        atmosphere = 'anaerobic'
    elif 'aerobic' in text:
        atmosphere = 'aerobic'
    else:
        atmosphere = 'unspecified'
    if 'pus' in text:
        return f'pus_{atmosphere}'
    if 'fluid' in text:
        return f'fluid_{atmosphere}'
    if 'blood' in text:
        return f'blood_{atmosphere}'
    return f'bactec_{atmosphere}'


def _jak2_assay_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'jak2' not in text and 'jak 2' not in text:
        return 'other'
    if 'analysis' in text:
        return 'analysis'
    return 'jak2_other'


def _phenytoin_assay_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'phenytoin' not in text and 'dilantin' not in text and 'eptoin' not in text and 'epsilon' not in text:
        return 'other'
    if any(token in text for token in ('dilantin', 'eptoin', 'epsilon')):
        return 'combo'
    return 'phenytoin'


def _thyroid_profile_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'thyroid' not in text or 'profile' not in text:
        return 'other'
    if '5' in text.split():
        return 'profile5'
    return 'thyroid_profile_other'


def _urine_protein_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'urine' not in text or 'protein' not in text:
        return 'other'
    if '24' in text.split() or 'hours' in text or 'hrs' in text:
        return 'timed'
    if 'spot' in text:
        return 'spot'
    if 'random' in text:
        if 'cretinine' in text:
            return 'random_cretinine'
        return 'random_ratio'
    return 'urine_protein_other'


def _bence_jones_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'bence' not in text:
        return 'other'
    if '24' in text.split() or 'hours' in text:
        return 'timed'
    if 'qual' in text:
        return 'qual'
    return 'bence_other'


def _xpert_specimen_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'xpert' not in text and 'naat' not in text:
        return 'other'
    for spec in ('menstruation', 'csf', 'fluid', 'pus', 'sputum', 'tissue', 'urine'):
        if spec in text:
            return spec
    return 'xpert_other'


def _mycoplasma_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'mycoplasma' not in text:
        return 'other'
    if re.search(r'\bigm\b', text):
        return 'igm'
    if re.search(r'\bigg\b', text):
        return 'igg'
    return 'mycoplasma_other'


def _apl_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'phospholipid' not in text and not re.search(r'\bapl\b', text):
        return 'other'
    has_igg = bool(re.search(r'\bigg\b', text))
    has_igm = bool(re.search(r'\bigm\b', text))
    if has_igg and has_igm:
        return 'igg_igm'
    if has_igm:
        return 'igm'
    if has_igg:
        return 'igg'
    return 'apl_other'


def _swab_cs_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'swab' not in text or not re.search(r'\bc\s+s\b', text):
        return 'other'
    for site in ('cervical', 'vaginal', 'throat', 'nasal', 'eye', 'ear'):
        if site in text:
            return site
    return 'swab_generic'


def _cea_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'cea' not in text and 'embryonic' not in text:
        return 'other'
    if 'fluid' in text:
        return 'fluid'
    return 'serum'


def _troponin_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'troponin' not in text:
        return 'other'
    if re.search(r'\bt\b', text) and not re.search(r'\bi\b', text):
        return 't'
    if 'qual' in text:
        return 'i_qual'
    if 'quant' in text:
        return 'i_quant'
    return 'troponin_other'


def _phenol_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'phenol' in text:
        return 'phenol'
    if 'urine' in text and 'random' in text:
        return 'urine_random_other'
    return 'other'


def _milk_cs_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'milk' not in text or not re.search(r'\bc\s+s\b', text):
        return 'other'
    if 'cow' in text:
        return 'cow'
    return 'milk'


def _cortisol_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'cortisol' not in text:
        return 'other'
    if 'deoxy' in text:
        return 'deoxy'
    if 'evening' in text:
        return 'evening'
    if 'morning' in text:
        return 'morning'
    if '24' in text.split() or 'hrs' in text or 'hours' in text:
        return 'urine_24'
    if 'spot' in text or 'urine' in text:
        return 'spot'
    return 'cortisol_other'


def _gonadotropin_kind(name_norm: str) -> str:
    text = name_norm or ''
    has_lh = bool(re.search(r'\blh\b', text) or 'luteinising' in text or 'luteinizing' in text)
    has_fsh = 'fsh' in text or 'follicle' in text
    if not has_lh and not has_fsh:
        return 'other'
    has_prl = 'prl' in text or 'prolactin' in text
    has_tsh = bool(re.search(r'\btsh\b', text))
    if has_lh and has_fsh and has_prl and has_tsh:
        return 'lh_fsh_prl_tsh'
    if has_lh and has_fsh and has_prl:
        return 'lh_fsh_prl'
    if has_lh and has_fsh:
        return 'ratio'
    if has_lh:
        return 'lh'
    return 'fsh'


def _acr_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'albumin' not in text and not re.search(r'\bacr\b', text):
        return 'other'
    if 'microalbumin' in text and 'albumin creatinine' not in text:
        return 'microalbumin_ratio' if 'ratio' in text else 'microalbumin'
    if 'creatinine' not in text and not re.search(r'\bacr\b', text):
        return 'other'
    if 'serum' in text:
        return 'serum'
    if 'fluid' in text:
        return 'fluid'
    if '24' in text.split() or 'hours' in text:
        return 'urine_24'
    if 'urine' in text:
        return 'urine'
    return 'acr_other'


def _protein_s_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'protein s' not in text and 'apsr' not in text:
        return 'other'
    if 'resistance' in text or 'apsr' in text:
        return 'apsr'
    return 'protein_s'


def _uric_acid_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'uric' not in text:
        return 'other'
    timed = '24' in text.split() or 'hrs' in text or 'hours' in text
    if 'creatinine' in text:
        return 'ratio_24' if timed else 'ratio'
    if 'synovial' in text or 'fluid' in text:
        return 'fluid'
    if 'spot' in text:
        return 'spot'
    if timed or 'urine' in text:
        return 'urine_24' if timed else 'urine'
    return 'serum'


def _ebv_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'epstein' not in text and 'ebv' not in text and 'ebna' not in text:
        return 'other'
    igm = bool(re.search(r'\bigm\b', text))
    igg = bool(re.search(r'\bigg\b', text))
    if 'ebna' in text or 'nuclear' in text:
        return 'ebna_igg' if igg else 'ebna'
    if 'capsid' in text or re.search(r'\bvca\b', text):
        if igm and not igg:
            return 'vca_igm'
        if igg and not igm:
            return 'vca_igg'
        return 'vca'
    if igm and not igg:
        return 'ebv_igm'
    if igg and not igm:
        return 'ebv_igg'
    return 'ebv_other'


def _vzv_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'varicella' not in text and 'chicken' not in text and not re.search(r'\bvzv\b', text):
        return 'other'
    igm = bool(re.search(r'\bigm\b', text))
    igg = bool(re.search(r'\bigg\b', text))
    if igg and igm:
        return 'combo'
    if igm:
        return 'igm'
    if igg:
        return 'igg'
    return 'vzv_other'


def _ldh_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'ldh' not in text and 'dehydrogenase' not in text and 'dehyderogenase' not in text:
        return 'other'
    if 'fluid' in text:
        return 'fluid'
    if 'plasma' in text:
        return 'plasma'
    return 'serum'


def _musk_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'musk' in text:
        return 'musk'
    return 'other'


def _folate_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'folate' not in text and 'folic' not in text:
        return 'other'
    if 'rbc' in text:
        return 'folate_rbc'
    if 'profile' in text or 'vitamin' in text:
        return 'folate_profile'
    if text == 'folic acid' or text.endswith(' folic acid'):
        return 'folic_acid_single'
    return 'folate_other'


def _urea_urine_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'urea' not in text:
        return 'other'
    if 'spot' in text:
        return 'urea_spot'
    if '24' in text or 'hrs' in text or 'hours' in text:
        return 'urea_24'
    return 'urea_other'


def _calcium_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'calcium' not in text:
        return 'other'
    if 'ionized' in text:
        return 'ionized'
    if 'spot' in text:
        return 'spot'
    if '24' in text or 'hrs' in text:
        return 'urine_24'
    if 'creatinine' in text or 'ratio' in text:
        return 'ratio'
    if 'profile' in text or 'vitamin' in text:
        return 'profile'
    return 'serum'


def _vma_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'vma' not in text and 'vanillylmandelic' not in text:
        return 'other'
    if 'spot' in text:
        return 'vma_spot'
    if '24' in text or 'hrs' in text or 'hours' in text:
        return 'vma_24'
    return 'vma_other'


def _cbc_assay_kind(name_norm: str) -> str:
    text = name_norm or ''
    if not re.search(r'\bcomplete blood count\b', text) and not re.search(r'\(cbc\)', text):
        if re.search(r'\bcbc\b', text) and len(text) <= 48:
            if '+' in text or 'esr' in text:
                return 'cbc_combo'
            return 'cbc_panel'
        return 'other'
    if '+' in text or re.search(r'\besr\b', text) or 'ps' in text:
        return 'cbc_combo'
    return 'cbc_panel'


def _crp_assay_kind(name_norm: str) -> str:
    text = name_norm or ''
    compact = re.sub(r'[\s\-_]+', '', text)
    if 'hscrp' in compact or re.search(r'\bhs\s*crp\b', text):
        return 'hscrp'
    if re.search(r'\bprotein\s*c\b', text) and 'reactive' not in text:
        return 'protein_c'
    if 'reactive' in text and 'protein' in text:
        return 'crp'
    return 'other'


def _hba1c_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'hba1c' not in text and 'haemoglobin' not in text and 'hemoglobin' not in text:
        return 'other'
    if 'graph' in text:
        return 'hba1c_graph'
    if 'glycated' in text:
        return 'hba1c_glycated'
    if text.strip() == 'hba1c':
        return 'hba1c_plain'
    return 'hba1c_other'


def _centromere_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'centromere' in text:
        return 'centromere'
    if 'antibody' in text or re.search(r'\banti\b', text):
        return 'other_antibody'
    return 'other'


def _fta_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'fta' not in text and 'treponemal' not in text:
        return 'other'
    if 'csf' in text:
        return 'csf'
    if 'serum' in text or 'fluorescent' in text:
        return 'serum'
    return 'fta_other'


def _vitamin_d_assay_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'vitamin' not in text and not re.search(r'\bd2\b|\bd3\b', text):
        return 'other'
    if 'profile' in text and ('d2' in text or 'd3' in text or 'vid' in text):
        if any(token in text for token in ('b12', 'folic', 'calcium', 'tsh')):
            return 'broad_profile'
        return 'd2_d3_total'
    if 'd3' in text and 'total' in text and 'd2' not in text:
        return 'd3_total'
    if 'd2' in text and 'd3' not in text and 'profile' not in text:
        return 'd2'
    if 'd3' in text and 'profile' not in text:
        return 'd3'
    if re.search(r'\bvitamin d\b', text) or text.strip() == 'vitamin d':
        return 'vitamin_d'
    return 'other'


def _hiv_assay_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'hiv' not in text:
        return 'other'
    if 'western' in text:
        return 'western'
    return 'hiv_other'


def _fibrinogen_assay_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'fibrinogen' not in text:
        return 'other'
    if 'degradation' in text or re.search(r'\bfdp\b', text):
        return 'fdp'
    return 'fibrinogen'


def _hpylori_assay_kind(name_norm: str) -> str:
    text = name_norm or ''
    if 'pylori' not in text and 'helicobacter' not in text:
        return 'other'
    if 'antigen' in text or 'stool' in text:
        return 'antigen'
    if re.search(r'\bigm\b', text):
        return 'igm'
    if re.search(r'\bigg\b', text):
        return 'igg'
    if re.search(r'\biga\b', text):
        return 'iga'
    return 'hp_other'


def import_row_applies_to_test(row: dict, test: Test) -> bool:
    """Prevent DHEA vs DHEA-S (and similar pairs) from sharing import rows."""
    row_norm = _norm((row.get('test_name') or ''))
    test_norm = _norm(test.name or '')
    if row_norm and row_norm == test_norm:
        return True
    for alias in row.get('match_names') or []:
        an = _norm(alias)
        if an and an == test_norm:
            return True
        if (alias or '').strip().lower() == (test.name or '').strip().lower():
            return True
    if _is_sulphate_assay(row_norm) != _is_sulphate_assay(test_norm):
        return False
    row_typhi = _typhi_dot_panel_kind(row_norm)
    test_typhi = _typhi_dot_panel_kind(test_norm)
    if row_typhi != 'other' or test_typhi != 'other':
        if row_typhi != test_typhi:
            return False
    row_chlam = _chlamydia_antibody_kind(row_norm)
    test_chlam = _chlamydia_antibody_kind(test_norm)
    if row_chlam != 'other' or test_chlam != 'other':
        if row_chlam != test_chlam:
            return False
    row_card = _cardiolipin_kind(row_norm)
    test_card = _cardiolipin_kind(test_norm)
    if row_card != 'other' or test_card != 'other':
        if row_card != test_card:
            return False
    row_cs = _culture_sensitivity_kind(row_norm)
    test_cs = _culture_sensitivity_kind(test_norm)
    if row_cs != 'other' or test_cs != 'other':
        if row_cs != test_cs:
            return False
    row_sputum_afb = _sputum_afb_assay_kind(row_norm)
    test_sputum_afb = _sputum_afb_assay_kind(test_norm)
    if row_sputum_afb != 'other' or test_sputum_afb != 'other':
        if row_sputum_afb != test_sputum_afb:
            return False
    row_hp = _hpylori_assay_kind(row_norm)
    test_hp = _hpylori_assay_kind(test_norm)
    if row_hp != 'other' or test_hp != 'other':
        if row_hp != test_hp:
            return False
    row_fib = _fibrinogen_assay_kind(row_norm)
    test_fib = _fibrinogen_assay_kind(test_norm)
    if row_fib != 'other' or test_fib != 'other':
        if row_fib != test_fib:
            return False
    for kind_fn in (
        _hcv_assay_kind,
        _tb_pcr_specimen,
        _g6pd_assay_kind,
        _bhcg_assay_kind,
        _hsv_assay_kind,
        _torch_panel_kind,
        _hiv_assay_kind,
        _vitamin_d_assay_kind,
        _bactec_assay_kind,
        _jak2_assay_kind,
        _phenytoin_assay_kind,
        _thyroid_profile_kind,
        _urine_protein_kind,
        _fungus_culture_kind,
        _hepatitis_marker_kind,
        _triple_h_kind,
        _gliadin_kind,
        _b2gp_kind,
        _rubella_panel_kind,
        _metanephrine_kind,
        _chikungunya_kind,
        _dengue_kind,
        _toxic_element_kind,
        _desmoglein_kind,
        _pla2r_kind,
        _dsdna_kind,
        _bence_jones_kind,
        _xpert_specimen_kind,
        _mycoplasma_kind,
        _apl_kind,
        _swab_cs_kind,
        _cea_kind,
        _troponin_kind,
        _fta_kind,
        _phenol_kind,
        _milk_cs_kind,
        _cortisol_kind,
        _gonadotropin_kind,
        _acr_kind,
        _protein_s_kind,
        _uric_acid_kind,
        _ebv_kind,
        _vzv_kind,
        _ldh_kind,
        _centromere_kind,
        _vma_kind,
        _cbc_assay_kind,
        _crp_assay_kind,
        _hba1c_kind,
        _calcium_kind,
        _musk_kind,
        _folate_kind,
        _urea_urine_kind,
    ):
        row_kind = kind_fn(row_norm)
        test_kind = kind_fn(test_norm)
        if row_kind != 'other' or test_kind != 'other':
            if row_kind != test_kind:
                return False
    if row_norm and _alias_token_match(row_norm, test_norm):
        return True
    for alias in row.get('match_names') or []:
        if _alias_token_match(_norm(alias), test_norm):
            return True
    return False


def _alias_token_match(alias_norm: str, name_norm: str) -> bool:
    """True when alias and catalog name refer to the same assay (token-safe)."""
    if not alias_norm or not name_norm:
        return False
    if alias_norm == name_norm:
        return True
    ta = {t for t in alias_norm.split() if t}
    tb = {t for t in name_norm.split() if t}
    if not ta or not tb:
        return False
    # One name's tokens fully contained in the other (ANTI CCP ⊂ full Anti-CCP title)
    if ta <= tb or tb <= ta:
        return True
    shared = {t for t in (ta & tb) if len(t) >= 4}
    if len(shared) >= 2:
        return True
    return False


def find_all_tests_by_names(names: list[str], catalog: list[Test] | None = None) -> list[Test]:
    """Return catalog tests matching aliases.

    Short codes (ALP, CRP, AEC…) only match exact name/short_name/code.
    Longer aliases may also match by token containment either way.
    """
    cleaned = [n.strip() for n in names if (n or '').strip()]
    cleaned = [n for n in cleaned if not re.search(r'\b(jhon|john)\s+doe\b', n, re.I)]
    if not cleaned:
        return []

    if catalog is None:
        catalog = list(Test.objects.all().only('id', 'name', 'short_name', 'test_code'))

    norms = {_norm(n) for n in cleaned if _norm(n)}
    short_norms = {n for n in norms if len(n) < 8}
    long_norms = {n for n in norms if len(n) >= 8}
    hits: dict[int, Test] = {}

    lower_exact = {(t.name or '').strip().lower(): t for t in catalog if (t.name or '').strip()}
    for name in cleaned:
        hit = lower_exact.get(name.lower())
        if hit:
            hits[hit.id] = hit

    for test in catalog:
        candidates = {_norm(test.name), _norm(test.short_name), _norm(test.test_code)}
        candidates.discard('')
        name_norm = _norm(test.name)
        # Exact normalized equality against name / short_name / code
        if candidates & norms:
            hits[test.id] = test
            continue
        matched = False
        for n in long_norms:
            if _alias_token_match(n, name_norm) or any(_alias_token_match(n, c) for c in candidates):
                hits[test.id] = test
                matched = True
                break
        if matched:
            continue
        # Short codes: exact candidate / name equality only
        for n in short_norms:
            if n and (name_norm == n or n in candidates):
                hits[test.id] = test
                break
    return list(hits.values())


def find_test_by_names(names: list[str], catalog: list[Test] | None = None) -> Test | None:
    hits = find_all_tests_by_names(names, catalog=catalog)
    if not hits:
        return None
    # Prefer the longest/most specific catalog name when multiple match.
    hits.sort(key=lambda t: len((t.name or '').strip()), reverse=True)
    return hits[0]


def load_report_detail_rows(path: Path | None = None) -> list[dict]:
    source = path or DEFAULT_JSON
    data = json.loads(source.read_text(encoding='utf-8'))
    if not isinstance(data, list):
        raise ValueError('Report detail JSON must be a list of tests.')
    return data


def import_report_details(
    rows: list[dict],
    *,
    create_missing: bool = True,
    dry_run: bool = False,
) -> dict:
    created_tests = 0
    updated_tests = 0
    created_params = 0
    updated_params = 0
    unmatched = []
    imported = []

    # One catalog load — avoids N remote full-table scans on Railway.
    catalog = list(
        Test.objects.only(
            'id',
            'name',
            'short_name',
            'test_code',
            'sample_type',
            'report_note',
            'report_comments',
            'clinical_significance',
            'report_extra_sections',
        )
    )
    params_by_test: dict[int, dict[str, TestParameter]] = {}
    for param in TestParameter.objects.only(
        'id',
        'test_id',
        'parameter_name',
        'unit',
        'method',
        'reference_range_male',
        'reference_range_female',
        'reference_range_child',
        'reference_range_display',
        'sample_value',
        'sort_order',
        'is_active',
    ):
        params_by_test.setdefault(param.test_id, {})[param.parameter_name] = param

    for row_index, row in enumerate(rows, start=1):
        test_name = (row.get('test_name') or '').strip()
        match_names = list(row.get('match_names') or [])
        if test_name and test_name not in match_names:
            match_names.insert(0, test_name)

        targets = [
            t for t in find_all_tests_by_names(match_names, catalog=catalog)
            if import_row_applies_to_test(row, t)
        ]
        created_this = False
        if not targets:
            if not create_missing or not test_name:
                unmatched.append(test_name or '(missing test_name)')
                continue
            if dry_run:
                created_tests += 1
                imported.append({'test_name': test_name, 'action': 'create_test', 'parameters': len(row.get('parameters') or [])})
                continue
            test = Test.objects.create(
                name=test_name,
                price=0,
                mrp=0,
                sample_type=(row.get('sample_type') or '').strip(),
            )
            catalog.append(test)
            params_by_test[test.id] = {}
            targets = [test]
            created_this = True
            created_tests += 1

        sample_type = (row.get('sample_type') or '').strip()
        note_provided = 'report_note' in row
        report_note = (row.get('report_note') or '').strip()
        report_comments = (row.get('report_comments') or '').strip()
        clinical_provided = 'clinical_significance' in row
        clinical_significance = (row.get('clinical_significance') or '').strip()
        extra_provided = 'report_extra_sections' in row
        extra = row.get('report_extra_sections') or {}
        if not isinstance(extra, dict):
            extra = {}

        # Collapse duplicate parameter names within one report row (last wins).
        deduped: dict[str, tuple[int, dict]] = {}
        for index, param in enumerate(row.get('parameters') or [], start=1):
            pname = (param.get('parameter_name') or '').strip()[:200]
            if not pname or not _is_usable_parameter_name(pname):
                continue
            deduped[pname] = (index, param)

        if dry_run:
            if not created_this:
                updated_tests += len(targets)
            for test in targets:
                imported.append({
                    'test_name': test.name,
                    'action': 'update_test',
                    'parameters': len(deduped),
                })
        else:
            for target_index, test in enumerate(targets):
                with transaction.atomic():
                    dirty = []
                    if sample_type and sample_type != (test.sample_type or ''):
                        test.sample_type = sample_type
                        dirty.append('sample_type')
                    if note_provided and report_note != (test.report_note or ''):
                        test.report_note = report_note
                        dirty.append('report_note')
                    if report_comments and report_comments != (test.report_comments or ''):
                        test.report_comments = report_comments
                        dirty.append('report_comments')
                    if clinical_provided and clinical_significance != (test.clinical_significance or ''):
                        test.clinical_significance = clinical_significance
                        dirty.append('clinical_significance')
                    if extra_provided and extra != (test.report_extra_sections or {}):
                        test.report_extra_sections = extra
                        dirty.append('report_extra_sections')
                    if not test.is_active:
                        test.is_active = True
                        dirty.append('is_active')
                    if dirty:
                        test.save(update_fields=[*dirty])
                        if not (created_this and target_index == 0):
                            updated_tests += 1

                    param_count = 0
                    keep_names = set()
                    existing_map = params_by_test.setdefault(test.id, {})

                    to_bulk_update: list[TestParameter] = []
                    to_create: list[TestParameter] = []
                    seen_update_ids: set[int] = set()
                    for pname, (index, param) in deduped.items():
                        keep_names.add(pname)
                        display_raw = (
                            param.get('reference_range_display')
                            or param.get('biological_reference_range')
                            or ''
                        )
                        incoming = {
                            'unit': _clean_field(param.get('unit'), 50),
                            'method': _clean_field(param.get('method'), 100),
                            'reference_range_male': _clean_field(param.get('reference_range_male'), 100),
                            'reference_range_female': _clean_field(param.get('reference_range_female'), 100),
                            'reference_range_child': _clean_field(param.get('reference_range_child'), 100),
                            'reference_range_display': (display_raw or '').strip(),
                            'sample_value': _clean_field(param.get('sample_value'), 8000),
                            'sort_order': int(param.get('sort_order') or index),
                            'is_active': True,
                        }
                        existing = existing_map.get(pname)
                        # Also reuse a single empty stub param (common for short-name catalog rows).
                        if not existing:
                            stubs = [
                                p for p in existing_map.values()
                                if p.is_active and not _param_is_real(p)
                            ]
                            if len(stubs) == 1 and len(deduped) == 1:
                                existing = stubs[0]
                                # Rename stub only when target name is free.
                                if pname not in existing_map:
                                    existing.parameter_name = pname
                                    existing_map[pname] = existing
                        if existing:
                            for key in (
                                'unit',
                                'method',
                                'reference_range_male',
                                'reference_range_female',
                                'reference_range_child',
                                'reference_range_display',
                                'sample_value',
                            ):
                                new_val = incoming[key]
                                old_val = (getattr(existing, key) or '').strip()
                                setattr(existing, key, new_val if new_val else old_val)
                            existing.sort_order = incoming['sort_order']
                            existing.is_active = True
                            if existing.id not in seen_update_ids:
                                to_bulk_update.append(existing)
                                seen_update_ids.add(existing.id)
                                updated_params += 1
                        else:
                            obj = TestParameter(test=test, parameter_name=pname, **incoming)
                            to_create.append(obj)
                            created_params += 1
                        param_count += 1

                    if to_create:
                        TestParameter.objects.bulk_create(
                            to_create,
                            batch_size=100,
                            ignore_conflicts=True,
                        )
                        created_names = [obj.parameter_name for obj in to_create]
                        for obj in TestParameter.objects.filter(test=test, parameter_name__in=created_names):
                            existing_map[obj.parameter_name] = obj
                    if to_bulk_update:
                        TestParameter.objects.bulk_update(
                            to_bulk_update,
                            [
                                'unit',
                                'method',
                                'reference_range_male',
                                'reference_range_female',
                                'reference_range_child',
                                'reference_range_display',
                                'sample_value',
                                'sort_order',
                                'is_active',
                                'parameter_name',
                            ],
                            batch_size=100,
                        )

                    # Deactivate parameters superseded by this import row.
                    if keep_names:
                        obsolete_ids = [
                            p.id for name, p in existing_map.items()
                            if name not in keep_names and p.is_active
                        ]
                        if obsolete_ids:
                            TestParameter.objects.filter(id__in=obsolete_ids).update(is_active=False)
                            for name, p in list(existing_map.items()):
                                if name not in keep_names:
                                    p.is_active = False

                    imported.append({
                        'test_id': test.id,
                        'test_name': test.name,
                        'action': 'created' if created_this and target_index == 0 else 'updated',
                        'parameters': param_count,
                    })

            if row_index % 25 == 0 or row_index == len(rows):
                print(
                    f'import progress {row_index}/{len(rows)} '
                    f'created_params={created_params} updated_params={updated_params}',
                    flush=True,
                )

    propagated = {'copied_tests': 0, 'copied_parameters': 0, 'deactivated_stubs': 0}
    if not dry_run:
        propagated = propagate_duplicate_report_details()

    return {
        'dry_run': dry_run,
        'created_tests': created_tests,
        'updated_tests': updated_tests,
        'created_parameters': created_params,
        'updated_parameters': updated_params,
        'unmatched': unmatched,
        'imported': imported,
        'total_rows': len(rows),
        'propagated': propagated,
    }


def _param_is_real(param: TestParameter) -> bool:
    return bool(
        (param.unit or '').strip()
        or (param.method or '').strip()
        or (param.reference_range_male or '').strip()
        or (param.reference_range_female or '').strip()
        or (param.reference_range_child or '').strip()
    )


def propagate_duplicate_report_details() -> dict:
    """Copy letterhead details onto same-name catalog duplicates and drop empty stub rows."""
    tests = list(Test.objects.all())
    params_by_test: dict[int, list[TestParameter]] = {}
    for param in TestParameter.objects.filter(is_active=True):
        params_by_test.setdefault(param.test_id, []).append(param)

    grouped: dict[str, list[Test]] = {}
    for test in tests:
        grouped.setdefault(_norm(test.name), []).append(test)

    copied_tests = 0
    copied_params = 0
    deactivated = 0
    stub_ids: list[int] = []

    for group in grouped.values():
        decorated = []
        for test in group:
            active = params_by_test.get(test.id, [])
            real = [param for param in active if _param_is_real(param)]
            decorated.append((len(real), test, real, active))
        donor_real_count, donor, donor_real, _donor_active = max(decorated, key=lambda item: item[0])
        if not donor_real_count:
            continue

        for real_count, test, _real, active in decorated:
            if test.id == donor.id or real_count:
                continue
            dirty = []
            for field in (
                'sample_type',
                'report_note',
                'report_comments',
                'clinical_significance',
            ):
                incoming = (getattr(donor, field) or '').strip()
                if incoming and not (getattr(test, field) or '').strip():
                    setattr(test, field, getattr(donor, field))
                    dirty.append(field)
            extra = donor.report_extra_sections or {}
            if extra and not (test.report_extra_sections or {}):
                test.report_extra_sections = extra
                dirty.append('report_extra_sections')
            if dirty:
                test.save(update_fields=dirty)
                copied_tests += 1
            for param in donor_real:
                saved, _created = TestParameter.objects.update_or_create(
                    test=test,
                    parameter_name=param.parameter_name,
                    defaults={
                        'unit': param.unit,
                        'method': param.method,
                        'reference_range_male': param.reference_range_male,
                        'reference_range_female': param.reference_range_female,
                        'reference_range_child': param.reference_range_child,
                        'reference_range_display': param.reference_range_display,
                        'sample_value': param.sample_value,
                        'sort_order': param.sort_order,
                        'is_active': True,
                    },
                )
                params_by_test.setdefault(test.id, []).append(saved)
                copied_params += 1

        for test in group:
            active = params_by_test.get(test.id, [])
            if not any(_param_is_real(param) for param in active):
                continue
            test_name = _norm(test.name)
            for param in active:
                if _param_is_real(param):
                    continue
                if (param.sample_value or '').strip() or (param.reference_range_display or '').strip():
                    continue
                # Only drop an empty catalog stub named after the test itself.
                if _norm(param.parameter_name) == test_name:
                    stub_ids.append(param.id)

    if stub_ids:
        deactivated = TestParameter.objects.filter(id__in=stub_ids, is_active=True).update(is_active=False)

    return {
        'copied_tests': copied_tests,
        'copied_parameters': copied_params,
        'deactivated_stubs': deactivated,
    }


def import_from_json_file(path: Path | None = None, *, create_missing: bool = True, dry_run: bool = False) -> dict:
    rows = load_report_detail_rows(path)
    return import_report_details(rows, create_missing=create_missing, dry_run=dry_run)
