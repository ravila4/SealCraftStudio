"""Catalog the model's page selections. Detector results are evidence, never labels."""
from evaluate import parse
from segment import *
source=json.loads((P/'source.json').read_text())
def table(name):
    return {k:rest for k,*rest in (s.split() for s in (D/name).read_text().splitlines() if s.strip())}
heads=table('heads.txt')
margins=table('margins.txt')
marks={f'v1-p{p}-c{s[0]}':s[1:] for p,col in table('marks.txt').items() for s in col}
chosen=parse(D/'holdout.txt')|parse(D/'extra.txt')
assert set(chosen)==set(heads) and len(chosen)>=26
def raw(k):return json.loads((D/'review/raw'/f'{k}.json').read_text())
def uid(rec):
    return hashlib.sha256(json.dumps([rec['source_sha256'],rec['pdf_page'],rec['dpi'],rec['crop']['box'],rec['crop']['sha256']],separators=(',',':')).encode()).hexdigest()
def asset(im,file,box):
    path=P/file
    im.crop(box).save(path)
    return dict(file=file,box=box,sha256=sha(path),bytes=path.stat().st_size)
def boxes(mask,col,a,b,stop):
    l,t,r,base=col['body']
    spans=[d['y'] for d in col['bands']]
    x,_,u,_=mask.crop((l,a,r,b)).getbbox()
    prev=max([z for y,z in spans if z<=a]+[t])
    after=min([y for y,z in spans if y>=b]+[base])
    top=max(a-6,(prev+a)//2)
    bottom=min(b+6,(b+after+1)//2)
    crop=[max(l-3,l+x-6),top,min(r+3,l+u+6),bottom]
    end=b
    for y,z in spans:
        if b<=y<stop:
            if y-end>125:break
            end=z
    return crop,[l-5,top,r+5,max(bottom,min(end+8,(stop+end)//2))]
def status(h):
    return {'+':'possible_continuation','x':'no_local_heading','?':'same_column_unread','&':'grouped_ambiguous','*':'no_heading_appendix','!':'excluded','-':'excluded'}.get(h,'same_column_candidate')
def expand(k,cols,catalog):
    im=image(k);mask=ink(im,155);over=im.copy();draw=ImageDraw.Draw(over)
    rec=layouts[k];v=rec['volume'];src=source['files'][str(v)]
    page=raw(k);previous=None
    assert len(heads[k])==6
    for i,(h,col,spans) in enumerate(zip(heads[k],page['columns'],chosen[k]),1):
        cid=col['id'];kind=status(h)
        label=h if kind=='same_column_candidate' else None
        link=previous if h=='+' else None
        hd=None
        if h not in ['+','x','!','-','*']:
            hd=asset(im,f'headings/{cid}.png',col['header_window'])
            draw.rectangle(hd['box'],outline='#77399e',width=3)
            previous=cid if h!='&' else None
        elif h!='+':previous=None
        assert not (h=='+' and not link)
        reason={'!':'title_or_byline','-':'no_display_seen'}.get(h)
        cols.append(dict(id=cid,page=k,c=i,body=col['body'],heading=hd,association=kind,preceding_heading_candidate=link,
                         excluded_reason=reason,occurrences=len(spans),label=label,header_window=col['header_window']))
        tokens=marks.get(cid,'-'*len(spans))
        assert len(spans)==len(tokens),(cid,spans,tokens)
        for j,((a,b),m) in enumerate(zip(spans,tokens),1):
            ident=f'{cid}-y{a:04}-{b:04}'
            stop=spans[j][0] if j<len(spans) else col['body'][3]
            if cid=='v1-p075-c1' and j==len(spans):stop=1632
            box,ctx=boxes(mask,col,a,b,stop)
            # Two scan-local margin corrections after the edge check. Preserve raw bands.
            if ident=='v1-p040-c1-y0934-0983':box[3]+=6  # faint descender
            if ident=='v1-p112-c6-y0433-0516':box[2]=179  # isolated speck to right
            mark=None if m=='-' else m
            key=mark if mark in source['key'] else None
            notes=[]
            if h=='x':notes.append('No local heading. Earlier page not linked.')
            if h=='&':notes.append('Multiple heading components. No one-to-one assignment.')
            if h=='+':notes.append('Blank heading window. Reading withheld.')
            if cid=='v1-p139-c4' and j==4:notes.append('Following K band treated as context. Check against adjacent strokes and mark.')
            if cid=='v1-p075-c1' and j==5:notes.append('Lower P/Q fragment left for separate review.')
            if mark and not key:notes.append('Mark observed without a resolved key link.')
            method='holdout_visual' if k in held else 'extension_visual'
            row=dict(id=ident,work=source['work'],edition=source['edition'],volume=v,source_id=src['source_id'],
              source_file=src['path'],source_sha256=src['sha256'],pdf_page=rec['pdf_page'],px=list(im.size),dpi=72,
              printed_margin=margins.get(k),page=f'pages/{k}.png',overlay=f'overlays/{k}.png',column=i,position=j,
              heading=hd,association=kind,preceding_heading_candidate=link,character=label,reading_status='candidate' if label else 'unknown',
              evidence='model_visual_selection_from_printed_scan',human_verified=False,source_supplied_transcription=None,
              ink_y=[a,b],crop=asset(im,f'glyphs/{ident}.png',box),context=asset(im,f'context/{ident}.png',ctx),
              citation_mark=mark,key_ref=key,citation_method='model_visual_candidate' if mark else None,
              artist=None,object_date=None,object_style=None,notes=notes,batch=method,
              proposal_match=[s for s in ('prior','predicted') if [a,b] in col[s]],column_id=cid)
            row['crop_uid']=uid(row);catalog.append(row)
            draw.rectangle(ctx,outline='#bd8628',width=2)
            draw.rectangle(box,outline='#007b51' if label else '#e05d14',width=3)
            draw.text((ctx[0]+1,a),str(j),fill='#124391',font_size=15)
    over.save(P/'overlays'/f'{k}.png',compress_level=2)
def main():
    catalog=rows(D/'inputs/catalog.jsonl');cols=rows(D/'inputs/columns.jsonl')
    for r in catalog:r.update(batch='prior_visual',crop_uid=uid(r),column_id=r['id'].split('-g')[0])
    for k in chosen:expand(k,cols,catalog)
    lines(P/'catalog.jsonl',catalog);lines(P/'columns.jsonl',cols)
    counts=dict(crops=len(catalog),columns=len(cols),selected_pages=len(cols)//6,pages_with_forms=len(set(r['page'] for r in catalog)),
      searchable=sum(bool(r['character']) for r in catalog),labels=Counter(r['character'] for r in catalog if r['character']),
      association=Counter(r['association'] for r in catalog),marks=sum(bool(r['citation_mark']) for r in catalog),
      keyed=sum(bool(r['key_ref']) for r in catalog),batches=Counter(r['batch'] for r in catalog),
      searchable_by_batch=Counter(r['batch'] for r in catalog if r['character']))
    save(P/'counts.json',counts);print(counts)
if __name__=='__main__':main()
