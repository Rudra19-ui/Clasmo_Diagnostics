/** Derived results for calculated report parameters. */

const UREA_TO_BUN = 2.14;

const CALCULATED_ROLES = new Set([
  'bun',
  'bun_creatinine_ratio',
  'bilirubin_indirect',
  'globulin',
  'ag_ratio',
]);

export function parameterFormulaRole(name = '') {
  const text = String(name || '').trim().toLowerCase().replace(/[\s\-_]+/g, ' ');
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
  if (text.includes('bilirubin') && text.includes('indirect')) return 'bilirubin_indirect';
  if (text.includes('bilirubin') && text.includes('direct')) return 'bilirubin_direct';
  if (text.includes('bilirubin') && text.includes('total')) return 'bilirubin_total';
  if (text.includes('ratio') && text.includes('globulin') && text.includes('alb')) return 'ag_ratio';
  if (text === 'globulin' || (text.startsWith('globulin') && !text.includes('albumin'))) {
    return 'globulin';
  }
  if (text.includes('total') && text.includes('protein')) return 'total_protein';
  if (text.includes('albumin') && !text.includes('globulin') && !text.includes('ratio')) {
    return 'albumin';
  }
  return null;
}

export function isCalculatedParameter(parameterOrName) {
  if (parameterOrName && typeof parameterOrName === 'object') {
    if (String(parameterOrName.formula || '').trim()) return true;
    return CALCULATED_ROLES.has(parameterFormulaRole(parameterOrName.parameter_name));
  }
  return CALCULATED_ROLES.has(parameterFormulaRole(parameterOrName));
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

function normalizeName(name) {
  return String(name || '').toLowerCase().replace(/[^a-z0-9]+/g, '');
}

function substituteFormula(formula, parameters, values) {
  let expression = String(formula || '');
  const refs = [...parameters].sort(
    (left, right) => normalizeName(right.parameter_name).length - normalizeName(left.parameter_name).length,
  );
  try {
    refs.forEach((parameter) => {
      const parts = String(parameter.parameter_name || '').trim().split(/[\s\-_]+/).filter(Boolean);
      if (!parts.length) return;
      const pattern = new RegExp(
        `(?<![A-Za-z0-9])${parts.map((part) => part.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('[\\s\\-_]*')}(?![A-Za-z0-9])`,
        'ig',
      );
      const number = parseNumber(values[idOf(parameter)]);
      expression = expression.replace(pattern, () => {
        if (number == null) throw new Error('missing');
        return `(${number})`;
      });
    });
  } catch {
    return null;
  }
  return expression;
}

function evaluateExpression(expression) {
  const tokens = String(expression || '').match(/\d+(?:\.\d+)?|[()+\-*/]/g) || [];
  if (tokens.join('') !== String(expression || '').replace(/\s+/g, '') || !tokens.length) return null;
  let index = 0;
  const peek = () => tokens[index];
  const take = () => tokens[index++];
  function parseExpression() {
    let value = parseTerm();
    while (peek() === '+' || peek() === '-') {
      const op = take();
      const right = parseTerm();
      value = op === '+' ? value + right : value - right;
    }
    return value;
  }
  function parseTerm() {
    let value = parseFactor();
    while (peek() === '*' || peek() === '/') {
      const op = take();
      const right = parseFactor();
      if (op === '/' && right === 0) throw new Error('zero');
      value = op === '*' ? value * right : value / right;
    }
    return value;
  }
  function parseFactor() {
    if (peek() === '-') {
      take();
      return -parseFactor();
    }
    if (peek() === '(') {
      take();
      const value = parseExpression();
      if (take() !== ')') throw new Error('paren');
      return value;
    }
    const token = peek();
    if (!/^\d+(?:\.\d+)?$/.test(token || '')) throw new Error('token');
    return Number(take());
  }
  try {
    const result = parseExpression();
    return index === tokens.length ? result : null;
  } catch {
    return null;
  }
}

function applyAssignedFormulas(group, next) {
  const formulaRows = group.filter((parameter) => String(parameter.formula || '').trim());
  formulaRows.forEach(() => {
    formulaRows.forEach((parameter) => {
      const expression = substituteFormula(parameter.formula, group, next);
      if (expression == null) {
        next[idOf(parameter)] = '';
        return;
      }
      const result = evaluateExpression(expression);
      if (result == null) return;
      next[idOf(parameter)] = formatResult(result);
    });
  });
}

/**
 * Kidney Profile:
 *   BUN = Urea / 2.14
 *   BUN/Creatinine ratio = (Urea / 2.14) / CREATININE
 * Liver function tests:
 *   BILIRUBIN (INDIRECT) = BILIRUBIN TOTAL − BILIRUBIN DIRECT
 *   GLOBULIN = TOTAL PROTEIN − ALBUMIN
 *   ALB/GLOBULIN RATIO = ALBUMIN / GLOBULIN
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
    const reading = (role) => (roles[role] ? parseNumber(next[idOf(roles[role])]) : null);

    if (roles.bun || roles.bun_creatinine_ratio) {
      const urea = reading('urea');
      const creatinine = reading('creatinine');
      const bun = urea == null ? null : urea / UREA_TO_BUN;
      if (roles.bun) {
        next[idOf(roles.bun)] = bun == null ? '' : formatResult(bun);
      }
      if (roles.bun_creatinine_ratio) {
        next[idOf(roles.bun_creatinine_ratio)] = (
          bun == null || creatinine == null || creatinine === 0
        ) ? '' : formatResult(bun / creatinine);
      }
    }

    if (roles.bilirubin_indirect) {
      const totalBili = reading('bilirubin_total');
      const directBili = reading('bilirubin_direct');
      next[idOf(roles.bilirubin_indirect)] = (
        totalBili == null || directBili == null
      ) ? '' : formatResult(totalBili - directBili);
    }

    if (roles.globulin || roles.ag_ratio) {
      const totalProtein = reading('total_protein');
      const albumin = reading('albumin');
      const globulin = (
        totalProtein == null || albumin == null
      ) ? null : totalProtein - albumin;
      if (roles.globulin) {
        next[idOf(roles.globulin)] = globulin == null ? '' : formatResult(globulin);
      }
      if (roles.ag_ratio) {
        next[idOf(roles.ag_ratio)] = (
          albumin == null || globulin == null || globulin === 0
        ) ? '' : formatResult(albumin / globulin);
      }
    }

    applyAssignedFormulas(group, next);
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
    if (!isCalculatedParameter(parameter)) return parameter;
    return { ...parameter, sample_value: calculated[idOf(parameter)] || '' };
  });
}
