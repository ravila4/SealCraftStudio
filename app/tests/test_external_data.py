import os
import sqlite3
from contextlib import closing
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import pytest

APP = Path(__file__).resolve().parents[1]


@pytest.fixture
def credits_request(tmp_path, monkeypatch):
    from wsgiref.util import setup_testing_defaults

    monkeypatch.syspath_prepend(str(APP))
    import library
    from railway_app import Request

    monkeypatch.setattr(library, "DATA_ROOT", tmp_path)

    def get(path):
        environ = {"PATH_INFO": path}
        setup_testing_defaults(environ)
        result = []
        request = Request(environ, lambda status, headers: result.append((status, dict(headers))))
        request.get()
        (status, headers), = result
        return int(status.split()[0]), headers["Content-Type"], request.body

    return get


def test_source_credits_renders_qualified_notices_as_text(credits_request, tmp_path):
    attribution = tmp_path / "catalog/attribution"
    attribution.mkdir(parents=True)
    (attribution / "cc-by-sa.csv").write_bytes(b"source,holder\n")
    (tmp_path / "rights-review.json").write_text(
        '{"example": {"rights": "Reported, reuse unverified", '
        '"notice": "Holder & provider <script>", "approval": "Internal approval"}}',
        encoding="utf-8",
    )
    status, content_type, body = credits_request("/source-credits")
    assert (status, content_type) == (200, "text/html; charset=utf-8")
    assert b"<title>Historical forms source credits | SealCraft Studio</title>" in body
    assert b"<h1>Historical forms source credits</h1>" in body
    assert b"Reported, reuse unverified" in body
    assert b"Holder &amp; provider &lt;script&gt;" in body
    assert b"Internal approval" not in body
    assert b'href="/codh-provider-ja.txt"' in body
    assert b'href="/source-attribution/cc-by-sa.csv"' in body


def test_source_credits_without_review_reports_unavailable(credits_request):
    assert credits_request("/source-credits")[0] == 503


def test_codh_publisher_list_preserves_publisher_bytes(credits_request):
    from hashlib import sha256

    status, content_type, body = credits_request("/codh-provider-ja.txt")
    assert (status, content_type) == (200, "text/plain; charset=utf-8")
    assert sha256(body).hexdigest() == (
        "f6b256f28ac62628e2dbe8d04981cf0ade99ee076b6a40a847da564271673a42"
    )


def test_attribution_download_preserves_bytes(credits_request, tmp_path):
    attribution = tmp_path / "catalog/attribution"
    attribution.mkdir(parents=True)
    data = b"source,holder\r\nexample,Example Library\r\n"
    (attribution / "cc-by-sa.csv").write_bytes(data)
    assert credits_request("/source-attribution/cc-by-sa.csv") == (
        200, "text/csv; charset=utf-8", data,
    )
    assert credits_request("/source-attribution/private.txt")[0] == 404


def test_attribution_download_rejects_files_outside_data_root(
    credits_request, tmp_path,
):
    attribution = tmp_path / "catalog/attribution"
    attribution.mkdir(parents=True)
    outside = tmp_path.parent / "outside.csv"
    outside.write_bytes(b"outside")
    (attribution / "cc-by-sa.csv").symlink_to(outside)
    assert credits_request("/source-attribution/cc-by-sa.csv")[0] == 404


class ExternalDataTests(unittest.TestCase):
    def test_external_work_catalog_and_browser_payloads(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'web').mkdir()
            config = root / 'local-config.json'
            config.write_text('{"assetRoots": {"old-prefix": "vectors"}}')
            (root / 'compatibility.json').symlink_to(config)
            (root / 'web/source-forms-pilot.js').write_text('/* synthetic */')
            env = {**os.environ, 'SEALCRAFT_DATA_ROOT': folder}
            subprocess.run([sys.executable, '-B', '-c', '''
import library
import server
from pathlib import Path
assert library.ASSET_ROOTS == {'old-prefix': library.DATA_ROOT / 'vectors'}
assert library.WORK_DB == library.DATA_ROOT / 'source_catalog.sqlite'
assert server.browser_payload('source-forms-pilot.js') == b'/* synthetic */'
assert server.browser_payload('legacy-source-record.js') == b''
try:
    server.browser_payload('index.html')
except ValueError:
    pass
else:
    raise AssertionError('Unexpected external file allowed')
'''], cwd=APP, env=env, check=True)

    def check_degraded(self, configuration, reason, provisioned=False):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            if configuration is not None:
                (root / 'compatibility.json').write_text(configuration)
            if provisioned:
                (root / 'catalog').mkdir()
                with closing(sqlite3.connect(root / 'catalog/slice.sqlite')) as db, db:
                    db.executescript("""
                        CREATE TABLE sources(id TEXT, rights TEXT, metadata TEXT);
                        CREATE TABLE forms(form_id TEXT, source_image_sha256 TEXT, baseline_svg TEXT, preferred_svg TEXT, method TEXT, quality_status TEXT);
                        CREATE TABLE records(record_key TEXT, origin TEXT, source_record_id TEXT, form_id TEXT, source_id TEXT, role TEXT, reading TEXT, reading_evidence TEXT, crop_path TEXT, page_id TEXT, locator TEXT);
                        CREATE TABLE claims(record_key TEXT, reading TEXT, evidence TEXT);
                        CREATE TABLE render_options(form_id TEXT, method TEXT, svg TEXT, scope_record_id TEXT);
                        CREATE TABLE record_render(record_key TEXT, svg TEXT, method TEXT);
                        INSERT INTO sources VALUES ('fixture', 'Synthetic', '{}');
                        INSERT INTO forms VALUES ('form', 'hash', 'sample/shape.svg', NULL, 'baseline', 'review_required');
                        INSERT INTO records VALUES ('key', 'fixture', 'key', 'form', 'fixture', 'single_character_candidate', '王', 'model_candidate', 'sample/crop.png', 'page', 'cell');
                        INSERT INTO claims VALUES ('key', '王', 'model_candidate');
                    """)
                with closing(sqlite3.connect(root / 'source_catalog.sqlite')) as db, db:
                    db.execute('CREATE TABLE work_sources(source_id TEXT)')
            self.check_http_unavailable(root, reason)

    def check_http_unavailable(self, root, reason, status=503, paths=None):
        if paths is None:
            paths = ('catalog', 'search', 'impressions', 'source-work', 'source-info', 'select', 'whole', 'media?kind=crop', 'impression-media')
        env = {**os.environ, 'SEALCRAFT_DATA_ROOT': str(root)}
        subprocess.run([sys.executable, '-B', '-c', '''
import json
import sys
import threading
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import urlopen
import library
import server

with ThreadingHTTPServer(('127.0.0.1', 0), server.Handler) as httpd:
    worker = threading.Thread(target=httpd.serve_forever)
    worker.start()
    try:
        base = f'http://127.0.0.1:{httpd.server_port}'
        with urlopen(base + '/') as response:
            assert response.status == 200 and b'SealCraft' in response.read()
        with urlopen(base + '/source-forms-pilot.js') as response:
            assert response.status == 200 and response.read() == b''
        for path in sys.argv[3:]:
            try:
                urlopen(base + '/api/' + path)
            except HTTPError as error:
                assert error.code == int(sys.argv[1]), (path, error.code)
                if error.code == 503:
                    assert json.load(error)['reason'] == sys.argv[2], path
            else:
                raise AssertionError(path + ' unexpectedly returned success')
    finally:
        httpd.shutdown()
        worker.join()
''', str(status), reason, *paths], cwd=APP, env=env, check=True, timeout=5)

    def test_studio_without_historical_data(self):
        self.check_degraded(None, 'configuration_missing')

    def test_missing_config_with_provisioned_databases(self):
        self.check_degraded(None, 'configuration_missing', provisioned=True)

    def test_malformed_configuration_does_not_disable_studio(self):
        for configuration in ('{', '[]', '{"assetRoots": []}', '{}', '{"assetRoots": {}}', '{"assetRoots":{"sample":"vectors"},"origins":[]}', '{"assetRoots":{"sample":"vectors"},"origins":{"sample":[]}}', '{"assetRoots":{"sample":"vectors"},"creditChinese":[]}', '{"assetRoots":{"sample":"vectors"},"impressionKeyPrefix":[]}'):
            with self.subTest(configuration=configuration):
                self.check_degraded(configuration, 'configuration_invalid', provisioned=True)

    def test_configuration_without_databases_degrades_truthfully(self):
        self.check_degraded('{"assetRoots":{"sample":"vectors"}}', 'data_missing')

    def test_absolute_or_parent_media_mappings_rejected(self):
        for roots in ('{"sample":"/outside"}', '{"sample":"../outside"}', '{"sample":"vectors/../outside"}', '{"../sample":"vectors"}', '{"/sample":"vectors"}', '{"sample":null}', '{"":"vectors"}', '{"sample":""}'):
            with self.subTest(roots=roots):
                self.check_degraded('{"assetRoots":' + roots + '}', 'configuration_invalid', provisioned=True)

    def test_invalid_path_encoding_does_not_disable_studio(self):
        self.check_degraded(r'{"assetRoots":{"sample":"\ud800"}}', 'configuration_invalid')

    def test_trusted_root_symlink_and_media_containment(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            root = base / 'data'
            root.mkdir()
            media = base / 'trusted-media'
            media.mkdir()
            (media / 'shape.svg').write_text('<svg/>')
            outside = base / 'outside.svg'
            outside.write_text('<svg/>')
            (root / 'vectors').symlink_to(media, target_is_directory=True)
            (media / 'inside.svg').symlink_to(media / 'shape.svg')
            (media / 'escape.svg').symlink_to(outside)
            (root / 'compatibility.json').write_text('{"assetRoots":{"sample":"vectors"}}')
            subprocess.run([sys.executable, '-B', '-c', '''
import library
assert library.asset('sample/shape.svg', {'.svg'}) == library.DATA_ROOT.parent / 'trusted-media/shape.svg'
assert library.asset('sample/inside.svg', {'.svg'}) == library.DATA_ROOT.parent / 'trusted-media/shape.svg'
for name in ('sample/escape.svg', 'sample/../outside.svg', '/outside.svg'):
    try:
        library.asset(name, {'.svg'})
    except ValueError:
        pass
    else:
        raise AssertionError('Escaping media accepted: ' + name)
'''], cwd=APP, env={**os.environ, 'SEALCRAFT_DATA_ROOT': str(root)}, check=True)

    def test_non_regular_configuration_does_not_block_studio(self):
        for kind in ('fifo', 'fifo_symlink', 'directory'):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                config = root / 'compatibility.json'
                if kind == 'directory':
                    config.mkdir()
                elif kind == 'fifo_symlink':
                    fifo = root / 'pipe'
                    os.mkfifo(fifo)
                    config.symlink_to(fifo)
                else:
                    os.mkfifo(config)
                self.check_http_unavailable(root, 'configuration_invalid')

    def test_file_symlink_cannot_be_media_root(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            root = base / 'data'
            root.mkdir()
            outside = base / 'outside.svg'
            outside.write_text('<svg/>')
            (root / 'file-link').symlink_to(outside)
            (root / 'compatibility.json').write_text('{"assetRoots":{"sample.svg":"file-link"}}')
            subprocess.run([sys.executable, '-B', '-c', '''
import library
try:
    library.asset('sample.svg', {'.svg'})
except ValueError:
    pass
else:
    raise AssertionError('File symlink accepted as a media root')
'''], cwd=APP, env={**os.environ, 'SEALCRAFT_DATA_ROOT': str(root)}, check=True)
            self.check_http_unavailable(root, 'configuration_invalid')

    def test_media_root_replaced_with_file_symlink(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            root = base / 'data'
            root.mkdir()
            media = base / 'trusted-media'
            media.mkdir()
            outside = base / 'outside.svg'
            outside.write_text('<svg/>')
            (root / 'vectors').symlink_to(media, target_is_directory=True)
            (root / 'compatibility.json').write_text('{"assetRoots":{"sample.svg":"vectors"}}')
            subprocess.run([sys.executable, '-B', '-c', '''
import library
root = library.DATA_ROOT / 'vectors'
root.unlink()
root.symlink_to(library.DATA_ROOT.parent / 'outside.svg')
try:
    library.asset('sample.svg', {'.svg'})
except ValueError:
    pass
else:
    raise AssertionError('Changed media root accepted as a file')
'''], cwd=APP, env={**os.environ, 'SEALCRAFT_DATA_ROOT': str(root)}, check=True)

    def test_corrupt_database_is_unavailable(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'compatibility.json').write_text('{"assetRoots":{"sample":"vectors"}}')
            (root / 'catalog').mkdir()
            (root / 'catalog/slice.sqlite').write_bytes(b'not a database' * 100)
            (root / 'source_catalog.sqlite').write_bytes(b'not a database' * 100)
            self.check_http_unavailable(root, 'data_unavailable')

    def test_unknown_record_still_returns_404(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'compatibility.json').write_text('{"assetRoots":{"sample":"vectors"}}')
            with closing(sqlite3.connect(root / 'source_catalog.sqlite')) as db, db:
                db.execute('CREATE TABLE work_sources(source_id TEXT)')
            self.check_http_unavailable(root, '', status=404, paths=('source-work?sourceId=unknown',))
