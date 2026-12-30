import json,hashlib
from PIL import Image,ImageDraw
import numpy as np
from recover import OUT
from workflow import isolate
from refine import geometry
from final_review import fit
from make_review import svg_image
p=OUT/'guxi'
rows=json.loads((p/'recovered.json').read_text())
folder=p/'recovered-alternatives';folder.mkdir(exist_ok=True)
for r in rows:
 rgb=np.asarray(Image.open(OUT/r['crop']).convert('RGB'))
 r['alternatives']={}
 for mode in ('otsu','strict'):
    mask,info=isolate(rgb,True,mode)
    xml,score,eps,*_=geometry(mask,r['id'])
    f=folder/(r['id']+'-'+mode+'.svg');f.write_text(xml)
    r['alternatives'][mode]={'svg':str(f.relative_to(OUT)),'svg_sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'metrics':score,'epsilon':eps,'isolation':info}
(p/'recovered-variants.json').write_text(json.dumps(rows,indent=2))
for start in range(0,len(rows),8):
 batch=rows[start:start+8];s=Image.new('RGB',(1050,len(batch)*155),'white');d=ImageDraw.Draw(s)
 for i,r in enumerate(batch):
    imgs=[Image.open(OUT/r['crop']).convert('RGB'),svg_image(OUT/r['svg']),svg_image(OUT/r['alternatives']['otsu']['svg']),svg_image(OUT/r['alternatives']['strict']['svg'])]
    for j,(label,im) in enumerate(zip(('crop','fixed-red','Otsu-red','strict-red'),imgs)):
      im=fit(im,250,115);s.paste(im,(j*260+(250-im.width)//2,i*155+15),im if im.mode=='RGBA' else None);d.text((j*260+5,i*155),label,fill='black')
    d.text((5,i*155+135),str(start+i+1)+' '+r['id'],fill='black')
 s.save(p/f'recovered-variants-{start//8+1}.png')
