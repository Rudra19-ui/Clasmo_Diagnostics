/** Canonical group keys for sample types that share one physical tube. */
const SAMPLE_TYPE_CANONICAL_KEYS = {
  serum: 'serum',
};

/** Preferred display label per canonical group key. */
const SAMPLE_TYPE_CANONICAL_LABELS = {
  serum: 'Serum',
  general: 'General',
};

/** Strip invisible chars and collapse whitespace before comparing sample types. */
export function normalizeSampleTypeRaw(sampleType) {
  return String(sampleType ?? '')
    .normalize('NFKC')
    .replace(/[\u200B-\u200D\uFEFF]/g, '')
    .trim()
    .replace(/\s+/g, ' ');
}

/** Read sample type from catalog / registration test rows. */
export function getTestSampleType(test) {
  if (!test) return '';
  const raw = test.sample_type ?? test.sampleType ?? '';
  return normalizeSampleTypeRaw(raw);
}

/** Normalized key for grouping — same physical sample shares one barcode. */
export function sampleTypeKey(sampleType) {
  const cleaned = normalizeSampleTypeRaw(sampleType);
  if (!cleaned || cleaned.toLowerCase() === 'general') return 'general';
  const folded = cleaned.toLowerCase();
  return SAMPLE_TYPE_CANONICAL_KEYS[folded] || folded;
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

/** Resolve barcode enter/confirm fields across Serum vs SERUM storage keys. */
export function getSampleBarcodeEntry(sampleBarcodes, sampleType) {
  const barcodes = sampleBarcodes || {};
  if (barcodes[sampleType]) return barcodes[sampleType];
  const key = sampleTypeKey(sampleType);
  const alias = Object.keys(barcodes).find((label) => sampleTypeKey(label) === key);
  return alias ? barcodes[alias] : undefined;
}