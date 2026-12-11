"""Read snapshot counts and select published rows for the research pages."""
from collections import Counter
from pathlib import Path

from django.conf import settings
import pandas as pd

from . import artifacts


METHODS = ('M0', 'M1', 'M2')
METRICS = (
    ('method', 'Phương pháp'), ('n', 'n'), ('tp', 'TP'), ('fp', 'FP'),
    ('tn', 'TN'), ('fn', 'FN'), ('abstained_positive', 'AP'), ('abstained_negative', 'AN'),
    ('precision', 'Precision'), ('recall_decided', 'Recall'), ('f1_decided', 'F1'),
    ('fpr_decided', 'FPR'), ('fnr_decided', 'FNR'), ('coverage', 'Coverage'),
    ('recall_all_positive', 'Recall toàn bộ dương'), ('false_alert_rate_all_negative', 'Cảnh báo trên toàn bộ âm'),
)


def snapshot():
    counts = {}
    scopes = {}
    issues = []
    for group, filename in [('clean', 'recall_batch_clean.csv'), ('review', 'recall_batch_review.csv'),
                            ('supplement', 'recall_supplement.csv')]:
        try:
            columns = ['record_id', 'recall_scope'] if group == 'supplement' else ['record_id']
            rows = pd.read_csv(Path(settings.RECALLLENS_DATA_DIR) / filename, usecols=columns,
                               encoding='utf-8-sig', dtype=str, keep_default_na=False)
            if rows.empty or rows.record_id.eq('').any():
                raise ValueError('Thiếu mã bản ghi')
            counts[group] = len(rows)
            if group == 'supplement':
                scopes = Counter(rows.recall_scope)
        except (OSError, ValueError):
            counts[group] = None
            issues.append(filename)
    total = sum(counts.values()) if not issues else None
    return dict(counts=counts, total=total, scopes=dict(scopes), issues=issues)


def table(title, source, columns, rows=None):
    records = rows if rows is not None else source.data or []
    return dict(title=title, source=source.path, headers=[label for _, label in columns],
                rows=[[row.get(key) or '—' for key, _ in columns] for row in records
                      if all(key in row for key, _ in columns)])


def matching_rows(source):
    return [row for row in source.data or [] if row.get('split') == 'test'
            and row.get('method') in METHODS]


def summary(path):
    result = artifacts.load_json('metrics/' + path + '/summary.json')
    if result.status == 'ok' and not isinstance(result.data, dict):
        return artifacts.ArtifactResult('invalid', None, result.path, 'Cần một đối tượng JSON.')
    return result


def gallery(group, specs):
    listing = artifacts.list_files('figures/' + group)
    files = set(listing.data or [])
    charts = []
    for stem, title, unit, note in specs:
        name = f'{group}/{stem}.png'
        charts.append(dict(name=name, title=title, unit=unit, note=note,
                           available='figures/' + name in files))
    return listing, charts
