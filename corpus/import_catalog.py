#!/usr/bin/env python3
"""Import committed 古璽匯編 extraction pages and selected readings into SQLite."""
import argparse
import json
from collections import Counter
from pathlib import Path
import re
import sqlite3
import struct
import sys
import unicodedata

if __package__:
    from . import manage
else:
    import manage

ROOT = manage.ROOT
DATASET = ROOT / 'datasets' / 'guxi-huibian-1994'
# Use the extraction pipeline's checkpoint reader and selection policy directly.
sys.path.insert(0, str(DATASET))
try:
    from catalog_store import build_index, sha
    from multimodel import evaluate_records, observations
finally:
    sys.path.pop(0)

METHOD = 'catalog_selection'
SELECTED = {'provisional_consensus', 'adjudicated_provisional'}
ROLES = {'cell':'cell_crop', 'seal':'impression_crop', 'label':'transcription_crop', 'id':'catalog_id_crop'}


def relative(path, root):
    return path.resolve().relative_to(root.resolve()).as_posix()


def png_dimensions(path):
    with path.open('rb') as f:
        header = f.read(24)
    if len(header)!=24 or header[:8]!=b'\x89PNG\r\n\x1a\n' or header[8:16]!=b'\x00\x00\x00\rIHDR':
        raise ValueError(f'Invalid PNG header: {path}')
    w,h=struct.unpack('>II',header[16:24])
    if w<1 or h<1:
        raise ValueError(f'Invalid PNG dimensions: {path}')
    return w,h


def surface_tokens(text):
    """Preserve code points; attach variation selectors to preceding base."""
    tokens=[]
    for char in text:
        cp=ord(char)
        if (0xfe00<=cp<=0xfe0f or 0xe0100<=cp<=0xe01ef) and tokens:
            tokens[-1]+=char
        else:
            tokens.append(char)
    return tokens


def character_identity(token):
    # A literal placeholder or punctuation is evidence, not a character identity.
    name=unicodedata.name(token[0],'')
    return token if token[0]=='〇' or name.startswith(('CJK UNIFIED IDEOGRAPH-', 'CJK COMPATIBILITY IDEOGRAPH-')) else None


def insert_tokens(conn, transcription_id, text):
    for pos, token in enumerate(surface_tokens(text),1):
        identity=character_identity(token); char_id=None
        if identity is not None:
            conn.execute('INSERT INTO characters(text) VALUES (?) ON CONFLICT(text) DO NOTHING',(identity,))
            char_id=conn.execute('SELECT id FROM characters WHERE text=?',(identity,)).fetchone()[0]
        conn.execute('INSERT INTO transcription_tokens(transcription_id,position,surface_text,character_id) VALUES (?,?,?,?)',
                     (transcription_id,pos,token,char_id))


def ensure_location(conn, file, work_id, row, page, catalog, root):
    key=f"p{row['pdf_page']}-c{row['column_right_to_left']}-r{row['row']}"
    if row['key']!=key or not re.fullmatch(r'p\d+-c\d+-r\d+',key):
        raise ValueError(f'Unexpected extraction key: {row["key"]}')
    locator='pdf:'+key.replace('-',':')
    metadata=manage.json_text({'catalog_record_key':key,'checkpoint':relative(catalog/'pages'/f'{row["pdf_page"]:04d}'/'page.json',root),
        'catalog_id_status':row['catalog_id_status'],'catalog_id_ocr':row['catalog_id_ocr'],
        'deskewed_boxes_xyxy_px':row['deskewed_boxes_xyxy_px'],'dpi':page['dpi'],
        'inverse_deskew_matrix':page['inverse_deskew_matrix'], 'original_raster_size_px':page['original_raster_size_px'],
        'column_right_to_left':row['column_right_to_left'],'row':row['row']})
    existing=conn.execute('SELECT * FROM source_locations WHERE source_file_id=? AND source_sha256=? AND locator_key=?',
                          (file['id'],file['observed_sha256'],locator)).fetchone()
    if existing:
        if existing['pdf_page']!=row['pdf_page'] or existing['work_id']!=work_id:
            raise ValueError(f'Existing source location conflicts with {key}')
        # Do not overwrite independently curated catalog identifiers or metadata.
        return existing['id']
    return conn.execute('INSERT INTO source_locations(source_file_id,source_sha256,work_id,locator_key,pdf_page,catalog_identifier,metadata_json) VALUES (?,?,?,?,?,?,?)',
                        (file['id'],file['observed_sha256'],work_id,locator,row['pdf_page'],row['catalog_id'],metadata)).lastrowid


def ensure_asset(conn, catalog, root, row, kind, loc, parent=None):
    path=catalog/row['files'][kind]; rel=relative(path,root)
    if not path.resolve().is_relative_to(catalog.resolve()):
        raise ValueError(f'Asset escapes catalog: {path}')
    digest=row['asset_sha256'][kind]; width,height=png_dimensions(path)
    existing=conn.execute('SELECT * FROM assets WHERE path=?',(rel,)).fetchone()
    if existing:
        if (existing['source_location_id'],existing['sha256'],existing['role'],existing['width_px'],existing['height_px'])!=(loc,digest,ROLES[kind],width,height):
            raise ValueError(f'Asset identity conflict: {rel}')
        return existing['id']
    metadata=manage.json_text({'deskewed_bbox_xyxy_px':row['deskewed_boxes_xyxy_px'][kind], 'catalog_record_key':row['key']})
    return conn.execute('INSERT INTO assets(source_location_id,parent_asset_id,role,path,media_type,sha256,bytes,width_px,height_px,metadata_json) VALUES (?,?,?,?,?,?,?,?,?,?)',
                        (loc,parent,ROLES[kind],rel,'image/png',digest,path.stat().st_size,width,height,metadata)).lastrowid


def sync_reading(conn, row, impression, loc, provenance, counts):
    old=conn.execute("SELECT * FROM seal_transcriptions WHERE impression_id=? AND status='accepted'",(impression,)).fetchone()
    selected=row['status'] in SELECTED and row['transcription'] is not None
    if old and (old['method']!=METHOD or old['verification_status']=='human_verified'):
        counts['curated_readings_preserved']+=1
        return
    # A linked glyph is scholarly evidence. Never destroy token-to-glyph links.
    changes_text=old and (not selected or old['text']!=row['transcription'])
    if changes_text and conn.execute('SELECT 1 FROM transcription_tokens WHERE transcription_id=? AND glyph_id IS NOT NULL LIMIT 1',(old['id'],)).fetchone():
        counts['glyph_linked_readings_preserved']+=1
        return
    if not selected:
        if old:
            conn.execute('DELETE FROM transcription_tokens WHERE transcription_id=?',(old['id'],))
            conn.execute('DELETE FROM seal_transcriptions WHERE id=?',(old['id'],))
            counts['withdrawn_selections']+=1
        return
    text=row['transcription']; verify=row['status']
    if old:
        if changes_text:
            conn.execute('DELETE FROM transcription_tokens WHERE transcription_id=?',(old['id'],))
            insert_tokens(conn,old['id'],text)
        if changes_text or old['verification_status']!=verify or old['provenance_ref']!=provenance:
            conn.execute('UPDATE seal_transcriptions SET text=?,verification_status=?,provenance_ref=? WHERE id=?',(text,verify,provenance,old['id']))
            counts['updated_selections']+=1
    else:
        tid=conn.execute("INSERT INTO seal_transcriptions(impression_id,text,evidence_location_id,method,status,verification_status,provenance_ref) VALUES (?,?,?,?,'accepted',?,?)",
                         (impression,text,loc,METHOD,verify,provenance)).lastrowid
        insert_tokens(conn,tid,text)
        counts['new_selections']+=1
    counts['catalog_selected_readings']+=1


def import_catalog(conn, catalog=DATASET/'catalog', root=ROOT, *, source_pdf=None, curation=None, datasets=None):
    catalog=Path(catalog).resolve(); root=Path(root).resolve()
    # Only atomically committed pages count, even during an active extraction.
    snapshot=build_index(catalog,verify_hashes=True,persist=False)
    rows=evaluate_records(snapshot['records'],observations(catalog))
    if curation is not None:
        by_key={row['key']:row for row in rows}
        order=curation['impressions']
        if len(order)!=len(by_key) or set(order)!=set(by_key):
            raise ValueError('Rebuilt impression IDs differ from curated catalog')
        rows=[by_key[key] for key in order]
        selections=curation['readings']
        if not selections.keys() <= by_key.keys():
            raise ValueError('Curated reading refers to a missing impression')
        for row in rows:
            selected=selections.get(row['key'])
            if selected is None:
                row.update(status='awaiting_independent_reading',transcription=None)
            elif (row['transcription'],row['status'])!=(selected['text'],selected['verification_status']):
                raise ValueError(f'Curated reading no longer matches source evidence: {row["key"]}')
    pages={p['pdf_page']:p for p in snapshot['pages']}
    pdf=Path(source_pdf).resolve() if source_pdf is not None else catalog.parent/'raw'/snapshot['pdf_filename']
    if sha(pdf)!=snapshot['pdf_sha256']:
        raise ValueError('Source PDF bytes do not match catalog')
    pdf_path = relative(pdf, root) if datasets is None else (
        Path('datasets') / relative(pdf, datasets)
    ).as_posix()
    file=conn.execute('SELECT f.* FROM source_files f JOIN sources s ON s.id=f.source_id WHERE s.slug=? AND f.local_path=?',
                      ('guxi-huibian-1994',pdf_path)).fetchone()
    if not file or file['status'] not in ('verified','present') or file['observed_sha256']!=snapshot['pdf_sha256']:
        raise ValueError('Source PDF not registered with matching checksum; run corpus/manage.py sync-sources')
    work=conn.execute("SELECT id FROM works WHERE slug='guxi-huibian'").fetchone()
    if not work: raise ValueError('Missing 古璽匯編 work record; sync sources first')
    evidence=relative(catalog/'readings'/'observations.json',root)
    counts=Counter(pages=len(pages),impressions=len(rows))
    with conn:
        for r in rows:
            loc=ensure_location(conn,file,work['id'],r,pages[r['pdf_page']],catalog,root)
            cell=ensure_asset(conn,catalog,root,r,'cell',loc)
            assets={kind:ensure_asset(conn,catalog,root,r,kind,loc,parent=cell) for kind in ('seal','label','id')}
            imp=conn.execute('SELECT id,primary_asset_id FROM seal_impressions WHERE source_location_id=?',(loc,)).fetchone()
            if imp:
                if imp['primary_asset_id']!=assets['seal']:raise ValueError(f'Impression asset conflict: {r["key"]}')
                impression=imp['id']
            else:
                impression=conn.execute('INSERT INTO seal_impressions(source_location_id,primary_asset_id) VALUES (?,?)',(loc,assets['seal'])).lastrowid
                counts['new_impressions']+=1
            sync_reading(conn,r,impression,loc,evidence+'#'+r['key'],counts)
        if list(conn.execute('PRAGMA foreign_key_check')):
            raise RuntimeError('Foreign key check failed; import rolled back')
    return dict(counts)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--db',type=Path,default=manage.DEFAULT_DB)
    p.add_argument('--catalog',type=Path,default=DATASET/'catalog')
    p.add_argument('--datasets', type=Path, help='Source dataset root used to register the original PDF')
    p.add_argument('--asset-root', type=Path, default=ROOT, help='Directory relative to which crop and checkpoint paths are stored')
    p.add_argument('--source-pdf',type=Path,help='Original source PDF when rebuilding in another directory')
    p.add_argument('--curation',type=Path,help='Curated impression order and reading selections')
    args=p.parse_args()
    try:
        conn=manage.connect(args.db)
        try:
            manage.initialize(conn)
            counts = import_catalog(
                conn, args.catalog, args.asset_root,
                source_pdf=args.source_pdf, datasets=args.datasets,
                curation=json.loads(args.curation.read_text()) if args.curation else None,
            )
            for key,n in counts.items():print(f'{key}: {n}')
        finally:conn.close()
    except (OSError,ValueError,KeyError,RuntimeError,sqlite3.Error) as exc:p.exit(1,f'Error: {exc}\n')

if __name__=='__main__':main()
