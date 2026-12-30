import argparse,hashlib,json,sqlite3,shutil,sys,xml.etree.ElementTree as ET
from pathlib import Path
from improve import HERE,ROOT,PRIOR,ro

def character_claim(origin,reading,r):
    char=r.get('character')
    if origin=='codh':
        if reading=='source_label' and char:return char,'source_label'
        return None,reading
    if origin.startswith('luo') and reading=='candidate' and char:
        return char,'model_candidate'
    if origin=='szsf-glyph' and r.get('suggested_reading'):
        return r['suggested_reading'],'model_candidate'
    return None,reading

def role(origin,reading,r,merged):
    if merged:return 'compound_impression'
    if origin in ('guxi-whole-impression','szsf-whole_seal'):return 'whole_impression'
    if origin=='luo-proposal':return 'unconfirmed_region'
    if origin=='szsf-glyph':return 'single_character_candidate'
    if origin=='codh':return 'single_character_candidate' if reading=='source_label' else 'unresolved_character_crop'
    if origin.startswith('luo'):return 'single_character_candidate' if reading=='candidate' and r.get('character') else 'unresolved_character_crop'
    return 'unconfirmed_region'

def quality(r,compact,selected):
    if compact and compact!='coarse_shape_visible_reading_and_boundary_unverified':
        return 'source_detail_unresolved'
    if selected:return 'visually_selected_render'
    if r.get('visual_selection'):return 'visually_selected_render'
    if r['status']!='ok':return 'conversion_failed'
    if r.get('flags'):return 'review_required'
    return 'geometry_validated_unreviewed'

def literal_label(text):
    try:return chr(int(text[2:],16)) if text and text.startswith('U+') else None
    except (ValueError,OverflowError):return None

def claims(origin,reading,r):
    char,evidence=character_claim(origin,reading,r)
    if char:return [(char,evidence)]
    if origin=='codh' and reading=='conflicting_source_labels':
        return [(char,'conflicting_source_label') for char in sorted({literal_label(r.get('label_raw')),literal_label(r.get('outer_label_raw'))}-{None})]
    return []

def rootref(path):
    return str(path.relative_to(ROOT))

def compact_geometry(r):
    geom={k:r[k] for k in ('width','height','components','holes','ink_fraction','metrics','loops','vertices','epsilon','isolation') if k in r}
    if r.get('width') and r.get('height'):
        geom['viewBox']=[-1,-1,r['width']+2,r['height']+2]
    return geom

def actual_viewbox(path):
    root=ET.parse(ROOT/path).getroot()
    return [float(v) for v in root.attrib['viewBox'].split()]

def source_rights(source_id,m):
    if source_id.startswith('codh:') or source_id.startswith('codh-tensho-'):
        return m['license']
    if source_id.startswith('luo:'):
        f=m['files'][source_id.split(':')[-1]]
        value=f.get('rights_metadata',{}).get('LicenseShortName',{}).get('value')
        return (value+' (reported source metadata; verify reuse)') if value else 'Unverified'
    return m.get('rights_note','Unverified')

def build():
    db=sqlite3.connect(HERE/'slice.sqlite')
    db.executescript('''
      DROP TABLE IF EXISTS sources; DROP TABLE IF EXISTS source_pages; DROP TABLE IF EXISTS forms;
      DROP TABLE IF EXISTS records; DROP TABLE IF EXISTS claims; DROP TABLE IF EXISTS render_options;
      DROP TABLE IF EXISTS record_render; DROP TABLE IF EXISTS notices; DROP TABLE IF EXISTS excluded;
      CREATE TABLE sources(id TEXT PRIMARY KEY,rights TEXT,metadata TEXT) WITHOUT ROWID;
      CREATE TABLE source_pages(source_id TEXT,page_id TEXT,local_page_path TEXT,metadata TEXT,PRIMARY KEY(source_id,page_id)) WITHOUT ROWID;
      CREATE TABLE forms(form_id TEXT PRIMARY KEY,source_image_sha256 TEXT,baseline_svg TEXT,preferred_svg TEXT,method TEXT,quality_status TEXT,flags TEXT,geometry TEXT,provenance TEXT) WITHOUT ROWID;
      CREATE TABLE records(record_key TEXT PRIMARY KEY,origin TEXT,source_record_id TEXT,form_id TEXT,source_id TEXT,role TEXT,reading TEXT,reading_evidence TEXT,crop_path TEXT,page_id TEXT,locator TEXT,upstream_record TEXT,available INTEGER) WITHOUT ROWID;
      CREATE TABLE claims(record_key TEXT,reading TEXT,evidence TEXT,PRIMARY KEY(record_key,reading,evidence)) WITHOUT ROWID;
      CREATE TABLE render_options(form_id TEXT,method TEXT,svg TEXT,scope_record_id TEXT,quality_status TEXT,metadata TEXT,PRIMARY KEY(form_id,method,svg)) WITHOUT ROWID;
      CREATE TABLE record_render(record_key TEXT PRIMARY KEY,svg TEXT,method TEXT,metadata TEXT) WITHOUT ROWID;
      CREATE TABLE notices(key TEXT PRIMARY KEY,value TEXT) WITHOUT ROWID;
      CREATE TABLE excluded(origin TEXT,id TEXT,reason TEXT,metadata TEXT,PRIMARY KEY(origin,id)) WITHOUT ROWID;
    ''')
    old=ro(PRIOR/'inventory.sqlite');rem=ro(PRIOR/'remediation/remediation.sqlite')
    codh=ro(ROOT/'codh/catalog.sqlite')
    compact={r['sha']:r['decision'] for r in rem.execute('select sha,decision from tiny_review')}
    context_status={r['sha']:r['status'] for r in rem.execute('select sha,status from attempts')}
    selected_prior={r['id']:json.loads(r['metadata']) for r in rem.execute('select id,metadata from selected_renders where category in ("source_context_recovery","red_ink_cleanup")')}
    selected_new={r['sha']:r for r in json.loads((HERE/'visual-selections.json').read_text())}
    visual_notes={}
    for r in json.loads((HERE/'visual-observations.json').read_text()):
        if r['decision'] in ('review_required','source_detail_unresolved'):visual_notes.setdefault(r['sha'],[]).append(r)
    for r in old.execute('select * from sources order by id'):
        m=json.loads(r['metadata']);db.execute('insert into sources values (?,?,?)',(r['id'],source_rights(r['id'],m),r['metadata']))
    for r in codh.execute('select * from pages order by source_id,image_id'):
        db.execute('insert into source_pages values (?,?,?,?)',(r['source_id'],r['image_id'],r['local_page_path'],r['source_rows_json']))
    merged={r['parent_sha'] for r in rem.execute("select parent_sha from selected_renders where category='separate_impression_from_merged_crop'")}
    face_parents={r['parent_sha'] for r in json.loads((PRIOR/'remediation/guxi/face-alternatives.json').read_text())}
    # Preserve exact source-specific links for context choices. The same
    # content SHA can index different source readings or source locations.
    context_overrides={}
    def option(form,method,path,scope,quality_status,meta):
        db.execute('insert or replace into render_options values (?,?,?,?,?,?)',(form,method,path,scope,quality_status,json.dumps(meta,ensure_ascii=False,separators=(',',':'))))
    for rr in old.execute('select sha,metadata from refined order by sha'):
        sha=rr['sha'];r=json.loads(rr['metadata'])
        baseline=rootref(PRIOR/r['svg']);preferred=baseline;method='prior_primary'
        prior=selected_prior.get(sha);new=selected_new.get(sha)
        if sha in compact and compact[sha]!='coarse_shape_visible_reading_and_boundary_unverified':
            unresolved=compact[sha]
        elif any('silhouette' in (x.get('note') or '') for x in visual_notes.get(sha,[])):
            unresolved='visible_source_detail_unresolved'
        else:unresolved=None
        # Prior red cleanup is byte-group specific. Page-derived context
        # choices are tied to the exact source occurrence.
        if prior:
            p=rootref(PRIOR/'remediation'/prior['selected_svg'])
            if prior['category']=='source_context_recovery':
                context_overrides[prior['record_id']]=(sha,p,'prior_source_context',prior)
            else:preferred=p;method='prior_red_ink_cleanup'
        if new:
            v=new['variant']
            if new['method']=='context':
                context_overrides[v['record_id']]=(sha,v['svg'],'new_source_context',new)
            elif not unresolved:
                preferred=v['svg'];method=new['method']
        selected=preferred!=baseline
        q=quality(r,unresolved,selected)
        if sha in merged:q='merged_impressions_review'
        if visual_notes.get(sha) and not selected and q!='source_detail_unresolved':q='review_required'
        flags=list(r.get('flags',[]))
        if sha in compact:flags.append(compact[sha])
        if sha in face_parents:flags.append('compound_faces')
        if sha in merged:flags.append('merged_impressions')
        if visual_notes.get(sha):flags.append('visual_review_note')
        prov={'context_status':context_status.get(sha)}
        if sha in visual_notes:prov['visual_notes']=visual_notes[sha]
        if selected:prov['selected_render']=new or prior
        # Geometry from the selected render metadata when available.
        geom=compact_geometry(r)
        if selected and new and new['method']!='context':
            geom={'source_width':r['width'],'source_height':r['height'],**new['variant'].get('geometry',{}),'metrics':new['variant']['metrics'],'isolation':new['variant'].get('isolation')}
        elif selected and prior:
            geom=compact_geometry(prior)
        if selected:geom['viewBox']=actual_viewbox(preferred)
        db.execute('insert into forms values (?,?,?,?,?,?,?,?,?)',(sha,sha,baseline,preferred if selected else None,method,q,json.dumps(flags),json.dumps(geom),json.dumps(prov,ensure_ascii=False)))
        for name,v in r.get('alternatives',{}).items():
            if 'svg' in v:option(sha,'prior_'+name,rootref(PRIOR/v['svg']),None,'alternative_review',v)
        if prior:
            option(sha,'prior_'+prior['category'],rootref(PRIOR/'remediation'/prior['selected_svg']),prior.get('record_id'),'visually_selected_render',prior)
        if new:
            option(sha,'selected_'+new['method'],new['variant']['svg'],new['variant'].get('record_id'),'visually_selected_render',new)
    # Include every prior context alternative and new geometry alternative.
    for r in rem.execute("select sha,metadata from attempts where status='candidate' order by sha"):
        a=json.loads(r['metadata']);option(r['sha'],'page_context',rootref(PRIOR/'remediation'/a['svg']),a.get('record_id'),'alternative_review',a)
    for r in db.execute('select sha,metadata from improvements order by sha').fetchall():
        for name,v in json.loads(r[1])['variants'].items():option(r[0],name,v['svg'],None,'alternative_review',v)
    for r in db.execute("select sha,metadata from rounded_results where status='ok' order by sha").fetchall():
        v=json.loads(r[1]);option(r[0],'rounded',v['svg'],None,'alternative_review',v)
    # Record lookup includes all upstream occurrences, including alias copies,
    # unread forms, conflicting labels, unselected crops and whole seals.
    for a in old.execute('select * from records order by origin,id'):
        r=json.loads(a['metadata']);origin=a['origin'];ident=a['id'];key=ident if origin=='codh' else origin+':'+ident
        char,evidence=character_claim(origin,a['reading'],r)
        kind=role(origin,a['reading'],r,a['sha'] in merged or a['sha'] in face_parents)
        if origin=='szsf-glyph' and any(x.get('stratum')=='negative' and x.get('decision')=='review_required' for x in visual_notes.get(a['sha'],[])):
            kind='segmentation_review'
        page_id=r.get('image_id') if origin=='codh' else str(r.get('pdf_page',''))
        if origin=='codh':
            loc={'archive_member':r.get('archive_member'),'xy':[r.get('x'),r.get('y')],
                 'dimensions':[r.get('width_px'),r.get('height_px')],'association':r.get('association'),
                 'label_raw':r.get('label_raw'),'outer_label_raw':r.get('outer_label_raw'),'dimension_status':r.get('dimension_status')}
        elif origin.startswith('luo'):
            loc={k:r.get(k) for k in ('source_id','source_file','source_sha256','pdf_page','volume','dpi','association','human_verified','reading_status','evidence','source_supplied_transcription','crop','context','heading','citation_mark','key_ref','page')}
        elif origin.startswith('szsf'):
            loc={k:r.get(k) for k in ('source_pdf','source_sha256','pdf_page','bbox','parent_id','reading_confidence','human_reviewed','note','page_image')}
        else:
            loc={k:r.get(k) for k in ('source_file','source_sha256','pdf_page','locator_key','metadata_json','transcriptions')}
        db.execute('insert into records values (?,?,?,?,?,?,?,?,?,?,?,?,?)',(key,origin,ident,a['sha'],a['source'],kind,char,evidence,a['path'],page_id,json.dumps(loc,ensure_ascii=False,separators=(',',':')),None,a['available']))
        for text,ev in claims(origin,a['reading'],r):db.execute('insert into claims values (?,?,?)',(key,text,ev))
        if ident in context_overrides:
            sha,p,method,meta=context_overrides[ident]
            if sha==a['sha']:
                # Original Luo pilot and copied expanded record have identical
                # occurrence identity and crop SHA; the selected page source
                # is recorded explicitly, including its context path.
                meta=dict(meta,viewBox=actual_viewbox(p))
                db.execute('insert into record_render values (?,?,?,?)',(key,p,method,json.dumps(meta,ensure_ascii=False)))
    for x in old.execute('select * from excluded'):
        db.execute('insert into excluded values (?,?,?,?)',tuple(x))
    # New whole-impression children with no inherited reading, and explicit
    # multi-face alternatives. Keep their original parents as compound crops.
    children=[json.loads(r['metadata']) for r in rem.execute("select metadata from selected_renders where category in ('new_impression_from_unprocessed_page','separate_impression_from_merged_crop') order by id")]
    for r in children:
        ident=r['id'];path=rootref(PRIOR/'remediation'/r['selected_svg'])
        crop=rootref(PRIOR/'remediation'/r['crop'])
        cat=r['category'];geom={k:r.get(k) for k in ('metrics','epsilon','crop_box','box_in_parent_crop')}
        selected_variant=r.get('alternatives',{}).get(r.get('selected_mode'),{})
        if selected_variant:geom.update(metrics=selected_variant['metrics'],epsilon=selected_variant['epsilon'])
        geom['viewBox']=actual_viewbox(path)
        db.execute('insert into forms values (?,?,?,?,?,?,?,?,?)',(ident,r.get('crop_sha256'),path,path,'prior_'+cat,'visually_selected_render','[]',json.dumps(geom),json.dumps(r,ensure_ascii=False)))
        db.execute('insert into records values (?,?,?,?,?,?,?,?,?,?,?,?,?)',('guxi-recovery:'+ident,'guxi-recovery',ident,ident,'guxi-huibian-1994','whole_impression',None,'unassigned',crop,str(r.get('pdf_page')),json.dumps(r,ensure_ascii=False),json.dumps({'db':rootref(PRIOR/'remediation/remediation.sqlite'),'id':ident}),1))
    for r in json.loads((PRIOR/'remediation/guxi/face-alternatives.json').read_text()):
        option(r['parent_sha'],'multi_face_alternative',rootref(PRIOR/'remediation'/r['svg']),None,'alternative_review',r)
    for key,value in {
      'scope':'Local research candidate lookup. Geometry validation is not visual or historical verification.',
      'codh_dataset':'CODH 篆書字体データセット DOI 10.20676/00000390',
      'rights':'Source-specific CC BY-SA and CC BY-NC-SA archive claims and original holder/provider metadata retained. Commercial clearance unestablished. Guxi rights unverified; Luo and Shizhong source metadata require review.',
      'context':'Page-derived render overrides are bound to exact source record ID and original image hash; other aliases retain their source-byte render.',
      'upstream_inventory':rootref(PRIOR/'inventory.sqlite'),
      'upstream_remediation':rootref(PRIOR/'remediation/remediation.sqlite'),
      'attribution':'attribution/cc-by-sa.csv and attribution/cc-by-nc-sa.csv (local source metadata, not independently retrieved official provider list).',
    }.items():db.execute('insert into notices values (?,?)',(key,value))
    db.executescript('''
      CREATE INDEX record_form ON records(form_id);
      CREATE INDEX record_source ON records(source_id,page_id);
      CREATE INDEX claim_reading ON claims(reading,evidence);
      CREATE INDEX record_kind ON records(role);
      DROP VIEW IF EXISTS character_candidates;
      CREATE VIEW character_candidates AS
        SELECT r.record_key,r.source_record_id,r.origin,r.form_id,r.source_id,r.role,r.reading,r.reading_evidence,
          s.rights,r.crop_path,r.page_id,r.locator,r.upstream_record,r.available,
          coalesce(o.svg,f.preferred_svg,f.baseline_svg) AS svg_path,coalesce(o.method,f.method) AS render_method,
          CASE WHEN o.svg IS NOT NULL THEN 'visually_selected_render' ELSE f.quality_status END AS quality_status,
          f.flags,f.geometry,f.provenance,o.metadata AS context_selection
        FROM records r JOIN forms f USING(form_id) JOIN sources s ON s.id=r.source_id LEFT JOIN record_render o USING(record_key)
        WHERE r.role='single_character_candidate';
    ''')
    db.commit();old.close();rem.close();codh.close()
    attr=HERE/'attribution';attr.mkdir(exist_ok=True)
    for path in (PRIOR/'remediation/attribution').glob('*'):
        if path.is_file():shutil.copy2(path,attr/path.name)
    print('records',db.execute('select count(*) from records').fetchone()[0],'forms',db.execute('select count(*) from forms').fetchone()[0],
          'character candidates',db.execute('select count(*) from character_candidates').fetchone()[0],flush=True)

def lookup(db,text,all_claims=False):
    # Literal reading query, including non-BMP and variation selectors.
    sql='''SELECT r.record_key,r.source_record_id,r.origin,r.form_id,r.source_id,r.role,r.reading,
        r.reading_evidence,c.reading AS matched_claim,c.evidence AS claim_evidence,s.rights,r.crop_path,r.page_id,
        r.locator,r.upstream_record,coalesce(o.svg,f.preferred_svg,f.baseline_svg) svg_path,coalesce(o.method,f.method) render_method,
        CASE WHEN o.svg IS NOT NULL THEN 'visually_selected_render' ELSE f.quality_status END quality_status,
        f.flags,f.geometry,f.provenance,o.metadata context_selection
        FROM claims c join records r using(record_key) join forms f using(form_id) join sources s on s.id=r.source_id
        left join record_render o using(record_key) WHERE c.reading=?'''
    if not all_claims:sql+=" AND r.role='single_character_candidate'"
    rows=[decode(dict(r)) for r in db.execute(sql+' ORDER BY r.source_id,r.record_key',(text,))]
    for r in rows:
        if r.get('upstream_record') is None:r['upstream_record']={'db':rootref(PRIOR/'inventory.sqlite'),'origin':r['origin'],'id':r['source_record_id']}
        if r['origin']=='codh':
            page=db.execute('select * from source_pages where source_id=? and page_id=?',(r['source_id'],r['page_id'])).fetchone()
            if page:r['source_page']={'local_page_path':page['local_page_path'],'source_rows':json.loads(page['metadata'])}
        if r.get('context_selection'):
            selection=r['context_selection']
            r['geometry']={'viewBox':selection['viewBox'],'context':selection.get('variant',selection)}
    return rows

def decode(r):
    for field in ('locator','upstream_record','flags','geometry','provenance','context_selection'):
        if r.get(field):r[field]=json.loads(r[field])
    return r

def export(db,text,dest,include_unresolved=False,limit=None,record_key=None):
    target=(HERE/dest).resolve()
    if not target.is_relative_to(HERE) or target==HERE:raise ValueError('Export destination must be a subdirectory of the slice')
    target.mkdir(parents=True,exist_ok=True)
    rows=[r for r in lookup(db,text) if include_unresolved or r['quality_status']!='source_detail_unresolved']
    if record_key is not None:
        rows=[r for r in rows if r['record_key']==record_key]
        if not rows:raise ValueError('Exact record is unavailable, unresolved, or not a single-character candidate')
    if limit is not None:rows=rows[:limit]
    manifest=[];source_ids=set()
    for r in rows:
        path=ROOT/r['svg_path']
        if not path.is_file():raise FileNotFoundError(path)
        ident=hashlib.sha256(r['record_key'].encode()).hexdigest()
        file=target/(ident+'.svg');shutil.copyfile(path,file)
        r['exported_svg']=file.name;r['svg_sha256']=hashlib.sha256(file.read_bytes()).hexdigest()
        manifest.append(r);source_ids.add(r['source_id'])
    sources={r['id']:dict(r) for r in db.execute('select * from sources') if r['id'] in source_ids}
    for r in sources.values():r['metadata']=json.loads(r['metadata'])
    data={'requested_reading':text,'records':manifest,'sources':sources,'notices':dict(db.execute('select key,value from notices'))}
    (target/'manifest.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))
    attr=target/'attribution';attr.mkdir(exist_ok=True)
    for p in (HERE/'attribution').glob('*'):shutil.copyfile(p,attr/p.name)
    return len(manifest)

def main():
    parser=argparse.ArgumentParser();sub=parser.add_subparsers(dest='cmd',required=True)
    sub.add_parser('build')
    p=sub.add_parser('lookup');p.add_argument('reading');p.add_argument('--all-claims',action='store_true');p.add_argument('--limit',type=int)
    p=sub.add_parser('export');p.add_argument('reading');p.add_argument('--dest',required=True);p.add_argument('--include-unresolved',action='store_true');p.add_argument('--limit',type=int);p.add_argument('--record-key')
    p=sub.add_parser('record');p.add_argument('record_key')
    p=sub.add_parser('variants');p.add_argument('form_id')
    args=parser.parse_args()
    if args.cmd=='build':build();return
    db=ro(HERE/'slice.sqlite')
    if args.cmd=='lookup':
        rows=lookup(db,args.reading,args.all_claims)
        print(json.dumps({'count':len(rows),'records':rows[:args.limit]},ensure_ascii=False,indent=2))
    elif args.cmd=='export':print(export(db,args.reading,args.dest,args.include_unresolved,args.limit,args.record_key))
    elif args.cmd=='record':
        r=db.execute('select * from records where record_key=?',(args.record_key,)).fetchone()
        if r is None:raise SystemExit('record not found')
        r=decode(dict(r));r['form']=decode(dict(db.execute('select * from forms where form_id=?',(r['form_id'],)).fetchone()))
        if r.get('upstream_record') is None:r['upstream_record']={'db':rootref(PRIOR/'inventory.sqlite'),'origin':r['origin'],'id':r['source_record_id']}
        override=db.execute('select * from record_render where record_key=?',(args.record_key,)).fetchone()
        if override:r['context_render']=dict(override)
        r['claims']=[dict(a) for a in db.execute('select reading,evidence from claims where record_key=?',(args.record_key,))]
        source=db.execute('select * from sources where id=?',(r['source_id'],)).fetchone()
        if source:r['source']=dict(source);r['source']['metadata']=json.loads(source['metadata'])
        page=db.execute('select * from source_pages where source_id=? and page_id=?',(r['source_id'],r['page_id'])).fetchone()
        if page:r['source_page']=dict(page);r['source_page']['metadata']=json.loads(page['metadata'])
        print(json.dumps(r,ensure_ascii=False,indent=2))
    else:print(json.dumps([dict(r) for r in db.execute('select * from render_options where form_id=? order by method,svg',(args.form_id,))],ensure_ascii=False,indent=2))
if __name__=='__main__':main()
