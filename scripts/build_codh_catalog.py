#!/usr/bin/env python3
"""Index CODH's original crop files, coordinate CSVs and source metadata."""

import argparse
from collections import defaultdict
import csv
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import tempfile

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
FILE_NAME = re.compile(r'(U\+[0-9A-F]+)_(TE\d+_\d+_\d+)_X(\d+)_Y(\d+)\.jpg', re.IGNORECASE)
SCHEMA = '''
CREATE TABLE sources(source_id TEXT PRIMARY KEY, license TEXT, archive TEXT,
 member_root TEXT, note_path TEXT, note_text TEXT, title TEXT, creator_credit TEXT,
 artist_credit TEXT, work_date_statement TEXT, edition_date_statement TEXT,
 reproduction_date_statement TEXT, holding_institution TEXT, image_provider TEXT,
 interpretation TEXT, bibliography_json TEXT, auxiliary_json TEXT);
CREATE TABLE pages(source_id TEXT, image_id TEXT, local_page_path TEXT,
 source_rows_json TEXT, PRIMARY KEY(source_id,image_id));
CREATE TABLE assets(asset_id TEXT PRIMARY KEY, source_id TEXT, archive_member TEXT,
 path TEXT UNIQUE, sha256 TEXT, bytes INTEGER, width_px INTEGER, height_px INTEGER,
 label_raw TEXT, outer_label_raw TEXT, character TEXT, image_id TEXT, x INTEGER,
 y INTEGER, association TEXT, label_status TEXT, dimension_status TEXT,
 UNIQUE(source_id,archive_member));
CREATE TABLE coordinate_observations(source_id TEXT, file_name TEXT, row_number INTEGER,
 asset_id TEXT, raw_label TEXT, image_id TEXT, x INTEGER, y INTEGER, raw_json TEXT,
 association TEXT, PRIMARY KEY(source_id,file_name,row_number));
'''


def read_csv(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def number(value):
    return int(value) if value and value.strip().isdigit() else None


def coordinates(row):
    return row['Unicode'], row['Image'], number(row['X']), number(row['Y'])


def dimensions(row):
    return number(row['Width']), number(row['Height'])


def source_details(folder, data, annotations):
    archive = folder.parent.name
    source_id = f'{archive}:{folder.name}'
    note = folder / f'{folder.name}_note.txt'
    text = note.read_text(encoding='utf-8-sig')
    bibliography = defaultdict(list)
    for line in text.splitlines():
        if '\t' in line and line.split('\t', 1)[0].strip():
            key, value = line.split('\t', 1)
            bibliography[key.strip()].append(value.strip())
    details = dict(
        source_id=source_id, license='CC BY-NC-SA' if archive.endswith('-nc-sa') else 'CC BY-SA',
        archive=archive + '.zip', member_root=folder.name, note_path=note.relative_to(data).as_posix(),
        note_text=text, title=(bibliography.get('Vernacular title') or bibliography.get('Title') or [None])[0],
        creator_credit=(bibliography.get('Attribution') or [None])[0], artist_credit=None,
        work_date_statement=None, edition_date_statement=(bibliography.get('Published') or [None])[0],
        reproduction_date_statement=None, holding_institution=None, image_provider=None,
        interpretation='CODH headword label: may follow original, approximate or standard form',
        bibliography_json=json.dumps(bibliography, ensure_ascii=False),
        auxiliary_json=json.dumps([{'name': p.name, 'path': p.relative_to(data).as_posix()}
                                   for p in sorted(folder.iterdir()) if p.suffix in {'.csv', '.xlsx'}], ensure_ascii=False),
    )
    if source_id in annotations:
        for key in ('title', 'creator_credit', 'artist_credit', 'work_date_statement',
                    'edition_date_statement', 'reproduction_date_statement', 'holding_institution',
                    'image_provider', 'interpretation', 'bibliography_json'):
            details[key] = annotations[source_id][key]
    return details


def index_source(db, folder, data, annotations):
    details = source_details(folder, data, annotations)
    archive = details['archive']
    source_id = details['source_id']
    db.execute(f"INSERT INTO sources VALUES ({','.join('?' for _ in details)})", tuple(details.values()))
    csv_file = folder / f'{folder.name}_coordinate.csv'
    by_key = defaultdict(list)
    rows = read_csv(csv_file)
    for i, row in enumerate(rows, start=2):
        by_key[coordinates(row)].append((i, row))
    assigned = {}
    pages = defaultdict(list)
    source_csv = folder / f'{folder.name}_source.csv'
    if source_csv.exists():
        for i, row in enumerate(read_csv(source_csv), start=2):
            pages[row['Image']].append({'row_number': i, 'data': row})
    for file in sorted((folder / 'characters').rglob('*.jpg')):
        match = FILE_NAME.fullmatch(file.name)
        if not match:
            raise ValueError(f'Unexpected CODH crop filename: {file}')
        label, page, x, y = match.groups()
        x, y = int(x), int(y)
        outer = file.relative_to(folder / 'characters').parts[0]
        member = file.relative_to(folder.parent).as_posix()
        ident = 'codh:' + hashlib.sha256(f'{archive}/{member}'.encode()).hexdigest()
        raw = file.read_bytes()
        with Image.open(file) as image:
            width, height = image.size
        matches = by_key[label, page, x, y]
        if outer != label:
            association, status, character = 'nested_label_conflict', 'conflicting_source_labels', None
            dimension_status = 'no_coordinates'
        else:
            association = 'multiple_coordinate_rows' if len(matches) > 1 else 'coordinate_exact' if matches else 'no_coordinates'
            status = 'source_unknown' if label == 'U+3013' else 'source_label'
            character = None if status == 'source_unknown' else chr(int(label[2:], 16))
            observed = [dimensions(row) for _, row in matches]
            if (width, height) in observed:
                dimension_status = 'coordinate_match'
            elif matches and all(None in pair for pair in observed):
                dimension_status = 'coordinate_dimensions_missing'
            else:
                dimension_status = 'coordinate_dimension_mismatch' if matches else 'no_coordinates'
            for i, _ in matches:
                assigned[i] = ident
        pages.setdefault(page, [])
        db.execute('INSERT INTO assets VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)', (
            ident, source_id, member, file.relative_to(data).as_posix(), hashlib.sha256(raw).hexdigest(),
            len(raw), width, height, label, outer, character, page, x, y, association, status, dimension_status,
        ))
    for i, row in enumerate(rows, start=2):
        label, image, x, y = coordinates(row)
        db.execute('INSERT INTO coordinate_observations VALUES (?,?,?,?,?,?,?,?,?,?)', (
            source_id, csv_file.name, i, assigned.get(i), label, image, x, y,
            json.dumps(row, ensure_ascii=False), 'exact' if i in assigned else 'unmatched',
        ))
    auxiliary = folder / 'orig.csv'
    if auxiliary.is_file():
        for i, row in enumerate(read_csv(auxiliary), start=2):
            label, image, x, y = coordinates(row)
            db.execute('INSERT INTO coordinate_observations VALUES (?,?,?,?,?,?,?,?,?,?)', (
                source_id, auxiliary.name, i, None, label, image, x, y,
                json.dumps(row, ensure_ascii=False), 'auxiliary_not_assigned',
            ))
    for page_file in (folder / 'images').glob('*.jpg'):
        pages.setdefault(page_file.stem, [])
    for page, page_rows in pages.items():
        page_file = folder / 'images' / f'{page}.jpg'
        db.execute('INSERT INTO pages VALUES (?,?,?,?)', (
            source_id, page, page_file.relative_to(data).as_posix() if page_file.is_file() else None,
            json.dumps(page_rows, ensure_ascii=False),
        ))


def build(data, annotations):
    data = data.resolve()
    destination = data / 'codh/catalog.sqlite'
    if destination.exists():
        raise FileExistsError(destination)
    with tempfile.TemporaryDirectory(dir=destination.parent) as staging:
        temp = Path(staging) / destination.name
        db = sqlite3.connect(temp)
        try:
            db.executescript(SCHEMA)
            for folder in sorted((data / 'codh').glob('codh-tensho-*/TE*')):
                index_source(db, folder, data, annotations)
                print(folder.name, flush=True)
            db.commit()
        finally:
            db.close()
        temp.rename(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, default=ROOT / 'datasets/library')
    parser.add_argument('--annotations', type=Path)
    args = parser.parse_args()
    annotations = json.loads(args.annotations.read_text()) if args.annotations else {}
    build(args.data, annotations)


if __name__ == '__main__':
    main()
