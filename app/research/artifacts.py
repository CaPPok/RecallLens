"""Read-only access to research artifacts; failures are explicit result values."""
from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path, PurePosixPath
from typing import Any, Literal
import warnings

from django.conf import settings
import pandas as pd


@dataclass(frozen=True)
class ArtifactResult:
    status: Literal['ok', 'missing', 'invalid']
    data: Any
    path: str
    message: str


def resolve_path(rel: str) -> Path:
    """Resolve an artifact-relative path, rejecting traversal and escaping links."""
    if not isinstance(rel, str) or not rel or any(c in rel for c in ('\\', ':', '\x00')):
        raise ValueError('Đường dẫn artifact không hợp lệ.')
    relative = PurePosixPath(rel)
    if relative.is_absolute() or '..' in relative.parts or not relative.parts:
        raise ValueError('Đường dẫn artifact không hợp lệ.')
    root = Path(settings.RECALLLENS_ARTIFACTS_DIR).resolve()
    path = (root / relative).resolve()
    if not path.is_relative_to(root):
        raise ValueError('Đường dẫn nằm ngoài thư mục artifacts.')
    return path


def _failure(rel: str, exc: Exception) -> ArtifactResult:
    if isinstance(exc, FileNotFoundError):
        return ArtifactResult('missing', None, rel, 'Không tìm thấy tệp hoặc thư mục nguồn.')
    return ArtifactResult('invalid', None, rel, 'Không đọc được nguồn: đường dẫn, quyền truy cập hoặc định dạng không hợp lệ.')


def _reject_constant(value: str) -> None:
    raise ValueError(f'Invalid JSON constant: {value}')


def load_json(rel: str) -> ArtifactResult:
    """Read UTF-8 JSON without replacing missing or invalid data with metrics."""
    try:
        with resolve_path(rel).open(encoding='utf-8-sig') as stream:
            data = json.load(stream, parse_constant=_reject_constant)
        return ArtifactResult('ok', data, rel, 'Đã đọc tệp nguồn.')
    except (OSError, ValueError, TypeError, RecursionError) as exc:
        return _failure(rel, exc)


def load_csv(rel: str) -> ArtifactResult:
    """Read CSV into list[dict[str, str]], preserving empty cells and leading zeroes."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', pd.errors.ParserWarning)
            frame = pd.read_csv(resolve_path(rel), dtype=str, keep_default_na=False,
                                encoding='utf-8-sig', index_col=False)
        return ArtifactResult('ok', frame.to_dict('records'), rel, 'Đã đọc tệp nguồn.')
    except (OSError, ValueError, TypeError, pd.errors.ParserWarning) as exc:
        return _failure(rel, exc)


def list_files(subdir: str) -> ArtifactResult:
    """List files recursively as artifact-relative POSIX paths; exclude escaping links."""
    try:
        directory = resolve_path(subdir)
        if not directory.exists():
            raise FileNotFoundError(subdir)
        if not directory.is_dir():
            raise ValueError('Expected a directory')
        root = Path(settings.RECALLLENS_ARTIFACTS_DIR).resolve()
        files = []
        for path in directory.rglob('*'):
            if path.is_file() and path.resolve().is_relative_to(directory):
                files.append(path.relative_to(root).as_posix())
        if not files:
            return ArtifactResult('missing', [], subdir, 'Thư mục nguồn chưa có tệp.')
        return ArtifactResult('ok', sorted(files), subdir, 'Đã tìm thấy các tệp nguồn.')
    except (OSError, ValueError, TypeError) as exc:
        return _failure(subdir, exc)
