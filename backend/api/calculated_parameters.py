"""Derived result formulas for calculated report parameters."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

UREA_TO_BUN = Decimal('2.14')


def parameter_formula_role(name: str = '') -> str | None:
    text = re.sub(r'[\s\-_]+', ' ', (name or '').strip().lower())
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
    if 'bilirubin' in text and 'indirect' in text:
        return 'bilirubin_indirect'
    if 'bilirubin' in text and 'direct' in text:
        return 'bilirubin_direct'
    if 'bilirubin' in text and 'total' in text:
        return 'bilirubin_total'
    if 'ratio' in text and 'globulin' in text and 'alb' in text:
        return 'ag_ratio'
    if text == 'globulin' or (text.startswith('globulin') and 'albumin' not in text):
        return 'globulin'
    if 'total' in text and 'protein' in text:
        return 'total_protein'
    if 'albumin' in text and 'globulin' not in text and 'ratio' not in text:
        return 'albumin'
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


def _normalize_name(name: str) -> str:
    return re.sub(r'[^a-z0-9]+', '', (name or '').lower())


def _substitute_formula(formula: str, parameters, values_by_id: dict) -> str | None:
    expression = formula or ''
    refs = sorted(parameters, key=lambda item: len(_normalize_name(item.parameter_name)), reverse=True)
    for parameter in refs:
        parts = [re.escape(part) for part in re.split(r'[\s\-_]+', parameter.parameter_name or '') if part]
        if not parts:
            continue
        pattern = re.compile(r'(?<![A-Za-z0-9])' + r'[\s\-_]*'.join(parts) + r'(?![A-Za-z0-9])', re.I)
        number = _number(values_by_id.get(parameter.id))
        replacement = None if number is None else f'({number})'

        def replacer(_match, replacement=replacement):
            if replacement is None:
                raise ValueError('missing input')
            return replacement

        try:
            expression = pattern.sub(replacer, expression)
        except ValueError:
            return None
    return expression


def _evaluate_expression(expression: str) -> Decimal | None:
    tokens = re.findall(r'\d+(?:\.\d+)?|[()+\-*/]', expression or '')
    compact = re.sub(r'\s+', '', expression or '')
    if ''.join(tokens) != compact or not tokens:
        return None
    index = 0

    def peek():
        return tokens[index] if index < len(tokens) else None

    def take():
        nonlocal index
        token = tokens[index]
        index += 1
        return token

    def parse_expression():
        value = parse_term()
        while peek() in {'+', '-'}:
            op = take()
            right = parse_term()
            value = value + right if op == '+' else value - right
        return value

    def parse_term():
        value = parse_factor()
        while peek() in {'*', '/'}:
            op = take()
            right = parse_factor()
            if op == '/' and right == 0:
                raise ZeroDivisionError
            value = value * right if op == '*' else value / right
        return value

    def parse_factor():
        token = peek()
        if token == '-':
            take()
            return -parse_factor()
        if token == '(':
            take()
            value = parse_expression()
            if take() != ')':
                raise ValueError('paren')
            return value
        if token is None or not re.fullmatch(r'\d+(?:\.\d+)?', token):
            raise ValueError('token')
        return Decimal(take())

    try:
        result = parse_expression()
        if index != len(tokens):
            return None
        return result
    except (ValueError, ZeroDivisionError, InvalidOperation):
        return None


def _apply_assigned_formulas(group, values_by_id: dict, updates: dict[int, str]) -> None:
    formula_rows = [parameter for parameter in group if (getattr(parameter, 'formula', '') or '').strip()]
    if not formula_rows:
        return
    working = dict(values_by_id)
    for _pass in range(len(formula_rows)):
        for parameter in formula_rows:
            expression = _substitute_formula(parameter.formula, group, working)
            if expression is None:
                updates[parameter.id] = ''
                working[parameter.id] = ''
                continue
            result = _evaluate_expression(expression)
            if result is None:
                continue
            formatted = _format_result(result)
            updates[parameter.id] = formatted
            working[parameter.id] = formatted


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
        def reading(role: str) -> Decimal | None:
            parameter = roles.get(role)
            if parameter is None:
                return None
            return _number(values_by_id.get(parameter.id))

        if 'bun' in roles or 'bun_creatinine_ratio' in roles:
            urea = reading('urea')
            creatinine = reading('creatinine')
            bun_value = (urea / UREA_TO_BUN) if urea is not None else None
            if 'bun' in roles:
                updates[roles['bun'].id] = _format_result(bun_value) if bun_value is not None else ''
            if 'bun_creatinine_ratio' in roles:
                if bun_value is not None and creatinine not in (None, Decimal('0')):
                    updates[roles['bun_creatinine_ratio'].id] = _format_result(bun_value / creatinine)
                else:
                    updates[roles['bun_creatinine_ratio'].id] = ''

        if 'bilirubin_indirect' in roles:
            total_bili = reading('bilirubin_total')
            direct_bili = reading('bilirubin_direct')
            if total_bili is not None and direct_bili is not None:
                updates[roles['bilirubin_indirect'].id] = _format_result(total_bili - direct_bili)
            else:
                updates[roles['bilirubin_indirect'].id] = ''

        globulin_value = None
        if 'globulin' in roles or 'ag_ratio' in roles:
            total_protein = reading('total_protein')
            albumin = reading('albumin')
            if total_protein is not None and albumin is not None:
                globulin_value = total_protein - albumin
            if 'globulin' in roles:
                updates[roles['globulin'].id] = (
                    _format_result(globulin_value) if globulin_value is not None else ''
                )
            if 'ag_ratio' in roles:
                if albumin is not None and globulin_value not in (None, Decimal('0')):
                    updates[roles['ag_ratio'].id] = _format_result(albumin / globulin_value)
                else:
                    updates[roles['ag_ratio'].id] = ''
        _apply_assigned_formulas(group, values_by_id, updates)
    return updates
