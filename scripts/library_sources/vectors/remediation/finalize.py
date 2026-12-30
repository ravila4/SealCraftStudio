import hashlib,json,sqlite3,xml.etree.ElementTree as ET
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from recover import OUT
from workflow import HERE,ROOT

db=sqlite3.connect(OUT/'remediation.sqlite')
db.execute('create table if not exists candidate_checks(sha text primary key,status text,svg_sha256 text,crop_sha256 text)')
attempts=[json.loads(x[0]) for x in db.execute("select metadata from attempts where status='candidate'")]
def verify(r):
    try:
        p=OUT/r['svg'];raw=p.read_bytes();root=ET.fromstring(raw);ns='{http://www.w3.org/2000/svg}'
        assert root.find(ns+'path').attrib['d']
        assert r['metrics']['iou']>=.98 and r['metrics']['topology']
        return r['sha'],'verified',hashlib.sha256(raw).hexdigest(),hashlib.sha256((OUT/r['crop']).read_bytes()).hexdigest()
    except (OSError,ET.ParseError,AssertionError,KeyError,AttributeError) as exc:
        return r['sha'],'failed:'+type(exc).__name__,None,None
with ThreadPoolExecutor(max_workers=10) as ex:
    for result in ex.map(verify,attempts):db.execute('insert or replace into candidate_checks values (?,?,?,?)',result)
db.commit()
# All selected versions are indexed independently of former primaries.
db.execute('create table if not exists selected_renders(id text primary key,parent_sha text,category text,svg text,metadata text)')
options=[]
def add(ident,parent,category,svg,r):
    path=OUT/svg;raw=path.read_bytes()
    root=ET.fromstring(raw);assert root.find('{http://www.w3.org/2000/svg}path').attrib['d']
    rec=dict(r,selected_svg=svg,selected_svg_sha256=hashlib.sha256(raw).hexdigest(),category=category,parent_sha=parent)
    options.append(rec)
    db.execute('insert or replace into selected_renders values (?,?,?,?,?)',(ident,parent,category,svg,json.dumps(rec)))
for sha,meta in db.execute("select sha,metadata from selections where decision='selected_evidence_backed'"):
    r=json.loads(meta);add(sha,sha,'source_context_recovery',r['svg'],r)
p=OUT/'guxi'
for r in json.loads((p/'recovered-selected.json').read_text()):
    add(r['id'],None,'new_impression_from_unprocessed_page',r['selected_svg'],r)
for r in json.loads((p/'split-selected.json').read_text()):
    add(r['id'],r['parent_sha'],'separate_impression_from_merged_crop',r['selected_svg'],r)
for r in json.loads((p/'red-repairs-selected.json').read_text()):
    add(r['id'],r['parent_sha'],'red_ink_cleanup',r['svg'],r)
db.executescript('''
DROP VIEW IF EXISTS rendering_review;
CREATE VIEW rendering_review AS SELECT t.sha AS form_id,t.context_kind,t.context_path,t.record_id AS context_record_id,
 json_extract(t.metadata,'$.source') AS source,
 json_extract(t.metadata,'$.flags') AS flags,
 json_extract(t.metadata,'$.svg') AS previous_svg,
 a.status AS context_status,json_extract(a.metadata,'$.svg') AS context_candidate_svg,
 json_extract(a.metadata,'$.outside_fraction') AS outside_fraction,
 v.decision AS visual_sample_decision,
 tiny.decision AS compact_crop_review,
 s.decision AS remediation_decision,
 json_extract(s.metadata,'$.svg') AS remediation_svg
 FROM targets t JOIN attempts a USING(sha)
 LEFT JOIN visual_review v USING(sha) LEFT JOIN tiny_review tiny USING(sha) LEFT JOIN selections s USING(sha);
''')
db.commit()
(OUT/'selected-renders.json').write_text(json.dumps(options,ensure_ascii=False,indent=2))
def flag_counts(flag):
    return dict(db.execute("""select a.status,count(*) from targets t join attempts a using(sha)
       where exists(select 1 from json_each(t.metadata,'$.flags') where value=?) group by 1""",(flag,)))
old=sqlite3.connect((HERE/'inventory.sqlite').as_uri()+'?mode=ro&immutable=1',uri=True)
codh=sqlite3.connect(f'file:{ROOT/"codh/catalog.sqlite"}?mode=ro&immutable=1',uri=True)
rights=[dict(zip(['license','sources','records','groups'],r)) for r in codh.execute("select s.license,count(distinct s.source_id),count(*),count(distinct a.sha256) from assets a join sources s using(source_id) group by s.license")]
split=json.loads((p/'split-selected.json').read_text());face=json.loads((p/'face-alternatives.json').read_text());new=json.loads((p/'recovered-selected.json').read_text())
report={
 'flagged_targets':db.execute('select count(*) from targets').fetchone()[0],
 'context_status':dict(db.execute('select status,count(*) from attempts group by 1')),
 'rim_touch_status':flag_counts('rim_touch'),'tiny_status':flag_counts('tiny'),'fragmented_status':flag_counts('fragmented'),
 'candidate_file_checks':dict(db.execute('select status,count(*) from candidate_checks group by 1')),
 'rim_sample':dict(db.execute('select decision,count(*) from visual_review group by 1')),
 'rim_sample_sources':db.execute("select count(distinct json_extract(metadata,'$.source')) from visual_review").fetchone()[0],
 'compact_review':dict(db.execute('select decision,count(*) from tiny_review group by 1')),
 'selection_status':dict(db.execute('select decision,count(*) from selections group by 1')),
 'selected_renders':dict(db.execute('select category,count(*) from selected_renders group by 1')),
 'guxi_new_impressions':len(new),'guxi_blank_pages':len(json.loads((p/'blank-pages.json').read_text())),
 'guxi_new_threshold_changes':sum(r['selected_mode']!='fixed-red' for r in new),
 'guxi_merged_parents':len({r['parent_sha'] for r in split}),'guxi_split_impressions':len(split),
 'guxi_split_threshold_changes':sum(r['selected_mode']!='fixed-red' for r in split),
 'guxi_net_additional_impressions':len(new)+len(split)-len({r['parent_sha'] for r in split}),
 'guxi_face_alternatives':len(face),'guxi_face_parents':len({r['parent_sha'] for r in face}),
 'guxi_red_risk':db.execute("select count(*) from guxi_quality where json_extract(metadata,'$.neutral_fraction')>=.01").fetchone()[0],
 'guxi_multiple_red_clusters':db.execute("select count(*) from guxi_quality where json_extract(metadata,'$.red_clusters')>1").fetchone()[0],
 'codh_rights':rights,
 'database_integrity':db.execute('pragma quick_check').fetchone()[0],
}
(OUT/'summary.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps(report,indent=2))
