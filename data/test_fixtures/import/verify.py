"""Verify T1.03 headers and CLI dry-run outcomes using an isolated temporary DB."""
from __future__ import annotations

import csv
import hashlib
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile

import pandas as pd


ROOT = Path(__file__).resolve().parents[3]
FIXTURES = Path(__file__).resolve().parent
FILES = (
    'recall_batch_clean.csv', 'recall_batch_review.csv', 'recall_supplement.csv',
)
SCENARIOS = (
    'leading_zero', 'duplicates', 'bad_rows', 'same_name_diff_lot', 'o_vs_0',
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def header(path: Path) -> list[str]:
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return next(csv.reader(stream))


def run_manage(args: list[str], env: dict[str, str]) -> str:
    result = subprocess.run(
        [sys.executable, str(ROOT / 'app/manage.py'), *args],
        cwd=ROOT, env=env, capture_output=True, text=True, encoding='utf-8',
        timeout=120, check=False,
    )
    if result.returncode:
        raise RuntimeError(
            f'manage.py {" ".join(args)}: exit {result.returncode}\n'
            f'{result.stdout}\n{result.stderr}'
        )
    return result.stdout


def verify() -> None:
    expected = json.loads((FIXTURES / 'expected.json').read_text(encoding='utf-8'))
    require(set(expected) == set(SCENARIOS), 'expected.json thiếu hoặc thừa kịch bản')
    frames = {}
    for scenario in SCENARIOS:
        require(set(expected[scenario]['files']) == set(FILES), f'{scenario}: thiếu tên tệp')
        for filename in FILES:
            path = FIXTURES / scenario / filename
            source_header = header(ROOT / 'data/processed' / filename)
            require(len(source_header) == 62, f'{filename}: nguồn không có 62 cột')
            require(header(path) == source_header, f'{path}: header khác snapshot')
            frame = pd.read_csv(path, dtype=str, keep_default_na=False, encoding='utf-8-sig')
            require(all(type(v) is str for v in frame.to_numpy().flat), f'{path}: có ô không phải str')
            require(all(rid.startswith('TEST-') for rid in frame.record_id), f'{path}: ID chưa ghi rõ giả lập')
            frames[scenario, filename] = frame

    clean = FILES[0]
    for scenario, lots in (
        ('leading_zero', ['0001', '0725']),
        ('same_name_diff_lot', ['0001', '0002']),
        ('o_vs_0', ['O725', '0725']),
    ):
        frame = frames[scenario, clean]
        require(frame.batch_number.tolist() == lots, f'{scenario}: mã lô bị đổi')
        require(frame.batch_key.tolist() == lots, f'{scenario}: batch_key bị đổi')
        require(frame.product_name.nunique() == 1, f'{scenario}: phải cùng tên sản phẩm')

    with tempfile.TemporaryDirectory(prefix='recalllens-t1-03-') as temp_dir:
        db_path = Path(temp_dir) / 'fixtures.sqlite3'
        env = dict(os.environ, DJANGO_DB_PATH=str(db_path), DJANGO_DEBUG='False',
                   DJANGO_SECRET_KEY=secrets.token_urlsafe(48),
                   RECALLLENS_ENGINE='mock', PYTHONIOENCODING='utf-8')
        run_manage(['migrate', '--noinput', '--verbosity', '0'], env)
        db_before = hashlib.sha256(db_path.read_bytes()).hexdigest()
        for scenario in SCENARIOS:
            output = run_manage([
                'import_recalls', '--dry-run', '--data-dir',
                str(FIXTURES / scenario), '--json',
            ], env)
            actual = json.loads(output)
            want = expected[scenario]
            require(actual['dry_run'] is True, f'{scenario}: không chạy dry-run')
            require(actual['files'] == want['files'],
                    f'{scenario}: số đếm khác expected.json\n{actual["files"]}')
            errors = [{key: error[key] for key in ('file', 'line', 'record_id', 'code')}
                      for error in actual['errors']]
            require(errors == want['errors'], f'{scenario}: sai dòng hoặc mã lỗi\n{errors}')
            require(hashlib.sha256(db_path.read_bytes()).hexdigest() == db_before,
                    f'{scenario}: dry-run đã thay đổi DB')
            read = sum(counts['read'] for counts in actual['files'].values())
            valid = sum(counts['valid'] for counts in actual['files'].values())
            print(f'PASS {scenario}: read={read}, valid={valid}, errors={len(errors)}')
    print('PASS: 5 scenarios, 15 CSV headers, expected counts/errors, unchanged temporary DB.')


if __name__ == '__main__':
    try:
        verify()
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print(f'FAIL: {exc}', file=sys.stderr)
        sys.exit(1)
