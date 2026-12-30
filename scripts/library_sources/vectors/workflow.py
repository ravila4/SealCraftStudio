import hashlib
import io
import json
import os
import sqlite3
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT = Path(os.environ['SEALLIB_BUILD_DIR']).resolve()
HERE = ROOT / 'vectors'
CODH = ROOT / 'codh/catalog.sqlite'
LUO = [('luo-forms-KavjUjd2', ROOT / 'luo-forms/pilot'),
       ('luo-dictionary-j330tXLY', ROOT / 'luo-dictionary/pilot')]
cv2.setNumThreads(1)
VERSION = 1

def isolate(rgb, red, mode='otsu'):
    gray = (np.maximum(rgb[:,:,0].astype(np.int16)-rgb[:,:,1],0).astype(np.uint8)
            if red else 255-cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY))
    cut,_ = cv2.threshold(gray,0,255,cv2.THRESH_BINARY|cv2.THRESH_OTSU)
    lo,hi = np.percentile(gray,[2,98])
    if mode=='soft':
        cut=max(float(lo)+2,cut*.75)
    elif mode=='strict':
        cut=min(254,cut+(float(hi)-cut)*.22)
    elif mode=='inverse':
        gray=255-gray
        cut,_=cv2.threshold(gray,0,255,cv2.THRESH_BINARY|cv2.THRESH_OTSU)
    return gray>cut, {'cut':float(cut),'spread':float(hi-lo),'channel':'R-G' if red else 'darkness','mode':mode}

def topology(mask):
    n,_=cv2.connectedComponents(mask.astype(np.uint8),connectivity=4)
    m,_=cv2.connectedComponents(np.pad(~mask,1,constant_values=True).astype(np.uint8),connectivity=8)
    return n-1,m-2

def metrics(a,b):
    inter=int(np.count_nonzero(a&b)); union=int(np.count_nonzero(a|b))
    return {'iou':inter/union if union else 0,'recall':inter/max(1,int(a.sum())),
            'precision':inter/max(1,int(b.sum())),'topology':topology(a)==topology(b),
            'pixels':int(a.sum()),'render_pixels':int(b.sum())}

def rectangles(mask):
    loops=[]
    for y,row in enumerate(mask):
        edges=np.flatnonzero(np.diff(np.r_[False,row,False]))
        for left,right in edges.reshape(-1,2):
            loops.append([(int(left),y),(int(right),y),(int(right),y+1),(int(left),y+1)])
    return loops

def trace(mask,epsilon=.6):
    if not mask.any():
        return [],None
    # Trace an expanded mask so even a single pixel has a nondegenerate outline.
    h,w=mask.shape
    large=np.repeat(np.repeat(mask.astype(np.uint8),2,axis=0),2,axis=1)
    contours,_=cv2.findContours(large,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)
    polygons=[cv2.approxPolyDP(c,epsilon,True) for c in contours]
    polygons=[p for p in polygons if len(p)>=3]
    render=np.zeros_like(large)
    if polygons:
        cv2.fillPoly(render,polygons,1)
    # Check the geometry on the doubled raster, then at source pixel centers.
    b=render.reshape(h,2,w,2).sum(axis=(1,3))>=2
    loops=[[(round((int(x)+.5)/2,2),round((int(y)+.5)/2,2)) for x,y in p[:,0]] for p in polygons]
    if not loops or metrics(mask,b)['iou']<.98 or topology(mask)!=topology(b):
        return rectangles(mask),mask.copy()
    return loops,b

def svg(loops,w,h,ident):
    path=' '.join('M'+' L'.join(f'{x:g} {y:g}' for x,y in loop)+' Z' for loop in loops)
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-1 -1 {w+2} {h+2}" id="form-{ident}"><title>{ident}</title><path fill="#000" fill-rule="evenodd" d="{path}"/></svg>'

def read_db(path):
    c=sqlite3.connect(path.as_uri()+'?mode=ro&immutable=1',uri=True)
    c.row_factory=sqlite3.Row
    return c

def inventory():
    out=sqlite3.connect(HERE/'inventory.sqlite')
    out.executescript('''CREATE TABLE IF NOT EXISTS records(origin TEXT,id TEXT,sha TEXT,path TEXT,source TEXT,reading TEXT,metadata TEXT,available INTEGER,PRIMARY KEY(origin,id));
    CREATE TABLE IF NOT EXISTS sources(id TEXT PRIMARY KEY,metadata TEXT);
    CREATE INDEX IF NOT EXISTS record_sha ON records(sha);''')
    with read_db(CODH) as db:
        for r in db.execute('select * from sources'):
            out.execute('insert or replace into sources values (?,?)',(r['source_id'],json.dumps(dict(r),ensure_ascii=False)))
        for r in db.execute('select * from assets'):
            out.execute('insert or replace into records values (?,?,?,?,?,?,?,?)',('codh',r['asset_id'],r['sha256'],r['path'],r['source_id'],r['label_status'],json.dumps(dict(r),ensure_ascii=False),int((ROOT/r['path']).is_file())))
        counts=dict(db.execute('select association,count(*) from coordinate_observations group by association'))
        (HERE/'coordinate-observations.json').write_text(json.dumps(counts,indent=2))
    for origin,base in LUO:
        meta=json.loads((base/'source.json').read_text())
        for line in (base/'catalog.jsonl').read_text().splitlines():
            r=json.loads(line); source='luo:'+str(r['volume'])
            path=base/r['crop']['file']
            out.execute('insert or replace into sources values (?,?)',(source,json.dumps(meta,ensure_ascii=False)))
            out.execute('insert or replace into records values (?,?,?,?,?,?,?,?)',(origin,r['id'],r['crop']['sha256'],str(path.relative_to(ROOT)),source,r['reading_status'],json.dumps(r,ensure_ascii=False),int(path.is_file())))
    out.commit()
    rows=out.execute('select count(*),count(distinct sha),sum(available),count(distinct case when available then sha end) from records').fetchone()
    print('inventory records, hashes, available records, available hashes:',rows,flush=True)
    print(*out.execute('select origin,count(*),count(distinct sha),sum(available) from records group by origin'),sep='\n',flush=True)
    out.close()

def process(task):
    sha,path,source=task
    loc=HERE/'svg'/sha[:2]/(sha+'.svg')
    rec={'sha':sha,'path':path,'source':source,'version':VERSION}
    try:
        raw=(ROOT/path).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=sha:
            raise ValueError('hash_mismatch')
        rgb=np.asarray(Image.open(io.BytesIO(raw)).convert('RGB'))
        h,w=rgb.shape[:2]
        red=source.endswith(':TE00001')
        mask,info=isolate(rgb,red)
        flags=[]
        if info['spread']<18: flags.append('faint')
        if min(w,h)<40: flags.append('tiny')
        if mask.mean()>.65 or not mask.any():
            alt,altinfo=isolate(rgb,red,'inverse' if mask.mean()>.65 else 'soft')
            if 0<alt.mean()<.65:
                mask,info=alt,altinfo
                flags.append('alternate_isolation')
        if not mask.any():
            raise ValueError('empty_ink')
        if mask.mean()>.65: flags.append('dense')
        edge=int(mask[0].sum()+mask[-1].sum()+mask[:,0].sum()+mask[:,-1].sum())
        if edge: flags.append('rim_touch')
        comp,holes=topology(mask)
        if comp>max(12,mask.sum()/100): flags.append('fragmented')
        loops,render=trace(mask)
        score=metrics(mask,render)
        if len(loops)>comp+holes+5: flags.append('pixel_run_fallback')
        if not loops or not score['topology'] or score['iou']<.98:
            raise ValueError('geometry_check')
        if any(not (-1<x<w+1 and -1<y<h+1) for loop in loops for x,y in loop):
            raise ValueError('clipped_bounds')
        loc.parent.mkdir(parents=True,exist_ok=True)
        tmp=loc.with_suffix('.tmp')
        tmp.write_text(svg(loops,w,h,sha)); os.replace(tmp,loc)
        rec.update(status='ok',width=w,height=h,flags=flags,components=comp,holes=holes,ink_fraction=float(mask.mean()),isolation=info,metrics=score,svg=str(loc.relative_to(HERE)),loops=len(loops))
    except (OSError,ValueError,cv2.error) as e:
        rec.update(status='failed',reason=str(e))
    return rec

def run(workers):
    db=sqlite3.connect(HERE/'inventory.sqlite')
    db.execute('create table if not exists results(sha text primary key,status text,metadata text)')
    tasks=db.execute('''select sha,path,source from records where available=1 and sha not in (select sha from results where status='ok') group by sha order by source,sha''').fetchall()
    print('pending',len(tasks),flush=True)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for i,r in enumerate(pool.map(process,tasks,chunksize=32),1):
            db.execute('insert or replace into results values (?,?,?)',(r['sha'],r['status'],json.dumps(r)))
            if i%500==0:
                db.commit()
            if i%5000==0: print(i,'/',len(tasks),flush=True)
    db.commit()
    print(*db.execute('select status,count(*) from results group by status'),sep='\n',flush=True)

if __name__=='__main__':
    if sys.argv[1]=='inventory': inventory()
    elif sys.argv[1]=='run': run(int(sys.argv[2]))
