import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

APP = Path(__file__).resolve().parents[1]


class ExternalDataTests(unittest.TestCase):
    def test_external_work_catalog_and_browser_payloads(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'web').mkdir()
            (root / 'compatibility.json').write_text('{"assetRoots": {"old-prefix": "vectors"}}')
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
