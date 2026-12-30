"""Exercise Library queries and source selection against invented records."""
import hashlib
from contextlib import closing
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import library


class LibraryTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name).resolve()
        catalog = root / 'slice.sqlite'
        work = root / 'source_catalog.sqlite'
        (root / 'corpus').mkdir()
        image = Image.new('L', (12, 12), 255)
        for y in range(2, 10):
            for x in range(2, 10):
                if not (4 <= x < 8 and 4 <= y < 8):
                    image.putpixel((x, y), 0)
        image.save(root / 'crop.png')
        self.crop = (root / 'crop.png').read_bytes()
        digest = hashlib.sha256(self.crop).hexdigest()
        self.vector = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 3 3"><path fill-rule="evenodd" d="M0 0 L3 0 Q3 3 0 3 Z"/></svg>'
        (root / 'shape.svg').write_bytes(self.vector)
        with closing(sqlite3.connect(catalog)) as db, db:
            db.executescript('''
                CREATE TABLE sources(id TEXT PRIMARY KEY, rights TEXT, metadata TEXT);
                CREATE TABLE forms(form_id TEXT PRIMARY KEY, source_image_sha256 TEXT, baseline_svg TEXT, preferred_svg TEXT, method TEXT, quality_status TEXT);
                CREATE TABLE records(record_key TEXT PRIMARY KEY, origin TEXT, source_record_id TEXT, form_id TEXT, source_id TEXT, role TEXT, reading TEXT, reading_evidence TEXT, crop_path TEXT, page_id TEXT, locator TEXT);
                CREATE TABLE claims(record_key TEXT, reading TEXT, evidence TEXT);
                CREATE TABLE render_options(form_id TEXT, method TEXT, svg TEXT, scope_record_id TEXT);
                CREATE TABLE record_render(record_key TEXT, svg TEXT, method TEXT);
                INSERT INTO sources VALUES ('fixture','CC BY-NC-SA','{"title":"Invented work"}');
            ''')
            db.execute('INSERT INTO forms VALUES (?,?,?,?,?,?)', ('form', digest, 'sample/shape.svg', None, 'baseline', 'review_required'))
            for number in range(26):
                key = f'form-{number:02d}'
                db.execute('INSERT INTO records VALUES (?,?,?,?,?,?,?,?,?,?,?)', (key, 'fixture', key, 'form', 'fixture', 'single_character_candidate', '王', 'model_candidate', 'sample/crop.png', 'page', 'cell'))
                db.execute('INSERT INTO claims VALUES (?,?,?)', (key, '王', 'model_candidate'))
            db.execute('INSERT INTO records VALUES (?,?,?,?,?,?,?,?,?,?,?)', ('whole:1', 'fixture', 'whole:1', 'form', 'fixture', 'whole_impression', None, None, 'sample/crop.png', 'page', 'cell'))
        with closing(sqlite3.connect(work)) as db, db:
            db.executescript('''
                CREATE TABLE work_sources(source_id TEXT, work_id TEXT, title TEXT, title_english TEXT, work_credit TEXT, source_url TEXT, source_scope TEXT);
                INSERT INTO work_sources VALUES ('fixture','invented','Invented work','Invented work','Example editor','https://example.invalid/book','book');
                CREATE TABLE full_inscriptions(transcription_id INTEGER, record_key TEXT, original TEXT, english TEXT, uncertainty TEXT, verification_status TEXT);
                INSERT INTO full_inscriptions VALUES (1,'whole:1','王','Example','uncertain','provisional_consensus');
            ''')
        with closing(sqlite3.connect(root / 'corpus/seallib.sqlite')) as db, db:
            db.executescript('''CREATE TABLE seal_transcriptions(impression_id INTEGER,text TEXT);
                CREATE TABLE seal_character_index(impression_id INTEGER,character TEXT);
                INSERT INTO seal_character_index VALUES(1,'王');''')
        connect = library.connect
        self.addCleanup(patch.stopall)
        patch.object(library, 'connect', side_effect=lambda path=catalog: connect(path)).start()
        patch.object(library, 'CONFIGURATION_ERROR', None).start()
        patch.object(library, 'WORK_DB', work).start()
        patch.object(library, 'DATA_ROOT', root).start()
        patch.object(library, 'ASSET_ROOTS', {'sample': root}).start()
        patch.object(library, 'IMPRESSION_KEY_PREFIX', 'whole:').start()
        self.root = root

    def test_search_selection_and_pagination(self):
        page = library.catalog_page('王', 0)
        self.assertEqual(len(page['items']), 24)
        second = library.catalog_page('王', page['nextOffset'])
        self.assertEqual(len(second['items']), 2)
        self.assertEqual(second['items'][0]['number'], 25)
        row = page['items'][0]
        form = library.select(row['key'], '王')
        self.assertEqual(form['readingStatus'], 'model_candidate')
        self.assertEqual(form['source']['qualityStatus'], 'review_required')
        self.assertEqual(form['source']['license'], 'CC BY-NC-SA')
        self.assertEqual(form['source']['svgSha256'], row['vectorHash'])
        with self.assertRaises(ValueError):
            library.select(row['key'], '安')

    def test_whole_impression_index_and_uncertainty(self):
        row = library.impressions('王', 0)[0]
        whole = library.select_whole(row['key'])
        self.assertNotIn('character', whole)
        info = library.source_info(row['key'])
        self.assertIsNone(info['characterReading'])
        self.assertEqual(info['inscriptions'][0]['verification_status'], 'provisional_consensus')
        self.assertEqual(info['inscriptions'][0]['uncertainty'], 'uncertain')

    def test_source_credit_and_unknown_work(self):
        info = library.source_work('fixture')
        self.assertEqual(info['workCredit'], 'Example editor')
        self.assertIsNone(info['originalArtist'])
        self.assertIsNone(info['originalPeriod'])
        self.assertEqual(info['link']['scope'], 'book')
        with self.assertRaises(ValueError):
            library.source_work('unknown')

    def test_media_and_integrity(self):
        self.assertEqual(library.media('form-00', 'crop'), (self.crop, 'image/png'))
        self.assertEqual(library.media('form-00', 'vector')[1], 'image/svg+xml')
        (self.root / 'crop.png').write_bytes(b'changed')
        with self.assertRaises(ValueError):
            library.select('form-00', '王')

    def test_asset_boundary(self):
        self.assertEqual(library.asset('sample/shape.svg', {'.svg'}), self.root / 'shape.svg')
        for name in ('../shape.svg', 'sample/../shape.svg', 'app/web/index.html'):
            with self.assertRaises(ValueError):
                library.asset(name, {'.svg'})
        with self.assertRaises(ValueError):
            library.asset('sample/shape.svg', {'.png'})

    def test_fallback_and_svg_boundary(self):
        raw = library.trace_crop(self.crop)
        self.assertEqual(library.outline(raw).count('Z'), 2)
        self.assertIn('Q', library.outline(self.vector))
        for bad in (b'<!DOCTYPE svg><svg/>', self.vector.replace(b'<path', b'<path onclick="x"'), self.vector.replace(b'Q3 3', b'C3 3')):
            with self.assertRaises(ValueError):
                library.outline(bad)
