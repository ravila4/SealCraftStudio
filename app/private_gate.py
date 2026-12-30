"""One-operator browser gate for the isolated Railway acceptance service."""

from collections import deque
from hashlib import sha256
from hmac import compare_digest
from http import HTTPStatus
from http.cookies import CookieError, SimpleCookie
from ipaddress import ip_address
import re
from threading import Lock
from time import monotonic
from secrets import token_urlsafe
from urllib.parse import parse_qs

COOKIE = "__Host-sealcraft-acceptance"
SESSION_SECONDS = 3600
ATTEMPTS = 5
WINDOW_SECONDS = 60


def reply(start, status, body=b"", headers=()):
    start(
        f"{status} {HTTPStatus(status).phrase}",
        [
            ("Content-Type", "text/plain; charset=utf-8"),
            ("Content-Length", str(len(body))),
            *headers,
        ],
    )
    return [body]


def session_cookie(token, seconds):
    cookie = SimpleCookie()
    cookie[COOKIE] = token
    cookie[COOKIE].update(
        {
            "path": "/",
            "secure": True,
            "httponly": True,
            "samesite": "Lax",
            "max-age": seconds,
        }
    )
    return ("Set-Cookie", cookie[COOKIE].OutputString())


class PrivateGate:
    def __init__(self, application, host, digest):
        self.application = application
        self.host = host
        self.digest = digest
        self.lock = Lock()
        self.attempts = deque()
        self.session = None

    def unlock(self, environ, start):
        length = environ.get("CONTENT_LENGTH", "")
        if (
            not re.fullmatch(r"[0-9]{1,3}", length)
            or not 0 < int(length) <= 256
            or environ.get("CONTENT_TYPE") != "application/x-www-form-urlencoded"
        ):
            return reply(start, 400)
        try:
            body = environ["wsgi.input"].read(int(length)).decode("ascii")
            fields = parse_qs(body, strict_parsing=True, max_num_fields=1)
        except (UnicodeError, ValueError):
            return reply(start, 400)
        credential = fields.get("credential", [""])[0]
        with self.lock:
            now = monotonic()
            while self.attempts and self.attempts[0] <= now - WINDOW_SECONDS:
                self.attempts.popleft()
            if len(self.attempts) >= ATTEMPTS:
                return reply(
                    start, 429, headers=(("Retry-After", str(WINDOW_SECONDS)),)
                )
            self.attempts.append(now)
            matches = compare_digest(sha256(credential.encode()).digest(), self.digest)
            if not matches or not re.fullmatch(r"[0-9a-f]{64}", credential):
                return reply(start, 403)
            token = token_urlsafe(32)
            self.session = (sha256(token.encode()).digest(), now + SESSION_SECONDS)
        return reply(
            start,
            303,
            headers=(("Location", "/"), session_cookie(token, SESSION_SECONDS)),
        )

    def authenticated(self, environ, revoke=False):
        cookies = SimpleCookie()
        try:
            cookies.load(environ.get("HTTP_COOKIE", ""))
        except CookieError:
            return False
        cookie = cookies.get(COOKIE)
        if not cookie or not re.fullmatch(r"[A-Za-z0-9_-]{43}", cookie.value):
            return False
        candidate = sha256(cookie.value.encode()).digest()
        with self.lock:
            if not self.session:
                return False
            digest, expires = self.session
            if monotonic() >= expires:
                self.session = None
                return False
            if not compare_digest(candidate, digest):
                return False
            if revoke:
                self.session = None
        return True

    def __call__(self, environ, start_response):
        def start(status, headers, exc_info=None):
            headers = [
                (key, value)
                for key, value in headers
                if key.lower() not in {"cache-control", "referrer-policy"}
            ]
            headers.extend(
                [
                    ("Cache-Control", "private, no-store"),
                    ("Referrer-Policy", "no-referrer"),
                ]
            )
            if exc_info is not None:
                return start_response(status, headers, exc_info)
            return start_response(status, headers)

        method = environ["REQUEST_METHOD"]
        path = environ["PATH_INFO"]
        host = environ.get("HTTP_HOST")
        query = environ.get("QUERY_STRING")
        if (
            host == "healthcheck.railway.app"
            and method == "GET"
            and path == "/healthz"
            and not query
        ):
            return self.application(environ, start)
        if host != self.host or environ.get("HTTP_X_FORWARDED_PROTO") != "https":
            return reply(start, 403)
        # The isolated Railway HTTPS edge supplies the client address.
        try:
            ip_address(environ.get("HTTP_X_REAL_IP", ""))
        except ValueError:
            return reply(start, 403)
        if (
            method not in {"GET", "HEAD"}
            and environ.get("HTTP_ORIGIN") != f"https://{self.host}"
        ):
            return reply(start, 403)
        if path == "/_acceptance" and not query:
            if method == "POST":
                return self.unlock(environ, start)
            if method == "GET":
                action = (
                    '<form method="post" action="/_acceptance/logout"><button>Lock Studio</button></form>'
                    if self.authenticated(environ)
                    else '<form method="post" action="/_acceptance"><label>Access key '
                    '<input type="password" name="credential" autocomplete="off" required></label>'
                    "<button>Unlock Studio</button></form>"
                )
                body = f'<!doctype html><meta charset="utf-8"><title>Private SealCraft</title>{action}'.encode()
                start(
                    "200 OK",
                    [
                        ("Content-Type", "text/html; charset=utf-8"),
                        ("Content-Length", str(len(body))),
                        (
                            "Content-Security-Policy",
                            "default-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
                        ),
                    ],
                )
                return [body]
        if path == "/_acceptance/logout" and method == "POST" and not query:
            if self.authenticated(environ, revoke=True):
                return reply(
                    start,
                    303,
                    headers=(("Location", "/_acceptance"), session_cookie("", 0)),
                )
            return reply(start, 403)
        if not self.authenticated(environ):
            return reply(
                start, 403, b"Private acceptance test. Unlock at /_acceptance."
            )
        return self.application(environ, start)
