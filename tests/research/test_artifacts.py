from pathlib import Path

import pytest

from research.artifacts import list_files, load_csv, load_json


def test_csv_preserves_codes_and_empty_cells(artifact_root):
    (artifact_root / 'rows.csv').write_text(
        'batch_number,note\n0001,\n0725,NA\nO725,null\n', encoding='utf-8-sig',
    )
    result = load_csv('rows.csv')
    assert result.status == 'ok'
    assert result.data == [
        {'batch_number': '0001', 'note': ''},
        {'batch_number': '0725', 'note': 'NA'},
        {'batch_number': 'O725', 'note': 'null'},
    ]
    assert result.path == 'rows.csv'


def test_json_and_recursive_listing(artifact_root):
    directory = artifact_root / 'metrics/recall'
    directory.mkdir(parents=True)
    (directory / 'summary.json').write_text('{"rows": 7}', encoding='utf-8-sig')
    assert load_json('metrics/recall/summary.json').data == {'rows': 7}
    result = list_files('metrics')
    assert result.status == 'ok'
    assert result.data == ['metrics/recall/summary.json']


@pytest.mark.parametrize('loader,rel', [
    (load_json, 'missing.json'), (load_csv, 'missing.csv'), (list_files, 'figures'),
])
def test_missing_source_is_explicit(artifact_root, loader, rel):
    result = loader(rel)
    assert result.status == 'missing'
    assert result.path == rel and result.message


@pytest.mark.parametrize('loader,name,content', [
    (load_json, 'bad.json', b'{'),
    (load_json, 'bad.json', b'{"x": NaN}'),
    (load_json, 'bad.json', b'\xff'),
    (load_csv, 'bad.csv', b''),
    (load_csv, 'bad.csv', b'a,b\n"unterminated'),
    (load_csv, 'bad.csv', b'a,b\n1,2,3\n'),
    (load_csv, 'bad.csv', b'\xff'),
])
def test_invalid_source_does_not_raise(artifact_root, loader, name, content):
    (artifact_root / name).write_bytes(content)
    result = loader(name)
    assert result.status == 'invalid'
    assert result.data is None and result.message


@pytest.mark.parametrize('rel', ['../outside.json', '/etc/passwd', 'C:/secret.json',
                              '..\\outside.json', 'bad\x00.json'])
@pytest.mark.parametrize('loader', [load_json, load_csv, list_files])
def test_traversal_is_invalid(artifact_root, loader, rel):
    assert loader(rel).status == 'invalid'


def test_empty_directory_and_wrong_kind(artifact_root):
    (artifact_root / 'figures').mkdir()
    assert list_files('figures').status == 'missing'
    assert load_json('figures').status == 'invalid'
    (artifact_root / 'file.json').write_text('{}', encoding='utf-8')
    assert list_files('file.json').status == 'invalid'


def test_unreadable_file_returns_invalid(artifact_root, monkeypatch):
    (artifact_root / 'private.json').write_text('{}', encoding='utf-8')
    original = Path.open

    def denied(path, *args, **kwargs):
        if path.name == 'private.json':
            raise PermissionError('test denied')
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, 'open', denied)
    assert load_json('private.json').status == 'invalid'


def test_resolved_escape_is_rejected(artifact_root, tmp_path, monkeypatch):
    # Simulate link resolution on Windows without requiring symlink privileges.
    original = Path.resolve
    target = artifact_root / 'escape.json'

    def resolve(path, *args, **kwargs):
        if path == target:
            return tmp_path / 'outside.json'
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, 'resolve', resolve)
    assert load_json('escape.json').status == 'invalid'
