#!/usr/bin/env python3
"""Verify rebuilt catalog identities, source evidence and rendered assets against a reference."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import sqlite3
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
def load_reference_roots(path):
    config = json.loads(path.read_text())
    roots = config.get('assetRoots') if isinstance(config, dict) else None
    if not isinstance(roots, dict) or not roots or not all(
        isinstance(value, str) and Path(value).parts and not Path(value).is_absolute()
        and '..' not in Path(value).parts and '\0' not in value
        for pair in roots.items() for value in pair
    ):
        raise ValueError('Invalid reference asset roots')
    return roots


def reference_path(value, roots):
    if value is None:
        return None
    for prefix, folder in roots.items():
        if value.startswith(prefix + '/'):
            suffix = Path(value.removeprefix(prefix + '/'))
            if suffix.parts and not suffix.is_absolute() and '..' not in suffix.parts:
                return (Path(folder) / suffix).as_posix()
    raise ValueError(f'Unknown reference path: {value}')


def readonly(path):
    return sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def geometry(path):
    root = ET.parse(path).getroot()
    views = tuple(float(value) for value in root.get('viewBox', '').split())
    return views, tuple((node.get('d'), node.get('fill-rule')) for node in root.iter('{http://www.w3.org/2000/svg}path'))


def compare_files(source, target, files):
    def compare(path):
        old, new = source / path, target / path
        if not old.is_file() or not new.is_file():
            return path, 'missing_reference' if not old.is_file() else 'missing_rebuilt'
        if sha(old) == sha(new):
            return path, 'identical'
        if old.suffix == '.svg' and geometry(old) == geometry(new):
            return path, 'equivalent_svg_geometry'
        return path, 'different'
    results = {}
    with ThreadPoolExecutor(max_workers=12) as pool:
        for path, status in pool.map(compare, sorted(files)):
            results.setdefault(status, []).append(path)
    return {key: len(value) if key == 'identical' else value for key, value in results.items()}


def table_rows(db, sql, path_indexes=(), json_indexes=(), roots=None):
    rows = set()
    for item in db.execute(sql):
        row = list(item)
        for index in path_indexes:
            row[index] = reference_path(row[index], roots)
        for index in json_indexes:
            row[index] = json.dumps(json.loads(row[index]), sort_keys=True, ensure_ascii=False)
        rows.add(tuple(row))
    return rows


def compare_tables(old, new, sql, path_indexes=(), json_indexes=(), roots=None):
    original = table_rows(old, sql, path_indexes, json_indexes, roots)
    rebuilt = table_rows(new, sql, json_indexes=json_indexes)
    return {'reference_count': len(original), 'rebuilt_count': len(rebuilt),
            'missing': sorted(original - rebuilt, key=str), 'extra': sorted(rebuilt - original, key=str)}


def verify(reference, data, backup, roots):
    results = {}
    with readonly(backup / 'catalog/slice.sqlite') as old, readonly(data / 'catalog/slice.sqlite') as new:
        for name, sql, paths in (
            ('records', 'SELECT record_key,origin,source_record_id,form_id,source_id,role,reading,reading_evidence,crop_path,page_id,available FROM records', (8,)),
            ('claims', 'SELECT record_key,reading,evidence FROM claims', ()),
            ('forms', 'SELECT form_id,source_image_sha256,baseline_svg,preferred_svg,method,quality_status,flags FROM forms', (2, 3)),
            ('render_options', 'SELECT form_id,method,svg,scope_record_id,quality_status FROM render_options', (2,)),
            ('record_render', 'SELECT record_key,svg,method FROM record_render', (1,)),
            ('source_rights', 'SELECT id,rights FROM sources', ()),
            ('source_pages', 'SELECT source_id,page_id,local_page_path,metadata FROM source_pages', (2,)),
        ):
            results[name] = compare_tables(old, new, sql, paths, (3,) if name == 'source_pages' else (), roots)
        files = {reference_path(row[0], roots) for sql in ('SELECT crop_path FROM records', 'SELECT baseline_svg FROM forms',
            'SELECT preferred_svg FROM forms WHERE preferred_svg IS NOT NULL', 'SELECT svg FROM render_options',
            'SELECT svg FROM record_render') for row in old.execute(sql) if row[0] is not None}
        results['files'] = compare_files(reference, data, files)
    with readonly(backup / 'corpus/seallib.sqlite') as old, readonly(data / 'corpus/seallib.sqlite') as new:
        for name, sql in (
            ('impressions', 'SELECT i.id,l.locator_key,i.primary_asset_id FROM seal_impressions i JOIN source_locations l ON l.id=i.source_location_id'),
            ('transcriptions', 'SELECT id,impression_id,text,verification_status FROM seal_transcriptions'),
            ('corpus_assets', 'SELECT id,source_location_id,role,sha256,width_px,height_px FROM assets'),
        ):
            results[name] = compare_tables(old, new, sql)
    with readonly(backup / 'source_catalog.sqlite') as old, readonly(data / 'source_catalog.sqlite') as new:
        for name, sql in (
            ('work_sources', 'SELECT source_id,work_id,title,title_english,work_credit,credit_english,publication_date,date_note,holder,holder_english,source_url,source_scope FROM work_sources'),
            ('inscriptions', 'SELECT transcription_id,record_key,impression_id,original,english,uncertainty,verification_status FROM full_inscriptions'),
        ):
            results[name] = compare_tables(old, new, sql)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference', type=Path, default=ROOT / 'datasets/runtime')
    parser.add_argument('--data', type=Path, default=ROOT / 'datasets/library')
    parser.add_argument('--backup', type=Path, required=True)
    parser.add_argument('--reference-config', type=Path, help='External compatibility.json mapping for the reference catalog')
    args = parser.parse_args()
    roots = load_reference_roots(args.reference_config or args.reference / 'compatibility.json')
    results = verify(args.reference, args.data, args.backup, roots)
    report = args.data / 'catalog-verification.json'
    report.write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n')
    failed = False
    for key, value in results.items():
        if key == 'files':
            summary = {status: count if isinstance(count, int) else len(count) for status, count in value.items()}
            failed |= bool(value.get('missing_reference') or value.get('missing_rebuilt') or value.get('different'))
        else:
            summary = {**value, 'missing': len(value['missing']), 'extra': len(value['extra'])}
            failed |= bool(value['missing'] or value['extra'])
        print(key, summary)
    print(report)
    return int(failed)


if __name__ == '__main__':
    raise SystemExit(main())
