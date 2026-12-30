"""Serialize an auditable union of proposals and a file-only page viewer."""
from expand import *
from sections import is_title
R=D/'review'
def generate():
    inventory=[];queue=[];stats=Counter();tested=Counter()
    entries=rows(P/'catalog.jsonl')
    manual={c['id']:c for c in rows(P/'columns.jsonl')}
    for k in pending:
        rec=layouts[k];scan=raw(k)
        batch=('test' if k in held else 'extension') if k in chosen else 'open'
        anchor=None;cols=[];flags=Counter()
        for g,c in zip(rec['columns'],scan['columns']):
            cid=c['id'];l,t,r,b=g['body']
            n=sum(z-a for a,z in g['header_ink'])
            title=is_title(k,g['c'])
            if title:hint='title/byline'
            elif pending[k]['section']=='appendix':hint='appendix'
            elif not c['bands']:hint='empty'
            elif n>=40:hint='local ink'
            elif n:hint='faint'
            elif anchor:hint='check continuation'
            else:hint='no local ink'
            prev=anchor if hint=='check continuation' else None
            if hint!='check continuation':anchor=cid if hint=='local ink' else None
            if hint in ('no local ink','faint','check continuation'):flags['blank_or_weak']+=1
            m=manual.get(cid,{})
            if k in chosen:
                tested[(hint,m['association'])]+=1
                if prev:assert prev==m['preceding_heading_candidate']
            hits={tuple(x['ink_y']):x for x in entries if x['column_id']==cid}
            spans=sorted(set(map(tuple,c['prior']+c['predicted']))|set(hits))
            overlay=[]
            for a,z in spans:
                ref=hits.get((a,z))
                group=('agree' if [a,z] in c['agree'] else 'old_only' if [a,z] in c['old_only'] else 'new_only' if [a,z] in c['new_only'] else 'visual_only')
                flags[group]+=1
                state='open' if k not in chosen else 'selected' if ref else 'unresolved' if cid=='v1-p075-c1' and a>=1632 else 'not_selected'
                if title and state=='open':state='title_or_byline'
                proposal=f'{cid}-y{a:04}-{z:04}'
                inventory.append(dict(id=proposal,page=k,column_id=cid,section=pending[k]['section'],strip=[l,a,r,z],header_window=g['header_window'],
                    header_hint=hint,possible_predecessor=prev,method=group,status=state,crop_id=ref['id'] if ref else None,
                    evidence=f'raw/{k}.json',scan=f'../pilot/pages/{k}.png',human_verified=False))
                overlay.append([a,z,group,ref['crop']['box'] if ref else None,state])
            if not spans and c['bands']:flags['unproposed_columns']+=1
            for f in c['bands']:
                if f['role']=='uncertain':flags['uncertain_bands']+=1
            cols.append(dict(c=g['c'],body=g['body'],window=g['header_window'],hint=hint,prev=prev,decision=m.get('association'),label=m.get('label'),boxes=overlay))
        risk=flags['old_only']+flags['new_only']+flags['unproposed_columns']*3+flags['blank_or_weak']*2+flags['uncertain_bands']
        queue.append(dict(id=k,batch=batch,px=rec['px'],section=pending[k]['section'],sha256=scan['page_sha256'],risk=risk,flags=flags,cols=cols))
        stats.update(flags)
    queue.sort(key=lambda p:(p['batch']!='open',-p['risk'],p['id']))
    lines(R/'queue.jsonl',queue);lines(R/'proposals.jsonl',inventory)
    totals=dict(page_batches=Counter(p['batch'] for p in queue),counts=stats,states=Counter(r['status'] for r in inventory),
        outstanding=Counter(r['method'] for r in inventory if r['status']=='open'),
        refs=Counter(r['method'] for r in inventory if r['status']=='selected' and r['page'] in held),
        extension=Counter(r['method'] for r in inventory if r['status']=='selected' and r['page'] not in held),
        geometry_on_selected={f'{a} / {b}':n for (a,b),n in tested.items()})
    print(totals);save(R/'counts.json',totals)
    (R/'index.html').write_text((D/'review_template.html').read_text().replace('/*QUEUE*/',json.dumps(queue,ensure_ascii=False,separators=(',',':'))))
if __name__=='__main__':generate()
