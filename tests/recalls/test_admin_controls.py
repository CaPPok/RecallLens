"""ADM-16, ADM-17, ADM-19, ADM-21: related-data sync, delete policy, audit trail, split roles.

Run on the real 06/12/2026 snapshot imported into the test DB.
"""
import pytest
from django.contrib.auth.models import Group, Permission, User
from django.urls import reverse

from recalls.apps import (DATA_ADMIN_GROUP, DATA_EDITOR_GROUP, DATA_REVIEWER_GROUP,
                          GROUP_CODENAMES)
from recalls.columns import CSV_COLUMNS
from recalls.models import AuditEntry, DatasetState, Product, RecallNotice, RecallRecord
from recalls.repository import load_recall_dataset

from recall_fixtures import PROCESSED, run_import

pytestmark = pytest.mark.django_db
CHANGELIST = 'admin:recalls_recallrecord_changelist'


def _user(name, group=None, superuser=False):
    if superuser:
        return User.objects.create_superuser(name, password='StrongPassword!123')
    user = User.objects.create_user(name, password='StrongPassword!123', is_staff=True)
    if group:
        user.groups.add(Group.objects.get(name=group))
    return user


def _record_payload(rec, **overrides):
    data = {'source_group': rec.source_group, 'review_status': rec.review_status,
            'is_active': 'on' if rec.is_active else '', 'change_reason': 'Sửa theo văn bản gốc',
            'expected_version': rec.version}
    data.update({col: getattr(rec, col) for col in CSV_COLUMNS})
    data.update(overrides)
    return data


def _product_with_records(min_records=2):
    for product in Product.objects.all():
        if product.records.count() >= min_records:
            return product
    raise AssertionError('snapshot has no product with several records')


def _product_payload(product, **overrides):
    data = {f: getattr(product, f) for f in
            ('product_name', 'brand', 'product_category', 'manufacturer', 'package_size')}
    data['change_reason'] = 'Chuẩn hóa thương hiệu'
    data.update(overrides)
    return data


def _notice_payload(notice, **overrides):
    data = {f: getattr(notice, f) for f in
            ('document_number', 'issuing_authority', 'notice_date', 'recall_type', 'source_url')}
    data['change_reason'] = 'Cập nhật đường dẫn văn bản'
    data.update(overrides)
    return data


# --------------------------------------------------------------- ADM-17 / ADM-21: roles

def test_groups_have_exact_permissions_and_no_delete():
    for name, codenames in GROUP_CODENAMES.items():
        actual = set(Group.objects.get(name=name).permissions.values_list('codename', flat=True))
        assert actual == set(codenames), name
        assert not any(c.startswith('delete_') for c in actual), name
    editor = set(GROUP_CODENAMES[DATA_EDITOR_GROUP])
    reviewer = set(GROUP_CODENAMES[DATA_REVIEWER_GROUP])
    assert 'approve_recallrecord' not in editor
    assert 'approve_recallrecord' in reviewer and 'change_recallrecord' not in reviewer
    assert 'import_via_web' in GROUP_CODENAMES[DATA_ADMIN_GROUP]


def test_only_superuser_can_hard_delete(client):
    run_import('--data-dir', str(PROCESSED))
    rec = RecallRecord.objects.filter(source_group='clean').first()
    client.force_login(_user('admin', DATA_ADMIN_GROUP))
    resp = client.get(reverse(CHANGELIST))
    assert 'delete_selected' not in resp.context['action_form'].fields['action'].choices.__repr__()
    assert client.get(reverse('admin:recalls_recallrecord_delete', args=[rec.pk])).status_code == 403
    product = rec.product
    assert client.get(reverse('admin:recalls_product_delete', args=[product.pk])).status_code == 403
    assert client.get(reverse('admin:recalls_recallnotice_delete', args=[rec.notice.pk])).status_code == 403

    client.force_login(_user('root', superuser=True))
    resp = client.post(reverse('admin:recalls_recallrecord_delete', args=[rec.pk]), {'post': 'yes'})
    assert resp.status_code == 302
    entry = AuditEntry.objects.get(action='delete', record_id=rec.record_id)
    assert entry.actor_username == 'root'
    assert entry.before['batch_number'] == rec.batch_number  # full snapshot kept for manual rollback
    # A product still referenced by records stays protected, even for a superuser.
    resp = client.post(reverse('admin:recalls_product_delete', args=[product.pk]), {'post': 'yes'})
    assert Product.objects.filter(pk=product.pk).exists() == product.records.exists()


def test_editor_cannot_approve_and_reviewer_cannot_edit(client):
    run_import('--data-dir', str(PROCESSED))
    review_rec = RecallRecord.objects.filter(source_group='review').first()

    client.force_login(_user('editor', DATA_EDITOR_GROUP))
    client.post(reverse(CHANGELIST), {'action': 'approve_to_clean', '_selected_action': [str(review_rec.pk)]})
    review_rec.refresh_from_db()
    assert review_rec.source_group == 'review'

    client.force_login(_user('reviewer', DATA_REVIEWER_GROUP))
    url = reverse('admin:recalls_recallrecord_change', args=[review_rec.pk])
    assert client.post(url, _record_payload(review_rec, brand='X')).status_code == 403
    # A view-only reviewer can still run the approve action.
    resp = client.post(reverse(CHANGELIST), {'action': 'approve_to_clean',
                                             '_selected_action': [str(review_rec.pk)]})
    assert resp.status_code == 302
    review_rec.refresh_from_db()
    assert review_rec.source_group == 'clean'
    entry = AuditEntry.objects.get(action='approve', record_id=review_rec.record_id)
    assert entry.actor_username == 'reviewer'
    assert entry.before['source_group'] == 'review' and entry.after['source_group'] == 'clean'


def test_four_eyes_rule_blocks_self_approval(client):
    run_import('--data-dir', str(PROCESSED))
    review_rec = RecallRecord.objects.filter(source_group='review').first()
    author = _user('author', DATA_ADMIN_GROUP)  # holds both edit and approve rights
    client.force_login(author)
    url = reverse('admin:recalls_recallrecord_change', args=[review_rec.pk])
    assert client.post(url, _record_payload(review_rec, brand='Thương hiệu đã kiểm')).status_code == 302

    client.post(reverse(CHANGELIST), {'action': 'approve_to_clean', '_selected_action': [str(review_rec.pk)]},
                follow=True)
    review_rec.refresh_from_db()
    assert review_rec.source_group == 'review'

    client.force_login(_user('second', DATA_REVIEWER_GROUP))
    client.post(reverse(CHANGELIST), {'action': 'approve_to_clean', '_selected_action': [str(review_rec.pk)]})
    review_rec.refresh_from_db()
    assert review_rec.source_group == 'clean'


# --------------------------------------------------------------- ADM-19: audit trail

def test_record_edit_requires_reason_and_logs_before_after(client):
    run_import('--data-dir', str(PROCESSED))
    rec = RecallRecord.objects.filter(source_group='clean').first()
    old_batch = rec.batch_number
    client.force_login(_user('editor', DATA_EDITOR_GROUP))
    url = reverse('admin:recalls_recallrecord_change', args=[rec.pk])

    resp = client.post(url, _record_payload(rec, batch_number='0042', change_reason=''))
    assert resp.status_code == 200 and 'change_reason' in resp.context['adminform'].form.errors
    assert DatasetState.current().version == 1

    assert client.post(url, _record_payload(rec, batch_number='0042')).status_code == 302
    entry = AuditEntry.objects.get(action='update', record_id=rec.record_id)
    assert entry.actor_username == 'editor' and entry.reason == 'Sửa theo văn bản gốc'
    assert entry.before['batch_number'] == old_batch and entry.after['batch_number'] == '0042'
    assert entry.after['batch_key'] == '0042'  # derived change recorded, leading zero kept
    assert 'product_name' not in entry.after  # only changed fields
    assert entry.dataset_version == 2


def test_activation_actions_are_audited_and_audit_is_read_only(client):
    run_import('--data-dir', str(PROCESSED))
    rec = RecallRecord.objects.filter(source_group='clean').first()
    client.force_login(_user('admin', DATA_ADMIN_GROUP))
    client.post(reverse(CHANGELIST), {'action': 'deactivate_records', '_selected_action': [str(rec.pk)]})
    entry = AuditEntry.objects.get(action='deactivate', record_id=rec.record_id)
    assert entry.before == {'is_active': True} and entry.after == {'is_active': False}

    assert client.get(reverse('admin:recalls_auditentry_changelist')).status_code == 200
    assert client.get(reverse('admin:recalls_auditentry_add')).status_code == 403
    change_url = reverse('admin:recalls_auditentry_change', args=[entry.pk])
    client.post(change_url, {'reason': 'sửa nhật ký'})
    entry.refresh_from_db()
    assert entry.reason != 'sửa nhật ký'
    assert client.post(reverse('admin:recalls_auditentry_delete', args=[entry.pk]),
                       {'post': 'yes'}).status_code == 403


def test_cli_import_writes_audit_entry():
    run_import('--data-dir', str(PROCESSED))
    entry = AuditEntry.objects.get(action='import')
    assert entry.actor_username == 'cli'
    assert entry.after['totals']['created'] == 286 and entry.after['version_after'] == 1


# --------------------------------------------------------------- ADM-16: related-data sync

def test_product_edit_syncs_all_linked_records(client):
    run_import('--data-dir', str(PROCESSED))
    product = _product_with_records()
    record_ids = list(product.records.values_list('record_id', flat=True))
    versions = dict(product.records.values_list('record_id', 'version'))
    client.force_login(_user('editor', DATA_EDITOR_GROUP))
    url = reverse('admin:recalls_product_change', args=[product.pk])

    resp = client.post(url, _product_payload(product, brand='Thương hiệu mới', change_reason=''))
    assert resp.status_code == 200  # reason required
    resp = client.post(url, _product_payload(product, brand='Thương hiệu mới'))
    assert resp.status_code == 302

    assert DatasetState.current().version == 2  # one bump for the whole sync
    for rec in RecallRecord.objects.filter(record_id__in=record_ids):
        assert rec.brand == 'Thương hiệu mới'
        assert rec.version == versions[rec.record_id] + 1
    assert AuditEntry.objects.filter(action='sync', record_id__in=record_ids).count() == len(record_ids)
    assert AuditEntry.objects.filter(action='update', model_name='product').count() == 1
    dataset = load_recall_dataset()
    rows = [r for g in ('clean', 'review', 'supplement') for r in dataset[g] if r['record_id'] in record_ids]
    assert rows and all(r['brand'] == 'Thương hiệu mới' for r in rows)


def test_product_rename_recomputes_keys_and_rejects_duplicate_identity(client):
    run_import('--data-dir', str(PROCESSED))
    product = _product_with_records()
    other = Product.objects.exclude(pk=product.pk).first()
    client.force_login(_user('editor', DATA_EDITOR_GROUP))
    url = reverse('admin:recalls_product_change', args=[product.pk])

    dup = _product_payload(product, product_name=other.product_name, manufacturer=other.manufacturer,
                           package_size=other.package_size)
    assert client.post(url, dup).status_code == 200
    assert DatasetState.current().version == 1

    assert client.post(url, _product_payload(product, product_name='Sản phẩm Đổi Tên  Thử')).status_code == 302
    product.refresh_from_db()
    assert product.product_key == 'sản phẩm đổi tên thử'
    assert set(product.records.values_list('product_key', flat=True)) == {'sản phẩm đổi tên thử'}


def test_notice_edit_syncs_records_and_validates_url(client):
    run_import('--data-dir', str(PROCESSED))
    notice = RecallNotice.objects.filter(records__isnull=False).distinct().first()
    count = notice.records.count()
    client.force_login(_user('editor', DATA_EDITOR_GROUP))
    url = reverse('admin:recalls_recallnotice_change', args=[notice.pk])

    assert client.post(url, _notice_payload(notice, source_url='ftp://x')).status_code == 200
    assert client.post(url, _notice_payload(notice, notice_date='12/01/2026')).status_code == 200
    assert DatasetState.current().version == 1

    resp = client.post(url, _notice_payload(notice, source_url='https://example.gov.vn/van-ban-moi',
                                            recall_id='CHANGED'))
    assert resp.status_code == 302
    notice.refresh_from_db()
    assert notice.recall_id != 'CHANGED'  # recall_id is read-only on edit
    assert set(notice.records.values_list('source_url', flat=True)) == {'https://example.gov.vn/van-ban-moi'}
    assert AuditEntry.objects.filter(action='sync').count() == count
    assert DatasetState.current().version == 2


def test_record_edit_does_not_rewrite_shared_product(client):
    run_import('--data-dir', str(PROCESSED))
    product = _product_with_records()
    rec = product.records.first()
    brand_before = product.brand
    client.force_login(_user('editor', DATA_EDITOR_GROUP))
    url = reverse('admin:recalls_recallrecord_change', args=[rec.pk])
    assert client.post(url, _record_payload(rec, brand='Chỉ hồ sơ này')).status_code == 302
    product.refresh_from_db()
    assert product.brand == brand_before
    rec.refresh_from_db()
    assert rec.brand == 'Chỉ hồ sơ này' and rec.product_id == product.pk
