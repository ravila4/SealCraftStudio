"""Deployment boundary tests without Railway or a live HTTP listener."""

from io import BytesIO
from unittest.mock import patch
from wsgiref.util import setup_testing_defaults

import pytest

import railway_app


def request(app, path="/", host="studio.example.org", method="GET", **headers):
    environ = {}
    setup_testing_defaults(environ)
    environ.update(PATH_INFO=path, HTTP_HOST=host, REQUEST_METHOD=method, **headers)
    response = {}

    def start(status, response_headers):
        response.update(status=int(status.split()[0]), headers=dict(response_headers))

    response["body"] = b"".join(app(environ, start))
    return response


@pytest.fixture
def application(tmp_path, monkeypatch):
    volume = tmp_path / "volume"
    root = volume / "library" / "v1" / "payload"
    root.mkdir(parents=True)
    monkeypatch.setenv("RAILWAY_VOLUME_MOUNT_PATH", str(volume))
    monkeypatch.setenv("SEALCRAFT_DATA_ROOT", str(root))
    monkeypatch.setenv("SEALCRAFT_HOST", "studio.example.org")
    monkeypatch.setattr(railway_app.library, "DATA_ROOT", root)
    with patch.object(railway_app, "verify") as verify:
        app = railway_app.create_application()
        verify.assert_called_once_with(root)
    return app


def test_public_host_serves_studio(application):
    response = request(application)
    assert response["status"] == 200
    assert b"SealCraft" in response["body"]
    assert response["headers"]["X-Content-Type-Options"] == "nosniff"


def test_healthcheck_host_is_only_allowed_on_healthcheck(application):
    assert request(application, "/healthz", "healthcheck.railway.app")["status"] == 200
    assert request(application, "/", "healthcheck.railway.app")["status"] == 403


def test_unknown_host_is_rejected(application):
    assert request(application, host="other.example.org")["status"] == 403


def test_cross_origin_upload_is_rejected(application):
    response = request(
        application,
        "/api/cff-outline",
        method="POST",
        HTTP_ORIGIN="https://other.example.org",
    )
    assert response["status"] == 403


def test_same_origin_upload_reaches_existing_validation(application):
    response = request(
        application,
        "/api/cff-outline",
        method="POST",
        HTTP_ORIGIN="https://studio.example.org",
        CONTENT_TYPE="application/octet-stream",
        CONTENT_LENGTH="0",
        **{"wsgi.input": BytesIO()},
    )
    assert response["status"] == 400
    assert b"cff_unavailable" in response["body"]


def test_accounts_are_unavailable(application):
    assert request(application, "/auth/session")["status"] == 404
    assert request(application, "/seals/")["status"] == 404


def test_startup_requires_library_on_mounted_volume(tmp_path, monkeypatch):
    root = tmp_path / "outside"
    root.mkdir()
    monkeypatch.setenv("RAILWAY_VOLUME_MOUNT_PATH", str(tmp_path / "volume"))
    monkeypatch.setenv("SEALCRAFT_DATA_ROOT", str(root))
    monkeypatch.setenv("SEALCRAFT_HOST", "studio.example.org")
    monkeypatch.setattr(railway_app.library, "DATA_ROOT", root)
    with patch.object(railway_app, "verify") as verify:
        with pytest.raises(ValueError, match="volume"):
            railway_app.create_application()
        verify.assert_not_called()


def test_startup_rejects_unverified_release(tmp_path, monkeypatch):
    root = tmp_path / "volume"
    root.mkdir()
    monkeypatch.setenv("RAILWAY_VOLUME_MOUNT_PATH", str(root))
    monkeypatch.setenv("SEALCRAFT_DATA_ROOT", str(root))
    monkeypatch.setenv("SEALCRAFT_HOST", "studio.example.org")
    monkeypatch.setattr(railway_app.library, "DATA_ROOT", root)
    with pytest.raises(OSError):
        railway_app.create_application()


def test_hosted_startup_requires_explicit_library(tmp_path, monkeypatch):
    monkeypatch.setenv("SEALCRAFT_LOGIN_MODE", "hosted-test")
    monkeypatch.setenv("SEALCRAFT_HOST", "studio.example.org")
    monkeypatch.setenv("RAILWAY_VOLUME_MOUNT_PATH", str(tmp_path))
    monkeypatch.delenv("SEALCRAFT_DATA_ROOT", raising=False)
    monkeypatch.delenv("SEALCRAFT_ACCOUNT_DB", raising=False)
    with pytest.raises(ValueError, match="SEALCRAFT_DATA_ROOT"):
        railway_app.create_application()


@pytest.mark.parametrize("check", ["throttle", "connections"])
def test_hosted_login_uses_persistent_database_and_https(tmp_path, check):
    import os
    import subprocess
    import sys
    from pathlib import Path

    env = {
        **os.environ,
        "DJANGO_SETTINGS_MODULE": "accounts.settings",
        "SEALCRAFT_LOCAL_LOGIN": "0",
        "SEALCRAFT_LOGIN_MODE": "hosted-test",
        "SEALCRAFT_HOST": "studio.example.org",
        "RAILWAY_VOLUME_MOUNT_PATH": str(tmp_path),
        "SEALCRAFT_ACCOUNT_DB": str(tmp_path / "accounts.sqlite"),
        "SEALCRAFT_SECRET_KEY": "fixture-only",
        "SEALCRAFT_GOOGLE_ID": "fixture-id",
        "SEALCRAFT_GOOGLE_SECRET": "fixture-only",
        "SEALCRAFT_SMTP_HOST": "smtp.example.org",
        "SEALCRAFT_SMTP_PORT": "465",
        "SEALCRAFT_SMTP_SECURITY": "implicit-tls",
        "SEALCRAFT_SMTP_USER": "fixture-user",
        "SEALCRAFT_SMTP_PASSWORD": "fixture-only",
        "SEALCRAFT_SENDER": "signin@example.org",
        "SEALCRAFT_TEST_EMAIL": "tester@example.org",
    }
    release = tmp_path / "payload"
    release.mkdir()
    env["SEALCRAFT_DATA_ROOT"] = str(release)
    env.pop("SEALLIB_DATA_ROOT", None)
    subprocess.run(
        [
            sys.executable,
            "-c",
            """
from io import BytesIO
from http.cookies import SimpleCookie
from urllib.parse import parse_qs, urlencode, urlsplit
from pathlib import Path
from wsgiref.util import setup_testing_defaults
import json
import os
import sys
from unittest.mock import patch
from django.db import connections
from django.test import override_settings
from railway_app import create_application

with patch('railway_app.verify'):
    app = create_application()
if sys.argv[1] == 'connections':
    assert all(db.connection is None for db in connections.all(initialized_only=True))
    sys.exit(0)
from django.contrib.sessions.models import Session

def get(path, secure=True, **overrides):
    env = {}
    setup_testing_defaults(env)
    env.update(PATH_INFO=path, HTTP_HOST='studio.example.org')
    if secure:
        env.update(HTTP_X_FORWARDED_PROTO='https', HTTP_X_REAL_IP='192.0.2.1')
    env.update(overrides)
    result = []
    body = b''.join(app(env, lambda status, headers: result.append((status, headers))))
    return *result[0], body

assert get('/auth/session', False)[0].startswith('403 ')
status, headers, body = get('/auth/session')
assert status == '200 OK', status
assert json.loads(body)['providers'] == {'email': True, 'google': True}
assert any(key.lower() == 'set-cookie' and 'Secure' in value for key, value in headers)
assert get('/seals/')[0].startswith('401 ')
assert Path(os.environ['SEALCRAFT_ACCOUNT_DB']).is_file()
cookies = SimpleCookie()
for key, value in headers:
    if key.lower() == 'set-cookie':
        cookies.load(value)
cookie_header = '; '.join(f'{key}={value.value}' for key, value in cookies.items())
def post(path, form, origin='https://studio.example.org'):
    body = urlencode(form).encode()
    return get(path, REQUEST_METHOD='POST', HTTP_ORIGIN=origin,
               HTTP_COOKIE=cookie_header, CONTENT_LENGTH=str(len(body)),
               CONTENT_TYPE='application/x-www-form-urlencoded',
               **{'wsgi.input': BytesIO(body)})
csrf = json.loads(body)['csrf']
with override_settings(ACCOUNT_RATE_LIMITS={'session_bootstrap': '4/m/key,2/m/ip'}):
    # The first bootstrap consumed one slot under the default configuration.
    for _ in range(2):
        assert get('/auth/session')[0] == '200 OK'
    count = Session.objects.count()
    assert get('/auth/session')[0].startswith('429 ')
    assert Session.objects.count() == count
    assert get('/auth/session', HTTP_X_REAL_IP='192.0.2.2')[0] == '200 OK'
    count = Session.objects.count()
    assert get('/auth/session', HTTP_X_REAL_IP='192.0.2.3')[0].startswith('429 ')
    assert Session.objects.count() == count
    assert get('/auth/session', HTTP_COOKIE=cookie_header)[0] == '200 OK'
    assert Session.objects.count() == count
assert post('/auth/google', {'csrfmiddlewaretoken': csrf}, 'https://other.example')[0].startswith('403 ')
status, _, body = post('/auth/google', {'csrfmiddlewaretoken': csrf})
assert status == '200 OK', status
assert parse_qs(urlsplit(json.loads(body)['url']).query)['redirect_uri'] == [
    'https://studio.example.org/auth/google/callback'
]
assert post('/auth/email', {'csrfmiddlewaretoken': csrf, 'email': 'other@example.org'})[0].startswith('403 ')
with patch('accounts.views.EmailChallenge.send') as send:
    assert post('/auth/email', {'csrfmiddlewaretoken': csrf, 'email': 'tester@example.org'})[0] == '200 OK'
    send.assert_called_once()
""",
            check,
        ],
        env=env,
        cwd=Path(__file__).resolve().parents[1],
        check=True,
        timeout=15,
    )
