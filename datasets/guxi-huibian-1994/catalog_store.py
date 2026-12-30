"""Durable, page-sharded extraction catalog. Only committed page folders count."""
import hashlib
import json
import os
from collections import Counter
from pathlib import Path
import tempfile

HERE = Path(__file__).resolve().parent
CATALOG = HERE / 'catalog'
PAGE_RANGE = range(23, 542)
SCHEMA_VERSION = 1


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    # Same filesystem: rename publishes a complete JSON document atomically.
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent,
                                     prefix='.'+path.name+'.', delete=False) as f:
        tmp = Path(f.name)
        try:
            json.dump(value, f, ensure_ascii=False, indent=2)
            f.write('\n'); f.flush(); os.fsync(f.fileno()); f.close()
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def initialize(out, pdf):
    source={'schema_version':SCHEMA_VERSION,'pdf_filename':pdf.name,'pdf_sha256':sha(pdf),
            'plate_pages':[23,541],'expected_catalog_entries':5708,'render_dpi':300}
    path=out/'source.json'
    if path.exists() and read(path)!=source:
        raise ValueError('catalog source or extraction schema changed; refusing to mix page checkpoints')
    if not path.exists():
        write(path,source)
    (out/'pages').mkdir(exist_ok=True)
    return source


def page_dir(out, number):
    return out/'pages'/f'{number:04d}'


def page_payload(stage, info, records):
    """Attach exact asset hashes to the original extraction boxes and ID evidence."""
    info={k:v for k,v in info.items() if k!='overlay'}
    output=[]
    for r in records:
        asset_hashes={kind:sha(stage/path) for kind,path in r['files'].items()}
        output.append({**r,'asset_sha256':asset_hashes,'label_sha256':asset_hashes['label']})
    if not output:
        raise ValueError(f'page {info["pdf_page"]}: no seal impressions detected')
    if info['records']!=len(output):
        raise ValueError('page record count mismatch')
    return {'page':info,'records':output}


def validate_page(directory, number, verify_hashes=False):
    d=read(directory/'page.json')
    if d['page']['pdf_page']!=number or not d['records'] or d['page']['records']!=len(d['records']):
        raise ValueError(f'invalid page checkpoint {directory}')
    keys=set()
    for r in d['records']:
        if r['pdf_page']!=number or r['key'] in keys:
            raise ValueError(f'invalid/duplicate record in {directory}')
        keys.add(r['key'])
        if set(r['files'])!={'seal','label','id','cell'} or set(r['asset_sha256'])!=set(r['files']):
            raise ValueError(f'missing asset evidence in {r["key"]}')
        for kind,path in r['files'].items():
            file=directory/path
            if not file.is_file() or not file.resolve().is_relative_to(directory.resolve()):
                raise ValueError(f'missing or invalid asset: {file}')
            if verify_hashes and sha(file)!=r['asset_sha256'][kind]:
                raise ValueError(f'asset hash mismatch: {file}')
        if r['label_sha256']!=r['asset_sha256']['label']:
            raise ValueError(f'label checksum mismatch: {r["key"]}')
    return d


def build_index(out, verify_hashes=False, persist=True):
    """Regenerate aggregate from authoritative page checkpoints, never stale index."""
    source=read(out/'source.json')
    pages=[]; records=[]; keys=set()
    for directory in sorted((out/'pages').iterdir()):
        if not directory.is_dir() or not directory.name.isdigit():
            continue  # unfinished staging directories never count
        n=int(directory.name)
        if n not in PAGE_RANGE or directory.name!=f'{n:04d}':
            raise ValueError(f'invalid page directory {directory}')
        d=validate_page(directory,n,verify_hashes)
        pages.append(d['page'])
        for r in d['records']:
            if r['key'] in keys:
                raise ValueError(f'duplicate extraction key {r["key"]}')
            keys.add(r['key'])
            files={k:(directory/v).relative_to(out).as_posix() for k,v in r['files'].items()}
            records.append({**r,'files':files})
    ids=Counter(r['catalog_id'] for r in records if r['catalog_id'])
    failed=[read(p) for p in sorted((out/'failures').glob('*.json')) if int(p.stem) not in {x['pdf_page'] for x in pages}]
    result={**source,'pages':pages,'pages_completed':[p['pdf_page'] for p in pages],
            'pages_remaining':sorted(set(PAGE_RANGE)-{p['pdf_page'] for p in pages}),
            'record_count':len(records),'missing_id_count':sum(not r['catalog_id'] for r in records),
            'duplicate_catalog_ids':sorted(k for k,v in ids.items() if v>1),
            'failures':failed,'records':records,
            'notice':'Generated index; page.json checkpoints are authoritative. IDs are OCR consensus, not human verification.'}
    if persist:
        write(out/'catalog.json',result)
    return result
