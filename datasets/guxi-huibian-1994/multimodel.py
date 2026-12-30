#!/usr/bin/env python3
"""Local transcription ledger and scratch contact sheets for the canonical catalog."""
import argparse
import math
import json
import shutil
import tempfile
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from catalog_store import CATALOG, read, write, sha, build_index

PROMPT = '''Read the handwritten Chinese editorial transcriptions, not the seal script. Preserve traditional/historical characters and an explicit source □; do not replace □ with 口 or invent missing characters. For uncertain readings return null and give partial evidence and positions in note. Return a JSON array with exactly one object per displayed ID: {"entry_id":"0001","reading":"..." or null,"note":"..."}. Preserve leading zeros and do not guess.'''


def normalized(value):
    return ''.join(c for c in unicodedata.normalize('NFC', value) if not c.isspace())


def records(run):
    rows=build_index(run,persist=False)['records']
    counts=Counter(r['catalog_id'] for r in rows)
    return [{**r,'entry_id':r['catalog_id'] if r['catalog_id'] and counts[r['catalog_id']]==1 else r['key']} for r in rows]


def observations(run):
    p=run/'readings'/'observations.json'
    return read(p) if p.exists() else []


def retain_response(run, path, kind):
    """Store unchanged bytes under the catalog. Identical files are deduplicated."""
    if path.resolve().is_relative_to(run.resolve()):
        return path.resolve().relative_to(run.resolve()).as_posix()
    dest=run/'readings'/kind/f'{sha(path)}.json'
    dest.parent.mkdir(parents=True,exist_ok=True)
    if not dest.exists():
        shutil.copy2(path,dest)
    return dest.relative_to(run).as_posix()


def add_observations(run, new):
    prev=observations(run)
    keys={(r['key'],r['model'],r['stage'],r['reading']) for r in prev}
    additions=[]
    for x in new:
        key=(x['key'],x['model'],x['stage'],x['reading'])
        if key in keys:
            continue
        keys.add(key); additions.append(x)
    write(run/'readings'/'observations.json',prev+additions)
    return len(additions)


def import_ocr_reports(run, paths=None):
    corpus=build_index(run,persist=False)
    by_key={r['key']:r for r in corpus['records']}
    paths=paths or sorted((run/'readings'/'dots-ocr').glob('*.json'))
    new=[]
    for path in paths:
        report=read(path)
        if report['source_pdf_sha256']!=corpus['pdf_sha256']:
            raise ValueError(f'OCR report belongs to another PDF: {path}')
        # Atomic report updates permit retaining successful results even if a
        # process was interrupted. Errors remain in raw reports and can retry.
        provenance=retain_response(run,path,'dots-ocr')
        for r in report['results']:
            if r['status']!='ok':
                continue
            rec=by_key[r['key']]
            if r['label_sha256']!=rec['label_sha256'] or r['catalog_id']!=rec['catalog_id']:
                raise ValueError(f'OCR provenance mismatch: {r["key"]}')
            value=r.get('ocr_text')
            new.append({'key':rec['key'],'catalog_id':rec['catalog_id'],'label_sha256':rec['label_sha256'],
                        'model':report['model'],'stage':'blind','reading':value if value and normalized(value) else None,
                        'note':'','seconds':r.get('seconds'),'provenance':provenance})
    return add_observations(run,new)


def import_visual(args):
    rows=records(args.catalog)
    by_key={r['key']:r for r in rows}
    responses=read(args.response)
    if not isinstance(responses,list):
        raise ValueError('response must be a JSON array')
    template=read(args.template)
    expected={r['entry_id']:r for r in template}
    prior_blind={(r['key'],r['model']) for r in observations(args.catalog) if r['stage']=='blind'}
    seen=set(); new=[]
    for r in responses:
        entry=r.get('entry_id',r.get('catalog_id'))
        if entry not in expected or entry in seen:
            raise ValueError(f'unexpected or duplicate entry {entry!r}')
        seen.add(entry)
        template_row=expected[entry]; rec=by_key[template_row['key']]
        if rec['label_sha256']!=template_row['label_sha256'] or rec['entry_id']!=entry:
            raise ValueError(f'stale contact sheet: {entry}')
        if args.stage=='adjudication' and (rec['key'],args.model) in prior_blind:
            raise ValueError(f'adjudicator must not already be a primary reader for {entry}')
        value=r['reading']; note=r.get('note','')
        if value is not None and (not isinstance(value,str) or not normalized(value)):
            raise ValueError(f'{entry}: reading must be nonempty text or null')
        if value is None and not note.strip():
            raise ValueError(f'{entry}: null reading requires a note')
        new.append({'key':rec['key'],'catalog_id':rec['catalog_id'],'label_sha256':rec['label_sha256'],
                    'model':args.model,'stage':args.stage,'reading':value,'note':note})
    if seen!=set(expected):
        raise ValueError(f'missing entries: {sorted(set(expected)-seen)}')
    provenance=retain_response(args.catalog,args.response,'model-responses')
    template_provenance=retain_response(args.catalog,args.template,'response-manifests')
    for r in new:
        r.update(provenance=provenance,template_provenance=template_provenance)
    print(f'{add_observations(args.catalog,new)} new observations imported')
    summarize(args.catalog)


def model_votes(obs):
    per_model=defaultdict(set)
    for o in obs:
        values=per_model[o['model']]
        if o['reading'] is not None:
            values.add(normalized(o['reading']))
    return len(per_model),Counter(next(iter(v)) for v in per_model.values() if len(v)==1),any(len(v)>1 for v in per_model.values())


def evaluate(run):
    return evaluate_records(records(run), observations(run))


def evaluate_records(rows, observation_rows):
    """Use the same selection policy on an immutable import snapshot."""
    by_key=defaultdict(list)
    for o in observation_rows:
        by_key[o['key']].append(o)
    output=[]
    for row in rows:
        obs=by_key[row['key']]
        if any(o.get('label_sha256',row['label_sha256'])!=row['label_sha256'] for o in obs):
            raise ValueError(f'stale model observation: {row["key"]}')
        blind=[o for o in obs if o['stage']=='blind']; adj=[o for o in obs if o['stage']=='adjudication']
        n,votes,conflict=model_votes(blind); _,adjudicated,adj_conflict=model_votes(adj)
        reading=None
        if n<2: status='awaiting_independent_reading'
        elif len(adjudicated)==1 and not adj_conflict: reading=next(iter(adjudicated));status='adjudicated_provisional'
        elif len(adjudicated)>1 or adj_conflict: status='adjudicator_disagreement'
        elif len(votes)==1 and max(votes.values())>=2 and not conflict: reading=next(iter(votes));status='provisional_consensus'
        elif adj: status='unresolved_after_adjudication'
        else: status='needs_adjudication'
        output.append({**row,'status':status,'transcription':reading,'source_placeholder':None if reading is None else '□' in reading,'readings':obs})
    return output


def summarize(run):
    rows=evaluate(run)
    counts=Counter(r['status'] for r in rows)
    models=Counter(model for r in rows for model in {o['model'] for o in r['readings'] if o['stage']=='blind'})
    summary={'entries':len(rows),'status_counts':dict(counts),'blind_attempts_by_model':dict(models),
             'accepted_readings_with_source_placeholder':sum(r['source_placeholder'] is True for r in rows),
             'notice':'Derived view. All readings are provisional, not human verified; □ is an apparent source placeholder.'}
    write(run/'comparison.json',{'summary':summary,'records':rows})
    print(json.dumps(summary,ensure_ascii=False,indent=2))
    return summary


def sheets(args, adjudication=False):
    from PIL import Image, ImageDraw, ImageFont
    rows=evaluate(args.catalog)
    if adjudication:
        rows=[r for r in rows if r['status'] in ('needs_adjudication','adjudicator_disagreement','unresolved_after_adjudication')]
    elif args.model:
        rows=[r for r in rows if not any(o['model']==args.model and o['stage']=='blind' for o in r['readings'])]
    out=args.out or Path(tempfile.mkdtemp(prefix='sealcraft-review-'))
    if out.resolve().is_relative_to(args.catalog.resolve()):
        raise ValueError('contact sheets are scratch; choose a directory outside the catalog')
    if out.exists() and any(out.iterdir()):
        raise ValueError(f'scratch output is not empty: {out}')
    out.mkdir(parents=True,exist_ok=True)
    font=ImageFont.load_default(size=21); manifest=[]
    size=args.sheet_size; columns=4 if adjudication else 6
    w,h=(240,300) if adjudication else (160,240)
    for i in range(0,len(rows),size):
        batch=rows[i:i+size]; image=Image.new('RGB',(columns*w,math.ceil(len(batch)/columns)*h),'white'); draw=ImageDraw.Draw(image)
        for j,r in enumerate(batch):
            x,y=j%columns*w,j//columns*h
            draw.rectangle((x,y,x+w-1,y+h-1),outline='#cccccc')
            draw.text((x+w/2,y+18),r['entry_id'],anchor='mm',font=font,fill='black')
            with Image.open(args.catalog/r['files']['label']) as raw: im=raw.convert('RGB')
            scale=min(3 if adjudication else 2,(w-20)/im.width,(h-48)/im.height)
            im=im.resize((max(1,round(im.width*scale)),max(1,round(im.height*scale))),Image.Resampling.LANCZOS)
            image.paste(im,(x+(w-im.width)//2,y+34+(h-42-im.height)//2))
        name=f'sheet-{i//size+1:03d}';image.save(out/f'{name}.png')
        template=[{'entry_id':r['entry_id'],'key':r['key'],'label_sha256':r['label_sha256'],'reading':None,'note':''} for r in batch]
        write(out/f'{name}.response.json',template)
        manifest.append({'sheet':f'{name}.png','entry_ids':[r['entry_id'] for r in batch]})
        if adjudication:
            write(out/f'{name}.candidates.json',[{'entry_id':r['entry_id'],'readings':r['readings'],'files':r['files']} for r in batch])
    write(out/'manifest.json',manifest)
    (out/'PROMPT.txt').write_text(PROMPT+ ('\nInspect independently first, then compare candidate JSON. Return null if unresolved.' if adjudication else '')+'\n',encoding='utf-8')
    print(f'{len(rows)} entries, {len(manifest)} contact sheets: {out}')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--catalog',type=Path,default=CATALOG)
    s=p.add_subparsers(dest='cmd',required=True)
    q=s.add_parser('import-ocr');q.add_argument('reports',nargs='*',type=Path)
    q=s.add_parser('import-visual');q.add_argument('--model',required=True);q.add_argument('--stage',choices=['blind','adjudication'],default='blind');q.add_argument('--template',type=Path,required=True);q.add_argument('response',type=Path)
    s.add_parser('summary')
    for cmd,size in [('blind',24),('queue',12)]:
        q=s.add_parser(cmd);q.add_argument('--out',type=Path);q.add_argument('--sheet-size',type=int,default=size);q.add_argument('--model')
    a=p.parse_args()
    try:
        if a.cmd=='import-ocr':
            print(f'{import_ocr_reports(a.catalog,a.reports)} new OCR observations imported');summarize(a.catalog)
        elif a.cmd=='import-visual':import_visual(a)
        elif a.cmd=='summary':summarize(a.catalog)
        else:
            if a.sheet_size<1:raise ValueError('sheet size must be positive')
            sheets(a,a.cmd=='queue')
    except (ValueError,KeyError,OSError,TypeError) as exc:p.error(str(exc))

if __name__=='__main__':main()
