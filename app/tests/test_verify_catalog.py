import importlib.util
from pathlib import Path

path = Path(__file__).resolve().parents[2] / 'scripts/verify_catalog.py'
spec = importlib.util.spec_from_file_location('verify_catalog', path)


def test_comparison_resolves_old_logical_path_under_reference_root():
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    roots = {'old/crops': 'codh', 'old/vectors': 'vectors'}
    assert module.reference_path('old/crops/fixture/crop.jpg', roots) == 'codh/fixture/crop.jpg'
    assert module.reference_path('old/vectors/svg/shape.svg', roots) == 'vectors/svg/shape.svg'


def test_page_metadata_comparison_ignores_json_serialization_whitespace():
    import sqlite3
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    old = sqlite3.connect(':memory:')
    new = sqlite3.connect(':memory:')
    for connection, value in ((old, '{"row":1}'), (new, '{"row": 1}')):
        connection.execute('CREATE TABLE pages(metadata TEXT)')
        connection.execute('INSERT INTO pages VALUES (?)', (value,))
    result = module.compare_tables(old, new, 'SELECT metadata FROM pages', json_indexes=(0,))
    assert result['missing'] == result['extra'] == []


def test_reference_mapping_is_loaded_from_external_configuration(tmp_path):
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    config = tmp_path / 'compatibility.json'
    config.write_text('{"assetRoots":{"old/crops":"codh"}}')
    assert module.load_reference_roots(config) == {'old/crops': 'codh'}


def test_reference_mapping_rejects_path_outside_reference(tmp_path):
    import pytest
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    config = tmp_path / 'compatibility.json'
    config.write_text('{"assetRoots":{"old/crops":"../elsewhere"}}')
    with pytest.raises(ValueError, match='Invalid reference asset roots'):
        module.load_reference_roots(config)
