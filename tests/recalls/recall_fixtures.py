"""Build small CSV data dirs for import tests from real snapshot rows.

Derived columns of modified rows are recomputed with the repo's normalization (R1),
the same functions the importer checks against.
"""
import csv
import json
from io import StringIO
from pathlib import Path

import pandas as pd
from django.core.management import call_command

from src.utils.data_utils import batch_key, iso_date, name_key

REPO_ROOT = Path(__file__).resolve().parents[2]
PROCESSED = REPO_ROOT / 'data' / 'processed'
FILES = {'clean': 'recall_batch_clean.csv', 'review': 'recall_batch_review.csv',
         'supplement': 'recall_supplement.csv'}


def read_real(group: str) -> list[dict]:
    frame = pd.read_csv(PROCESSED / FILES[group], dtype=str, keep_default_na=False, encoding='utf-8-sig')
    return frame.to_dict('records')


def header() -> list[str]:
    with open(PROCESSED / FILES['clean'], encoding='utf-8-sig', newline='') as f:
        return next(csv.reader(f))


def with_derived(row: dict, **changes) -> dict:
    """Copy a row, apply changes, recompute the derived columns the importer validates."""
    out = dict(row, **changes)
    out['product_key'] = name_key(out['product_name'])
    out['batch_key'] = batch_key(out['batch_number'])
    out['batch_candidate_key'] = out['batch_key'].upper()
    out['manufacturer_key'] = name_key(out['manufacturer'])
    out['package_key'] = name_key(out['package_size'])
    for col in ('manufacture_date', 'expiry_date', 'notice_date'):
        out[f'{col}_norm'] = iso_date(out[col])
    out['leading_zero'] = str(out['batch_key'].startswith('0'))
    out['batch_length'] = str(len(out['batch_key']))
    return out


def write_dir(path: Path, clean=(), review=(), supplement=(), columns=None) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    cols = columns or header()
    for group, rows in (('clean', clean), ('review', review), ('supplement', supplement)):
        with open(path / FILES[group], 'w', encoding='utf-8-sig', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=cols, extrasaction='ignore')
            writer.writeheader()
            writer.writerows(rows)
    return path


def run_import(*args) -> dict:
    """Run `import_recalls ... --json` and return the parsed result."""
    out = StringIO()
    call_command('import_recalls', *args, '--json', stdout=out)
    return json.loads(out.getvalue())
