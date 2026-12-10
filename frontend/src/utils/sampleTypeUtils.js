/** Folded alias -> canonical group key (one physical tube per key). */
const SAMPLE_TYPE_ALIASES = {
  serum: 'serum',
  edta: 'edta_blood',
  'edta blood': 'edta_blood',
  'edta plasma': 'edta_blood',
  'edta whole blood': 'edta_blood',
  'citrated plasma': 'citrated_plasma',
  'citrate plasma': 'citrated_plasma',
  'sodium citrate': 'citrated_plasma',
  'fluoride plasma': 'fluoride_plasma',
  urine: 'urine',
  csf: 'csf',
  'body fluid': 'body_fluid',
  'drain fluid': 'body_fluid',
  heparin: 'heparin',
  stool: 'stool',
  semen: 'semen',
  sputum: 'sputum',
  pus: 'pus',
  tissue: 'tissue',
  swab: 'swab',
  general: 'general',
};

/** Preferred display label per canonical group key. */
const SAMPLE_TYPE_CANONICAL_LABELS = {
  serum: 'Serum',
  edta_blood: 'EDTA Blood',
  citrated_plasma: 'Citrated Plasma',
  fluoride_plasma: 'Fluoride Plasma',
  urine: 'Urine',
  csf: 'CSF',
  body_fluid: 'Body Fluid',
  heparin: 'Heparin',
  stool: 'Stool',
  semen: 'Semen',
  sputum: 'Sputum',
  pus: 'Pus',
  tissue: 'Tissue',
  blood_culture: 'Blood Culture Bottle',
  blood_ccf_dna: 'Blood ccfDNA Tube',
  throat_swab: 'Throat Swab',
  nasal_swab: 'Nasal Swab',
  vaginal_swab: 'Vaginal Swab',
  cervical_swab: 'Cervical Swab',
  ear_swab: 'Ear Swab',
  eye_swab: 'Eye Swab',
  bronchoalveolar_swab: 'Bronchoalveolar Swab',
  ot_swabs: 'OT Swabs',
  vaginal_fluid: 'Vaginal Fluid',
  breast_discharge: 'Breast Discharge',
  menstruation_blood: 'Menstruation Blood',
  milk: 'Milk',
  cow_milk: 'Cow Milk',
  mother_milk: 'Mother Milk',
  skin_scrappings: 'Skin Scrappings',
  slide: 'Slide',
  stone: 'Stone',
  block: 'Block',
  instruments: 'Instruments',
  liquid: 'Liquid',
  tracheal_tube: 'Tracheal Tube',
  swab: 'Swab',
  general: 'General',
};

const FLUORIDE_PLASMA_RE = /^fluoride plasma[- ]?\d+$/i;

/** Strip invisible chars and collapse whitespace before comparing sample types. */
export function normalizeSampleTypeRaw(sampleType) {
  return String(sampleType ?? '')
    .normalize('NFKC')
    .replace(/[\u200B-\u200D\uFEFF]/g, '')
    .trim()
    .replace(/\s+/g, ' ');
}

function foldSampleTypeToken(sampleType) {
  const cleaned = normalizeSampleTypeRaw(sampleType).replace(/_/g, ' ');
  return cleaned.toLowerCase().replace(/\s+/g, ' ').trim();
}

/** Normalized key for grouping — same physical sample shares one barcode. */
export function sampleTypeKey(sampleType) {
  const folded = foldSampleTypeToken(sampleType);
  if (!folded || folded === 'general') return 'general';
  if (SAMPLE_TYPE_ALIASES[folded]) return SAMPLE_TYPE_ALIASES[folded];
  if (FLUORIDE_PLASMA_RE.test(folded)) return 'fluoride_plasma';
  return folded.replace(/ /g, '_');
}

/** True when two sample type labels refer to the same physical tube. */
export function sampleTypesMatch(left, right) {
  return sampleTypeKey(left) === sampleTypeKey(right);
}

/** Read sample type from catalog / registration test rows. */
export function getTestSampleType(test) {
  if (!test) return '';
  const raw = test.sample_type ?? test.sampleType ?? '';
  return normalizeSampleTypeRaw(raw);
}

/** Uniform label for the barcode table (e.g. Serum, not SERUM). */
export function canonicalSampleTypeLabel(sampleType) {
  const key = sampleTypeKey(sampleType);
  if (SAMPLE_TYPE_CANONICAL_LABELS[key]) return SAMPLE_TYPE_CANONICAL_LABELS[key];
  const cleaned = normalizeSampleTypeRaw(sampleType);
  if (!cleaned) return 'General';
  return cleaned
    .toLowerCase()
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

/** Split composite sample types (e.g. "EDTA Blood, Serum"). */
export function parseSampleTypes(sampleType) {
  const raw = getTestSampleType({ sample_type: sampleType }) || 'General';
  const parts = raw.split(/[,/|]/).map((part) => part.trim()).filter(Boolean);
  return parts.length ? parts : ['General'];
}

/** One barcode row per distinct sample type; multiple tests with the same type share one row. */
export function groupTestsBySampleType(tests) {
  const groups = new Map();

  (tests || []).forEach((test) => {
    const types = parseSampleTypes(getTestSampleType(test) || test.sample_type);
    types.forEach((rawType) => {
      const key = sampleTypeKey(rawType);
      if (!groups.has(key)) {
        groups.set(key, {
          sampleType: canonicalSampleTypeLabel(rawType),
          tests: [],
        });
      }
      const group = groups.get(key);
      if (!group.tests.some((row) => row.id === test.id)) {
        group.tests.push(test);
      }
    });
  });

  return Array.from(groups.values());
}

/** Resolve barcode enter/confirm fields across spelling variants (Serum/SERUM, Edta/EDTA Blood). */
export function getSampleBarcodeEntry(sampleBarcodes, sampleType) {
  const barcodes = sampleBarcodes || {};
  if (barcodes[sampleType]) return barcodes[sampleType];
  const key = sampleTypeKey(sampleType);
  const alias = Object.keys(barcodes).find((label) => sampleTypeKey(label) === key);
  return alias ? barcodes[alias] : undefined;
}