"""Replace the test catalog with the Clasmo portfolio PDF (names + sample types)."""
from decimal import Decimal
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Count

from api.models import RateMaster, Test, TestCategory
from api.por_catalog_parser import (
    load_por_catalog_json,
    parse_portfolio_sample_pdf,
    write_por_catalog_json,
)
from api.sample_type_utils import canonical_sample_type_label, split_sample_types

DEFAULT_JSON = Path(__file__).resolve().parents[2] / 'data' / 'por_catalog.json'
DEFAULT_CATEGORY = 'POR Catalog'


def _sample_key(sample_type: str) -> str:
    parts = split_sample_types(sample_type)
    return ', '.join(canonical_sample_type_label(part) for part in parts).casefold()


def _row_key(name: str, sample_type: str) -> tuple[str, str]:
    return (' '.join((name or '').split()).casefold(), _sample_key(sample_type))


class Command(BaseCommand):
    help = 'Delete/deactivate the old test catalog and load tests from the portfolio PDF.'

    def add_arguments(self, parser):
        parser.add_argument('pdf', help='Path to the test portfolio PDF (SL, name, sample type).')
        parser.add_argument('--json', dest='json_path', default=str(DEFAULT_JSON))

    def handle(self, *args, **options):
        pdf_path = Path(options['pdf'])
        json_path = Path(options['json_path'])
        if not pdf_path.is_file():
            raise CommandError(f'PDF not found: {pdf_path}')

        parsed = parse_portfolio_sample_pdf(pdf_path)
        if not parsed:
            raise CommandError('No tests parsed from the PDF.')

        old_prices = {}
        if json_path.is_file():
            for row in load_por_catalog_json(json_path):
                name = ' '.join((row.get('name') or '').split()).casefold()
                if name and name not in old_prices:
                    old_prices[name] = (
                        Decimal(str(row.get('mrp') or 0)),
                        Decimal(str(row.get('price') or 0)),
                    )

        catalog_rows = []
        for index, row in enumerate(parsed, start=1):
            mrp, price = old_prices.get(row['name'].casefold(), (Decimal('0'), Decimal('0')))
            catalog_rows.append({
                'sl': index,
                'name': row['name'],
                'mrp': float(mrp),
                'price': float(price),
                'sample_type': row['sample_type'],
            })

        category, _ = TestCategory.objects.get_or_create(name=DEFAULT_CATEGORY)
        RateMaster.objects.get_or_create(name='POR')

        existing = list(Test.objects.all())
        buckets: dict[tuple[str, str], list[Test]] = {}
        for test in existing:
            buckets.setdefault(_row_key(test.name, test.sample_type), []).append(test)

        used_ids: set[int] = set()
        created = 0
        updated = 0

        with transaction.atomic():
            for index, row in enumerate(catalog_rows, start=1):
                key = _row_key(row['name'], row['sample_type'])
                matches = [test for test in buckets.get(key, []) if test.id not in used_ids]
                test_code = f'POR-{index:04d}'
                name = row['name'][:200]
                sample_type = row['sample_type'][:150]
                mrp = Decimal(str(row['mrp']))
                price = Decimal(str(row['price']))

                if matches:
                    matches.sort(key=lambda item: item.id)
                    keeper = matches[0]
                    keeper.name = name
                    keeper.short_name = name[:50]
                    keeper.test_code = test_code
                    keeper.sample_type = sample_type
                    keeper.category = category
                    keeper.is_active = True
                    if not keeper.mrp:
                        keeper.mrp = mrp
                    if not keeper.price:
                        keeper.price = price
                    keeper.save()
                    used_ids.add(keeper.id)
                    updated += 1
                    if updated % 200 == 0:
                        self.stdout.write(f'Updated {updated}...')
                        self.stdout.flush()
                    for extra in matches[1:]:
                        extra.is_active = False
                        extra.save(update_fields=['is_active'])
                        used_ids.add(extra.id)
                    continue

                created_test = Test.objects.create(
                    name=name,
                    short_name=name[:50],
                    test_code=test_code,
                    mrp=mrp,
                    price=price,
                    sample_type=sample_type,
                    category=category,
                    is_active=True,
                )
                used_ids.add(created_test.id)
                created += 1

            stale = Test.objects.exclude(id__in=used_ids)
            referenced = stale.annotate(
                booking_count=Count('registrationtest'),
                parameter_count=Count('parameters'),
                rate_count=Count('franchise_rates'),
            )
            deletable_ids = [
                row.id for row in referenced
                if row.booking_count == 0 and row.parameter_count == 0 and row.rate_count == 0
            ]
            deleted = 0
            if deletable_ids:
                deleted, _ = Test.objects.filter(id__in=deletable_ids).delete()
            hidden = Test.objects.exclude(id__in=used_ids).update(is_active=False)

        write_por_catalog_json(catalog_rows, json_path)
        active = Test.objects.filter(is_active=True).count()
        self.stdout.write(self.style.SUCCESS(
            f'Portfolio loaded: {len(catalog_rows)} unique tests '
            f'(created {created}, updated {updated}). '
            f'Deleted {deleted} unused old tests, hid {hidden} that are still on bookings. '
            f'Active tests now: {active}.'
        ))
