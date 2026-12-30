import hashlib,json,sqlite3
from PIL import Image
import numpy as np
from workflow import HERE,ROOT,isolate,metrics
from refine import geometry
from recover import OUT,fixed_mask
from make_review import sheet

db=sqlite3.connect(OUT/'remediation.sqlite')
db.execute('create table if not exists selections(sha text primary key,decision text,metadata text)')
def get(pre):
    rows=db.execute('select t.metadata,a.metadata from targets t join attempts a using(sha) where sha like ?',(pre+'%',)).fetchall()
    assert len(rows)==1,(pre,len(rows))
    return tuple(map(json.loads,rows[0]))
def add(r,a,reason,decision='selected_evidence_backed'):
    rec=dict(a,decision=decision,reason=reason,original_svg=r['svg'],original_crop=r['path'],original_reading_unchanged=True)
    db.execute('insert or replace into selections values (?,?,?)',(r['sha'],decision,json.dumps(rec)))
    return rec

def manual(pre,box,mode='fixed'):
    r,a=get(pre);src=ROOT/a['context_path'];page=Image.open(src).convert('RGB')
    crop=np.asarray(page.crop(tuple(box)))
    if mode=='fixed':mask=fixed_mask(crop,r['isolation']);info=r['isolation']
    else:mask,info=isolate(crop,False,mode)
    xml,score,eps,loops,vertices=geometry(mask,r['sha'])
    folder=OUT/'manual-candidates';folder.mkdir(exist_ok=True)
    svg=folder/(r['sha']+'-'+mode+'.svg');png=folder/(r['sha']+'-'+mode+'.png')
    svg.write_text(xml);Image.fromarray(crop).save(png)
    a=dict(a,svg=str(svg.relative_to(OUT)),crop=str(png.relative_to(OUT)),recovered_box=box,
           context_box=[max(0,box[0]-8),max(0,box[1]-8),min(page.width,box[2]+8),min(page.height,box[3]+8)],
           metrics=score,epsilon=eps,loops=loops,vertices=vertices,isolation=info,
           crop_sha256=hashlib.sha256(png.read_bytes()).hexdigest())
    return r,a

def main():
    reviewed=[]
    for pre,reason in [
        ('0ef67ce06b74','Right stroke continues within the same graphic; wider page shows neighboring text separated.'),
        ('6b350c2204c7','Left arc is clipped by original rectangle; page shows its full curve.'),
        ('2cc785ebb737','Right contour clipped; recovered the closed right contour directly from page pixels.'),
        ('246be7a84a7c','Source page shows continuation at the left and upper boundary of the same graphic.'),
        ('4a4c7bc50445','Original crop truncates rightmost contour; context retains continuation without adjacent printed text.'),
    ]:
        r,a=get(pre);assert a['status']=='candidate';reviewed.append((r,add(r,a,reason),'selected'))
    # Manual bounding boxes selected visually against wider source evidence.
    manual_specs=[
        ('5bf9da6ac7f7',[461,414,497,482],'fixed','Extend lower curved contour visible immediately below original box.'),
        ('e1a76d8682c3',[424,1170,460,1236],'fixed','Exclude small separate mark immediately above the main graphic.'),
        ('607ab98c6292',[870,713,922,800],'strict','Tight source crop around visible central form, stricter threshold reduces paper speckling.'),
        ('4a2e63f48a87',[1630,1833,1824,2076],'fixed','Visually matching glyph at nominal source location despite JPEG registration metric failure; preserve original trace and source crop.'),
    ]
    for pre,box,mode,reason in manual_specs:
        r,a=manual(pre,box,mode)
        decision='manual_candidate' if pre=='4a2e63f48a87' else 'selected_evidence_backed'
        reviewed.append((r,add(r,a,reason,decision),decision))
    db.commit()
    sheet(reviewed,'selected-context')
    # Target blob and unrecoverable speculative fragments are explicit.
    for pre,reason in [
        ('17256c386a6a','15x16 source JPEG collapses to a blob; original local full page unavailable; do not substitute another source form.'),
        ('256a964de1d5','Single short mark near a ruling line; source context does not establish a complete glyph.'),
        ('96be7cd14a12','Blurred reddish smudge; source context does not establish a complete glyph.'),
        ('0eabf76eb012','Adjacent lower stroke may be a separate graphic or continuation; source context does not establish membership.'),
    ]:
        r,a=get(pre);add(r,a,reason,'manual_review')
    db.commit()
if __name__=='__main__':main()
