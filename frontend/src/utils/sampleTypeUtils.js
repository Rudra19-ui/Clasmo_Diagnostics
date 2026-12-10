/** Split composite sample types (e.g. "EDTA Blood, Serum"). */
export function parseSampleTypes(sampleType) {
  const raw = String(sampleType || 'General').trim();
  const parts = raw.split(/[,/|]/).map((part) => part.trim()).filter(Boolean);
  return parts.length ? parts : ['General'];
}

/** Normalized key for grouping — same physical sample shares one barcode. */
export function sampleTypeKey(sampleType) {
  const trimmed = String(sampleType || 'General').trim();
  return trimmed ? trimmed.toLowerCase() : 'general';
}

/** One barcode row per distinct sample type; multiple tests with the same type share one row. */
export function groupTestsBySampleType(tests) {
  const groups = new Map();

  (tests || []).forEach((test) => {
    parseSampleTypes(test.sample_type).forEach((rawType) => {
      const key = sampleTypeKey(rawType);
      if (!groups.has(key)) {
        groups.set(key, { sampleType: rawType, tests: [] });
      }
      const group = groups.get(key);
      if (!group.tests.some((row) => row.id === test.id)) {
        group.tests.push(test);
      }
    });
  });

  return Array.from(groups.values());
}