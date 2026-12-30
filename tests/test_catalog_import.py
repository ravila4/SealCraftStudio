"""Integration tests for importing a committed catalog snapshot, without real data."""
import base64
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from corpus import manage, import_catalog

PNG=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jPZkAAAAASUVORK5CYII=')


class CatalogImportTest(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.root=Path(temp.name);dataset=self.root/'datasets'/'guxi-huibian-1994'
        self.catalog=dataset/'catalog';raw=dataset/'raw';raw.mkdir(parents=True)
        pdf=raw/'test.pdf';pdf.write_bytes(b'%PDF-1.0\n%%EOF');self.digest=hashlib.sha256(pdf.read_bytes()).hexdigest()
        page=self.catalog/'pages'/'0023';(page/'crops').mkdir(parents=True)
        self.records=[]
        for row in (1,2):
            key=f'p23-c1-r{row}';paths={k:f'crops/{key}-{k}.png' for k in ('seal','label','id','cell')}
            for path in paths.values():(page/path).write_bytes(PNG)
            hashes={k:hashlib.sha256(PNG).hexdigest() for k in paths}
            self.records.append(dict(key=key,pdf_page=23,column_right_to_left=1,row=row,catalog_id=f'{row:04d}',catalog_id_status='ocr_consensus',catalog_id_ocr={'pass1':f'{row:04d}'},deskewed_boxes_xyxy_px={k:[0,0,1,1] for k in paths},files=paths,asset_sha256=hashes,label_sha256=hashes['label']))
        self.write(page/'page.json',{'page':dict(pdf_page=23,records=2,dpi=300,inverse_deskew_matrix=[[1,0,0],[0,1,0]],original_raster_size_px=[100,100]),'records':self.records})
        self.write(self.catalog/'source.json',dict(schema_version=1,pdf_filename='test.pdf',pdf_sha256=self.digest,plate_pages=[23,541],expected_catalog_entries=5708,render_dpi=300))
        self.ledger=self.catalog/'readings'/'observations.json';self.ledger.parent.mkdir()
        self.readings(['福□','明\U000e0100'])
        self.db=manage.connect(self.root/'db.sqlite',create=True);self.addCleanup(self.db.close);manage.initialize(self.db)
        with self.db:
            self.db.execute("INSERT INTO works(slug,title) VALUES ('guxi-huibian','Test work')")
            self.db.execute("INSERT INTO sources(slug,title,edition,role,rights_note) VALUES ('guxi-huibian-1994','Test','test','test','test')")
            self.db.execute("INSERT INTO source_files(source_id,filename,local_path,observed_sha256,status,checked_at) VALUES (1,'test.pdf',?,?,'present','now')",(pdf.relative_to(self.root).as_posix(),self.digest))

    def write(self,path,data):path.write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')

    def readings(self,values):
        rows=[]
        for rec,value in zip(self.records,values):
            if value is not None:
                rows.extend(dict(key=rec['key'],model=model,stage='blind',reading=value,label_sha256=rec['label_sha256']) for model in ('a','b'))
        self.write(self.ledger,rows)

    def run_import(self):return import_catalog.import_catalog(self.db,self.catalog,self.root)

    def test_import_rebuilt_catalog_with_original_pdf(self):
        rebuilt=self.root/'datasets/library/guxi/catalog'
        rebuilt.parent.mkdir(parents=True)
        shutil.copytree(self.catalog,rebuilt)
        pdf=self.catalog.parent/'raw/test.pdf'
        result=import_catalog.import_catalog(self.db,rebuilt,self.root,source_pdf=pdf)
        self.assertEqual(result['new_impressions'],2)

    def test_cli_imports_from_separate_dataset_and_output_directories(self):
        sources = self.root / 'source-inputs'
        output = self.root / 'build-output'
        edition = 'guxi-huibian-1994'
        for slug in manage.SOURCES:
            if slug == 'codh':
                continue
            raw = sources / slug / 'raw'
            raw.mkdir(parents=True)
            self.write(raw / 'manifest.json', {'files': [{'filename': 'test.pdf'}]})
        pdf = sources / edition / 'raw/test.pdf'
        shutil.copyfile(self.catalog.parent / 'raw/test.pdf', pdf)
        catalog = output / 'guxi/catalog'
        shutil.copytree(self.catalog, catalog)
        database = output / 'corpus/seallib.sqlite'
        tools = Path(manage.__file__).parent

        subprocess.run([
            sys.executable, '-B', str(tools / 'manage.py'), '--db', str(database),
            '--datasets', str(sources), 'init',
        ], check=True)
        subprocess.run([
            sys.executable, '-B', str(tools / 'import_catalog.py'), '--db', str(database),
            '--datasets', str(sources), '--asset-root', str(output),
            '--catalog', str(catalog), '--source-pdf', str(pdf),
        ], check=True)

        conn = manage.connect(database)
        try:
            file = conn.execute('SELECT local_path FROM source_files WHERE observed_sha256=?',
                                (self.digest,)).fetchone()
            self.assertEqual(file['local_path'], f'datasets/{edition}/raw/test.pdf')
            assets = [row['path'] for row in conn.execute('SELECT path FROM assets')]
            self.assertEqual(len(assets), 8)
            self.assertTrue(all((output / path).is_relative_to(catalog) and
                                (output / path).is_file() for path in assets))
        finally:
            conn.close()

    def test_import_preserves_curated_id_order_and_reading_selection(self):
        curation={
            'impressions':['p23-c1-r2','p23-c1-r1'],
            'readings':{'p23-c1-r2':{'text':'明\U000e0100','verification_status':'provisional_consensus'}},
        }
        result=import_catalog.import_catalog(self.db,self.catalog,self.root,curation=curation)
        self.assertEqual(result['new_selections'],1)
        self.assertEqual(self.db.execute('SELECT impression_id,text FROM seal_transcriptions').fetchone()[:],(1,'明\U000e0100'))
        self.assertEqual(self.db.execute('SELECT locator_key FROM source_locations WHERE id=1').fetchone()[0],'pdf:p23:c1:r2')

    def test_import_and_rerun(self):
        first=self.run_import();self.assertEqual(first['new_impressions'],2);self.assertEqual(first['new_selections'],2)
        ids=[tuple(r) for r in self.db.execute('SELECT id,text,verification_status,provenance_ref FROM seal_transcriptions ORDER BY id')]
        self.assertEqual(ids[0][1:3],('福□','provisional_consensus'));self.assertTrue(ids[0][3].endswith('observations.json#p23-c1-r1'))
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM assets').fetchone()[0],8)
        self.assertIsNone(self.db.execute("SELECT character_id FROM transcription_tokens WHERE surface_text='□'").fetchone()[0])
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM characters').fetchone()[0],2)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM seal_character_index WHERE character='福' AND verification_status='provisional_consensus'").fetchone()[0],1)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM seal_character_index WHERE character=?",('明\U000e0100',)).fetchone()[0],1)
        self.assertNotIn('new_impressions',self.run_import());self.assertEqual(ids,[tuple(r) for r in self.db.execute('SELECT id,text,verification_status,provenance_ref FROM seal_transcriptions ORDER BY id')])
        self.assertEqual(list(self.db.execute('PRAGMA foreign_key_check')),[])

    def test_selection_replaced_or_withdrawn_and_human_preserved(self):
        self.run_import()
        with self.db:self.db.execute("UPDATE seal_transcriptions SET verification_status='human_verified' WHERE id=2")
        self.readings(['月','天']);counts=self.run_import();self.assertEqual(counts['updated_selections'],1);self.assertEqual(counts['curated_readings_preserved'],1)
        self.assertEqual([r[0] for r in self.db.execute('SELECT text FROM seal_transcriptions ORDER BY id')],['月','明\U000e0100'])
        self.readings([None,None]);self.assertEqual(self.run_import()['withdrawn_selections'],1);self.assertEqual([r[0] for r in self.db.execute('SELECT id FROM seal_transcriptions')],[2])

    def test_corrupt_asset_is_not_imported(self):
        path=self.catalog/'pages'/'0023'/self.records[0]['files']['seal'];path.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'asset hash mismatch'):self.run_import()
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM seal_impressions').fetchone()[0],0)

    def test_adjudication_and_existing_glyph_link(self):
        rows=json.loads(self.ledger.read_text());rows.append(dict(key='p23-c1-r1',model='judge',stage='adjudication',reading='福□'))
        self.write(self.ledger,rows);self.run_import()
        self.assertEqual(self.db.execute('SELECT verification_status FROM seal_transcriptions WHERE id=1').fetchone()[0],'adjudicated_provisional')
        with self.db:
            self.db.execute('INSERT INTO glyphs(source_location_id,impression_id,primary_asset_id) SELECT source_location_id,id,primary_asset_id FROM seal_impressions WHERE id=1')
            self.db.execute('UPDATE transcription_tokens SET glyph_id=1 WHERE transcription_id=1 AND position=1')
        self.readings(['月','明\U000e0100']);counts=self.run_import()
        self.assertEqual(counts['glyph_linked_readings_preserved'],1)
        self.assertEqual(self.db.execute('SELECT text FROM seal_transcriptions WHERE id=1').fetchone()[0],'福□')
        self.assertEqual(self.db.execute('SELECT glyph_id FROM transcription_tokens WHERE transcription_id=1 AND position=1').fetchone()[0],1)

    def test_verification_constraint(self):
        self.run_import()
        with self.assertRaises(sqlite3.IntegrityError):self.db.execute("UPDATE seal_transcriptions SET verification_status='fake' WHERE id=1")

if __name__=='__main__':unittest.main()
