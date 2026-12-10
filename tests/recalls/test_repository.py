"""load_recall_dataset() contract (v0.2 section 5) on the DB adapter."""
import re

import pytest
from django.db import transaction

from recalls.columns import CSV_COLUMNS
from recalls.models import DatasetState, RecallRecord
from recalls.repository import get_dataset_state, get_record, list_records, load_recall_dataset

from recall_fixtures import PROCESSED, header, run_import

pytestmark = pytest.mark.django_db


def test_csv_header_matches_contract_columns():
    assert tuple(header()) == CSV_COLUMNS


def test_empty_db_returns_empty_groups():
    assert load_recall_dataset() == {'clean': [], 'review': [], 'supplement': [], 'version': 'empty#0'}


def test_dataset_shape_and_types():
    run_import('--data-dir', str(PROCESSED))
    data = load_recall_dataset()
    assert set(data) == {'clean', 'review', 'supplement', 'version'}
    assert re.fullmatch(r'2026-12-06#\d+', data['version'])
    ids = []
    for group in ('clean', 'review', 'supplement'):
        for row in data[group]:
            assert list(row) == list(CSV_COLUMNS)  # exactly 62 keys, no Django id
            assert all(type(v) is str for v in row.values())
            ids.append(row['record_id'])
    assert len(ids) == len(set(ids)) == 286
    assert sum(r['batch_number'].startswith('0') for r in data['clean']) == 170
    assert sum(r['batch_number'].startswith('0') for r in data['review']) == 7
    assert {r['recall_scope'] for r in data['clean'] + data['review']} == {'SPECIFIC_BATCH'}
    assert all(r['batch_key'] == '' for r in data['supplement'])


def test_group_filters_follow_r5():
    run_import('--data-dir', str(PROCESSED))
    clean_id = RecallRecord.objects.filter(source_group='clean').values_list('record_id', flat=True)[0]
    supp_id = RecallRecord.objects.filter(source_group='supplement').values_list('record_id', flat=True)[0]
    review_ids = list(RecallRecord.objects.filter(source_group='review').values_list('record_id', flat=True)[:2])
    RecallRecord.objects.filter(record_id__in=[clean_id, supp_id, review_ids[0]]).update(is_active=False)
    RecallRecord.objects.filter(record_id=review_ids[1]).update(review_status='rejected')
    data = load_recall_dataset()
    ids = {g: {r['record_id'] for r in data[g]} for g in ('clean', 'review', 'supplement')}
    assert clean_id not in ids['clean'] and supp_id not in ids['supplement']
    assert review_ids[0] in ids['review']  # inactive review rows still trigger verification
    assert review_ids[1] not in ids['review']  # rejected rows are excluded
    assert (len(ids['clean']), len(ids['review']), len(ids['supplement'])) == (226, 10, 47)


@pytest.mark.django_db(transaction=True)  # no outer test transaction
def test_version_bump_requires_transaction():
    with pytest.raises(RuntimeError):
        DatasetState.bump('2026-12-06')
    with transaction.atomic():
        assert DatasetState.bump('2026-12-06').version == 1
    assert load_recall_dataset()['version'] == '2026-12-06#1'


@pytest.mark.django_db(transaction=True)  # the cache is filled on commit
def test_load_recall_dataset_caches_by_version_and_invalidates(django_assert_num_queries):
    run_import('--data-dir', str(PROCESSED))
    first = load_recall_dataset()
    assert first['version'] == '2026-12-06#1'

    # Second call at same version hits in-process cache (only 1 query for DatasetState).
    with django_assert_num_queries(1):
        second = load_recall_dataset()
    assert second == first

    # Mutating returned dict must not poison the cache.
    second['clean'][0]['product_name'] = 'MUTATED'
    assert load_recall_dataset()['clean'][0]['product_name'] != 'MUTATED'

    # Bumping DatasetState invalidates the cache on the next call.
    with transaction.atomic():
        DatasetState.bump('2026-12-06')
    third = load_recall_dataset()
    assert third['version'] == '2026-12-06#2'


def test_read_service_list_get_and_dataset_state():
    empty_state = get_dataset_state()
    assert empty_state['version'] == 0 and empty_state['version_tag'] == 'empty#0'
    assert empty_state['counts']['total'] == 0

    run_import('--data-dir', str(PROCESSED))
    state = get_dataset_state()
    assert state['snapshot_label'] == '2026-12-06'
    assert state['version'] == 1
    assert state['version_tag'] == '2026-12-06#1'
    assert state['counts'] == {'clean': 227, 'review': 11, 'supplement': 48, 'total': 286}

    page1 = list_records(page=1, page_size=10)
    assert page1['total'] == 286 and len(page1['items']) == 10
    assert page1['page'] == 1 and page1['has_next'] is True and page1['has_previous'] is False

    # Filter by batch with leading zero preserved.
    by_batch = list_records({'batch_number': '0725'})
    assert by_batch['total'] >= 1
    assert all('0725' in item['batch_number'] for item in by_batch['items'])

    # Filter by source and product_name.
    sample = page1['items'][0]
    by_name = list_records({'product_name': sample['product_name'][:10]})
    assert any(item['record_id'] == sample['record_id'] for item in by_name['items'])
    by_source = list_records({'source': sample['issuing_authority'] or sample['source_url']})
    assert by_source['total'] >= 1

    # get_record works with both PK and record_id, returns all 62 CSV fields.
    by_pk = get_record(sample['id'])
    by_rid = get_record(sample['record_id'])
    assert by_pk == by_rid
    assert all(col in by_pk for col in CSV_COLUMNS)
    assert get_record('NON-EXISTENT-ID') is None

    # Additional filters: q, source_group, recall_scope.
    by_group = list_records({'source_group': 'supplement'}, page=1, page_size=100)
    assert by_group['total'] == 48
    by_scope = list_records({'recall_scope': 'CONDITIONAL'})
    assert by_scope['total'] == 1
    by_q = list_records({'q': sample['record_id']})
    assert by_q['total'] == 1 and by_q['items'][0]['record_id'] == sample['record_id']


@pytest.mark.django_db(transaction=True)  # real commits and rollbacks
def test_cache_never_keeps_data_from_rolled_back_transaction():
    """Review T3.06 bug 1: a rolled-back version must not be served later from cache."""
    run_import('--data-dir', str(PROCESSED))
    rid = RecallRecord.objects.filter(source_group='clean').values_list('record_id', flat=True)[0]

    class Rollback(Exception):
        pass

    with pytest.raises(Rollback):
        with transaction.atomic():
            RecallRecord.objects.filter(record_id=rid).update(batch_number='ROLLBACK')
            DatasetState.bump()
            inside = load_recall_dataset()
            assert inside['version'] == '2026-12-06#2'
            assert next(r for r in inside['clean'] if r['record_id'] == rid)['batch_number'] == 'ROLLBACK'
            raise Rollback

    assert DatasetState.current().version == 1  # do not reload here: keep the cache slot untouched
    with transaction.atomic():  # a committed change reuses version number 2
        RecallRecord.objects.filter(record_id=rid).update(batch_number='0001')
        DatasetState.bump()
    data = load_recall_dataset()
    assert data['version'] == '2026-12-06#2'
    assert next(r for r in data['clean'] if r['record_id'] == rid)['batch_number'] == '0001'


def test_visibility_is_the_same_for_adapter_catalog_detail_and_counts():
    """Review T3.06 bug 2: one R5 predicate for load_recall_dataset, list_records, get_record, stats."""
    run_import('--data-dir', str(PROCESSED))
    clean_rejected = RecallRecord.objects.filter(source_group='clean').values_list('record_id', flat=True)[0]
    review_ids = list(RecallRecord.objects.filter(source_group='review').values_list('record_id', flat=True)[:2])
    supp_inactive = RecallRecord.objects.filter(source_group='supplement').values_list('record_id', flat=True)[0]
    # Active clean row marked rejected: R5 keeps it (clean depends on is_active only).
    RecallRecord.objects.filter(record_id=clean_rejected).update(review_status='rejected')
    RecallRecord.objects.filter(record_id=review_ids[0]).update(is_active=False)  # kept (review)
    RecallRecord.objects.filter(record_id=review_ids[1]).update(review_status='rejected')  # dropped
    RecallRecord.objects.filter(record_id=supp_inactive).update(is_active=False)  # dropped

    data = load_recall_dataset()
    adapter_ids = {r['record_id'] for g in ('clean', 'review', 'supplement') for r in data[g]}
    catalog = list_records(page=1, page_size=100)
    catalog_ids = set()
    for page in range(1, catalog['num_pages'] + 1):
        catalog_ids |= {i['record_id'] for i in list_records(page=page, page_size=100)['items']}
    counts = get_dataset_state()['counts']

    assert catalog_ids == adapter_ids
    assert counts == {'clean': len(data['clean']), 'review': len(data['review']),
                      'supplement': len(data['supplement']), 'total': len(adapter_ids)}
    assert {clean_rejected, review_ids[0]} <= adapter_ids
    assert not {review_ids[1], supp_inactive} & adapter_ids
    for rid in (clean_rejected, review_ids[0]):
        assert get_record(rid) is not None
    for rid in (review_ids[1], supp_inactive):
        assert get_record(rid) is None
