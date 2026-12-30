import hashlib
from pathlib import Path
import sqlite3
import subprocess
import sys

from PIL import Image

SCRIPT = Path(__file__).resolve().parents[2] / 'scripts' / 'build_codh_catalog.py'


def test_catalog_builds_source_identity_from_original_files(tmp_path):
    root = tmp_path / 'library'
    source = root / 'codh/codh-tensho-cc-by-sa/TE00001'
    member = 'TE00001/characters/U+738B/U+738B_TE00001_0001_1_X0010_Y0020.jpg'
    crop = source.parent / member
    crop.parent.mkdir(parents=True)
    Image.new('RGB', (5, 6)).save(crop)
    (source / 'TE00001_note.txt').write_text('原本情報\nTitle\tExample\n')
    (source / 'TE00001_coordinate.csv').write_text('Unicode,Image,X,Y,Block ID,Char ID,Width,Height,Overlap\nU+738B,TE00001_0001_1,10,20,B1,C1,5,6,0\n')
    (source / 'TE00001_source.csv').write_text('Image,Manifest URI\nTE00001_0001_1,https://example.com\n')
    (source / 'images').mkdir()
    Image.new('RGB', (5, 6)).save(source / 'images/TE00001_0002_1.jpg')
    (source / 'orig.csv').write_text((source / 'TE00001_coordinate.csv').read_text())
    subprocess.run([sys.executable, str(SCRIPT), '--data', str(root)], check=True)
    with sqlite3.connect(root / 'codh/catalog.sqlite') as db:
        row = db.execute('SELECT asset_id,path,character,association,dimension_status,sha256 FROM assets').fetchone()
        assert db.execute('SELECT count(*) FROM pages').fetchone() == (2,)
        assert db.execute("SELECT json_extract(source_rows_json,'$[0].row_number') FROM pages WHERE image_id='TE00001_0001_1'").fetchone() == (2,)
        assert db.execute("SELECT count(*) FROM coordinate_observations WHERE association='auxiliary_not_assigned'").fetchone() == (1,)
    assert row == ('codh:' + hashlib.sha256(('codh-tensho-cc-by-sa.zip/' + member).encode()).hexdigest(),
                   'codh/codh-tensho-cc-by-sa/' + member, '王', 'coordinate_exact', 'coordinate_match',
                   hashlib.sha256(crop.read_bytes()).hexdigest())
