#!/usr/bin/env python3
"""Build the historical Library catalog and vectors from regenerated source crops."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
CODE = ROOT / 'scripts/library_sources'


def write_compatibility(output):
    # Catalog paths are relative to the rebuilt Library, with no legacy prefixes.
    compatibility = {
        'assetRoots': {folder: folder for folder in (
            'catalog', 'codh', 'corpus', 'guxi', 'luo-dictionary', 'luo-forms',
            'shizhong-pilot', 'vectors',
        )},
        'impressionKeyPrefix': 'guxi-whole-impression:',
        'relatedEditionWork': 'guxi-huibian-1994',
        'creditChinese': {
            '小山政紀': '小山政紀（編者）',
            '故宮博物院 (compiler); 羅福頤 (chief editor)': '故宮博物院（編纂）、羅福頤（主編）',
        },
        'origins': {
            'codh': {
                'database': 'CODH',
                'dataset': 'CODH 篆書字体データセット DOI 10.20676/00000390',
                'url': 'https://codh.rois.ac.jp/tensho/',
            },
        },
    }
    (output / 'compatibility.json').write_text(
        json.dumps(compatibility, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )


def rebuild(python, datasets, output, workers):
    inputs = datasets / 'library-inputs'
    # Keep checkout-relative provenance when the output shares the dataset parent.
    asset_root = datasets.parent if output.is_relative_to(datasets.parent) else output
    env = {**os.environ, 'SEALLIB_BUILD_DIR': str(output), 'SEALLIB_DATASETS': str(datasets),
           'SEALLIB_CORPUS_ASSET_ROOT': str(asset_root), 'PYTHONPATH': str(CODE / 'vectors')}
    for folder in ('corpus', 'catalog', 'vectors/review', 'vectors/remediation'):
        (output / folder).mkdir(parents=True, exist_ok=True)

    def run(script, *args):
        subprocess.run([str(python), str(script), *map(str, args)], env=env, check=True)

    corpus = output / 'corpus/seallib.sqlite'
    if not corpus.exists():
        run(ROOT / 'corpus/manage.py', '--db', corpus, '--datasets', datasets, 'init')
    guxi = output / 'guxi/catalog'
    shutil.copytree(inputs / 'guxi-readings', guxi / 'readings', dirs_exist_ok=True)
    run(ROOT / 'corpus/import_catalog.py', '--db', corpus, '--catalog', guxi,
        '--datasets', datasets, '--asset-root', asset_root,
        '--source-pdf', datasets / 'guxi-huibian-1994/raw/guxi-huibian-1994.pdf',
        '--curation', inputs / 'curation/guxi-corpus.json')

    vectors = CODE / 'vectors'
    run(vectors / 'workflow.py', 'inventory')
    run(vectors / 'workflow.py', 'run', workers)
    run(vectors / 'extend_inventory.py')
    run(vectors / 'refine.py', workers)
    run(vectors / 'trace_legacy.py')
    run(vectors / 'reuse.py')
    run(vectors / 'quality_pass.py')
    run(vectors / 'visual_selections.py')

    rem = vectors / 'remediation'
    run(rem / 'recover.py', 'inventory')
    run(rem / 'recover.py', 'run', workers)
    run(rem / 'replay_reviews.py')
    run(rem / 'select_recoveries.py')
    run(rem / 'render_pages.py')
    run(rem / 'recover_guxi.py')
    run(rem / 'guxi_quality.py')
    run(rem / 'prepare_guxi_repairs.py')
    run(rem / 'guxi_new_variants.py')
    run(rem / 'split_variants.py')
    run(rem / 'finalize_guxi.py')
    run(rem / 'attribution.py')
    run(rem / 'finalize.py')

    catalog = CODE / 'catalog'
    run(catalog / 'improve.py', workers)
    run(catalog / 'improve.py', 'round', workers)
    for name in ('visual-selections.json', 'visual-observations.json'):
        shutil.copyfile(inputs / 'curation' / name, output / 'catalog' / name)
    selections = json.loads((output / 'catalog/visual-selections.json').read_text())
    for selection in selections:
        variant = selection['variant']
        path = output / variant['svg']
        with path.open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        if variant.get('sha256') and digest != variant['sha256']:
            raise ValueError(f'Selected render does not match curated source geometry: {path}')
    run(catalog / 'slice_adapter.py', 'build')
    run(catalog / 'build_work_catalog.py')

    write_compatibility(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--datasets', type=Path, default=ROOT / 'datasets')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--python', type=Path, default=Path(sys.executable), help='Existing interpreter with OpenCV, NumPy, Pillow and SciPy')
    parser.add_argument('--workers', type=int, default=10)
    args = parser.parse_args()
    datasets = args.datasets.resolve()
    rebuild(args.python, datasets, (args.output or datasets / 'library').resolve(), args.workers)


if __name__ == '__main__':
    main()
