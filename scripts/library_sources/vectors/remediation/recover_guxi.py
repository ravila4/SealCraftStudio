import os
import hashlib,json
from pathlib import Path
import cv2
import numpy as np
from PIL import Image,ImageDraw
from workflow import ROOT
from refine import geometry
from recover import OUT,bounds

BASE=OUT/'guxi';PDF=Path(os.environ['SEALLIB_DATASETS'])/'guxi-huibian-1994/raw/guxi-huibian-1994.pdf'
# Cell rectangles read from the rendered page contact sheet, normalized to
# page width and height. Conservative grid margins exclude black ruling.
GRIDS={
 71:([.135,.875],[.09,.49,.895]),
 73:([.125,.875],[.09,.49,.895]),
 232:([.115,.365,.615,.875],[.09,.285,.485,.685,.885]),
 251:([.145,.400,.655,.910],[.09,.29,.49,.69,.89]),
 526:([.12,.49,.865],[.09,.355,.62,.89]),
}
BLANK=[370,470,522,528]
PDF_SHA=hashlib.sha256(PDF.read_bytes()).hexdigest()

def red(rgb):
    r,g,b=rgb.astype(np.int16).transpose(2,0,1)
    return (r-g>45)&(r-b>32)&(r>110)

def process(page,xs,ys):
    page_path=BASE/'pages'/f'{page}.png'
    im=Image.open(page_path).convert('RGB');rgb=np.asarray(im)
    w,h=im.size;overlay=im.copy();draw=ImageDraw.Draw(overlay)
    page_sha=hashlib.sha256(page_path.read_bytes()).hexdigest()
    rows=[]
    for ci,(left,right) in enumerate(reversed(list(zip(xs,xs[1:]))),1):
        for ri,(top,bottom) in enumerate(zip(ys,ys[1:]),1):
            ident=f'guxi-p{page}-c{ci}-r{ri}'
            cell=[round(left*w),round(top*h),round(right*w),round(bottom*h)]
            x0,y0,x1,y1=cell;crop=rgb[y0:y1,x0:x1]
            m=red(crop)
            # Group strongly red fragments by proximity for crop-bound
            # estimation. Retain all RGB evidence inside the resulting box.
            n,l,stats,_=cv2.connectedComponentsWithStats(cv2.dilate(m.astype(np.uint8),np.ones((13,13),np.uint8)),8)
            area=np.bincount(l[m],minlength=n);area[0]=0
            largest=area.max()
            keep=np.flatnonzero(area>=max(6,.025*largest))
            if not len(keep):raise ValueError(f'No red group in {ident}')
            coherent=m&np.isin(l,keep)
            a,b,c,d=bounds(coherent,12)
            box=[x0+a,y0+b,x0+c,y0+d]
            rx,ry,ex,ey=box
            source=rgb[ry:ey,rx:ex]
            mask=red(source)
            # No morphology applied to traced ink; dilation above estimates
            # bounds only. Red marks within the box remain trace evidence.
            xml,score,eps,loops,vertices=geometry(mask,ident)
            folder=BASE/'recovered';folder.mkdir(exist_ok=True)
            png=folder/f'{ident}.png';svg=folder/f'{ident}.svg'
            Image.fromarray(source).save(png);svg.write_text(xml)
            draw.rectangle(box,outline='blue',width=5);draw.text((rx,ry-18),ident,fill='blue')
            rows.append({'id':ident,'pdf_page':page,'column_right_to_left':ci,'row':ri,'cell_box':cell,'crop_box':box,
                         'pdf':PDF.name,'pdf_sha256':PDF_SHA,'page_image':str(page_path.relative_to(OUT)),
                         'page_sha256':page_sha,'render_dpi':300,'crop':str(png.relative_to(OUT)),
                         'crop_sha256':hashlib.sha256(png.read_bytes()).hexdigest(),'svg':str(svg.relative_to(OUT)),
                         'svg_sha256':hashlib.sha256(svg.read_bytes()).hexdigest(),'metrics':score,'epsilon':eps,
                         'catalog_id':None,'reading':None,'reading_status':'unassigned','render_status':'source_crop_vectorized',
                         'rights':'Guxi edition and scan rights unverified; local research only.'})
    overlay.save(BASE/'pages'/f'{page}-overlay.png')
    return rows

def main():
    rows=[]
    for page,(xs,ys) in GRIDS.items():rows.extend(process(page,xs,ys))
    (BASE/'recovered.json').write_text(json.dumps(rows,indent=2))
    report=[]
    for page in BLANK:
        path=BASE/'pages'/f'{page}.png';im=np.asarray(Image.open(path).convert('RGB'));m=red(im)
        report.append({'page':page,'red_pixel_count':int(m.sum()),'page_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
                       'status':'visually_blank_plate','pdf_sha256':PDF_SHA})
    (BASE/'blank-pages.json').write_text(json.dumps(report,indent=2))
    print('recovered impressions',len(rows),'blank plates',len(report),flush=True)
if __name__=='__main__':main()
