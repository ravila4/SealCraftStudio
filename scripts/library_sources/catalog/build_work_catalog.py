"""Build the app-owned reviewed metadata catalog from research and local evidence."""
from pathlib import Path
import sqlite3
import json
import os

ROOT = Path(os.environ['SEALLIB_BUILD_DIR']).resolve()
INPUTS = Path(os.environ['SEALLIB_DATASETS']).resolve() / 'library-inputs/curation'
WORKS = INPUTS / 'works.json'
TRANSLATIONS = INPUTS / 'translations.json'
INSCRIPTIONS = INPUTS / 'whole-inscriptions.json'
TARGET = ROOT / 'source_catalog.sqlite'
work_rows = json.loads(WORKS.read_text())
translations = json.loads(TRANSLATIONS.read_text())["translations"]
inscriptions = json.loads(INSCRIPTIONS.read_text())["entries"]
title_translations = {r["original"]: r["english"] for r in translations if r["field"] in ("title", "work")}
credit_translations = {r["original"]: r["english"] for r in translations if r["field"] in ("creator", "creator_credit")}
credit_translations.update({
    "細井 知慎（Hosoi Chishin） 書、真 利郷（Shin Toshisato） 編": "Hosoi Chishin (細井 知慎), calligraphy; Shin Toshisato (真 利郷), editor",
    "小山政紀": "小山政紀 (compiler; catalogued author/editor)",
    "羅福頤 撰": "Luo Fuyi (羅福頤), compiler",
    "陳介祺 輯": "Chen Jieqi (陳介祺), compiler",
})
holder_translations = {
    "お茶の水女子大学附属図書館": "Ochanomizu University Library",
    "ハーバード大学図書館ハーバード燕京図書館": "Harvard-Yenching Library, Harvard University",
    "中國國家圖書館": "National Library of China",
    "京都大学人文科学研究所": "Institute for Research in Humanities, Kyoto University",
    "国文学研究資料館 松野陽一旧蔵書": "National Institute of Japanese Literature, formerly in Matsuno Yōichi's collection",
    "国立国会図書館": "National Diet Library",
    "國立臺灣大學圖書館": "National Taiwan University Library",
    "新潟大学附属図書館": "Niigata University Library",
    "早稲田大学図書館": "Waseda University Library",
}
date_translation = {
    "1802 preface; publication year unknown": "1802 年序，出版年份不詳",
    "1837 preface; publication year unknown": "1837 年序，出版年份不詳",
    "Manuscript, copy date unknown": "手稿，抄寫日期不詳",
    "Manuscript, publication year unknown": "手稿，出版年份不詳",
    "Handwritten draft, publication date not recorded in NDL catalog.": "手稿，日本國立國會圖書館書目未記載出版日期。",
    "Second printing of 1981 edition. Month uncertain across bibliographic sources.": "1981 年版第二次印刷，月份在書目資料中未能確定。",
}
source = sqlite3.connect((ROOT / "catalog/slice.sqlite").as_uri()+"?mode=ro",uri=True)
represented = dict(source.execute("SELECT s.id,s.metadata FROM sources s WHERE EXISTS (SELECT 1 FROM records r WHERE r.source_id=s.id)"))
assert set(represented)=={r["source_id"] for r in work_rows}
corpus = sqlite3.connect((ROOT/"corpus/seallib.sqlite").as_uri()+"?mode=ro",uri=True)
assert not TARGET.exists(), TARGET
db=sqlite3.connect(TARGET)
db.executescript("""
CREATE TABLE work_sources (
    source_id TEXT PRIMARY KEY, work_id TEXT NOT NULL,
    title TEXT NOT NULL, title_english TEXT NOT NULL, title_translation_note TEXT NOT NULL,
    work_credit TEXT, credit_english TEXT, publication_date TEXT, date_note TEXT, date_note_zh TEXT,
    holder TEXT, holder_english TEXT, source_url TEXT, source_scope TEXT CHECK(source_scope IN ('book','exact')), link_context TEXT,
    evidence_json TEXT NOT NULL, original_metadata_json TEXT NOT NULL, translation_json TEXT NOT NULL
) STRICT;
CREATE INDEX works_by_edition ON work_sources(work_id);
CREATE TABLE full_inscriptions (
    transcription_id INTEGER PRIMARY KEY, record_key TEXT NOT NULL, impression_id INTEGER NOT NULL,
    original TEXT NOT NULL, english TEXT, uncertainty TEXT, classification TEXT,
    transcription_status TEXT NOT NULL, verification_status TEXT NOT NULL, evidence_json TEXT NOT NULL
) STRICT;
CREATE INDEX inscriptions_by_record ON full_inscriptions(record_key);
""")
for work in work_rows:
    key=work["source_id"]
    raw=json.loads(represented[key])
    title=work["title"]
    # Preserve original source title and link the reviewed descriptive translation.
    en=title_translations.get(title)
    assert en, (key,title)
    credit=work.get("work_credit")
    # The public NDL catalog establishes author/editor; the role is supplied explicitly by the user.
    if key.endswith(tuple(f"TE{i:05}" for i in range(27,39))):
        assert credit.startswith("小山政紀")
        credit="小山政紀"
    credit_en=credit_translations.get(credit)
    assert not credit or credit_en, (key,credit)
    note="Descriptive English rendering, not an established official translation."
    holder=work.get("holder")
    date_note=work.get("date_note")
    assert not work.get("original_artist") and not work.get("original_period")
    assert not work.get("source_url") or work["source_url"].startswith("https://")
    tr=[r for r in translations if r["source_id"]==key]
    db.execute("INSERT INTO work_sources VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
        key,work["work_id"],title,en,note,credit,credit_en,work.get("publication_date"),date_note,
        date_translation.get(date_note),holder,holder_translations.get(holder),work.get("source_url"),work.get("source_scope"),work.get("link_context"),
        json.dumps(work,ensure_ascii=False),json.dumps(raw,ensure_ascii=False),
        json.dumps({"drafts":tr,"reviewed_title":en,"reviewed_credit":credit_en,"title_note":note},ensure_ascii=False),
    ))
for entry in inscriptions:
    tid=entry["transcription_id"]
    actual=corpus.execute("SELECT impression_id,text,status,verification_status FROM seal_transcriptions WHERE id=?",(tid,)).fetchone()
    assert actual==(entry["impression_id"],entry["original"],entry["transcription_status"],entry["verification_status"])
    assert source.execute("SELECT 1 FROM records WHERE record_key=? AND role IN ('whole_impression','compound_impression')",(entry["record_key"],)).fetchone()
    db.execute("INSERT INTO full_inscriptions VALUES (?,?,?,?,?,?,?,?,?,?)", (
        tid,entry["record_key"],entry["impression_id"],entry["original"],entry["english"],entry["uncertainty"],
        entry["classification"],entry["transcription_status"],entry["verification_status"],json.dumps(entry,ensure_ascii=False),
    ))
db.commit()
print(db.execute("SELECT count(*),count(distinct work_id),count(title_english),count(credit_english),count(source_url),count(publication_date) FROM work_sources").fetchone())
print(db.execute("SELECT count(*),count(distinct original),count(english) FROM full_inscriptions").fetchone())
print(db.execute("PRAGMA integrity_check").fetchone())
db.close()
