"""T3.02 skeleton smoke test: main pages answer without a server error."""
import pytest


@pytest.mark.django_db
@pytest.mark.parametrize('url', ['/', '/research/', '/admin/login/'])
def test_page_returns_200(client, url):
    assert client.get(url).status_code == 200


def test_settings_paths_and_locale(settings):
    assert settings.LANGUAGE_CODE == 'vi'
    assert settings.TIME_ZONE == 'Asia/Ho_Chi_Minh'
    assert settings.REPO_ROOT == settings.BASE_DIR.parent
    assert (settings.REPO_ROOT / 'src').is_dir()  # `import src...` resolves from REPO_ROOT
    assert settings.RECALLLENS_DATASET in ('csv', 'db')
