"""Page-local sequence of ink bands. Train on the previous pilot only."""
import json, random, hashlib
from collections import Counter
from survey import D, page, Image, ImageDraw
from layout import ink
P=D/'pilot'
def rows(path):return [json.loads(s) for s in path.read_text().splitlines()]
def save(path,data):path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
def lines(path,data):path.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in data))
def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def pid(v,p):return f'v{v}-p{p:03}'
layouts={pid(r['volume'],r['pdf_page']):r for r in rows(D/'inputs/layout.jsonl') if r['columns']}
pending={r['id']:r for r in rows(D/'inputs/pending.jsonl')}
held=json.loads((D/'split.json').read_text())['holdout']
prior={r['id']:r for r in rows(D/'inputs/spacing-test.jsonl')}
assert set(held)<=pending.keys() and not {c[:7] for c in prior}&pending.keys()
def image(key):
    path=P/'pages'/f'{key}.png'
    if path.exists():return Image.open(path).convert('RGB')
    r=layouts[key]
    im=page(r['volume'],r['pdf_page'])
    assert list(im.size)==r['px']
    return im

def features(mask,col):
    l,t,r,b=col['body']
    bands=col['body_ink']
    dims=[]
    for a,z in bands:
        strip=mask.crop((l,a,r,z))
        x,_,u,_=strip.getbbox()
        # Width, height, horizontal displacement, ink area and coarse edge mass.
        bins=list(strip.resize((5,1),Image.Resampling.BOX).tobytes())
        dims.append([u-x,z-a,abs((x+u)-(r-l)),sum(bins),bins[0]+bins[-1],bins[2],
                     sum(bins[1:4])-3*bins[2]])
    pad=[-1]*7
    outputs=[]
    for j,(a,z) in enumerate(bands):
        prev=a-bands[j-1][1] if j else 999
        after=bands[j+1][0]-z if j+1<len(bands) else 999
        second=a-bands[j-2][1] if j>1 else 999
        third=a-bands[j-3][0] if j>2 else 999
        outputs.append(dims[j]+[prev,after,prev-after,second,third,a-t,j,len(bands)-j]+
                       (dims[j-1] if j else pad)+(dims[j+1] if j+1<len(bands) else pad)+
                       (dims[j-2][:2] if j>1 else pad[:2]))
    return outputs

def target(span,ref):
    a,z=span
    for top,end in ref['selected']:
        if a==top:return 'start'
        if top<a and z<=end:return 'join'
    if ref['kind']=='excluded':return 'exclude'
    # Short terminal blocks are citation proxies. Never transcribe them.
    last=max((b for _,b in ref['selected'] if b<a),default=None)
    if last and z-a<=55 and a-last>=40:return 'mark_like'
    return 'context'

def tree(samples,rng,depth=0):
    count=Counter(y for x,y in samples)
    if len(count)==1 or len(samples)<5 or depth>=12:return count.most_common(1)[0][0]
    best=None
    for f in rng.sample(range(len(samples[0][0])),8):
        ordered=sorted((x[f],y) for x,y in samples)
        left=Counter();right=count.copy()
        for n,(val,y) in enumerate(ordered[:-1],1):
            left[y]+=1;right[y]-=1
            if val==ordered[n][0]:continue
            score=sum(c*c for c in left.values())/n+sum(c*c for c in right.values())/(len(samples)-n)
            if best is None or score>best[0]:best=(score,f,(val+ordered[n][0])/2)
    if not best:return count.most_common(1)[0][0]
    _,f,cut=best
    return [f,cut,tree([s for s in samples if s[0][f]<=cut],rng,depth+1),
                  tree([s for s in samples if s[0][f]>cut],rng,depth+1)]
def train():
    bypage={}
    for k in layouts:
        if k in pending:continue
        mask=ink(image(k))
        samples=[]
        for col in layouts[k]['columns']:
            ref=prior[f"{k}-c{col['c']}"]
            for x,span in zip(features(mask,col),col['body_ink']):
                samples.append((x,target(span,ref)))
        bypage[k]=samples
    assert len(bypage)==16
    rng=random.Random(1930)
    samples=sum(bypage.values(),[])
    print('Training bands',Counter(y for x,y in samples))
    return [tree(rng.choices(samples,k=len(samples)),rng) for _ in range(55)]

def votes(model,x):
    c=Counter()
    for node in model:
        while isinstance(node,list):
            i,t,left,right=node
            node=left if x[i]<=t else right
        c[node]+=1
    return c

def predict(model,mask,col):
    outputs=[];spans=[]
    bands=col['body_ink']
    for j,((a,b),x) in enumerate(zip(bands,features(mask,col))):
        v=votes(model,x)
        start=v['start']/len(model)
        role=v.most_common(1)[0][0]
        # Only join across a short gap and within the observed single-form scale.
        near=spans and 0<=a-spans[-1][1]<=16 and b-spans[-1][0]<=135
        if near and (v['join']>=len(model)*.22 or
                     (a-spans[-1][1]<=7 and spans[-1][1]-spans[-1][0]<=30 and x[0]<=75)):
            spans[-1][1]=b
            role='join'
        elif start>=.47 and (b-a>=6 or start>=.70):
            spans.append([a,b]);role='start'
        elif role in ['join','start']:role='uncertain'
        outputs.append(dict(y=[a,b],role=role,votes=dict(v)))
    return dict(predicted=spans,bands=outputs)

def infer(k,model,im):
    mask=ink(im)
    return [dict(id=f"{k}-c{col['c']}",**predict(model,mask,col)) for col in layouts[k]['columns']]
if __name__=='__main__':
    model=train()
    (D/'model.json').write_text(json.dumps(model,separators=(',',':')))
    guesses=[row for k in layouts if k not in pending for row in infer(k,model,image(k))]
    for row in guesses:
        ref=prior[row['id']]['selected']
        if ref!=row['predicted']:print(row['id'],ref,row['predicted'])
    print('training',sum(len(r['predicted']) for r in guesses),sum(p in prior[r['id']]['selected'] for r in guesses for p in r['predicted']))
