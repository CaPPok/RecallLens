"""T3.05 authentication and role tests (TC08)."""
import pytest
from django.contrib.auth.models import Group, User

from recalls.apps import DATA_ADMIN_CODENAMES, DATA_ADMIN_GROUP

pytestmark = pytest.mark.django_db


def test_anonymous_redirected_from_admin_but_can_access_public_pages(client):
    resp = client.get('/admin/')
    assert resp.status_code == 302
    assert '/admin/login/' in resp['Location']

    assert client.get('/').status_code == 200
    assert client.get('/research/').status_code == 200


def test_non_staff_user_cannot_enter_admin(client):
    User.objects.create_user(username='guest', password='StrongPassword!123', is_staff=False)
    assert client.login(username='guest', password='StrongPassword!123')
    resp = client.get('/admin/')
    assert resp.status_code == 302
    assert '/admin/login/' in resp['Location']


def test_data_admin_group_exists_with_expected_permissions():
    group = Group.objects.get(name=DATA_ADMIN_GROUP)
    codenames = set(group.permissions.values_list('codename', flat=True))
    assert set(DATA_ADMIN_CODENAMES).issubset(codenames)
    assert 'add_importrun' not in codenames
    assert 'change_importrun' not in codenames
    assert 'delete_importrun' not in codenames
    assert 'change_datasetstate' not in codenames


def test_data_admin_user_can_access_admin_changelist(client):
    user = User.objects.create_user(username='dataadmin', password='StrongPassword!123', is_staff=True)
    user.groups.add(Group.objects.get(name=DATA_ADMIN_GROUP))
    assert client.login(username='dataadmin', password='StrongPassword!123')
    assert client.get('/admin/recalls/recallrecord/').status_code == 200
    assert client.get('/admin/recalls/importrun/').status_code == 200
    # ImportRun is strictly read-only even for DataAdmin.
    assert client.get('/admin/recalls/importrun/add/').status_code == 403
