"""Structural inventory only. No OCR and no guessed readings or glyph counts."""
from survey import D, page
from PIL import Image,ImageDraw
import json,collections

def ink(im,threshold=140):
    return im.convert("L").point(lambda x:255 if x<threshold else 0)

def spans(indices,bridge=0):
    out=[]
    for i in indices:
        if out and i-out[-1][1]<=bridge: out[-1][1]=i+1
        else: out.append([i,i+1])
    return out

def project(mask,vertical=False):
    size=(mask.width,1) if vertical else (1,mask.height)
    return mask.resize(size,Image.Resampling.BOX).tobytes()

def rules(mask):
    # Long horizontal rules bound a six-lane grid. Prefer inner edges of double rules.
    ys=project(mask)
    top=max(range(260,480),key=ys.__getitem__)
    base=max(range(1730,1950),key=ys.__getitem__)
    if min(ys[top],ys[base])<116: return None
    xs=project(mask.crop((0,top+60,mask.width,base-60)),True)
    # Resolve sloping or broken rules by integrated ink; ignore the thicker outer frame.
    # Use the five interior rules to predict the edges. Double frames can merge
    # in projection on skewed pages, so test for edge ink near the prediction.
    peaks=[(a+b-1)//2 for a,b in spans(i for i,x in enumerate(xs) if x>=40)
           if b-a<=18 and max(xs[a:b])>=48]
    solutions=[]
    for x in peaks:
        if not 185<x<266: continue
        middle=[min(peaks,key=lambda p:abs(p-x-j*151)) for j in range(5)]
        if any(not 144<=b-a<=158 for a,b in zip(middle,middle[1:])):continue
        pitch=(middle[4]-middle[0])/4
        ends=[round(middle[0]-pitch),round(middle[-1]+pitch)]
        if any(max(xs[i-7:i+8],default=0)<48 for i in ends):continue
        solutions.append([ends[0],*middle,ends[1]])
    if len(solutions)!=1:return None
    return top,base,solutions[0]

def bands(mask,box):
    # Preserve disconnected fragments and possible bleed as raw y bands.
    x,y,r,b=box
    rows=project(mask.crop(box))
    return [[y+i,y+j] for i,j in spans((i for i,n in enumerate(rows) if n>=4),2) if j-i>=3]

def inventory(v,p,im):
    mask=ink(im)
    record=dict(volume=v,pdf_page=p,px=list(im.size),columns=[])
    if (v==1 and not 16<=p<=151) or (v==2 and not 3<=p<=113):
        record['status']='outside_body_range'
        return record
    grid=rules(mask)
    if grid is None:
        record['status']='no_confident_grid'
        return record
    top,base,xs=grid
    record.update(status='geometry_only',top=top,base=base,xs=xs)
    for i,(l,r) in enumerate(reversed(list(zip(xs,xs[1:]))),1):
        head=[l,top-145,r,top-9]
        body=[l+12,top+30,r-12,base-28]
        record['columns'].append(dict(c=i,header_window=head,body=body,
            header_ink=bands(mask,head),body_ink=bands(mask,body)))
    return record

def survey():
    out=D/'survey'
    out.mkdir(exist_ok=True)
    with (out/'layout.jsonl').open('w') as f:
        for v,n in [(1,153),(2,115)]:
            stats=collections.Counter()
            for p in range(1,n+1):
                im=page(v,p)
                rec=inventory(v,p,im)
                print(json.dumps(rec),file=f)
                stats[rec['status']]+=1
                if p==1 or (p-1)%40==0: sheet=Image.new('RGB',(1440,1200),'white')
                x,y=(p-1)%40//10*360,(p-1)%10*120
                t=rec.get('top',370)
                sheet.paste(im.crop((0,t-145,im.width,t+185)).resize((312,100)),(x+40,y))
                ImageDraw.Draw(sheet).text((x+1,y+45),str(p),fill='black' if rec['columns'] else 'red',font_size=16)
                if p%40==0 or p==n: sheet.save(out/f'v{v}-{p}.jpg',quality=92)
            print(v,stats,flush=True)
if __name__=='__main__':survey()
