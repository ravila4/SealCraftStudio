import csv,hashlib,json,sqlite3,os
from pathlib import Path
from workflow import ROOT,HERE
from recover import OUT
c=sqlite3.connect(f'file:{ROOT/"codh/catalog.sqlite"}?mode=ro&immutable=1',uri=True);c.row_factory=sqlite3.Row
sources=[dict(r) for r in c.execute('select * from sources order by license,source_id')]
folder=OUT/'attribution';folder.mkdir(exist_ok=True)
for label in ['CC BY-SA','CC BY-NC-SA']:
    selected=[r for r in sources if r['license']==label]
    slug=label.lower().replace(' ','-')
    for r in selected:
        r['dataset']='CODH 篆書字体データセット';r['dataset_doi']='10.20676/00000390'
        p=ROOT/r['note_path'];r['note_sha256']=hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
    (folder/(slug+'.json')).write_text(json.dumps(selected,ensure_ascii=False,indent=2))
    fields=['dataset','dataset_doi','source_id','license','title','creator_credit','artist_credit','holding_institution','image_provider','archive','note_path','note_sha256']
    with (folder/(slug+'.csv')).open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');writer.writeheader();writer.writerows(selected)
    print(label,len(selected),c.execute('select count(*),count(distinct a.sha256) from assets a join sources s using(source_id) where s.license=?',(label,)).fetchone()[:])
# Preserve exact record/coordinate/page evidence for the reported blob.
curation_path = Path(os.environ['SEALLIB_DATASETS']) / 'library-inputs/curation/reported-blob.json'
curation = json.loads(curation_path.read_text(encoding='utf-8'))
sha = curation.pop('sha')
a=dict(c.execute('select * from assets where sha256=?',(sha,)).fetchone())
p=dict(c.execute('select * from pages where source_id=? and image_id=?',(a['source_id'],a['image_id'])).fetchone())
s=next(r for r in sources if r['source_id']==a['source_id'])
observations=[dict(r) for r in c.execute('select * from coordinate_observations where asset_id=?',(a['asset_id'],))]
old=sqlite3.connect((HERE/'inventory.sqlite').as_uri()+'?mode=ro&immutable=1',uri=True)
r=json.loads(old.execute('select metadata from refined where sha=?',(sha,)).fetchone()[0])
report={'asset':a,'page':p,'source':s,'coordinate_observations':observations,'final_svg':r['svg'],'svg_sha256':hashlib.sha256((HERE/r['svg']).read_bytes()).hexdigest(),
 **curation}
(OUT/'reported-blob-provenance.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
