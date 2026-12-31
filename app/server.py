"""Run the local studio with python3 -B app/server.py."""
import argparse
import json
import hashlib
import mimetypes
import re
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

import library
import cff_outline
import source_credits

WEB = Path(__file__).resolve().parent / "web"

IMAGES = {"logo.svg", "icon-192.png", "apple-touch-icon.png"}
BROWSER_PAYLOADS = {"source-forms-pilot.js", "legacy-source-record.js"}

CFF_FONTS = {
    "sealsans": (
        "SealSans-Regular_v1.otf",
        "f4bd309fd421b158da4a18295354a21efc12090b54c30601da705dd4db4c6d63",
    ),
    "kaiyuan": (
        "KaiyuanSmallSeal-Regular.otf",
        "5181ce70e7b833b7ba62867dbd15765d1443c13ee4e98d0b3eadb144b33fcae9",
    ),
}


def browser_payload(name):
    if name not in BROWSER_PAYLOADS:
        raise ValueError("Unknown historical browser payload")
    path = library.DATA_ROOT / "web" / name
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return b""


CONTENT_SECURITY_POLICY = "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob:; connect-src 'self' https://api.mymemory.translated.net; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"


class Studio:
    def json(self, data, status=200):
        self.reply(json.dumps(data, ensure_ascii=False).encode(), "application/json", status)

    def post(self):
        url = urlsplit(self.path)
        if url.path == "/api/cff-outline" and self.headers.get_content_type() == "application/octet-stream":
            try:
                size=int(self.headers.get("Content-Length","0"))
                if not 0 < size <= cff_outline.MAX_FONT:
                    raise ValueError("Invalid font size")
                scalars=[int(n) for n in parse_qs(url.query).get("scalars",[""])[0].split(",")]
                self.json(cff_outline.extract(self.rfile.read(size),scalars))
            except (ValueError,OSError):
                self.json({"error":"cff_unavailable"},400)
            return
        self.json({"error": "invalid_request"}, 400)

    def get(self):
        url = urlsplit(self.path)
        if url.path == "/index.html":
            query = quote(url.query, safe="!$&'()*+,;=:@/?%")
            location = "/?" + query if query else "/"
            return self.reply(b"", "text/plain", 308, location=location)
        query = parse_qs(url.query)
        def arg(name, default=""):
            return query.get(name, [default])[0]
        try:
            if url.path in ("/api/search", "/api/impressions", "/api/catalog"):
                reading = arg("reading")
                offset = int(arg("offset", "0"))
                if len(reading) > 12 or not 0 <= offset <= 200000:
                    raise ValueError("Invalid query")
                self.json(library.catalog_page(reading,offset,arg("kind")=="impressions") if url.path=="/api/catalog" else (library.search if url.path == "/api/search" else library.impressions)(reading, offset))
            elif url.path == "/api/impression-media":
                self.reply(*library.media(library.IMPRESSION_KEY_PREFIX+arg("key"),"crop"))
            elif url.path == "/api/whole":
                self.json(library.select_whole(arg("key")))
            elif url.path == "/api/cff-outline":
                font = CFF_FONTS.get(arg("font", "sealsans"))
                if font is None:
                    raise ValueError("Unknown bundled font")
                filename, expected_sha = font
                raw = (WEB.parent / "assets" / filename).read_bytes()
                if hashlib.sha256(raw).hexdigest() != expected_sha:
                    raise ValueError("Local font changed")
                self.json(cff_outline.extract(raw,[int(n) for n in arg("scalars").split(",")]))
            elif url.path == "/api/source-work":
                self.json(library.source_work(arg("sourceId")))
            elif url.path == "/api/source-info":
                self.json(library.source_info(arg("key"), arg("reading") or None))
            elif url.path == "/api/select":
                self.json(library.select(arg("key"), arg("reading")))
            elif url.path == "/api/media" and arg("kind") in ("crop", "vector", "baseline"):
                self.reply(*library.media(arg("key"), arg("kind")))
            elif url.path == "/source-credits":
                self.reply(source_credits.page(library.DATA_ROOT), "text/html; charset=utf-8")
            elif url.path in source_credits.DOWNLOADS:
                self.reply(*source_credits.download(library.DATA_ROOT, url.path))
            elif url.path == "/codh-provider-ja.txt":
                self.reply((WEB / "codh-provider-ja.txt").read_bytes(), "text/plain; charset=utf-8")
            else:
                name = url.path.removeprefix("/") or "index.html"
                if name not in IMAGES and not re.fullmatch(r"[A-Za-z0-9_-]+\.(?:html|js|css|txt|json)|sealie-shards/[01][0-9a-f]{2}\.js", name):
                    raise ValueError("Unknown resource")
                if name in BROWSER_PAYLOADS:
                    self.reply(browser_payload(name), "application/javascript")
                    return
                path = WEB / name
                if not path.is_file():
                    raise ValueError("Unknown resource")
                self.reply(path.read_bytes(), mimetypes.guess_type(path)[0] or "application/octet-stream")
        except library.LibraryUnavailable as error:
            self.json({"error": "Historical Library unavailable", "reason": str(error)}, 503)
        except sqlite3.Error:
            self.json({"error": "Historical Library unavailable", "reason": "data_unavailable"}, 503)
        except (ValueError, OSError):
            self.json({"error": "Local resource unavailable or invalid"}, 404)

class Handler(Studio, BaseHTTPRequestHandler):
    def reply(self, data, content_type, status=200, *, location=None):
        self.send_response(status)
        if location is not None:
            self.send_header("Location", location)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", CONTENT_SECURITY_POLICY)
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        host = self.headers.get("Host")
        if host not in (f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}") or self.headers.get("Origin") != "http://" + host:
            self.json({"error": "local_origin_required"}, 403)
            return
        self.post()

    def do_GET(self):
        if self.headers.get("Host") not in (f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"):
            self.json({"error": "Local host required"}, 403)
            return
        self.get()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        print(f"http://127.0.0.1:{server.server_port}/", flush=True)
        server.serve_forever()
