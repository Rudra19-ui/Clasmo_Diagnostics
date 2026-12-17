/**
 * Age-banded reference ranges (e.g. Ammonia: newborn / child / adult in reference_range_display).
 */

function parseAgeYearsFromText(value) {
  if (value == null || value === '') return null;
  if (typeof value === 'number' && Number.isFinite(value)) return value;
  const text = String(value);
  const yearsMatch = text.match(/(\d+)\s*(?:Y|Yr|Years?)\b/i)
    || text.match(/-(\d+)\s*\(Y\)/i)
    || text.match(/\b(\d+)\s*\(Y\)/i);
  if (yearsMatch) return Number(yearsMatch[1]);
  const bare = Number(text);
  return Number.isFinite(bare) ? bare : null;
}

/** @returns {'newborn' | 'child' | 'adult' | null} */
export function resolvePatientAgeBand(source = {}) {
  const details = source.patient_details && typeof source.patient_details === 'object'
    ? { ...source.patient_details, ...source }
    : source;

  const yearsRaw = details.age_years ?? details.patient_age ?? source.patient_age;
  let years = parseAgeYearsFromText(yearsRaw);
  if (years == null) {
    years = parseAgeYearsFromText(details.age_display ?? details.age_gender);
  }
  const months = Number(details.age_months) || 0;
  const days = Number(details.age_days) || 0;

  if (years == null) return null;
  if (years >= 18) return 'adult';
  if (years >= 1) return 'child';
  return 'newborn';
}

const RANGE_TOKEN_RE = /^([\d.]+\s*-\s*[\d.]+|<\s*[\d.]+|>\s*[\d.]+)/i;

function classifyAgeBandLine(line) {
  const lower = line.toLowerCase();
  if (/new\s*-?\s*born|neonat|neonate|infant/.test(lower)) return 'newborn';
  if (/\bchildren\b|\bchild\b|\bpediatric\b|\bpaediatric\b/.test(lower)) return 'child';
  if (/\badults?\b/.test(lower)) return 'adult';
  return '';
}

/** @returns {{ newborn: string, child: string, adult: string }} */
export function parseAgeBandedRanges(displayText = '') {
  const bands = { newborn: '', child: '', adult: '' };
  const body = String(displayText || '').trim();
  if (!body) return bands;

  const lines = body.includes('\n') ? body.split('\n') : [body];
  lines.forEach((raw) => {
    const line = raw.trim();
    if (!line) return;
    const band = classifyAgeBandLine(line);
    if (!band) return;
    const rangeMatch = line.match(RANGE_TOKEN_RE);
    if (!rangeMatch) return;
    const token = rangeMatch[1].replace(/\s+/g, ' ').trim();
    if (!bands[band]) bands[band] = token;
  });
  return bands;
}

export function hasAgeBandedDisplay(displayText = '') {
  const bands = parseAgeBandedRanges(displayText);
  return Boolean(bands.newborn || bands.child || bands.adult);
}

/** Pick numeric range string for an age band from parameter fields + display text. */
export function selectBandedReferenceRange(parameter = {}, ageBand) {
  if (!ageBand) return '';
  const display = (parameter.reference_range_display || '').trim();
  const banded = parseAgeBandedRanges(display);
  if (banded[ageBand]) return banded[ageBand];

  if (ageBand === 'child' && parameter.reference_range_child) {
    return String(parameter.reference_range_child).trim();
  }
  if (ageBand === 'adult') {
    const male = (parameter.reference_range_male || '').trim();
    const female = (parameter.reference_range_female || '').trim();
    return male || female || '';
  }
  return '';
}