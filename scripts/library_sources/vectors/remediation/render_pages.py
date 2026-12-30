from pathlib import Path
import os
import hashlib,json,subprocess
from PIL import Image
from recover import OUT
from workflow import ROOT
PDF=Path(os.environ['SEALLIB_DATASETS'])/'guxi-huibian-1994/raw/guxi-huibian-1994.pdf'
PAGES=(71,73,232,251,370,470,522,526,528,87,113,139,490,468,469,269,440,471,437,255,346)
folder=OUT/'guxi'/'pages';folder.mkdir(parents=True,exist_ok=True)
pdf_sha=hashlib.sha256(PDF.read_bytes()).hexdigest()
results=[]
for page in PAGES:
    path=folder/f'{page}.png'
    if not path.is_file():
        prefix=folder/f'{page}-partial'
        subprocess.run(['pdftoppm','-r','300','-f',str(page),'-l',str(page),'-singlefile','-png',str(PDF),str(prefix)],check=True)
        prefix.with_suffix('.png').replace(path)
    with Image.open(path) as im:
        width,height=im.size;im.verify()
    results.append({'pdf_page':page,'dpi':300,'source_pdf':PDF.name,'pdf_sha256':pdf_sha,
                    'render':str(path.relative_to(OUT)),'render_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'size':[width,height]})
(OUT/'guxi'/'rendered-pages.json').write_text(json.dumps(results,indent=2))
print('local rendered page files verified',len(results))
