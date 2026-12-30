import hashlib,json,sqlite3,sys,io,os
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import cv2,numpy as np
from PIL import Image

ROOT=Path(os.environ['SEALLIB_BUILD_DIR']).resolve()
HERE=ROOT/'catalog'
PRIOR=ROOT/'vectors'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'vectors'))
from workflow import metrics,topology,svg,isolate
from refine import exact_loops,render,geometry
cv2.setNumThreads(1)

def ro(path):
    c=sqlite3.connect(path.as_uri()+'?mode=ro&immutable=1',uri=True)
    c.row_factory=sqlite3.Row
    return c

def channel(rgb,info):
    if info['channel']=='R-G':
        level=np.maximum(rgb[:,:,0].astype(np.int16)-rgb[:,:,1],0).astype(np.uint8)
    else:
        level=255-cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)
    if info['channel']=='lightness' or info['mode']=='white_strokes':
        return 255-level,255-info['cut']-1
    return level,info['cut']

def subpixel(level,base,cut,ident,scale=4):
    # Interpolate measured intensity to locate a subpixel threshold boundary.
    # There is no super-resolution or morphological stroke completion.
    h,w=base.shape
    high=cv2.resize(level.astype(np.float32),(w*scale,h*scale),interpolation=cv2.INTER_LINEAR)>cut
    loops=exact_loops(high)
    if not loops:return None
    for epsilon in (1.6,.8,0):
        paths=[]
        for loop in loops:
            points=np.asarray(loop,dtype=np.float32)
            if epsilon:points=cv2.approxPolyDP(points,epsilon,True)[:,0]
            if len(points)<3:continue
            paths.append((points/scale).tolist())
        if not paths:continue
        xml=svg(paths,w,h,ident)
        mask=render(xml,w,h)
        score=metrics(base,mask)
        if score['topology'] and score['iou']>=.98:
            return xml,score,{'scale':scale,'epsilon_native_px':epsilon/scale,'loops':len(paths),'vertices':sum(map(len,paths))}
    return None

def rounded(mask,ident):
    # Bound corner rounding to less than half a native pixel. Every curve
    # stays within its adjacent polygon segments' local corner triangle.
    h,w=mask.shape
    native=exact_loops(mask)
    for epsilon in (.65,.35,0):
        polygons=[cv2.approxPolyDP(np.asarray(loop,dtype=np.float32),epsilon,True)[:,0]
                  if epsilon else np.asarray(loop,dtype=np.float32) for loop in native]
        if any(len(p)<3 for p in polygons):continue
        for radius in (.35,.2):
            paths=[]
            for polygon in polygons:
                chunks=[]
                for i,v in enumerate(polygon):
                    incoming=polygon[i-1]-v;outgoing=polygon[(i+1)%len(polygon)]-v
                    il=float(np.linalg.norm(incoming));ol=float(np.linalg.norm(outgoing))
                    if not il or not ol:continue
                    a=v+incoming*(min(radius,il/2)/il)
                    b=v+outgoing*(min(radius,ol/2)/ol)
                    chunks.append(f'{"M" if not chunks else " L"}{a[0]:.4f} {a[1]:.4f} Q{v[0]:g} {v[1]:g} {b[0]:.4f} {b[1]:.4f}')
                paths.append(''.join(chunks)+' Z')
            path=' '.join(paths)
            xml=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-1 -1 {w+2} {h+2}" id="form-{ident}"><title>{ident}</title><path fill="#000" fill-rule="evenodd" d="{path}"/></svg>'
            score=metrics(mask,render(xml,w,h))
            if score['topology'] and score['iou']>=.98:
                return xml,score,{'radius_px':radius,'epsilon_native_px':epsilon,'loops':len(paths),'vertices':sum(map(len,polygons))}
    return None

def round_batch(workers):
    db=sqlite3.connect(HERE/'slice.sqlite')
    db.execute('create table if not exists rounded_results(sha text primary key,status text,metadata text)')
    with ro(PRIOR/'inventory.sqlite') as old:
        targets=[json.loads(r[0]) for r in old.execute("""select metadata from refined where
            exists(select 1 from json_each(metadata,'$.flags') where value='tiny')
            or json_extract(metadata,'$.isolation.mode')='white_strokes'""")]
    compact={r[0]:json.loads(r[1]).get('compact_review') for r in db.execute('select sha,metadata from improvements')}
    done={r[0] for r in db.execute('select sha from rounded_results')}
    tasks=[(r,compact.get(r['sha'])) for r in targets if r['sha'] not in done]
    print('round targets',len(targets),'pending',len(tasks),flush=True)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for i,r in enumerate(pool.map(round_one,tasks,chunksize=16),1):
            db.execute('insert or replace into rounded_results values (?,?,?)',(r['sha'],r['status'],json.dumps(r)))
            if i%250==0:db.commit()
    db.commit()
    print(*db.execute('select status,count(*) from rounded_results group by 1'),sep='\n',flush=True)

def round_one(task):
    r,compact=task;sha=r['sha']
    out={'sha':sha,'source':r['source'],'status':'no_variant_passed'}
    if compact and compact!='coarse_shape_visible_reading_and_boundary_unverified':
        out['status']='source_detail_unresolved';return out
    try:
        raw=(ROOT/r['path']).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=sha:raise ValueError('crop_hash_mismatch')
        rgb=np.asarray(Image.open(io.BytesIO(raw)).convert('RGB'))
        level,cut=channel(rgb,r['isolation']);mask=level>cut
        if (result:=rounded(mask,sha)) is not None:
            xml,score,geom=result;path,digest=save(sha,xml,'rounded')
            out.update(status='ok',svg=path,sha256=digest,metrics=score,geometry=geom,isolation=r['isolation'])
    except (OSError,ValueError,cv2.error) as e:out.update(status='failed',reason=str(e))
    return out

def save(sha,xml,method):
    p=HERE/'vectors'/method/sha[:2]/(sha+'.svg')
    p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_suffix('.tmp');tmp.write_text(xml);tmp.replace(p)
    return str(p.relative_to(ROOT)),hashlib.sha256(p.read_bytes()).hexdigest()

def process(task):
    r,compact=task;sha=r['sha']
    out={'sha':sha,'source':r['source'],'flags':r['flags'],'compact_review':compact,'variants':{},'prior_svg':str((PRIOR/r['svg']).relative_to(ROOT))}
    try:
        raw=(ROOT/r['path']).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=sha:raise ValueError('crop_hash_mismatch')
        rgb=np.asarray(Image.open(io.BytesIO(raw)).convert('RGB'))
        level,cut=channel(rgb,r['isolation']);base=level>cut
        # A known unresolved blob/mark stays traceable but cannot become a
        # recommended character independently of a better source.
        if compact and compact!='coarse_shape_visible_reading_and_boundary_unverified':
            out['status']='source_detail_unresolved';return out
        if 'tiny' in r['flags'] or r['isolation']['mode']=='white_strokes':
            if (result:=subpixel(level,base,cut,sha)) is not None:
                xml,score,geom=result;path,digest=save(sha,xml,'subpixel')
                out['variants']['subpixel']={'svg':path,'sha256':digest,'metrics':score,'geometry':geom,'isolation':r['isolation']}
            else:out['subpixel_status']='native_agreement_or_topology_gate'
        # Threshold perturbations use source intensity. In negative and
        # dense dark-ink crops, increasing the threshold may recover visible
        # lighter incisions without adding unseen ink.
        if 'dense' in r['flags'] or 'fragmented' in r['flags'] or r['isolation']['mode']=='white_strokes':
            q02,q98=np.percentile(level,[2,98])
            variants={'moderate_strict':min(254,cut+.12*(q98-cut)),
                      'moderate_soft':max(q02+1,cut-.12*(cut-q02))}
            for name,t in variants.items():
                mask=level>t
                if not mask.any() or np.array_equal(mask,base):continue
                try:
                    xml,score,eps,loops,vertices=geometry(mask,sha)
                    path,digest=save(sha,xml,name)
                    out['variants'][name]={'svg':path,'sha256':digest,'metrics':score,'geometry':{'epsilon_native_px':eps,'loops':loops,'vertices':vertices},
                                           'isolation':dict(r['isolation'],mode=name),'effective_intensity_threshold':float(t),'baseline_agreement':metrics(base,mask)}
                except ValueError as e:out[name+'_status']=str(e)
        out['status']='variants_ready' if out['variants'] else 'no_variant_passed'
    except (OSError,ValueError,cv2.error) as e:
        out['status']='failed';out['reason']=str(e)
    return out

def run(workers):
    db=sqlite3.connect(HERE/'slice.sqlite')
    db.execute('create table if not exists improvements(sha text primary key,status text,metadata text)')
    with ro(PRIOR/'remediation/remediation.sqlite') as rem:
        tiny={r['sha']:r['decision'] for r in rem.execute('select sha,decision from tiny_review')}
    with ro(PRIOR/'inventory.sqlite') as old:
        tasks=[json.loads(r[0]) for r in old.execute("""select metadata from refined where
            exists(select 1 from json_each(metadata,'$.flags') where value in ('tiny','dense','fragmented'))
            or json_extract(metadata,'$.isolation.mode')='white_strokes'""")]
    done={r[0] for r in db.execute('select sha from improvements')}
    pending=[(r,tiny.get(r['sha'])) for r in tasks if r['sha'] not in done]
    print('targets',len(tasks),'pending',len(pending),flush=True)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for i,r in enumerate(pool.map(process,pending,chunksize=16),1):
            db.execute('insert or replace into improvements values (?,?,?)',(r['sha'],r['status'],json.dumps(r)))
            if i%250==0:db.commit()
    db.commit()
    print(*db.execute('select status,count(*) from improvements group by 1'),sep='\n',flush=True)

if __name__=='__main__':
    if sys.argv[1]=='round':round_batch(int(sys.argv[2]))
    else:run(int(sys.argv[1]))
