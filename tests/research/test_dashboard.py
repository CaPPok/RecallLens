"""TC10: compare rendered tables and snapshot counts with the published inputs."""
import csv
from html import unescape
import re
from pathlib import Path

import pytest
from django.urls import reverse

from research.dashboard import METRICS


def test_snapshot_counts_on_page(client, settings):
    html = client.get('/research/').content.decode()
    for group, count in [('clean', 227), ('review', 11), ('supplement', 48)]:
        filename = 'recall_supplement.csv' if group == 'supplement' else f'recall_batch_{group}.csv'
        with (Path(settings.RECALLLENS_DATA_DIR) / filename).open(encoding='utf-8-sig') as stream:
            assert len(list(csv.DictReader(stream))) == count
        assert f'<span>{group}</span><strong>{count}</strong>' in html
    assert '<strong class="fs-2">286</strong>' in html
    assert 'ALL_BATCHES (47 bản ghi)' in html and 'CONDITIONAL (1 bản ghi)' in html


def test_snapshot_missing_group_does_not_display_partial_total(client, settings, tmp_path):
    settings.RECALLLENS_DATA_DIR = tmp_path
    (tmp_path / 'recall_batch_review.csv').write_text('record_id\n0001\n', encoding='utf-8')
    response = client.get('/research/')
    assert response.status_code == 200
    assert response.context['snap']['total'] is None
    assert '<span>review</span><strong>1</strong>' in response.content.decode()


def test_test_metrics_render_in_source_column_order(client, settings):
    path = Path(settings.RECALLLENS_ARTIFACTS_DIR) / 'metrics/matching/summary.csv'
    html = client.get('/research/evaluation/').content.decode()
    with path.open(encoding='utf-8-sig') as stream:
        expected = [row for row in csv.DictReader(stream)
                    if row['split'] == 'test' and row['method'] in ('M0', 'M1', 'M2')]
    assert len(expected) == 3
    for row in expected:
        cells = ''.join(f'<td>{row[key] or "—"}</td>' for key, _ in METRICS)
        assert f'<tr>{cells}</tr>' in html
    assert '<td>M2_ORACLE_ASSISTED</td>' not in html


@pytest.mark.parametrize('name', ['index', 'data_quality', 'eda', 'evaluation'])
def test_navigation_and_real_figures(client, name):
    url = reverse(f'research:{name}')
    html = client.get(url).content.decode()
    assert f'active" href="{url}" aria-current="page"' in html
    for nav_class in ('rl-navlink', 'rl-tab'):
        assert f'class="{nav_class} is-active" href="{reverse("research:index")}" aria-current="page"' in html
    figures = re.findall(r'<img[^>]+src="(/research/figure/[^"]+)"', html)
    if name in ('data_quality', 'eda'):
        assert len(figures) == (7 if name == 'data_quality' else 14)
    for figure in figures:
        response = client.get(unescape(figure))
        assert response.status_code == 200 and response['Content-Type'] == 'image/png'
        assert b"".join(response.streaming_content).startswith(bytes.fromhex("89504e47"))


def test_mini_summary_reads_only_versioned_source(client, artifact_root):
    output = artifact_root / 'metrics/e2e_mini_v1/summary.json'
    output.parent.mkdir(parents=True)
    output.write_text('{"n": 4, "machine": "test-only"}', encoding='utf-8')
    html = client.get('/research/evaluation/').content.decode()
    assert 'test-only' in html
    output.write_text('[]', encoding='utf-8')
    response = client.get('/research/evaluation/')
    assert response.status_code == 200 and 'Chờ bản tóm tắt T2.08' in response.content.decode()

def test_quality_tables_match_published_metrics(client, settings):
    html = client.get('/research/data-quality/').content.decode()
    for source, columns in [
        ('recall/field_completeness', ('field', 'available', 'missing', 'available_pct')),
        ('recall/quality_flag', ('quality_flag', 'count')),
        ('vifoodlabel/label_completeness', ('field', 'present', 'missing')),
        ('vifoodlabel/date_states', ('state', 'mfg_date', 'expiry_date')),
    ]:
        path = Path(settings.RECALLLENS_ARTIFACTS_DIR) / 'metrics' / (source + '.csv')
        with path.open(encoding='utf-8-sig') as stream:
            for row in csv.DictReader(stream):
                cells = ''.join(f'<td>{row[key] or "—"}</td>' for key in columns)
                assert f'<tr>{cells}</tr>' in html
