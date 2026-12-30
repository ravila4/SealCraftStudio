#!/usr/bin/env python3
"""Rebuild the Library from publisher source files and curated annotations.

The Python interpreters and native rendering tools must already be installed.
"""

import argparse
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'scripts'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-bundle', type=Path, help='Unpack a prepared source ZIP into datasets first')
    parser.add_argument('--raster-python', type=Path, default=Path(sys.executable), help='Existing Python with Pillow 13.0.0 (reference raster build uses zlib 1.2.12) for Luo and Shizhong scans')
    parser.add_argument('--image-python', type=Path, default=Path(sys.executable), help='Existing Python with OpenCV 4.13.0, NumPy 2.4.2, Pillow 12.1.1, and SciPy 1.17.1')
    parser.add_argument('--workers', type=int, default=10)
    args = parser.parse_args()
    datasets = ROOT / 'datasets'
    output = datasets / 'library'
    if output.exists():
        parser.error(f'Library output already exists: {output}. Use the individual stage scripts to resume a rebuild.')

    def run(python, script, *params):
        subprocess.run([str(python), str(SCRIPTS / script), *map(str, params)], check=True)

    if args.source_bundle:
        run(sys.executable, 'unpack_source_bundle.py', args.source_bundle)
    run(sys.executable, 'unpack_sources.py', datasets / 'codh/raw/codh-tensho-cc-by-sa.zip',
        datasets / 'codh/raw/codh-tensho-cc-by-nc-sa.zip')
    run(args.raster_python, 'build_codh_catalog.py', '--annotations', datasets / 'library-inputs/codh-source-annotations.json')
    run(args.raster_python, 'rebuild_sources.py', '--stage', 'luo')
    run(args.raster_python, 'rebuild_sources.py', '--stage', 'shizhong')
    run(args.image_python, 'rebuild_sources.py', '--stage', 'guxi', '--workers', args.workers)
    run(args.image_python, 'rebuild_catalog.py', '--workers', args.workers)
    print(output)


if __name__ == '__main__':
    main()
