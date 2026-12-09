"""Shared pytest setup (TV3). Django settings come from pytest.ini (pytest-django)."""
import os

# Tests never need the real OCR engine or a secret key from .env.
os.environ.setdefault('DJANGO_DEBUG', 'False')
os.environ.setdefault('RECALLLENS_ENGINE', 'mock')
