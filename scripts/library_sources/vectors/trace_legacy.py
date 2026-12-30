"""Bounded six-glyph trace. Rebuild uses exact existing CODH adapter only."""
import sys, json, hashlib, os, math, sqlite3
from pathlib import Path
from collections import defaultdict, deque
from PIL import Image, ImageDraw
ROOT = Path(os.environ['SEALLIB_BUILD_DIR']).resolve()
HERE = ROOT / 'vectors'
IDS_PATH = Path(os.environ['SEALLIB_DATASETS']) / 'library-inputs/curation/legacy-trace-ids.json'
IDS = json.loads(IDS_PATH.read_text(encoding='utf-8'))

def components(points, diagonal=False):
    remaining=set(points); out=[]
    ds=[(1,0),(-1,0),(0,1),(0,-1)]
    if diagonal: ds += [(1,1),(1,-1),(-1,1),(-1,-1)]
    while remaining:
        start=min(remaining); remaining.remove(start); q=[start]; found={start}
        for x,y in q:
            for dx,dy in ds:
                p=x+dx,y+dy
                if p in remaining: remaining.remove(p); found.add(p); q.append(p)
        out.append(found)
    return out

def contours(points):
    # Oriented grid boundary edges; opposite edges cancel. At diagonal
    # contacts turn right to retain separate 4-connected ink components.
    edges=set()
    for x,y in points:
        corners=[(x,y),(x+1,y),(x+1,y+1),(x,y+1)]
        for a,b in zip(corners,corners[1:]+corners[:1]):
            if (b,a) in edges: edges.remove((b,a))
            else: edges.add((a,b))
    outgoing=defaultdict(set)
    for a,b in edges: outgoing[a].add(b)
    dirs=[(1,0),(0,1),(-1,0),(0,-1)]
    loops=[]
    while edges:
        a,b=min(edges); start=a; pts=[a]
        while True:
            edges.remove((a,b)); outgoing[a].remove(b)
            if b==start: break
            pts.append(b)
            d=dirs.index((b[0]-a[0],b[1]-a[1]))
            choices=outgoing[b]
            nextp=next(( (b[0]+dirs[k%4][0],b[1]+dirs[k%4][1]) for k in [d+1,d,d-1,d+2] if (b[0]+dirs[k%4][0],b[1]+dirs[k%4][1]) in choices),None)
            assert nextp is not None
            a,b=b,nextp
        # Only redundant collinear vertices removed; exact unit-pixel boundary.
        reduced=[p for i,p in enumerate(pts) if (p[0]-pts[i-1][0],p[1]-pts[i-1][1])!=(pts[(i+1)%len(pts)][0]-p[0],pts[(i+1)%len(pts)][1]-p[1])]
        assert len(reduced)>=4
        loops.append(reduced)
    return loops

def area(loop): return sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(loop,loop[1:]+loop[:1]))/2
def path(loops): return " ".join("M"+" L".join(f"{x} {y}" for x,y in loop)+"Z" for loop in loops)
def trace(im,threshold):
    w,h=im.size; px=im.load()
    raw={(x,y) for y in range(h) for x in range(w) if px[x,y][0]-px[x,y][1]>=threshold}
    cc=components(raw)
    ink=set().union(*(c for c in cc if len(c)>=4))
    if not ink: raise ValueError("empty mask")
    loops=contours(ink)
    # Exact area + pixel-centre fill independently checked in tests.
    assert sum(map(area,loops))==len(ink)
    xs,ys=zip(*ink)
    bbox=[min(xs),min(ys),max(xs)+1,max(ys)+1]
    mask=Image.new("L",(w,h)); mask.putdata([255 if (x,y) in ink else 0 for y in range(h) for x in range(w)])
    return dict(threshold=threshold,loops=loops,bbox=bbox,inkPixels=len(ink),removedPixels=len(raw)-len(ink),
                outerLoops=sum(area(l)>0 for l in loops),holeLoops=sum(area(l)<0 for l in loops),
                touchingCropEdge=any(x in (0,w-1) or y in (0,h-1) for x,y in ink)),mask

def main():
    data=[]
    with sqlite3.connect((ROOT/'codh/catalog.sqlite').as_uri()+'?mode=ro',uri=True) as db:
        db.row_factory=sqlite3.Row
        for char,ids in IDS.items():
            for ident in ids:
                asset=db.execute('SELECT a.*,s.license FROM assets a JOIN sources s USING(source_id) WHERE asset_id=?',(ident,)).fetchone()
                assert asset['character']==char and asset['label_status']=='source_label' and asset['license']=='CC BY-SA'
                path=ROOT/asset['path']; raw=path.read_bytes()
                assert hashlib.sha256(raw).hexdigest()==asset['sha256']
                im=Image.open(path).convert('RGB')
                variants={label:trace(im,threshold)[0] for label,threshold in [('soft',35),('balanced',45),('strict',55)]}
                data.append(dict(id=ident,character=char,size=list(im.size),record={'fields':{'Image SHA-256':asset['sha256']}},variants=variants))
    (HERE/'legacy-glyphs.json').write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')))

if __name__=='__main__':main()
