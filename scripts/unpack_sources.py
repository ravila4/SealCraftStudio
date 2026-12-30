#!/usr/bin/env python3
"""Extract publisher ZIP archives into separate source directories."""

import argparse
from pathlib import Path, PurePosixPath
import stat
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def unpack(archive, output):
    output = Path(output).absolute()
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    with zipfile.ZipFile(archive) as zipped:
        members = zipped.infolist()
        for member in members:
            path = PurePosixPath(member.filename)
            if path.is_absolute() or '..' in path.parts or '\\' in member.filename or stat.S_ISLNK(member.external_attr >> 16):
                raise ValueError(f'Unsafe archive member: {member.filename}')
        with tempfile.TemporaryDirectory(dir=output.parent) as staging:
            temporary = Path(staging)
            zipped.extractall(temporary)
            temporary.rename(output)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives', type=Path, nargs='+')
    parser.add_argument('--output', type=Path, default=ROOT / 'datasets' / 'library' / 'codh')
    args = parser.parse_args()
    for archive in args.archives:
        print(unpack(archive, args.output / archive.stem))


if __name__ == '__main__':
    main()
