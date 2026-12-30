from pathlib import Path
from PIL import Image,ImageDraw
import subprocess as sp,sys,os
from io import BytesIO
D=Path(os.environ["SEALLIB_BUILD_DIR"]).resolve()
RAW=Path(os.environ["SEALLIB_DATASETS"]).resolve()/"luo-fuyi-1930/raw"
def page(v,p):
    return Image.open(BytesIO(sp.check_output(['pdftoppm','-r','72','-singlefile','-f',str(p),'-l',str(p),str(RAW/f'luo-fuyi-1930-vol-{v:02}.pdf')]))).convert("RGB")
if __name__=="__main__":
    name,n,w,*args=sys.argv[1:]
    n,w=int(n),int(w)
    h=int(w*1.84)
    sheet=Image.new('RGB',(n*w,((len(args)+n-1)//n)*(h+18)),'white')
    for j,k in enumerate(args):
        v,p=map(int,k.split('-'))
        im=page(v,p); im.thumbnail((w-2,h))
        x,y=j%n*w,j//n*(h+18)
        sheet.paste(im,(x,y+18)); ImageDraw.Draw(sheet).text((x+4,y),k,fill='black',font_size=15)
    sheet.save(D/f'survey/{name}.jpg',quality=92)
