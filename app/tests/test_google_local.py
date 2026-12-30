"""Google acceptance tests. All provider traffic stops at the HTTP transport."""

import base64
import hashlib
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, urlsplit

import jwt
import pytest
import requests
from allauth.socialaccount.models import SocialAccount, SocialToken
from cryptography.hazmat.primitives.asymmetric import rsa
from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import Client

APP = Path(__file__).resolve().parents[1]
HOST = "127.0.0.1:8765"
ORIGIN = "http://" + HOST
CLIENT = "synthetic.apps.googleusercontent.com"
SECRET = "synthetic-only"
CALLBACK = "/auth/google/callback"
pytestmark = pytest.mark.django_db


@pytest.fixture
def preview_dir():
    with TemporaryDirectory(dir=APP.parent / ".scratch") as directory:
        yield Path(directory)


def configure(folder, **changes):
    env = {
        "PYTHONPATH": str(APP),
        "SEALCRAFT_LOCAL_LOGIN": "1",
        "SEALCRAFT_DEV_DIR": str(folder),
        "SEALCRAFT_LOCAL_PORT": "8765",
        "SEALCRAFT_LOGIN_MODE": "google-acceptance",
        "SEALCRAFT_GOOGLE_ID": CLIENT,
        "SEALCRAFT_GOOGLE_SECRET": SECRET,
        **changes,
    }
    program = """
import os
from accounts import settings as s
assert s.GOOGLE_ACCEPTANCE and s.LOCAL_LOGIN and not s.EMAIL_ENABLED
assert s.DB_PATH.name == 'google-acceptance.sqlite'
assert s.SESSION_COOKIE_NAME != 'sealcraft_session_8765'
assert s.CSRF_USE_SESSIONS
assert s.ALLOWED_HOSTS == ['127.0.0.1']
assert 'SEALCRAFT_GOOGLE_SECRET' not in os.environ
"""
    return subprocess.run(
        [sys.executable, "-B", "-c", program], env=env, capture_output=True
    )


def test_acceptance_settings(preview_dir):
    r = configure(preview_dir)
    assert r.returncode == 0, r.stderr
    (preview_dir / "accounts.sqlite").touch()
    assert configure(preview_dir).returncode != 0
    other = preview_dir / "other"
    other.mkdir()
    (other / "google-acceptance.sqlite").symlink_to(preview_dir / "accounts.sqlite")
    assert configure(other).returncode != 0


@pytest.mark.parametrize(
    "change",
    [
        {"SEALCRAFT_LOCAL_LOGIN": "0"},
        {"SEALCRAFT_LOCAL_PORT": "0"},
        {"SEALCRAFT_GOOGLE_ID": ""},
        {"SEALCRAFT_GOOGLE_SECRET": " "},
        {"SEALCRAFT_SMTP_HOST": "smtp.example.test"},
        {"SEALCRAFT_LOGIN_MODE": "unknown"},
        {"SEALCRAFT_LOGIN_MODE": "mock"},
    ],
)
def test_invalid_configuration(preview_dir, change):
    r = configure(preview_dir, **change)
    assert r.returncode and SECRET.encode() not in r.stderr + r.stdout


@pytest.fixture
def acceptance(settings, monkeypatch):
    cache.clear()
    settings.GOOGLE_ACCEPTANCE = True
    settings.GOOGLE_CLIENT_ID = CLIENT
    settings.GOOGLE_SECRET = SECRET
    settings.SOCIALACCOUNT_PROVIDERS = {
        "google": {"APP": {"client_id": CLIENT, "secret": SECRET}}
    }

    def offline(*args, **kwargs):
        pytest.fail("Network is disabled")

    monkeypatch.setattr(socket, "getaddrinfo", offline)
    monkeypatch.setattr(requests.Session, "request", offline)
    monkeypatch.setattr(jwt.PyJWKClient, "fetch_data", offline)
    return Client(enforce_csrf_checks=True, HTTP_HOST=HOST)


def pending_key(c):
    from django.conf import settings

    (key,) = [
        v.value
        for name, v in c.cookies.items()
        if name.startswith(settings.LOGIN_COOKIE_PREFIX) and v.value
    ]
    return key


def me(c):
    return c.get("/auth/session").json()


def post(c, action, **data):
    return c.post(
        "/auth/" + action, data, HTTP_ORIGIN=ORIGIN, HTTP_X_CSRFTOKEN=me(c)["csrf"]
    )


def begin(c):
    result = post(c, "google").json()
    url = urlsplit(result["url"])
    assert (url.scheme, url.netloc) == ("https", "accounts.google.com")
    q = {k: v[0] for k, v in parse_qs(url.query).items()}
    assert q["redirect_uri"] == ORIGIN + CALLBACK
    assert q["client_id"] == CLIENT and q["response_type"] == "code"
    assert set(q["scope"].split()) == {"openid", "email"}
    assert q["code_challenge_method"] == "S256"
    assert SECRET not in str(result) and "code_verifier" not in q
    assert result["attempt"] not in (q["state"], q["nonce"])
    return q, result["attempt"]


def test_no_simulation_in_acceptance(acceptance):
    c = acceptance
    info = me(c)
    assert info["providers"] == {"google": True, "email": False}
    assert SECRET not in str(info)
    assert post(c, "email", email="example@example.test").status_code == 503
    assert post(c, "verify", code="123456").status_code == 503
    assert c.get("/auth/mock-google").status_code == 404
    assert post(c, "mock-google").status_code == 404
    assert c.get("/auth/session", HTTP_HOST="127.0.0.1:8766").status_code == 403
    assert c.get("/auth/session", HTTP_X_FORWARDED_HOST=HOST).status_code == 403
    assert c.post("/auth/google/cancel", HTTP_ORIGIN=ORIGIN).status_code == 403


@pytest.fixture(scope="module")
def key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


def provider_response(key, nonce, problem="success"):
    now = int(time.time())
    claims = dict(
        iss="https://accounts.google.com",
        aud=CLIENT,
        sub="synthetic-user",
        email="person@example.test",
        email_verified=True,
        exp=now + 300,
        iat=now,
        nonce="other" if problem == "nonce" else nonce,
    )
    token = jwt.encode(claims, key, algorithm="RS256", headers={"kid": "test"})
    result = {"access_token": "unused-token", "id_token": token}
    if problem == "bad-token":
        result["id_token"] = "invalid"
    if problem == "no-token":
        del result["id_token"]
    response = requests.Response()
    response.status_code = 400 if problem == "oauth-error" else 200
    response.headers["content-type"] = "application/json"
    response._content = json.dumps(result).encode()
    return response


def provider_keys(key, client, problem="success"):
    assert client.uri == "https://www.googleapis.com/oauth2/v3/certs"
    if problem == "jwks":
        raise jwt.PyJWKClientError(SECRET)
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key()))
    return {"keys": [dict(jwk, kid="other" if problem == "wrong-key" else "test")]}


@pytest.mark.parametrize(
    "problem",
    [
        "success",
        "nonce",
        "wrong-key",
        "timeout",
        "bad-token",
        "jwks",
        "oauth-error",
        "no-token",
    ],
)
def test_exchange(acceptance, key, monkeypatch, settings, problem):
    c = acceptance
    q, attempt = begin(c)
    before = pending_key(c)
    assert c.get("/auth/google/status").json()["pending"] == attempt
    calls = []

    def token(self, method, url, **kwargs):
        assert method.upper() == "POST" and url == "https://oauth2.googleapis.com/token"
        data = kwargs["data"]
        assert kwargs["timeout"] == 5
        assert data["code"] == "stub-code" and data["client_secret"] == SECRET
        assert data["redirect_uri"] == ORIGIN + CALLBACK
        digest = hashlib.sha256(data["code_verifier"].encode()).digest()
        assert (
            base64.urlsafe_b64encode(digest).decode().rstrip("=") == q["code_challenge"]
        )
        calls.append(url)
        if problem == "timeout":
            raise requests.Timeout(SECRET)
        return provider_response(key, q["nonce"], problem)

    def keys(client):
        return provider_keys(key, client, problem)

    monkeypatch.setattr(requests.Session, "request", token)
    monkeypatch.setattr(jwt.PyJWKClient, "fetch_data", keys)
    query = {"state": q["state"], "code": "stub-code"}
    r = c.get(CALLBACK, query)
    assert SECRET.encode() not in r.content and b"unused-token" not in r.content
    assert c.get("/auth/google/status").json()["pending"] is None
    assert c.get(CALLBACK, query).status_code == 400 and len(calls) == 1
    if problem == "success":
        assert r.status_code == 200 and me(c)["email"] == "person@example.test"
        from django.contrib.sessions.backends.db import SessionStore

        (credential,) = [
            v.value
            for k, v in c.cookies.items()
            if k.startswith(settings.AUTH_COOKIE_PREFIX)
        ]
        assert credential != before
        assert SocialAccount.objects.get().uid == "synthetic-user"
        assert not SocialToken.objects.exists()
        assert "unused-token" not in str(dict(SessionStore(credential)))
        assert post(c, "logout").status_code == 200 and not me(c)["email"]
    else:
        assert r.status_code == 400 and not me(c)["email"]
        assert not User.objects.exists()


def test_cancel_or_replace(acceptance):
    c = acceptance
    first, old = begin(c)
    second, new = begin(c)
    assert old != new
    assert post(c, "google/cancel", attempt=old).status_code == 409
    assert c.get(CALLBACK, {"state": first["state"], "code": "old"}).status_code == 400
    assert c.get("/auth/google/status").json() == {"pending": new}
    assert post(c, "google/cancel", attempt=new).status_code == 200
    assert (
        c.get(CALLBACK, {"state": second["state"], "code": "late"}).status_code == 400
    )
    third, _ = begin(c)
    assert (
        c.get(CALLBACK, {"state": third["state"], "error": "access_denied"}).status_code
        == 400
    )
    assert c.get("/auth/google/status").json() == {"pending": None}


def test_cancel_during_exchange(acceptance, monkeypatch, settings):
    from accounts import google

    c = acceptance
    q, attempt = begin(c)
    other = Client(enforce_csrf_checks=True, HTTP_HOST=HOST)
    other.cookies = c.cookies.copy()

    def delayed(*args):
        assert other.get("/auth/google/status").json() == {"pending": attempt}
        assert (
            other.get(CALLBACK, {"code": "test", "state": q["state"]}).status_code
            == 400
        )
        assert post(other, "google/cancel", attempt=attempt).status_code == 200
        return dict(sub="cancelled", email="ignored@example.test")

    monkeypatch.setattr(google, "exchange", delayed)
    r = c.get(CALLBACK, {"code": "test", "state": q["state"]})
    assert r.status_code == 400 and not me(c)["email"]
    assert not User.objects.exists()


def run_browser(settings, script, *args):
    from threading import Thread

    from django.core.wsgi import get_wsgi_application
    from login import PreviewHandler, ThreadedWSGIServer

    with ThreadedWSGIServer(("127.0.0.1", 0), PreviewHandler) as server:
        settings.LOCAL_PORT = server.server_port
        server.set_app(get_wsgi_application())
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            subprocess.run(
                [
                    "node",
                    str(APP / "tests" / script),
                    str(server.server_port),
                    *args,
                ],
                check=True,
                timeout=60,
            )
        finally:
            server.shutdown()
            thread.join()


@pytest.mark.skipif(
    not os.environ.get("SEALCRAFT_FIREFOX"),
    reason="Requires Firefox and playwright-core",
)
@pytest.mark.parametrize("delivery", [False, True])
@pytest.mark.django_db(transaction=True)
def test_signin_browser(settings, monkeypatch, delivery):
    from allauth.account.adapter import DefaultAccountAdapter

    sent = []

    def capture(self, template, address, context):
        sent.append(address)

    settings.EMAIL_ENABLED = delivery
    settings.EMAIL_BACKEND = "accounts.smtp.SignInBackend"
    monkeypatch.setattr(
        DefaultAccountAdapter, "generate_login_code", lambda self: "384159"
    )
    monkeypatch.setattr(DefaultAccountAdapter, "send_mail", capture)
    run_browser(settings, "browser_signin.cjs", "email" if delivery else "disabled")
    assert sent == (["demo@example.test"] if delivery else [])


@pytest.mark.skipif(
    not os.environ.get("SEALCRAFT_FIREFOX"),
    reason="Requires Firefox and playwright-core",
)
@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize(
    "scenario",
    [
        "normal",
        "cancel-failure",
        "during-start",
        "completion-wins",
        "combined",
        "combined-retry",
    ],
)
def test_google_browser(acceptance, key, settings, monkeypatch, scenario):
    calls = []

    def token(self, method, url, **kwargs):
        assert method.upper() == "POST" and url == "https://oauth2.googleapis.com/token"
        code = kwargs["data"]["code"]
        assert code.startswith("stub-")
        calls.append(url)
        return provider_response(key, code.removeprefix("stub-"))

    monkeypatch.setattr(requests.Session, "request", token)
    monkeypatch.setattr(
        jwt.PyJWKClient, "fetch_data", lambda client: provider_keys(key, client)
    )
    delivered = []
    if scenario.startswith("combined"):
        from allauth.account.adapter import DefaultAccountAdapter

        settings.EMAIL_ENABLED = True
        settings.EMAIL_BACKEND = "accounts.smtp.SignInBackend"
        monkeypatch.setattr(
            DefaultAccountAdapter, "generate_login_code", lambda self: "385721"
        )
        monkeypatch.setattr(
            DefaultAccountAdapter,
            "send_mail",
            lambda self, template, email, ctx: delivered.append(email),
        )
    run_browser(settings, "browser_google.cjs", scenario)
    if scenario == "combined":
        assert len(calls) == 1
        assert delivered == ["email@example.test"]
        assert set(User.objects.values_list("email", flat=True)) == {
            "email@example.test",
            "person@example.test",
        }
        assert SocialAccount.objects.get().user.email == "person@example.test"
    elif scenario in ("normal", "completion-wins"):
        assert len(calls) == 1
        assert User.objects.get().email == "person@example.test"
    else:
        assert not calls
        assert not User.objects.exists()
    assert not SocialToken.objects.exists()


def test_old_cookie_poll_does_not_clear_login(acceptance, settings):
    from django.contrib.sessions.models import Session

    c = acceptance
    begin(c)
    Session.objects.filter(session_key=pending_key(c)).delete()
    response = c.get("/auth/google/status")
    assert response.status_code == 409
    assert not any(k.startswith(settings.AUTH_COOKIE_PREFIX) for k in response.cookies)


def test_reject_ambiguous_or_expired_callback(acceptance, monkeypatch):
    c = acceptance
    q, _ = begin(c)
    assert (
        c.get(CALLBACK, {"state": [q["state"], q["state"]], "code": "bad"}).status_code
        == 400
    )
    assert (
        c.get(CALLBACK, {"state": q["state"], "code": ["first", "second"]}).status_code
        == 400
    )
    q, _ = begin(c)
    now = time.time()
    monkeypatch.setattr(time, "time", lambda: now + 601)
    assert c.get("/auth/google/status").json() == {"pending": None}
    assert c.get(CALLBACK, {"state": q["state"], "code": "bad"}).status_code == 400
    assert not User.objects.exists()


def test_cancel_still_applies_when_pending_becomes_exchanging(acceptance, rf, settings):
    from django.contrib.sessions.backends.db import SessionStore
    from accounts import google

    c = acceptance
    _, attempt = begin(c)
    request = rf.post("/auth/google/cancel", {"attempt": attempt})
    key = pending_key(c)
    request.session = SessionStore(key)
    flow = request.session["google"]
    # Simulate a callback consuming state between the request read and its lock.
    other = SessionStore(key)
    other["google"] = {"attempt": attempt, "at": flow["at"]}
    other.save()
    assert google.cancel(request).status_code == 200
    assert "google" not in SessionStore(key)


def test_launcher_requires_fixed_port_and_explicit_flag(preview_dir):
    args = [
        sys.executable,
        "-B",
        str(APP / "login.py"),
        "--local-dir",
        str(preview_dir),
    ]
    env = {
        "SEALCRAFT_GOOGLE_ID": CLIENT,
        "SEALCRAFT_GOOGLE_SECRET": SECRET,
        "SEALCRAFT_LOGIN_MODE": "google-acceptance",
    }
    for flags, error in [
        ([], b"Live providers are disabled"),
        (["--google-acceptance"], b"explicit port"),
    ]:
        result = subprocess.run(args + flags, env=env, capture_output=True, timeout=8)
        assert result.returncode and error in result.stderr
        assert SECRET.encode() not in result.stdout + result.stderr
    assert not list(preview_dir.glob("*.sqlite"))


def test_unconfigured_server_has_no_sign_in(monkeypatch):
    from allauth.account.adapter import DefaultAccountAdapter

    def blocked(*args, **kwargs):
        pytest.fail("Unconfigured server attempted delivery")

    monkeypatch.setattr(DefaultAccountAdapter, "send_mail", blocked)
    c = Client(enforce_csrf_checks=True, HTTP_HOST=HOST)
    info = me(c)
    assert info["providers"] == {"email": False, "google": False}
    assert "local" not in info
    assert c.get("/auth/mock-google").status_code == 404
    assert post(c, "mock-google").status_code == 404
    for endpoint in ("email", "verify", "google", "google/cancel"):
        assert post(c, endpoint, email="unused@example.test").status_code == 503
    for endpoint in ("google/callback", "google/status"):
        assert c.get("/auth/" + endpoint).status_code == 503
    assert not User.objects.exists()


def test_email_proof_only_goes_to_mail_adapter(settings, monkeypatch):
    from allauth.account.adapter import DefaultAccountAdapter

    delivered = []

    def capture(self, template, address, context):
        delivered.append(context["code"])

    settings.EMAIL_ENABLED = True
    settings.EMAIL_BACKEND = "accounts.smtp.SignInBackend"
    monkeypatch.setattr(DefaultAccountAdapter, "send_mail", capture)
    c = Client(enforce_csrf_checks=True, HTTP_HOST=HOST)
    response = post(c, "email", email="mail@example.test")
    assert response.status_code == 200 and set(response.json()) == {"challenge"}
    assert len(delivered) == 1
    assert (
        post(
            c,
            "verify",
            email="mail@example.test",
            code=delivered[0],
            challenge=response.json()["challenge"],
        ).status_code
        == 200
    )


def test_no_simulated_provider_route():
    from django.urls import Resolver404, resolve

    with pytest.raises(Resolver404):
        resolve("/auth/mock-google")


@pytest.mark.parametrize("target", ["directory", "database"])
def test_google_only_requires_private_storage(preview_dir, target):
    path = preview_dir
    if target == "database":
        path = preview_dir / "google-acceptance.sqlite"
        path.touch()
    path.chmod(0o755 if target == "directory" else 0o644)
    assert configure(preview_dir).returncode != 0
    path.chmod(0o700 if target == "directory" else 0o600)
    assert configure(preview_dir).returncode == 0


@pytest.mark.skipif(
    not os.environ.get("SEALCRAFT_CHROMIUM"),
    reason="Requires Chromium and playwright-core",
)
@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize(
    "scenario",
    [
        "order",
        "recovery",
        "postlogout-email-notify",
        "postlogout-email-quiet",
        "postlogout-google-notify",
        "postlogout-google-quiet",
    ],
)
def test_browser_header_order(acceptance, settings, monkeypatch, scenario):
    from threading import Event
    from accounts import google
    from allauth.account.adapter import DefaultAccountAdapter
    from django.core import wsgi

    settings.EMAIL_ENABLED = True
    settings.EMAIL_BACKEND = "accounts.smtp.SignInBackend"
    monkeypatch.setattr(
        DefaultAccountAdapter, "generate_login_code", lambda self: "385721"
    )
    monkeypatch.setattr(DefaultAccountAdapter, "send_mail", lambda *args: None)
    monkeypatch.setattr(
        google,
        "exchange",
        lambda *args: {"sub": "synthetic", "email": "google@example.test"},
    )
    app = wsgi.get_wsgi_application()
    held, release = Event(), Event()

    def gated(environ, start_response):
        # Hold Django's complete response before wsgiref sends any headers.
        path = environ["PATH_INFO"]
        if path in ("/auth/wait", "/auth/release"):
            if path == "/auth/wait":
                assert held.wait(8)
            else:
                release.set()
            start_response("200 OK", [("Content-Type", "text/plain")])
            return [b"ok"]
        response = app(environ, start_response)
        if environ.get("HTTP_X_HOLD") == "yes":
            held.set()
            assert release.wait(30)
            held.clear()
            release.clear()
        return response

    monkeypatch.setattr(wsgi, "get_wsgi_application", lambda: gated)
    run_browser(settings, "browser_header_order.cjs", scenario)
