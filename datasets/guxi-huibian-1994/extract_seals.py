#!/usr/bin/env python3
"""Resumable 古璽匯編 extraction: immutable page checkpoints and seal crops."""
import argparse
from collections import Counter
import math
from pathlib import Path
import re
import subprocess
import tempfile
import shutil
import time

from catalog_store import CATALOG, PAGE_RANGE, initialize, page_dir, page_payload, validate_page, build_index, write

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
DEFAULT_PAGES = list(PAGE_RANGE)
DPI = 300
MAX_CATALOG_ID = 5708


def black_pixels(img, cutoff=180):
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    return (gray < cutoff) & (np.ptp(img, axis=2) < 70)


def segments(img, min_length, gap):
    black = black_pixels(img).astype(np.uint8) * 255
    h, w = black.shape
    black[:int(.06*h), :] = 0
    black[int(.91*h):, :] = 0
    black[:, :int(.075*w)] = 0
    black[:, int(.94*w):] = 0
    return cv2.HoughLinesP(black, 1, np.pi/1800, threshold=80,
                           minLineLength=min_length, maxLineGap=gap)


def merge_positions(candidates, tolerance):
    groups = []
    for pos, weight in sorted(candidates):
        if (groups and abs(pos - np.average(
                [r[0] for r in groups[-1]], weights=[r[1] for r in groups[-1]])) < tolerance):
            groups[-1].append((pos, weight))
        else:
            groups.append([(pos, weight)])
    return [round(np.average([r[0] for r in g], weights=[r[1] for r in g]))
            for g in groups]


def detect_grid(img):
    """Deskew, then recover columns and independently recover their row boundaries.

    A line crossing another column need not cross this one (merged cells).
    Test shared candidate row locations against neutral black ink, not red ink.
    """
    small = cv2.resize(img, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)
    h, w = small.shape[:2]
    lines = segments(small, round(w*.18), 16)
    if lines is None:
        raise ValueError("no ruling lines")
    angles = []
    for x1, y1, x2, y2 in lines[:, 0]:
        dx, dy = x2-x1, y2-y1
        if abs(dx) > w*.22 and abs(dy) < abs(dx)*.05:
            angle = math.degrees(math.atan2(dy, dx)) % 180
            angles.append(angle-180 if angle > 90 else angle)
    angle = float(np.median(angles)) if angles else 0.0
    H, W = img.shape[:2]
    matrix = cv2.getRotationMatrix2D((W/2, H/2), angle, 1)
    deskewed = cv2.warpAffine(img, matrix, (W, H), borderValue=(255, 255, 255))
    small = cv2.resize(deskewed, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)
    lines = segments(small, round(w*.15), 24)
    if lines is None:
        raise ValueError("no post-deskew ruling lines")
    xc, horizontal = [], []
    for x1, y1, x2, y2 in lines[:, 0]:
        dx, dy = x2-x1, y2-y1
        if abs(dy) > .23*h and abs(dx) < abs(dy)*.05:
            xc.append((x1+(h*.5-y1)*dx/dy, abs(dy)))
        if abs(dx) > .16*w and abs(dy) < abs(dx)*.05:
            horizontal.append((x1, y1, x2, y2))
    xs = merge_positions(xc, 12)
    if not 3 <= len(xs) <= 4 or min(np.diff(xs)) < w*.14:
        raise ValueError(f"unexpected column ruling lines: {xs}")
    global_ys = merge_positions([((y1+y2)/2, abs(x2-x1))
                                 for x1,y1,x2,y2 in horizontal], 12)
    neutral_dark = black_pixels(small, 175)
    grid = []
    for left, right in zip(xs, xs[1:]):
        ys = []
        for x1, y1, x2, y2 in horizontal:
            overlap = max(0, min(right, max(x1,x2))-max(left, min(x1,x2)))
            if overlap >= (right-left)*.55:
                y = y1 + ((left+right)/2-x1)*(y2-y1)/(x2-x1)
                ys.append((y, overlap))
        for y in global_ys:
            band = neutral_dark[max(0,y-9):y+10, left+12:right-12]
            if band.size and np.mean(np.any(band, axis=0)) > .53:
                ys.append((y, right-left))
        ys = merge_positions(ys, 12)
        if len(ys) < 2 or min(np.diff(ys)) < h*.09:
            raise ValueError(f"unexpected row ruling lines for column: {ys}")
        grid.append((2*left, 2*right, [2*y for y in ys]))
    return deskewed, matrix, grid


def crop(img, bbox):
    x0, y0, x1, y1 = bbox
    return img[y0:y1, x0:x1]


def red_pixels(img):
    b,g,r = (x.astype(np.int16) for x in cv2.split(img))
    return ((r-g > 45) & (r-b > 32) & (r > 110)).astype(np.uint8)


def component_bbox(mask, min_area=5):
    _, _, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), 8)
    keep = [s for s in stats[1:] if s[4] >= min_area]
    if not keep:
        return None
    return [int(min(s[0] for s in keep)), int(min(s[1] for s in keep)),
            int(max(s[0]+s[2] for s in keep)), int(max(s[1]+s[3] for s in keep))]


def padded_bbox(roi, mask, pad=8, min_area=5):
    box = component_bbox(mask, min_area)
    if box is None:
        return None
    left, top, _, _ = roi
    h, w = mask.shape
    x0,y0,x1,y1 = box
    return [left+max(x0-pad,0), top+max(y0-pad,0),
            left+min(x1+pad,w), top+min(y1+pad,h)]


def coherent_red_mask(red):
    """Discard only tiny, distant red islands from crop-bound estimation.

    This does not retouch the resulting RGB image. The untrimmed cell is
    preserved; the number of excluded pixels is recorded for later review.
    """
    dilated = cv2.dilate(red, np.ones((13,13), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(dilated, 8)
    areas = np.bincount(labels[red.astype(bool)], minlength=count)
    if count <= 1 or not areas[1:].size:
        return red, 0
    major = np.flatnonzero(areas >= max(6, .025*areas[1:].max()))
    major = major[major > 0]
    if not len(major):
        return red, 0
    boxes = stats[major]
    x0,y0 = boxes[:,:2].min(axis=0)
    x1,y1 = (boxes[:,:2]+boxes[:,2:4]).max(axis=0)
    tolerance = max(30, round(.1*max(x1-x0,y1-y0)))
    keep = set(map(int, major))
    for j in range(1,count):
        x,y,w,h,_ = stats[j]
        if (x+w >= x0-tolerance and x <= x1+tolerance
                and y+h >= y0-tolerance and y <= y1+tolerance):
            keep.add(j)
    coherent = (np.isin(labels,list(keep)) & red.astype(bool)).astype(np.uint8)
    return coherent, int(red.sum()-coherent.sum())


def run_tesseract(image, psm):
    ok, buf = cv2.imencode(".png", image)
    if not ok:
        raise RuntimeError("could not encode ID for OCR")
    result = subprocess.run(
        ["tesseract","stdin","stdout","-l","eng","--psm",str(psm),
         "-c","tessedit_char_whitelist=0123456789"],
        input=buf.tobytes(), capture_output=True, check=True)
    return result.stdout.decode().strip()


def recognize_id(image):
    mask = black_pixels(image,165).astype(np.uint8)*255
    _,_,stats,_ = cv2.connectedComponentsWithStats(mask,8)
    components = [s for s in stats[1:] if 15 <= s[3] <= 70
                  and 5 <= s[2] <= 50 and s[4] > 45]
    components.sort(key=lambda s:s[0])
    if len(components) >= 4:
        group = components[:4]
        if max(s[0]+s[2] for s in group)-group[0][0] < 150:
            left = max(int(group[0][0])-4,0)
            right = min(max(int(s[0]+s[2]) for s in group)+4,mask.shape[1])
            top = max(min(int(s[1]) for s in group)-4,0)
            bottom = min(max(int(s[1]+s[3]) for s in group)+4,mask.shape[0])
            mask = mask[top:bottom,left:right]
    mask = cv2.copyMakeBorder(255-mask,15,15,15,15,cv2.BORDER_CONSTANT,value=255)
    prepared = cv2.resize(mask,None,fx=2,fy=2,interpolation=cv2.INTER_CUBIC)
    readings = {"processed_psm7":run_tesseract(prepared,7),
                "original_psm7":run_tesseract(image,7),
                "original_psm11":run_tesseract(image,11)}
    valid = [value for value in readings.values()
             if re.fullmatch(r"[0-9]{4}",value) and 1 <= int(value) <= MAX_CATALOG_ID]
    votes = Counter(valid)
    winner = votes.most_common(1)
    catalog_id = winner[0][0] if winner and winner[0][1] >= 2 else None
    return catalog_id, readings


def save_image(path, image):
    if not cv2.imwrite(str(path), image):
        raise OSError(f"could not write {path}")


def extract_page(pdf, page, out):
    with tempfile.TemporaryDirectory(prefix="guxi-render-") as tmp:
        prefix = Path(tmp)/"page"
        subprocess.run(["pdftoppm","-r",str(DPI),"-f",str(page),"-l",str(page),
                        "-singlefile","-png",str(pdf),str(prefix)], check=True)
        raw = cv2.imread(str(prefix.with_suffix(".png")))
    if raw is None:
        raise ValueError(f"cannot read rendered page {page}")
    img, matrix, grid = detect_grid(raw)
    records = []
    for col,(left,right,ys) in enumerate(reversed(grid),1):
        for row,(top,bottom) in enumerate(zip(ys,ys[1:]),1):
            w,h = right-left,bottom-top
            cell = [left+12,top+12,right-12,bottom-12]
            im = crop(img,cell)
            red = red_pixels(im)
            if red.sum() < 160:
                continue
            coherent, excluded = coherent_red_mask(red)
            seal_box = padded_bbox(cell,coherent,pad=10,min_area=6)
            if seal_box is None:
                continue
            label_roi = [left+round(w*.72),top+12,right-12,bottom-round(h*.12)]
            label = crop(img,label_roi)
            label_box = padded_bbox(label_roi,black_pixels(label,165),
                                      pad=8,min_area=10) or label_roi
            id_box = [left+round(w*.035),bottom-round(h*.20),
                      left+round(w*.39),bottom-12]
            catalog_id, id_readings = recognize_id(crop(img,id_box))
            key = f"p{page}-c{col}-r{row}"
            boxes = {"seal":seal_box,"label":label_box,"id":id_box,"cell":cell}
            files = {}
            for kind,box in boxes.items():
                path = out/"crops"/f"{key}-{kind}.png"
                save_image(path,crop(img,box))
                files[kind] = path.relative_to(out).as_posix()
            records.append({
                "key":key,"pdf_page":page,"column_right_to_left":col,"row":row,
                "catalog_id":catalog_id,"catalog_id_ocr":id_readings,
                "catalog_id_status":"ocr_consensus" if catalog_id else "needs_review",
                "transcription":None,"transcription_status":"unread",
                "red_pixels":int(red.sum()),"excluded_red_pixels_for_bbox":excluded,
                "deskewed_boxes_xyxy_px":boxes,"files":files,
            })
    info={"pdf_page":page,"original_raster_size_px":[raw.shape[1],raw.shape[0]],
          "dpi":DPI,"inverse_deskew_matrix":cv2.invertAffineTransform(matrix).tolist(),
          "grid":grid,"records":len(records)}
    return info,records


def parse_pages(value):
    pages=[]
    for token in value.split(","):
        parts=token.split("-")
        if len(parts)==1:
            pages.append(int(parts[0]))
        elif len(parts)==2:
            pages.extend(range(int(parts[0]),int(parts[1])+1))
        else:
            raise ValueError(f"invalid page range: {token}")
    pages=sorted(set(pages))
    if not pages or min(pages)<23 or max(pages)>541:
        raise ValueError("plate PDF pages must be in 23–541")
    return pages


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf",type=Path,default=HERE/"raw"/"guxi-huibian-1994.pdf")
    parser.add_argument("--out",type=Path,default=CATALOG)
    parser.add_argument("--pages",type=parse_pages,default=DEFAULT_PAGES,
                        help="comma-separated PDF page numbers or inclusive ranges (default: all plate pages)")
    parser.add_argument("--index-only",action="store_true",help="Rebuild index without rendering")
    parser.add_argument("--verify",action="store_true",help="Verify all crop hashes when rebuilding index")
    args=parser.parse_args()
    if not args.pdf.is_file():
        parser.error(f"source PDF not found: {args.pdf}")
    initialize(args.out,args.pdf)
    # Validate committed checkpoints before adding anything, failing closed on corruption.
    existing=build_index(args.out,verify_hashes=args.verify)
    if args.index_only:
        from multimodel import summarize
        summarize(args.out)
        print(f"{existing['record_count']} impressions on {len(existing['pages_completed'])} committed pages")
        return
    failures=[]; processed=skipped=0
    try:
        for page in args.pages:
            destination=page_dir(args.out,page)
            if destination.exists():
                skipped+=1
                print(f"page {page}: already committed; skipped",flush=True)
                continue
            stage=Path(tempfile.mkdtemp(prefix=f".page-{page:04d}-",dir=args.out/"pages"))
            started=time.perf_counter()
            try:
                (stage/"crops").mkdir()
                info,recs=extract_page(args.pdf,page,stage)
                info['extraction_seconds']=time.perf_counter()-started
                write(stage/"page.json",page_payload(stage,info,recs))
                validate_page(stage,page,verify_hashes=True)
                stage.rename(destination)  # only complete page directories become visible
                (args.out/"failures"/f"{page:04d}.json").unlink(missing_ok=True)
                processed+=1
                print(f"page {page}: committed {len(recs)} impressions; IDs "+", ".join(r["catalog_id"] or "?" for r in recs),flush=True)
            except (ValueError,RuntimeError,OSError,subprocess.SubprocessError) as exc:
                failures.append(page)
                write(args.out/"failures"/f"{page:04d}.json",{"pdf_page":page,"error":str(exc)})
                print(f"page {page}: FAILED {exc}",flush=True)
            finally:
                if stage.exists():
                    shutil.rmtree(stage)
    finally:
        manifest=build_index(args.out)
        from multimodel import summarize
        summarize(args.out)
    print(f"{processed} newly committed, {skipped} skipped, {len(failures)} failed; "
          f"{manifest['record_count']} total impressions on {len(manifest['pages_completed'])} pages; "
          f"{manifest['missing_id_count']} unresolved IDs; duplicates {manifest['duplicate_catalog_ids']}",flush=True)
    if failures:
        raise SystemExit(1)


if __name__=="__main__":
    main()
