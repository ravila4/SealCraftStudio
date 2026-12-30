"""Read-only access to local source evidence and bounded outline snapshots."""

from contextlib import contextmanager
import hashlib
import json
import os
import re
import sqlite3
import stat
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = Path(os.environ.get("SEALCRAFT_DATA_ROOT") or os.environ.get("SEALLIB_DATA_ROOT") or ROOT / "datasets/runtime").resolve()
DB = DATA_ROOT / "catalog/slice.sqlite"
WORK_DB = DATA_ROOT / "source_catalog.sqlite"
COMPATIBILITY_FILE = DATA_ROOT / "compatibility.json"
PAGE = 24
SVG = "{http://www.w3.org/2000/svg}"
TOKEN = re.compile(r"[MLQZ]|[-+]?(?:\d*\.\d+|\d+\.?\d*)")


class LibraryUnavailable(RuntimeError):
    """The historical Library cannot be queried with the current provision."""


def relative_media_path(value):
    if not isinstance(value, str) or "\0" in value:
        return False
    path = Path(value)
    return bool(path.parts) and not path.is_absolute() and ".." not in path.parts


def load_compatibility(path):
    try:
        if not stat.S_ISREG(path.stat().st_mode):
            return {}, "configuration_invalid"
        with open(
            path, encoding="utf-8",
            opener=lambda name, flags: os.open(name, flags | os.O_NONBLOCK),
        ) as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                return {}, "configuration_invalid"
            config = json.load(stream)
    except FileNotFoundError:
        return {}, "configuration_missing"
    except (OSError, ValueError, RecursionError):
        return {}, "configuration_invalid"
    if not isinstance(config, dict):
        return {}, "configuration_invalid"
    roots = config.get("assetRoots")
    if not isinstance(roots, dict) or not roots or not all(
        relative_media_path(prefix) and relative_media_path(folder)
        for prefix, folder in roots.items()
    ):
        return {}, "configuration_invalid"
    for folder in roots.values():
        try:
            mode = (path.parent / folder).stat().st_mode
        except FileNotFoundError:
            continue
        except (OSError, ValueError):
            return {}, "configuration_invalid"
        if not stat.S_ISDIR(mode):
            return {}, "configuration_invalid"
    credits = config.get("creditChinese", {})
    origins = config.get("origins", {})
    if (
        not isinstance(credits, dict)
        or not all(isinstance(value, str) for value in credits.values())
        or not isinstance(origins, dict)
        or not all(
            isinstance(origin, dict)
            and all(isinstance(origin[key], str) for key in ("database", "dataset", "url") if key in origin)
            for origin in origins.values()
        )
        or not all(isinstance(config.get(key, ""), str) for key in ("relatedEditionWork", "impressionKeyPrefix"))
    ):
        return {}, "configuration_invalid"
    return config, None


COMPATIBILITY, CONFIGURATION_ERROR = load_compatibility(COMPATIBILITY_FILE)
ASSET_ROOTS = {prefix: DATA_ROOT / folder for prefix, folder in COMPATIBILITY.get("assetRoots", {}).items()}
IMPRESSION_KEY_PREFIX = COMPATIBILITY.get("impressionKeyPrefix", "")


@contextmanager
def connect(path=DB):
    if CONFIGURATION_ERROR:
        raise LibraryUnavailable(CONFIGURATION_ERROR)
    if not path.is_file():
        raise LibraryUnavailable("data_missing")
    db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA query_only=ON")
        yield db
    finally:
        db.close()


def asset(value, suffixes):
    if not value:
        raise ValueError("Asset unavailable")
    relative = Path(value)
    if relative.is_absolute() or ".." in relative.parts or relative.suffix.lower() not in suffixes:
        raise ValueError("Asset unavailable")
    for prefix, root in ASSET_ROOTS.items():
        if relative.is_relative_to(prefix):
            directory = root.resolve()
            if not directory.is_dir():
                continue
            path = (directory / relative.relative_to(prefix)).resolve()
            if path.is_relative_to(directory) and path.is_file():
                return path
    raise ValueError("Asset unavailable")


def outline(raw):
    if len(raw) > 250000:
        raise ValueError("Unsupported SVG")
    try:
        xml = raw.decode("utf-8-sig")
        if "<!" in xml:
            raise ValueError("Unsupported SVG")
        root = ET.fromstring(xml)
    except (ET.ParseError, UnicodeDecodeError) as error:
        raise ValueError("Invalid SVG") from error
    paths = [node for node in root if node.tag == SVG + "path"]
    if (
        root.tag != SVG + "svg"
        or set(root.attrib) - {"viewBox", "id", "width", "height"}
        or len(paths) != 1
        or any(n.tag not in (SVG + "title", SVG + "path", SVG + "desc") for n in root)
    ):
        raise ValueError("Unsupported SVG")
    node = paths[0]
    if (
        set(node.attrib) - {"d", "fill", "fill-rule", "id"}
        or node.get("fill-rule") != "evenodd"
        or len(node)
    ):
        raise ValueError("Unsupported path")
    d = node.get("d", "")
    tokens = TOKEN.findall(d)
    if not d or len(d) > 120000 or "".join(tokens) != re.sub(r"\s+", "", d):
        raise ValueError("Unsupported path")
    i, points, contours = 0, [], 0
    while i < len(tokens):
        cmd = tokens[i]
        i += 1
        if cmd == "Z":
            area = sum(
                a[0] * b[1] - b[0] * a[1]
                for a, b in zip(points, points[1:] + points[:1])
            )
            if len(points) < 3 or abs(area) <= 1e-8:
                raise ValueError("Invalid contour")
            points = []
            contours += 1
            continue
        if cmd not in ("M", "L", "Q") or (cmd == "M") != (not points):
            raise ValueError("Invalid contour")
        size = 4 if cmd == "Q" else 2
        try:
            values = list(map(float, tokens[i : i + size]))
        except ValueError:
            raise ValueError("Invalid coordinates") from None
        if len(values) != size or any(abs(n) > 100000 for n in values):
            raise ValueError("Invalid coordinates")
        points.extend(zip(values[::2], values[1::2]))
        i += size
    if points or not contours:
        raise ValueError("Open contour")
    return d


FIELDS = """r.*, f.source_image_sha256, f.baseline_svg,
 COALESCE(o.svg,f.preferred_svg,f.baseline_svg) AS vector,
 COALESCE(o.method,f.method) AS render_method,
 CASE WHEN o.svg IS NOT NULL THEN 'visually_selected_render' ELSE f.quality_status END AS quality,
 s.rights, s.metadata AS source_metadata"""
JOINS = """ JOIN forms f ON f.form_id=r.form_id
 LEFT JOIN record_render o ON o.record_key=r.record_key
 JOIN sources s ON s.id=r.source_id"""


def scoped_vector(db, row, path=None):
    return not db.execute(
        """SELECT 1 FROM render_options WHERE form_id=? AND svg=?
        AND scope_record_id IS NOT NULL AND scope_record_id != ? LIMIT 1""",
        (row["form_id"], path or row["vector"], row["source_record_id"]),
    ).fetchone()


def record(db, key):
    row = db.execute(
        "SELECT " + FIELDS + " FROM records r" + JOINS + " WHERE r.record_key=?", (key,)
    ).fetchone()
    if row is None:
        raise ValueError("Unknown record")
    return row


def vector_geometry(raw):
    d = outline(raw)
    box = ET.fromstring(raw).get("viewBox", "")
    if not re.fullmatch(r"[-+\d. ]+", box) or len(box.split()) != 4:
        raise ValueError("Invalid viewBox")
    values = list(map(float, box.split()))
    if not all(abs(n) <= 100000 for n in values) or min(values[2:]) <= 0:
        raise ValueError("Invalid viewBox")
    return d, box


def svg_bytes(d, box):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{box}"><path d="{d}" fill-rule="evenodd"/></svg>'.encode()


def vector_svg(path):
    return svg_bytes(*vector_geometry(asset(path, {".svg"}).read_bytes()))


def trace_crop(raw):
    """Threshold the actual crop and trace its pixel boundaries, including holes."""
    from collections import defaultdict
    from io import BytesIO

    try:
        from PIL import Image, ImageChops, ImageOps

        with Image.open(BytesIO(raw)) as image:
            if image.width * image.height > 1_000_000:
                raise ValueError("Crop too large for bounded trace")
            rgb = image.convert("RGB")
    except (ImportError, OSError) as error:
        raise ValueError("Crop tracing unavailable") from error
    r, g, b = rgb.split()
    red = ImageChops.subtract(r, ImageChops.darker(g, b))
    # Grayscale darkness also supports black impressions and monochrome scans.
    signal = red if red.getextrema()[1] >= 40 else ImageOps.invert(rgb.convert("L"))
    hist = signal.histogram()
    total = sum(hist)
    weighted = sum(i * n for i, n in enumerate(hist))
    left = weight = 0
    best = -1
    threshold = 0
    for i, n in enumerate(hist):
        left += n
        weight += i * n
        if not left or left == total:
            continue
        score = (weight * total - weighted * left) ** 2 / (left * (total - left))
        if score > best:
            best, threshold = score, i
    if best < 0:
        raise ValueError("No distinct ink pixels")
    w, h = signal.size
    pixels = signal.tobytes()
    mask = bytes(v > threshold for v in pixels)
    if not any(mask) or all(mask):
        raise ValueError("No distinct ink pixels")
    outgoing = defaultdict(set)
    dirs = ((1, 0), (0, 1), (-1, 0), (0, -1))
    for y in range(h):
        for x in range(w):
            k = y * w + x
            if not mask[k]:
                continue
            if y == 0 or not mask[k - w]:
                outgoing[x, y].add(0)
            if x == w - 1 or not mask[k + 1]:
                outgoing[x + 1, y].add(1)
            if y == h - 1 or not mask[k + w]:
                outgoing[x + 1, y + 1].add(2)
            if x == 0 or not mask[k - 1]:
                outgoing[x, y + 1].add(3)
    loops = []
    length = 0
    while outgoing:
        start = point = next(iter(outgoing))
        direction = min(outgoing[point])
        vertices = []
        while True:
            vertices.append(point)
            outgoing[point].remove(direction)
            if not outgoing[point]:
                del outgoing[point]
            dx, dy = dirs[direction]
            point = (point[0] + dx, point[1] + dy)
            if point == start:
                break
            direction = next(
                k % 4
                for k in (direction + 1, direction, direction - 1, direction + 2)
                if k % 4 in outgoing[point]
            )
        turns = [
            p
            for i, p in enumerate(vertices)
            if (p[0] - vertices[i - 1][0], p[1] - vertices[i - 1][1])
            != (
                vertices[(i + 1) % len(vertices)][0] - p[0],
                vertices[(i + 1) % len(vertices)][1] - p[1],
            )
        ]
        loop = "M" + " L".join(f"{x} {y}" for x, y in turns) + " Z"
        length += len(loop)
        if length > 120000:
            raise ValueError("Trace exceeds contour budget")
        loops.append(loop)
    raw = svg_bytes("".join(loops), f"0 0 {w} {h}")
    vector_geometry(raw)
    return raw


def verified_crop(row):
    raw = asset(row["crop_path"], {".jpg", ".jpeg", ".png"}).read_bytes()
    if hashlib.sha256(raw).hexdigest() != row["source_image_sha256"]:
        raise ValueError("Source image changed")
    return raw


def usable_geometry(db, row):
    """Prefer the recorded vector; recover a valid baseline or a crop trace."""
    candidates = (
        [(row["vector"], row["render_method"])] if scoped_vector(db, row) else []
    )
    if row["baseline_svg"] != row["vector"] or not candidates:
        candidates.append((row["baseline_svg"], "baseline_fallback"))
    for path, method in candidates:
        if not scoped_vector(db, row, path):
            continue
        try:
            raw = asset(path, {".svg"}).read_bytes()
            d, box = vector_geometry(raw)
            return d, box, method or "recorded_vector", hashlib.sha256(raw).hexdigest()
        except (ValueError, OSError):
            pass
    raw = trace_crop(verified_crop(row))
    d, box = vector_geometry(raw)
    return d, box, "pixel_boundary_crop_trace", hashlib.sha256(raw).hexdigest()


CHAR_ROLES = (
    "single_character_candidate",
    "unresolved_character_crop",
    "segmentation_review",
)


def claims_for(db, row):
    return [
        dict(c)
        for c in db.execute(
            "SELECT reading,evidence FROM claims WHERE record_key=? ORDER BY reading,evidence",
            (row["record_key"],),
        )
    ]


def work_details(work_db, source_id, meta, database=None):
    """Return only work-level metadata, without attributing individual glyphs."""
    work = work_db.execute(
        "SELECT * FROM work_sources WHERE source_id=?", (source_id,)
    ).fetchone()
    work = dict(work) if work else {}
    link = None
    if work.get("source_url") and work.get("source_scope") in ("book", "exact"):
        link = {"url": work["source_url"], "scope": work["source_scope"],
                "relatedEdition": work.get("work_id") == COMPATIBILITY.get("relatedEditionWork")}
    credit = work.get("work_credit") or meta.get("creator_credit") or meta.get("creator") or meta.get("author")
    return {
        "title": work.get("title") or meta.get("title") or meta.get("work"),
        "titleEnglish": work.get("title_english"),
        "titleTranslationNote": work.get("title_translation_note"),
        "database": database,
        "workCredit": credit,
        "workCreditEnglish": work.get("credit_english"),
        "workCreditChinese": COMPATIBILITY.get("creditChinese", {}).get(credit, credit),
        "publicationDate": work.get("publication_date"),
        "dateNote": work.get("date_note"),
        "dateNoteChinese": work.get("date_note_zh"),
        "holder": work.get("holder") or meta.get("holding_institution") or meta.get("holding_library"),
        "holderEnglish": work.get("holder_english"),
        "originalArtist": None,
        "originalPeriod": None,
        "link": link,
    }


def source_work(source_id):
    with connect(WORK_DB) as work_db:
        info = work_details(work_db, source_id, {})
        if not info["title"]:
            raise ValueError("Unknown source work")
        return info


def source_details(row, work_db, claims, reading=None):
    """Present work-level evidence separately from the form's recorded reading."""
    meta = json.loads(row["source_metadata"])
    info = work_details(work_db, row["source_id"], meta, COMPATIBILITY.get("origins", {}).get(row["origin"], {}).get("database"))
    if reading is not None:
        matching = [c["evidence"] for c in claims if c["reading"] == reading]
        if row["role"] not in CHAR_ROLES or not matching:
            raise ValueError("No matching recorded reading")
    else:
        matching = []
    inscriptions = []
    if reading is None and row["role"] not in CHAR_ROLES:
        inscriptions = [
            dict(item)
            for item in work_db.execute(
                """SELECT original, english, uncertainty, verification_status
                FROM full_inscriptions WHERE record_key=? ORDER BY transcription_id""",
                (row["record_key"],),
            )
        ]
    return {**info, "assetKind": "whole" if row["role"] in ("whole_impression", "compound_impression") else "form" if reading else "crop",
            "characterReading": reading, "readingStatus": matching[0] if matching else None,
            "inscriptions": inscriptions, "license": row["rights"]}


def source_info(key, reading=None):
    with connect() as db, connect(WORK_DB) as work_db:
        row = record(db, key)
        return source_details(row, work_db, claims_for(db, row), reading)


def snapshot(db, row, reading=None):
    claims = claims_for(db, row)
    if reading is not None:
        if row["role"] not in CHAR_ROLES or not any(
            c["reading"] == reading for c in claims
        ):
            raise ValueError("No matching recorded reading")
        evidence = next(c["evidence"] for c in claims if c["reading"] == reading)
    else:
        if row["role"] in CHAR_ROLES and claims:
            raise ValueError("Use a character form")
        evidence = row["reading_evidence"] or "unassigned"
    verified_crop(row)
    d, box, method, digest = usable_geometry(db, row)
    meta = json.loads(row["source_metadata"])
    title = meta.get("title") or meta.get("work") or row["source_id"]
    origin = COMPATIBILITY.get("origins", {}).get(row["origin"], {})
    source = dict(
        title=title,
        creator=meta.get("creator_credit")
        or meta.get("creator")
        or meta.get("author")
        or "Unspecified",
        holder=meta.get("holding_institution")
        or meta.get("holding_library")
        or "Unspecified",
        provider=meta.get("image_provider") or "Unspecified",
        dataset=origin.get("dataset", title),
        url=origin.get("url") or meta.get("catalog_url") or "Unspecified",
        record=row["record_key"],
        sourceId=row["source_id"],
        cropSha256=row["source_image_sha256"],
        svgSha256=digest,
        license=row["rights"] or "Unspecified",
        notice=f"Recorded readings: {json.dumps(claims, ensure_ascii=False)}. Record evidence: {row['reading_evidence']}; geometry status: {row['quality']}; render: {method}.",
        formId=row["form_id"],
        sourceRecordId=row["source_record_id"],
        role=row["role"],
        readingEvidence=evidence,
        qualityStatus=row["quality"],
        renderMethod=method,
        locator=row["locator"] or row["page_id"] or "Unspecified",
        pathSha256=hashlib.sha256(d.encode()).hexdigest(),
    )
    for key, field in (
        ("artist", "artist_credit"),
        ("workDate", "work_date_statement"),
    ):
        if meta.get(field) and str(meta[field]).strip() not in ("未詳", "不詳", "None"):
            source[key] = str(meta[field])
    if reading is None:
        return dict(
            id="history:" + row["record_key"],
            path=d,
            viewBox=box,
            fillRule="evenodd",
            source=source,
        )
    return dict(
        id="history:"
        + row["record_key"]
        + ":"
        + "-".join(f"{ord(c):x}" for c in reading),
        character=reading,
        readingStatus=evidence,
        path=d,
        fillRule="evenodd",
        source=source,
    )


def select(key, reading):
    with connect() as db:
        return snapshot(db, record(db, key), reading)


def select_whole(key):
    with connect() as db:
        return snapshot(db, record(db, key))


def catalog_page(reading, offset, whole=False):
    with connect() as db, connect(WORK_DB) as work_db:
        # The corpus index includes whole-impression readings, never isolated glyphs.
        params = []
        if whole:
            roles = "(r.role NOT IN ('single_character_candidate','unresolved_character_crop','segmentation_review') OR NOT EXISTS (SELECT 1 FROM claims c WHERE c.record_key=r.record_key))"
            if reading:
                corpus_ids = []
                with connect(DATA_ROOT / "corpus/seallib.sqlite") as corpus:
                    corpus_ids = [
                        str(x[0])
                        for x in corpus.execute(
                            "SELECT impression_id FROM seal_transcriptions WHERE text=? UNION SELECT impression_id FROM seal_character_index WHERE character=?",
                            (reading, reading),
                        )
                    ]
                keys = [IMPRESSION_KEY_PREFIX + key for key in corpus_ids]
                roles += (
                    " AND (r.reading=? OR r.record_key IN ("
                    + ",".join("?" for _ in keys)
                    + "))"
                )
                params = [reading, *keys]
            sql = "SELECT " + FIELDS + " FROM records r" + JOINS + " WHERE " + roles
        elif reading:
            sql = (
                "SELECT DISTINCT "
                + FIELDS
                + " FROM claims c JOIN records r USING(record_key)"
                + JOINS
                + " WHERE c.reading=? AND r.role IN ('single_character_candidate','unresolved_character_crop','segmentation_review')"
            )
            params = [reading]
        else:
            sql = (
                "SELECT "
                + FIELDS
                + " FROM records r"
                + JOINS
                + " WHERE r.role IN ('single_character_candidate','unresolved_character_crop','segmentation_review') AND EXISTS (SELECT 1 FROM claims c WHERE c.record_key=r.record_key)"
            )
        order = (
            "CASE r.role WHEN 'whole_impression' THEN 0 WHEN 'compound_impression' THEN 1 ELSE 2 END, r.record_key"
            if whole
            else "r.record_key"
        )
        rows = db.execute(
            sql + " ORDER BY " + order + " LIMIT 96 OFFSET ?", (*params, offset)
        ).fetchall()
        result = []
        skipped = 0
        consumed = 0
        for row in rows:
            consumed += 1
            claims = claims_for(db, row)
            label = (
                None
                if whole
                else reading
                or next((c["reading"] for c in claims if len(c["reading"]) == 1), None)
            )
            try:
                if not whole and (not label or len(label) != 1):
                    raise ValueError("No single-character claim")
                form = snapshot(db, row, label)
            except (ValueError, OSError, KeyError):
                skipped += 1
                continue
            result.append(
                dict(
                    key=row["record_key"],
                    number=offset + consumed,
                    vectorHash=form["source"]["svgSha256"],
                    reading=label,
                    claims=claims,
                    role=row["role"],
                    evidence=form["source"]["readingEvidence"],
                    quality=row["quality"],
                    rights=row["rights"],
                    title=form["source"]["title"],
                    sourceInfo=source_details(row, work_db, claims, label),
                    context="",
                    creator=form["source"]["creator"],
                    locator=row["page_id"],
                    selectable=True,
                    vectorAvailable=True,
                    method=form["source"]["renderMethod"],
                )
            )
            if len(result) == PAGE:
                break
        return dict(
            items=result,
            nextOffset=offset + consumed
            if consumed == 96 or consumed < len(rows)
            else None,
            skipped=skipped,
        )


def search(reading, offset):
    return catalog_page(reading, offset)["items"]


def impressions(reading, offset):
    return catalog_page(reading, offset, True)["items"]


def media(key, kind):
    with connect() as db:
        row = record(db, key)
        if kind == "crop":
            raw = verified_crop(row)
            return raw, "image/png" if row["crop_path"].lower().endswith(
                ".png"
            ) else "image/jpeg"
        if kind == "baseline":
            return vector_svg(row["baseline_svg"]), "image/svg+xml"
        d, box, _, _ = usable_geometry(db, row)
        return svg_bytes(d, box), "image/svg+xml"
