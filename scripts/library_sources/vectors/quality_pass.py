import json,sqlite3
from PIL import Image
import numpy as np
from workflow import HERE,ROOT,isolate,metrics
from refine import geometry,save
from final_review import sheet

db=sqlite3.connect(HERE/'inventory.sqlite')
def get(prefix):
    row=db.execute("select metadata from refined where sha like ?",(prefix+'%',)).fetchall()
    assert len(row)==1,(prefix,len(row))
    return json.loads(row[0][0])
def put(r):
    db.execute('update refined set metadata=? where sha=?',(json.dumps(r),r['sha']))
def add_variant(r,label,mask,base,info):
    xml,score,ep,loops,vertices=geometry(mask,r['sha'])
    v={'svg':save(r['sha'],xml,'alternatives/'+label),'mask_agreement':metrics(base,mask),'metrics':score,'epsilon':ep,
       'isolation':info,'components':score['topology'] and __import__('workflow').topology(mask)[0],
       'holes':__import__('workflow').topology(mask)[1],'ink_fraction':float(mask.mean()),'loops':loops,'vertices':vertices}
    r['alternatives'][label]=v
    return v
def promote(r,label,v,reason):
    # Original primary stays available at its existing path.
    r['previous_primary']={k:r[k] for k in ['svg','metrics','epsilon','isolation','components','holes','ink_fraction','loops','vertices']}
    for k in ['svg','metrics','epsilon','isolation','components','holes','ink_fraction','loops','vertices']:
        r[k]=v[k]
    r['visual_selection']={'variant':label,'reason':reason}
    put(r)

# Lowest measured contrast, plus one extremely dense red impression where the
# first sheet showed pale narrow white incisions lost by the baseline threshold.
low=[json.loads(x[0]) for x in db.execute("select metadata from refined order by json_extract(metadata,'$.isolation.spread'),sha limit 24")]
for r in low+[get('4e7df26e0ab1')]:
    if r.get('visual_selection') or 'low_contrast_stratum' in r['flags']:
        continue
    rgb=np.asarray(Image.open(ROOT/r['path']).convert('RGB'))
    red=r['isolation']['channel']=='R-G'
    base,_=isolate(rgb,red)
    for label in ['soft','strict']:
        a,info=isolate(rgb,red,label)
        if a.any() and not np.array_equal(a,base):
            add_variant(r,label,a,base,info)
    if r in low: r['flags'].append('low_contrast_stratum')
    put(r)
db.commit()
sheet(low,'low-contrast',True)
sheet([get('4e7df26e0ab1')],'guxi-faint-incisions',True)

# These are visually checked glyphs cropped from negative impressions.
# Keep the original dark ink silhouette as an alternate.
negative=[json.loads(x[0]) for x in db.execute("select metadata from refined where json_extract(metadata,'$.origin')='szsf-glyph'")]
for r in negative:
    if r.get('visual_selection'):
        continue
    rgb=np.asarray(Image.open(ROOT/r['path']).convert('RGB'))
    base,info=isolate(rgb,False)
    info=dict(info,mode='white_strokes',channel='lightness')
    v=add_variant(r,'white-strokes',~base,base,info)
    promote(r,'white-strokes',v,'Visually inspected white incised glyph strokes on dark impression; retain ink silhouette.')
db.commit()
sheet(negative,'szsf-glyph-corrected',True)
