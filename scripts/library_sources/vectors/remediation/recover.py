import hashlib,io,json,sqlite3,sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from workflow import HERE,ROOT,topology,metrics
from refine import geometry

OUT=HERE/'remediation'
cv2.setNumThreads(1)

def matched(old,new):
    if old.shape!=new.shape:return False
    diff=np.abs(old.astype(np.int16)-new.astype(np.int16))
    return float(diff.mean())<=3 and float(np.percentile(diff,95))<=12

def bounds(mask,pad=0):
    ys,xs=np.nonzero(mask)
    if not len(xs):return None
    h,w=mask.shape
    return (max(0,int(xs.min())-pad),max(0,int(ys.min())-pad),
            min(w,int(xs.max())+1+pad),min(h,int(ys.max())+1+pad))

def joined_mask(mask,box):
    x0,y0,x1,y1=box
    _,labels=cv2.connectedComponents(mask.astype(np.uint8),connectivity=8)
    inside=np.unique(labels[y0:y1,x0:x1]);inside=inside[inside!=0]
    joined=np.isin(labels,inside)
    joined[y0:y1,x0:x1]=mask[y0:y1,x0:x1]
    return joined

def extension(mask,box):
    joined=joined_mask(mask,box)
    x0,y0,x1,y1=box
    return bounds(joined),int(joined.sum()-joined[y0:y1,x0:x1].sum())

def fixed_mask(rgb,info):
    channel=info['channel']
    if channel=='R-G':
        level=np.maximum(rgb[:,:,0].astype(np.int16)-rgb[:,:,1],0)
    else:
        level=255-cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)
    mask=level>info['cut']
    if channel=='lightness' or info['mode']=='white_strokes':mask=~mask
    return mask

def inventory():
    db=sqlite3.connect((OUT/'remediation.sqlite').as_uri(),uri=True)
    db.execute('create table if not exists targets(sha text primary key,metadata text,context_path text,box text,record_id text,context_kind text)')
    db.execute("attach database ? as old",((HERE/'inventory.sqlite').as_uri()+'?mode=ro&immutable=1',))
    db.execute("attach database ? as codh",(f'file:{ROOT/"codh/catalog.sqlite"}?mode=ro&immutable=1',))
    # One candidate per byte-identical group. Prefer an exact local page
    # association over the arbitrary leader of the previous trace.
    rows=db.execute("""select sha,metadata from old.refined where
      exists(select 1 from json_each(metadata,'$.flags') where value in ('rim_touch','tiny','fragmented','dense','low_contrast_stratum'))""").fetchall()
    primary={sha:json.loads(meta) for sha,meta in rows}
    contexts={}
    for sha,path,x,y,w,h,aid in db.execute("""select a.sha256,p.local_page_path,a.x,a.y,a.width_px,a.height_px,a.asset_id
        from codh.assets a join codh.pages p on p.source_id=a.source_id and p.image_id=a.image_id
        where p.local_page_path is not null and a.x is not null and a.y is not null order by a.asset_id"""):
        if sha in primary and sha not in contexts and (ROOT/path).is_file():
            contexts[sha]=(path,[x,y,x+w,y+h],aid,'codh_page')
    guxi=json.loads((ROOT/'guxi/catalog/catalog.json').read_text())
    guxi_by={r['key']:r for r in guxi['records']}
    for sha,origin,ident,meta,path in db.execute("select sha,origin,id,metadata,path from old.records where origin!='codh' order by origin desc"):
        if sha not in primary or sha in contexts:continue
        r=json.loads(meta);p=ROOT/path
        if origin.startswith('luo'):
            page=(p.parent.parent/r['page']).resolve()
            box=r['crop']['box'];kind='luo_page'
        elif origin.startswith('szsf'):
            page=(p.parent.parent/r['page_image']).resolve()
            box=r['bbox'];kind='szsf_page'
        elif origin=='guxi-whole-impression':
            key=json.loads(r['metadata_json'])['catalog_record_key']
            rec=guxi_by[key]
            cell=rec['deskewed_boxes_xyxy_px']['cell']
            seal=rec['deskewed_boxes_xyxy_px']['seal']
            box=[seal[0]-cell[0],seal[1]-cell[1],seal[2]-cell[0],seal[3]-cell[1]]
            page=ROOT/'guxi/catalog'/rec['files']['cell'];kind='guxi_cell'
        else:continue
        if page.is_file():contexts[sha]=(str(page.relative_to(ROOT)),box,ident,kind)
    for sha,r in primary.items():
        path,box,record,kind=contexts.get(sha,(None,None,None,None))
        db.execute('insert or replace into targets values (?,?,?,?,?,?)',(sha,json.dumps(r),path,json.dumps(box),record,kind))
    db.commit()
    print('targets',len(primary),'local context',len(contexts),flush=True)
    print(*db.execute('select context_kind,count(*) from targets group by context_kind'),sep='\n',flush=True)

def run_page(task):
    path,items=task
    try:
        raw=(ROOT/path).read_bytes()
        context_hash=hashlib.sha256(raw).hexdigest()
        page=np.asarray(Image.open(io.BytesIO(raw)).convert('RGB'))
    except OSError as e:
        return [{'sha':r['sha'],'status':'context_read_failed','reason':str(e)} for r,box,ident,kind in items]
    H,W=page.shape[:2];out=[]
    for r,box,ident,kind in items:
        sha=r['sha'];x0,y0,x1,y1=box
        rec={'sha':sha,'status':'review','context_path':path,'context_sha256':context_hash,'original_box':box,'record_id':ident,'context_kind':kind}
        try:
            original=np.asarray(Image.open(ROOT/r['path']).convert('RGB'))
            if not (0<=x0<x1<=W and 0<=y0<y1<=H) or not matched(original,page[y0:y1,x0:x1]):
                rec['status']='registration_failed';out.append(rec);continue
            w=x1-x0;h=y1-y0;pad=max(5,min(32,round(.12*min(w,h))))
            left,top,right,bottom=max(0,x0-pad),max(0,y0-pad),min(W,x1+pad),min(H,y1+pad)
            rgb=page[top:bottom,left:right];inner=(x0-left,y0-top,x1-left,y1-top)
            mask=fixed_mask(rgb,r['isolation']);base=fixed_mask(original,r['isolation'])
            ix,iy,jx,jy=inner
            rec['registration_mae']=float(np.abs(original.astype(np.int16)-page[y0:y1,x0:x1].astype(np.int16)).mean())
            rec['context_box']=[left,top,right,bottom]
            rec['inner_agreement']=metrics(base,mask[iy:jy,ix:jx])
            # Preserve the registered page pixels in the inner region.
            joined=joined_mask(mask,inner)
            b,outer=extension(mask,inner)
            rec['outside_connected_pixels']=outer
            rec['outside_fraction']=outer/max(1,int(base.sum()))
            rec['context_edge_touch']=bool(joined[0].any() or joined[-1].any() or joined[:,0].any() or joined[:,-1].any())
            if rec['inner_agreement']['iou']<.90:
                rec['status']='threshold_registration_review'
            elif outer==0:
                rec['status']='no_connected_continuation'
            elif rec['context_edge_touch'] or rec['outside_fraction']>.35 or kind=='szsf_page':
                rec['status']='ambiguous_context'
            else:
                # Include the original rectangle and connected continuation,
                # with a small margin inside the actual source window.
                bx,by,ex,ey=b
                cropbox=(max(0,min(ix,bx)-2),max(0,min(iy,by)-2),
                         min(rgb.shape[1],max(jx,ex)+2),min(rgb.shape[0],max(jy,ey)+2))
                a,b,c,d=cropbox;candidate=joined[b:d,a:c]
                crop=rgb[b:d,a:c]
                rec['recovered_box']=[left+a,top+b,left+c,top+d]
                rec['candidate_crop_sha256']=hashlib.sha256(crop.tobytes()).hexdigest()
                xml,score,eps,loops,vertices=geometry(candidate,sha)
                target=OUT/'candidates'/sha[:2];target.mkdir(parents=True,exist_ok=True)
                svg_path=target/(sha+'.svg');tmp=svg_path.with_suffix('.tmp');tmp.write_text(xml);tmp.replace(svg_path)
                png_path=target/(sha+'.png');Image.fromarray(crop).save(png_path)
                rec.update(status='candidate',svg=str(svg_path.relative_to(OUT)),crop=str(png_path.relative_to(OUT)),metrics=score,epsilon=eps,loops=loops,vertices=vertices)
        except (OSError,ValueError,cv2.error) as e:
            rec.update(status='processing_failed',reason=str(e))
        out.append(rec)
    return out

def run(workers):
    db=sqlite3.connect((OUT/'remediation.sqlite').as_uri(),uri=True)
    db.execute('create table if not exists attempts(sha text primary key,status text,metadata text)')
    groups=defaultdict(list)
    for sha,meta,path,box,ident,kind in db.execute("select * from targets where sha not in (select sha from attempts)"):
        if not path:
            r={'sha':sha,'status':'no_local_context'}
            db.execute('insert or replace into attempts values (?,?,?)',(sha,r['status'],json.dumps(r)))
        else:groups[path].append((json.loads(meta),json.loads(box),ident,kind))
    db.commit()
    print('pending pages/cells',len(groups),'targets',sum(map(len,groups.values())),flush=True)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for i,rs in enumerate(pool.map(run_page,groups.items(),chunksize=1),1):
            for r in rs:db.execute('insert or replace into attempts values (?,?,?)',(r['sha'],r['status'],json.dumps(r)))
            if i%50==0:db.commit();print(i,'/',len(groups),flush=True)
    db.commit()
    print(*db.execute('select status,count(*) from attempts group by status'),sep='\n',flush=True)

if __name__=='__main__':
    if sys.argv[1]=='inventory':inventory()
    else:run(int(sys.argv[2]))
