"""TV3 audit 11/12/2026: configuration, schema, import and repository edge cases.

Test names start with the audit ID (CFG-xx, DB-xx, IMP-xx, REP-xx). Cases already covered by
test_import.py / test_repository.py / test_smoke.py are not repeated here; the audit report
maps those IDs to the existing tests.
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import DatabaseError, IntegrityError, transaction
from django.db.models import ProtectedError
from django.urls import resolve

from recalls import repository
from recalls.models import DatasetState, ImportRun, Product, RecallRecord
from recalls.repository import list_records, load_recall_dataset

from recall_fixtures import FILES, PROCESSED, header, read_real, run_import, with_derived, write_dir

REPO_ROOT = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.django_db


def _version():
    state = DatasetState.current()
    return state.version if state else 0


# ------------------------------------------------------------------ CFG

def _settings_probe(env_overrides):
    """Import config.settings in a fresh interpreter (no pytest) with a controlled environment."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(('DJANGO_', 'RECALLLENS_'))}
    env.update(env_overrides)
    code = ('import django, os; os.environ["DJANGO_SETTINGS_MODULE"]="config.settings"; '
            'from django.conf import settings; '
            'print(settings.DEBUG, settings.ALLOWED_HOSTS, settings.SECRET_KEY[:8])')
    return subprocess.run([sys.executable, '-c', code], cwd=REPO_ROOT / 'app', env=env,
                          capture_output=True, text=True, timeout=60)


def test_CFG02_missing_secret_key_without_debug_fails_clearly():
    # Empty values are set explicitly so a local .env (override=False) cannot fill them in.
    result = _settings_probe({'DJANGO_SECRET_KEY': '', 'DJANGO_DEBUG': 'False'})
    assert result.returncode != 0
    assert 'ImproperlyConfigured' in result.stderr and 'DJANGO_SECRET_KEY' in result.stderr


def test_CFG03_demo_settings_debug_off_explicit_hosts():
    result = _settings_probe({'DJANGO_SECRET_KEY': 'x' * 50, 'DJANGO_DEBUG': 'False',
                              'DJANGO_ALLOWED_HOSTS': '192.168.1.5,localhost'})
    assert result.returncode == 0, result.stderr
    assert result.stdout.startswith("False ['192.168.1.5', 'localhost']")


def test_CFG03_invalid_engine_value_is_rejected():
    result = _settings_probe({'DJANGO_SECRET_KEY': 'x' * 50, 'RECALLLENS_ENGINE': 'fake'})
    assert result.returncode != 0 and 'RECALLLENS_ENGINE' in result.stderr


@pytest.mark.parametrize('url,app', [('/', 'scanner'), ('/scan/', 'scanner'), ('/lookup/', 'scanner'),
                                     ('/catalog/', 'scanner'), ('/research/', 'research'),
                                     ('/admin/', 'admin')])
def test_CFG05_root_routes_resolve_to_owning_app(url, app):
    assert resolve(url).app_name == app


def test_CFG06_CFG07_guest_public_routes_open_admin_redirects(client):
    run_import('--data-dir', str(PROCESSED))  # /catalog/ answers 503 on an empty DB (scanner policy)
    for url in ('/', '/lookup/', '/catalog/', '/research/'):
        assert client.get(url).status_code == 200, url
    resp = client.get('/admin/recalls/recallrecord/')
    assert resp.status_code == 302 and '/admin/login/' in resp['Location']
    assert 'record_id' not in resp.content.decode()


def test_CFG08_models_and_migrations_in_sync():
    call_command('makemigrations', '--check', '--dry-run', verbosity=0)  # SystemExit(1) on drift


def test_CFG09_no_machine_specific_paths_or_secrets_in_tv3_code():
    roots = [REPO_ROOT / 'app' / 'config', REPO_ROOT / 'app' / 'recalls', REPO_ROOT / 'app' / 'accounts']
    for root in roots:
        for path in root.rglob('*.py'):
            text = path.read_text(encoding='utf-8')
            for needle in ('C:\\Users', 'D:\\Dev', '/home/', '/Users/'):
                assert needle not in text, f'{path}: {needle}'


@pytest.mark.django_db(transaction=True)
def test_CFG10_migrating_existing_db_keeps_records():
    run_import('--data-dir', str(PROCESSED))
    call_command('migrate', 'recalls', '0002', verbosity=0)
    assert RecallRecord.objects.count() == 286
    call_command('migrate', 'recalls', verbosity=0)
    assert RecallRecord.objects.count() == 286 and _version() == 1


# ------------------------------------------------------------------ DB

def test_DB01_DB02_DB04_lot_strings_kept_and_never_substituted(tmp_path):
    base = read_real('clean')[0]
    lots = ['0001', '0725', '001', 'O725', 'I001', '1001']
    rows = [with_derived(base, record_id=f'T-LOT-{i}', batch_number=lot) for i, lot in enumerate(lots)]
    run_import('--data-dir', str(write_dir(tmp_path, clean=rows)))
    stored = dict(RecallRecord.objects.values_list('record_id', 'batch_number'))
    assert sorted(stored.values()) == sorted(lots)  # 6 distinct lots of one product, all kept
    returned = {r['batch_number'] for r in load_recall_dataset()['clean']}
    assert returned == set(lots)
    keys = {r['batch_key'] for r in load_recall_dataset()['clean']}
    assert {'O725', '0725', 'I001', '1001'} <= keys  # O/0 and I/1 stay distinct


def test_DB03_shared_lot_across_products_stays_distinguishable():
    run_import('--data-dir', str(PROCESSED))
    rows = RecallRecord.objects.filter(source_group='clean', batch_number='0725')
    assert rows.values('product_key').distinct().count() == 17
    assert rows.values('record_id').distinct().count() == rows.count()


def test_DB05_duplicate_record_id_rejected_by_database():
    run_import('--data-dir', str(PROCESSED))
    rec = RecallRecord.objects.first()
    rec.pk = None
    with pytest.raises(IntegrityError), transaction.atomic():
        rec.save()


def test_DB06_same_name_other_manufacturer_is_another_product(tmp_path):
    base = read_real('clean')[0]
    a = with_derived(base, record_id='T-A', manufacturer='Công ty A')
    b = with_derived(base, record_id='T-B', manufacturer='Công ty B')
    run_import('--data-dir', str(write_dir(tmp_path, clean=[a, b])))
    assert Product.objects.filter(product_key=a['product_key']).count() == 2
    assert RecallRecord.objects.values('product_id').distinct().count() == 2


def test_DB08_raw_and_normalized_dates_kept(tmp_path):
    base = read_real('clean')[0]
    row = with_derived(base, record_id='T-DATE', manufacture_date='2026-01-05',
                       manufacture_date_raw='05/01/2026 (in phun)', expiry_date='')
    run_import('--data-dir', str(write_dir(tmp_path, clean=[row])))
    rec = RecallRecord.objects.get(record_id='T-DATE')
    assert rec.manufacture_date_raw == '05/01/2026 (in phun)'
    assert rec.manufacture_date_norm == '2026-01-05'
    assert rec.expiry_date == '' and rec.expiry_date_norm == ''  # no invented date


def test_DB12_product_and_notice_with_records_cannot_be_deleted():
    run_import('--data-dir', str(PROCESSED))
    rec = RecallRecord.objects.first()
    with pytest.raises(ProtectedError), transaction.atomic():
        rec.product.delete()
    with pytest.raises(ProtectedError), transaction.atomic():
        rec.notice.delete()
    assert RecallRecord.objects.count() == 286


# ------------------------------------------------------------------ IMP

def test_IMP05_same_product_and_lot_with_two_source_ids_both_kept(tmp_path):
    base = read_real('clean')[0]
    rows = [with_derived(base, record_id='T-X1'), with_derived(base, record_id='T-X2')]
    run_import('--data-dir', str(write_dir(tmp_path, clean=rows)))
    assert set(RecallRecord.objects.values_list('record_id', flat=True)) == {'T-X1', 'T-X2'}


def test_IMP11_missing_source_reports_file_line_and_id(tmp_path):
    base = read_real('clean')[0]
    rows = [with_derived(base, record_id='T-OK'), with_derived(base, record_id='T-NOSRC', source_url='')]
    result = run_import('--dry-run', '--data-dir', str(write_dir(tmp_path, clean=rows)))
    assert result['errors'] == [{'file': 'recall_batch_clean.csv', 'line': 3, 'record_id': 'T-NOSRC',
                                 'code': 'source_error',
                                 'message': 'Thiếu nguồn văn bản (source_url) hoặc URL không hợp lệ'}]


def test_IMP14_IMP15_IMP16_bom_vietnamese_quotes_newlines_and_na(tmp_path):
    base = read_real('clean')[0]
    name = 'Sữa bột "Ánh Dương", loại đặc biệt\ndòng 2'
    row = with_derived(base, record_id='T-TEXT', product_name=name, brand='NA', barcode='')
    folder = write_dir(tmp_path, clean=[row])
    assert (folder / FILES['clean']).read_bytes().startswith(b'\xef\xbb\xbf')  # UTF-8 BOM
    run_import('--data-dir', str(folder))
    rec = RecallRecord.objects.get(record_id='T-TEXT')
    assert rec.product_name == name
    assert rec.brand == 'NA' and rec.barcode == ''  # literal "NA" stays text, empty stays ""
    out = next(r for r in load_recall_dataset()['clean'] if r['record_id'] == 'T-TEXT')
    assert out['product_name'] == name and out['barcode'] == ''


def test_IMP17_duplicate_header_is_fatal(tmp_path):
    cols = header() + ['batch_number']
    folder = write_dir(tmp_path, clean=[read_real('clean')[0]], columns=cols)
    with pytest.raises(CommandError, match='header'):
        run_import('--dry-run', '--data-dir', str(folder))


def test_IMP17_malformed_and_empty_file_are_fatal(tmp_path):
    folder = write_dir(tmp_path, clean=[read_real('clean')[0]])
    path = folder / FILES['review']
    path.write_text(','.join(header()) + '\n"unclosed,quote\n', encoding='utf-8')
    with pytest.raises(CommandError, match='recall_batch_review.csv'):
        run_import('--dry-run', '--data-dir', str(folder))
    path.write_bytes(b'')
    with pytest.raises(CommandError, match='recall_batch_review.csv'):
        run_import('--data-dir', str(folder))
    assert RecallRecord.objects.count() == 0
    assert ImportRun.objects.get().status == 'failed'


def test_IMP18_header_only_files_import_nothing_and_keep_version(tmp_path):
    run_import('--data-dir', str(PROCESSED))
    result = run_import('--data-dir', str(write_dir(tmp_path)))
    assert result['totals'] == {'created': 0, 'updated': 0, 'unchanged': 0, 'group_conflict': 0}
    assert result['version_after'] == 1 and RecallRecord.objects.count() == 286


def test_IMP22_backup_failure_aborts_import_without_claiming_backup(tmp_path, settings):
    blocker = tmp_path / 'not-a-dir'
    blocker.write_text('file in the way', encoding='utf-8')
    settings.RECALLLENS_BACKUP_DIR = blocker
    with pytest.raises(CommandError, match='rollback'):
        run_import('--backup', '--data-dir', str(PROCESSED))
    assert RecallRecord.objects.count() == 0 and DatasetState.current() is None
    failed = ImportRun.objects.get()
    assert failed.status == 'failed' and failed.backup_path == ''


def test_IMP23_record_absent_from_later_import_is_kept_unchanged(tmp_path):
    base = read_real('clean')[0]
    run_import('--data-dir', str(write_dir(tmp_path / 'a', clean=[with_derived(base, record_id='T-KEEP'),
                                                                 with_derived(base, record_id='T-2')])))
    run_import('--data-dir', str(write_dir(tmp_path / 'b', clean=[with_derived(base, record_id='T-2')])))
    kept = RecallRecord.objects.get(record_id='T-KEEP')
    assert kept.is_active is True and kept.version == 1  # no deletion or deactivation is invented


# ------------------------------------------------------------------ REP

def test_REP09_REP11_reads_do_not_bump_and_mutation_does_not_leak():
    run_import('--data-dir', str(PROCESSED))
    first = load_recall_dataset()
    first['clean'][0]['batch_number'] = 'MUTATED'
    first['clean'].clear()
    for _ in range(3):
        again = load_recall_dataset()
        assert len(again['clean']) == 227 and again['clean'][0]['batch_number'] != 'MUTATED'
    assert _version() == 1 and again['version'] == '2026-12-06#1'


def test_REP13_database_error_propagates(monkeypatch):
    run_import('--data-dir', str(PROCESSED))
    repository.clear_dataset_cache()

    def broken(queryset):
        raise DatabaseError('disk I/O error')

    monkeypatch.setattr(repository, '_as_dicts', broken)
    with pytest.raises(DatabaseError):
        load_recall_dataset()


def test_REP14_empty_db_is_distinguishable_from_failure():
    data = load_recall_dataset()
    assert data['version'] == 'empty#0' and data['clean'] == [] and data['supplement'] == []


def test_REP15_catalog_filters_are_bounded_and_follow_r5():
    run_import('--data-dir', str(PROCESSED))
    RecallRecord.objects.filter(batch_number__contains='0725', source_group='clean').update(is_active=False)
    page = list_records({'batch': '0725', 'source_group': 'clean'}, page='abc', page_size='999')
    assert page['total'] == 0 and page['page_size'] == 100
    page = list_records({'q': "'; DROP TABLE recalls_recallrecord; --"}, page_size='x')
    assert page['total'] == 0 and page['page_size'] == 20
    assert RecallRecord.objects.count() == 286
