#!/usr/bin/env python3
"""Initialize and inspect the local SealCraft SQLite corpus (stdlib only)."""

import argparse
import hashlib
import json
import sqlite3
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / 'corpus' / 'seallib.sqlite'
SCHEMA = Path(__file__).with_name('schema.sql')

# Editorially identified works, not individual physical seals or glyphs.
WORKS = {
    'codh-tensho': ('CODH 篆書字体データセット', 'Center for Open Data in the Humanities'),
    'guxi-wenzizheng': ('古璽文字徵', '羅福頤'),
    'hanyin-wenzizheng': ('漢印文字徵', '羅福頤'),
    'guxi-huibian': ('古璽匯編', '故宮博物院; 羅福頤'),
    'shizhong-shanfang-yinju': ('十鐘山房印舉', '陳介祺'),
    'niaochong-zhuan-dajian': ('鳥蟲篆大鑑', '徐谷甫'),
    'chinese-seals-sun': ('The History and Art of Chinese Seals', '孫慰祖 / Sun Weizu'),
    'chinese-seals-lai': ('Chinese Seals', 'T. C. Lai'),
}

# These supplement the original local manifests without altering them.
# Archive and volume rights are tracked independently of source-level notes.
# No eligibility for publication is inferred.
SOURCES = {
    'codh': dict(title='CODH 篆書字体データセット', year=2022, edition='Version 2.0 (August 2022)',
                 role='glyph-corpus', works=['codh-tensho'], institution='CODH',
                 url='https://codh.rois.ac.jp/tensho/book/',
                 rights='Mixed CC BY-SA and CC BY-NC-SA archives; preserve file-level licenses and source-book attribution.'),
    'luo-fuyi-1930': dict(title='古璽文字徵 / 漢印文字徵', year=1930, edition='1930 edition, eight physical volumes',
                          role='glyph-dictionary', works=['guxi-wenzizheng', 'hanyin-wenzizheng'],
                          institution='國立臺灣大學圖書館',
                          url='https://commons.wikimedia.org/wiki/Commons:Library_back_up_project/file_list/Taiwan_eBook/06',
                          rights='Retain Commons volume-level rights metadata and confirm reuse terms.'),
    'guxi-huibian-1994': dict(title='古璽匯編', year=1994, edition='1994 printing of 1981 edition',
                               role='historical-seal-corpus', works=['guxi-huibian']),
    'shizhong-shanfang-yinju-1883': dict(title='十鐘山房印舉', year=1883, edition='1883 鈐印本',
                                        role='historical-seal-corpus', works=['shizhong-shanfang-yinju'],
                                        institution='中國國家圖書館',
                                        rights='Retain Commons volume-level rights metadata and confirm reuse terms.'),
    'shizhong-shanfang-yinju-1922-hkust': dict(title='十鐘山房印舉', year=1922, edition='涵芬樓輯本',
                                             role='historical-seal-corpus', works=['shizhong-shanfang-yinju'],
                                             institution='Hong Kong University of Science and Technology Library',
                                             rights='Publicly linked scans; republication and derivative-use permissions not verified.'),
    'shizhong-shanfang-yinju-1985': dict(title='十鐘山房印舉', year=1985, edition='1985 facsimile of 1922 涵芬樓 edition',
                                        role='historical-seal-corpus', works=['shizhong-shanfang-yinju']),
    'niaochong-zhuan-dajian-2014': dict(title='鳥蟲篆大鑑', year=2014, edition='2014 first edition',
                                       role='seal-and-glyph-corpus', works=['niaochong-zhuan-dajian']),
    'chinese-seals-sun-2010': dict(title='The History and Art of Chinese Seals', year=2010, edition='2010 first English edition',
                                   role='educational-reference', works=['chinese-seals-sun']),
    'chinese-seals-lai-1983': dict(title='Chinese Seals', year=1983, edition='1983 revised edition',
                                   role='educational-reference', works=['chinese-seals-lai']),
}


def json_text(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def connect(path, *, create=False):
    path = Path(path).resolve()
    if create:
        path.parent.mkdir(parents=True, exist_ok=True)
    elif not path.is_file():
        raise FileNotFoundError(f'Database not found: {path}; run init first.')
    conn = sqlite3.connect(path, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON')
    return conn


def initialize(conn):
    sql = SCHEMA.read_text(encoding='utf-8')
    try:
        conn.executescript('BEGIN IMMEDIATE;\n' + sql + '\nCOMMIT;')
    except BaseException:
        conn.rollback()
        raise


def source_manifest(datasets, slug):
    if slug == 'codh':
        return {'version': '2.0', 'dataset_doi': '10.20676/00000390',
                'reported_glyphs': 181084, 'reported_character_identities': 13213,
                'reported_source_works': 12}, [
            {'filename': 'codh-tensho-cc-by-sa.zip', 'license_label': 'CC BY-SA'},
            {'filename': 'codh-tensho-cc-by-nc-sa.zip', 'license_label': 'CC BY-NC-SA'},
        ]
    path = datasets / slug / 'raw' / 'manifest.json'
    manifest = json.loads(path.read_text(encoding='utf-8'))
    rows = manifest.get('volumes', manifest.get('files'))
    if not isinstance(rows, list) or not rows:
        raise RuntimeError(f'No file entries in {path}')
    expected = manifest.get('expected_volumes')
    if expected is not None and sorted(row['volume'] for row in rows) != list(range(1, expected + 1)):
        raise RuntimeError(f'Incomplete or duplicate volume metadata in {path}')
    return {k: v for k, v in manifest.items() if k not in ('files', 'volumes')}, rows


def inspect_file(path, entry):
    if not path.is_file():
        partial = path.with_suffix(path.suffix + '.part')
        return ('partial', partial.stat().st_size, None) if partial.is_file() else ('missing', None, None)
    expected = entry.get('bytes')
    sha1_expected = entry.get('sha1')
    sha256_expected = entry.get('sha256')
    size = path.stat().st_size
    if expected is not None and size != expected:
        return 'invalid', size, None
    if path.suffix.lower() == '.zip' and not zipfile.is_zipfile(path):
        return 'invalid', size, None
    sha1 = hashlib.sha1() if sha1_expected else None
    sha256 = hashlib.sha256()
    observed = 0
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            observed += len(chunk)
            sha256.update(chunk)
            if sha1:
                sha1.update(chunk)
    digest = sha256.hexdigest()
    good = (observed == size and (not sha1_expected or sha1.hexdigest() == sha1_expected.lower())
            and (not sha256_expected or digest == sha256_expected.lower()))
    # A local digest identifies bytes, but without an expected digest the
    # file is present rather than independently checksum-verified.
    status = ('verified' if sha1_expected or sha256_expected else 'present') if good else 'invalid'
    return status, observed, digest


def upsert(conn, table, values, conflict):
    # All column/table names originate from this module, never manifest text.
    names = list(values)
    update = [name for name in names if name not in conflict]
    clause = ', '.join(f'{name}=excluded.{name}' for name in update)
    conn.execute(f'INSERT INTO {table} ({", ".join(names)}) VALUES ({", ".join("?" for _ in names)}) '
                 f'ON CONFLICT ({", ".join(conflict)}) DO UPDATE SET {clause}', tuple(values.values()))


def sync_sources(conn, root=ROOT, *, datasets=None):
    datasets = datasets if datasets is not None else root / 'datasets'
    checked = datetime.now(timezone.utc).isoformat()
    with conn:
        for slug, (title, creator) in WORKS.items():
            upsert(conn, 'works', dict(slug=slug, title=title, creator=creator), ('slug',))
        work_ids = {row['slug']: row['id'] for row in conn.execute('SELECT id,slug FROM works')}
        for slug, source in SOURCES.items():
            metadata, entries = source_manifest(datasets, slug)
            creator = metadata.get('author') or metadata.get('creator') or '; '.join(
                WORKS[key][1] for key in dict.fromkeys(source['works']))
            upsert(conn, 'sources', dict(slug=slug, title=source['title'], edition_year=source['year'],
                edition=metadata.get('edition', source['edition']), creator=creator, role=source['role'],
                holding_institution=source.get('institution') or metadata.get('holding_library') or metadata.get('source'),
                catalog_url=metadata.get('catalog_url') or source.get('url'),
                rights_note=source.get('rights') or metadata.get('rights_status') or 'Reuse terms not verified.',
                metadata_json=json_text({'manifest': metadata, 'dataset_folder': f'datasets/{slug}'})), ('slug',))
            source_id = conn.execute('SELECT id FROM sources WHERE slug=?', (slug,)).fetchone()['id']
            for work in source['works']:
                conn.execute('INSERT OR IGNORE INTO source_works VALUES (?,?)', (source_id, work_ids[work]))
            seen = set()
            for entry in entries:
                name = entry['filename']
                if not name or name in ('.', '..') or Path(name).name != name or '\\' in name or name in seen:
                    raise RuntimeError(f'Unsafe or duplicate source filename: {name!r}')
                seen.add(name)
                source_path = Path(slug) / 'raw' / name
                local = datasets / source_path
                status, observed_bytes, observed_sha256 = inspect_file(local, entry)
                license_label = entry.get('license_label') or entry.get('rights_metadata', {}).get('LicenseShortName', {}).get('value')
                upsert(conn, 'source_files', dict(source_id=source_id, filename=name,
                    volume_label=str(entry['volume']) if 'volume' in entry else None,
                    external_id=entry.get('source_id'), source_url=entry.get('url'),
                    local_path=(Path('datasets') / source_path).as_posix(), page_count=entry.get('pdf_pages'),
                    expected_bytes=entry.get('bytes'), expected_sha1=entry.get('sha1'), expected_sha256=entry.get('sha256'),
                    observed_bytes=observed_bytes, observed_sha256=observed_sha256, status=status,
                    license_label=license_label, metadata_json=json_text(entry), checked_at=checked), ('source_id', 'filename'))
            print(f'Catalogued {slug}: {len(entries)} file records', flush=True)


def print_inventory(conn):
    print(f'{"Dataset":<40} {"Verified":>8} {"Present":>8} {"Partial":>8} {"Missing":>8} {"Invalid":>8} {"Total":>8}')
    for row in conn.execute('SELECT * FROM source_inventory ORDER BY slug'):
        print(f'{row["slug"]:<40} {row["verified"]:>8} {row["present"]:>8} {row["partial"]:>8} '
              f'{row["missing"]:>8} {row["invalid"]:>8} {row["files"]:>8}')
    print('Inventory is a snapshot; run sync-sources after new downloads.')


def check(conn):
    integrity = [row[0] for row in conn.execute('PRAGMA integrity_check')]
    violations = list(conn.execute('PRAGMA foreign_key_check'))
    if integrity != ['ok'] or violations:
        raise RuntimeError(f'Integrity check: {integrity}; foreign key violations: {len(violations)}')
    print('SQLite integrity and foreign-key checks passed.')
    for table in ('sources', 'source_files', 'characters', 'glyphs', 'seals', 'seal_impressions', 'assets', 'asset_embeddings'):
        count = conn.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]
        print(f'{table}: {count}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, default=DEFAULT_DB, help='SQLite database path')
    parser.add_argument('--datasets', type=Path, default=ROOT / 'datasets', help='Directory containing source manifests and files')
    parser.add_argument('command', choices=('init', 'sync-sources', 'inventory', 'check'))
    args = parser.parse_args()
    if sqlite3.sqlite_version_info < (3, 38, 0):
        parser.exit(1, 'SQLite 3.38 or newer is required (STRICT tables and JSON functions).\n')
    try:
        conn = connect(args.db, create=args.command == 'init')
        try:
            if args.command == 'init':
                conn.execute('PRAGMA journal_mode = WAL')
                initialize(conn)
                sync_sources(conn, datasets=args.datasets)
                check(conn)
            elif args.command == 'sync-sources':
                initialize(conn)
                sync_sources(conn, datasets=args.datasets)
                print_inventory(conn)
            elif args.command == 'inventory':
                print_inventory(conn)
            else:
                check(conn)
        finally:
            conn.close()
    except (OSError, ValueError, sqlite3.Error, RuntimeError) as exc:
        parser.exit(1, f'Error: {exc}\n')


if __name__ == '__main__':
    main()
