"""Build from explicitly selected display-form bands in the local 1930 scans."""
import json, re, hashlib, collections
import os
from pathlib import Path
from PIL import Image, ImageDraw
from survey import page,D,RAW
from layout import ink, inventory
OUT=D/'pilot'
def sha(path):
    with path.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def save(path,obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
def asset(im,name,rect):
    path=OUT/(name+'.png')
    assert 0<=rect[0]<rect[2]<=im.width and 0<=rect[1]<rect[3]<=im.height
    im.crop(rect).save(path)
    return dict(file=path.relative_to(OUT).as_posix(),box=rect,sha256=sha(path),bytes=path.stat().st_size)
def selections():
    pages={}
    for line in (D/'selections.txt').read_text().splitlines():
        if not line or line.startswith('#'):continue
        if line.startswith('['):
            key=tuple(map(int,line[1:-1].split('-')))
            assert key not in pages
            pages[key]=[]
        else:
            code,*tokens=line.split()
            entries=[]
            for t in tokens:
                a,b,mark=re.fullmatch(r'(\d+)-(\d+)(.?)',t).groups()
                entries.append((int(a),int(b),mark or None))
            assert len(code)==1 and bool(entries)==(code!='-')
            pages[key].append((code,entries))
    assert all(len(data)==6 for data in pages.values())
    return pages

# The curated bibliographic fragments and margin annotations are local inputs.
CURATION_PATH = Path(os.environ['SEALLIB_DATASETS']) / 'library-inputs/luo/bibliography.json'
CURATION = json.loads(CURATION_PATH.read_text(encoding='utf-8'))
MARGINS = CURATION['margins']
KEY = CURATION['key']

def bibliography():
    m=json.loads((RAW/'manifest.json').read_text())
    src=dict(work='古璽文字徵',edition=m['edition'],author=m['author'],holding_library=m['holding_library'],
        evidence='datasets/luo-fuyi-1930/raw/manifest.json and README.md; v1 PDF 2–3,16; v2 PDF 3. Combined set title applies to eight files.',
        attribution_scope='Book author only. No individual carver, object date or object style established.',
        geometry='PDF pages 1-based. Poppler pdftoppm -r 72, RGB, no rotation added or deskew. Rectangles [left,top,right,bottom) in page pixels, upper left origin. C1 rightmost. Entry numbers assigned top down.',
        transcription='Model visual proposals on printed images. No source text layer used. No OCR. No human verification.',
        files={},key={},key_evidence='v1 引用諸家譜集目錄, PDF 12–15. Selected fragments and adjacent names, model observations. @ refers only to the key image. A mark may be nonunique.',
        pdf_creation_year=2017,pdf_creation_evidence='pdfinfo, CreationDate of both files. Reproduction/scan date unknown.',scan_date=None)
    for v in [1,2]:
        f=m['volumes'][v-1]; path=RAW/f['filename']
        assert f['volume']==v and path.stat().st_size==f['bytes']
        src['files'][v]=dict(**f,path=str(path),sha256=sha(path),page_count={1:153,2:115}[v])
    for p in [2,3,12,13,14,15]:
        im=page(1,p)
        im.save(OUT/f'evidence/v1-p{p:03}.png')
        for mark,(q,l,r,title,name) in KEY.items():
            if q!=p:continue
            src['key'][mark]=dict(page=p,volume=1,title_fragment=title,adjacent_name=name,
                evidence=asset(im,'evidence/key-'+('unread' if mark=='@' else str(ord(mark))),[l-4,372,r+4,1410]))
    return src

def proposal(col):
    # Use the same spacing thresholds on every page.
    # First ink and every fresh group after >=25 clear rows.
    result=[]
    last=None
    for a,b in col['body_ink']:
        if last is None or a-last>=25:result.append([a,b])
        elif a-last<7 and result[-1][1]==last:result[-1][1]=b
        last=b
    return result

def bbox(mask,col,a,b):
    l,t,r,u=col['body']
    assert t<=a<b<=u
    # Constrain boxing to the selected span. Include padding for faint edges.
    x,_,z,_=mask.crop((l,a,r,b)).getbbox()
    return [max(l,l+x-6),a-5,min(r,l+z+6),b+5]

def draw_box(draw,box,color,label=''):
    x,y,r,b=box
    draw.rectangle((x,y,r-1,b-1),outline=color,width=2)
    if label:
        draw.rectangle((x,y-16,x+len(label)*9,y-1),fill=color)
        draw.text((x+1,y-16),label,fill='white',font_size=13)
def page_id(v,p):return f'v{v}-p{p:03}'
def build():
    for folder in ['pages','overlays','headings','glyphs','context','evidence']:
        (OUT/folder).mkdir(exist_ok=True,parents=True)
    source=bibliography()
    save(OUT/'source.json',source)
    selected=selections()
    layouts=[json.loads(s) for s in (D/'survey/layout.jsonl').read_text().splitlines()]
    records=[]; columns=[]; comparison=[]; queue=[]
    for rec in layouts:
        v,p=rec['volume'],rec['pdf_page']
        pid=page_id(v,p)
        if (v,p) not in selected:
            if rec['status']!='outside_body_range':
                queue.append(dict(id=pid,grid=rec['status'],section='main' if v==1 else 'appendix',
                    columns=[dict(c=c['c'],first_and_gap_hypotheses=proposal(c)) for c in rec['columns']]))
            continue
        im=page(v,p)
        assert inventory(v,p,im)==rec and len(rec['columns'])==6
        mask=ink(im,155)
        raster='pages/'+pid+'.png'
        overlay='overlays/'+pid+'.png'
        im.save(OUT/raster,compress_level=2)
        marked=im.copy(); draw=ImageDraw.Draw(marked)
        previous=None
        for col,(code,entries) in zip(rec['columns'],selected[v,p]):
            c=col['c']; cid=f'{pid}-c{c}'
            label=code if code not in '-?&+*' else None
            kind={'?':'same_column_unread','&':'grouped_ambiguous','+':'possible_continuation',
                '*':'no_heading_appendix','-':'excluded'}.get(code,'same_column_candidate')
            heading=None
            if code not in '-+*':
                assert col['header_ink']
                hbox=col['header_window'].copy()
                # Outer headings on p18 drift right of the body rules.
                shift={(18,5):22,(18,6):22,(16,4):10,(16,6):8}.get((p,c),0)
                hbox[0]+=shift
                hbox[2]+=shift
                if p==122:hbox[3]-=4
                heading=asset(im,'headings/'+cid,hbox)
                draw_box(draw,hbox,'#7444c5',f'C{c}')
                previous=cid
            elif code=='-':previous=None
            possible=previous if code=='+' else None
            if code=='+' and (v,p,c)==(1,18,1):possible='v1-p017-c5'
            omitted=None
            if code=='-':
                omitted='title_or_byline' if c<=2 else 'no_display_form_seen'
            columns.append(dict(id=cid,page=pid,c=c,body=col['body'],heading=heading,association=kind,
                                preceding_heading_candidate=possible,excluded_reason=omitted,occurrences=len(entries),label=label))
            proposed=proposal(col)
            expected=[[a,b] for a,b,_ in entries]
            comparison.append(dict(id=cid,kind=kind,proposed=proposed,selected=expected,
                matches=sum(pair in expected for pair in proposed)))
            if entries:assert entries[0][0]==col['body_ink'][0][0],cid
            for j,(a,b,mark) in enumerate(entries):
                gid=f'{cid}-g{j+1:02}'
                assert a in [i for i,_ in col['body_ink']] and b in [i for _,i in col['body_ink']],gid
                box=bbox(mask,col,a,b)
                if gid=='v1-p016-c6-g04':box[3]+=4
                next_y=entries[j+1][0] if j+1<len(entries) else col['body'][3]+5
                tail=[[i,k] for i,k in col['body_ink'] if b<=i<next_y]
                assert next_y>=b+10
                end=max([b]+[k for i,k in tail])
                # Do not extend to isolated stains or truncate the low 郭 by the frame.
                end={'v1-p079-c6-g06':1847,'v1-p122-c6-g05':1712,
                     'v2-p003-c4-g01':630}.get(gid,end)
                ctx=[col['body'][0]-5,a-6,col['body'][2]+5,min(end+7,next_y-5) if j+1<len(entries) else end+7]
                crop=asset(im,'glyphs/'+gid,box)
                context=asset(im,'context/'+gid,ctx)
                draw_box(draw,ctx,'#97701b')
                draw_box(draw,box,'#067367' if label else '#b54a19',str(j+1))
                file=source['files'][v]
                notes=[]
                if gid=='v1-p017-c1-g04':notes.append('Hollow box in smaller inscription. Literal shape preserved, function unknown.')
                if gid=='v1-p018-c1-g02':notes.append('Adjacent red slash retained.')
                if (v,p,c)==(2,3,3):notes.append('Red overprint crosses part of column.')
                if (v,p)==(2,113):notes.append('Large uncited graphic. Single character versus composite unresolved.')
                if (v,p,c)==(1,19,2) and not j:notes.append('Two disconnected upper marks kept with lower strokes.')
                if mark=='無':notes.append('Printed key lists multiple 無 abbreviations. No unique resolution.')
                if gid=='v1-p017-c1-g01':notes.append('Possible visual match to v1 p14 key left subcolumn of C3. Mark untranscribed.')
                if (v,p,c)==(1,51,6):notes.append('Modern identity withheld despite visual resemblance.')
                records.append(dict(id=gid,work=source['work'],edition=source['edition'],volume=v,source_id=file['source_id'],
                    source_file=file['path'],source_sha256=file['sha256'],pdf_page=p,px=rec['px'],dpi=72,
                    printed_margin=MARGINS.get(f'{v}-{p}'),page=raster,overlay=overlay,column=c,position=j+1,heading=heading,association=kind,
                    preceding_heading_candidate=possible,character=label,reading_status='candidate' if label else 'unknown',
                    evidence='model_visual_selection_from_printed_scan',human_verified=False,
                    source_supplied_transcription=None,ink_y=[a,b],crop=crop,context=context,
                    citation_mark=mark if mark!='@' else None,key_ref=mark if mark in KEY else None,
                    citation_method='model_visual_candidate' if mark else 'untranscribed_or_absent',
                    artist=None,object_date=None,object_style=None,notes=notes))
        marked.save(OUT/overlay,compress_level=2)
    assert len(columns)==6*len(selected)
    assert len(set(r['id'] for r in records))==len(records)
    for name,rows in [('catalog',records),('columns',columns),('spacing-test',comparison),('pending',queue)]:
        (OUT/(name+'.jsonl')).write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows))
    summary=dict(pages=len(selected),pending_pages=len(queue),columns=len(columns),glyphs=len(records),
                 indexed=sum(bool(r['character']) for r in records),by_character=collections.Counter(r['character'] for r in records if r['character']),
                 association=collections.Counter(r['association'] for r in records),
                 marks=sum(bool(r['citation_mark']) for r in records),key_links=sum(bool(r['key_ref']) for r in records),
                 proposed=sum(len(row['proposed']) for row in comparison),exact_span_matches=sum(row['matches'] for row in comparison))
    print(summary)
    save(OUT/'counts.json',summary)
if __name__=='__main__':build()
