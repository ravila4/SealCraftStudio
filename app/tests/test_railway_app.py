"""Deployment boundary tests without Railway or a live HTTP listener."""

from io import BytesIO
from pathlib import Path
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


def make_public_release(tmp_path, volume):
    import json
    from library_release import build
    from test_private_library import make_data

    data = make_data(tmp_path / "input")
    review = tmp_path / "review.json"
    review.write_text(
        json.dumps(
            {
                source: {
                    "rights": rights,
                    "approval": "fixture only",
                    "notice": "synthetic fixture",
                }
                for source, rights in (
                    ("codh-fixture", "fixture terms"),
                    ("whole-fixture", "Unverified"),
                )
            }
        )
    )
    return build(data, review, volume, "v1", "fixture")


def test_startup_only_checks_fixed_release_paths(tmp_path, monkeypatch):
    volume = tmp_path / "volume"
    volume.mkdir()
    root = make_public_release(tmp_path, volume)
    monkeypatch.setenv("RAILWAY_VOLUME_MOUNT_PATH", str(volume))
    monkeypatch.setenv("SEALCRAFT_DATA_ROOT", str(root))
    monkeypatch.setenv("SEALCRAFT_HOST", "studio.example.org")
    monkeypatch.setattr(railway_app.library, "DATA_ROOT", root)

    with (
        patch.object(Path, "rglob", side_effect=AssertionError("recursive walk")),
        patch("hashlib.file_digest", side_effect=AssertionError("file hashing")),
        patch("library_release.check_database", side_effect=AssertionError("integrity scan")),
        patch("library_release.references", side_effect=AssertionError("catalog scan")),
    ):
        app = railway_app.create_application()
        assert request(app, "/healthz", "healthcheck.railway.app")["status"] == 200


@pytest.fixture
def application(tmp_path, monkeypatch):
    volume = tmp_path / "volume"
    volume.mkdir()
    root = make_public_release(tmp_path, volume)
    monkeypatch.setenv("RAILWAY_VOLUME_MOUNT_PATH", str(volume))
    monkeypatch.setenv("SEALCRAFT_DATA_ROOT", str(root))
    monkeypatch.setenv("SEALCRAFT_HOST", "studio.example.org")
    monkeypatch.setattr(railway_app.library, "DATA_ROOT", root)
    return railway_app.create_application()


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
    with pytest.raises(ValueError, match="volume"):
        railway_app.create_application()


def test_startup_requires_public_release_marker(tmp_path, monkeypatch):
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


@pytest.mark.parametrize(
    "mode,digest",
    [
        ("private-test", None),
        ("private-test", "invalid"),
        ("hosted-test", "0" * 64),
        ("production", "0" * 64),
    ],
)
def test_gate_configuration_fails_closed(tmp_path, monkeypatch, mode, digest):
    monkeypatch.setenv("SEALCRAFT_HOST", "studio.example.org")
    monkeypatch.setenv("RAILWAY_VOLUME_MOUNT_PATH", str(tmp_path))
    monkeypatch.setenv("SEALCRAFT_LOGIN_MODE", mode)
    if digest is None:
        monkeypatch.delenv("SEALCRAFT_PRIVATE_GATE_SHA256", raising=False)
    else:
        monkeypatch.setenv("SEALCRAFT_PRIVATE_GATE_SHA256", digest)
    with pytest.raises(ValueError, match="gate"):
        railway_app.create_application()


@pytest.mark.parametrize(
    "mode,pin,error",
    [
        ("private-test", None, "manifest digest"),
        ("private-test", "bad", "manifest digest"),
        ("private-test", "0" * 64, "private-test-manifest"),
        ("hosted-test", "0" * 64, "requires private-test"),
        ("disabled", "0" * 64, "requires private-test"),
        ("production", "0" * 64, "requires private-test"),
        ("production", None, "/manifest.json"),
    ],
)
def test_startup_requires_correct_private_payload_configuration(
    tmp_path, monkeypatch, mode, pin, error
):
    monkeypatch.setenv("SEALCRAFT_HOST", "studio.example.org")
    monkeypatch.setenv("RAILWAY_VOLUME_MOUNT_PATH", str(tmp_path))
    monkeypatch.setenv("SEALCRAFT_DATA_ROOT", str(tmp_path))
    monkeypatch.setenv("SEALCRAFT_LOGIN_MODE", mode)
    monkeypatch.setattr(railway_app.library, "DATA_ROOT", tmp_path)
    monkeypatch.delenv("SEALCRAFT_PRIVATE_GATE_SHA256", raising=False)
    monkeypatch.delenv("SEALCRAFT_PRIVATE_MANIFEST_SHA256", raising=False)
    if mode == "private-test":
        monkeypatch.setenv("SEALCRAFT_PRIVATE_GATE_SHA256", "0" * 64)
    if pin is not None:
        monkeypatch.setenv("SEALCRAFT_PRIVATE_MANIFEST_SHA256", pin)
    with pytest.raises((OSError, ValueError), match=error):
        railway_app.create_application()


def test_production_rejects_private_payload(tmp_path, monkeypatch):
    from private_library import build
    from test_private_library import make_data

    output = tmp_path / "volume"
    output.mkdir()
    payload = build(make_data(tmp_path / "input"), output, "fixture", "fixture")
    monkeypatch.setenv("SEALCRAFT_HOST", "sealcraft.studio")
    monkeypatch.setenv("RAILWAY_VOLUME_MOUNT_PATH", str(output))
    monkeypatch.setenv("SEALCRAFT_DATA_ROOT", str(payload))
    monkeypatch.setenv("SEALCRAFT_LOGIN_MODE", "production")
    monkeypatch.delenv("SEALCRAFT_PRIVATE_GATE_SHA256", raising=False)
    monkeypatch.delenv("SEALCRAFT_PRIVATE_MANIFEST_SHA256", raising=False)
    monkeypatch.setattr(railway_app.library, "DATA_ROOT", payload)

    with pytest.raises(FileNotFoundError, match="/manifest.json"):
        railway_app.create_application()


@pytest.mark.parametrize(
    "relative",
    [
        "manifest.json",
        "rights-review.json",
        "compatibility.json",
        "catalog/slice.sqlite",
        "corpus",
        "crops",
        "web/source-forms-pilot.js",
    ],
)
def test_startup_rejects_symlinked_release_path(tmp_path, monkeypatch, relative):
    volume = tmp_path / "volume"
    volume.mkdir()
    root = make_public_release(tmp_path, volume)
    path = root / relative
    outside = tmp_path / "outside"
    path.rename(outside)
    path.symlink_to(outside, target_is_directory=outside.is_dir())
    monkeypatch.setenv("RAILWAY_VOLUME_MOUNT_PATH", str(volume))
    monkeypatch.setenv("SEALCRAFT_DATA_ROOT", str(root))
    monkeypatch.setenv("SEALCRAFT_HOST", "studio.example.org")
    monkeypatch.setattr(railway_app.library, "DATA_ROOT", root)

    with pytest.raises(ValueError, match="[Ss]ymlink"):
        railway_app.create_application()


@pytest.mark.parametrize("check", ["throttle", "connections", "private", "production"])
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
    env.pop("SEALLIB_DATA_ROOT", None)
    if check == "private":
        from hashlib import sha256
        import private_library
        from test_private_library import make_data, pin

        release = private_library.build(
            make_data(tmp_path / "input"), tmp_path, "v1", "fixture"
        )
        env["SEALCRAFT_PRIVATE_MANIFEST_SHA256"] = pin(release)
        env["SEALCRAFT_LOGIN_MODE"] = "private-test"
        env["SEALCRAFT_PRIVATE_GATE_SHA256"] = sha256(b"1" * 64).hexdigest()
    elif check == "production":
        release = make_public_release(tmp_path, tmp_path)
        env["SEALCRAFT_LOGIN_MODE"] = "production"
        env["SEALCRAFT_HOST"] = "sealcraft.studio"
        env.pop("SEALCRAFT_TEST_EMAIL", None)
        env.pop("SEALCRAFT_PRIVATE_GATE_SHA256", None)
        env.pop("SEALCRAFT_PRIVATE_MANIFEST_SHA256", None)
    else:
        release = make_public_release(tmp_path, tmp_path)
    env["SEALCRAFT_DATA_ROOT"] = str(release)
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

original_open = Path.open
def reject_manifest_read(path, *args, **kwargs):
    if path.name in ('manifest.json', 'private-test-manifest.json'):
        raise AssertionError('release manifest read during startup')
    return original_open(path, *args, **kwargs)

with (
    patch.object(Path, 'open', reject_manifest_read),
    patch.object(Path, 'rglob', side_effect=AssertionError('recursive walk')),
    patch('hashlib.file_digest', side_effect=AssertionError('file hashing')),
    patch('library_release.check_database', side_effect=AssertionError('integrity scan')),
    patch('library_release.references', side_effect=AssertionError('catalog scan')),
):
    app = create_application()
if sys.argv[1] == 'connections':
    assert all(db.connection is None for db in connections.all(initialized_only=True))
    sys.exit(0)
from django.contrib.sessions.models import Session

HOST = os.environ['SEALCRAFT_HOST']
ORIGIN = 'https://' + HOST

def get(path, secure=True, **overrides):
    env = {}
    setup_testing_defaults(env)
    env.update(PATH_INFO=path, HTTP_HOST=HOST)
    if secure:
        env.update(HTTP_X_FORWARDED_PROTO='https', HTTP_X_REAL_IP='192.0.2.1')
    env.update(overrides)
    result = []
    body = b''.join(app(env, lambda status, headers: result.append((status, headers))))
    return *result[0], body

def submit(path, form, origin=ORIGIN, **headers):
    body = urlencode(form).encode()
    return get(path, REQUEST_METHOD='POST', HTTP_ORIGIN=origin,
               CONTENT_LENGTH=str(len(body)),
               CONTENT_TYPE='application/x-www-form-urlencoded',
               **{'wsgi.input': BytesIO(body)}, **headers)

def cookies_from(headers):
    cookies = SimpleCookie()
    for key, value in headers:
        if key.lower() == 'set-cookie':
            cookies.load(value)
    return cookies

def cookie_string(cookies):
    return '; '.join(f'{key}={value.value}' for key, value in cookies.items())

def current_email(browser, headers):
    cookies = SimpleCookie(browser)
    cookies.update(cookies_from(headers))
    status, _, body = get('/auth/session', HTTP_COOKIE=cookie_string(cookies))
    assert status == '200 OK'
    return json.loads(body)['email']

if sys.argv[1] == 'production':
    import subprocess
    from uuid import uuid4

    for path in ('/', '/privacy.html', '/api/catalog', '/api/media', '/auth/session'):
        assert get(path, False)[0].startswith('403 '), path
        assert get(path, HTTP_X_REAL_IP='invalid')[0].startswith('403 '), path
    assert get('/', HTTP_HOST='other.example.org')[0].startswith('403 ')
    assert get('/healthz', False, HTTP_HOST='healthcheck.railway.app')[0] == '200 OK'
    assert get('/_acceptance')[0].startswith('404 ')
    assert get('/privacy.html', HTTP_HOST='other.example.org')[0].startswith('403 ')
    status, headers, body = get('/privacy.html')
    assert status == '200 OK', (status, body)
    assert dict(headers)['Content-Type'].startswith('text/html')
    assert not cookies_from(headers)
    assert b'<h1>SealCraft Studio privacy notice</h1>' in body
    home = get('/')[2]
    assert b'SealCraft' in home
    assert b'<a href="privacy.html">Privacy notice</a>' in home
    for query, key in (('reading=王', 'form'), ('kind=impressions&reading=王', 'whole:1')):
        status, _, body = get('/api/catalog', QUERY_STRING=query)
        assert status == '200 OK', body
        assert [item['key'] for item in json.loads(body)['items']] == [key]
    assert get('/seals/')[0].startswith('401 ')

    def anonymous():
        status, headers, body = get('/auth/session')
        assert status == '200 OK', body
        session = json.loads(body)
        assert session['providers'] == {'email': True, 'google': True}
        assert session['email'] is None
        assert dict(headers)['Strict-Transport-Security'] == 'max-age=31536000'
        cookies = cookies_from(headers)
        assert cookies
        assert all(c['secure'] and c['httponly'] and c['samesite'] == 'Lax'
                   for c in cookies.values())
        return cookies, session['csrf']

    def email_login(email):
        cookies, csrf = anonymous()
        form = {'csrfmiddlewaretoken': csrf, 'email': email}
        browser = cookie_string(cookies)
        assert submit('/auth/email', form, 'https://outside.example', HTTP_COOKIE=browser)[0].startswith('403 ')
        with patch('allauth.account.adapter.DefaultAccountAdapter.generate_login_code',
                   return_value='246802'), patch('accounts.smtp.SignInBackend.send_messages',
                                                 return_value=1) as deliver:
            status, _, body = submit('/auth/email', form, HTTP_COOKIE=browser)
            assert status == '200 OK', (status, body)
            deliver.assert_called_once()
        form.update(code='246802', challenge=json.loads(body)['challenge'])
        status, headers, body = submit('/auth/verify', form, HTTP_COOKIE=browser)
        assert status == '200 OK', (status, body)
        cookies.update(cookies_from(headers))
        return cookies

    first = email_login('first@example.org')
    second = email_login('second@example.org')
    google, csrf = anonymous()
    status, _, body = submit('/auth/google', {'csrfmiddlewaretoken': csrf},
                             HTTP_COOKIE=cookie_string(google))
    assert status == '200 OK', body
    params = parse_qs(urlsplit(json.loads(body)['url']).query)
    assert params['redirect_uri'] == ['https://sealcraft.studio/auth/google/callback']
    with patch('accounts.google.exchange', return_value={
        'sub': 'fixture-google', 'email': 'google@example.org',
    }):
        status, headers, body = get('/auth/google/callback', HTTP_COOKIE=cookie_string(google),
                                     QUERY_STRING=urlencode({'state': params['state'][0],
                                                             'code': 'fixture-code'}))
        assert status == '200 OK', body
        assert dict(headers)['Referrer-Policy'] == 'no-referrer'
        google.update(cookies_from(headers))

    def identity(cookies, email):
        browser = cookie_string(cookies)
        status, _, body = get('/auth/session', HTTP_COOKIE=browser)
        assert status == '200 OK', body
        session = json.loads(body)
        assert session['email'] == email
        return {'HTTP_COOKIE': browser, 'HTTP_X_CSRFTOKEN': session['csrf'],
                'HTTP_X_SEAL_SESSION': session['sealSession']}

    first = identity(first, 'first@example.org')
    second = identity(second, 'second@example.org')
    google = identity(google, 'google@example.org')
    document = subprocess.check_output(
        ['node', '-e', "const C=require('./creator'), D=require('./design-file');"
         "process.stdout.write(D.encode(C.create([],'王'),[]));"],
        cwd='web', text=True, timeout=10,
    )
    design = {'title': 'Fixture design', 'englishName': '', 'chineseName': '',
              'description': '', 'status': 'draft', 'document': document}

    def save(path, form, auth):
        raw = json.dumps(form).encode()
        return get(path, REQUEST_METHOD='POST', HTTP_ORIGIN=ORIGIN, **auth,
                   HTTP_IDEMPOTENCY_KEY=str(uuid4()), CONTENT_TYPE='application/json',
                   CONTENT_LENGTH=str(len(raw)), **{'wsgi.input': BytesIO(raw)})

    assert save('/seals/', design, {**first, 'HTTP_X_CSRFTOKEN': ''})[0].startswith('403 ')
    status, _, body = save('/seals/', design, first)
    assert status.startswith('201 '), (status, body)
    path = '/seals/' + json.loads(body)['id']
    assert json.loads(get(path, **first)[2])['document'] == document
    for other in (second, google):
        assert json.loads(get('/seals/', **other)[2])['items'] == []
        assert get(path, **other)[0].startswith('404 ')
        assert save(path, {**design, 'revision': 1}, other)[0].startswith('404 ')
    status, _, body = save(path, {**design, 'revision': 1, 'title': 'Updated'}, first)
    assert status == '200 OK' and json.loads(body)['revision'] == 2
    assert json.loads(get(path, **first)[2])['title'] == 'Updated'
    with override_settings(ACCOUNT_RATE_LIMITS={'session_bootstrap': '1/m/ip'}):
        ip = '192.0.2.77'
        assert get('/auth/session', HTTP_X_REAL_IP=ip)[0] == '200 OK'
        count = Session.objects.count()
        assert get('/auth/session', HTTP_X_REAL_IP=ip)[0].startswith('429 ')
        assert Session.objects.count() == count
    sys.exit(0)

gate_cookie = ''
if sys.argv[1] == 'private':
    for path in ('/', '/healthz', '/api/catalog', '/api/search', '/api/media',
                 '/api/impression-media', '/api/whole', '/source-forms-pilot.js',
                 '/legacy-source-record.js', '/studio.js', '/auth/session',
                 '/auth/google/callback', '/seals/'):
        status, headers, _ = get(path)
        assert status.startswith('403 '), (path, status)
        assert 'no-store' in dict(headers)['Cache-Control']
    assert get('/api/media', HTTP_HOST='alternate.example.org')[0].startswith('403 ')
    assert get('/api/media', HTTP_HOST='healthcheck.railway.app')[0].startswith('403 ')
    assert get('/healthz', False, HTTP_HOST='healthcheck.railway.app')[2] == b'{"status": "ok"}'
    assert get('/healthz', False, HTTP_HOST='healthcheck.railway.app', QUERY_STRING='x')[0].startswith('403 ')
    assert get('/healthz', False, HTTP_HOST='healthcheck.railway.app', REQUEST_METHOD='HEAD')[0].startswith('403 ')
    assert get('/_acceptance', False)[0].startswith('403 ')
    assert get('/_acceptance')[0] == '200 OK'
    assert submit('/_acceptance', {'credential': '1' * 64}, 'https://other.example')[0].startswith('403 ')
    for _ in range(5):
        assert submit('/_acceptance', {'credential': '2' * 64})[0].startswith('403 ')
    assert submit('/_acceptance', {'credential': '1' * 64})[0].startswith('429 ')
    with patch('private_gate.monotonic', return_value=10**12):
        status, headers, _ = submit('/_acceptance', {'credential': '1' * 64})
        assert status.startswith('303 '), status
        cookies = cookies_from(headers)
        gate = cookies['__Host-sealcraft-acceptance']
        assert gate['secure'] and gate['httponly'] and gate['samesite'] == 'Lax'
        assert gate['path'] == '/' and not gate['domain'] and 0 < int(gate['max-age']) <= 3600
        gate_cookie = cookie_string(cookies)
        assert get('/', HTTP_COOKIE=gate_cookie)[0] == '200 OK'
        for path, query, key in (
            ('/api/catalog', 'reading=王', 'form'),
            ('/api/catalog', 'kind=impressions&reading=王', 'whole:1'),
        ):
            status, headers, body = get(path, HTTP_COOKIE=gate_cookie, QUERY_STRING=query)
            assert status == '200 OK', (path, body)
            assert 'no-store' in dict(headers)['Cache-Control']
            assert [item['key'] for item in json.loads(body)['items']] == [key]
        status, headers, body = get('/api/impression-media', HTTP_COOKIE=gate_cookie,
                                    QUERY_STRING='key=1')
        assert status == '200 OK'
        assert dict(headers)['Content-Type'] == 'image/png'
        assert body == (Path(os.environ['SEALCRAFT_DATA_ROOT']) / 'crops/whole.png').read_bytes()
        assert b'<svg ' in get('/api/media', HTTP_COOKIE=gate_cookie,
                               QUERY_STRING='key=form&kind=baseline')[2]
        assert get('/api/whole', HTTP_COOKIE=gate_cookie,
                   QUERY_STRING='key=whole:1')[0] == '200 OK'
        assert get('/source-forms-pilot.js', HTTP_COOKIE=gate_cookie)[2] == b'/* synthetic */'
        assert get('/api/catalog', HTTP_COOKIE=gate_cookie, HTTP_HOST='alternate.example.org')[0].startswith('403 ')
        assert submit('/_acceptance/logout', {}, 'https://other.example', HTTP_COOKIE=gate_cookie)[0].startswith('403 ')
        status, headers, body = get('/auth/session', HTTP_COOKIE=gate_cookie)
        assert status == '200 OK'
        assert 'no-store' in dict(headers)['Cache-Control']
        app_cookies = cookies_from(headers)
        browser = gate_cookie + '; ' + cookie_string(app_cookies)
        assert submit('/auth/google', {}, HTTP_COOKIE=browser)[0].startswith('403 ')
        form = {'csrfmiddlewaretoken': json.loads(body)['csrf']}
        status, _, body = submit('/auth/google', form, HTTP_COOKIE=browser)
        assert status == '200 OK', status
        params = parse_qs(urlsplit(json.loads(body)['url']).query)
        assert params['redirect_uri'] == ['https://studio.example.org/auth/google/callback']
        callback = urlencode({'state': params['state'][0], 'code': 'fixture-code'})
        # A top-level Google return uses both cookies without a same-origin Origin.
        with patch('accounts.google.exchange', return_value={
            'sub': 'fixture-user', 'email': 'google@example.org',
        }) as exchange:
            assert get('/auth/google/callback', HTTP_COOKIE=cookie_string(app_cookies),
                       QUERY_STRING=callback)[0].startswith('403 ')
            exchange.assert_not_called()
            status, headers, _ = get('/auth/google/callback', HTTP_COOKIE=browser,
                                     QUERY_STRING=callback, HTTP_SEC_FETCH_SITE='cross-site')
            assert status == '200 OK', status
            exchange.assert_called_once()
        assert current_email(browser, headers) == 'google@example.org'

        status, headers, body = get('/auth/session', HTTP_COOKIE=gate_cookie)
        assert status == '200 OK'
        assert json.loads(body)['providers'] == {'email': True, 'google': True}
        browser = gate_cookie + '; ' + cookie_string(cookies_from(headers))
        email_form = {'email': 'tester@example.org', 'csrfmiddlewaretoken': json.loads(body)['csrf']}
        with patch('allauth.account.adapter.DefaultAccountAdapter.generate_login_code',
                   return_value='246802'), patch('accounts.smtp.SignInBackend.send_messages',
                                                 return_value=1) as deliver:
            status, _, body = submit('/auth/email', email_form, HTTP_COOKIE=browser)
            assert status == '200 OK', (status, body)
            deliver.assert_called_once()
        email_form.update(code='246802', challenge=json.loads(body)['challenge'])
        status, headers, body = submit('/auth/verify', email_form, HTTP_COOKIE=browser)
        assert status == '200 OK', (status, body)
        assert current_email(browser, headers) == 'tester@example.org'
        assert submit('/_acceptance/logout', {}, HTTP_COOKIE=gate_cookie)[0].startswith('303 ')
        assert get('/auth/google/callback', HTTP_COOKIE=gate_cookie)[0].startswith('403 ')
        assert get('/api/media', HTTP_COOKIE=gate_cookie)[0].startswith('403 ')
        status, headers, _ = submit('/_acceptance', {'credential': '1' * 64})
        assert status.startswith('303 ')
        gate_cookie = cookie_string(cookies_from(headers))
        with patch('private_gate.monotonic', return_value=10**12 + 3601):
            assert get('/', HTTP_COOKIE=gate_cookie)[0].startswith('403 ')
        sys.exit(0)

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
