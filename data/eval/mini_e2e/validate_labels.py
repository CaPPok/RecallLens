"""Validate Mini E2E inputs; does not verify ground truth semantics or OCR accuracy."""
from pathlib import Path
from collections import Counter
from datetime import date
from hashlib import sha256
from urllib.parse import urlparse
import csv
import pandas as pd
from PIL import Image

BASE = Path(__file__).resolve().parent
COLUMNS = ('image_filename', 'product_name', 'batch_number', 'manufacture_date',
           'expiry_date', 'quality', 'print_type', 'source_url', 'notes')
QUALITY = ('clear', 'blur', 'tilt')
PRINT_TYPE = ('printed', 'inkjet', 'embossed')


def main():
    errors = []
    try:
        with (BASE / 'labels_template.csv').open(encoding='utf-8-sig', newline='') as f:
            header = next(csv.reader(f))
        if tuple(header) != COLUMNS:
            raise ValueError('Template header does not match required schema')
        with (BASE / 'labels.csv').open(encoding='utf-8-sig', newline='') as f:
            reader = csv.reader(f)
            if tuple(next(reader)) != COLUMNS:
                raise ValueError('labels.csv header does not match template')
            for line, row in enumerate(reader, 2):
                if len(row) != len(COLUMNS):
                    raise ValueError(f'CSV line {line}: incorrect number of columns')
        df = pd.read_csv(BASE / 'labels.csv', dtype=str, keep_default_na=False, encoding='utf-8-sig')
    except (OSError, ValueError, StopIteration, csv.Error) as exc:
        print(f'VALIDATION: FAIL: {exc}')
        return 1
    n = len(df)
    if not 20 <= n <= 30:
        errors.append(f'Expected 20–30 rows, found {n}')
    qcounts, pcounts = Counter(), Counter()
    names, hashes = set(), set()
    valid_images = difficult_lot = difficult_quality = 0
    for i, r in df.iterrows():
        name = r.image_filename
        prefix = f'Row {i+2} ({name}): '
        q, t = r.quality, r.print_type
        qcounts[q] += 1
        pcounts[t] += 1
        if q not in QUALITY:
            errors.append(prefix+'invalid quality')
        if t not in PRINT_TYPE:
            errors.append(prefix+'invalid print_type')
        if not name or Path(name).name != name or '/' in name or '\\' in name:
            errors.append(prefix+'expected a simple image filename')
            continue
        if name.casefold() in names:
            errors.append(prefix+'duplicate filename')
            continue
        names.add(name.casefold())
        path = BASE / 'images' / name
        try:
            if not path.resolve().is_relative_to((BASE/'images').resolve()):
                raise ValueError('image outside images directory')
            digest = sha256(path.read_bytes()).hexdigest()
            if digest in hashes:
                raise ValueError('duplicate image bytes')
            with Image.open(path) as img:
                img.verify()
            with Image.open(path) as img:
                img.load()
            hashes.add(digest)
            valid_images += 1
        except (OSError, ValueError, Image.DecompressionBombError) as exc:
            errors.append(prefix+f'image invalid: {exc}')
            continue
        for field in ('manufacture_date','expiry_date'):
            v = r[field]
            if v:
                try:
                    if date.fromisoformat(v).isoformat() != v:
                        raise ValueError('not YYYY-MM-DD')
                except ValueError:
                    errors.append(prefix+f'{field} must be YYYY-MM-DD or blank')
        if r.batch_number != r.batch_number.strip():
            errors.append(prefix+'batch_number has leading/trailing whitespace')
        url = urlparse(r.source_url)
        if url.scheme not in ('https','http') or not url.netloc:
            errors.append(prefix+'missing/invalid source_url')
        # A date printed with inkjet is not evidence of an inkjet LOT.
        if r.batch_number.strip() and t in ('inkjet','embossed'):
            difficult_lot += 1
        if q in ('blur','tilt'):
            difficult_quality += 1
    if not 20 <= valid_images <= 30:
        errors.append(f'Expected 20–30 distinct readable images, found {valid_images}')
    if difficult_lot < 5:
        errors.append(f'Need >=5 inkjet/embossed images WITH a labelled lot; found {difficult_lot}')
    if difficult_quality < 3:
        errors.append(f'Need >=3 blur/tilt images; found {difficult_quality}')
    print(f'Rows: {n}; valid distinct images: {valid_images}')
    print('quality:', ', '.join(f'{k}={qcounts[k]}' for k in QUALITY))
    print('print_type:', ', '.join(f'{k}={pcounts[k]}' for k in PRINT_TYPE))
    print('Non-empty labels:', ', '.join(f'{k}={int(df[k].ne("").sum())}' for k in ('product_name','batch_number','manufacture_date','expiry_date')))
    print(f'Inkjet/embossed (all): {pcounts["inkjet"]+pcounts["embossed"]}')
    print(f'Inkjet/embossed with labelled lot: {difficult_lot}')
    print(f'Blur/tilt: {difficult_quality}')
    for error in errors:
        print('ERROR:', error)
    print('VALIDATION:', 'FAIL' if errors else 'PASS')
    print('Note: human review of label meaning and provenance is separate.')
    return int(bool(errors))


if __name__ == '__main__':
    raise SystemExit(main())
