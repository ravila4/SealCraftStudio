#!/usr/bin/env python3
"""Unpack a prepared source bundle under datasets without replacing existing files."""

import argparse
from pathlib import Path, PurePosixPath
import stat
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def unpack(archive, datasets):
    datasets = datasets.resolve()
    datasets.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as zipped, tempfile.TemporaryDirectory(dir=datasets) as temporary:
        staging = Path(temporary)
        files = []
        for member in zipped.infolist():
            path = PurePosixPath(member.filename)
            target = datasets / path
            if path.is_absolute() or '..' in path.parts or '\\' in member.filename or stat.S_ISLNK(member.external_attr >> 16):
                raise ValueError(f'Unsafe archive member: {member.filename}')
            if not target.resolve().is_relative_to(datasets):
                raise ValueError(f'Archive member escapes datasets: {member.filename}')
            if member.is_dir():
                continue
            if target.exists() or target.is_symlink():
                raise FileExistsError(target)
            files.append(path)
        zipped.extractall(staging)
        for path in files:
            destination = datasets / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            # The staging directory is on the same filesystem. Link exclusively
            # so an existing source can never be overwritten during publication.
            destination.hardlink_to(staging / path)
    return datasets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--datasets', type=Path, default=ROOT / 'datasets')
    args = parser.parse_args()
    print(unpack(args.archive, args.datasets))


if __name__ == '__main__':
    main()
