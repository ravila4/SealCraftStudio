"""Source-specific selections supplied from local curated inputs."""

import json
import os
from pathlib import Path
import subprocess
import sys

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts/library_sources"


def inputs(tmp_path, relative, content):
    datasets = tmp_path / "datasets"
    path = datasets / "library-inputs" / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content), encoding="utf-8")
    return datasets


def environment(tmp_path, datasets):
    return {
        **os.environ,
        "SEALLIB_DATASETS": str(datasets),
        "SEALLIB_BUILD_DIR": str(tmp_path / "build"),
    }


def test_luo_uses_provisioned_margin_and_key(tmp_path):
    margin = {"1-3": ["test", "margin"]}
    key = {"X": [1, 20, 40, "test title", None]}
    datasets = inputs(tmp_path, "luo/bibliography.json", {"margins": margin, "key": key})
    script = SCRIPTS / "luo/build.py"
    result = subprocess.run(
        [sys.executable, "-c", "import json, build; print(json.dumps([build.MARGINS, build.KEY]))"],
        cwd=script.parent,
        env=environment(tmp_path, datasets),
        check=True,
        capture_output=True,
        text=True,
    )
    assert json.loads(result.stdout) == [margin, key]


def test_legacy_trace_uses_provisioned_labels(tmp_path):
    selections = {"X": ["test-source-id"]}
    datasets = inputs(tmp_path, "curation/legacy-trace-ids.json", selections)
    script = SCRIPTS / "vectors/trace_legacy.py"
    result = subprocess.run(
        [sys.executable, "-c", "import json, trace_legacy; print(json.dumps(trace_legacy.IDS))"],
        cwd=script.parent,
        env=environment(tmp_path, datasets),
        check=True,
        capture_output=True,
        text=True,
    )
    assert json.loads(result.stdout) == selections


def test_shizhong_builds_provisioned_record(tmp_path):
    record = {
        "id": "v001-p008-s1",
        "volume": 1,
        "pdf_page": 8,
        "kind": "whole_seal",
        "bbox": [10, 70, 30, 90],
        "parent_id": None,
        "visible_source_text": None,
        "visible_text_columns": None,
        "suggested_reading": None,
        "reading_confidence": None,
        "search_aliases": [],
        "note": "Synthetic record",
    }
    datasets = inputs(tmp_path, "shizhong/records.json", [record])
    raw = datasets / "shizhong-shanfang-yinju-1883/raw"
    raw.mkdir(parents=True)
    for volume in (1, 50):
        (raw / f"shizhong-shanfang-yinju-1883-vol-{volume:03d}.pdf").write_bytes(b"fixture")
    output = tmp_path / "build"
    for folder in ("pages", "crops", "overlays"):
        (output / folder).mkdir(parents=True)
    Image.new("RGB", (100, 100), "white").save(output / "pages/v001-08.png")
    subprocess.run(
        [sys.executable, str(SCRIPTS / "shizhong/build.py")],
        env=environment(tmp_path, datasets),
        check=True,
    )
    produced = json.loads((output / "records.jsonl").read_text())
    assert {key: produced[key] for key in record} == record
    assert Image.open(output / "crops/v001-p008-s1.png").size == (20, 20)


def test_pack_requires_external_source_curation():
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        from pack_source_bundle import REQUIRED_INPUTS
    finally:
        sys.path.pop(0)
    assert {"luo/bibliography.json", "shizhong/records.json", "curation/legacy-trace-ids.json",
            "curation/vector-threshold-selections.json", "curation/reported-blob.json"} <= set(REQUIRED_INPUTS)


def test_shizhong_rejects_invalid_record_id_before_reading_source_files(tmp_path):
    datasets = inputs(tmp_path, "shizhong/records.json", [{"id": "invalid record"}])
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "shizhong/build.py")],
        env=environment(tmp_path, datasets),
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "Invalid Shizhong record ID" in result.stderr
