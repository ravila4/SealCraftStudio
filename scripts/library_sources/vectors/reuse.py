import json,sqlite3,os
from pathlib import Path
from PIL import Image
import numpy as np
from workflow import HERE,ROOT,isolate,svg,metrics
from refine import render,save

db=sqlite3.connect(HERE/'inventory.sqlite')
old=HERE/'legacy-glyphs.json'
glyphs=json.loads(old.read_text())
report=[]
for g in glyphs:
    sha=g['record']['fields']['Image SHA-256']
    row=db.execute('select metadata from refined where sha=? and status="ok"',(sha,)).fetchone()
    if not row: continue
    r=json.loads(row[0]);rgb=np.asarray(Image.open(ROOT/r['path']).convert('RGB'))
    m,_=isolate(rgb,r['isolation']['channel']=='R-G',r['isolation']['mode'])
    candidates=[]
    for name,v in g['variants'].items():
        xml=svg(v['loops'],*g['size'],sha)
        b=render(xml,*g['size'])
        score=metrics(m,b)
        path=save(sha,xml,'alternatives/prior-'+name)
        candidates.append({'variant':name,'metrics':score,'svg':path,'vertices':sum(map(len,v['loops']))})
    best=max(candidates,key=lambda c:c['metrics']['iou'])
    # Prefer prior trace if it meets the current geometry checks and uses fewer nodes.
    reused=best['metrics']['topology'] and best['metrics']['iou']>=.98 and best['vertices']<=r['vertices']
    if reused:
        r['svg']=best['svg'];r['metrics']=best['metrics'];r['vertices']=best['vertices'];r['method']='reused_prior_trace'
        db.execute('update refined set metadata=? where sha=?',(json.dumps(r),sha))
    report.append({'sha':sha,'prior_id':g['id'],'source':old.name,'reused':reused,'candidates':candidates})
db.commit()
(HERE/'prior-trace-review.json').write_text(json.dumps(report,indent=2))
print('prior samples',len(report),'reused',sum(r['reused'] for r in report))
