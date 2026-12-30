import collections,hashlib,io,json,sqlite3,subprocess
from pathlib import Path
from PIL import Image,ImageDraw
from workflow import HERE,ROOT
from recover import OUT
from final_review import fit

db=sqlite3.connect(OUT/'remediation.sqlite')
def svg_image(path):
    return Image.open(io.BytesIO(subprocess.check_output(['rsvg-convert','-w','180',str(path)]))).convert('RGBA')
def pick(items,n):
    return sorted(items,key=lambda r:hashlib.sha256((r[0]['sha']+'rim-stratified-v1').encode()).hexdigest())[:n]
def context(r,a):
    if not a.get('context_box'):return None
    page=Image.open(ROOT/a['context_path']).convert('RGB')
    x,y,ex,ey=a['context_box'];im=page.crop((x,y,ex,ey))
    draw=ImageDraw.Draw(im)
    bx,by,c,d=a['original_box'];draw.rectangle((bx-x,by-y,c-x-1,d-y-1),outline='#d62828',width=max(1,round(min(im.size)/100)))
    if a.get('recovered_box'):
        bx,by,c,d=a['recovered_box'];draw.rectangle((bx-x,by-y,c-x-1,d-y-1),outline='#137bba',width=max(1,round(min(im.size)/100)))
    return im

def sheet(items,name):
    # One pair per horizontal row: source crop, old SVG, page context,
    # proposed SVG. Context has source crop outlined red, proposed bounds blue.
    out=OUT/'review';out.mkdir(exist_ok=True)
    for start in range(0,len(items),12):
        batch=items[start:start+12];canvas=Image.new('RGB',(1100,len(batch)*170),'white');draw=ImageDraw.Draw(canvas)
        index=[]
        for i,(r,a,stratum) in enumerate(batch):
            y=i*170
            im=Image.open(ROOT/r['path']).convert('RGB')
            panels=[('crop',im),('old SVG',svg_image(HERE/r['svg'])),('context',context(r,a)),('candidate SVG',svg_image(OUT/a['svg']) if a.get('svg') else None)]
            for j,(label,pic) in enumerate(panels):
                x=270*j;draw.text((x+8,y+1),label,fill='black')
                if pic is not None:
                    pic=fit(pic,250,125);canvas.paste(pic,(x+(250-pic.width)//2,y+17),pic if pic.mode=='RGBA' else None)
            draw.text((8,y+143),f"{start+i+1:02d} {r['source'].split(':')[-1]} {r['sha'][:12]} {r['width']}x{r['height']} {a['status']} {a.get('outside_fraction',0):.2%} {stratum}",fill='black')
            draw.line((0,y+166,1100,y+166),fill='#ddd')
            index.append({'row':start+i+1,'stratum':stratum,'original':r,'attempt':a})
        canvas.save(out/f'{name}-{start//12+1:02d}.png')
        (out/f'{name}-{start//12+1:02d}.json').write_text(json.dumps(index,indent=2))

def main():
    rows=[(json.loads(t),json.loads(a)) for t,a in db.execute('select t.metadata,a.metadata from targets t join attempts a using(sha)')]
    rim=[(r,a) for r,a in rows if 'rim_touch' in r['flags']]
    groups=collections.defaultdict(list)
    for r,a in rim:
        key=(r['source'],a['status'])
        groups[key].append((r,a))
    samples=[]
    for (source,status),items in sorted(groups.items()):
        if status=='candidate':
            minor=[x for x in items if x[1]['outside_fraction']<.01]
            substantial=[x for x in items if x[1]['outside_fraction']>=.01]
            if minor:samples.extend((r,a,'minor-extension') for r,a in pick(minor,1))
            if substantial:
                r,a=max(substantial,key=lambda x:x[1]['outside_fraction'])
                samples.append((r,a,'largest-extension'))
        elif status=='no_local_context':
            for label,subset in [('tiny',[x for x in items if 'tiny' in x[0]['flags']]),('other',[x for x in items if 'tiny' not in x[0]['flags']])]:
                if subset:samples.extend((r,a,'missing-context-'+label) for r,a in pick(subset,1))
        else:samples.extend((r,a,status) for r,a in pick(items,1))
    sheet(samples,'rim')
    priority=[(r,a,'tiny-or-fragmented') for r,a in rows if a['status']=='candidate' and any(f in r['flags'] for f in ('tiny','fragmented'))]
    sheet(priority,'priority')
    high=[(r,a,'large-extension') for r,a in rows if a['status']=='candidate' and a['outside_fraction']>=.05]
    sheet(high,'large-extension')
    target=next((r,a,'reported-blob') for r,a in rows if r['sha'].startswith('17256c386'))
    sheet([target],'reported-blob')
    (OUT/'review'/'sample-counts.json').write_text(json.dumps({'rim':len(samples),'priority':len(priority),'large':len(high),'target':1},indent=2))
    print('rim sample',len(samples),'priority',len(priority),'large',len(high),flush=True)

if __name__=='__main__':main()
