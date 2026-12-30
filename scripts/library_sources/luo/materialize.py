"""Prepare visual alternatives for open pages, with no reading or automatic promotion."""
from expand import *
from collections import defaultdict
import time
R=D/'review'
def main():
    (R/'candidates').mkdir(exist_ok=True)
    bypage=defaultdict(list);data=[]
    for p in rows(R/'proposals.jsonl'):
        if p['status'] in ['open','title_or_byline']:bypage[p['page']].append(p)
    for k,proposals in bypage.items():
        scan=raw(k);im=image(k);mask=ink(im,155)
        v=layouts[k]['volume'];src=source['files'][str(v)]
        assert scan['page_sha256']==sha(P/'pages'/f'{k}.png')
        cols={c['id']:c for c in scan['columns']}
        for q in proposals:
            id=q['id'];col=cols[q['column_id']]
            l,a,r,z=q['strip']
            run=col['prior'] if q['method']=='old_only' else col['predicted']
            stop=min([y for y,b in run if y>=z]+[col['body'][3]])
            box,ctx=boxes(mask,col,a,z,stop)
            window=im.crop(box)
            path=R/'candidates'/f'{id}.png'
            window.save(path,compress_level=2)
            assert window.tobytes()==Image.open(path).tobytes()
            flags=['excluded_title_or_byline'] if q['status']=='title_or_byline' else []
            if q['method']!='agree':flags.append('disagreement')
            if q['header_hint']!='local ink':flags.append('no_clear_local_heading')
            if z-a<18 or z-a>120:flags.append('height')
            if col['bands'][0]['y'][0]-col['body'][1]>400:flags.append('late_start_or_byline')
            x,y,u,b=ink(window).getbbox()
            if min(x,y,window.width-u,window.height-b)<2:flags.append('edge')
            if any(a<y<z or a<b<z for y,b in col['predicted']+col['prior']):flags.append('overlap')
            row=dict(id=id,status=q["status"],volume=v,source_id=src['source_id'],source_sha256=src['sha256'],pdf_page=layouts[k]['pdf_page'],dpi=72,
                     page=q['scan'],column_id=col['id'],heading_window=col['header_window'],method=q['method'],
                     ink_y=[a,z],context_window=ctx,crop=dict(file=str(path.relative_to(R)),box=box,sha256=sha(path)),
                     flags=flags,evidence='geometry_model_proposal_only',character=None,reading_status='unknown',
                     source_supplied_transcription=None,human_verified=False)
            row['crop_uid']=uid(row)
            data.append(row)
        time.sleep(.06)
    lines(R/'candidates.jsonl',data)
    report=dict(count=len(data),pages=len(bypage),methods=Counter(r['method'] for r in data),flags=Counter(f for r in data for f in r['flags']))
    save(R/'candidate_counts.json',report);print(report)
if __name__=='__main__':main()
