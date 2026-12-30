import hashlib,json,sqlite3,os
from pathlib import Path
from workflow import HERE,ROOT,read_db

db=sqlite3.connect(HERE/'inventory.sqlite')
db.execute('create table if not exists excluded(origin text,id text,reason text,metadata text,primary key(origin,id))')
def add(origin,ident,path,source,reading,r,sha=None):
    exists=path.is_file()
    sha=sha or (hashlib.sha256(path.read_bytes()).hexdigest() if exists else None)
    db.execute('insert or replace into records values (?,?,?,?,?,?,?,?)',(origin,ident,sha,str(path.relative_to(ROOT)),source,reading,json.dumps(r,ensure_ascii=False),int(exists)))
base=ROOT/'luo-forms/review'
for line in (base/'candidates.jsonl').read_text().splitlines():
    r=json.loads(line)
    if r['status']!='open':
        db.execute('insert or replace into excluded values (?,?,?,?)',('luo-proposal',r['id'],r['status'],json.dumps(r,ensure_ascii=False)))
    else:
        add('luo-proposal',r['id'],base/r['crop']['file'],'luo:'+str(r['volume']),'unselected_geometry_hypothesis',r,r['crop']['sha256'])
base=ROOT/'shizhong-pilot'
for line in (base/'records.jsonl').read_text().splitlines():
    r=json.loads(line)
    source='szsf:'+r['source_id']
    db.execute('insert or replace into sources values (?,?)',(source,json.dumps({'source_pdf':r['source_pdf'],'source_sha256':r['source_sha256'],'rights_note':'Retain Commons volume-level rights metadata and confirm reuse terms.'})))
    if r['kind'] in ('glyph','whole_seal'):
        add('szsf-'+r['kind'],r['id'],base/r['crop'],source,'model_visual_candidate',r)
    else:
        db.execute('insert or replace into excluded values (?,?,?,?)',('szsf',r['id'],r['kind'],json.dumps(r,ensure_ascii=False)))
asset_root=Path(os.environ['SEALLIB_CORPUS_ASSET_ROOT'])
with read_db(ROOT/'corpus/seallib.sqlite') as c:
    for r in c.execute('select * from sources'):
        db.execute('insert or replace into sources values (?,?)',(r['slug'],json.dumps(dict(r),ensure_ascii=False)))
    for r in c.execute('''select a.*,l.locator_key,l.pdf_page,l.printed_page,l.source_sha256,
        sf.local_path source_file,sf.source_url,s.slug,i.id impression_id
        from assets a join source_locations l on a.source_location_id=l.id
        join source_files sf on l.source_file_id=sf.id join sources s on s.id=sf.source_id
        join seal_impressions i on i.primary_asset_id=a.id
        where a.role='impression_crop' '''):
        meta=dict(r)
        meta['transcriptions']=[dict(x) for x in c.execute('select * from seal_transcriptions where impression_id=?',(r['impression_id'],))]
        add('guxi-whole-impression',str(r['impression_id']),asset_root/r['path'],r['slug'],'whole_impression_model_readings',meta,r['sha256'])
db.commit()
print(*db.execute('select origin,count(*),count(distinct sha),sum(available) from records group by origin'),sep='\n')
print('all',db.execute('select count(*),count(distinct sha),sum(available),count(distinct case when available then sha end) from records').fetchone())
print('excluded',db.execute('select origin,reason,count(*) from excluded group by origin,reason').fetchall())
