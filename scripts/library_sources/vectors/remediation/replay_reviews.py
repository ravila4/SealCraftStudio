"""Restore historical review decisions keyed by the source crop hash."""
import json
import os
from pathlib import Path
import sqlite3

from recover import OUT

inputs = Path(os.environ['SEALLIB_DATASETS']) / 'library-inputs/curation/remediation-reviews.json'
reviews = json.loads(inputs.read_text())
with sqlite3.connect(OUT / 'remediation.sqlite') as db:
    db.executescript('''
        CREATE TABLE IF NOT EXISTS visual_review(sha TEXT PRIMARY KEY, sample_row INTEGER, decision TEXT, metadata TEXT);
        CREATE TABLE IF NOT EXISTS tiny_review(sha TEXT PRIMARY KEY, decision TEXT, metadata TEXT);
    ''')
    for table in ('visual_review', 'tiny_review'):
        for row in reviews[table]['rows']:
            if db.execute('SELECT 1 FROM targets WHERE sha=?', (row[0],)).fetchone() is None:
                raise ValueError(f'Reviewed crop is absent from the rebuilt targets: {row[0]}')
            db.execute(f'INSERT OR REPLACE INTO {table} VALUES ({",".join("?" for _ in row)})', row)
