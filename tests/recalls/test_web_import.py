"""ADM-18: CSV import through the Admin (upload, dry-run preview, confirm, summary)."""
import os
import time

import pytest
from django.contrib.auth.models import Group, User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from recalls import web_import
from recalls.apps import DATA_ADMIN_GROUP, DATA_EDITOR_GROUP
from recalls.models import AuditEntry, DatasetState, ImportRun, RecallRecord

from recall_fixtures import FILES, PROCESSED, read_real, run_import, with_derived, write_dir

pytestmark = pytest.mark.django_db
UPLOAD = 'admin:recalls_importrun_upload'


@pytest.fixture(autouse=True)
def _tmp_upload_root(settings, tmp_path):
    settings.RECALLLENS_IMPORT_TMP_DIR = tmp_path / 'uploads'
    settings.RECALLLENS_BACKUP_DIR = tmp_path / 'backups'


def _admin(client, group=DATA_ADMIN_GROUP):
    user = User.objects.create_user('importer', password='StrongPassword!123', is_staff=True)
    user.groups.add(Group.objects.get(name=group))
    client.force_login(user)
    return user


def _files(folder=PROCESSED, rename=None):
    out = {}
    for group, field in (('clean', 'clean_file'), ('review', 'review_file'), ('supplement', 'supplement_file')):
        name = (rename or {}).get(group, FILES[group])
        out[field] = SimpleUploadedFile(name, (folder / FILES[group]).read_bytes(), content_type='text/csv')
    return out


def _preview(client, folder=PROCESSED, **kw):
    return client.post(reverse(UPLOAD), {'step': 'preview', **_files(folder, **kw)})


def _uploads():
    root = web_import.upload_root()
    return list(root.iterdir()) if root.is_dir() else []


def test_requires_import_permission(client):
    _admin(client, DATA_EDITOR_GROUP)
    assert client.get(reverse(UPLOAD)).status_code == 403
    resp = client.get(reverse('admin:recalls_importrun_changelist'))
    assert reverse(UPLOAD) not in resp.content.decode()


def test_preview_writes_nothing_then_confirm_imports(client):
    user = _admin(client)
    resp = client.get(reverse('admin:recalls_importrun_changelist'))
    assert reverse(UPLOAD) in resp.content.decode()

    resp = _preview(client)
    assert resp.status_code == 200
    assert resp.context['preview'] == {'created': 286, 'updated': 0, 'unchanged': 0, 'group_conflict': 0}
    assert resp.context['would_bump'] is True
    assert RecallRecord.objects.count() == 0 and DatasetState.current() is None
    assert len(_uploads()) == 1
    token = resp.context['confirm_form'].initial['token']

    # Backup is covered by the transactional test below (SQLite cannot back up a connection
    # holding the test transaction's uncommitted writes).
    resp = client.post(reverse(UPLOAD), {'step': 'confirm', 'token': token,
                                         'reason': 'Nhập snapshot 06/12/2026'})
    run = ImportRun.objects.get()
    assert resp.status_code == 302 and resp['Location'] == reverse('admin:recalls_importrun_change',
                                                                   args=[run.pk])
    assert RecallRecord.objects.count() == 286
    assert run.status == 'success' and run.version_after == 1 and run.backup_path == ''
    assert run.data_dir.startswith('Tải lên qua Admin bởi importer')
    entry = AuditEntry.objects.get(action='import')
    assert entry.actor == user and entry.reason == 'Nhập snapshot 06/12/2026'
    assert _uploads() == []  # temp files removed
    assert client.get(reverse('admin:recalls_importrun_change', args=[run.pk])).status_code == 200


def test_reimport_same_files_is_unchanged(client):
    run_import('--data-dir', str(PROCESSED))
    _admin(client)
    resp = _preview(client)
    assert resp.context['preview']['unchanged'] == 286 and resp.context['would_bump'] is False


def test_cancel_and_missing_reason_write_nothing(client):
    _admin(client)
    token = _preview(client).context['confirm_form'].initial['token']
    resp = client.post(reverse(UPLOAD), {'step': 'confirm', 'token': token, 'reason': ''})
    assert resp.status_code == 200 and 'reason' in resp.context['confirm_form'].errors
    assert RecallRecord.objects.count() == 0

    resp = client.post(reverse(UPLOAD), {'step': 'cancel', 'token': token})
    assert resp.status_code == 302
    assert RecallRecord.objects.count() == 0 and _uploads() == []
    # The token is now dead.
    client.post(reverse(UPLOAD), {'step': 'confirm', 'token': token, 'reason': 'x'})
    assert RecallRecord.objects.count() == 0


def test_confirm_rejected_when_data_changed_after_preview(client, tmp_path):
    run_import('--data-dir', str(PROCESSED))
    _admin(client)
    token = _preview(client).context['confirm_form'].initial['token']
    run_import('--data-dir', str(write_dir(
        tmp_path / 'changed', clean=[with_derived(read_real('clean')[0], record_id='T-NEW')])))
    resp = client.post(reverse(UPLOAD), {'step': 'confirm', 'token': token, 'reason': 'x'})
    assert resp.status_code == 302 and resp['Location'] == reverse(UPLOAD)
    assert ImportRun.objects.filter(data_dir__startswith='Tải lên').count() == 0


def test_bad_header_and_wrong_extension_rejected(client, tmp_path):
    _admin(client)
    rows = read_real('clean')[:2]
    bad = write_dir(tmp_path / 'bad', clean=rows, columns=[c for c in rows[0] if c != 'batch_number'])
    resp = _preview(client, bad)
    assert resp.status_code == 200 and resp.context['form'].non_field_errors()
    assert _uploads() == []

    resp = _preview(client, rename={'review': 'review.xlsx'})
    assert resp.status_code == 200 and 'review_file' in resp.context['form'].errors


def test_row_errors_are_listed_in_preview(client, tmp_path):
    _admin(client)
    good = read_real('clean')[0]
    bad = with_derived(good, record_id='T-BAD-URL', source_url='not-a-url')
    resp = _preview(client, write_dir(tmp_path / 'rows', clean=[good, bad]))
    assert resp.context['error_count'] == 1
    assert resp.context['errors'][0].code == 'source_error'
    assert resp.context['preview']['created'] == 1


def test_stale_uploads_are_purged(settings):
    settings.RECALLLENS_UPLOAD_TTL_MIN = 1
    root = web_import.upload_root()
    old = root / ('a' * 32)
    old.mkdir(parents=True)
    past = time.time() - 120
    os.utime(old, (past, past))
    fresh = root / ('b' * 32)
    fresh.mkdir()
    assert web_import.purge_stale() == 1
    assert not old.exists() and fresh.exists()
    assert web_import.folder_for('../etc') is None


@pytest.mark.django_db(transaction=True)
def test_confirm_with_backup_writes_verified_backup(client, tmp_path):
    _admin(client)
    token = _preview(client).context['confirm_form'].initial['token']
    client.post(reverse(UPLOAD), {'step': 'confirm', 'token': token, 'backup': 'on', 'reason': 'x'})
    run = ImportRun.objects.get()
    assert run.backup_path and list((tmp_path / 'backups').glob('db-*.sqlite3'))
