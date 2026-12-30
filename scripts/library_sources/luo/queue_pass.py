"""Materialize the two-way comparison one page at a time. No label prediction."""
from segment import *
import time
def generate(k,model):
    im=image(k)
    pagepath=P/'pages'/f'{k}.png'
    if not pagepath.exists():im.save(pagepath,compress_level=1)
    rec=layouts[k]
    both=[]
    for col,old,out in zip(rec['columns'],pending[k]['columns'],infer(k,model,im)):
        guesses=old['first_and_gap_hypotheses']
        spans=out['predicted']
        out.update(body=col['body'],header_window=col['header_window'],prior=guesses,
                   old_only=[s for s in guesses if s not in spans],
                   new_only=[s for s in spans if s not in guesses],
                   agree=[s for s in spans if s in guesses])
        both.append(out)
    save(D/'review/raw'/f'{k}.json',dict(id=k,page_sha256=sha(pagepath),columns=both))
if __name__=='__main__':
    import sys
    (D/'review/raw').mkdir(exist_ok=True)
    model=json.loads((D/'model.json').read_text())
    keys=list(dict.fromkeys(held+sys.argv[1:]+list(pending)))
    for i,k in enumerate(keys):
        if (D/'review/raw'/f'{k}.json').exists():continue
        generate(k,model)
        if i%25==0:print(i+1,k,flush=True)
        time.sleep(.16)
