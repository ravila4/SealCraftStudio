#!/usr/bin/env python3
"""Package publisher archives, source PDFs, and curated rebuild inputs."""

import argparse
from pathlib import Path
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SOURCES = (
    'codh/raw/codh-tensho-cc-by-sa.zip',
    'codh/raw/codh-tensho-cc-by-nc-sa.zip',
    'guxi-huibian-1994/raw/guxi-huibian-1994.pdf',
    'luo-fuyi-1930/raw/luo-fuyi-1930-vol-01.pdf',
    'luo-fuyi-1930/raw/luo-fuyi-1930-vol-02.pdf',
    'shizhong-shanfang-yinju-1883/raw/shizhong-shanfang-yinju-1883-vol-001.pdf',
    'shizhong-shanfang-yinju-1883/raw/shizhong-shanfang-yinju-1883-vol-050.pdf',
)

REQUIRED_INPUTS = (
    'codh-source-annotations.json', 'guxi-expected-failures.json',
    'curation/guxi-corpus.json', 'curation/guxi-selections.json',
    'curation/remediation-reviews.json', 'curation/visual-selections.json',
    'curation/visual-observations.json', 'curation/works.json',
    'curation/translations.json', 'curation/whole-inscriptions.json',
    'shizhong/records.json', 'luo/bibliography.json',
    'curation/legacy-trace-ids.json', 'curation/vector-threshold-selections.json',
    'curation/reported-blob.json', 'luo/selections.txt', 'luo/model.sha256', 'luo/holdout.txt', 'luo/extra.txt',
    'luo/heads.txt', 'luo/margins.txt', 'luo/marks.txt', 'luo/split.json',
    'luo/extension.txt', 'luo/review_template.html', 'guxi-readings/observations.json',
)


def pack(datasets, archive):
    datasets = datasets.resolve()
    archive = archive.absolute()
    if archive.exists() or archive.is_symlink():
        raise FileExistsError(archive)
    files = [datasets / name for name in SOURCES]
    files.extend(sorted(datasets.glob('*/raw/manifest.json')))
    inputs = datasets / 'library-inputs'
    files.extend(inputs / name for name in REQUIRED_INPUTS)
    files.extend(sorted(path for path in (inputs / 'guxi-readings').rglob('*') if path.is_file() and path not in files))
    for path in files:
        if not path.is_file() or not path.resolve().is_relative_to(datasets):
            raise ValueError(f'Missing or invalid source input: {path}')
    archive.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=archive.parent) as staging:
        temporary = Path(staging) / archive.name
        with zipfile.ZipFile(temporary, 'w', compression=zipfile.ZIP_STORED) as zipped:
            for path in files:
                zipped.write(path, path.relative_to(datasets).as_posix())
        archive.hardlink_to(temporary)
    return archive


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--datasets', type=Path, default=ROOT / 'datasets')
    args = parser.parse_args()
    print(pack(args.datasets, args.archive))


if __name__ == '__main__':
    main()
