import json,sqlite3,io,hashlib
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import cv2,numpy as np
from PIL import Image
from workflow import HERE,ROOT,isolate,metrics
from refine import geometry
from recover import OUT,bounds
from recover_guxi import red

def inspect(task):
    sha,path=task
    rgb=np.asarray(Image.open(ROOT/path).convert('RGB'))
    mask=red(rgb)
    luma,_=isolate(rgb,False)
    neutral=luma & ~mask & ((rgb.max(axis=2).astype(int)-rgb.min(axis=2))<45)
    # Broad separated red clusters indicate potential multiple impressions;
    # actual assignment remains a visual decision.
    scale=max(5,min(25,round(min(mask.shape)*.07)))
    n,labels,stats,_=cv2.connectedComponentsWithStats(cv2.dilate(mask.astype(np.uint8),np.ones((scale,scale),np.uint8)),8)
    areas=np.bincount(labels[mask],minlength=n);areas[0]=0
    major=[int(i) for i in np.flatnonzero(areas>=max(80,.15*areas.max()))]
    return {'sha':sha,'path':path,'neutral_pixels':int(neutral.sum()),'neutral_fraction':float(neutral.sum()/max(1,luma.sum())),'red_pixels':int(mask.sum()),
            'red_clusters':len(major),'cluster_boxes':[bounds(mask&(labels==i)) for i in major]}

def main():
    db=sqlite3.connect(OUT/'remediation.sqlite')
    db.execute('create table if not exists guxi_quality(sha text primary key,metadata text)')
    with sqlite3.connect(HERE/'inventory.sqlite') as src:
        tasks=src.execute("select sha,path from records where origin='guxi-whole-impression'").fetchall()
    done={r[0] for r in db.execute('select sha from guxi_quality')}
    with ProcessPoolExecutor(max_workers=10) as ex:
        for r in ex.map(inspect,[t for t in tasks if t[0] not in done],chunksize=20):
            db.execute('insert or replace into guxi_quality values (?,?)',(r['sha'],json.dumps(r)))
    db.commit()
    print('Guxi existing crop quality scan',db.execute('select count(*) from guxi_quality').fetchone()[0])
    print('neutral >=1%',db.execute("select count(*) from guxi_quality where json_extract(metadata,'$.neutral_fraction')>=.01").fetchone()[0])
    print('multiple red groups',db.execute("select count(*) from guxi_quality where json_extract(metadata,'$.red_clusters')>1").fetchone()[0])
if __name__=='__main__':main()
