import ctypes as C
from ctypes.util import find_library
import hashlib
import io
import json
import os
import sqlite3
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor

import cv2
import numpy as np
from PIL import Image
from workflow import HERE,ROOT,isolate,metrics,topology,svg

def bind(lib,name,args,result):
    fn=getattr(lib,name);fn.argtypes=args;fn.restype=result
    return fn

P=C.c_void_p; I=C.c_int; D=C.c_double
cairo=C.CDLL(find_library('cairo') or '/opt/homebrew/lib/libcairo.dylib')
rsvg=C.CDLL(find_library('rsvg-2') or '/opt/homebrew/lib/librsvg-2.dylib')
gobj=C.CDLL(find_library('gobject-2.0') or '/opt/homebrew/lib/libgobject-2.0.dylib')
surface_create=bind(cairo,'cairo_image_surface_create',[I,I,I],P)
context_create=bind(cairo,'cairo_create',[P],P)
context_destroy=bind(cairo,'cairo_destroy',[P],None)
surface_destroy=bind(cairo,'cairo_surface_destroy',[P],None)
surface_flush=bind(cairo,'cairo_surface_flush',[P],None)
surface_data=bind(cairo,'cairo_image_surface_get_data',[P],P)
surface_stride=bind(cairo,'cairo_image_surface_get_stride',[P],I)
handle_create=bind(rsvg,'rsvg_handle_new_from_data',[C.c_char_p,C.c_size_t,P],P)
render_document=bind(rsvg,'rsvg_handle_render_document',[P,P,P,P],I)
unref=bind(gobj,'g_object_unref',[P],None)

def render(xml,w,h):
    raw=xml.encode()
    handle=handle_create(raw,len(raw),None)
    if not handle: raise ValueError('invalid_svg')
    surface=surface_create(2,w+2,h+2)  # CAIRO_FORMAT_A8
    cr=context_create(surface)
    try:
        rect=(D*4)(0,0,w+2,h+2)
        if not render_document(handle,cr,C.byref(rect),None):
            raise ValueError('svg_render_failed')
        surface_flush(surface)
        stride=surface_stride(surface)
        data=np.frombuffer(C.string_at(surface_data(surface),stride*(h+2)),dtype=np.uint8).reshape(h+2,stride)[:,:w+2]
        if data[0].any() or data[-1].any() or data[:,0].any() or data[:,-1].any():
            raise ValueError('render_clipped_padding')
        return data[1:-1,1:-1]>=128
    finally:
        context_destroy(cr);surface_destroy(surface);unref(handle)

def exact_loops(mask):
    padded=np.pad(mask,1)
    # Oriented boundary edges, including those at crop edges.
    outgoing=defaultdict(set)
    dirs=[(1,0),(0,1),(-1,0),(0,-1)]
    neighbors=[padded[:-2,1:-1],padded[1:-1,2:],padded[2:,1:-1],padded[1:-1,:-2]]
    starts=[(0,0),(1,0),(1,1),(0,1)]
    for direction,(adj,(ox,oy)) in enumerate(zip(neighbors,starts)):
        ys,xs=np.nonzero(mask&~adj)
        for x,y in zip(xs.tolist(),ys.tolist()):
            outgoing[(x+ox,y+oy)].add(direction)
    loops=[]
    while outgoing:
        start=next(iter(outgoing));point=start;direction=min(outgoing[point])
        vertices=[]
        while True:
            vertices.append(point)
            choices=outgoing[point]
            choices.remove(direction)
            if not choices: del outgoing[point]
            dx,dy=dirs[direction]
            point=(point[0]+dx,point[1]+dy)
            if point==start: break
            choices=outgoing[point]
            direction=next(k%4 for k in (direction+1,direction,direction-1,direction+2) if k%4 in choices)
        loops.append([p for i,p in enumerate(vertices)
                      if (p[0]-vertices[i-1][0],p[1]-vertices[i-1][1]) !=
                      (vertices[(i+1)%len(vertices)][0]-p[0],vertices[(i+1)%len(vertices)][1]-p[1])])
    return loops

def choose(rgb,red):
    mask,info=isolate(rgb,red)
    flags=[]
    if info['spread']<18: flags.append('faint')
    if min(mask.shape)<40: flags.append('tiny')
    if mask.mean()>.65: flags.append('dense')
    if not mask.any():
        mask,info=isolate(rgb,red,'soft')
        flags.append('soft_recovery')
    if mask.any() and (mask[0].any() or mask[-1].any() or mask[:,0].any() or mask[:,-1].any()):
        flags.append('rim_touch')
    if mask.any() and topology(mask)[0]>max(12,mask.sum()/100):
        flags.append('fragmented')
    return mask,info,flags

def cleanup(mask):
    n,labels,stats,_=cv2.connectedComponentsWithStats(mask.astype(np.uint8),connectivity=4)
    keep=stats[:,cv2.CC_STAT_AREA]>1;keep[0]=False
    return keep[labels]

def simplify(loops,epsilon):
    return [cv2.approxPolyDP(np.asarray(loop,dtype=np.float32),epsilon,True)[:,0].tolist() for loop in loops]

def geometry(mask,sha):
    h,w=mask.shape
    loops=exact_loops(mask)
    if not loops: raise ValueError('empty_ink')
    # A closed compound path retains pixel topology. Try bounded geometric
    # simplification and validate the serialized SVG with librsvg.
    for epsilon in (.65,.35,0):
        candidate=simplify(loops,epsilon) if epsilon else loops
        if any(len(loop)<3 for loop in candidate): continue
        xml=svg(candidate,w,h,sha)
        b=render(xml,w,h)
        score=metrics(mask,b)
        if score['iou']>=.98 and score['topology']:
            return xml,score,epsilon,len(candidate),sum(map(len,candidate))
    raise ValueError('geometry_validation_failed')

def save(sha,xml,folder):
    loc=HERE/folder/sha[:2]/(sha+'.svg')
    loc.parent.mkdir(parents=True,exist_ok=True)
    tmp=loc.with_suffix('.tmp')
    tmp.write_text(xml);os.replace(tmp,loc)
    return str(loc.relative_to(HERE))

def process(task):
    sha,path,source,origin=task
    rec={'sha':sha,'path':path,'source':source,'origin':origin,'version':2}
    try:
        raw=(ROOT/path).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=sha: raise ValueError('hash_mismatch')
        rgb=np.asarray(Image.open(io.BytesIO(raw)).convert('RGB'))
        h,w=rgb.shape[:2]
        red=source.endswith(':TE00001')
        mask,info,flags=choose(rgb,red)
        xml,score,epsilon,loops,vertices=geometry(mask,sha)
        rec.update(status='ok',width=w,height=h,flags=flags,components=topology(mask)[0],holes=topology(mask)[1],
                   ink_fraction=float(mask.mean()),isolation=info,metrics=score,svg=save(sha,xml,'final-svg'),
                   loops=loops,vertices=vertices,epsilon=epsilon,alternatives={})
        # Keep alternatives for threshold sensitivity, polarity ambiguity and
        # isolated speck removal. They remain explicit review options.
        variants={}
        if 'faint' in flags or 'fragmented' in flags:
            variants['soft']=isolate(rgb,red,'soft')[0]
            variants['strict']=isolate(rgb,red,'strict')[0]
        if 'fragmented' in flags:
            variants['cleaned']=cleanup(mask)
        if 'dense' in flags:
            variants['inverse']=~mask
        for label,alt in variants.items():
            if alt.any() and not np.array_equal(alt,mask):
                try:
                    ax,sc,ep,_,_=geometry(alt,sha)
                    rec['alternatives'][label]={'svg':save(sha,ax,'alternatives/'+label),'mask_agreement':metrics(mask,alt),'metrics':sc,'epsilon':ep}
                except ValueError as exc:
                    rec['alternatives'][label]={'error':str(exc)}
    except (OSError,ValueError,cv2.error) as e:
        rec.update(status='failed',reason=str(e))
    return rec

def run(workers):
    db=sqlite3.connect(HERE/'inventory.sqlite')
    db.execute('create table if not exists refined(sha text primary key,status text,metadata text)')
    tasks=db.execute('''select sha,path,source,origin from records where available=1 and sha not in (select sha from refined where status='ok') group by sha order by source,sha''').fetchall()
    print('pending',len(tasks),flush=True)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for i,r in enumerate(pool.map(process,tasks,chunksize=16),1):
            db.execute('insert or replace into refined values (?,?,?)',(r['sha'],r['status'],json.dumps(r)))
            if i%500==0: db.commit()
            if i%5000==0: print(i,'/',len(tasks),flush=True)
    db.commit()
    print(*db.execute('select status,count(*) from refined group by status'),sep='\n',flush=True)

if __name__=='__main__': run(int(sys.argv[1]))
