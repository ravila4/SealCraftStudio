"""Post-test model observations on title pages, kept apart from the frozen estimates."""
from segment import *
openers=[16,20,30,42,48,56,72,88,94,102,114,122,134,142]
def is_title(k,i):return k.startswith('v1') and int(k[4:]) in openers and i<=2
def sections():
    records=[]
    for k,r in layouts.items():
        v,p=r['volume'],r['pdf_page']
        start=max(n for n in openers if n<=p) if v==1 else 3
        opening=pid(v,start)
        num=openers.index(start)+1 if v==1 else None
        records.append(dict(page=k,volume=v,pdf_page=p,section='main' if num else 'appendix',
              juan=num,opening_page=opening,opening_scan='pages/'+opening+'.png',
              title_byline_windows=[c['body'] for c in layouts[opening]['columns'][:2]] if num else None,
              method='model_visual_openers_and_page_order',human_verified=False))
    lines(P/'sections.jsonl',records)
if __name__=='__main__':sections()
