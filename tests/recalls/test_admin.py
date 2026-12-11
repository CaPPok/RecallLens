"""T3.05 Django Admin tests: CRUD, R1 recomputation, version bump, actions, review approval."""
import pytest
from django.contrib.admin.models import LogEntry
from django.contrib.auth.models import Group, Permission, User
from django.urls import reverse

from recalls.apps import DATA_ADMIN_GROUP
from recalls.columns import CSV_COLUMNS
from recalls.models import DatasetState, RecallRecord
from recalls.repository import load_recall_dataset

from recall_fixtures import PROCESSED, read_real, run_import, with_derived, write_dir

pytestmark = pytest.mark.django_db


def _make_data_admin(username='admin_user', with_approve=True):
    user = User.objects.create_user(username=username, password='StrongPassword!123', is_staff=True)
    if with_approve:
        user.groups.add(Group.objects.get(name=DATA_ADMIN_GROUP))
    else:
        perms = Permission.objects.filter(
            content_type__app_label='recalls',
            codename__in=('view_recallrecord', 'change_recallrecord'),
        )
        user.user_permissions.set(perms)
    return user


def _form_payload(rec: RecallRecord, **overrides) -> dict:
    data = {
        'source_group': rec.source_group,
        'review_status': rec.review_status,
        'is_active': 'on' if rec.is_active else '',
        'change_reason': 'Kiểm thử: sửa theo văn bản gốc',
        'expected_version': rec.version,
    }
    for col in CSV_COLUMNS:
        data[col] = getattr(rec, col)
    data.update(overrides)
    return data


def test_admin_edit_recomputes_derived_fields_and_bumps_version(client):
    run_import('--data-dir', str(PROCESSED))
    before = load_recall_dataset()
    assert before['version'] == '2026-12-06#1'

    user = _make_data_admin()
    client.force_login(user)
    rec = RecallRecord.objects.filter(source_group='clean').first()
    url = reverse('admin:recalls_recallrecord_change', args=[rec.pk])

    resp = client.post(url, _form_payload(rec, batch_number='0099A', expiry_date='2028-05-01'))
    assert resp.status_code == 302

    rec.refresh_from_db()
    assert rec.batch_number == '0099A'
    assert rec.batch_key == '0099A'
    assert rec.batch_candidate_key == '0099A'
    assert rec.leading_zero == 'True'
    assert rec.expiry_date_norm == '2028-05-01'
    assert rec.version == 2
    assert DatasetState.current().version == 2

    # T3.06 acceptance: next load_recall_dataset() immediately sees new version and new data.
    after = load_recall_dataset()
    assert after['version'] == '2026-12-06#2'
    updated = next(r for r in after['clean'] if r['record_id'] == rec.record_id)
    assert updated['batch_number'] == '0099A' and updated['batch_key'] == '0099A'


def test_admin_edit_without_changes_does_not_bump_version(client):
    run_import('--data-dir', str(PROCESSED))
    user = _make_data_admin()
    client.force_login(user)
    rec = RecallRecord.objects.filter(source_group='clean').first()
    url = reverse('admin:recalls_recallrecord_change', args=[rec.pk])

    resp = client.post(url, _form_payload(rec))
    assert resp.status_code == 302
    assert DatasetState.current().version == 1


def test_admin_failed_edit_does_not_bump_version(client):
    run_import('--data-dir', str(PROCESSED))
    user = _make_data_admin()
    client.force_login(user)
    rec = RecallRecord.objects.filter(source_group='clean').first()
    url = reverse('admin:recalls_recallrecord_change', args=[rec.pk])

    # Empty batch_number on clean SPECIFIC_BATCH must fail form validation.
    resp = client.post(url, _form_payload(rec, batch_number=''))
    assert resp.status_code == 200  # re-rendered with validation errors
    assert DatasetState.current().version == 1
    rec.refresh_from_db()
    assert rec.batch_number != ''


def test_admin_form_blocks_direct_review_to_clean_change(client):
    run_import('--data-dir', str(PROCESSED))
    user = _make_data_admin()
    client.force_login(user)
    rec = RecallRecord.objects.filter(source_group='review').first()
    url = reverse('admin:recalls_recallrecord_change', args=[rec.pk])

    resp = client.post(url, _form_payload(rec, source_group='clean'))
    assert resp.status_code == 200
    rec.refresh_from_db()
    assert rec.source_group == 'review'
    assert DatasetState.current().version == 1


def test_deactivate_and_activate_actions_skip_ambiguous_review_rows(client):
    run_import('--data-dir', str(PROCESSED))
    user = _make_data_admin()
    client.force_login(user)
    clean_rec = RecallRecord.objects.filter(source_group='clean').first()
    review_rec = RecallRecord.objects.filter(source_group='review').first()
    changelist = reverse('admin:recalls_recallrecord_changelist')

    # Deactivate both -> version 1 -> 2
    resp = client.post(changelist, {
        'action': 'deactivate_records',
        '_selected_action': [str(clean_rec.pk), str(review_rec.pk)],
    })
    assert resp.status_code == 302
    clean_rec.refresh_from_db()
    review_rec.refresh_from_db()
    assert clean_rec.is_active is False and review_rec.is_active is False
    assert DatasetState.current().version == 2
    assert LogEntry.objects.filter(object_id=str(clean_rec.pk)).exists()

    # Activate both -> clean_rec re-activated, review_rec skipped (ambiguous/unapproved), version 2 -> 3
    resp = client.post(changelist, {
        'action': 'activate_records',
        '_selected_action': [str(clean_rec.pk), str(review_rec.pk)],
    })
    assert resp.status_code == 302
    clean_rec.refresh_from_db()
    review_rec.refresh_from_db()
    assert clean_rec.is_active is True
    assert review_rec.is_active is False
    assert DatasetState.current().version == 3


def test_approve_to_clean_succeeds_for_valid_review_row(client):
    run_import('--data-dir', str(PROCESSED))
    user = _make_data_admin(with_approve=True)
    client.force_login(user)
    review_rec = RecallRecord.objects.filter(source_group='review').first()
    changelist = reverse('admin:recalls_recallrecord_changelist')

    resp = client.post(changelist, {
        'action': 'approve_to_clean',
        '_selected_action': [str(review_rec.pk)],
    })
    assert resp.status_code == 302

    review_rec.refresh_from_db()
    assert review_rec.source_group == 'clean'
    assert review_rec.review_status == 'approved'
    assert review_rec.is_active is True
    assert review_rec.matching_eligible_clean == 'True'
    assert DatasetState.current().version == 2

    dataset = load_recall_dataset()
    assert dataset['version'] == '2026-12-06#2'
    assert any(r['record_id'] == review_rec.record_id for r in dataset['clean'])
    assert not any(r['record_id'] == review_rec.record_id for r in dataset['review'])


def test_approve_to_clean_rejects_invalid_review_row(client, tmp_path):
    base = read_real('review')[0]
    missing_batch = with_derived(base, record_id='T-REV-NOBATCH', batch_number='')
    run_import('--data-dir', str(write_dir(tmp_path, review=[missing_batch])))
    rec = RecallRecord.objects.get(record_id='T-REV-NOBATCH')
    assert DatasetState.current().version == 1

    user = _make_data_admin(with_approve=True)
    client.force_login(user)
    changelist = reverse('admin:recalls_recallrecord_changelist')
    resp = client.post(changelist, {
        'action': 'approve_to_clean',
        '_selected_action': [str(rec.pk)],
    }, follow=True)
    assert resp.status_code == 200
    rec.refresh_from_db()
    assert rec.source_group == 'review'
    assert rec.review_status == 'needs_review'
    assert DatasetState.current().version == 1


def test_approve_to_clean_hidden_and_denied_without_permission(client):
    run_import('--data-dir', str(PROCESSED))
    user = _make_data_admin(username='editor_no_approve', with_approve=False)
    client.force_login(user)
    review_rec = RecallRecord.objects.filter(source_group='review').first()
    changelist = reverse('admin:recalls_recallrecord_changelist')

    resp = client.post(changelist, {
        'action': 'approve_to_clean',
        '_selected_action': [str(review_rec.pk)],
    })
    assert resp.status_code == 302
    review_rec.refresh_from_db()
    assert review_rec.source_group == 'review'
    assert DatasetState.current().version == 1


def test_admin_add_and_delete_bump_version_and_readonly_models_blocked(client):
    run_import('--data-dir', str(PROCESSED))
    user = _make_data_admin()
    client.force_login(user)

    # DatasetState is strictly read-only.
    assert client.get(reverse('admin:recalls_datasetstate_add')).status_code == 403

    # Adding a valid record (new rows start in review) recomputes derived fields and bumps version 1 -> 2.
    base = RecallRecord.objects.filter(source_group='clean').first()
    add_url = reverse('admin:recalls_recallrecord_add')
    resp = client.post(add_url, _form_payload(base, record_id='T-ADMIN-ADD', batch_number='0007',
                                             source_group='review', review_status='needs_review'))
    assert resp.status_code == 302
    added = RecallRecord.objects.get(record_id='T-ADMIN-ADD')
    assert added.batch_key == '0007' and added.leading_zero == 'True'
    assert DatasetState.current().version == 2

    # ADM-17: DataAdmin cannot hard-delete; nothing changes.
    del_url = reverse('admin:recalls_recallrecord_delete', args=[added.pk])
    assert client.post(del_url, {'post': 'yes'}).status_code == 403
    assert RecallRecord.objects.filter(record_id='T-ADMIN-ADD').exists()
    assert DatasetState.current().version == 2

    # Superuser delete bumps version 2 -> 3 and invalidates repository cache.
    client.force_login(User.objects.create_superuser('root', password='StrongPassword!123'))
    resp = client.post(del_url, {'post': 'yes'})
    assert resp.status_code == 302
    assert not RecallRecord.objects.filter(record_id='T-ADMIN-ADD').exists()
    assert DatasetState.current().version == 3
    assert load_recall_dataset()['version'] == '2026-12-06#3'
