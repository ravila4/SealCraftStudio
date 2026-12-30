"""Synthetic payload coverage and provisioning tests."""

from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest
from PIL import Image

import library_release
import private_library


def make_data(root):
    for folder in ("catalog/attribution", "corpus", "crops", "vectors", "web"):
        (root / folder).mkdir(parents=True)
    (root / "compatibility.json").write_text(
        '{"assetRoots":{"old/crops":"crops","old/vectors":"vectors"},'
        '"impressionKeyPrefix":"whole:"}'
    )
    (root / "web/source-forms-pilot.js").write_text("/* synthetic */")
    for name in library_release.ATTRIBUTION:
        (root / name).write_text("Synthetic attribution")
    outline = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 3 3">'
        '<path d="M0 0L3 0L3 3Z" fill-rule="evenodd"/></svg>'
    )
    for kind, color in (("form", "black"), ("whole", "red")):
        Image.new("RGB", (3, 3), color).save(root / f"crops/{kind}.png")
        (root / f"vectors/{kind}.svg").write_text(outline)
        (root / f"vectors/{kind}-baseline.svg").write_text(outline)
    (root / "crops/unreferenced.png").write_bytes(b"excluded")

    with closing(sqlite3.connect(root / "catalog/slice.sqlite")) as db, db:
        db.executescript("""
            CREATE TABLE sources(id TEXT PRIMARY KEY, rights TEXT, metadata TEXT);
            CREATE TABLE records(record_key TEXT PRIMARY KEY, form_id TEXT,
                source_id TEXT, crop_path TEXT, role TEXT, reading TEXT, origin TEXT,
                locator TEXT, page_id TEXT, source_record_id TEXT, reading_evidence TEXT);
            CREATE TABLE forms(form_id TEXT PRIMARY KEY, source_image_sha256 TEXT,
                baseline_svg TEXT, preferred_svg TEXT, method TEXT, quality_status TEXT);
            CREATE TABLE claims(record_key TEXT, reading TEXT, evidence TEXT);
            CREATE TABLE render_options(form_id TEXT, svg TEXT, scope_record_id TEXT);
            CREATE TABLE record_render(record_key TEXT, svg TEXT, method TEXT);
            INSERT INTO sources VALUES('codh-fixture', 'fixture terms', '{"title":"Forms fixture"}');
            INSERT INTO sources VALUES('whole-fixture', 'Unverified', '{"title":"Whole fixture"}');
            INSERT INTO claims VALUES('form', '王', 'fixture');
        """)
        for kind, key, source, role in (
            ("form", "form", "codh-fixture", "single_character_candidate"),
            ("whole", "whole:1", "whole-fixture", "whole_impression"),
        ):
            digest = hashlib.sha256(
                (root / f"crops/{kind}.png").read_bytes()
            ).hexdigest()
            db.execute(
                "INSERT INTO forms VALUES(?, ?, ?, ?, 'fixture', 'fixture')",
                (
                    kind,
                    digest,
                    f"old/vectors/{kind}-baseline.svg",
                    f"old/vectors/{kind}.svg",
                ),
            )
            db.execute(
                """INSERT INTO records VALUES(?, ?, ?, ?, ?, NULL,
                   'fixture', 'cell', 'page', ?, 'fixture')""",
                (key, kind, source, f"old/crops/{kind}.png", role, key),
            )
    with closing(sqlite3.connect(root / "corpus/seallib.sqlite")) as db, db:
        db.executescript("""
            CREATE TABLE seal_transcriptions(impression_id INTEGER, text TEXT);
            CREATE TABLE seal_character_index(impression_id INTEGER, character TEXT);
            INSERT INTO seal_transcriptions VALUES(1, '王印');
            INSERT INTO seal_character_index VALUES(1, '王');
        """)
    with closing(sqlite3.connect(root / "source_catalog.sqlite")) as db, db:
        db.executescript("""
            CREATE TABLE work_sources(source_id TEXT, title TEXT);
            CREATE TABLE full_inscriptions(transcription_id INTEGER, record_key TEXT,
                original TEXT, english TEXT, uncertainty TEXT, verification_status TEXT);
            INSERT INTO work_sources VALUES('whole-fixture', 'Whole fixture');
            INSERT INTO full_inscriptions VALUES(1, 'whole:1', '王印', NULL, NULL, 'fixture');
        """)
    return root


@pytest.fixture
def inputs(tmp_path):
    output = tmp_path / "private"
    output.mkdir()
    return make_data(tmp_path / "library"), output


@pytest.fixture
def payload(inputs):
    return private_library.build(*inputs, "fixture-v1", "fixture-revision")


def pin(path):
    return library_release.fingerprint(path / private_library.MANIFEST)["sha256"]


def test_payload_preserves_factual_provenance_and_full_runtime_inventory(payload):
    manifest = private_library.verify(payload, pin(payload))
    assert manifest["records"] == {"forms": 1, "whole": 1}
    assert manifest["sources"]["whole-fixture"]["rights"] == "Unverified"
    assert manifest["sources"]["whole-fixture"]["records"] == {"forms": 0, "whole": 1}
    assert "approval" not in manifest["sources"]["whole-fixture"]
    assert manifest["tables"]["seal_character_index"] == 1
    assert set(manifest["files"]) == {
        *library_release.DATABASES,
        *library_release.ATTRIBUTION,
        "compatibility.json",
        "crops/form.png",
        "crops/whole.png",
        "vectors/form.svg",
        "vectors/whole.svg",
        "vectors/form-baseline.svg",
        "vectors/whole-baseline.svg",
        "web/source-forms-pilot.js",
    }


def test_public_verifier_rejects_private_payload(payload):
    with pytest.raises((OSError, ValueError)):
        library_release.verify(payload)


@pytest.mark.parametrize(
    "name",
    [
        "crops/whole.png",
        "vectors/form-baseline.svg",
        "catalog/attribution/cc-by-sa.json",
    ],
)
def test_build_rejects_missing_runtime_assets(inputs, name):
    data, output = inputs
    (data / name).unlink()
    with pytest.raises((OSError, ValueError)):
        private_library.build(data, output, "fixture-v1", "fixture-revision")
    assert list(output.iterdir()) == []


@pytest.mark.parametrize(
    "change", ["crop", "provenance", "whole", "index", "unlinked-index", "work-schema"]
)
def test_build_rejects_incomplete_or_inconsistent_source(inputs, change):
    data, output = inputs
    if change == "crop":
        (data / "crops/whole.png").write_bytes(b"changed")
    else:
        db_name, sql = {
            "provenance": ("catalog/slice.sqlite", "UPDATE sources SET metadata='[]'"),
            "whole": (
                "catalog/slice.sqlite",
                "DELETE FROM records WHERE record_key = 'whole:1'",
            ),
            "index": ("corpus/seallib.sqlite", "DELETE FROM seal_character_index"),
            "unlinked-index": (
                "corpus/seallib.sqlite",
                "UPDATE seal_character_index SET impression_id=9",
            ),
            "work-schema": (
                "source_catalog.sqlite",
                "ALTER TABLE full_inscriptions DROP COLUMN original",
            ),
        }[change]
        with closing(sqlite3.connect(data / db_name)) as db, db:
            db.execute(sql)
    with pytest.raises((ValueError, sqlite3.Error)):
        private_library.build(data, output, "fixture-v1", "fixture-revision")
    assert list(output.iterdir()) == []


def test_missing_role_cannot_count_as_a_whole_record(inputs):
    data, output = inputs
    with closing(sqlite3.connect(data / "catalog/slice.sqlite")) as db, db:
        db.executescript("""
            UPDATE records SET role=NULL WHERE record_key='whole:1';
            INSERT INTO claims VALUES('whole:1', '王', 'fixture');
        """)
    with pytest.raises(ValueError, match="record role"):
        private_library.build(data, output, "fixture-v1", "fixture-revision")


def test_whole_search_cannot_point_to_a_character_form(inputs):
    data, output = inputs
    with closing(sqlite3.connect(data / "catalog/slice.sqlite")) as db, db:
        db.executescript("""
            UPDATE records SET record_key='whole:2' WHERE record_key='whole:1';
            UPDATE records SET record_key='whole:1' WHERE record_key='form';
            UPDATE claims SET record_key='whole:1' WHERE record_key='form';
        """)
    with pytest.raises(ValueError, match="Whole search"):
        private_library.build(data, output, "fixture-v1", "fixture-revision")


def test_build_leaves_inputs_and_existing_payload_intact(inputs, payload):
    data, output = inputs
    original = pin(payload)
    with pytest.raises(FileExistsError):
        private_library.build(data, output, "fixture-v1", "different-revision")
    assert pin(payload) == original
    assert not (data / private_library.MANIFEST).exists()
    with pytest.raises(ValueError, match="overlaps"):
        private_library.build(data, data, "another", "fixture-revision")


@pytest.mark.parametrize("change", ["changed", "missing", "extra", "symlink"])
def test_verification_rejects_changed_inventory(payload, change):
    expected = pin(payload)
    path = payload / "crops/whole.png"
    if change == "changed":
        path.write_bytes(b"changed")
    elif change == "missing":
        path.unlink()
    elif change == "extra":
        (payload / "catalog/slice.sqlite-wal").touch()
    else:
        path.unlink()
        path.symlink_to("form.png")
    with pytest.raises(ValueError):
        private_library.verify(payload, expected)


def test_verification_requires_external_manifest_pin(payload):
    expected = pin(payload)
    manifest_path = payload / private_library.MANIFEST
    manifest_path.write_text(manifest_path.read_text() + " ")
    with pytest.raises(ValueError, match="manifest digest"):
        private_library.verify(payload, expected)


@pytest.mark.parametrize("field", ["sources", "records", "tables", "purpose", "format"])
def test_verification_checks_manifest_claims_even_with_matching_pin(payload, field):
    manifest_path = payload / private_library.MANIFEST
    manifest = library_release.read_json(manifest_path)
    manifest[field] = {}
    library_release.write_json(manifest_path, manifest)
    with pytest.raises(ValueError):
        private_library.verify(payload, pin(payload))


def test_verification_detects_omitted_whole_media_even_with_matching_pin(payload):
    manifest_path = payload / private_library.MANIFEST
    manifest = library_release.read_json(manifest_path)
    name = "crops/whole.png"
    (payload / name).unlink()
    del manifest["files"][name]
    library_release.write_json(manifest_path, manifest)
    with pytest.raises(ValueError, match="runtime references"):
        private_library.verify(payload, pin(payload))


def test_cli_outputs_payload_path_and_manifest_pin(inputs):
    data, output = inputs
    script = Path(private_library.__file__)
    result = subprocess.check_output(
        [
            sys.executable,
            "-B",
            str(script),
            "build",
            "--data",
            str(data),
            "--output",
            str(output),
            "--version",
            "fixture-v1",
            "--revision",
            "fixture-revision",
        ],
        text=True,
    )
    built = json.loads(result)
    payload = Path(built["payload"])
    assert built["manifest_sha256"] == pin(payload)
    subprocess.run(
        [
            sys.executable,
            "-B",
            str(script),
            "verify",
            str(payload),
            "--manifest-sha256",
            built["manifest_sha256"],
        ],
        check=True,
        capture_output=True,
    )
