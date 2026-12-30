from pathlib import Path
import subprocess
import sys
import zipfile

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / 'scripts' / 'unpack_sources.py'


@pytest.mark.parametrize('bad_name', ['../escape.jpg', '/escape.jpg'])
def test_unpack_rejects_unsafe_paths(tmp_path, bad_name):
    archive = tmp_path / 'publisher.zip'
    with zipfile.ZipFile(archive, 'w') as zipped:
        zipped.writestr(bad_name, 'bad')
    destination = tmp_path / 'data'
    result = subprocess.run([sys.executable, str(SCRIPT), str(archive), '--output', str(destination)], capture_output=True)
    assert result.returncode != 0
    assert not (destination / 'publisher').exists()
    assert b'Unsafe archive member' in result.stderr


def test_unpack_preserves_publisher_files(tmp_path):
    archives = []
    for name in ('publisher-a', 'publisher-b'):
        archive = tmp_path / f'{name}.zip'
        with zipfile.ZipFile(archive, 'w') as zipped:
            zipped.writestr('TE00001/characters/U+738B/form.jpg', name)
        archives.append(archive)
    destination = tmp_path / 'data'
    subprocess.run([sys.executable, str(SCRIPT), *map(str, archives), '--output', str(destination)], check=True)
    for archive in archives:
        assert (destination / archive.stem / 'TE00001/characters/U+738B/form.jpg').read_text() == archive.stem
