"""Synthetic release fixtures, including both Library catalog views."""

from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time
from urllib.request import Request, urlopen
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from library_release import build, verify


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.data = root / "library"
        self.output = root / "releases"
        self.output.mkdir()
        for name in ("catalog", "corpus", "codh", "vectors"):
            (self.data / name).mkdir(parents=True)
        (self.data / "compatibility.json").write_text(
            json.dumps(
                {
                    "assetRoots": {"codh": "codh", "vectors": "vectors"},
                    "impressionKeyPrefix": "fixture:",
                }
            )
        )
        (self.data / "web").mkdir()
        (self.data / "web/source-forms-pilot.js").write_text("/* fixture */")
        (self.data / "web/legacy-source-record.js").write_text("/* fixture */")
        self.crop = self.data / "codh/crop.png"
        self.crop.write_bytes(b"synthetic image")
        self.vector = self.data / "vectors/shape.svg"
        self.vector.write_text("<svg/>")
        (self.data / "vectors/baseline.svg").write_text("<svg>baseline</svg>")
        (self.data / "codh/unrelated.png").write_bytes(b"excluded")
        self.db = sqlite3.connect(self.data / "catalog/slice.sqlite")
        self.addCleanup(self.db.close)
        self.db.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE sources(id TEXT PRIMARY KEY, rights TEXT, metadata TEXT);
            CREATE TABLE records(record_key TEXT PRIMARY KEY, form_id TEXT,
                source_id TEXT, crop_path TEXT, role TEXT);
            CREATE TABLE forms(form_id TEXT PRIMARY KEY, source_image_sha256 TEXT,
                baseline_svg TEXT, preferred_svg TEXT, method TEXT, quality_status TEXT);
            CREATE TABLE record_render(record_key TEXT, svg TEXT, method TEXT);
            CREATE TABLE claims(record_key TEXT, reading TEXT);
            INSERT INTO sources VALUES('synthetic', 'fixture', '{}');
            INSERT INTO claims VALUES('form', '王');
        """)
        self.db.execute(
            "INSERT INTO forms VALUES(?, ?, ?, ?, ?, ?)",
            (
                "shape",
                hashlib.sha256(self.crop.read_bytes()).hexdigest(),
                "vectors/baseline.svg",
                "vectors/shape.svg",
                "test",
                "test",
            ),
        )
        for key, role in (
            ("form", "single_character_candidate"),
            ("whole", "whole_impression"),
        ):
            self.db.execute(
                "INSERT INTO records VALUES(?, ?, ?, ?, ?)",
                (key, "shape", "synthetic", "codh/crop.png", role),
            )
        self.db.commit()
        self.work = self.data / "source_catalog.sqlite"
        with closing(sqlite3.connect(self.work)) as db:
            db.executescript(
                "CREATE TABLE work_sources(source_id TEXT);"
                "CREATE TABLE full_inscriptions(record_key TEXT);"
            )
        with closing(sqlite3.connect(self.data / "corpus/seallib.sqlite")) as db:
            db.executescript(
                "CREATE TABLE seal_transcriptions(impression_id TEXT, text TEXT);"
                "CREATE TABLE seal_character_index(impression_id TEXT, character TEXT);"
            )
        self.review = root / "review.json"
        self.review.write_text(
            json.dumps(
                {
                    "synthetic": {
                        "rights": "fixture",
                        "approval": "synthetic test only",
                        "notice": "Synthetic source fixture",
                    }
                }
            )
        )

    def build(self, version="v1"):
        return build(self.data, self.review, self.output, version, "test-revision")

    def test_complete_release_with_live_wal(self):
        release = self.build()
        manifest = verify(release)
        self.assertEqual(manifest["records"], {"forms": 1, "whole": 1})
        self.assertEqual(manifest["version"], "v1")
        self.assertEqual(len(manifest["files"]), 10)
        self.assertFalse((release / "codh/unrelated.png").exists())
        self.assertTrue((release / "vectors/baseline.svg").is_file())
        self.assertTrue((release / "corpus/seallib.sqlite").is_file())
        self.assertTrue((release / "compatibility.json").is_file())
        self.assertTrue((release / "web/source-forms-pilot.js").is_file())
        self.assertTrue((release / "web/legacy-source-record.js").is_file())
        self.assertTrue((release / "source_catalog.sqlite").is_file())
        self.assertEqual(
            self.db.execute("SELECT count(*) FROM records").fetchone()[0], 2
        )

    def test_existing_version_is_preserved(self):
        release = self.build()
        before = (release / "manifest.json").read_bytes()
        with self.assertRaises(FileExistsError):
            self.build()
        self.assertEqual((release / "manifest.json").read_bytes(), before)

    def test_missing_rights_review(self):
        self.review.write_text("{}")
        with self.assertRaises(ValueError):
            self.build()
        self.assertFalse((self.output / "v1").exists())

    def test_missing_asset(self):
        self.vector.unlink()
        with self.assertRaises((OSError, ValueError)):
            self.build()
        self.assertFalse((self.output / "v1").exists())

    def test_wrong_crop_hash(self):
        self.crop.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            self.build()

    def test_path_escape(self):
        self.db.execute("UPDATE records SET crop_path='codh/../vectors/shape.svg'")
        self.db.commit()
        with self.assertRaises(ValueError):
            self.build()

    def test_symlink_escape(self):
        self.vector.unlink()
        self.vector.symlink_to(self.review)
        with self.assertRaises(ValueError):
            self.build()

    def test_verify_changed_file(self):
        release = self.build()
        (release / "vectors/shape.svg").write_text("changed")
        with self.assertRaises(ValueError):
            verify(release)

    def test_verify_extra_file(self):
        release = self.build()
        (release / "extra").write_text("unexpected")
        with self.assertRaises(ValueError):
            verify(release)

    def test_verify_manifest_omission(self):
        release = self.build()
        path = release / "manifest.json"
        data = json.loads(path.read_text())
        del data["files"]["vectors/shape.svg"]
        (release / "vectors/shape.svg").unlink()
        path.write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            verify(release)

    def test_missing_whole_search_index(self):
        with closing(sqlite3.connect(self.data / "corpus/seallib.sqlite")) as db:
            db.execute("DROP TABLE seal_character_index")
        with self.assertRaises(sqlite3.Error):
            self.build()

    def test_missing_work_metadata(self):
        with closing(sqlite3.connect(self.work)) as db:
            db.execute("DROP TABLE full_inscriptions")
        with self.assertRaises(sqlite3.Error):
            self.build()

    def test_no_whole_view(self):
        self.db.execute("DELETE FROM records WHERE record_key='whole'")
        self.db.commit()
        with self.assertRaises(ValueError):
            self.build()

    def test_compatibility_maps_legacy_paths(self):
        (self.data / "compatibility.json").write_text(
            json.dumps(
                {"assetRoots": {"legacy/crops": "codh", "legacy/vectors": "vectors"}}
            )
        )
        self.db.execute("UPDATE records SET crop_path='legacy/crops/crop.png'")
        self.db.execute("""UPDATE forms SET baseline_svg='legacy/vectors/baseline.svg',
                           preferred_svg='legacy/vectors/shape.svg'""")
        self.db.commit()
        release = self.build()
        self.assertEqual(verify(release)["records"], {"forms": 1, "whole": 1})
        self.assertTrue((release / "codh/crop.png").is_file())
        self.assertTrue((release / "vectors/shape.svg").is_file())

    def test_verified_release_starts_wsgi(self):
        release = self.build()
        env = {
            **os.environ,
            "SEALCRAFT_HOST": "studio.example.org",
            "RAILWAY_VOLUME_MOUNT_PATH": str(self.output),
            "SEALCRAFT_DATA_ROOT": str(release),
        }
        subprocess.run(
            [
                sys.executable,
                "-B",
                "-c",
                """
from wsgiref.util import setup_testing_defaults
from railway_app import create_application

app = create_application()
def get(path, query, host):
    environ = {}
    setup_testing_defaults(environ)
    environ.update(PATH_INFO=path, QUERY_STRING=query, HTTP_HOST=host)
    status = []
    body = b"".join(app(environ, lambda line, headers: status.append(line)))
    assert status == ["200 OK"], status
    return body

assert get("/healthz", "", "healthcheck.railway.app") == b'{"status": "ok"}'
assert b"SealCraft" in get("/", "", "studio.example.org")
assert get("/api/media", "key=form&kind=crop", "studio.example.org") == b"synthetic image"
""",
            ],
            cwd=Path(__file__).resolve().parents[1],
            env=env,
            check=True,
            timeout=10,
        )

    def test_invalid_compatibility(self):
        (self.data / "compatibility.json").write_text("{}")
        with self.assertRaises(ValueError):
            self.build()

    def test_overlapping_output(self):
        with self.assertRaises(ValueError):
            build(self.data, self.review, self.data, "v1", "test-revision")

    @unittest.skipUnless(
        os.environ.get("SEALCRAFT_TEST_IMAGE"), "Requires a locally built image"
    )
    def test_container_startup(self):
        release = self.build()
        # The mounted release must be traversable by the container service user.
        release.chmod(0o755)
        image = os.environ["SEALCRAFT_TEST_IMAGE"]
        container = subprocess.check_output(
            [
                "docker",
                "run",
                "--pull=never",
                "--detach",
                "--publish",
                "127.0.0.1::8080",
                "--mount",
                f"type=bind,source={release},target=/data/library,readonly",
                "--env",
                "RAILWAY_VOLUME_MOUNT_PATH=/data",
                "--env",
                "SEALCRAFT_DATA_ROOT=/data/library",
                "--env",
                "SEALCRAFT_HOST=studio.example.org",
                "--env",
                "PORT=8080",
                image,
            ],
            text=True,
        ).strip()
        self.addCleanup(
            subprocess.run,
            ["docker", "rm", "-f", container],
            check=False,
            capture_output=True,
        )
        address = subprocess.check_output(
            ["docker", "port", container, "8080/tcp"], text=True
        ).strip()
        for attempt in range(30):
            try:
                request = Request(
                    f"http://{address}/healthz",
                    headers={"Host": "healthcheck.railway.app"},
                )
                with urlopen(request, timeout=1) as response:
                    self.assertEqual(json.load(response), {"status": "ok"})
                break
            except OSError:
                if attempt == 29:
                    logs = subprocess.run(
                        ["docker", "logs", container], capture_output=True, text=True
                    )
                    self.fail(f"Container did not become healthy: {logs.stderr}")
                time.sleep(1)
        request = Request(f"http://{address}/", headers={"Host": "studio.example.org"})
        with urlopen(request, timeout=5) as response:
            self.assertIn(b"SealCraft", response.read())
        request = Request(
            f"http://{address}/api/media?key=form&kind=crop",
            headers={"Host": "studio.example.org"},
        )
        with urlopen(request, timeout=5) as response:
            self.assertEqual(response.read(), self.crop.read_bytes())

    def test_invalid_version(self):
        with self.assertRaises(ValueError):
            self.build("../escape")


if __name__ == "__main__":
    unittest.main()
