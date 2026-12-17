import re
from decimal import Decimal, InvalidOperation

from .models import ReportValue

RANGE_TOKEN_RE = re.compile(
    r'^([\d.]+\s*-\s*[\d.]+|<\s*[\d.]+|>\s*[\d.]+)',
    re.IGNORECASE,
)


def parse_numeric(value):
    if value is None or value == '':
        return None
    cleaned = str(value).strip().replace(',', '')
    match = re.search(r'-?\d+\.?\d*', cleaned)
    if not match:
        return None
    try:
        return Decimal(match.group())
    except InvalidOperation:
        return None


def parse_range(range_str):
    """Parse reference range strings like '4.5-11.0', '< 5.0', '> 100', '70 - 100'."""
    if not range_str or not str(range_str).strip():
        return None, None

    text = str(range_str).strip().replace('–', '-')

    if text.startswith('<'):
        upper = parse_numeric(text[1:])
        return None, upper

    if text.startswith('>'):
        lower = parse_numeric(text[1:])
        return lower, None

    if '-' in text:
        parts = text.split('-', 1)
        low = parse_numeric(parts[0])
        high = parse_numeric(parts[1])
        return low, high

    single = parse_numeric(text)
    if single is not None:
        return single, single

    return None, None


def _classify_age_band_line(line):
    lower = line.lower()
    if re.search(r'new\s*-?\s*born|neonat|neonate|infant', lower):
        return 'newborn'
    if re.search(r'\bchildren\b|\bchild\b|\bpediatric\b|\bpaediatric\b', lower):
        return 'child'
    if re.search(r'\badults?\b', lower):
        return 'adult'
    return ''


def parse_age_banded_ranges(display_text=''):
    bands = {'newborn': '', 'child': '', 'adult': ''}
    body = str(display_text or '').strip()
    if not body:
        return bands
    lines = body.split('\n') if '\n' in body else [body]
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        band = _classify_age_band_line(line)
        if not band:
            continue
        match = RANGE_TOKEN_RE.match(line)
        if not match:
            continue
        token = re.sub(r'\s+', ' ', match.group(1)).strip()
        if not bands[band]:
            bands[band] = token
    return bands


def has_age_banded_display(display_text=''):
    bands = parse_age_banded_ranges(display_text)
    return bool(bands['newborn'] or bands['child'] or bands['adult'])


def resolve_patient_age_band(patient):
    years = patient.age_years or 0
    if years >= 18:
        return 'adult'
    if years >= 1:
        return 'child'
    return 'newborn'


def _select_banded_reference_range(parameter, age_band):
    if not age_band:
        return ''
    display = (parameter.reference_range_display or '').strip()
    banded = parse_age_banded_ranges(display)
    if banded.get(age_band):
        return banded[age_band]
    if age_band == 'child' and parameter.reference_range_child:
        return parameter.reference_range_child
    if age_band == 'adult':
        male = (parameter.reference_range_male or '').strip()
        female = (parameter.reference_range_female or '').strip()
        return male or female
    return ''


def is_child_patient(patient):
    years = patient.age_years or 0
    if years == 0:
        return False
    return years < 18


def select_reference_range(parameter, patient):
    age_band = resolve_patient_age_band(patient)
    banded_range = _select_banded_reference_range(parameter, age_band)
    if banded_range:
        return banded_range

    if is_child_patient(patient) and parameter.reference_range_child:
        return parameter.reference_range_child
    if patient.gender == 'female' and parameter.reference_range_female:
        return parameter.reference_range_female

    legacy = (
        parameter.reference_range_male
        or parameter.reference_range_female
        or parameter.reference_range_child
        or ''
    )
    if legacy:
        return legacy

    display = (parameter.reference_range_display or '').strip()
    if display and has_age_banded_display(display):
        bands = parse_age_banded_ranges(display)
        return bands['adult'] or bands['child'] or bands['newborn'] or ''

    return ''


def calculate_flag(value, parameter, patient):
    numeric = parse_numeric(value)
    if numeric is None:
        return ReportValue.FLAG_NORMAL

    if parameter.critical_low is not None and numeric <= parameter.critical_low:
        return ReportValue.FLAG_CRITICAL
    if parameter.critical_high is not None and numeric >= parameter.critical_high:
        return ReportValue.FLAG_CRITICAL

    ref_str = select_reference_range(parameter, patient)
    low, high = parse_range(ref_str)

    if low is not None and numeric < low:
        return ReportValue.FLAG_LOW
    if high is not None and numeric > high:
        return ReportValue.FLAG_HIGH

    return ReportValue.FLAG_NORMAL