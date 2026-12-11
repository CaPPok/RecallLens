"""Temporary storage for CSV files uploaded through the Admin import page (ADM-18).

Uploads live in a private temp folder per upload token, are read by the same
`importer.build_plan` as the CLI, and are deleted after confirm, cancel or TTL
(`RECALLLENS_UPLOAD_TTL_MIN`, AGENTS.md rule 10).
"""
from __future__ import annotations

import re
import secrets
import shutil
import tempfile
import time
from pathlib import Path

from django.conf import settings

from .columns import GROUP_FILES

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
SESSION_KEY = 'recalls_web_import'
_TOKEN_RE = re.compile(r'^[0-9a-f]{32}$')


def upload_root() -> Path:
    configured = getattr(settings, 'RECALLLENS_IMPORT_TMP_DIR', None)
    return Path(configured) if configured else Path(tempfile.gettempdir()) / 'recalllens_imports'


def ttl_seconds() -> int:
    return int(getattr(settings, 'RECALLLENS_UPLOAD_TTL_MIN', 15)) * 60


def purge_stale(now: float | None = None) -> int:
    """Delete upload folders older than the TTL. Returns how many were removed."""
    root = upload_root()
    if not root.is_dir():
        return 0
    limit = (now or time.time()) - ttl_seconds()
    removed = 0
    for folder in root.iterdir():
        if folder.is_dir() and _TOKEN_RE.match(folder.name) and folder.stat().st_mtime < limit:
            shutil.rmtree(folder, ignore_errors=True)
            removed += 1
    return removed


def save_uploads(files: dict) -> tuple[str, Path]:
    """Write the three uploads under their canonical file names. Returns (token, folder)."""
    token = secrets.token_hex(16)
    folder = upload_root() / token
    folder.mkdir(parents=True, exist_ok=False)
    for group, filename in GROUP_FILES:
        with open(folder / filename, 'wb') as out:
            for chunk in files[group].chunks():
                out.write(chunk)
    return token, folder


def folder_for(token: str) -> Path | None:
    """The upload folder for a token, or None if the token is malformed, expired or gone."""
    if not token or not _TOKEN_RE.match(token):
        return None
    folder = upload_root() / token
    if not folder.is_dir():
        return None
    if folder.stat().st_mtime < time.time() - ttl_seconds():
        shutil.rmtree(folder, ignore_errors=True)
        return None
    return folder


def discard(token: str) -> None:
    if token and _TOKEN_RE.match(token):
        shutil.rmtree(upload_root() / token, ignore_errors=True)


def public_message(exc: Exception, folder: Path) -> str:
    """Error text safe to show in the browser: never reveals the server temp path (audit WEB-14)."""
    text = str(exc)
    for raw in {str(folder), str(folder.resolve()), folder.as_posix(), str(upload_root())}:
        text = text.replace(raw, '<tệp tải lên>')
    return text
