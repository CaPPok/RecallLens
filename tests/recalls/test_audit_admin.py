"""TV3 audit 11/12/2026: admin authorization, record management, web import, audit trail,
backup and restore edge cases. Test names start with the audit ID.
"""
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from django.contrib.auth.models import Group, Permission, User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client
from django.urls import reverse

from recalls import importer, web_import
from recalls.apps import DATA_ADMIN_GROUP, DATA_EDITOR_GROUP, DATA_REVIEWER_GROUP
from recalls.columns import CSV_COLUMNS
from recalls.importer import backup_database
from recalls.models import AuditEntry, DatasetState, ImportRun, Product, RecallRecord

from recall_fixtures import FILES, PROCESSED, read_real, run_import, with_derived, write_dir

REPO_ROOT = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.django_db
CHANGELIST = 'admin:recalls_recallrecord_changelist'
UPLOAD = 'admin:recalls_importrun_upload'
PASSWORD = 'StrongPassword!123'


@pytest.fixture(autouse=True)
def _isolated_dirs(settings, tmp_path):
    settings.RECALLLENS_IMPORT_TMP_DIR = tmp_path / 'uploads'
    settings.RECALLLENS_BACKUP_DIR = tmp_path / 'backups'


def _user(name, group=None, *, perms=(), active=True, staff=True):
    user = User.objects.create_user(name, password=PASSWORD, is_staff=staff, is_active=active)
    if group:
        user.groups.add(Group.objects.get(name=group))
    if perms:
        user.user_permissions.set(Permission.objects.filter(content_type__app_label='recalls',
                                                            codename__in=perms))
    return user


def _payload(rec, **overrides):
    data = {'source_group': rec.source_group, 'review_status': rec.review_status,
            'is_active': 'on' if rec.is_active else '', 'change_reason': 'Kiểm thử',
            'expected_version': rec.version}
    data.update({col: getattr(rec, col) for col in CSV_COLUMNS})
    data.update(overrides)
    return data


def _change_url(rec):
    return reverse('admin:recalls_recallrecord_change', args=[rec.pk])


def _clean():
    return RecallRecord.objects.filter(source_group='clean').order_by('record_id').first()


def _files(folder=PROCESSED, names=None):
    names = names or {}
    return {f'{g}_file': SimpleUploadedFile(names.get(g, FILES[g]), (folder / FILES[g]).read_bytes())
            for g in ('clean', 'review', 'supplement')}


def _preview(client, folder=PROCESSED, **kw):
    return client.post(reverse(UPLOAD), {'step': 'preview', **_files(folder, **kw)})


# ------------------------------------------------------------------ AUTH

def test_AUTH01_AUTH02_anonymous_cannot_read_or_mutate(client):
    run_import('--data-dir', str(PROCESSED))
    rec = _clean()
    resp = client.post(_change_url(rec), _payload(rec, batch_number='HACK'))
    assert resp.status_code == 302 and '/admin/login/' in resp['Location']
    client.post(reverse(CHANGELIST), {'action': 'deactivate_records', '_selected_action': [str(rec.pk)]})
    rec.refresh_from_db()
    assert rec.batch_number != 'HACK' and rec.is_active and DatasetState.current().version == 1


def test_AUTH03_AUTH04_non_staff_and_inactive_staff_blocked(client):
    run_import('--data-dir', str(PROCESSED))
    _user('plain', DATA_ADMIN_GROUP, staff=False)
    assert client.login(username='plain', password=PASSWORD)
    assert client.get(reverse(CHANGELIST)).status_code == 302
    inactive = _user('gone', DATA_ADMIN_GROUP, active=False)
    assert not client.login(username='gone', password=PASSWORD)
    client.force_login(inactive)  # even with a forged session
    rec = _clean()
    client.post(reverse(CHANGELIST), {'action': 'deactivate_records', '_selected_action': [str(rec.pk)]})
    rec.refresh_from_db()
    assert rec.is_active


def test_AUTH05_staff_without_permissions_sees_nothing(client):
    run_import('--data-dir', str(PROCESSED))
    client.force_login(_user('bare'))
    for name in (CHANGELIST, 'admin:recalls_auditentry_changelist', 'admin:recalls_importrun_changelist'):
        assert client.get(reverse(name)).status_code == 403
    assert client.get(_change_url(_clean())).status_code == 403


def test_AUTH06_AUTH07_view_only_staff_direct_posts_denied(client):
    run_import('--data-dir', str(PROCESSED))
    client.force_login(_user('viewer', perms=('view_recallrecord', 'view_importrun')))
    rec = _clean()
    review = RecallRecord.objects.filter(source_group='review').first()
    assert client.post(_change_url(rec), _payload(rec, brand='X')).status_code == 403
    assert client.post(reverse('admin:recalls_recallrecord_add'), _payload(rec, record_id='T-NEW')).status_code == 403
    for action, target in (('deactivate_records', rec), ('approve_to_clean', review)):
        client.post(reverse(CHANGELIST), {'action': action, '_selected_action': [str(target.pk)]})
    assert client.post(reverse(UPLOAD), {'step': 'preview', **_files()}).status_code == 403
    rec.refresh_from_db(), review.refresh_from_db()
    assert rec.is_active and review.source_group == 'review'
    assert DatasetState.current().version == 1 and AuditEntry.objects.exclude(action='import').count() == 0


def test_AUTH08_csrf_enforced_on_admin_posts():
    run_import('--data-dir', str(PROCESSED))
    client = Client(enforce_csrf_checks=True)
    client.force_login(_user('admin', DATA_ADMIN_GROUP))
    rec = _clean()
    assert client.post(_change_url(rec), _payload(rec, brand='X')).status_code == 403
    assert client.post(reverse(CHANGELIST), {'action': 'deactivate_records',
                                             '_selected_action': [str(rec.pk)]}).status_code == 403
    assert client.post(reverse(UPLOAD), {'step': 'preview', **_files()}).status_code == 403
    rec.refresh_from_db()
    assert rec.brand != 'X' and rec.is_active and RecallRecord.objects.count() == 286


def test_AUTH09_get_requests_never_mutate(client):
    run_import('--data-dir', str(PROCESSED))
    client.force_login(_user('admin', DATA_ADMIN_GROUP))
    rec = _clean()
    client.get(reverse(CHANGELIST), {'action': 'deactivate_records', '_selected_action': [str(rec.pk)]})
    client.get(reverse(UPLOAD), {'step': 'confirm', 'token': 'a' * 32, 'reason': 'x'})
    rec.refresh_from_db()
    assert rec.is_active and DatasetState.current().version == 1


def test_AUTH10_AUTH11_logout_and_generic_login_failure(client):
    _user('admin', DATA_ADMIN_GROUP)
    resp = client.post('/admin/login/', {'username': 'admin', 'password': 'wrong'})
    body = resp.content.decode()
    assert resp.status_code == 200 and 'errornote' in body and 'không tồn tại' not in body.lower()
    assert client.login(username='admin', password=PASSWORD)
    assert client.get(reverse(CHANGELIST)).status_code == 200
    client.post('/admin/logout/')
    assert client.get(reverse(CHANGELIST)).status_code == 302


# ------------------------------------------------------------------ ADM

def test_ADM02_ADM10_new_or_moved_clean_rows_must_go_through_review(client):
    run_import('--data-dir', str(PROCESSED))
    client.force_login(_user('admin', DATA_ADMIN_GROUP))
    base = _clean()
    add = reverse('admin:recalls_recallrecord_add')
    assert client.post(add, _payload(base, record_id='T-DIRECT-CLEAN')).status_code == 200
    supp = RecallRecord.objects.filter(source_group='supplement').first()
    resp = client.post(_change_url(supp), _payload(supp, source_group='clean', recall_scope='SPECIFIC_BATCH',
                                                   batch_number='0001'))
    assert resp.status_code == 200
    review = RecallRecord.objects.filter(source_group='review').first()
    resp = client.post(_change_url(review), _payload(review, review_status='approved'))
    assert resp.status_code == 200 and 'review_status' in resp.context['adminform'].form.errors
    assert not RecallRecord.objects.filter(record_id='T-DIRECT-CLEAN').exists()
    supp.refresh_from_db(), review.refresh_from_db()
    assert supp.source_group == 'supplement' and review.review_status == 'needs_review'
    # An incomplete new row stays in review (never matching-eligible clean).
    assert client.post(add, _payload(base, record_id='T-NEW-REVIEW', source_group='review',
                                     review_status='needs_review', batch_number='')).status_code == 302
    assert RecallRecord.objects.get(record_id='T-NEW-REVIEW').source_group == 'review'


def test_ADM05_ADM06_edit_keeps_leading_zero_and_recomputes(client):
    run_import('--data-dir', str(PROCESSED))
    client.force_login(_user('editor', DATA_EDITOR_GROUP))
    rec = _clean()
    assert client.post(_change_url(rec), _payload(rec, batch_number='0001',
                                                  manufacture_date='2026-02-03')).status_code == 302
    rec.refresh_from_db()
    assert (rec.batch_number, rec.batch_key, rec.leading_zero, rec.manufacture_date_norm) == \
        ('0001', '0001', 'True', '2026-02-03')


def test_ADM07_display_only_edit_follows_policy_all_62_columns_bump(client):
    run_import('--data-dir', str(PROCESSED))
    client.force_login(_user('editor', DATA_EDITOR_GROUP))
    rec = _clean()
    client.post(_change_url(rec), _payload(rec, verification_note='Đã đối chiếu bản giấy'))
    # Every CSV column reaches the engine, so any column edit is a data change (DATA_SCHEMA.md 6).
    assert DatasetState.current().version == 2
    client.post(_change_url(rec), _payload(RecallRecord.objects.get(pk=rec.pk)))  # no change
    assert DatasetState.current().version == 2


def test_ADM09_bulk_approve_partial_policy_counts(client, tmp_path):
    good = read_real('review')[0]
    bad = with_derived(good, record_id='T-REV-BAD', batch_number='')
    run_import('--data-dir', str(write_dir(tmp_path, review=[good, bad])))
    client.force_login(_user('reviewer', DATA_REVIEWER_GROUP))
    ids = [str(pk) for pk in RecallRecord.objects.values_list('pk', flat=True)]
    resp = client.post(reverse(CHANGELIST), {'action': 'approve_to_clean', '_selected_action': ids}, follow=True)
    texts = [str(m) for m in resp.context['messages']]
    assert any('Đã duyệt đưa 1 hồ sơ' in t for t in texts)
    assert any('Từ chối duyệt T-REV-BAD' in t for t in texts)
    assert DatasetState.current().version == 2
    assert AuditEntry.objects.filter(action='approve').count() == 1


def test_ADM12_stale_form_cannot_overwrite_newer_edit(client):
    run_import('--data-dir', str(PROCESSED))
    rec = _clean()
    first, second = Client(), Client()
    first.force_login(_user('ed1', DATA_EDITOR_GROUP))
    second.force_login(_user('ed2', DATA_EDITOR_GROUP))
    stale = _payload(rec, brand='Bản của người thứ hai')
    assert first.post(_change_url(rec), _payload(rec, brand='Bản của người thứ nhất')).status_code == 302
    resp = second.post(_change_url(rec), stale)
    assert resp.status_code == 200 and 'người khác sửa' in resp.content.decode()
    rec.refresh_from_db()
    assert rec.brand == 'Bản của người thứ nhất'


def test_ADM13_search_filter_pagination_empty(client):
    run_import('--data-dir', str(PROCESSED))
    client.force_login(_user('viewer', perms=('view_recallrecord',)))
    url = reverse(CHANGELIST)
    from django.db.models import Q
    expected = RecallRecord.objects.filter(
        Q(record_id__icontains='0725') | Q(product_name__icontains='0725') | Q(batch_number__icontains='0725')
        | Q(document_number__icontains='0725')).count()
    resp = client.get(url, {'q': '0725'})
    assert resp.status_code == 200 and resp.context['cl'].result_count == expected >= 19
    assert client.get(url, {'source_group__exact': 'review'}).context['cl'].result_count == 11
    assert client.get(url, {'p': '2'}).status_code == 200
    assert client.get(url, {'q': 'không-có-hồ-sơ-nào'}).context['cl'].result_count == 0


def test_ADM14_ADM15_long_vietnamese_and_html_payload_escaped(client):
    run_import('--data-dir', str(PROCESSED))
    client.force_login(_user('editor', DATA_EDITOR_GROUP))
    rec = _clean()
    long_name = 'Thực phẩm bổ sung ' + 'Đông trùng hạ thảo ' * 20
    assert client.post(_change_url(rec), _payload(rec, product_name=long_name)).status_code == 302
    assert RecallRecord.objects.get(pk=rec.pk).product_name == long_name.strip() or \
        RecallRecord.objects.get(pk=rec.pk).product_name == long_name
    too_long = 'Đ' * 600
    resp = client.post(_change_url(rec), _payload(RecallRecord.objects.get(pk=rec.pk), product_name=too_long))
    assert resp.status_code == 200  # would not fit the 500-character product key

    xss = '<script>alert(1)</script>'
    rec = RecallRecord.objects.get(pk=rec.pk)
    assert client.post(_change_url(rec), _payload(rec, brand=xss, verification_note=xss)).status_code == 302
    entry = AuditEntry.objects.filter(record_id=rec.record_id, action='update').first()
    admin = User.objects.create_superuser('root', password=PASSWORD)
    client.force_login(admin)
    for url in (reverse(CHANGELIST) + '?q=' + rec.record_id, _change_url(rec),
                reverse('admin:recalls_auditentry_change', args=[entry.pk])):
        body = client.get(url).content.decode()
        assert xss not in body, url
    assert '&lt;script&gt;' in client.get(reverse('admin:recalls_auditentry_change', args=[entry.pk])).content.decode()


# ------------------------------------------------------------------ WEB

def test_WEB03_oversize_upload_rejected(client, monkeypatch):
    client.force_login(_user('admin', DATA_ADMIN_GROUP))
    monkeypatch.setattr(web_import, 'MAX_UPLOAD_BYTES', 1000)
    resp = _preview(client)
    assert resp.status_code == 200 and 'clean_file' in resp.context['form'].errors
    assert not web_import.upload_root().exists() or not any(web_import.upload_root().iterdir())


def test_WEB06_token_of_another_session_is_refused(client):
    client.force_login(_user('admin', DATA_ADMIN_GROUP))
    token = _preview(client).context['confirm_form'].initial['token']
    other = Client()
    other.force_login(_user('admin2', DATA_ADMIN_GROUP))
    resp = other.post(reverse(UPLOAD), {'step': 'confirm', 'token': token, 'reason': 'x'})
    assert resp.status_code == 302 and RecallRecord.objects.count() == 0


def test_WEB07_WEB09_older_tab_refused_newer_applies_once(client, tmp_path):
    client.force_login(_user('admin', DATA_ADMIN_GROUP))
    old_token = _preview(client).context['confirm_form'].initial['token']
    small = write_dir(tmp_path / 'small', clean=[read_real('clean')[0]])
    new_token = _preview(client, small).context['confirm_form'].initial['token']
    client.post(reverse(UPLOAD), {'step': 'confirm', 'token': old_token, 'reason': 'x'})
    assert RecallRecord.objects.count() == 0  # the replaced preview cannot be applied
    client.post(reverse(UPLOAD), {'step': 'confirm', 'token': new_token, 'reason': 'x'})
    assert RecallRecord.objects.count() == 1 and DatasetState.current().version == 1
    client.post(reverse(UPLOAD), {'step': 'confirm', 'token': new_token, 'reason': 'x'})
    assert ImportRun.objects.count() == 1 and DatasetState.current().version == 1


def test_WEB08_missing_or_malformed_token(client):
    client.force_login(_user('admin', DATA_ADMIN_GROUP))
    for token in ('', 'zz', '../../etc', 'a' * 32):
        resp = client.post(reverse(UPLOAD), {'step': 'confirm', 'token': token, 'reason': 'x'})
        assert resp.status_code == 302
    assert ImportRun.objects.count() == 0


def test_WEB10_failure_midway_rolls_back_and_cleans_up(client, monkeypatch):
    client.force_login(_user('admin', DATA_ADMIN_GROUP))
    token = _preview(client).context['confirm_form'].initial['token']
    calls = {'n': 0}
    original = importer._upsert_notice

    def failing(row):
        calls['n'] += 1
        if calls['n'] == 50:
            raise RuntimeError('simulated failure')
        return original(row)

    monkeypatch.setattr(importer, '_upsert_notice', failing)
    resp = client.post(reverse(UPLOAD), {'step': 'confirm', 'token': token, 'reason': 'x'}, follow=True)
    assert any('rollback' in str(m) for m in resp.context['messages'])
    assert RecallRecord.objects.count() == 0 and DatasetState.current() is None
    assert ImportRun.objects.get().status == 'failed'
    assert AuditEntry.objects.count() == 0  # no audit claims a success
    assert not any(web_import.upload_root().iterdir())


def test_WEB13_hostile_filenames_stay_inside_upload_folder(client, tmp_path):
    client.force_login(_user('admin', DATA_ADMIN_GROUP))
    names = {'clean': '../../evil.csv', 'review': '..\\..\\evil2.csv', 'supplement': 'C:\\x\\evil3.csv'}
    resp = _preview(client, names=names)
    token = resp.context['confirm_form'].initial['token']
    folder = web_import.upload_root() / token
    assert sorted(p.name for p in folder.iterdir()) == sorted(FILES.values())
    assert not any(p.name.startswith('evil') for p in tmp_path.rglob('*'))


def test_WEB14_errors_escape_upload_text_and_hide_server_paths(client, tmp_path):
    client.force_login(_user('admin', DATA_ADMIN_GROUP))
    base = read_real('clean')[0]
    hostile = with_derived(base, record_id='<img src=x onerror=alert(1)>', source_url='bad')
    resp = _preview(client, write_dir(tmp_path / 'x', clean=[hostile]))
    body = resp.content.decode()
    assert '<img src=x' not in body and '&lt;img src=x' in body
    bad_header = write_dir(tmp_path / 'y', clean=[base], columns=[c for c in base if c != 'batch_key'])
    body = _preview(client, bad_header).content.decode()
    assert 'batch_key' in body and str(web_import.upload_root()) not in body
    assert 'recalllens_imports' not in body


# ------------------------------------------------------------------ AUD

def test_AUD02_failed_mutation_leaves_no_audit(client, monkeypatch):
    run_import('--data-dir', str(PROCESSED))
    client.force_login(_user('editor', DATA_EDITOR_GROUP))
    rec = _clean()
    client.post(_change_url(rec), _payload(rec, source_url='not-a-url'))  # validation failure
    product = Product.objects.filter(records__isnull=False).first()

    def boom(*args, **kwargs):
        raise RuntimeError('simulated DB failure')

    monkeypatch.setattr(DatasetState, 'bump', classmethod(boom))
    with pytest.raises(RuntimeError):
        client.post(reverse('admin:recalls_product_change', args=[product.pk]),
                    {'product_name': product.product_name, 'brand': 'Mới', 'product_category': product.product_category,
                     'manufacturer': product.manufacturer, 'package_size': product.package_size,
                     'change_reason': 'x'})
    assert AuditEntry.objects.exclude(action='import').count() == 0
    assert not RecallRecord.objects.filter(brand='Mới').exists()


def test_AUD04_audit_holds_no_credentials_or_sessions(client):
    run_import('--data-dir', str(PROCESSED))
    client.force_login(_user('editor', DATA_EDITOR_GROUP))
    rec = _clean()
    client.post(_change_url(rec), _payload(rec, brand='B'))
    client.post(reverse(CHANGELIST), {'action': 'deactivate_records', '_selected_action': [str(rec.pk)]})
    dump = json.dumps(list(AuditEntry.objects.values('before', 'after', 'reason', 'object_repr')),
                      ensure_ascii=False).lower()
    for secret in ('password', PASSWORD.lower(), 'sessionid', 'csrf', 'pbkdf2', 'base64'):
        assert secret not in dump


def test_AUD05_audit_needs_view_permission_and_is_immutable(client):
    run_import('--data-dir', str(PROCESSED))
    entry = AuditEntry.objects.get(action='import')
    client.force_login(_user('noaudit', perms=('view_recallrecord',)))
    assert client.get(reverse('admin:recalls_auditentry_changelist')).status_code == 403
    client.force_login(User.objects.create_superuser('root', password=PASSWORD))
    assert client.post(reverse('admin:recalls_auditentry_delete', args=[entry.pk]), {'post': 'yes'}).status_code == 403
    assert AuditEntry.objects.filter(pk=entry.pk).exists()


# ------------------------------------------------------------------ BAK / RST

def test_BAK02_unwritable_backup_destination_fails_explicitly(tmp_path):
    blocker = tmp_path / 'file'
    blocker.write_text('x', encoding='utf-8')
    with pytest.raises(OSError):
        backup_database(blocker)
    assert not list(tmp_path.glob('**/db-*.sqlite3'))


@pytest.mark.django_db(transaction=True)
def test_RST04_failure_during_copy_keeps_live_db_and_names_safety_backup(tmp_path, monkeypatch):
    run_import('--data-dir', str(PROCESSED))
    backup = backup_database(tmp_path / 'manual')
    real_connect = sqlite3.connect

    class FailingCopy:
        def __init__(self, *args, **kwargs):
            self._conn = real_connect(*args, **kwargs)

        def execute(self, *args):
            return self._conn.execute(*args)

        def backup(self, target):
            raise sqlite3.OperationalError('disk full')

        def close(self):
            self._conn.close()

    from recalls.management.commands import restore_recalls
    monkeypatch.setattr(restore_recalls, '_open_source',
                        lambda source: FailingCopy(source.as_uri() + '?mode=ro', uri=True))
    with pytest.raises(CommandError, match='trước khi khôi phục') as info:
        call_command('restore_recalls', str(backup), '--yes')
    assert 'db-' in str(info.value)
    assert RecallRecord.objects.count() == 286 and DatasetState.current().version == 1


def _manage(db, *args, check=True):
    env = {k: v for k, v in os.environ.items() if not k.startswith(('DJANGO_', 'RECALLLENS_'))}
    env.update({'DJANGO_DEBUG': 'True', 'DJANGO_DB_PATH': str(db), 'RECALLLENS_ENGINE': 'mock',
                'RECALLLENS_BACKUP_DIR': str(db.parent / 'backups'), 'PYTHONIOENCODING': 'utf-8'})
    result = subprocess.run([sys.executable, 'app/manage.py', *args], cwd=REPO_ROOT, env=env,
                            capture_output=True, text=True, timeout=240, encoding='utf-8')
    if check:
        assert result.returncode == 0, result.stderr[-2000:]
    return result


def test_CFG01_BAK01_RST01_RST07_cli_round_trip_on_isolated_file_db(tmp_path):
    """Fresh file DB in tmp: migrate, dry-run, import, backup, damage, restore, read back."""
    db = tmp_path / 'isolated.sqlite3'
    _manage(db, 'migrate', '--verbosity', '0')
    assert 'tạo mới 286' in _manage(db, 'import_recalls', '--dry-run').stdout
    _manage(db, 'import_recalls')
    backup = tmp_path / 'b1.sqlite3'
    assert 'Backup verified' in _manage(db, 'backup_recalls', str(backup)).stdout
    assert _manage(db, 'backup_recalls', str(backup), check=False).returncode != 0  # never overwrites
    with sqlite3.connect(db) as conn:
        conn.execute("UPDATE recalls_recallrecord SET batch_number='ZZZ' WHERE batch_number='0725'")
        conn.execute('UPDATE recalls_datasetstate SET version = version + 1')
    out = _manage(db, 'restore_recalls', str(backup), '--yes').stdout
    assert 'clean 227, review 11, supplement 48' in out and '2 → 3' in out
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM recalls_recallrecord WHERE batch_number='0725'").fetchone()[0] == 19
        assert conn.execute("SELECT COUNT(*) FROM recalls_recallrecord WHERE batch_number LIKE '0%'").fetchone()[0] > 170
        assert conn.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
        assert conn.execute("SELECT COUNT(*) FROM recalls_auditentry WHERE action='restore'").fetchone()[0] == 1
    assert list((tmp_path / 'backups').glob('db-*.sqlite3'))  # safety backup made before restore
