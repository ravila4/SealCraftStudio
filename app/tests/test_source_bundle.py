from pathlib import Path
import subprocess
import sys
import zipfile

SCRIPT = Path(__file__).resolve().parents[2] / 'scripts' / 'unpack_source_bundle.py'


def test_bundle_unpacks_into_datasets_without_overwriting_sources(tmp_path):
    archive = tmp_path / 'source.zip'
    with zipfile.ZipFile(archive, 'w') as bundle:
        bundle.writestr('codh/raw/source.zip', b'publisher archive')
        bundle.writestr('library-inputs/luo/selections.txt', b'curated input')
    datasets = tmp_path / 'datasets'
    datasets.mkdir()
    subprocess.run([sys.executable, str(SCRIPT), str(archive), '--datasets', str(datasets)], check=True)
    assert (datasets / 'codh/raw/source.zip').read_bytes() == b'publisher archive'
    assert (datasets / 'library-inputs/luo/selections.txt').read_bytes() == b'curated input'
    second = subprocess.run([sys.executable, str(SCRIPT), str(archive), '--datasets', str(datasets)], capture_output=True)
    assert second.returncode != 0
    assert (datasets / 'codh/raw/source.zip').read_bytes() == b'publisher archive'


def test_pack_source_bundle_excludes_generated_library_and_backups(tmp_path, monkeypatch):
    import importlib.util
    path = SCRIPT.with_name('pack_source_bundle.py')
    spec = importlib.util.spec_from_file_location('source_pack', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, 'SOURCES', ('codh/raw/source.zip',))
    monkeypatch.setattr(module, 'REQUIRED_INPUTS', ('selections.json',))
    datasets = tmp_path / 'datasets'
    expected = {'codh/raw/source.zip', 'codh/raw/manifest.json', 'library-inputs/selections.json'}
    for name in expected | {'library/catalog/slice.sqlite', 'library-backup-old/catalog/slice.sqlite'}:
        file = datasets / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(name)
    archive = tmp_path / 'source.zip'
    module.pack(datasets, archive)
    with zipfile.ZipFile(archive) as zipped:
        assert set(zipped.namelist()) == expected


def test_pack_rejects_missing_curated_inputs(tmp_path, monkeypatch):
    import importlib.util
    import pytest
    path = SCRIPT.with_name('pack_source_bundle.py')
    spec = importlib.util.spec_from_file_location('source_pack', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, 'SOURCES', ())
    datasets = tmp_path / 'datasets'
    datasets.mkdir()
    with pytest.raises(ValueError, match='Missing or invalid source input'):
        module.pack(datasets, tmp_path / 'source.zip')
    assert not (tmp_path / 'source.zip').exists()
