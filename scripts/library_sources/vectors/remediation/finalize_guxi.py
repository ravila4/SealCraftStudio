import json,sqlite3,os
from pathlib import Path
from collections import defaultdict
from PIL import Image,ImageDraw
from recover import OUT
from workflow import HERE,ROOT
from final_review import fit
from make_review import svg_image
p=OUT/'guxi'
choices=json.loads((Path(os.environ['SEALLIB_DATASETS'])/'library-inputs/curation/guxi-selections.json').read_text())
rows=json.loads((p/'recovered-variants.json').read_text())
assert {r['id'] for r in rows} == set(choices['recovered-selected'])
for r in rows:
 mode=choices['recovered-selected'][r['id']]['selected_mode']
 r['selected_mode']=mode
 r['selected_svg']=r['svg'] if mode=='fixed-red' else r['alternatives'][mode]['svg']
(p/'recovered-selected.json').write_text(json.dumps(rows,indent=2))
splits=json.loads((p/'split-variants.json').read_text())
assert {r['id'] for r in splits} == set(choices['split-selected'])
for r in splits:
 mode=choices['split-selected'][r['id']]['selected_mode']
 r['selected_mode']=mode
 r['selected_svg']=r['svg'] if mode=='fixed-red' else r['alternatives'][mode]['svg']
(p/'split-selected.json').write_text(json.dumps(splits,indent=2))
by=defaultdict(list)
for r in splits:by[r['parent_sha']].append(r)
db=sqlite3.connect(HERE/'inventory.sqlite')
for start in range(0,len(by),8):
 batch=list(sorted(by.items()))[start:start+8];s=Image.new('RGB',(1150,len(batch)*180),'white');d=ImageDraw.Draw(s)
 for i,(sha,children) in enumerate(batch):
  old=json.loads(db.execute('select metadata from refined where sha=?',(sha,)).fetchone()[0])
  imgs=[Image.open(ROOT/old['path']).convert('RGB'),svg_image(HERE/old['svg'])]+[svg_image(OUT/r['svg']) for r in sorted(children,key=lambda r:r['side'])]
  for j,im in enumerate(imgs):
   slot=1150//len(imgs);im=fit(im,slot-8,140);s.paste(im,(j*slot+(slot-im.width)//2,i*180+8),im if im.mode=='RGBA' else None)
  d.text((8,i*180+153),f"{sha[:12]} {children[0]['source'].split('/')[-1]} ({len(children)} distinct impressions)",fill='black')
 s.save(p/f'split-before-after-{start//8+1}.png')
# Only clear improvements among single-impression neutral-risk rows.
neutral=json.loads((p/'red-repairs.json').read_text())
select=[]
for r in neutral:
 if r['id'] in choices['red-repairs-selected']:
  r.update(choices['red-repairs-selected'][r['id']])
  select.append(r)
assert {r['id'] for r in select} == set(choices['red-repairs-selected'])
(p/'red-repairs-selected.json').write_text(json.dumps(select,indent=2))
print('new page impressions',len(rows),'alternate threshold selections',sum(r['selected_mode']!='fixed-red' for r in rows))
print('merged parents',len(by),'split impressions',len(splits),'net additional',len(splits)-len(by),'single-impression red corrections',len(select))
