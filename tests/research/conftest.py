"""Research tests isolate artifacts; no writes to the research snapshot."""
import pytest


@pytest.fixture
def artifact_root(tmp_path, settings):
    root = tmp_path / 'artifacts'
    root.mkdir()
    settings.RECALLLENS_ARTIFACTS_DIR = root
    return root
