"""ADM-20: restore the SQLite database from a backup and check lookups afterwards."""
import sqlite3
from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import transaction

from recalls.importer import backup_database
from recalls.models import AuditEntry, DatasetState, RecallRecord
from recalls.repository import load_recall_dataset
from recalls.services import recompute_derived_fields
from src.modeling.matching import RecallMatcher

from recall_fixtures import PROCESSED, run_import

# SQLite's backup API needs the destination outside a transaction.
pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture(autouse=True)
def _backup_dir(settings, tmp_path):
    settings.RECALLLENS_BACKUP_DIR = tmp_path / 'backups'


def _match(dataset, rec):
    matcher = RecallMatcher(dataset['clean'], dataset['review'], dataset['supplement'])
    return matcher.match({'product_name': rec.product_name, 'batch_number': rec.batch_number,
                          'scope_verified': True, 'identity_verified': True, 'batch_verified': True})


def test_restore_brings_back_data_and_lookups(tmp_path):
    run_import('--data-dir', str(PROCESSED))
    rec = RecallRecord.objects.filter(source_group='clean').first()
    original_batch = rec.batch_number
    assert _match(load_recall_dataset(), rec)['status'] == 'MATCHED'
    backup = backup_database(tmp_path / 'manual')

    # Damage after the backup: change the lot and deactivate the record.
    with transaction.atomic():
        rec.batch_number = 'ZZZ999'
        rec.is_active = False
        recompute_derived_fields(rec)
        rec.save()
        DatasetState.bump()
    assert DatasetState.current().version == 2
    assert not any(r['record_id'] == rec.record_id for r in load_recall_dataset()['clean'])

    out = StringIO()
    call_command('restore_recalls', str(backup), '--yes', stdout=out)
    assert 'clean 227, review 11, supplement 48' in out.getvalue()

    restored = RecallRecord.objects.get(record_id=rec.record_id)
    assert restored.batch_number == original_batch and restored.is_active is True
    # Version moves above both the old live (2) and the backup (1) so caches reload.
    assert DatasetState.current().version == 3
    dataset = load_recall_dataset()
    assert dataset['version'].endswith('#3')
    assert _match(dataset, restored)['status'] == 'MATCHED'
    entry = AuditEntry.objects.get(action='restore')
    assert entry.before['version'] == 2 and entry.after['restored_version'] == 1
    assert len(list((tmp_path / 'backups').glob('db-*.sqlite3'))) == 1  # safety backup made


def test_restore_requires_yes_and_valid_backup(tmp_path):
    run_import('--data-dir', str(PROCESSED))
    backup = backup_database(tmp_path / 'manual')
    with pytest.raises(CommandError, match='--yes'):
        call_command('restore_recalls', str(backup))
    with pytest.raises(CommandError, match='Không thấy'):
        call_command('restore_recalls', str(tmp_path / 'missing.sqlite3'), '--yes')

    junk = tmp_path / 'junk.sqlite3'
    junk.write_bytes(b'not a database at all' * 100)
    with pytest.raises(CommandError):
        call_command('restore_recalls', str(junk), '--yes')

    other = tmp_path / 'other.sqlite3'
    with sqlite3.connect(other) as conn:
        conn.execute('CREATE TABLE django_migrations (app TEXT, name TEXT)')
    with pytest.raises(CommandError, match='migration'):
        call_command('restore_recalls', str(other), '--yes')
    assert RecallRecord.objects.count() == 286  # live DB untouched
