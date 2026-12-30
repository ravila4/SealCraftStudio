#!/usr/bin/env python3
"""Regenerate extracted glyphs and segmented impressions from original source scans."""

import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'scripts/library_sources'


def run(python, script, env, *args):
    subprocess.run([str(python), str(script), *map(str, args)], env=env, check=True)


def setup_env(output, datasets):
    output.mkdir(parents=True, exist_ok=True)
    return {**os.environ, 'SEALLIB_BUILD_DIR': str(output), 'SEALLIB_DATASETS': str(datasets)}


def luo(python, datasets, output, inputs):
    stage = output / 'luo-dictionary'
    env = setup_env(stage, datasets)
    source = SCRIPTS / 'luo'
    shutil.copyfile(inputs / 'luo/selections.txt', stage / 'selections.txt')
    run(python, source / 'layout.py', env)
    run(python, source / 'build.py', env)

    expanded = output / 'luo-forms'
    env = setup_env(expanded, datasets)
    shutil.copytree(stage / 'pilot', expanded / 'pilot')
    (expanded / 'inputs').mkdir()
    for name in ('catalog.jsonl', 'columns.jsonl', 'pending.jsonl', 'spacing-test.jsonl'):
        shutil.copyfile(stage / 'pilot' / name, expanded / 'inputs' / name)
    shutil.copyfile(stage / 'survey/layout.jsonl', expanded / 'inputs/layout.jsonl')
    for name in ('holdout.txt', 'extra.txt', 'heads.txt', 'margins.txt', 'marks.txt',
                 'split.json', 'extension.txt', 'review_template.html'):
        shutil.copyfile(inputs / 'luo' / name, expanded / name)
    (expanded / 'review').mkdir()
    run(python, source / 'segment.py', env)
    expected_model = (inputs / 'luo/model.sha256').read_text().strip()
    if hashlib.sha256((expanded / 'model.json').read_bytes()).hexdigest() != expected_model:
        raise ValueError('Rebuilt segmentation model differs from the reference training run')
    run(python, source / 'queue_pass.py', env)
    run(python, source / 'expand.py', env)
    run(python, source / 'sections.py', env)
    run(python, source / 'review_ui.py', env)
    run(python, source / 'materialize.py', env)


def shizhong(python, datasets, output):
    stage = output / 'shizhong-pilot'
    env = setup_env(stage, datasets)
    for name in ('pages', 'crops', 'overlays'):
        (stage / name).mkdir(exist_ok=True)
    for volume, page in ((1, 8), (1, 35), (50, 20), (50, 50)):
        pdf = datasets / 'shizhong-shanfang-yinju-1883/raw' / f'shizhong-shanfang-yinju-1883-vol-{volume:03}.pdf'
        target = stage / 'pages' / f'v{volume:03}-{page:02}'
        subprocess.run(['pdftoppm', '-r', '300', '-f', str(page), '-l', str(page),
                        '-png', '-singlefile', str(pdf), str(target)], check=True)
    run(python, SCRIPTS / 'shizhong/build.py', env)



def page_shards(pages, workers):
    return [pages[offset::workers] for offset in range(workers) if pages[offset::workers]]


def check_guxi_coverage(manifest, expected):
    return set(manifest['pages_remaining']) == set(expected)


def guxi(python, datasets, output, pages, workers):
    source = datasets / 'guxi-huibian-1994'
    script = ROOT / 'datasets/guxi-huibian-1994/extract_seals.py'
    destination = output / 'guxi/catalog'
    command = [str(python), str(script), '--pdf', str(source / 'raw/guxi-huibian-1994.pdf'),
               '--out', str(destination)]
    env = {**os.environ, 'OMP_THREAD_LIMIT': '1'}
    if pages:
        run(python, script, env, *command[2:], '--pages', pages)
        return
    if not (destination / 'source.json').exists():
        subprocess.run([*command, '--pages', '23'], env=env, check=True)
    pending = [page for page in range(23, 542) if not (destination / 'pages' / f'{page:04}').is_dir()]
    def extract(shard):
        return subprocess.run([*command, '--pages', ','.join(map(str, shard))], env=env).returncode
    with ThreadPoolExecutor(max_workers=workers) as pool:
        statuses = list(pool.map(extract, page_shards(pending, workers)))
    subprocess.run([*command, '--index-only', '--verify'], env=env, check=True)
    manifest = json.loads((destination / 'catalog.json').read_text())
    expected = json.loads((datasets / 'library-inputs/guxi-expected-failures.json').read_text())
    if not check_guxi_coverage(manifest, expected):
        raise SystemExit(f'Unexpected page coverage: {manifest["pages_remaining"]}')
    if any(statuses):
        print(f'Expected pages awaiting source recovery: {expected}')

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--datasets', type=Path, default=ROOT / 'datasets')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--stage', choices=['luo', 'shizhong', 'guxi'], required=True)
    parser.add_argument('--python', type=Path, default=Path(sys.executable), help='Existing interpreter with source-stage dependencies')
    parser.add_argument('--pages', help='Guxi PDF page range, default all plates')
    parser.add_argument('--workers', type=int, choices=range(1, 33), default=1)
    args = parser.parse_args()
    datasets = args.datasets.resolve()
    output = (args.output or datasets / 'library').resolve()
    if args.stage == 'luo':
        luo(args.python, datasets, output, datasets / 'library-inputs')
    elif args.stage == 'shizhong':
        shizhong(args.python, datasets, output)
    else:
        guxi(args.python, datasets, output, args.pages, args.workers)


if __name__ == '__main__':
    main()
