import json,sqlite3,os
from pathlib import Path
from PIL import Image
import numpy as np
import cv2
from workflow import HERE,ROOT,isolate,metrics,topology
from refine import geometry,save
from final_review import sheet

db=sqlite3.connect(HERE/'inventory.sqlite')
def get(prefix):
    rows=db.execute('select metadata from refined where sha like ?',(prefix+'%',)).fetchall()
    assert len(rows)==1
    return json.loads(rows[0][0])

# Selections from the recorded side-by-side sheets. Retain each thresholded
# candidate and preserve the preceding primary path for comparison.
curation_path = Path(os.environ['SEALLIB_DATASETS']) / 'library-inputs/curation/vector-threshold-selections.json'
choices = json.loads(curation_path.read_text(encoding='utf-8'))
changed=[]
for prefix,label,reason in choices:
    r=get(prefix)
    if r.get('visual_selection'):
        changed.append(r)
        continue
    rgb=np.asarray(Image.open(ROOT/r['path']).convert('RGB'))
    red=r['isolation']['channel']=='R-G'
    base,_=isolate(rgb,red)
    mask,info=isolate(rgb,red,label)
    xml,score,epsilon,loops,vertices=geometry(mask,r['sha'])
    v={'svg':save(r['sha'],xml,'alternatives/'+label),'mask_agreement':metrics(base,mask),'metrics':score,
       'epsilon':epsilon,'isolation':info,'components':topology(mask)[0],'holes':topology(mask)[1],
       'ink_fraction':float(mask.mean()),'loops':loops,'vertices':vertices}
    r['alternatives'][label]=v
    r['previous_primary']={k:r[k] for k in ['svg','metrics','epsilon','isolation','components','holes','ink_fraction','loops','vertices']}
    for k in ['svg','metrics','epsilon','isolation','components','holes','ink_fraction','loops','vertices']:
        r[k]=v[k]
    r['visual_selection']={'variant':label,'reason':reason}
    db.execute('update refined set metadata=? where sha=?',(json.dumps(r),r['sha']))
    changed.append(r)
db.commit()
sheet(changed,'selected-remediations',True)

# Publish a single deterministic primary location for every group. Keep the
# alternatives and prior versions, including the unmodified first-pass SVG.
for row in db.execute("select metadata from refined where json_extract(metadata,'$.visual_selection') is not null").fetchall():
    r=json.loads(row[0])
    loc=HERE/'final-svg'/r['sha'][:2]/(r['sha']+'.svg')
    if (HERE/r['svg'])!=loc:
        prior=save(r['sha'],loc.read_text(),'alternatives/previous-primary')
        r['previous_primary']['svg']=prior
        r['svg']=save(r['sha'],(HERE/r['svg']).read_text(),'final-svg')
        db.execute('update refined set metadata=? where sha=?',(json.dumps(r),r['sha']))
db.commit()
print('visually selected threshold corrections',len(changed))
