"""Import test report details (parameters + notes) matched by test name."""

from __future__ import annotations

import json
import re
from pathlib import Path

from django.db import transaction
from django.db.models import Q

from .models import Test, TestParameter

DEFAULT_JSON = (
    Path(__file__).resolve().parent / 'data' / 'report_formats' / 'sample_reports_batch_import.json'
)


_PLACEHOLDER_VALUES = {
    '.',
    '-',
    '- - -',
    '. - .',
    '–',
    '—',
    'N/A',
    'NA',
    '..',
    '. .',
}


def _norm(name: str) -> str:
    text = (name or '').lower()
    text = text.replace('&', ' and ')
    text = re.sub(r'[^a-z0-9]+', ' ', text)
    return re.sub(r'\s+', ' ', text).strip()


def _clean_field(value: str | None, max_len: int) -> str:
    text = (value or '').strip()
    if not text or text in _PLACEHOLDER_VALUES or re.fullmatch(r'[.\-\s–—]+', text):
        return ''
    return text[:max_len]


def _is_usable_parameter_name(name: str) -> bool:
    text = (name or '').strip()
    if len(text) < 2:
        return False
    # Parsed result fragments / range crumbs that are not real parameters.
    if re.fullmatch(r'[<>]=?\s*\d+(\.\d+)?', text):
        return False
    if re.fullmatch(r'\d+(\.\d+)?', text):
        return False
    if text.upper() in {
        'RESULT',
        'UNITS',
        'UNIT',
        'METHOD',
        'RANGE',
        'TEST DESCRIPTION',
        'BIOLOGICAL REFERENCE RANGE',
    }:
        return False
    return True


def _alias_token_match(alias_norm: str, name_norm: str) -> bool:
    """True when alias and catalog name refer to the same assay (token-safe)."""
    if not alias_norm or not name_norm:
        return False
    if alias_norm == name_norm:
        return True
    ta = {t for t in alias_norm.split() if t}
    tb = {t for t in name_norm.split() if t}
    if not ta or not tb:
        return False
    # One name's tokens fully contained in the other (ANTI CCP ⊂ full Anti-CCP title)
    if ta <= tb or tb <= ta:
        return True
    shared = {t for t in (ta & tb) if len(t) >= 4}
    if len(shared) >= 2:
        return True
    return False


def find_all_tests_by_names(names: list[str], catalog: list[Test] | None = None) -> list[Test]:
    """Return catalog tests matching aliases.

    Short codes (ALP, CRP, AEC…) only match exact name/short_name/code.
    Longer aliases may also match by token containment either way.
    """
    cleaned = [n.strip() for n in names if (n or '').strip()]
    cleaned = [n for n in cleaned if not re.search(r'\b(jhon|john)\s+doe\b', n, re.I)]
    if not cleaned:
        return []

    if catalog is None:
        catalog = list(Test.objects.all().only('id', 'name', 'short_name', 'test_code'))

    norms = {_norm(n) for n in cleaned if _norm(n)}
    short_norms = {n for n in norms if len(n) < 8}
    long_norms = {n for n in norms if len(n) >= 8}
    hits: dict[int, Test] = {}

    lower_exact = {(t.name or '').strip().lower(): t for t in catalog if (t.name or '').strip()}
    for name in cleaned:
        hit = lower_exact.get(name.lower())
        if hit:
            hits[hit.id] = hit

    for test in catalog:
        candidates = {_norm(test.name), _norm(test.short_name), _norm(test.test_code)}
        candidates.discard('')
        name_norm = _norm(test.name)
        # Exact normalized equality against name / short_name / code
        if candidates & norms:
            hits[test.id] = test
            continue
        matched = False
        for n in long_norms:
            if _alias_token_match(n, name_norm) or any(_alias_token_match(n, c) for c in candidates):
                hits[test.id] = test
                matched = True
                break
        if matched:
            continue
        # Short codes: exact candidate / name equality only
        for n in short_norms:
            if n and (name_norm == n or n in candidates):
                hits[test.id] = test
                break
    return list(hits.values())


def find_test_by_names(names: list[str], catalog: list[Test] | None = None) -> Test | None:
    hits = find_all_tests_by_names(names, catalog=catalog)
    if not hits:
        return None
    # Prefer the longest/most specific catalog name when multiple match.
    hits.sort(key=lambda t: len((t.name or '').strip()), reverse=True)
    return hits[0]


def load_report_detail_rows(path: Path | None = None) -> list[dict]:
    source = path or DEFAULT_JSON
    data = json.loads(source.read_text(encoding='utf-8'))
    if not isinstance(data, list):
        raise ValueError('Report detail JSON must be a list of tests.')
    return data


def import_report_details(
    rows: list[dict],
    *,
    create_missing: bool = True,
    dry_run: bool = False,
) -> dict:
    created_tests = 0
    updated_tests = 0
    created_params = 0
    updated_params = 0
    unmatched = []
    imported = []

    # One catalog load — avoids N remote full-table scans on Railway.
    catalog = list(
        Test.objects.only(
            'id',
            'name',
            'short_name',
            'test_code',
            'sample_type',
            'report_note',
            'report_comments',
            'clinical_significance',
            'report_extra_sections',
        )
    )
    params_by_test: dict[int, dict[str, TestParameter]] = {}
    for param in TestParameter.objects.only(
        'id',
        'test_id',
        'parameter_name',
        'unit',
        'method',
        'reference_range_male',
        'reference_range_female',
        'reference_range_child',
        'sample_value',
        'sort_order',
        'is_active',
    ):
        params_by_test.setdefault(param.test_id, {})[param.parameter_name] = param

    for row_index, row in enumerate(rows, start=1):
        test_name = (row.get('test_name') or '').strip()
        match_names = list(row.get('match_names') or [])
        if test_name and test_name not in match_names:
            match_names.insert(0, test_name)

        targets = find_all_tests_by_names(match_names, catalog=catalog)
        created_this = False
        if not targets:
            if not create_missing or not test_name:
                unmatched.append(test_name or '(missing test_name)')
                continue
            if dry_run:
                created_tests += 1
                imported.append({'test_name': test_name, 'action': 'create_test', 'parameters': len(row.get('parameters') or [])})
                continue
            test = Test.objects.create(
                name=test_name,
                price=0,
                mrp=0,
                sample_type=(row.get('sample_type') or '').strip(),
            )
            catalog.append(test)
            params_by_test[test.id] = {}
            targets = [test]
            created_this = True
            created_tests += 1

        sample_type = (row.get('sample_type') or '').strip()
        report_note = (row.get('report_note') or '').strip()
        report_comments = (row.get('report_comments') or '').strip()
        clinical_significance = (row.get('clinical_significance') or '').strip()
        extra = row.get('report_extra_sections') or {}
        if not isinstance(extra, dict):
            extra = {}

        # Collapse duplicate parameter names within one report row (last wins).
        deduped: dict[str, tuple[int, dict]] = {}
        for index, param in enumerate(row.get('parameters') or [], start=1):
            pname = (param.get('parameter_name') or '').strip()[:200]
            if not pname or not _is_usable_parameter_name(pname):
                continue
            deduped[pname] = (index, param)

        if dry_run:
            if not created_this:
                updated_tests += len(targets)
            for test in targets:
                imported.append({
                    'test_name': test.name,
                    'action': 'update_test',
                    'parameters': len(deduped),
                })
        else:
            for target_index, test in enumerate(targets):
                with transaction.atomic():
                    dirty = []
                    if sample_type and sample_type != (test.sample_type or ''):
                        test.sample_type = sample_type
                        dirty.append('sample_type')
                    if report_note and report_note != (test.report_note or ''):
                        test.report_note = report_note
                        dirty.append('report_note')
                    if report_comments and report_comments != (test.report_comments or ''):
                        test.report_comments = report_comments
                        dirty.append('report_comments')
                    if clinical_significance and clinical_significance != (test.clinical_significance or ''):
                        test.clinical_significance = clinical_significance
                        dirty.append('clinical_significance')
                    if extra and extra != (test.report_extra_sections or {}):
                        test.report_extra_sections = extra
                        dirty.append('report_extra_sections')
                    if dirty:
                        test.save(update_fields=[*dirty])
                        if not (created_this and target_index == 0):
                            updated_tests += 1

                    param_count = 0
                    keep_names = set()
                    existing_map = params_by_test.setdefault(test.id, {})

                    to_bulk_update: list[TestParameter] = []
                    to_create: list[TestParameter] = []
                    seen_update_ids: set[int] = set()
                    for pname, (index, param) in deduped.items():
                        keep_names.add(pname)
                        incoming = {
                            'unit': _clean_field(param.get('unit'), 50),
                            'method': _clean_field(param.get('method'), 100),
                            'reference_range_male': _clean_field(param.get('reference_range_male'), 100),
                            'reference_range_female': _clean_field(param.get('reference_range_female'), 100),
                            'reference_range_child': _clean_field(param.get('reference_range_child'), 100),
                            'sample_value': _clean_field(param.get('sample_value'), 50),
                            'sort_order': int(param.get('sort_order') or index),
                            'is_active': True,
                        }
                        existing = existing_map.get(pname)
                        # Also reuse a single empty stub param (common for short-name catalog rows).
                        if not existing:
                            stubs = [
                                p for p in existing_map.values()
                                if p.is_active and not _param_is_real(p)
                            ]
                            if len(stubs) == 1 and len(deduped) == 1:
                                existing = stubs[0]
                                # Rename stub only when target name is free.
                                if pname not in existing_map:
                                    existing.parameter_name = pname
                                    existing_map[pname] = existing
                        if existing:
                            for key in (
                                'unit',
                                'method',
                                'reference_range_male',
                                'reference_range_female',
                                'reference_range_child',
                                'sample_value',
                            ):
                                new_val = incoming[key]
                                old_val = (getattr(existing, key) or '').strip()
                                setattr(existing, key, new_val if new_val else old_val)
                            existing.sort_order = incoming['sort_order']
                            existing.is_active = True
                            if existing.id not in seen_update_ids:
                                to_bulk_update.append(existing)
                                seen_update_ids.add(existing.id)
                                updated_params += 1
                        else:
                            obj = TestParameter(test=test, parameter_name=pname, **incoming)
                            to_create.append(obj)
                            created_params += 1
                        param_count += 1

                    if to_create:
                        TestParameter.objects.bulk_create(
                            to_create,
                            batch_size=100,
                            ignore_conflicts=True,
                        )
                        created_names = [obj.parameter_name for obj in to_create]
                        for obj in TestParameter.objects.filter(test=test, parameter_name__in=created_names):
                            existing_map[obj.parameter_name] = obj
                    if to_bulk_update:
                        TestParameter.objects.bulk_update(
                            to_bulk_update,
                            [
                                'unit',
                                'method',
                                'reference_range_male',
                                'reference_range_female',
                                'reference_range_child',
                                'sample_value',
                                'sort_order',
                                'is_active',
                                'parameter_name',
                            ],
                            batch_size=100,
                        )

                    # Deactivate empty stubs once real params exist; keep other real params.
                    if keep_names:
                        obsolete_ids = [
                            p.id for name, p in existing_map.items()
                            if name not in keep_names and p.is_active and not _param_is_real(p)
                        ]
                        if obsolete_ids:
                            TestParameter.objects.filter(id__in=obsolete_ids).update(is_active=False)
                            for name, p in list(existing_map.items()):
                                if name not in keep_names and not _param_is_real(p):
                                    p.is_active = False

                    imported.append({
                        'test_id': test.id,
                        'test_name': test.name,
                        'action': 'created' if created_this and target_index == 0 else 'updated',
                        'parameters': param_count,
                    })

            if row_index % 25 == 0 or row_index == len(rows):
                print(
                    f'import progress {row_index}/{len(rows)} '
                    f'created_params={created_params} updated_params={updated_params}',
                    flush=True,
                )

    propagated = {'copied_tests': 0, 'copied_parameters': 0, 'deactivated_stubs': 0}
    if not dry_run:
        propagated = propagate_duplicate_report_details()

    return {
        'dry_run': dry_run,
        'created_tests': created_tests,
        'updated_tests': updated_tests,
        'created_parameters': created_params,
        'updated_parameters': updated_params,
        'unmatched': unmatched,
        'imported': imported,
        'total_rows': len(rows),
        'propagated': propagated,
    }


def _param_is_real(param: TestParameter) -> bool:
    return bool(
        (param.unit or '').strip()
        or (param.method or '').strip()
        or (param.reference_range_male or '').strip()
        or (param.reference_range_female or '').strip()
        or (param.reference_range_child or '').strip()
    )


def propagate_duplicate_report_details() -> dict:
    """Copy letterhead details onto same-name catalog duplicates and drop empty stub rows."""
    tests = list(Test.objects.all())
    params_by_test: dict[int, list[TestParameter]] = {}
    for param in TestParameter.objects.filter(is_active=True):
        params_by_test.setdefault(param.test_id, []).append(param)

    grouped: dict[str, list[Test]] = {}
    for test in tests:
        grouped.setdefault(_norm(test.name), []).append(test)

    copied_tests = 0
    copied_params = 0
    deactivated = 0
    stub_ids: list[int] = []

    for group in grouped.values():
        decorated = []
        for test in group:
            active = params_by_test.get(test.id, [])
            real = [param for param in active if _param_is_real(param)]
            decorated.append((len(real), test, real, active))
        donor_real_count, donor, donor_real, _donor_active = max(decorated, key=lambda item: item[0])
        if not donor_real_count:
            continue

        for real_count, test, _real, active in decorated:
            if test.id == donor.id or real_count:
                continue
            dirty = []
            for field in (
                'sample_type',
                'report_note',
                'report_comments',
                'clinical_significance',
            ):
                incoming = (getattr(donor, field) or '').strip()
                if incoming and not (getattr(test, field) or '').strip():
                    setattr(test, field, getattr(donor, field))
                    dirty.append(field)
            extra = donor.report_extra_sections or {}
            if extra and not (test.report_extra_sections or {}):
                test.report_extra_sections = extra
                dirty.append('report_extra_sections')
            if dirty:
                test.save(update_fields=dirty)
                copied_tests += 1
            for param in donor_real:
                saved, _created = TestParameter.objects.update_or_create(
                    test=test,
                    parameter_name=param.parameter_name,
                    defaults={
                        'unit': param.unit,
                        'method': param.method,
                        'reference_range_male': param.reference_range_male,
                        'reference_range_female': param.reference_range_female,
                        'reference_range_child': param.reference_range_child,
                        'sample_value': param.sample_value,
                        'sort_order': param.sort_order,
                        'is_active': True,
                    },
                )
                params_by_test.setdefault(test.id, []).append(saved)
                copied_params += 1

        for test in group:
            active = params_by_test.get(test.id, [])
            if not any(_param_is_real(param) for param in active):
                continue
            stub_ids.extend(param.id for param in active if not _param_is_real(param))

    if stub_ids:
        deactivated = TestParameter.objects.filter(id__in=stub_ids, is_active=True).update(is_active=False)

    return {
        'copied_tests': copied_tests,
        'copied_parameters': copied_params,
        'deactivated_stubs': deactivated,
    }


def import_from_json_file(path: Path | None = None, *, create_missing: bool = True, dry_run: bool = False) -> dict:
    rows = load_report_detail_rows(path)
    return import_report_details(rows, create_missing=create_missing, dry_run=dry_run)
