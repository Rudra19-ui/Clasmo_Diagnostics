/** Derived results for calculated report parameters. */

const UREA_TO_BUN = 2.14;

export function parameterFormulaRole(name = '') {
  const text = String(name || '').trim().toLowerCase().replace(/\s+/g, ' ');
  if (!text) return null;
  if (text.includes('bun') && text.includes('creatinine') && text.includes('ratio')) {
    return 'bun_creatinine_ratio';
  }
  if (text === 'bun' || text.startsWith('bun ') || text.includes('blood urea nitrogen')) {
    return 'bun';
  }
  if (text === 'urea' || text.startsWith('urea ')) return 'urea';
  if (text.includes('creatinine') && !text.includes('ratio') && !text.includes('bun')) {
    return 'creatinine';
  }
  return null;
}

export function isCalculatedParameter(name = '') {
  const role = parameterFormulaRole(name);
  return role === 'bun' || role === 'bun_creatinine_ratio';
}

function parseNumber(value) {
  const text = String(value ?? '').trim().replace(/,/g, '');
  if (!text) return null;
  const number = Number(text);
  return Number.isFinite(number) ? number : null;
}

function formatResult(value) {
  return (Math.round((value + Number.EPSILON) * 100) / 100).toFixed(2);
}

function idOf(parameter) {
  return parameter.id ?? parameter.parameter_id;
}

/**
 * Fill BUN and BUN/Creatinine from Urea and Creatinine.
 * BUN = Urea / 2.14
 * BUN/Creatinine ratio = (Urea / 2.14) / CREATININE
 */
export function applyCalculatedParameterValues(parameters, values) {
  const next = { ...values };
  const groups = new Map();
  (parameters || []).forEach((parameter) => {
    const key = parameter.test ?? parameter.test_id ?? parameter.test_name ?? 'default';
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(parameter);
  });

  groups.forEach((group) => {
    const roles = {};
    group.forEach((parameter) => {
      const role = parameterFormulaRole(parameter.parameter_name);
      if (role && !roles[role]) roles[role] = parameter;
    });
    if (!roles.bun && !roles.bun_creatinine_ratio) return;

    const urea = roles.urea ? parseNumber(next[idOf(roles.urea)]) : null;
    const creatinine = roles.creatinine ? parseNumber(next[idOf(roles.creatinine)]) : null;
    const bun = urea == null ? null : urea / UREA_TO_BUN;

    if (roles.bun) {
      next[idOf(roles.bun)] = bun == null ? '' : formatResult(bun);
    }
    if (roles.bun_creatinine_ratio) {
      next[idOf(roles.bun_creatinine_ratio)] = (
        bun == null || creatinine == null || creatinine === 0
      ) ? '' : formatResult(bun / creatinine);
    }
  });
  return next;
}

export function applyCalculatedSampleValues(parameters) {
  const values = {};
  (parameters || []).forEach((parameter) => {
    values[idOf(parameter)] = parameter.sample_value || '';
  });
  const calculated = applyCalculatedParameterValues(parameters, values);
  return (parameters || []).map((parameter) => {
    if (!isCalculatedParameter(parameter.parameter_name)) return parameter;
    return { ...parameter, sample_value: calculated[idOf(parameter)] || '' };
  });
}
