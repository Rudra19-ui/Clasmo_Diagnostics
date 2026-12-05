"""Derived result formulas for calculated report parameters."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

UREA_TO_BUN = Decimal('2.14')


def parameter_formula_role(name: str = '') -> str | None:
    text = re.sub(r'\s+', ' ', (name or '').strip().lower())
    if not text:
        return None
    if 'bun' in text and 'creatinine' in text and 'ratio' in text:
        return 'bun_creatinine_ratio'
    if text == 'bun' or text.startswith('bun ') or 'blood urea nitrogen' in text:
        return 'bun'
    if text == 'urea' or text.startswith('urea '):
        return 'urea'
    if 'creatinine' in text and 'ratio' not in text and 'bun' not in text:
        return 'creatinine'
    return None


def _number(value) -> Decimal | None:
    text = str(value or '').strip().replace(',', '')
    if not text:
        return None
    try:
        return Decimal(text)
    except (InvalidOperation, ValueError):
        return None


def _format_result(value: Decimal) -> str:
    return format(value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP), 'f')


def calculated_value_updates(parameters, values_by_id: dict) -> dict[int, str]:
    """Return parameter id → calculated result (blank string clears a stale value)."""
    grouped: dict[int, list] = {}
    for parameter in parameters:
        grouped.setdefault(parameter.test_id, []).append(parameter)

    updates: dict[int, str] = {}
    for group in grouped.values():
        roles = {}
        for parameter in group:
            role = parameter_formula_role(parameter.parameter_name)
            if role and role not in roles:
                roles[role] = parameter
        if 'bun' not in roles and 'bun_creatinine_ratio' not in roles:
            continue

        urea = _number(values_by_id.get(roles['urea'].id)) if 'urea' in roles else None
        creatinine = _number(values_by_id.get(roles['creatinine'].id)) if 'creatinine' in roles else None
        bun_value = (urea / UREA_TO_BUN) if urea is not None else None

        if 'bun' in roles:
            updates[roles['bun'].id] = _format_result(bun_value) if bun_value is not None else ''
        if 'bun_creatinine_ratio' in roles:
            if bun_value is not None and creatinine not in (None, Decimal('0')):
                updates[roles['bun_creatinine_ratio'].id] = _format_result(bun_value / creatinine)
            else:
                updates[roles['bun_creatinine_ratio'].id] = ''
    return updates
