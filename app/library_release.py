"""Build local, versioned Library releases for volume provisioning."""

import argparse
from contextlib import closing
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import sqlite3
import tempfile

import library

DATABASES = ("catalog/slice.sqlite", "corpus/seallib.sqlite", "source_catalog.sqlite")
REVIEW = "rights-review.json"
MANIFEST = "manifest.json"
COMPATIBILITY = "compatibility.json"
OPTIONAL = (
    "web/source-forms-pilot.js",
    "web/legacy-source-record.js",
    "web/source-forms-pilot.json",
)
ATTRIBUTION = tuple(
    f"catalog/attribution/{license_id}.{extension}"
    for license_id in ("cc-by-sa", "cc-by-nc-sa")
    for extension in ("csv", "json")
)


def write_json(path, value):
    path.write_text(
        json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def readonly(path, immutable=False):
    uri = path.resolve(strict=True).as_uri() + "?mode=ro"
    if immutable:
        uri += "&immutable=1"
    return sqlite3.connect(uri, uri=True)


def snapshot(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    with (
        closing(readonly(source)) as original,
        closing(sqlite3.connect(destination)) as copy,
    ):
        original.backup(copy)
        copy.execute("PRAGMA journal_mode=DELETE")


def media_path(value, suffixes, roots):
    if not isinstance(value, str):
        raise ValueError("Missing referenced media")
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts or path.suffix.lower() not in suffixes:
        raise ValueError(f"Invalid referenced media: {value}")
    for prefix, directory in roots.items():
        if path.is_relative_to(prefix):
            return (PurePosixPath(directory) / path.relative_to(prefix)).as_posix()
    raise ValueError(f"Unknown media root: {value}")


def compatibility(release):
    config, error = library.load_compatibility(release / COMPATIBILITY)
    if error:
        raise ValueError(f"Invalid Library compatibility: {error}")
    return config["assetRoots"]


def references(release):
    """Derive the exact media set from the same joins used by the runtime."""
    roots = compatibility(release)
    with closing(readonly(release / DATABASES[0], immutable=True)) as db:
        db.row_factory = sqlite3.Row
        rights = dict(db.execute("SELECT id, rights FROM sources"))
        count = db.execute("SELECT count(*) FROM records").fetchone()[0]
        rows = db.execute(
            "SELECT "
            + library.FIELDS
            + ", EXISTS(SELECT 1 FROM claims c WHERE c.record_key=r.record_key) AS claimed "
            "FROM records r" + library.JOINS
        )
        media = set()
        counts = {"forms": 0, "whole": 0}
        for row in rows:
            kind = (
                "forms"
                if row["role"] in library.CHAR_ROLES and row["claimed"]
                else "whole"
            )
            counts[kind] += 1
            crop = media_path(row["crop_path"], {".png", ".jpg", ".jpeg"}, roots)
            media.add(crop)
            for key in ("vector", "baseline_svg"):
                if row[key] is not None:
                    media.add(media_path(row[key], {".svg"}, roots))
        if sum(counts.values()) != count or not all(counts.values()):
            raise ValueError("Incomplete catalog joins or missing Library view")
    return media, counts, rights


def check_review(review, rights):
    if not isinstance(review, dict) or set(review) != set(rights):
        raise ValueError("Rights review must cover every catalog source exactly")
    for source, license_id in rights.items():
        entry = review[source]
        if (
            not isinstance(entry, dict)
            or entry.get("rights") != license_id
            or not all(
                isinstance(entry.get(key), str) and entry[key].strip()
                for key in ("approval", "notice")
            )
        ):
            raise ValueError(f"Missing or mismatched source review: {source}")


def required_files(media, rights, root):
    files = set(DATABASES) | {REVIEW, COMPATIBILITY} | media
    files.update(name for name in OPTIONAL if (root / name).exists())
    if any(source.startswith("codh-") for source in rights):
        files.update(ATTRIBUTION)
    return files


def source_file(data, relative, roots):
    path = PurePosixPath(relative)
    # Only explicitly configured media directories may resolve outside the source.
    for directory in roots.values():
        if path.is_relative_to(directory):
            root = (data / directory).resolve(strict=True)
            candidate = root / path.relative_to(directory)
            break
    else:
        root = data
        candidate = data / path
    candidate = candidate.resolve(strict=True)
    if not candidate.is_relative_to(root) or not candidate.is_file():
        raise ValueError(f"File escapes its runtime root: {relative}")
    return candidate


def build(data, review, output, version, revision):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}", version):
        raise ValueError("Invalid version")
    if not revision.strip():
        raise ValueError("Application revision required")
    data, review, output = map(Path, (data, review, output))
    data, output = data.resolve(strict=True), output.resolve(strict=True)
    roots = compatibility(data)
    protected = [data] + [(data / folder).resolve() for folder in roots.values()]
    if any(output.is_relative_to(root) for root in protected):
        raise ValueError("Release output overlaps source data")
    destination = output / version
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    with tempfile.TemporaryDirectory(prefix=".staging-", dir=output) as staging:
        release = Path(staging)
        for name in DATABASES:
            snapshot(source_file(data, name, {}), release / name)
        shutil.copyfile(source_file(data, COMPATIBILITY, {}), release / COMPATIBILITY)
        with closing(readonly(release / DATABASES[1], immutable=True)) as db:
            db.execute("SELECT impression_id, text FROM seal_transcriptions LIMIT 0")
            db.execute(
                "SELECT impression_id, character FROM seal_character_index LIMIT 0"
            )
        with closing(readonly(release / DATABASES[2], immutable=True)) as db:
            db.execute("SELECT source_id FROM work_sources LIMIT 0")
            db.execute("SELECT record_key FROM full_inscriptions LIMIT 0")
        media, counts, rights = references(release)
        review_data = read_json(review)
        check_review(review_data, rights)
        write_json(release / REVIEW, review_data)
        files = required_files(media, rights, data)
        for name in sorted(files - set(DATABASES) - {REVIEW, COMPATIBILITY}):
            target = release / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source_file(data, name, roots), target)
        write_json(
            release / MANIFEST,
            {
                "format": 1,
                "version": version,
                "revision": revision,
                "records": counts,
            },
        )
        # Exclusive reservation prevents concurrent builders overwriting a release.
        destination.mkdir()
        try:
            release.rename(destination / "payload")
        except OSError:
            destination.rmdir()
            raise
    return destination / "payload"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("build")
    for name in ("data", "review", "output"):
        create.add_argument("--" + name, type=Path, required=True)
    create.add_argument("--version", required=True)
    create.add_argument("--revision", required=True)
    args = parser.parse_args()
    print(build(args.data, args.review, args.output, args.version, args.revision))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
