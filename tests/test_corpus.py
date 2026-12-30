"""Schema and source-sync contract tests; all inserted records are temporary."""
import hashlib
import json
import sqlite3
import struct
import tempfile
import unittest
import zipfile
from pathlib import Path

from corpus import manage

DIGEST = 'a' * 64


class SchemaTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.conn = manage.connect(Path(self.tmp.name) / 'test.sqlite', create=True)
        self.addCleanup(self.conn.close)
        manage.initialize(self.conn)
        self.conn.execute("INSERT INTO sources(slug,title,edition,role,rights_note) VALUES ('test','Test source','test','test','unverified')")
        self.conn.execute("INSERT INTO source_files(source_id,filename,local_path,observed_sha256,status,checked_at) VALUES (1,'test.pdf','datasets/test.pdf',?,'present','now')", (DIGEST,))
        for i in range(1, 5):
            self.conn.execute('INSERT INTO source_locations(source_file_id,source_sha256,locator_key,pdf_page) VALUES (1,?,?,1)', (DIGEST, f'cell-{i}'))
            self.conn.execute('INSERT INTO assets(source_location_id,role,path,media_type,sha256,bytes) VALUES (?,?,?,?,?,10)', (i, 'crop', f'corpus/test-{i}.png', 'image/png', DIGEST))
        self.conn.execute('INSERT INTO seal_impressions(source_location_id,primary_asset_id) VALUES (1,1),(2,2)')
        self.conn.execute('INSERT INTO glyphs(source_location_id,impression_id,primary_asset_id) VALUES (3,1,3),(4,2,4)')
        self.conn.execute("INSERT INTO characters(text) VALUES ('福'), ('明'), ('福\U000e0100')")

    def test_current_schema_initialization_is_idempotent(self):
        self.conn.commit()
        manage.initialize(self.conn)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM sources WHERE slug='test'").fetchone()[0], 1)
        self.assertIsNone(self.conn.execute("SELECT name FROM sqlite_master WHERE name='schema_migrations'").fetchone())
        columns = {row['name'] for row in self.conn.execute('PRAGMA table_info(seal_transcriptions)')}
        self.assertTrue({'verification_status', 'provenance_ref'} <= columns)
        view = {row['name'] for row in self.conn.execute('PRAGMA table_info(seal_character_index)')}
        self.assertIn('verification_status', view)

    def test_source_location_preserves_byte_identity(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("INSERT INTO source_locations(source_file_id,source_sha256,locator_key) VALUES (1,?,'wrong')", ('b'*64,))
        self.conn.execute("UPDATE source_files SET observed_sha256=? WHERE id=1", ('b'*64,))
        self.assertEqual(self.conn.execute('SELECT source_sha256 FROM source_locations WHERE id=1').fetchone()[0], DIGEST)
        self.conn.execute("INSERT INTO source_locations(source_file_id,source_sha256,locator_key) VALUES (1,?,'cell-1')", ('b'*64,))
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute('UPDATE source_locations SET source_sha256=? WHERE id=1', ('b'*64,))

    def test_impression_identity_and_asset_provenance(self):
        self.assertIsNone(self.conn.execute('SELECT seal_id FROM seal_impressions WHERE id=1').fetchone()[0])
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("UPDATE seal_impressions SET identity_status='accepted' WHERE id=1")
        self.conn.execute('INSERT INTO seals(preferred_label) VALUES (\'Test\')')
        self.conn.execute("UPDATE seal_impressions SET seal_id=1, identity_status='candidate' WHERE id IN (1,2)")
        self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM seal_impressions WHERE seal_id=1').fetchone()[0], 2)
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute('UPDATE seal_impressions SET primary_asset_id=2 WHERE id=1')

    def test_exact_character_and_review_status(self):
        self.conn.execute("INSERT INTO glyph_readings(glyph_id,character_id,method,status) VALUES (1,1,'source','candidate'),(1,2,'source','rejected'),(2,3,'source','accepted')")
        exact = self.conn.execute("SELECT glyph_id,status FROM glyph_character_index WHERE character='福'").fetchall()
        self.assertEqual([tuple(row) for row in exact], [(1, 'candidate')])
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM glyph_character_index WHERE character='明'").fetchone()[0], 0)
        self.assertEqual(self.conn.execute("SELECT glyph_id FROM glyph_character_index WHERE character=?", ('福\U000e0100',)).fetchone()[0], 2)
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("INSERT INTO glyph_readings(glyph_id,character_id,method,status) VALUES (2,1,'source','accepted')")

    def test_transcription_order_unknowns_and_provenance(self):
        self.conn.execute("INSERT INTO seal_transcriptions(impression_id,text,method) VALUES (1,'福□','manual')")
        self.conn.execute("INSERT INTO transcription_tokens VALUES (1,1,'福',1,1),(1,2,'□',NULL,NULL)")
        self.assertEqual(self.conn.execute("SELECT impression_id FROM seal_character_index WHERE character='福'").fetchone()[0], 1)
        self.assertIsNone(self.conn.execute('SELECT character_id FROM transcription_tokens WHERE position=2').fetchone()[0])
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("INSERT INTO transcription_tokens VALUES (1,3,'福',1,2)")
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute('UPDATE glyphs SET impression_id=2 WHERE id=1')
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute('UPDATE seal_transcriptions SET impression_id=2 WHERE id=1')

    def test_embeddings_dimension_hash_and_model_version(self):
        self.conn.execute("INSERT INTO embedding_models(slug,model_name,revision,preprocessing_json,dimensions,distance_metric,normalized) VALUES ('test-v1','test','1','{}',3,'cosine',1)")
        sql = 'INSERT INTO asset_embeddings(asset_id,asset_sha256,model_id,dimensions,vector) VALUES (?,?,?,?,?)'
        vector = struct.pack('<3f', 1.0, 0.0, 0.0)
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(sql, (1, DIGEST, 1, 3, b'bad'))
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(sql, (1, DIGEST, 1, 2, b'12345678'))
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(sql, (1, 'b'*64, 1, 3, vector))
        self.conn.execute(sql, (1, DIGEST, 1, 3, vector))
        fetched = self.conn.execute('SELECT vector FROM asset_embeddings').fetchone()[0]
        self.assertEqual(struct.unpack('<3f', fetched), (1.0, 0.0, 0.0))
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("UPDATE embedding_models SET revision='2' WHERE id=1")
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute('UPDATE assets SET sha256=? WHERE id=1', ('b'*64,))
        self.assertEqual(list(self.conn.execute('PRAGMA foreign_key_check')), [])


class InventoryTest(unittest.TestCase):
    def test_statuses_and_hashes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'test.pdf'
            contents = b'%PDF-1.0\n%%EOF'
            entry = {'bytes': len(contents), 'sha256': hashlib.sha256(contents).hexdigest()}
            self.assertEqual(manage.inspect_file(path, entry), ('missing', None, None))
            path.with_suffix('.pdf.part').write_bytes(contents[:4])
            self.assertEqual(manage.inspect_file(path, entry), ('partial', 4, None))
            path.write_bytes(contents)
            self.assertEqual(manage.inspect_file(path, entry), ('verified', len(contents), entry['sha256']))
            self.assertEqual(manage.inspect_file(path, {}), ('present', len(contents), entry['sha256']))
            path.write_bytes(b'x' * len(contents))
            self.assertEqual(manage.inspect_file(path, entry)[0], 'invalid')
            path = Path(tmp) / 'test.zip'
            path.write_bytes(b'not a ZIP')
            self.assertEqual(manage.inspect_file(path, {})[0], 'invalid')
            with zipfile.ZipFile(path, 'w') as archive:
                archive.writestr('item.txt', 'test')
            self.assertEqual(manage.inspect_file(path, {})[0], 'present')

    def test_inventory_sync_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for slug in manage.SOURCES:
                raw = root / 'datasets' / slug / 'raw'; raw.mkdir(parents=True)
                if slug == 'codh':
                    (raw / 'codh-tensho-cc-by-sa.zip.part').write_bytes(b'partial')
                    continue
                content = b'test'
                (raw / 'test.pdf').write_bytes(content)
                (raw / 'manifest.json').write_text(json.dumps({'files': [dict(filename='test.pdf', bytes=4, sha256=hashlib.sha256(content).hexdigest())]}))
            conn = manage.connect(root / 'test.sqlite', create=True)
            try:
                manage.initialize(conn)
                manage.sync_sources(conn, root)
                before = [tuple(row) for row in conn.execute('SELECT id, local_path FROM source_files ORDER BY id')]
                manage.sync_sources(conn, root)
                self.assertEqual(before, [tuple(row) for row in conn.execute('SELECT id, local_path FROM source_files ORDER BY id')])
                self.assertEqual(len(before), 10)
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM source_files WHERE status='verified'").fetchone()[0], 8)
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM source_files WHERE status='partial'").fetchone()[0], 1)
                self.assertEqual(conn.execute('SELECT COUNT(*) FROM source_works sw JOIN works w ON w.id=sw.work_id WHERE w.slug=\'shizhong-shanfang-yinju\'').fetchone()[0], 3)
                self.assertEqual(list(conn.execute('PRAGMA foreign_key_check')), [])
            finally:
                conn.close()


if __name__ == '__main__':
    unittest.main()
