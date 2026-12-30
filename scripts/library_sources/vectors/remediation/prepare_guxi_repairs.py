import hashlib,json,sqlite3,io,subprocess
from pathlib import Path
import cv2,numpy as np
from PIL import Image,ImageDraw
from workflow import HERE,ROOT,isolate
from refine import geometry
from recover import OUT,bounds
from recover_guxi import red
from final_review import fit
from make_review import svg_image

db=sqlite3.connect(OUT/'remediation.sqlite')
src=sqlite3.connect(HERE/'inventory.sqlite')
def emit(id,parent,crop,mask,box,method,folder):
    folder.mkdir(exist_ok=True,parents=True)
    png=folder/(id+'.png');svg=folder/(id+'.svg')
    Image.fromarray(crop).save(png)
    xml,score,eps,loops,vertices=geometry(mask,id);svg.write_text(xml)
    return {'id':id,'parent_sha':parent,'crop':str(png.relative_to(OUT)),'svg':str(svg.relative_to(OUT)),
            'crop_sha256':hashlib.sha256(png.read_bytes()).hexdigest(),'svg_sha256':hashlib.sha256(svg.read_bytes()).hexdigest(),
            'box_in_parent_crop':box,'metrics':score,'epsilon':eps,'method':method,'reading_status':'unassigned','rights':'Guxi edition and scan rights unverified.'}

def crop_region(rgb,box):
    x,y,e,f=box;return rgb[y:f,x:e]

def main():
    rows=[json.loads(r[0]) for r in db.execute("select metadata from guxi_quality order by json_extract(metadata,'$.neutral_fraction') desc")]
    neutral=[];splits=[];multiface=[]
    for r in rows:
        sha=r['sha'];rgb=np.asarray(Image.open(ROOT/r['path']).convert('RGB'))
        mask=red(rgb);b=sorted(r['cluster_boxes'])
        if r['neutral_fraction']>=.01 and mask.any():
            box=bounds(mask,5);crop=crop_region(rgb,box)
            v=emit(sha,sha,crop,red(crop),box,'red-ink isolation; remove neutral print/ruling from source crop',OUT/'guxi'/'red-repairs')
            v.update(source=r['path'],neutral_fraction=r['neutral_fraction'])
            neutral.append(v)
        # Four page layouts have two individually numbered neighboring
        # impressions in one parent crop. Inspect source page sheets first.
        # 468/469 and 269 instead show multiple impressions within one printed
        # catalog cell; keep parent layout and expose each face as an alternative.
        page=int(r['path'].split('/pages/')[1].split('/')[0])
        if page in (87,113,139,490) and len(b)>1 and max(q[0]-p[2] for p,q in zip(b,b[1:]))>300:
            gap,idx=max((q[0]-p[2],i) for i,(p,q) in enumerate(zip(b,b[1:])))
            split=(b[idx][2]+b[idx+1][0])//2
            for side,left,right in [('left',0,split),('right',split,rgb.shape[1])]:
                sub=mask[:,left:right];x,y,e,f=bounds(sub,6);box=[x+left,y,e+left,f]
                crop=crop_region(rgb,box)
                v=emit(sha+'-'+side,sha,crop,red(crop),box,'separate individually numbered impressions in adjacent source cells',OUT/'guxi'/'split-impressions')
                v.update(source=r['path'],pdf_page=page,side=side,source_page=str((OUT/'guxi'/'pages'/f'{page}.png').relative_to(OUT)))
                splits.append(v)
        if page in (255,346,437,440,471) and len(b)>1:
            vertical=sorted(b,key=lambda v:v[1])
            cuts=[0]+[(u[3]+v[1])//2 for u,v in zip(vertical,vertical[1:]) if v[1]-u[3]>200]+[rgb.shape[0]]
            if len(cuts)>2:
                for i,(top,bottom) in enumerate(zip(cuts,cuts[1:]),1):
                    x,y,e,f=bounds(mask[top:bottom],6);box=[x,y+top,e,f+top]
                    crop=crop_region(rgb,box)
                    v=emit(sha+f'-row{i}',sha,crop,red(crop),box,'separate individually numbered impressions in adjacent source rows',OUT/'guxi'/'split-impressions')
                    v.update(source=r['path'],pdf_page=page,side=f'row{i}',source_page=str((OUT/'guxi'/'pages'/f'{page}.png').relative_to(OUT)))
                    splits.append(v)
        if page in (468,469,269) and len(b)>1:
            # Only known multi-face cells from the source page review.
            if page in (468,469) and len(b)!=5:continue
            if page==269 and not sha.startswith('747308b2'):continue
            for i,(x,y,e,f) in enumerate(b,1):
                box=[max(0,x-5),max(0,y-5),min(rgb.shape[1],e+5),min(rgb.shape[0],f+5)]
                crop=crop_region(rgb,box)
                v=emit(sha+f'-face{i}',sha,crop,red(crop),box,'separate face within one source catalog cell; retain compound group',OUT/'guxi'/'face-alternatives')
                v.update(source=r['path'],pdf_page=page,face=i)
                multiface.append(v)
    for name,rs in [('red-repairs',neutral),('split-impressions',splits),('face-alternatives',multiface)]:
        (OUT/'guxi'/f'{name}.json').write_text(json.dumps(rs,indent=2))
    print('neutral candidates',len(neutral),'split children',len(splits),'face alternatives',len(multiface))
    # Actual source vs old and repaired render, all 41 neutral-risk crops.
    for start in range(0,len(neutral),12):
        batch=neutral[start:start+12];canvas=Image.new('RGB',(1000,len(batch)*145),'white');draw=ImageDraw.Draw(canvas)
        for i,r in enumerate(batch):
            old=json.loads(src.execute('select metadata from refined where sha=?',(r['parent_sha'],)).fetchone()[0])
            panels=[Image.open(ROOT/r['source']).convert('RGB'),svg_image(HERE/old['svg']),svg_image(OUT/r['svg'])]
            for j,im in enumerate(panels):
                im=fit(im,305,115);canvas.paste(im,(j*330+(305-im.width)//2,i*145+12),im if im.mode=='RGBA' else None)
            draw.text((8,i*145+127),f'{start+i+1} {r["parent_sha"][:12]} {r["neutral_fraction"]:.1%} {Path(r["source"]).name}',fill='black')
        canvas.save(OUT/'guxi'/f'red-repairs-{start//12+1}.png')
if __name__=='__main__':main()
