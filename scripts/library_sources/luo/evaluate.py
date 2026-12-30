from segment import *
def parse(path):
    ref={}
    for line in path.read_text().splitlines():
        if not line or line.startswith('#'):continue
        k,*groups=line.split()
        assert len(groups)==6 and k in pending and k not in ref
        ref[k]=[]
        for col,g in zip(layouts[k]['columns'],groups):
            bands=col['body_ink']
            spans=[]
            for group in ([] if g in ['-','!'] else g.split(',')):
                ids=[ord(a)-65 for a in group]
                assert ids==list(range(min(ids),max(ids)+1))
                spans.append([bands[ids[0]][0],bands[ids[-1]][1]])
            assert all(a[1]<b[0] for a,b in zip(spans,spans[1:]))
            ref[k].append(spans)
    return ref
def score(k,c,guess,ref):
    def ignored(s):return k=='v1-p075' and c==1 and s[0]>=1632
    return dict(match=[s for s in guess if s in ref],
                missed=[s for s in ref if s not in guess],
                extra=[s for s in guess if s not in ref and not ignored(s)],
                unscored=[s for s in guess if ignored(s)])
def main():
    frozen=json.loads((D/'frozen.json').read_text())
    assert all(sha(D/f)==v for f,v in frozen.items())
    model=json.loads((D/'model.json').read_text())
    ref=parse(D/'holdout.txt')
    assert list(ref)==held
    data=[];scores=[]
    for k in held:
        stats=Counter()
        for i,(pr,old,sel) in enumerate(zip(infer(k,model,image(k)),pending[k]['columns'],ref[k]),1):
            a=score(k,i,old['first_and_gap_hypotheses'],sel)
            b=score(k,i,pr['predicted'],sel)
            data.append(dict(id=pr['id'],reference=sel,baseline=a,detector=b))
            stats.update({name+key:len(v) for name,val in [('old_',a),('new_',b)] for key,v in val.items()})
            if b['missed'] or b['extra'] or b['unscored']:print(pr['id'],b)
        scores.append(dict(page=k,**stats))
    lines(D/'review/comparison.jsonl',data)
    save(D/'review/scores.json',scores)
    for s in scores:print(*s.values())
    print({name:sum(r[name] for r in scores) for name in scores[0] if name!='page'})
if __name__=='__main__':main()
