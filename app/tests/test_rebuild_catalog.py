import importlib.util
from pathlib import Path

import library
import pytest

path = Path(__file__).resolve().parents[2] / 'scripts/rebuild_catalog.py'
spec = importlib.util.spec_from_file_location('rebuild_catalog', path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_rebuild_publishes_library_compatibility(tmp_path, monkeypatch):
    datasets = tmp_path / 'datasets'
    output = datasets / 'library'
    inputs = datasets / 'library-inputs'
    (inputs / 'guxi-readings').mkdir(parents=True)
    (inputs / 'curation').mkdir()
    for name in ('visual-selections.json', 'visual-observations.json'):
        (inputs / 'curation' / name).write_text('[]')
    monkeypatch.setattr(module.subprocess, 'run', lambda *args, **kwargs: None)

    module.rebuild('python', datasets, output, 1)

    config, error = library.load_compatibility(output / 'compatibility.json')
    assert error is None
    assert config['impressionKeyPrefix'] == 'guxi-whole-impression:'
    assert config['relatedEditionWork'] == 'guxi-huibian-1994'
    assert config['origins']['codh'] == {
        'database': 'CODH',
        'dataset': 'CODH 篆書字体データセット DOI 10.20676/00000390',
        'url': 'https://codh.rois.ac.jp/tensho/',
    }
    assert config['creditChinese']['小山政紀'] == '小山政紀（編者）'
    assert config['creditChinese']['故宮博物院 (compiler); 羅福頤 (chief editor)'] == '故宮博物院（編纂）、羅福頤（主編）'
    assert config['assetRoots'] == {name: name for name in (
        'catalog', 'codh', 'corpus', 'guxi', 'luo-dictionary', 'luo-forms',
        'shizhong-pilot', 'vectors',
    )}

    monkeypatch.setattr(library, 'ASSET_ROOTS', {
        prefix: output / folder for prefix, folder in config['assetRoots'].items()
    })
    for folder in config['assetRoots']:
        crop = output / folder / 'sample.png'
        crop.parent.mkdir(parents=True, exist_ok=True)
        crop.write_bytes(b'synthetic')
        assert library.asset(f'{folder}/sample.png', {'.png'}) == crop



@pytest.mark.parametrize('detached_output', [False, True])
def test_rebuild_wires_corpus_roots(tmp_path, monkeypatch, detached_output):
    datasets = tmp_path / 'workspace' / 'datasets'
    output = tmp_path / 'output' if detached_output else datasets / 'library'
    inputs = datasets / 'library-inputs'
    (inputs / 'guxi-readings').mkdir(parents=True)
    (inputs / 'curation').mkdir()
    for name in ('visual-selections.json', 'visual-observations.json'):
        (inputs / 'curation' / name).write_text('[]')

    calls = {}

    def record(command, *, env, check):
        assert check
        calls[Path(command[1]).name] = command[2:], env

    monkeypatch.setattr(module.subprocess, 'run', record)
    module.rebuild('python', datasets, output, 1)

    expected_root = output if detached_output else datasets.parent
    manage_args, _ = calls['manage.py']
    import_args, _ = calls['import_catalog.py']
    _, inventory_env = calls['extend_inventory.py']
    assert manage_args[manage_args.index('--datasets') + 1] == str(datasets)
    assert import_args[import_args.index('--datasets') + 1] == str(datasets)
    assert import_args[import_args.index('--asset-root') + 1] == str(expected_root)
    assert inventory_env['SEALLIB_CORPUS_ASSET_ROOT'] == str(expected_root)
