from pathlib import Path

from django.contrib.staticfiles import finders
from django.urls import reverse
from PIL import Image
import pytest


PAGES = [
    ('index', '/research/', 'metrics/recall/summary.json'),
    ('data_quality', '/research/data-quality/', 'metrics/recall/field_completeness.csv'),
    ('eda', '/research/eda/', 'figures/recall'),
    ('evaluation', '/research/evaluation/', 'metrics/matching/summary.csv'),
]


@pytest.mark.parametrize('name,url,source', PAGES)
def test_pages_use_tv4_layout_when_artifacts_empty(client, artifact_root, name, url, source):
    assert reverse(f'research:{name}') == url
    response = client.get(url)
    assert response.status_code == 200
    templates = {template.name for template in response.templates}
    assert {'base.html', 'research/base.html', f'research/{name}.html'} <= templates
    assert response.context['nav_active'] == 'research'
    html = response.content.decode()
    assert 'Chưa có dữ liệu' in html and f'artifacts/{source}' in html
    assert 'Không tìm thấy tệp hoặc thư mục nguồn.' in html
    assert 'data-artifact-status="missing"' in html
    assert 'https://cdn.' not in html
    assert '/static/common/vendor/bootstrap/' in html


def test_invalid_page_source_is_not_a_fake_metric(client, artifact_root):
    path = artifact_root / 'metrics/matching/summary.csv'
    path.parent.mkdir(parents=True)
    path.write_text('method,n\n"broken', encoding='utf-8')
    response = client.get('/research/evaluation/')
    assert response.status_code == 200
    assert 'data-artifact-status="invalid"' in response.content.decode()
    assert 'Chưa có dữ liệu' in response.content.decode()


def test_existing_source_is_acknowledged_without_claiming_e2e_accuracy(client, artifact_root):
    path = artifact_root / 'metrics/recall/summary.json'
    path.parent.mkdir(parents=True)
    path.write_text('{"clean_rows": 123}', encoding='utf-8')
    response = client.get('/research/')
    assert response.status_code == 200
    assert 'Đã có nguồn dữ liệu' in response.content.decode()
    assert response.context['sources'][0].data == {'clean_rows': 123}


def test_mock_banner_is_inherited(client, artifact_root, settings):
    settings.RECALLLENS_ENGINE = 'mock'
    assert 'data-mock-banner' in client.get('/research/').content.decode()
    settings.RECALLLENS_ENGINE = 'real'
    assert 'data-mock-banner' not in client.get('/research/').content.decode()


def test_serves_allowlisted_nested_png(client, artifact_root):
    path = artifact_root / 'figures/recall/chart.png'
    path.parent.mkdir(parents=True)
    Image.new('RGB', (2, 2), 'white').save(path)
    response = client.get(reverse('research:figure', args=['recall/chart.png']))
    assert response.status_code == 200
    assert response['Content-Type'] == 'image/png'
    assert response['X-Content-Type-Options'] == 'nosniff'
    assert b''.join(response.streaming_content) == path.read_bytes()
    # The test client closes the response when its wrapped iterator is exhausted.
    assert response.closed


@pytest.mark.parametrize('name', [
    '..%2f..%2fsettings.py', '../metrics/secret.png', '%2e%2e%5csettings.py',
    '/etc/passwd', 'C:%5csecret.png', 'absent.png', 'payload.svg', 'fake.png',
])
def test_figure_rejects_traversal_missing_and_nonimages(client, artifact_root, name):
    figures = artifact_root / 'figures'
    figures.mkdir()
    (figures / 'payload.svg').write_text('<svg onload="alert(1)"/>', encoding='utf-8')
    (figures / 'fake.png').write_text('not an image', encoding='utf-8')
    secret = artifact_root / 'metrics/secret.png'
    secret.parent.mkdir()
    Image.new('RGB', (2, 2)).save(secret)
    assert client.get(f'/research/figure/{name}').status_code == 404


def test_figure_link_outside_directory_is_not_allowlisted(client, artifact_root, tmp_path, monkeypatch):
    figures = artifact_root / 'figures'
    figures.mkdir()
    linked = figures / 'escape.png'
    Image.new('RGB', (2, 2)).save(linked)
    original = Path.resolve

    def resolve(path, *args, **kwargs):
        if path == linked:
            return tmp_path / 'private.png'
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, 'resolve', resolve)
    assert client.get('/research/figure/escape.png').status_code == 404


def test_chartjs_is_bundled_locally_with_license():
    bundle = finders.find('research/vendor/chartjs/chart.umd.min.js')
    license_path = finders.find('research/vendor/chartjs/LICENSE.md')
    assert bundle and license_path
    assert b'Chart.js v4.5.1' in Path(bundle).read_bytes()[:400]
    assert 'MIT License' in Path(license_path).read_text(encoding='utf-8')
