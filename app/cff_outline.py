"""Bounded, local CFF outline extraction using an existing fontTools interpreter."""

import hashlib
import io
import json
import math
import os
from pathlib import Path
import subprocess
import sys

MAX_FONT = 30 * 1024 * 1024
MAX_SCALARS = 128


def extract(raw, scalars):
    if (
        not raw
        or len(raw) > MAX_FONT
        or not 1 <= len(scalars) <= MAX_SCALARS
        or any(
            not isinstance(cp, int) or not 0 <= cp <= 0x10FFFF or 0xD800 <= cp <= 0xDFFF
            for cp in scalars
        )
    ):
        raise ValueError("Invalid font request")
    interpreter = os.environ.get("SEALCRAFT_FONTTOOLS_PYTHON") or os.environ.get("SEALLIB_FONTTOOLS_PYTHON") or sys.executable
    try:
        result = subprocess.run(
            [
                interpreter,
                "-B",
                str(Path(__file__).resolve()),
                ",".join(map(str, scalars)),
            ],
            input=raw,
            capture_output=True,
            timeout=25,
            check=True,
        )
        reply = json.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        raise ValueError("CFF extractor unavailable or font unsupported") from None
    if reply.get("file", {}).get("sha256") != hashlib.sha256(raw).hexdigest():
        raise ValueError("CFF font identity mismatch")
    return reply


def read_font(raw, scalars):
    from fontTools.ttLib import TTFont
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.pens.recordingPen import DecomposingRecordingPen

    font = TTFont(io.BytesIO(raw), lazy=True)
    if "CFF " not in font and "CFF2" not in font or "fvar" in font:
        raise ValueError("Expected a static CFF OpenType font")
    cmap = font.getBestCmap()
    glyphs = font.getGlyphSet()
    names = font["name"]
    fields = {
        "family": 1,
        "subfamily": 2,
        "fullName": 4,
        "version": 5,
        "manufacturer": 8,
        "copyright": 0,
        "licenseDescription": 13,
        "licenseUrl": 14,
    }
    metadata = {key: names.getDebugName(number) for key, number in fields.items()}
    metadata.update(rightsCleared=False, historicalAttestation=False)
    result = {
        "file": {"sha256": hashlib.sha256(raw).hexdigest(), "size": len(raw)},
        "metadata": metadata,
        "hasCmapFormat4": any(t.format == 4 for t in font["cmap"].tables),
        "hasCmapFormat12": any(t.format == 12 for t in font["cmap"].tables),
        "outlines": {},
    }
    for cp in set(scalars):
        name = cmap.get(cp)
        if not name:
            continue
        bounds = BoundsPen(glyphs)
        glyphs[name].draw(bounds)
        if not bounds.bounds:
            continue
        left, bottom, right, top = bounds.bounds
        if (
            not all(
                math.isfinite(n) and abs(n) <= 100000
                for n in (left, bottom, right, top)
            )
            or right <= left
            or top <= bottom
        ):
            continue
        pen = DecomposingRecordingPen(glyphs)
        glyphs[name].draw(pen)
        if len(pen.value) > 20000:
            continue

        def path(cx, cy):
            parts = []
            for command, points in pen.value:
                if command in ("moveTo", "lineTo", "curveTo", "qCurveTo"):
                    letter = {
                        "moveTo": "M",
                        "lineTo": "L",
                        "curveTo": "C",
                        "qCurveTo": "Q",
                    }[command]
                    expected = {"M": 1, "L": 1, "C": 3, "Q": 2}[letter]
                    if len(points) != expected or any(
                        not math.isfinite(n) or abs(n) > 100000
                        for p in points
                        for n in p
                    ):
                        raise ValueError("Unsupported CFF contour")
                    parts.append(
                        letter
                        + " ".join(f"{x - cx:.6f} {cy - y:.6f}" for x, y in points)
                    )
                elif command == "closePath":
                    parts.append("Z")
                else:
                    raise ValueError("Open or unsupported CFF contour")
            return "".join(parts)

        try:
            raw_path = path(0, 0)
            centered = path((left + right) / 2, (bottom + top) / 2)
        except ValueError:
            continue
        if len(raw_path) > 120000 or len(centered) > 120000:
            continue
        advance, lsb = font["hmtx"].metrics[name]
        result["outlines"][str(cp)] = {
            "ok": True,
            "codePoint": cp,
            "glyphId": font.getGlyphID(name),
            "unicodeHex": f"U+{cp:04X}",
            "unitsPerEm": font["head"].unitsPerEm,
            "ascender": font["hhea"].ascent,
            "descender": font["hhea"].descent,
            "advanceWidth": advance,
            "leftSideBearing": lsb,
            "svg": {
                "fillRule": "nonzero",
                "rawPathD": raw_path,
                "rawViewBox": [left, -top, right - left, top - bottom],
                "centeredPathD": centered,
                "localWidth": right - left,
                "localHeight": top - bottom,
            },
            "provenance": dict(metadata, originKind="local_cff_outline"),
        }
    font.close()
    return result


if __name__ == "__main__":
    print(
        json.dumps(
            read_font(
                sys.stdin.buffer.read(MAX_FONT + 1),
                [int(x) for x in sys.argv[1].split(",")],
            )
        )
    )
