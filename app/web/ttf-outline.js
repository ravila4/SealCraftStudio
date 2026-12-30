/* SealCraft reusable offline browser-side TrueType outline extractor.
 *
 * Zero dependencies. Dual-mode: browser global (`window.SealCraftTtfOutline`) and
 * Node/CommonJS (`module.exports`). Operates strictly on caller-provided bytes
 * (`ArrayBuffer` or `Uint8Array`); performs no network, storage, or DOM writes.
 *
 * Scope:
 * - Supports TrueType (`glyf` + `loca`) outlines with `cmap` format 4 (BMP) and
 *   format 12 (UCS-4 / supplementary planes), including simple contours, holes,
 *   and recursive compound glyphs with XY translation, scale, XY scale, 2x2
 *   affine transforms, and point-matching attachment.
 * - Explicitly rejects OpenType CFF/CFF2 (`OTTO`), WOFF/WOFF2 containers,
 *   bitmap-only fonts, variation selectors, combining/ZWJ/multi-scalar clusters,
 *   and GSUB/GPOS shaping rather than silently substituting or inventing glyphs.
 * - Does not establish font redistribution, bundling, or outline-export rights,
 *   nor validate calligraphic or historical authenticity.
 */
(function (root, factory) {
  const api = factory();
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.SealCraftTtfOutline = api;
})(globalThis, function () {
  "use strict";

  const LIMITS = Object.freeze({
    MAX_NUM_TABLES: 256,
    MAX_CONTOURS: 2048,
    MAX_POINTS_PER_GLYPH: 20000,
    MAX_COMPOUND_DEPTH: 16,
    MAX_COMPOUND_COMPONENTS: 64,
    MAX_TTC_FACES: 128,
  });

  // Simple glyph point flags (OpenType glyf spec)
  const ON_CURVE = 0x01;
  const X_SHORT = 0x02;
  const Y_SHORT = 0x04;
  const REPEAT_FLAG = 0x08;
  const X_IS_SAME_OR_POS = 0x10;
  const Y_IS_SAME_OR_POS = 0x20;

  // Compound glyph component flags (OpenType glyf spec)
  const ARG_1_AND_2_ARE_WORDS = 0x0001;
  const ARGS_ARE_XY_VALUES = 0x0002;
  const WE_HAVE_A_SCALE = 0x0008;
  const MORE_COMPONENTS = 0x0020;
  const WE_HAVE_AN_X_AND_Y_SCALE = 0x0040;
  const WE_HAVE_A_TWO_BY_TWO = 0x0080;
  const SCALED_COMPONENT_OFFSET = 0x0800;

  function fail(code, message, extra) {
    return Object.assign({ ok: false, code, message }, extra || {});
  }

  function toUint8Array(bytes) {
    if (bytes instanceof Uint8Array) return bytes;
    if (bytes instanceof ArrayBuffer) return new Uint8Array(bytes);
    if (ArrayBuffer.isView(bytes)) {
      return new Uint8Array(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    }
    return null;
  }

  function tagStr(u8, off) {
    return String.fromCharCode(u8[off], u8[off + 1], u8[off + 2], u8[off + 3]);
  }

  function f2dot14(view, off) {
    return view.getInt16(off, false) / 16384.0;
  }

  function fmtNum(v) {
    const r = Math.round(v * 100) / 100;
    return Object.is(r, -0) ? "0" : String(r);
  }

  function isVariationSelector(cp) {
    return (cp >= 0xfe00 && cp <= 0xfe0f) || (cp >= 0xe0100 && cp <= 0xe01ef);
  }

  function isJoinerOrCombining(cp) {
    return (
      cp === 0x200c ||
      cp === 0x200d ||
      (cp >= 0x0300 && cp <= 0x036f) ||
      (cp >= 0x1ab0 && cp <= 0x1aff) ||
      (cp >= 0x1dc0 && cp <= 0x1dff) ||
      (cp >= 0x20d0 && cp <= 0x20ff) ||
      (cp >= 0xfe20 && cp <= 0xfe2f)
    );
  }

  function decodeUtf16BE(u8, off, len) {
    let out = "";
    const end = Math.min(u8.length, off + len);
    for (let i = off; i + 1 < end; i += 2) {
      out += String.fromCharCode((u8[i] << 8) | u8[i + 1]);
    }
    return out;
  }

  function decodeLatin1(u8, off, len) {
    let out = "";
    const end = Math.min(u8.length, off + len);
    for (let i = off; i < end; i++) out += String.fromCharCode(u8[i]);
    return out;
  }

  function parseNameTable(u8, view, table) {
    if (!table || table.length < 6) return {};
    const tOff = table.offset;
    const tEnd = tOff + table.length;
    const count = view.getUint16(tOff + 2, false);
    const strOffset = view.getUint16(tOff + 4, false);
    const wanted = new Set([0, 1, 2, 4, 5, 6, 8, 13, 14]);
    const best = {};
    let recPos = tOff + 6;
    for (let i = 0; i < count; i++) {
      if (recPos + 12 > tEnd) break;
      const plat = view.getUint16(recPos, false);
      const enc = view.getUint16(recPos + 2, false);
      const lang = view.getUint16(recPos + 4, false);
      const nid = view.getUint16(recPos + 6, false);
      const length = view.getUint16(recPos + 8, false);
      const offset = view.getUint16(recPos + 10, false);
      recPos += 12;
      if (!wanted.has(nid)) continue;
      const sStart = tOff + strOffset + offset;
      if (sStart < tOff || sStart + length > tEnd) continue;
      let txt = null;
      if (plat === 3 || plat === 0) txt = decodeUtf16BE(u8, sStart, length).trim();
      else if (plat === 1 && enc === 0) txt = decodeLatin1(u8, sStart, length).trim();
      if (txt === null) continue;
      const prio = plat === 3 && lang === 0x0409 ? 0 : plat === 1 && lang === 0 ? 1 : 2;
      if (!best[nid] || prio < best[nid].prio) best[nid] = { prio, txt };
    }
    return {
      copyright: best[0] ? best[0].txt : null,
      family: best[1] ? best[1].txt : null,
      subfamily: best[2] ? best[2].txt : null,
      fullName: best[4] ? best[4].txt : null,
      version: best[5] ? best[5].txt : null,
      postScriptName: best[6] ? best[6].txt : null,
      manufacturer: best[8] ? best[8].txt : null,
      licenseDescription: best[13] ? best[13].txt : null,
      licenseUrl: best[14] ? best[14].txt : null,
    };
  }

  function parseCmapSubtables(view, table) {
    const tOff = table.offset;
    const tEnd = tOff + table.length;
    if (table.length < 4) return fail("MALFORMED_CMAP", "cmap table too short.");
    const numSub = view.getUint16(tOff + 2, false);
    if (4 + numSub * 8 > table.length) return fail("MALFORMED_CMAP", "cmap encoding records exceed table bounds.");

    let fmt12 = null;
    let fmt4 = null;
    for (let i = 0; i < numSub; i++) {
      const recOff = tOff + 4 + i * 8;
      const plat = view.getUint16(recOff, false);
      const enc = view.getUint16(recOff + 2, false);
      const rel = view.getUint32(recOff + 4, false);
      if (plat !== 0 && plat !== 3) continue;
      const sOff = tOff + rel;
      if (sOff + 4 > tEnd) continue;
      const fmt = view.getUint16(sOff, false);
      if (fmt === 12) {
        if (sOff + 16 > tEnd) continue;
        const len = view.getUint32(sOff + 4, false);
        const nGroups = view.getUint32(sOff + 12, false);
        if (sOff + len > tEnd || 16 + nGroups * 12 > len) {
          return fail("MALFORMED_CMAP", "cmap format 12 subtable exceeds table bounds.");
        }
        // Prefer Windows UCS-4 (3,10) or Unicode full (0,4)
        const prio = plat === 3 && enc === 10 ? 0 : plat === 0 && enc === 4 ? 1 : 2;
        if (!fmt12 || prio < fmt12.prio) {
          fmt12 = { prio, offset: sOff, nGroups };
        }
      } else if (fmt === 4) {
        if (sOff + 16 > tEnd) continue;
        const len = view.getUint16(sOff + 2, false);
        if (sOff + len > tEnd || len < 16) {
          return fail("MALFORMED_CMAP", "cmap format 4 subtable exceeds table bounds.");
        }
        const segCountX2 = view.getUint16(sOff + 6, false);
        if (segCountX2 === 0 || (segCountX2 & 1) !== 0) {
          return fail("MALFORMED_CMAP", "Invalid cmap format 4 segCountX2.");
        }
        const segCount = segCountX2 >> 1;
        const endCodesOff = sOff + 14;
        const startCodesOff = endCodesOff + segCountX2 + 2;
        const idDeltaOff = startCodesOff + segCountX2;
        const idRangeOff = idDeltaOff + segCountX2;
        if (idRangeOff + segCountX2 > sOff + len) {
          return fail("MALFORMED_CMAP", "cmap format 4 arrays exceed subtable bounds.");
        }
        const prio = plat === 3 && enc === 1 ? 0 : plat === 0 && enc === 3 ? 1 : 2;
        if (!fmt4 || prio < fmt4.prio) {
          fmt4 = {
            prio,
            offset: sOff,
            end: sOff + len,
            segCount,
            endCodesOff,
            startCodesOff,
            idDeltaOff,
            idRangeOff,
          };
        }
      }
    }

    if (!fmt12 && !fmt4) {
      return fail("UNSUPPORTED_CMAP", "No supported Unicode cmap subtable (format 4 or format 12) found.");
    }
    return { ok: true, fmt12, fmt4 };
  }

  function lookupGlyphId(font, cp) {
    const view = font._view;
    if (font._cmap.fmt12) {
      const { offset, nGroups } = font._cmap.fmt12;
      let lo = 0;
      let hi = nGroups - 1;
      while (lo <= hi) {
        const mid = (lo + hi) >>> 1;
        const gOff = offset + 16 + mid * 12;
        const start = view.getUint32(gOff, false);
        const end = view.getUint32(gOff + 4, false);
        if (cp < start) hi = mid - 1;
        else if (cp > end) lo = mid + 1;
        else {
          const startGid = view.getUint32(gOff + 8, false);
          return startGid + (cp - start);
        }
      }
    }
    if (font._cmap.fmt4 && cp <= 0xffff) {
      const c = font._cmap.fmt4;
      let lo = 0;
      let hi = c.segCount - 1;
      while (lo <= hi) {
        const mid = (lo + hi) >>> 1;
        const endCode = view.getUint16(c.endCodesOff + mid * 2, false);
        const startCode = view.getUint16(c.startCodesOff + mid * 2, false);
        if (cp < startCode) hi = mid - 1;
        else if (cp > endCode) lo = mid + 1;
        else {
          const idDelta = view.getInt16(c.idDeltaOff + mid * 2, false);
          const rangeOffsetPos = c.idRangeOff + mid * 2;
          const idRangeOffset = view.getUint16(rangeOffsetPos, false);
          if (idRangeOffset === 0) {
            return (cp + idDelta) & 0xffff;
          }
          const gidPos = rangeOffsetPos + idRangeOffset + (cp - startCode) * 2;
          if (gidPos + 2 > c.end) return 0;
          const rawGid = view.getUint16(gidPos, false);
          if (rawGid === 0) return 0;
          return (rawGid + idDelta) & 0xffff;
        }
      }
    }
    return 0;
  }

  function parseFont(bytes, options) {
    const opts = options || {};
    const u8 = toUint8Array(bytes);
    if (!u8 || u8.byteLength < 12) {
      return fail("MALFORMED_FONT", "Input is not a valid binary buffer or is shorter than 12 bytes.");
    }
    const view = new DataView(u8.buffer, u8.byteOffset, u8.byteLength);
    const magic = tagStr(u8, 0);

    if (magic === "wOFF" || magic === "wOF2") {
      return fail(
        "UNSUPPORTED_WOFF_CONTAINER",
        "WOFF/WOFF2 webfont containers are not supported; supply uncompressed TrueType (.ttf/.ttc) bytes."
      );
    }

    let sfntOffset = 0;
    let faceCount = 1;
    let faceIndex = 0;
    if (magic === "ttcf") {
      if (u8.byteLength < 16) return fail("MALFORMED_FONT", "Truncated TTC header.");
      faceCount = view.getUint32(8, false);
      if (faceCount === 0 || faceCount > LIMITS.MAX_TTC_FACES || 12 + faceCount * 4 > u8.byteLength) {
        return fail("MALFORMED_FONT", "Invalid TTC face count or truncated offset table.");
      }
      faceIndex = opts.faceIndex !== undefined ? Number(opts.faceIndex) : 0;
      if (!Number.isInteger(faceIndex) || faceIndex < 0 || faceIndex >= faceCount) {
        return fail("INVALID_FACE_INDEX", "Requested TTC faceIndex is out of range.", { faceCount });
      }
      sfntOffset = view.getUint32(12 + faceIndex * 4, false);
      if (sfntOffset + 12 > u8.byteLength) {
        return fail("MALFORMED_FONT", "TTC face offset exceeds buffer bounds.");
      }
    }

    const sfntTag = tagStr(u8, sfntOffset);
    const sfntVer = view.getUint32(sfntOffset, false);
    if (sfntTag === "OTTO") {
      return fail(
        "UNSUPPORTED_CFF_OUTLINES",
        "OpenType CFF/CFF2 (OTTO) outlines are not supported by this TrueType glyf extractor."
      );
    }
    if (sfntVer !== 0x00010000 && sfntTag !== "true") {
      return fail("MALFORMED_FONT", "Unrecognized SFNT header signature.");
    }

    const numTables = view.getUint16(sfntOffset + 4, false);
    if (numTables === 0 || numTables > LIMITS.MAX_NUM_TABLES || sfntOffset + 12 + numTables * 16 > u8.byteLength) {
      return fail("MALFORMED_FONT", "Invalid SFNT table directory count or truncated directory.");
    }

    const tables = {};
    let dirPos = sfntOffset + 12;
    for (let i = 0; i < numTables; i++) {
      const tag = tagStr(u8, dirPos);
      const offset = view.getUint32(dirPos + 8, false);
      const length = view.getUint32(dirPos + 12, false);
      dirPos += 16;
      if (offset > u8.byteLength || length > u8.byteLength - offset) {
        return fail("MALFORMED_FONT", "SFNT table '" + tag + "' exceeds buffer bounds.");
      }
      tables[tag] = { offset, length };
    }

    if (tables["CFF "] || tables["CFF2"]) {
      return fail("UNSUPPORTED_CFF_OUTLINES", "Font contains CFF/CFF2 outlines rather than TrueType glyf outlines.");
    }

    for (const req of ["head", "maxp", "hhea", "hmtx", "loca", "glyf", "cmap"]) {
      if (!tables[req]) {
        return fail(
          "MISSING_REQUIRED_TABLE",
          "Missing required TrueType table '" + req + "' (bitmap-only or non-TrueType font)."
        );
      }
    }

    // Parse head
    if (tables.head.length < 54) return fail("MALFORMED_FONT", "Truncated head table.");
    const unitsPerEm = view.getUint16(tables.head.offset + 18, false);
    const indexToLocFormat = view.getInt16(tables.head.offset + 50, false);
    if (unitsPerEm === 0 || (indexToLocFormat !== 0 && indexToLocFormat !== 1)) {
      return fail("MALFORMED_FONT", "Invalid unitsPerEm or indexToLocFormat in head table.");
    }

    // Parse maxp
    if (tables.maxp.length < 6) return fail("MALFORMED_FONT", "Truncated maxp table.");
    const numGlyphs = view.getUint16(tables.maxp.offset + 4, false);
    if (numGlyphs === 0) return fail("MALFORMED_FONT", "Font reports 0 glyphs in maxp.");

    // Verify loca size
    const expectedLocaBytes = (numGlyphs + 1) * (indexToLocFormat === 1 ? 4 : 2);
    if (tables.loca.length < expectedLocaBytes) {
      return fail("MALFORMED_FONT", "loca table shorter than required for numGlyphs.");
    }

    // Parse hhea & hmtx bounds
    if (tables.hhea.length < 36) return fail("MALFORMED_FONT", "Truncated hhea table.");
    const ascender = view.getInt16(tables.hhea.offset + 4, false);
    const descender = view.getInt16(tables.hhea.offset + 6, false);
    const lineGap = view.getInt16(tables.hhea.offset + 8, false);
    const numberOfHMetrics = view.getUint16(tables.hhea.offset + 34, false);
    if (numberOfHMetrics === 0 || numberOfHMetrics > numGlyphs) {
      return fail("MALFORMED_FONT", "Invalid numberOfHMetrics in hhea.");
    }
    const minHmtxBytes = numberOfHMetrics * 4 + (numGlyphs - numberOfHMetrics) * 2;
    if (tables.hmtx.length < minHmtxBytes) {
      return fail("MALFORMED_FONT", "hmtx table shorter than required for numGlyphs.");
    }

    // Parse cmap
    const cmapRes = parseCmapSubtables(view, tables.cmap);
    if (!cmapRes.ok) return cmapRes;

    // Parse name metadata (best-effort; never invents legal clearance)
    const names = parseNameTable(u8, view, tables.name);

    const font = {
      _u8: u8,
      _view: view,
      _tables: tables,
      _indexToLocFormat: indexToLocFormat,
      _numberOfHMetrics: numberOfHMetrics,
      _cmap: cmapRes,
      faceCount,
      faceIndex,
      numGlyphs,
      unitsPerEm,
      ascender,
      descender,
      lineGap,
      hasCmapFormat4: Boolean(cmapRes.fmt4),
      hasCmapFormat12: Boolean(cmapRes.fmt12),
      metadata: Object.freeze({
        family: names.family,
        subfamily: names.subfamily,
        fullName: names.fullName,
        version: names.version,
        manufacturer: names.manufacturer,
        copyright: names.copyright,
        licenseDescription: names.licenseDescription,
        licenseUrl: names.licenseUrl,
        rightsCleared: false,
        historicalAttestation: false,
      }),
    };

    return { ok: true, font };
  }

  function getGlyphMetrics(font, gid) {
    const view = font._view;
    const hmtxOff = font._tables.hmtx.offset;
    const nH = font._numberOfHMetrics;
    if (gid < nH) {
      return {
        advanceWidth: view.getUint16(hmtxOff + gid * 4, false),
        leftSideBearing: view.getInt16(hmtxOff + gid * 4 + 2, false),
      };
    }
    const advanceWidth = view.getUint16(hmtxOff + (nH - 1) * 4, false);
    const lsbOff = hmtxOff + nH * 4 + (gid - nH) * 2;
    const leftSideBearing = view.getInt16(lsbOff, false);
    return { advanceWidth, leftSideBearing };
  }

  function getGlyphByteRange(font, gid) {
    const view = font._view;
    const locaOff = font._tables.loca.offset;
    let start, end;
    if (font._indexToLocFormat === 1) {
      start = view.getUint32(locaOff + gid * 4, false);
      end = view.getUint32(locaOff + (gid + 1) * 4, false);
    } else {
      start = view.getUint16(locaOff + gid * 2, false) * 2;
      end = view.getUint16(locaOff + (gid + 1) * 2, false) * 2;
    }
    if (end < start || end > font._tables.glyf.length) {
      return fail("MALFORMED_GLYPH", "Glyph byte range in loca is inverted or exceeds glyf table bounds.", { gid });
    }
    return { ok: true, start: font._tables.glyf.offset + start, end: font._tables.glyf.offset + end };
  }

  function decodeSimpleGlyph(font, gStart, gEnd, numberOfContours) {
    if (numberOfContours > LIMITS.MAX_CONTOURS) {
      return fail("MALFORMED_GLYPH", "Simple glyph contour count exceeds safety limit.");
    }
    const view = font._view;
    const u8 = font._u8;
    let pos = gStart + 10;
    if (pos + numberOfContours * 2 + 2 > gEnd) {
      return fail("MALFORMED_GLYPH", "Simple glyph endPtsOfContours exceeds glyph bounds.");
    }

    const endPts = new Array(numberOfContours);
    let prevEnd = -1;
    for (let i = 0; i < numberOfContours; i++) {
      const ep = view.getUint16(pos, false);
      pos += 2;
      if (ep < prevEnd || ep >= LIMITS.MAX_POINTS_PER_GLYPH) {
        return fail("MALFORMED_GLYPH", "Invalid or out-of-bounds endPtsOfContours.");
      }
      endPts[i] = ep;
      prevEnd = ep;
    }
    const numPoints = prevEnd + 1;
    if (numPoints <= 0) return { ok: true, contours: [], flatPoints: [] };

    const instructionLen = view.getUint16(pos, false);
    pos += 2 + instructionLen;
    if (pos > gEnd) return fail("MALFORMED_GLYPH", "Simple glyph instructions exceed glyph bounds.");

    const flags = new Uint8Array(numPoints);
    let fi = 0;
    while (fi < numPoints) {
      if (pos >= gEnd) return fail("MALFORMED_GLYPH", "Truncated simple glyph flags.");
      const f = u8[pos++];
      flags[fi++] = f;
      if (f & REPEAT_FLAG) {
        if (pos >= gEnd) return fail("MALFORMED_GLYPH", "Truncated repeat flag count.");
        const rep = u8[pos++];
        if (fi + rep > numPoints) return fail("MALFORMED_GLYPH", "Repeat flag count exceeds point count.");
        for (let r = 0; r < rep; r++) flags[fi++] = f;
      }
    }

    const xs = new Array(numPoints);
    let curX = 0;
    for (let i = 0; i < numPoints; i++) {
      const f = flags[i];
      if (f & X_SHORT) {
        if (pos >= gEnd) return fail("MALFORMED_GLYPH", "Truncated X short coordinate.");
        const dx = u8[pos++];
        curX += f & X_IS_SAME_OR_POS ? dx : -dx;
      } else if (!(f & X_IS_SAME_OR_POS)) {
        if (pos + 2 > gEnd) return fail("MALFORMED_GLYPH", "Truncated X delta coordinate.");
        curX += view.getInt16(pos, false);
        pos += 2;
      }
      xs[i] = curX;
    }

    const ys = new Array(numPoints);
    let curY = 0;
    for (let i = 0; i < numPoints; i++) {
      const f = flags[i];
      if (f & Y_SHORT) {
        if (pos >= gEnd) return fail("MALFORMED_GLYPH", "Truncated Y short coordinate.");
        const dy = u8[pos++];
        curY += f & Y_IS_SAME_OR_POS ? dy : -dy;
      } else if (!(f & Y_IS_SAME_OR_POS)) {
        if (pos + 2 > gEnd) return fail("MALFORMED_GLYPH", "Truncated Y delta coordinate.");
        curY += view.getInt16(pos, false);
        pos += 2;
      }
      ys[i] = curY;
    }

    const flatPoints = new Array(numPoints);
    const contours = [];
    let cStart = 0;
    for (let c = 0; c < numberOfContours; c++) {
      const cEnd = endPts[c];
      const pts = [];
      for (let i = cStart; i <= cEnd; i++) {
        const pt = { x: xs[i], y: ys[i], onCurve: Boolean(flags[i] & ON_CURVE) };
        pts.push(pt);
        flatPoints[i] = pt;
      }
      if (pts.length > 0) contours.push(pts);
      cStart = cEnd + 1;
    }
    return { ok: true, contours, flatPoints };
  }

  function decodeGlyphContours(font, gid, depth, visited) {
    if (gid < 0 || gid >= font.numGlyphs) {
      return fail("MALFORMED_GLYPH", "Glyph ID out of bounds.", { gid });
    }
    if (depth > LIMITS.MAX_COMPOUND_DEPTH) {
      return fail("COMPOUND_DEPTH_EXCEEDED", "Compound glyph recursion depth limit exceeded.", { gid });
    }
    if (visited.has(gid)) {
      return fail("MALFORMED_GLYPH", "Cyclic compound glyph reference detected.", { gid });
    }

    const rng = getGlyphByteRange(font, gid);
    if (!rng.ok) return rng;
    if (rng.start === rng.end) {
      return { ok: true, contours: [], flatPoints: [], isCompound: false, componentCount: 0 };
    }
    if (rng.end - rng.start < 10) {
      return fail("MALFORMED_GLYPH", "Glyph record shorter than 10-byte header.", { gid });
    }

    const view = font._view;
    const numberOfContours = view.getInt16(rng.start, false);

    if (numberOfContours >= 0) {
      const simple = decodeSimpleGlyph(font, rng.start, rng.end, numberOfContours);
      if (!simple.ok) return simple;
      return {
        ok: true,
        contours: simple.contours,
        flatPoints: simple.flatPoints,
        isCompound: false,
        componentCount: 0,
      };
    }

    // Compound glyph (numberOfContours < 0)
    visited.add(gid);
    let pos = rng.start + 10;
    const allContours = [];
    const allFlatPoints = [];
    let componentCount = 0;
    let more = true;

    while (more) {
      if (componentCount >= LIMITS.MAX_COMPOUND_COMPONENTS) {
        visited.delete(gid);
        return fail("MALFORMED_GLYPH", "Compound glyph component count exceeds safety limit.", { gid });
      }
      if (pos + 4 > rng.end) {
        visited.delete(gid);
        return fail("MALFORMED_GLYPH", "Truncated compound glyph component header.", { gid });
      }
      const flags = view.getUint16(pos, false);
      const compGid = view.getUint16(pos + 2, false);
      pos += 4;
      componentCount++;

      let arg1, arg2;
      if (flags & ARG_1_AND_2_ARE_WORDS) {
        if (pos + 4 > rng.end) {
          visited.delete(gid);
          return fail("MALFORMED_GLYPH", "Truncated compound glyph 16-bit arguments.", { gid });
        }
        if (flags & ARGS_ARE_XY_VALUES) {
          arg1 = view.getInt16(pos, false);
          arg2 = view.getInt16(pos + 2, false);
        } else {
          arg1 = view.getUint16(pos, false);
          arg2 = view.getUint16(pos + 2, false);
        }
        pos += 4;
      } else {
        if (pos + 2 > rng.end) {
          visited.delete(gid);
          return fail("MALFORMED_GLYPH", "Truncated compound glyph 8-bit arguments.", { gid });
        }
        if (flags & ARGS_ARE_XY_VALUES) {
          arg1 = view.getInt8(pos);
          arg2 = view.getInt8(pos + 1);
        } else {
          arg1 = view.getUint8(pos);
          arg2 = view.getUint8(pos + 1);
        }
        pos += 2;
      }

      // OpenType 2x2 matrix: x' = a*x + c*y + dx, y' = b*x + d*y + dy
      let a = 1.0,
        b = 0.0,
        c = 0.0,
        d = 1.0;
      if (flags & WE_HAVE_A_SCALE) {
        if (pos + 2 > rng.end) {
          visited.delete(gid);
          return fail("MALFORMED_GLYPH", "Truncated compound scale.", { gid });
        }
        a = d = f2dot14(view, pos);
        pos += 2;
      } else if (flags & WE_HAVE_AN_X_AND_Y_SCALE) {
        if (pos + 4 > rng.end) {
          visited.delete(gid);
          return fail("MALFORMED_GLYPH", "Truncated compound XY scale.", { gid });
        }
        a = f2dot14(view, pos);
        d = f2dot14(view, pos + 2);
        pos += 4;
      } else if (flags & WE_HAVE_A_TWO_BY_TWO) {
        if (pos + 8 > rng.end) {
          visited.delete(gid);
          return fail("MALFORMED_GLYPH", "Truncated compound 2x2 matrix.", { gid });
        }
        a = f2dot14(view, pos);
        b = f2dot14(view, pos + 2);
        c = f2dot14(view, pos + 4);
        d = f2dot14(view, pos + 6);
        pos += 8;
      }

      const child = decodeGlyphContours(font, compGid, depth + 1, visited);
      if (!child.ok) {
        visited.delete(gid);
        return child;
      }

      // Apply linear transform first (before XY offset or point matching)
      const xformFlat = child.flatPoints.map((pt) => ({
        x: a * pt.x + c * pt.y,
        y: b * pt.x + d * pt.y,
        onCurve: pt.onCurve,
      }));

      let dx = 0.0;
      let dy = 0.0;
      if (flags & ARGS_ARE_XY_VALUES) {
        if (flags & SCALED_COMPONENT_OFFSET) {
          dx = a * arg1 + c * arg2;
          dy = b * arg1 + d * arg2;
        } else {
          dx = arg1;
          dy = arg2;
        }
      } else {
        // Point-matching attachment: align child point arg2 onto parent point arg1
        if (arg1 >= allFlatPoints.length || arg2 >= xformFlat.length) {
          visited.delete(gid);
          return fail("MALFORMED_GLYPH", "Compound glyph point-matching index out of bounds.", { gid, compGid });
        }
        dx = allFlatPoints[arg1].x - xformFlat[arg2].x;
        dy = allFlatPoints[arg1].y - xformFlat[arg2].y;
      }

      const flipWinding = a * d - b * c < 0;
      let fIdx = 0;
      for (const contour of child.contours) {
        const outPts = new Array(contour.length);
        for (let k = 0; k < contour.length; k++) {
          const tp = xformFlat[fIdx++];
          const shifted = { x: tp.x + dx, y: tp.y + dy, onCurve: tp.onCurve };
          outPts[k] = shifted;
          allFlatPoints.push(shifted);
        }
        if (flipWinding) outPts.reverse();
        allContours.push(outPts);
      }

      if (allContours.length > LIMITS.MAX_CONTOURS || allFlatPoints.length > LIMITS.MAX_POINTS_PER_GLYPH) {
        visited.delete(gid);
        return fail("MALFORMED_GLYPH", "Expanded compound glyph exceeds contour/point safety limits.", { gid });
      }

      more = Boolean(flags & MORE_COMPONENTS);
    }

    visited.delete(gid);
    return {
      ok: true,
      contours: allContours,
      flatPoints: allFlatPoints,
      isCompound: true,
      componentCount,
    };
  }

  function contoursToSvgPath(contours, mapX, mapY) {
    const parts = [];
    let commandCount = 0;

    for (const pts of contours) {
      const n = pts.length;
      if (n === 0) continue;

      // Determine starting on-curve point & ordered traversal of remaining points
      let startX, startY, startIdx, count;
      if (pts[0].onCurve) {
        startX = pts[0].x;
        startY = pts[0].y;
        startIdx = 1;
        count = n - 1;
      } else if (pts[n - 1].onCurve) {
        startX = pts[n - 1].x;
        startY = pts[n - 1].y;
        startIdx = 0;
        count = n - 1;
      } else {
        startX = 0.5 * (pts[n - 1].x + pts[0].x);
        startY = 0.5 * (pts[n - 1].y + pts[0].y);
        startIdx = 0;
        count = n;
      }

      parts.push("M" + fmtNum(mapX(startX)) + " " + fmtNum(mapY(startY)));
      commandCount++;

      let i = 0;
      while (i < count) {
        const cur = pts[(startIdx + i) % n];
        if (cur.onCurve) {
          parts.push("L" + fmtNum(mapX(cur.x)) + " " + fmtNum(mapY(cur.y)));
          commandCount++;
          i++;
        } else {
          // Off-curve quadratic control point
          if (i + 1 < count) {
            const nxt = pts[(startIdx + i + 1) % n];
            if (nxt.onCurve) {
              parts.push(
                "Q" +
                  fmtNum(mapX(cur.x)) +
                  " " +
                  fmtNum(mapY(cur.y)) +
                  " " +
                  fmtNum(mapX(nxt.x)) +
                  " " +
                  fmtNum(mapY(nxt.y))
              );
              commandCount++;
              i += 2;
            } else {
              const mx = 0.5 * (cur.x + nxt.x);
              const my = 0.5 * (cur.y + nxt.y);
              parts.push(
                "Q" +
                  fmtNum(mapX(cur.x)) +
                  " " +
                  fmtNum(mapY(cur.y)) +
                  " " +
                  fmtNum(mapX(mx)) +
                  " " +
                  fmtNum(mapY(my))
              );
              commandCount++;
              i += 1;
            }
          } else {
            // Final off-curve point closes quadratically back to start
            parts.push(
              "Q" +
                fmtNum(mapX(cur.x)) +
                " " +
                fmtNum(mapY(cur.y)) +
                " " +
                fmtNum(mapX(startX)) +
                " " +
                fmtNum(mapY(startY))
            );
            commandCount++;
            i += 1;
          }
        }
      }
      parts.push("Z");
      commandCount++;
    }

    return { pathD: parts.join(""), commandCount };
  }

  function parseCodePointInput(input) {
    if (typeof input === "number") {
      if (!Number.isInteger(input) || input < 0 || input > 0x10ffff || (input >= 0xd800 && input <= 0xdfff)) {
        return fail("INVALID_CODE_POINT", "Code point must be a valid Unicode scalar integer (0..0x10FFFF, non-surrogate).");
      }
      if (isVariationSelector(input) || isJoinerOrCombining(input)) {
        return fail(
          "UNSUPPORTED_VARIATION_OR_SHAPING",
          "Standalone variation selectors, joiners, and combining marks are not supported."
        );
      }
      return { ok: true, codePoint: input, scalar: String.fromCodePoint(input) };
    }
    if (typeof input === "string") {
      if (input.length === 0) {
        return fail("INVALID_CODE_POINT", "Empty string is not a valid code point.");
      }
      const chars = Array.from(input);
      const cps = chars.map((ch) => ch.codePointAt(0));
      if (cps.some((cp) => cp >= 0xd800 && cp <= 0xdfff)) {
        return fail("INVALID_CODE_POINT", "String contains unpaired UTF-16 surrogate.");
      }
      if (cps.some((cp) => isVariationSelector(cp) || isJoinerOrCombining(cp))) {
        return fail(
          "UNSUPPORTED_VARIATION_OR_SHAPING",
          "Variation selectors, joiners, and combining sequences are explicitly rejected rather than silently stripped.",
          { codePoints: cps }
        );
      }
      if (cps.length !== 1) {
        return fail(
          "UNSUPPORTED_VARIATION_OR_SHAPING",
          "Multi-codepoint strings/clusters/ligatures are not supported; pass one Unicode scalar at a time.",
          { codePoints: cps }
        );
      }
      return { ok: true, codePoint: cps[0], scalar: chars[0] };
    }
    return fail("INVALID_CODE_POINT", "Input must be a Unicode scalar integer or single-scalar string.");
  }

  function extractGlyphOutline(font, input, options) {
    if (!font || !font._view || !font._tables) {
      return fail("INVALID_FONT_OBJECT", "First argument must be a font returned by parseFont().");
    }
    const opts = options || {};
    const parsed = parseCodePointInput(input);
    if (!parsed.ok) return parsed;

    const cp = parsed.codePoint;
    const unicodeHex = "U+" + cp.toString(16).toUpperCase().padStart(4, "0");
    const gid = lookupGlyphId(font, cp);
    if (gid === 0 || gid >= font.numGlyphs) {
      return fail("MISSING_GLYPH", "Code point " + unicodeHex + " is not mapped in this font's cmap.", {
        codePoint: cp,
        scalar: parsed.scalar,
        unicodeHex,
        glyphId: 0,
      });
    }

    const metrics = getGlyphMetrics(font, gid);
    const decoded = decodeGlyphContours(font, gid, 0, new Set());
    if (!decoded.ok) return decoded;

    if (decoded.contours.length === 0) {
      return fail("EMPTY_OUTLINE", "Glyph " + unicodeHex + " (gid " + gid + ") has valid metrics but no outline contours.", {
        codePoint: cp,
        scalar: parsed.scalar,
        unicodeHex,
        glyphId: gid,
        unitsPerEm: font.unitsPerEm,
        advanceWidth: metrics.advanceWidth,
        leftSideBearing: metrics.leftSideBearing,
      });
    }

    // Compute exact transformed control-point bounds in TrueType Y-up units
    let xMin = Infinity,
      yMin = Infinity,
      xMax = -Infinity,
      yMax = -Infinity;
    for (const c of decoded.contours) {
      for (const pt of c) {
        if (pt.x < xMin) xMin = pt.x;
        if (pt.x > xMax) xMax = pt.x;
        if (pt.y < yMin) yMin = pt.y;
        if (pt.y > yMax) yMax = pt.y;
      }
    }
    const widthFu = xMax - xMin;
    const heightFu = yMax - yMin;
    const cxFu = 0.5 * (xMin + xMax);
    const cyFu = 0.5 * (yMin + yMax);

    // 1. Raw Y-down font units: (x, -y)
    const rawSvg = contoursToSvgPath(
      decoded.contours,
      (x) => x,
      (y) => -y
    );

    // 2. Centered local Y-down font units around (0, 0), ready for per-occurrence <g transform>
    const centeredSvg = contoursToSvgPath(
      decoded.contours,
      (x) => x - cxFu,
      (y) => -(y - cyFu)
    );

    // 3. Optional normalized local centered path (e.g., max side = options.normalizeSize)
    let normalized = null;
    if (opts.normalizeSize && Number(opts.normalizeSize) > 0) {
      const target = Number(opts.normalizeSize);
      const maxDim = Math.max(widthFu, heightFu, 1);
      const sc = target / maxDim;
      const normSvg = contoursToSvgPath(
        decoded.contours,
        (x) => (x - cxFu) * sc,
        (y) => -(y - cyFu) * sc
      );
      normalized = {
        targetMaxSide: target,
        scaleFromFontUnits: sc,
        width: Math.round(widthFu * sc * 100) / 100,
        height: Math.round(heightFu * sc * 100) / 100,
        pathD: normSvg.pathD,
      };
    }

    return {
      ok: true,
      codePoint: cp,
      scalar: parsed.scalar,
      unicodeHex,
      glyphId: gid,
      isCompound: decoded.isCompound,
      componentCount: decoded.componentCount,
      contourCount: decoded.contours.length,
      commandCount: rawSvg.commandCount,
      unitsPerEm: font.unitsPerEm,
      ascender: font.ascender,
      descender: font.descender,
      advanceWidth: metrics.advanceWidth,
      leftSideBearing: metrics.leftSideBearing,
      bboxFontUnits: [
        Math.round(xMin * 100) / 100,
        Math.round(yMin * 100) / 100,
        Math.round(xMax * 100) / 100,
        Math.round(yMax * 100) / 100,
      ],
      svg: {
        fillRule: "nonzero",
        rawPathD: rawSvg.pathD,
        rawViewBox: [
          Math.round(xMin * 100) / 100,
          Math.round(-yMax * 100) / 100,
          Math.round(widthFu * 100) / 100,
          Math.round(heightFu * 100) / 100,
        ],
        centeredPathD: centeredSvg.pathD,
        localWidth: Math.round(widthFu * 100) / 100,
        localHeight: Math.round(heightFu * 100) / 100,
        normalized,
      },
      provenance: Object.assign({}, font.metadata, {
        originKind: "local_truetype_outline",
      }),
    };
  }

  function createOccurrence(outlineResult, slotMeta) {
    if (!outlineResult || !outlineResult.ok) {
      return fail("INVALID_OUTLINE", "createOccurrence() requires a successful extractGlyphOutline() result.");
    }
    const meta = slotMeta || {};
    return {
      ok: true,
      slotId: meta.slotId || "slot-1",
      codePoint: outlineResult.codePoint,
      scalar: outlineResult.scalar,
      unicodeHex: outlineResult.unicodeHex,
      glyphId: outlineResult.glyphId,
      pathD: outlineResult.svg.centeredPathD,
      fillRule: outlineResult.svg.fillRule,
      localWidth: outlineResult.svg.localWidth,
      localHeight: outlineResult.svg.localHeight,
      unitsPerEm: outlineResult.unitsPerEm,
      transform: {
        cx: Number(meta.cx) || 0,
        cy: Number(meta.cy) || 0,
        tx: Number(meta.tx) || 0,
        ty: Number(meta.ty) || 0,
        scale: meta.scale !== undefined ? Number(meta.scale) : 1,
        rotation: Number(meta.rotation) || 0,
      },
      provenance: Object.assign({}, outlineResult.provenance),
    };
  }

  return Object.freeze({
    LIMITS,
    parseFont,
    extractGlyphOutline,
    createOccurrence,
  });
});
