import collections,json,sqlite3,io,subprocess
from PIL import Image,ImageDraw
import numpy as np
from workflow import HERE,ROOT,isolate,metrics
from refine import choose

def render(path):
    return Image.open(io.BytesIO(subprocess.check_output(['rsvg-convert',str(path)]))).convert('RGBA')

def fit(im,w,h):
    factor=min(w/im.width,h/im.height)
    return im.resize((max(1,round(im.width*factor)),max(1,round(im.height*factor))),Image.Resampling.NEAREST if factor>1 else Image.Resampling.LANCZOS)

def sheet(rows,name,alternatives=False):
    cols=2 if alternatives else 4
    cellw=520 if alternatives else 260
    cellh=175
    canvas=Image.new('RGB',(cols*cellw,((len(rows)+cols-1)//cols)*cellh),'white')
    draw=ImageDraw.Draw(canvas)
    index=[]
    for i,r in enumerate(rows):
        x=(i%cols)*cellw;y=(i//cols)*cellh
        crop=Image.open(ROOT/r['path']).convert('RGB')
        imgs=[('crop',crop),('primary',render(HERE/r['svg']))]
        if alternatives:
            imgs.extend((k,render(HERE/v['svg'])) for k,v in r['alternatives'].items() if 'svg' in v)
        imgs=imgs[:5]
        slot=cellw//len(imgs)
        for j,(label,p) in enumerate(imgs):
            p=fit(p,slot-12,125)
            canvas.paste(p,(x+j*slot+(slot-p.width)//2,y+14),p if p.mode=='RGBA' else None)
            draw.text((x+j*slot+4,y),label,fill='black')
        draw.text((x+4,y+141),f"{r['source'].split(':')[-1]} {r['sha'][:12]} {r['width']}x{r['height']}",fill='black')
        draw.text((x+4,y+154),f"IoU {r['metrics']['iou']:.3f} "+','.join(r['flags'])[:35],fill='black')
        index.append(r)
    canvas.save(HERE/'review'/f'{name}.png')
    (HERE/'review'/f'{name}.json').write_text(json.dumps(index,indent=2))

def main():
    (HERE/'review').mkdir(exist_ok=True)
    db=sqlite3.connect(HERE/'inventory.sqlite')
    rows=[json.loads(x[0]) for x in db.execute("select metadata from refined where status='ok'")]
    by=collections.defaultdict(list)
    for r in rows: by[r['source']].append(r)
    sample=[min(rs,key=lambda r:abs(r['ink_fraction']-.25)) for s,rs in sorted(by.items())]
    for i in range(0,len(sample),24): sheet(sample[i:i+24],f'sources-{i//24+1}')
    for flag in ['faint','tiny','rim_touch','fragmented','dense','soft_recovery']:
        rs=sorted([r for r in rows if flag in r['flags']],key=lambda r:r['sha'])
        if rs:
            sample=[rs[i] for i in sorted(set(np.linspace(0,len(rs)-1,min(24,len(rs)),dtype=int)))]
            sheet(sample,flag,flag in ['faint','fragmented','dense','soft_recovery'])
    for origin in ['luo-forms-KavjUjd2','luo-proposal','guxi-whole-impression','szsf-glyph','szsf-whole_seal']:
        rs=sorted([r for r in rows if r['origin']==origin],key=lambda r:r['sha'])
        if rs: sheet([rs[i] for i in sorted(set(np.linspace(0,len(rs)-1,min(24,len(rs)),dtype=int)))],origin)
    rs=sorted(rows,key=lambda r:r['metrics']['iou'])[:24]
    sheet(rs,'lowest-agreement')
if __name__=='__main__': main()
