"""T3.03/T3.04 import tests: TC07 and contract v0.2 section 8.3."""
import pytest
from django.core.management.base import CommandError

from recalls import importer
from recalls.models import DatasetState, ImportRun, RecallRecord
from recalls.repository import load_recall_dataset

from recall_fixtures import PROCESSED, read_real, run_import, with_derived, write_dir

pytestmark = pytest.mark.django_db


def version():
    state = DatasetState.current()
    return state.version if state else 0


# --- dry-run on the real snapshot (T3.03) ---

def test_dry_run_real_snapshot_counts_and_writes_nothing():
    result = run_import('--dry-run', '--data-dir', str(PROCESSED))
    files = result['files']
    assert files['recall_batch_clean.csv']['read'] == files['recall_batch_clean.csv']['valid'] == 227
    assert files['recall_batch_review.csv']['read'] == files['recall_batch_review.csv']['valid'] == 11
    # All 48 supplement rows have an empty batch and are still valid (contract 5.1).
    assert files['recall_supplement.csv']['read'] == files['recall_supplement.csv']['valid'] == 48
    assert result['errors'] == []
    assert result['preview']['created'] == 286 and result['version_would_bump'] is True
    assert RecallRecord.objects.count() == 0 and ImportRun.objects.count() == 0 and DatasetState.current() is None


# --- real import (T3.04, TC07) ---

def test_import_twice_is_idempotent_and_bumps_version_once():
    first = run_import('--data-dir', str(PROCESSED))
    assert first['totals'] == {'created': 286, 'updated': 0, 'unchanged': 0, 'group_conflict': 0}
    assert (first['version_before'], first['version_after']) == (0, 1)
    second = run_import('--data-dir', str(PROCESSED))
    assert second['totals'] == {'created': 0, 'updated': 0, 'unchanged': 286, 'group_conflict': 0}
    assert second['version_after'] == 1 and version() == 1
    assert RecallRecord.objects.count() == 286
    counts = {g: RecallRecord.objects.filter(source_group=g).count() for g in ('clean', 'review', 'supplement')}
    assert counts == {'clean': 227, 'review': 11, 'supplement': 48}
    assert ImportRun.objects.filter(status='success').count() == 2


def test_imported_rows_equal_csv_by_record_id():
    """Every column, including derived *_key/*_norm (R1), equals the CSV value."""
    run_import('--data-dir', str(PROCESSED))
    dataset = load_recall_dataset()
    for group in ('clean', 'review', 'supplement'):
        expected = {r['record_id']: r for r in read_real(group)}
        got = {r['record_id']: r for r in dataset[group]}
        assert got == expected


def test_review_rows_imported_as_needs_review_and_never_clean():
    run_import('--data-dir', str(PROCESSED))
    review = RecallRecord.objects.filter(source_group='review')
    assert review.count() == 11
    assert set(review.values_list('review_status', flat=True)) == {'needs_review'}
    review_ids = {r['record_id'] for r in read_real('review')}
    assert not RecallRecord.objects.filter(source_group='clean', record_id__in=review_ids).exists()


def test_leading_zero_batch_kept(tmp_path):
    base = read_real('clean')[0]
    rows = [with_derived(base, record_id='T-0001', batch_number='0001'),
            with_derived(base, record_id='T-0725', batch_number='0725')]
    run_import('--data-dir', str(write_dir(tmp_path, clean=rows)))
    rec = RecallRecord.objects.get(record_id='T-0001')
    assert rec.batch_number == '0001' and rec.batch_key == '0001'
    assert {r['batch_number'] for r in load_recall_dataset()['clean']} == {'0001', '0725'}


def test_validation_by_group_and_scope(tmp_path):
    clean, review, supp = read_real('clean')[0], read_real('review')[0], read_real('supplement')[0]
    data = write_dir(
        tmp_path,
        clean=[with_derived(clean, record_id='T-C-OK'),
               with_derived(clean, record_id='T-C-NOBATCH', batch_number=''),
               with_derived(clean, record_id='T-C-BADDATE', expiry_date='31/12/2027'),
               with_derived(clean, record_id='T-C-NOSRC', source_url=''),
               with_derived(clean, record_id='T-C-SCOPE', recall_scope='ALL_BATCHES')],
        review=[with_derived(review, record_id='T-R-NOBATCH', batch_number='')],
        supplement=[with_derived(supp, record_id='T-S-ALL', batch_number=''),
                    with_derived(supp, record_id='T-S-COND', recall_scope='CONDITIONAL')])
    result = run_import('--dry-run', '--data-dir', str(data))
    files = result['files']
    assert files['recall_batch_clean.csv'] == {
        'read': 5, 'valid': 1, 'duplicate': 0, 'identity_error': 0, 'scope_error': 1,
        'source_error': 1, 'batch_error': 1, 'date_error': 1, 'derived_error': 0}
    # Missing batch is not an error for review rows or ALL_BATCHES/CONDITIONAL rows.
    assert files['recall_batch_review.csv']['valid'] == 1
    assert files['recall_supplement.csv']['valid'] == 2
    codes = {e['record_id']: e['code'] for e in result['errors']}
    assert codes == {'T-C-NOBATCH': 'batch_error', 'T-C-BADDATE': 'date_error',
                     'T-C-NOSRC': 'source_error', 'T-C-SCOPE': 'scope_error'}


def test_soft_errors_skipped_and_logged_on_real_import(tmp_path):
    clean = read_real('clean')[0]
    data = write_dir(tmp_path, clean=[with_derived(clean, record_id='T-OK'),
                                      with_derived(clean, record_id='T-BAD', notice_date='2026-13-01')])
    result = run_import('--data-dir', str(data))
    assert result['totals']['created'] == 1
    assert list(RecallRecord.objects.values_list('record_id', flat=True)) == ['T-OK']
    run = ImportRun.objects.get()
    assert [e['record_id'] for e in run.errors] == ['T-BAD']


def test_stale_derived_column_is_rejected(tmp_path):
    row = dict(read_real('clean')[0], record_id='T-STALE', batch_number='0999')  # batch_key not recomputed
    result = run_import('--dry-run', '--data-dir', str(write_dir(tmp_path, clean=[row])))
    assert result['errors'][0]['code'] == 'derived_error'
    assert 'batch_key' in result['errors'][0]['message']


def test_duplicate_record_ids(tmp_path):
    base = read_real('clean')[0]
    same = with_derived(base, record_id='T-DUP')
    conflict_a = with_derived(base, record_id='T-CONF', batch_number='0725')
    conflict_b = with_derived(base, record_id='T-CONF', batch_number='O725')
    data = write_dir(tmp_path, clean=[same, same, conflict_a, conflict_b])
    result = run_import('--dry-run', '--data-dir', str(data))
    counts = result['files']['recall_batch_clean.csv']
    # Identical copies keep the first; conflicting copies are all rejected.
    assert (counts['read'], counts['valid'], counts['duplicate']) == (4, 1, 3)


def test_update_bumps_version_once_and_keeps_admin_state(tmp_path):
    base = read_real('clean')[0]
    run_import('--data-dir', str(write_dir(tmp_path / 'v1', clean=[with_derived(base, record_id='T-1')])))
    RecallRecord.objects.filter(record_id='T-1').update(is_active=False)
    changed = with_derived(base, record_id='T-1', expiry_date='2028-01-01')
    result = run_import('--data-dir', str(write_dir(tmp_path / 'v2', clean=[changed])))
    assert result['totals']['updated'] == 1 and (result['version_before'], result['version_after']) == (1, 2)
    rec = RecallRecord.objects.get(record_id='T-1')
    assert rec.expiry_date_norm == '2028-01-01' and rec.version == 2
    assert rec.is_active is False  # import never re-activates a record disabled by an admin


def test_import_never_moves_record_between_groups(tmp_path):
    review = read_real('review')[0]
    run_import('--data-dir', str(write_dir(tmp_path / 'a', review=[review])))
    result = run_import('--data-dir', str(write_dir(tmp_path / 'b', clean=[review])))
    assert result['totals']['group_conflict'] == 1 and result['version_after'] == 1
    assert result['errors'][0]['code'] == 'group_conflict' and result['errors'][0]['line'] == 2
    assert RecallRecord.objects.get(record_id=review['record_id']).source_group == 'review'


# --- fatal errors: nothing written, version unchanged ---

def test_missing_column_is_fatal_and_writes_nothing(tmp_path):
    run_import('--data-dir', str(PROCESSED))
    cols = [c for c in read_real('clean')[0] if c != 'batch_key']
    data = write_dir(tmp_path, clean=[with_derived(read_real('clean')[0], record_id='T-NEW')], columns=cols)
    with pytest.raises(CommandError, match='batch_key'):
        run_import('--data-dir', str(data))
    assert RecallRecord.objects.count() == 286 and version() == 1
    failed = ImportRun.objects.get(status='failed')
    assert failed.version_before == failed.version_after == 1
    assert failed.errors[-1]['code'] == 'fatal'


def test_missing_file_is_fatal(tmp_path):
    with pytest.raises(CommandError, match='recall_batch_clean.csv'):
        run_import('--dry-run', '--data-dir', str(tmp_path))
    assert ImportRun.objects.count() == 0  # dry-run never writes ImportRun
    with pytest.raises(CommandError, match='recall_batch_clean.csv'):
        run_import('--data-dir', str(tmp_path))
    failed = ImportRun.objects.get(status='failed')
    assert failed.version_before == failed.version_after == 0


def test_bare_scheme_source_url_is_rejected(tmp_path):
    clean = read_real('clean')[0]
    data = write_dir(tmp_path, clean=[with_derived(clean, record_id='T-URL', source_url='https://')])
    result = run_import('--dry-run', '--data-dir', str(data))
    assert result['errors'][0]['code'] == 'source_error'


def test_db_error_mid_import_rolls_back_everything(monkeypatch):
    run_import('--data-dir', str(PROCESSED))
    RecallRecord.objects.all().delete()  # start from version 1 with no rows
    calls = {'n': 0}
    original = importer._upsert_notice

    def failing(row):
        calls['n'] += 1
        if calls['n'] == 100:
            raise RuntimeError('simulated DB failure')
        return original(row)

    monkeypatch.setattr(importer, '_upsert_notice', failing)
    with pytest.raises(CommandError, match='rollback'):
        run_import('--data-dir', str(PROCESSED))
    assert RecallRecord.objects.count() == 0 and version() == 1
    failed = ImportRun.objects.get(status='failed')
    assert failed.version_after == failed.version_before == 1


def test_backup_option_copies_database(tmp_path, settings):
    settings.RECALLLENS_BACKUP_DIR = tmp_path / 'backups'
    result = run_import('--backup', '--data-dir', str(PROCESSED))
    assert result['backup_path'] and (tmp_path / 'backups').is_dir()
    assert len(list((tmp_path / 'backups').glob('db-*.sqlite3'))) == 1
