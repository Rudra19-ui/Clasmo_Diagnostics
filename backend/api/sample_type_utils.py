"""Normalize sample types so one physical tube = one barcode row (Serum/SERUM, Edta/EDTA Blood, etc.)."""
import re
import unicodedata

# Folded alias -> canonical group key
SAMPLE_TYPE_ALIASES = {
    'serum': 'serum',
    'edta': 'edta_blood',
    'edta blood': 'edta_blood',
    'edta plasma': 'edta_blood',
    'edta whole blood': 'edta_blood',
    'edta blood whole blood': 'edta_blood',
    'citrated plasma': 'citrated_plasma',
    'citrate plasma': 'citrated_plasma',
    'sodium citrate': 'citrated_plasma',
    'fluoride plasma': 'fluoride_plasma',
    'urine': 'urine',
    'csf': 'csf',
    'body fluid': 'body_fluid',
    'drain fluid': 'body_fluid',
    'heparin': 'heparin',
    'stool': 'stool',
    'semen': 'semen',
    'sputum': 'sputum',
    'pus': 'pus',
    'tissue': 'tissue',
    'swab': 'swab',
    'general': 'general',
}

SAMPLE_TYPE_CANONICAL_LABELS = {
    'serum': 'Serum',
    'edta_blood': 'EDTA Blood',
    'citrated_plasma': 'Citrated Plasma',
    'fluoride_plasma': 'Fluoride Plasma',
    'urine': 'Urine',
    'csf': 'CSF',
    'body_fluid': 'Body Fluid',
    'heparin': 'Heparin',
    'stool': 'Stool',
    'semen': 'Semen',
    'sputum': 'Sputum',
    'pus': 'Pus',
    'tissue': 'Tissue',
    'blood_culture': 'Blood Culture Bottle',
    'blood_ccf_dna': 'Blood ccfDNA Tube',
    'throat_swab': 'Throat Swab',
    'nasal_swab': 'Nasal Swab',
    'vaginal_swab': 'Vaginal Swab',
    'cervical_swab': 'Cervical Swab',
    'ear_swab': 'Ear Swab',
    'eye_swab': 'Eye Swab',
    'bronchoalveolar_swab': 'Bronchoalveolar Swab',
    'ot_swabs': 'OT Swabs',
    'vaginal_fluid': 'Vaginal Fluid',
    'breast_discharge': 'Breast Discharge',
    'menstruation_blood': 'Menstruation Blood',
    'milk': 'Milk',
    'cow_milk': 'Cow Milk',
    'mother_milk': 'Mother Milk',
    'skin_scrappings': 'Skin Scrappings',
    'slide': 'Slide',
    'stone': 'Stone',
    'block': 'Block',
    'instruments': 'Instruments',
    'liquid': 'Liquid',
    'tracheal_tube': 'Tracheal Tube',
    'swab': 'Swab',
    'general': 'General',
}

_FLUORIDE_PLASMA_RE = re.compile(r'^fluoride plasma[- ]?\d+$', re.IGNORECASE)


def clean_sample_type_token(value):
    raw = unicodedata.normalize('NFKC', value or '')
    raw = re.sub(r'[\u200b-\u200d\ufeff]', '', raw, flags=re.IGNORECASE)
    return ' '.join(raw.strip().split())


def fold_sample_type_token(value):
    cleaned = clean_sample_type_token(value).replace('_', ' ')
    return ' '.join(cleaned.casefold().split())


def sample_type_key(value):
    folded = fold_sample_type_token(value)
    if not folded or folded == 'general':
        return 'general'
    if folded in SAMPLE_TYPE_ALIASES:
        return SAMPLE_TYPE_ALIASES[folded]
    if _FLUORIDE_PLASMA_RE.match(folded):
        return 'fluoride_plasma'
    return folded.replace(' ', '_')


def canonical_sample_type_label(sample_type):
    key = sample_type_key(sample_type)
    if key in SAMPLE_TYPE_CANONICAL_LABELS:
        return SAMPLE_TYPE_CANONICAL_LABELS[key]
    cleaned = clean_sample_type_token(sample_type)
    if not cleaned:
        return 'General'
    return cleaned.title()


def split_sample_types(sample_type):
    raw = clean_sample_type_token(sample_type)
    if not raw:
        return ['General']
    parts = [part.strip() for part in re.split(r'[,/|]', raw) if part.strip()]
    return parts if parts else ['General']