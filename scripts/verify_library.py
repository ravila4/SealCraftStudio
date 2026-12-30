#!/usr/bin/env python3
"""Compare source segmentation checkpoints and record every difference."""

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def indexed(rows, key):
    result = {}
    for row in rows:
        item = row[key]
        if item in result:
            raise ValueError(f'Duplicate segment ID: {item}')
        result[item] = row
    return result


def compare(reference, rebuilt, key, fields):
    old, new = indexed(reference, key), indexed(rebuilt, key)
    differences = []
    for ident in sorted(old.keys() & new.keys()):
        changed = [field for field in fields if old[ident].get(field) != new[ident].get(field)]
        if changed:
            differences.append({'id': ident, 'fields': changed})
    return {'reference_count': len(old), 'rebuilt_count': len(new),
            'missing': sorted(old.keys() - new.keys()), 'extra': sorted(new.keys() - old.keys()),
            'differences': differences}


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def files(directory, pattern):
    return [{'id': path.name, 'sha256': digest(path)} for path in sorted(directory.glob(pattern))]


def compare_guxi(reference, data):
    def pages(directory):
        return {path.parent.name: json.loads(path.read_text()) for path in directory.glob('*/page.json')}
    old, new = pages(reference / 'guxi/catalog/pages'), pages(data / 'guxi/catalog/pages')
    fields = ('deskewed_boxes_xyxy_px', 'asset_sha256', 'catalog_id', 'catalog_id_ocr',
              'catalog_id_status', 'column_right_to_left', 'row')
    record_result = compare([row for page in old.values() for row in page['records']],
                            [row for page in new.values() for row in page['records']], 'key', fields)
    page_result = compare([dict(v['page'], id=k) for k, v in old.items()],
                          [dict(v['page'], id=k) for k, v in new.items()], 'id',
                          ('grid', 'inverse_deskew_matrix', 'original_raster_size_px', 'dpi'))
    return {'pages': page_result, 'segments': record_result}


def verify(reference, data):
    result = {}
    for folder in ('luo-dictionary', 'luo-forms'):
        files_to_compare = (
            ('glyphs', 'pilot/catalog.jsonl', ('page', 'volume', 'pdf_page', 'dpi', 'character',
              'reading_status', 'association', 'column_id', 'ink_y', 'crop', 'context', 'heading',
              'citation_mark', 'key_ref', 'preceding_heading_candidate')),
            ('columns', 'pilot/columns.jsonl', ('page', 'body', 'header_window', 'heading',
              'association', 'label', 'occurrences', 'preceding_heading_candidate', 'excluded_reason')),
        )
        for name, relative, fields in files_to_compare:
            result[f'{folder}/{name}'] = compare(rows(reference / folder / relative), rows(data / folder / relative), 'id', fields)
    for name, relative, fields in (
        ('candidate_regions', 'luo-forms/review/candidates.jsonl', ('pdf_page', 'volume', 'column_id',
          'heading_window', 'method', 'ink_y', 'context_window', 'crop', 'flags', 'reading_status', 'status')),
        ('proposal_decisions', 'luo-forms/review/proposals.jsonl', ('page', 'column_id', 'strip',
          'header_window', 'header_hint', 'possible_predecessor', 'method', 'status', 'crop_id', 'human_verified')),
        ('shizhong', 'shizhong-pilot/records.jsonl', ('volume', 'pdf_page', 'kind', 'bbox', 'parent_id',
          'visible_source_text', 'suggested_reading', 'reading_confidence', 'source_sha256', 'page_image_size', 'dpi')),
    ):
        result[name] = compare(rows(reference / relative), rows(data / relative), 'id', fields)
    for folder in ('luo-dictionary/pilot/overlays', 'luo-forms/pilot/overlays', 'shizhong-pilot/overlays'):
        result[folder] = compare(files(reference / folder, '*.png'), files(data / folder, '*.png'), 'id', ('sha256',))
    result['guxi'] = compare_guxi(reference, data)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference', type=Path, default=ROOT / 'datasets/runtime')
    parser.add_argument('--data', type=Path, default=ROOT / 'datasets/library')
    args = parser.parse_args()
    result = verify(args.reference.resolve(), args.data.resolve())
    report = args.data / 'segmentation-verification.json'
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(report)
    comparisons = {key: value for key, value in result.items() if key != 'guxi'}
    comparisons.update({f'guxi/{key}': value for key, value in result['guxi'].items()})
    for key, value in comparisons.items():
        print(key, value['reference_count'], value['rebuilt_count'],
              {kind: len(value[kind]) for kind in ('missing', 'extra', 'differences')})
    return int(any(value[kind] for value in comparisons.values() for kind in ('missing', 'extra', 'differences')))


if __name__ == '__main__':
    raise SystemExit(main())
