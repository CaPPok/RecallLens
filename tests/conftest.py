"""Shared pytest setup (TV3). Django settings come from pytest.ini (pytest-django)."""
import os

import pytest

# Tests never need the real OCR engine or a secret key from .env.
os.environ.setdefault('DJANGO_DEBUG', 'False')
os.environ.setdefault('RECALLLENS_ENGINE', 'mock')


@pytest.fixture(autouse=True)
def _clear_recall_dataset_cache():
    """Keep tests isolated from the in-process dataset cache across DB resets."""
    from recalls.repository import clear_dataset_cache

    clear_dataset_cache()
    yield
    clear_dataset_cache()
