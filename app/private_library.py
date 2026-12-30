"""Build and verify a volume payload for gated Studio acceptance testing."""

import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import shutil
import sqlite3
import tempfile

import library
from library_release import (
    ATTRIBUTION,
    COMPATIBILITY,
    DATABASES,
    OPTIONAL,
    check_database,
    compatibility,
    fingerprint,
    media_path,
    readonly,
    regular_files,
    snapshot,
    source_file,
    write_json,
)

MANIFEST = "private-test-manifest.json"
PURPOSE = "private-test"
VERSION = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}")
SHA256 = re.compile(r"[0-9a-f]{64}")


def validate_identity(version, revision):
    if not isinstance(version, str) or not VERSION.fullmatch(version):
        raise ValueError("Invalid private-test payload version")
    if not isinstance(revision, str) or not revision.strip():
        raise ValueError("Application revision required")


def catalog_coverage(root, roots):
    media = set()
    crops = {}
    counts = {"forms": 0, "whole": 0}
    sources = {}
    with closing(readonly(root / DATABASES[0], immutable=True)) as db:
        db.row_factory = sqlite3.Row
        for source, rights, metadata in db.execute(
            "SELECT id, rights, metadata FROM sources"
        ):
            if (
                not source
                or source in sources
                or not isinstance(rights, str)
                or not rights.strip()
                or not isinstance(metadata, str)
                or not isinstance(json.loads(metadata), dict)
            ):
                raise ValueError("Invalid catalog source provenance")
            sources[source] = {
                "rights": rights,
                "metadata_sha256": hashlib.sha256(metadata.encode()).hexdigest(),
                "records": {"forms": 0, "whole": 0},
            }
        db.execute("SELECT form_id, svg, scope_record_id FROM render_options LIMIT 0")
        db.execute("SELECT record_key, reading, evidence FROM claims LIMIT 0")
        rows = db.execute(
            "SELECT r.record_key, r.source_id, r.role, r.crop_path, r.reading, r.origin, "
            "r.locator, r.page_id, r.source_record_id, r.reading_evidence, "
            "f.source_image_sha256, f.baseline_svg, "
            "COALESCE(o.svg,f.preferred_svg,f.baseline_svg) AS vector, "
            "COALESCE(o.method,f.method), f.quality_status, "
            "EXISTS(SELECT 1 FROM claims c WHERE c.record_key=r.record_key) AS claimed "
            "FROM records r" + library.JOINS + " ORDER BY r.record_key"
        )
        previous = None
        for row in rows:
            key = row["record_key"]
            if not key or key == previous:
                raise ValueError("Invalid or duplicate catalog record key")
            previous = key
            if not row["role"]:
                raise ValueError(f"Missing catalog record role: {key}")
            kind = (
                "forms"
                if row["role"] in library.CHAR_ROLES and row["claimed"]
                else "whole"
            )
            counts[kind] += 1
            sources[row["source_id"]]["records"][kind] += 1
            crop = media_path(row["crop_path"], {".png", ".jpg", ".jpeg"}, roots)
            digest = row["source_image_sha256"]
            if not isinstance(digest, str) or not SHA256.fullmatch(digest):
                raise ValueError(f"Invalid crop hash: {crop}")
            if crops.setdefault(crop, digest) != digest:
                raise ValueError(f"Conflicting crop hashes: {crop}")
            media.add(crop)
            for column in ("vector", "baseline_svg"):
                if row[column] is not None:
                    media.add(media_path(row[column], {".svg"}, roots))
        if (
            sum(counts.values())
            != db.execute("SELECT count(*) FROM records").fetchone()[0]
        ):
            raise ValueError("Incomplete catalog joins")
        if not all(counts.values()):
            raise ValueError("Both Forms and Whole must have catalog records")
    return media, crops, counts, sources


def supplemental_coverage(root):
    config, error = library.load_compatibility(root / COMPATIBILITY)
    if error:
        raise ValueError(f"Invalid Library compatibility: {error}")
    prefix = config.get("impressionKeyPrefix", "")
    with closing(readonly(root / DATABASES[0], immutable=True)) as db:
        for alias, name in zip(("corpus", "works"), DATABASES[1:], strict=True):
            uri = (root / name).resolve(strict=True).as_uri() + "?mode=ro&immutable=1"
            db.execute(f"ATTACH DATABASE ? AS {alias}", (uri,))
        counts = {}
        queries = {
            "work_sources": "SELECT source_id FROM works.work_sources",
            "full_inscriptions": (
                "SELECT transcription_id, record_key, original, english, uncertainty, "
                "verification_status FROM works.full_inscriptions"
            ),
            "seal_transcriptions": "SELECT impression_id, text FROM corpus.seal_transcriptions",
            "seal_character_index": "SELECT impression_id, character FROM corpus.seal_character_index",
        }
        for table, query in queries.items():
            counts[table] = db.execute(f"SELECT count(*) FROM ({query})").fetchone()[0]
            if not counts[table]:
                raise ValueError(f"Missing runtime coverage: {table}")
        role_parameters = ",".join("?" for _ in library.CHAR_ROLES)
        whole_record = (
            f"(r.role NOT IN ({role_parameters}) OR NOT EXISTS ("
            "SELECT 1 FROM claims c WHERE c.record_key=r.record_key))"
        )
        for table in ("seal_transcriptions", "seal_character_index"):
            missing = db.execute(
                f"SELECT 1 FROM corpus.{table} AS item WHERE NOT EXISTS ("
                "SELECT 1 FROM records r WHERE r.record_key=? || item.impression_id "
                f"AND {whole_record}) LIMIT 1",
                (prefix, *library.CHAR_ROLES),
            ).fetchone()
            if missing:
                raise ValueError(f"Whole search entry has no catalog record: {table}")
        if db.execute(
            "SELECT 1 FROM works.full_inscriptions AS item WHERE NOT EXISTS ("
            "SELECT 1 FROM records r WHERE r.record_key=item.record_key "
            f"AND {whole_record}) LIMIT 1",
            library.CHAR_ROLES,
        ).fetchone():
            raise ValueError("Whole inscription has no catalog record")
    return counts


def coverage(root):
    roots = compatibility(root)
    media, crops, counts, sources = catalog_coverage(root, roots)
    tables = supplemental_coverage(root)
    return (
        set(DATABASES) | {COMPATIBILITY} | media,
        crops,
        {
            "records": counts,
            "sources": sources,
            "tables": tables,
        },
    )


def runtime_files(required, sources, root):
    files = required | {
        name
        for name in OPTIONAL
        if (root / name).exists() or (root / name).is_symlink()
    }
    if any(source.startswith("codh-") for source in sources):
        files.update(ATTRIBUTION)
    return files


def file_fingerprint(root, name, crops):
    info = fingerprint(root / name)
    if name in crops and info["sha256"] != crops[name]:
        raise ValueError(f"Crop differs from catalog evidence: {name}")
    return info


def verify(payload, expected_digest):
    if not isinstance(expected_digest, str) or not SHA256.fullmatch(expected_digest):
        raise ValueError("Private test requires a configured manifest digest")
    payload = Path(payload)
    files = regular_files(payload)
    raw = (payload / MANIFEST).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_digest:
        raise ValueError("Private test manifest digest mismatch")
    manifest = json.loads(raw)
    if (
        not isinstance(manifest, dict)
        or set(manifest)
        != {
            "purpose",
            "format",
            "version",
            "revision",
            "files",
            "records",
            "sources",
            "tables",
        }
        or manifest["purpose"] != PURPOSE
        or type(manifest["format"]) is not int
        or manifest["format"] != 1
    ):
        raise ValueError("Invalid private-test manifest")
    validate_identity(manifest["version"], manifest["revision"])
    fingerprints = manifest["files"]
    if not isinstance(fingerprints, dict) or set(fingerprints) != files - {MANIFEST}:
        raise ValueError("Private test file inventory differs from manifest")
    if not (set(DATABASES) | {COMPATIBILITY}) <= fingerprints.keys():
        raise ValueError(
            "Private test payload is missing runtime databases or configuration"
        )
    for name, expected in fingerprints.items():
        if fingerprint(payload / name) != expected:
            raise ValueError(f"File checksum or size mismatch: {name}")
    for name in DATABASES:
        with closing(readonly(payload / name, immutable=True)) as db:
            check_database(db)
    required, crops, actual = coverage(payload)
    if runtime_files(required, actual["sources"], payload) != fingerprints.keys():
        raise ValueError("Manifest differs from runtime references")
    if any(manifest[key] != value for key, value in actual.items()):
        raise ValueError("Manifest differs from catalog provenance or coverage")
    for name, digest in crops.items():
        if fingerprints[name]["sha256"] != digest:
            raise ValueError(f"Crop differs from catalog evidence: {name}")
    return manifest


def build(data, output, version, revision):
    validate_identity(version, revision)
    data, output = (Path(path).resolve(strict=True) for path in (data, output))
    roots = compatibility(data)
    protected = [data, *((data / folder).resolve() for folder in roots.values())]
    if any(output.is_relative_to(root) for root in protected):
        raise ValueError("Private test output overlaps source data")
    destination = output / version
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    with tempfile.TemporaryDirectory(prefix=".private-test-", dir=output) as staging:
        payload = Path(staging)
        for name in DATABASES:
            snapshot(source_file(data, name, {}), payload / name)
        shutil.copyfile(source_file(data, COMPATIBILITY, {}), payload / COMPATIBILITY)
        required, crops, actual = coverage(payload)
        files = runtime_files(required, actual["sources"], data)
        for name in sorted(files - set(DATABASES) - {COMPATIBILITY}):
            target = payload / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source_file(data, name, roots), target)
        write_json(
            payload / MANIFEST,
            {
                "purpose": PURPOSE,
                "format": 1,
                "version": version,
                "revision": revision,
                "files": {
                    name: file_fingerprint(payload, name, crops)
                    for name in sorted(files)
                },
                **actual,
            },
        )
        destination.mkdir()
        try:
            payload.rename(destination / "payload")
        except OSError:
            destination.rmdir()
            raise
    return destination / "payload"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("build")
    create.add_argument("--data", type=Path, required=True)
    create.add_argument("--output", type=Path, required=True)
    create.add_argument("--version", required=True)
    create.add_argument("--revision", required=True)
    check = commands.add_parser("verify")
    check.add_argument("payload", type=Path)
    check.add_argument("--manifest-sha256", required=True)
    args = parser.parse_args()
    if args.command == "build":
        payload = build(args.data, args.output, args.version, args.revision)
        print(
            json.dumps(
                {
                    "payload": str(payload),
                    "manifest_sha256": fingerprint(payload / MANIFEST)["sha256"],
                }
            )
        )
    else:
        manifest = verify(args.payload, args.manifest_sha256)
        print(
            json.dumps(
                {
                    key: manifest[key]
                    for key in ("purpose", "version", "revision", "records", "tables")
                }
            )
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
