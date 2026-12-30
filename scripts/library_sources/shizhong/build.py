"""Build overlays, crops, records.jsonl and index.html from pages/*.png.

Page images come from: pdftoppm -r 300 -f PAGE -l PAGE -png VOLUME.pdf pages/vNNN
Boxes are [x0, y0, x1, y1] in pixels of the 300 dpi page image, top-left origin,
x1 and y1 exclusive.
"""
import hashlib, json, os, re
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUT = Path(os.environ["SEALLIB_BUILD_DIR"]).resolve()
DATASETS = Path(os.environ["SEALLIB_DATASETS"]).resolve()
RAW = DATASETS / "shizhong-shanfang-yinju-1883/raw"
SOURCE_ID = {1: "NLC892-412000003375-152057", 50: "NLC892-412000003375-152642"}
COLOR = {"whole_seal": "red", "glyph": "blue", "text_block": "green",
         "margin_text": "darkorange", "excluded_mark": "gray"}

# Curated source records are supplied separately from the script.
R = json.loads((DATASETS / "library-inputs/shizhong/records.json").read_text(encoding="utf-8"))

for record in R:
    ident = record.get("id")
    if not isinstance(ident, str) or not re.fullmatch(r"v[0-9]{3}-p[0-9]{3}-[stx][0-9]+(?:-g[0-9]+)?", ident):
        raise ValueError("Invalid Shizhong record ID")

def pdf(v): return RAW / f"shizhong-shanfang-yinju-1883-vol-{v:03d}.pdf"
sha = {v: hashlib.sha256(pdf(v).read_bytes()).hexdigest() for v in SOURCE_ID}
ids = {r["id"]: r for r in R}
assert len(ids) == len(R)
font = ImageFont.load_default(size=44)
pages = {}
for r in R:
    v, p = r["volume"], r["pdf_page"]
    name = f"v{v:03d}-{p:02d}.png"
    if name not in pages:
        im = Image.open(OUT / "pages" / name); im.load()
        pages[name] = (im, im.convert("RGB"))
    im, ov = pages[name]
    x0, y0, x1, y1 = r["bbox"]
    assert 0 <= x0 < x1 <= im.width and 0 <= y0 < y1 <= im.height, r["id"]
    if r["kind"] == "glyph":
        a = ids[r["parent_id"]]; b = a["bbox"]
        assert a["kind"] == "whole_seal" and a["pdf_page"] == p and a["volume"] == v
        assert b[0] <= x0 and b[1] <= y0 and x1 <= b[2] and y1 <= b[3], r["id"]
    assert (r["suggested_reading"] is None) == (r["reading_confidence"] is None)
    im.crop(r["bbox"]).save(OUT / "crops" / f"{r['id']}.png")
    d = ImageDraw.Draw(ov); c = COLOR[r["kind"]]
    d.rectangle((x0, y0, x1-1, y1-1), outline=c, width=5)
    label = r["id"].split("-", 2)[2]
    if r["kind"] == "glyph": d.text((x0+8, y0+4), label.split("-")[1], fill=c, font=font, stroke_width=3, stroke_fill="white")
    else: d.text((x0, y0-56), label, fill=c, font=font, stroke_width=3, stroke_fill="white")
    r.update(source_id=SOURCE_ID[v], source_pdf=str(pdf(v).relative_to(DATASETS.parent)), source_sha256=sha[v],
        page_image=f"pages/{name}", page_image_size=list(im.size), dpi=300, overlay=f"overlays/{name}", crop=f"crops/{r['id']}.png",
        transcribed_by="AI model, visual inspection", human_reviewed=False)
for name, (_, ov) in pages.items(): ov.save(OUT / "overlays" / name)
(OUT / "records.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False)+"\n" for r in R), encoding="utf-8")

data = json.dumps(R, ensure_ascii=False).replace("</", "<\\/")
(OUT / "index.html").write_text("""<!doctype html><html lang="en"><meta charset="utf-8"><title>SealLib source pilot</title>
<style>body{font:16px system-ui;max-width:1000px;margin:2rem auto;padding:0 1rem}input,select{font:inherit;padding:.4rem}
article{display:flex;gap:1rem;border-top:1px solid #bbb;padding:1rem 0}article img{width:150px;max-height:220px;object-fit:contain}dl{margin:0}dt{font-weight:600}dd{margin:0 0 .4rem}</style>
<h1>SealLib source pilot</h1><p>Four pages, volumes 1 and 50. An AI model made every transcription and reading, and no person has reviewed them.
Search covers source text, suggested readings, aliases, notes and ids. A whole-seal record is not a character record.</p>
<input id="q" placeholder="Search records" aria-label="Search"> <select id="k" aria-label="Kind"><option value="">all kinds</option>
<option>whole_seal</option><option>glyph</option><option>text_block</option><option>margin_text</option><option>excluded_mark</option></select> <span id="n"></span><main id="m"></main>
<script>
const R="""+data+""";
function match(r,q,k){q=q.trim().toLowerCase();return (!k||r.kind===k)&&[r.id,r.visible_source_text,r.suggested_reading,r.note,...r.search_aliases].some(s=>s&&s.toLowerCase().includes(q))}
</script><script>
const $=i=>document.getElementById(i),esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const val=s=>s===null?'<i>null (unknown or not present)</i>':esc(s);
function show(){const h=R.filter(r=>match(r,$('q').value,$('k').value));$('n').textContent=h.length+' of '+R.length;
$('m').innerHTML=h.map(r=>`<article><a href="${r.crop}"><img src="${r.crop}" alt="${r.id}"></a><dl>
<dt>${r.id} (${r.kind})</dt><dd>Volume ${r.volume}, PDF page ${r.pdf_page}, bbox [${r.bbox.join(', ')}] at 300 dpi</dd>
<dt>Visible source text</dt><dd>${val(r.visible_source_text)}</dd><dt>Model-suggested reading</dt><dd>${val(r.suggested_reading)}${r.reading_confidence?' (model confidence: '+r.reading_confidence+')':''}</dd>
<dd>${esc(r.note)}</dd><dd><a href="${r.overlay}">Page with boxes</a> · <a href="${r.page_image}">Plain page</a> · <a href="../../${r.source_pdf}#page=${r.pdf_page}">Source PDF</a>${r.parent_id?' · Part of '+r.parent_id:''}</dd></dl></article>`).join('')}
$('q').oninput=$('k').onchange=show;show();
</script></html>""", encoding="utf-8")
print(len(R), "records")
