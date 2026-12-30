import importlib.util
from pathlib import Path

path = Path(__file__).resolve().parents[2] / 'scripts/verify_library.py'
spec = importlib.util.spec_from_file_location('verify_library', path)


def test_comparison_identifies_missing_extra_and_changed_segments():
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    reference = [{'id': 'unchanged', 'box': [0, 0, 10, 10]},
                 {'id': 'missing', 'box': [0, 0, 10, 10]},
                 {'id': 'changed', 'box': [0, 0, 10, 10]}]
    rebuilt = [{'id': 'unchanged', 'box': [0, 0, 10, 10]},
               {'id': 'extra', 'box': [0, 0, 10, 10]},
               {'id': 'changed', 'box': [0, 0, 11, 10]}]
    result = module.compare(reference, rebuilt, 'id', ('box',))
    assert result['missing'] == ['missing']
    assert result['extra'] == ['extra']
    assert result['differences'] == [{'id': 'changed', 'fields': ['box']}]
