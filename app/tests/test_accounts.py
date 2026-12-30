import time
from urllib.parse import parse_qs, urlencode, urlsplit

import pytest
from allauth.socialaccount.models import SocialAccount
from django.contrib.auth.models import User
from django.test import Client

pytestmark = pytest.mark.django_db
HOST = "127.0.0.1:8765"
ORIGIN = "http://" + HOST


def browser():
    return Client(enforce_csrf_checks=True, HTTP_HOST=HOST)


def cookie_name(client, prefix):
    (name,) = [k for k, v in client.cookies.items() if k.startswith(prefix) and v.value]
    return name


def pending_session(client):
    from django.conf import settings
    from django.contrib.sessions.backends.db import SessionStore

    return SessionStore(
        client.cookies[cookie_name(client, settings.LOGIN_COOKIE_PREFIX)].value
    )


def me(client):
    response = client.get("/auth/session")
    assert response.status_code == 200
    assert "no-store" in response["Cache-Control"]
    return response.json()


def post(client, action, **data):
    if action == "verify":
        data.setdefault("challenge", getattr(client, "challenge", ""))
        data.setdefault("email", getattr(client, "address", "ann@example.test"))
    if action == "email":
        client.address = data["email"]
    response = client.post(
        "/auth/" + action, data, HTTP_ORIGIN=ORIGIN, HTTP_X_CSRFTOKEN=me(client)["csrf"]
    )
    if action == "email" and response.status_code == 200:
        client.challenge = response.json()["challenge"]
    return response


@pytest.fixture(autouse=True)
def isolate(settings, monkeypatch):
    from base64 import urlsafe_b64encode
    from hashlib import sha256

    import requests
    from accounts import google
    from allauth.account.adapter import DefaultAccountAdapter
    from django.core.cache import cache

    settings.EMAIL_ENABLED = True
    settings.EMAIL_BACKEND = "accounts.smtp.SignInBackend"
    settings.GOOGLE_ACCEPTANCE = True
    settings.GOOGLE_CLIENT_ID = "synthetic.apps.googleusercontent.com"
    settings.GOOGLE_SECRET = "synthetic-only"
    settings.SOCIALACCOUNT_PROVIDERS = {
        "google": {
            "APP": {
                "client_id": settings.GOOGLE_CLIENT_ID,
                "secret": settings.GOOGLE_SECRET,
            }
        }
    }

    def exchange(request, flow, code):
        digest = sha256(flow["verifier"].encode()).digest()
        if code != urlsafe_b64encode(digest).decode().rstrip("="):
            raise ValueError("Invalid synthetic grant")
        return {"sub": "synthetic-id", "email": "demo.google@example.test"}

    monkeypatch.setattr(google, "exchange", exchange)
    monkeypatch.setattr(
        DefaultAccountAdapter, "send_mail", lambda *args, **kwargs: None
    )

    def block(*args, **kwargs):
        pytest.fail("Unexpected external request")

    monkeypatch.setattr(requests.Session, "request", block)
    cache.clear()


def start(c, email="ann@example.test"):
    r = post(c, "email", email=email)
    assert r.status_code == 200, r.content
    assert set(r.json()) == {"challenge"} and len(c.challenge) == 32
    code = pending_session(c)["email_challenge"]["code"]
    assert code.isdigit() and len(code) == 6
    return code


def test_login_rotates_session_and_logout_invalidates_cookie(settings):
    c = browser()
    assert me(c)["email"] is None
    code = start(c, "Ann@example.test")
    key = cookie_name(c, settings.LOGIN_COOKIE_PREFIX)
    before = c.cookies[key].value
    assert post(c, "verify", code=code).status_code == 200
    assert me(c)["email"] == "ann@example.test"
    (key,) = [k for k in c.cookies if k.startswith(settings.AUTH_COOKIE_PREFIX)]
    assert c.cookies[key].value != before
    assert c.cookies[key]["httponly"] and c.cookies[key]["samesite"] == "Lax"
    replay = browser()
    replay.cookies = c.cookies.copy()
    assert me(replay)["email"] == "ann@example.test"
    assert post(c, "logout").status_code == 200
    assert me(replay)["email"] is None
    assert me(c)["email"] is None
    assert post(c, "verify", code=code).status_code != 200
    assert not User.objects.get().has_usable_password()


def test_returning_user():
    for _ in range(2):
        c = browser()
        assert post(c, "verify", code=start(c)).status_code == 200
    assert User.objects.count() == 1


def test_isolation():
    a, b = browser(), browser()
    first, second = start(a), start(b, "bob@example.test")
    assert (
        post(browser(), "verify", code=first, challenge=a.challenge).status_code != 200
    )
    assert post(b, "verify", code=second).status_code == 200
    assert post(a, "verify", code=first).status_code == 200
    assert me(a)["email"] == "ann@example.test"
    assert me(b)["email"] == "bob@example.test"
    assert post(b, "email", email="ann@example.test").status_code == 409
    post(a, "logout")
    assert me(b)["email"] == "bob@example.test"


def test_wrong_attempts():
    c = browser()
    code = start(c)
    for i in range(3):
        assert (
            post(
                c, "verify", code="111111" if code != "111111" else "222222"
            ).status_code
            >= 400
        )
    assert post(c, "verify", code=code).status_code >= 400
    assert me(c)["email"] is None


def test_timeout(monkeypatch):
    c = browser()
    code = start(c)
    now = time.time()
    monkeypatch.setattr(time, "time", lambda: now + 310)
    assert post(c, "verify", code=code).status_code >= 400
    assert me(c)["email"] is None


def test_throttled():
    c = browser()
    assert post(c, "email", email="invalid").status_code == 400
    for _ in range(3):
        start(c)
    assert post(browser(), "email", email="Ann@example.test").status_code == 429


def test_csrf_and_host():
    c = browser()
    for action in ["email", "verify", "logout", "google"]:
        assert c.post("/auth/" + action).status_code == 403
        assert (
            c.post(
                "/auth/" + action,
                HTTP_ORIGIN="http://localhost:8765",
                HTTP_X_CSRFTOKEN=me(c)["csrf"],
            ).status_code
            == 403
        )
        assert c.get("/auth/" + action).status_code == 405
    assert c.get("/auth/session", HTTP_HOST="malicious.test").status_code == 400
    assert c.get("/auth/session", REMOTE_ADDR="192.0.2.5").status_code == 403
    assert c.get("/auth/session", HTTP_X_FORWARDED_FOR="127.0.0.1").status_code == 403
    assert c.get("/accounts/login/").status_code == 404
    assert c.get("/.env").status_code == 404


def google_start(c):
    result = post(c, "google").json()
    url = urlsplit(result["url"])
    assert url.netloc == "accounts.google.com"
    query = parse_qs(url.query)
    assert query["code_challenge_method"] == ["S256"]
    assert len(query["code_challenge"][0]) == 43
    assert query["nonce"][0] and query["state"][0]
    return query


def approve(c):
    q = google_start(c)
    return "/auth/google/callback?" + urlencode(
        {"state": q["state"][0], "code": q["code_challenge"][0]}
    )


def test_google():
    c = browser()
    url = approve(c)
    assert c.get(url).status_code == 200
    assert me(c)["email"] == "demo.google@example.test"
    post(c, "logout")
    assert c.get(url).status_code >= 400
    assert me(c)["email"] is None
    c.get(approve(c))
    assert me(c)["email"] == "demo.google@example.test"
    assert SocialAccount.objects.count() == 1
    assert User.objects.count() == 1


def test_bad_state_or_different_session():
    c = browser()
    url = approve(c)
    assert browser().get(url).status_code >= 400
    assert c.get(url.replace("state=", "state=X")).status_code >= 400
    assert me(c)["email"] is None


def test_expired_state(monkeypatch):
    c = browser()
    url = approve(c)
    now = time.time()
    monkeypatch.setattr(time, "time", lambda: now + 601)
    assert c.get(url).status_code >= 400
    assert me(c)["email"] is None


def test_no_email_linking():
    c = browser()
    code = start(c, "demo.google@example.test")
    post(c, "verify", code=code)
    post(c, "logout")
    assert c.get(approve(c)).status_code == 409
    assert me(c)["email"] is None
    assert not SocialAccount.objects.exists()


def test_no_reverse_linking():
    c = browser()
    c.get(approve(c))
    post(c, "logout")
    r = post(c, "email", email="demo.google@example.test")
    assert set(r.json()) == {"challenge"} and "email_challenge" not in pending_session(
        c
    )
    assert me(c)["email"] is None


def test_no_signin_without_local_mode(settings):
    settings.LOCAL_LOGIN = False
    settings.EMAIL_ENABLED = False
    c = browser()
    assert c.get("/auth/mock-google").status_code >= 400
    assert c.get("/auth/session").status_code == 403
    r = c.get("/auth/session", secure=True)
    assert not any(r.json()["providers"].values())
    for action in ["google", "email"]:
        response = c.post(
            "/auth/" + action,
            {"email": "ann@example.test"},
            secure=True,
            HTTP_ORIGIN="https://" + HOST,
            HTTP_X_CSRFTOKEN=r.json()["csrf"],
        )
        assert response.status_code == 503
    assert c.get("/auth/mock-google", secure=True).status_code == 404


def test_google_cancel_and_bad_code():
    c = browser()
    q = google_start(c)
    r = c.get(
        "/auth/google/callback", {"state": q["state"][0], "error": "access_denied"}
    )
    assert r.status_code >= 400
    url = approve(c)
    assert c.get(url.replace("code=", "code=broken")).status_code >= 400
    assert me(c)["email"] is None


def test_google_signed_tokens(monkeypatch):
    import jwt
    from accounts.google import verified_claims
    from cryptography.hazmat.primitives.asymmetric import rsa

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    now = int(time.time())
    claims = dict(
        iss="https://accounts.google.com",
        aud="synthetic.apps.googleusercontent.com",
        sub="123",
        email="g@example.test",
        email_verified=True,
        exp=now + 300,
        iat=now,
        nonce="nonce",
    )

    def token(**changes):
        return jwt.encode({**claims, **changes}, key, algorithm="RS256")

    assert verified_claims(token(), key.public_key(), "nonce")["sub"] == "123"
    for bad in [
        dict(aud="wrong"),
        dict(iss="wrong"),
        dict(nonce="wrong"),
        dict(exp=now - 1),
        dict(email_verified=False),
        dict(sub=""),
        dict(azp="other"),
        dict(iat=now + 500),
    ]:
        with pytest.raises((jwt.InvalidTokenError, ValueError)):
            verified_claims(token(**bad), key.public_key(), "nonce")
    with pytest.raises(jwt.InvalidTokenError):
        verified_claims(
            token(),
            rsa.generate_private_key(public_exponent=65537, key_size=2048).public_key(),
            "nonce",
        )


def test_provider_rejects_pkce_mismatch():
    c = browser()
    url = approve(c)
    sess = pending_session(c)
    sess["google"] = {**sess["google"], "verifier": "Z" * 64}
    sess.save()
    assert c.get(url).status_code >= 400
    assert me(c)["email"] is None


def test_user_cancel():
    c = browser()
    url = approve(c)
    attempt = pending_session(c)["google"]["attempt"]
    assert post(c, "google/cancel", attempt=attempt).status_code == 200
    assert c.get(url).status_code == 400
    assert me(c)["email"] is None


def test_email_resend_invalidates_previous_code():
    c = browser()
    before = start(c)
    after = start(c)
    if before != after:
        assert post(c, "verify", code=before).status_code == 400
    assert post(c, "verify", code=after).status_code == 200


def test_consumed_session_does_not_allow_replay(settings):
    c = browser()
    code = start(c)
    copy = browser()
    copy.cookies = c.cookies.copy()
    copy.challenge = c.challenge
    assert post(c, "verify", code=code).status_code == 200
    assert post(copy, "verify", code=code).status_code >= 400
    assert me(copy)["email"] is None


def test_google_consented_result_is_single_use(settings):
    c = browser()
    url = approve(c)
    copy = browser()
    copy.cookies = c.cookies.copy()
    assert c.get(url).status_code == 200
    assert copy.get(url).status_code >= 400


def test_production_google_disabled_even_with_injected_credentials(settings):
    settings.LOCAL_LOGIN = False
    settings.GOOGLE_SECRET = "fake-test-only"
    settings.GOOGLE_ACCEPTANCE = True
    c = browser()
    token = c.get("/auth/session", secure=True).json()["csrf"]
    response = c.post(
        "/auth/google",
        secure=True,
        HTTP_ORIGIN="https://" + HOST,
        HTTP_X_CSRFTOKEN=token,
    )
    assert response.status_code == 503
    assert c.get("/auth/google/callback", secure=True).status_code == 503


def test_abandoned_request_does_not_create_user():
    start(browser())
    assert not User.objects.exists()


def test_delivery_failure_leaves_no_account(monkeypatch):
    from allauth.account.adapter import DefaultAccountAdapter

    def failed(*args, **kwargs):
        raise OSError("delivery failed")

    monkeypatch.setattr(DefaultAccountAdapter, "send_mail", failed)
    c = browser()
    assert post(c, "email", email="fail@example.test").status_code == 503
    assert post(c, "verify", code="123456").status_code >= 400
    assert not User.objects.exists()


def test_google_claimed_during_pending_email():
    a, b = browser(), browser()
    code = start(a, "demo.google@example.test")
    assert b.get(approve(b)).status_code == 200
    assert post(a, "verify", code=code).status_code == 409
    assert me(a)["email"] is None
    assert User.objects.count() == 1


def parallel(tasks):
    from concurrent.futures import ThreadPoolExecutor

    from django.db import connections

    def run(task):
        try:
            return task()
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        return list(pool.map(run, tasks))


@pytest.mark.django_db(transaction=True)
def test_google_callback_concurrent_consumption(settings, monkeypatch):
    from threading import Barrier

    from accounts import google

    first, second = browser(), browser()
    url = approve(first)
    second.cookies = first.cookies.copy()
    both_loaded = Barrier(2, timeout=5)
    original = google.pending
    exchanges = []
    exchange = google.exchange

    def simultaneous(*args):
        flow = original(*args)
        assert flow
        both_loaded.wait()
        return flow

    def count(*args):
        exchanges.append(1)
        return exchange(*args)

    monkeypatch.setattr(google, "pending", simultaneous)
    monkeypatch.setattr(google, "exchange", count)
    statuses = parallel(
        [lambda: first.get(url).status_code, lambda: second.get(url).status_code]
    )
    assert len(exchanges) == 1
    assert sorted(statuses) == [200, 400]
    assert User.objects.count() == 1


@pytest.mark.django_db(transaction=True)
def test_concurrent_signups_create_one_user():
    a, b = browser(), browser()
    codes = parallel([lambda: start(a), lambda: start(b)])
    assert not User.objects.exists()
    responses = parallel(
        [
            lambda: post(a, "verify", code=codes[0]),
            lambda: post(b, "verify", code=codes[1]),
        ]
    )
    assert all(r.status_code == 200 for r in responses)
    assert User.objects.count() == 1


def test_production_settings_in_fresh_process(tmp_path):
    import subprocess
    import sys
    from pathlib import Path

    env = {
        "DJANGO_SETTINGS_MODULE": "accounts.settings",
        "SEALCRAFT_HOST": "seal.example.test",
        "SEALCRAFT_SECRET_KEY": "synthetic-unusable-production-test-setting",
        "SEALCRAFT_ACCOUNT_DB": str(tmp_path / "prod-test.sqlite"),
        "PYTHONPATH": str(Path(__file__).resolve().parents[1]),
    }
    program = """
import django
django.setup()
from django.conf import settings
from django.test import Client
from django.core.management import call_command
call_command('migrate',verbosity=0,interactive=False)
assert not settings.LOCAL_LOGIN
c=Client(enforce_csrf_checks=True, HTTP_HOST='seal.example.test')
assert c.get('/auth/session').status_code==403
r=c.get('/auth/session',secure=True)
assert not any(r.json()['providers'].values())
for action in ('email','google','mock-google'):
    res=c.post('/auth/'+action,{'email':'sample@example.test'},secure=True,
               HTTP_ORIGIN='https://seal.example.test',HTTP_X_CSRFTOKEN=r.json()['csrf'])
    assert res.status_code==(404 if action=='mock-google' else 503)
    assert b'localCode' not in res.content
assert settings.SESSION_COOKIE_NAME.startswith('__Host-')
assert settings.SESSION_COOKIE_SECURE and settings.SESSION_COOKIE_HTTPONLY
assert settings.SESSION_COOKIE_DOMAIN is None and settings.SESSION_COOKIE_PATH=='/'
pending,=[v for k,v in r.cookies.items() if k.startswith(settings.LOGIN_COOKIE_PREFIX)]
assert settings.LOGIN_COOKIE_PREFIX.startswith('__Host-')
assert pending['secure'] and pending['httponly'] and pending['samesite']=='Lax'
assert settings.CSRF_USE_SESSIONS and settings.CSRF_COOKIE_NAME not in r.cookies
cookie,=[v for k,v in r.cookies.items() if k.startswith(settings.BROWSER_COOKIE_PREFIX)]
assert cookie['secure'] and cookie['httponly'] and cookie['samesite']=='Lax'
from unittest.mock import patch
from django.test import override_settings
def submit(action, data):
    return c.post('/auth/'+action,data,secure=True,
                  HTTP_ORIGIN='https://seal.example.test',HTTP_X_CSRFTOKEN=r.json()['csrf'])
with override_settings(EMAIL_ENABLED=True):
    with patch('allauth.account.adapter.DefaultAccountAdapter.send_mail') as sent:
        res=submit('email', {'email':'demo@example.test'})
        assert res.status_code==200 and set(res.json())=={"challenge"}
        proof=sent.call_args.args[-1]['code']
        result=submit('verify',{'code':proof, 'email':'demo@example.test', 'challenge':res.json()['challenge']})
        assert result.status_code==200
        sid,=[v for k,v in result.cookies.items() if k.startswith(settings.AUTH_COOKIE_PREFIX)]
        assert sid['secure'] and sid['httponly'] and sid['samesite']=='Lax'
        assert not sid['domain'] and sid['path']=='/'
        assert c.get('/auth/session',secure=True).json()['email']=='demo@example.test'
"""
    subprocess.run([sys.executable, "-B", "-c", program], env=env, check=True)
    del env["SEALCRAFT_SECRET_KEY"]
    missing = subprocess.run(
        [sys.executable, "-B", "-c", "import django;django.setup()"],
        env=env,
        capture_output=True,
    )
    assert missing.returncode and b"SEALCRAFT_SECRET_KEY" in missing.stderr


@pytest.mark.django_db(transaction=True)
def test_simultaneous_email_verification(settings):
    from threading import Barrier

    a, b = browser(), browser()
    code = start(a)
    b.cookies = a.cookies.copy()
    gate = Barrier(2, timeout=5)

    def verify(c):
        csrf = me(c)["csrf"]
        gate.wait()
        return c.post(
            "/auth/verify",
            {"code": code, "email": "ann@example.test", "challenge": a.challenge},
            HTTP_X_CSRFTOKEN=csrf,
            HTTP_ORIGIN=ORIGIN,
        ).status_code

    assert sorted(parallel([lambda: verify(a), lambda: verify(b)])) == [200, 403]
    assert User.objects.count() == 1


def test_local_google_limit():
    c = browser()
    for _ in range(20):
        assert post(c, "google").status_code == 200
    assert post(c, "google").status_code == 429


def test_disallow_inactive_user():
    c = browser()
    post(c, "verify", code=start(c))
    post(c, "logout")
    code = start(c)
    User.objects.update(is_active=False)
    assert post(c, "verify", code=code).status_code >= 400
    assert me(c)["email"] is None


def test_stale_login_token_after_other_method():
    c = browser()
    code = start(c)
    google_start(c)
    assert post(c, "verify", code=code).status_code >= 400
    assert me(c)["email"] is None


def test_production_email_stubs_hide_code(settings, monkeypatch):
    from allauth.account.adapter import DefaultAccountAdapter

    sent = []

    def record(self, template, email, context):
        sent.append((email, context["code"]))

    monkeypatch.setattr(DefaultAccountAdapter, "send_mail", record)
    settings.LOCAL_LOGIN = False
    c = browser()

    def secure_post(action, **data):
        csrf = c.get("/auth/session", secure=True).json()["csrf"]
        return c.post(
            "/auth/" + action,
            data,
            secure=True,
            HTTP_ORIGIN="https://" + HOST,
            HTTP_X_CSRFTOKEN=csrf,
        )

    response = secure_post("email", email="ann@example.test")
    assert response.status_code == 200
    assert set(response.json()) == {"challenge"}
    assert len(sent) == 1 and sent[0][0] == "ann@example.test"
    assert (
        secure_post(
            "verify",
            code=sent[0][1],
            email="ann@example.test",
            challenge=response.json()["challenge"],
        ).status_code
        == 200
    )


@pytest.mark.parametrize("replacement", ["cancel", "email"])
@pytest.mark.django_db(transaction=True)
def test_stale_approval_cannot_overwrite_newer_choice(
    settings, monkeypatch, replacement
):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    from accounts import google
    from django.db import connections

    first, second = browser(), browser()
    url = approve(first)
    attempt = pending_session(first)["google"]["attempt"]
    second.cookies = first.cookies.copy()
    loaded, resume = Event(), Event()
    original = google.pending

    def pause_approval(request, state):
        flow = original(request, state)
        if request.method == "GET":
            assert flow
            loaded.set()
            assert resume.wait(5)
        return flow

    def approve_in_background():
        try:
            return first.get(url)
        finally:
            connections.close_all()

    monkeypatch.setattr(google, "pending", pause_approval)
    with ThreadPoolExecutor(max_workers=1) as pool:
        job = pool.submit(approve_in_background)
        try:
            assert loaded.wait(5)
            if replacement == "cancel":
                assert post(second, "google/cancel", attempt=attempt).status_code == 200
            else:
                proof = start(second)
        finally:
            resume.set()
        r = job.result()
    assert r.status_code == 400
    assert me(first)["email"] is None
    if replacement == "email":
        assert post(second, "verify", code=proof).status_code == 200
        assert me(second)["email"] == "ann@example.test"
    assert not SocialAccount.objects.exists()


def test_pending_code_cannot_bypass_disabled_email(settings):
    c = browser()
    code = start(c)
    settings.LOCAL_LOGIN = False
    settings.EMAIL_ENABLED = False
    token = c.get("/auth/session", secure=True).json()["csrf"]
    response = c.post(
        "/auth/verify",
        {"code": code},
        secure=True,
        HTTP_ORIGIN="https://" + HOST,
        HTTP_X_CSRFTOKEN=token,
    )
    assert response.status_code == 503
    assert not User.objects.exists()


@pytest.mark.django_db(transaction=True)
def test_two_providers_claim_same_address():
    from threading import Barrier

    from allauth.account.models import EmailAddress

    email, provider = browser(), browser()
    proof = start(email, "demo.google@example.test")
    url = approve(provider)
    csrf = me(email)["csrf"]
    gate = Barrier(2, timeout=5)

    def claim_email():
        gate.wait()
        return email.post(
            "/auth/verify",
            {
                "code": proof,
                "email": "demo.google@example.test",
                "challenge": email.challenge,
            },
            HTTP_X_CSRFTOKEN=csrf,
            HTTP_ORIGIN=ORIGIN,
        )

    def claim_google():
        gate.wait()
        return provider.get(url)

    results = parallel([claim_email, claim_google])
    assert sorted(r.status_code for r in results) == [200, 409]
    assert (
        User.objects.count() == EmailAddress.objects.filter(verified=True).count() == 1
    )
    winner = results[1].status_code == 200
    assert winner == SocialAccount.objects.exists()
    assert winner == bool(me(provider)["email"])
    assert winner != bool(me(email)["email"])


@pytest.mark.parametrize("local", [False, True])
def test_real_provider_configuration_refused(tmp_path, local):
    import subprocess
    import sys
    from pathlib import Path

    env = {
        "DJANGO_SETTINGS_MODULE": "accounts.settings",
        "SEALCRAFT_HOST": "seal.example.test",
        "SEALCRAFT_SECRET_KEY": "test-only",
        "SEALCRAFT_ACCOUNT_DB": str(tmp_path / "blocked.sqlite"),
        "SEALCRAFT_DEV_DIR": str(tmp_path),
        "SEALCRAFT_LOCAL_LOGIN": "1" if local else "0",
        "PYTHONPATH": str(Path(__file__).resolve().parents[1]),
    }
    for config in [
        {
            "SEALCRAFT_GOOGLE_ID": "placeholder",
            "SEALCRAFT_GOOGLE_SECRET": "placeholder",
        },
        {
            "SEALCRAFT_EMAIL_BACKEND": "django.core.mail.backends.smtp.EmailBackend",
            "SEALCRAFT_SMTP_HOST": "mail.example.test",
            "SEALCRAFT_SMTP_USER": "test",
            "SEALCRAFT_SMTP_PASSWORD": "unused",
            "SEALCRAFT_SENDER": "test@example.test",
        },
    ]:
        r = subprocess.run(
            [sys.executable, "-B", "-c", "import django;django.setup()"],
            env={**env, **config},
            capture_output=True,
        )
        assert r.returncode != 0 and b"Live providers are disabled" in r.stderr


def test_disabled_google_rejects_inflight_state(settings, monkeypatch):
    from accounts import google

    c = browser()
    url = approve(c)
    settings.LOCAL_LOGIN = False
    settings.GOOGLE_CLIENT_ID = ""
    settings.GOOGLE_SECRET = ""

    def prohibited(*args):
        pytest.fail("Disabled provider must not attempt exchange")

    monkeypatch.setattr(google, "exchange", prohibited)
    assert c.get(url, secure=True).status_code == 503
    assert not User.objects.exists()


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("replacement", ["resend", "failed-resend", "google", "logout"])
@pytest.mark.parametrize("first_use", [True, False])
def test_delayed_resend_cannot_replace_newer_action(
    monkeypatch, replacement, first_use
):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    from allauth.account.adapter import DefaultAccountAdapter
    from django.db import connections

    current = browser()
    delayed = browser()
    codes = iter(["100001", "200002", "300003"])
    monkeypatch.setattr(
        DefaultAccountAdapter, "generate_login_code", lambda self: next(codes)
    )
    original = next(codes) if first_use else start(current)
    csrf = me(current)["csrf"]
    delayed.cookies = current.cookies.copy()
    waiting, release = Event(), Event()

    def send(self, template, email, context):
        if context["code"] == "200002":
            waiting.set()
            assert release.wait(10)
        elif replacement == "failed-resend":
            raise OSError("Delivery refused")

    def resend():
        try:
            return delayed.post(
                "/auth/email",
                {"email": "ann@example.test"},
                HTTP_ORIGIN=ORIGIN,
                HTTP_X_CSRFTOKEN=csrf,
            )
        finally:
            connections.close_all()

    monkeypatch.setattr(DefaultAccountAdapter, "send_mail", send)
    with ThreadPoolExecutor(max_workers=1) as pool:
        first = pool.submit(resend)
        try:
            assert waiting.wait(5)
            assert post(current, "verify", code=original).status_code == 410
            if replacement == "google":
                callback = approve(current)
            elif replacement == "logout":
                assert post(current, "logout").status_code == 200
            else:
                newest = post(current, "email", email="ann@example.test")
                assert newest.status_code == (
                    503 if replacement == "failed-resend" else 200
                )
        finally:
            release.set()
        late = first.result()
    assert not User.objects.exists()
    if replacement == "google":
        assert current.get(callback).status_code == 200
        assert me(current)["email"] == "demo.google@example.test"
    elif replacement == "resend":
        assert post(current, "verify", code="300003").status_code == 200
        assert me(current)["email"] == "ann@example.test"
    else:
        assert post(current, "verify", code="200002").status_code == 410
    assert post(delayed, "verify", code="200002").status_code != 200
    assert late.status_code == 409 and late.json() == {}
    assert not late.cookies


@pytest.mark.parametrize("action", ["email", "google"])
def test_no_provider_start_without_browser_session(settings, monkeypatch, action):
    from allauth.account.adapter import DefaultAccountAdapter

    def unexpected(*args):
        pytest.fail("Delivery without an established browser session")

    monkeypatch.setattr(DefaultAccountAdapter, "send_mail", unexpected)
    c = browser()
    token = me(c)["csrf"]
    c.cookies.pop(cookie_name(c, settings.LOGIN_COOKIE_PREFIX))
    response = c.post(
        "/auth/" + action,
        {"email": "ann@example.test"},
        HTTP_ORIGIN=ORIGIN,
        HTTP_X_CSRFTOKEN=token,
    )
    assert response.status_code == 403 and not response.cookies


@pytest.mark.parametrize("method", ["email", "google"])
@pytest.mark.parametrize(
    "action", ["session", "verify", "callback", "logout", "email", "google"]
)
def test_retired_session_response_cannot_displace_login(method, action, settings):
    current, stale = browser(), browser()
    if method == "email":
        proof = start(current)
        url = "/auth/google/callback?state=old"
        owner = "ann@example.test"
    else:
        proof = "000000"
        url = approve(current)
        owner = "demo.google@example.test"
    csrf = me(current)["csrf"]
    stale.cookies = current.cookies.copy()
    if method == "email":
        assert post(current, "verify", code=proof).status_code == 200
    else:
        assert current.get(url).status_code == 200
    if action == "session":
        response = stale.get("/auth/session")
    elif action == "callback":
        response = stale.get(url)
    else:
        response = stale.post(
            "/auth/" + action,
            {
                "code": proof,
                "email": "ann@example.test",
                "challenge": getattr(current, "challenge", ""),
            },
            HTTP_ORIGIN=ORIGIN,
            HTTP_X_CSRFTOKEN=csrf,
        )
    current.cookies.update(response.cookies)
    assert me(current)["email"] == owner
    assert not any(k.startswith(settings.AUTH_COOKIE_PREFIX) for k in response.cookies)
    assert settings.CSRF_COOKIE_NAME not in response.cookies
    assert post(current, "logout").status_code == 200
    assert me(current)["email"] is None


def test_delayed_refresh_and_wrong_code_headers_preserve_rotated_cookies():
    c = browser()
    proof = start(c)
    refresh = c.get("/auth/session")
    wrong = post(c, "verify", code="111111" if proof != "111111" else "222222")
    assert wrong.status_code == 400
    assert post(c, "verify", code=proof).status_code == 200
    token = me(c)["csrf"]
    for response in (refresh, wrong):
        c.cookies.update(response.cookies)
    assert me(c)["email"] == "ann@example.test"
    assert (
        c.post("/auth/logout", HTTP_ORIGIN=ORIGIN, HTTP_X_CSRFTOKEN=token).status_code
        == 200
    )


def test_expired_pending_session_bootstraps_without_overwriting_auth(settings):
    from django.contrib.sessions.models import Session

    c = browser()
    proof = start(c)
    name = cookie_name(c, settings.LOGIN_COOKIE_PREFIX)
    old = c.cookies[name].value
    Session.objects.filter(pk=old).delete()
    response = c.get("/auth/session")
    replacement = cookie_name(c, settings.LOGIN_COOKIE_PREFIX)
    assert set(response.cookies) == {name, replacement}
    assert response.cookies[name]["max-age"] == 0
    assert replacement != name and c.cookies[replacement].value != old
    assert post(c, "verify", code=proof).status_code == 410
    assert post(c, "verify", code=start(c)).status_code == 200


def test_session_keys_cannot_cross_cookie_roles(settings):
    c = browser()
    code = start(c)
    other = browser()
    other.cookies[settings.AUTH_COOKIE_PREFIX + "fake"] = c.cookies[
        cookie_name(c, settings.LOGIN_COOKIE_PREFIX)
    ].value
    assert post(other, "verify", code=code, challenge=c.challenge).status_code == 410
    assert post(c, "verify", code=code).status_code == 200
    (key,) = [k for k in c.cookies if k.startswith(settings.AUTH_COOKIE_PREFIX)]
    other.cookies[cookie_name(other, settings.LOGIN_COOKIE_PREFIX)] = c.cookies[
        key
    ].value
    assert me(other)["email"] is None
    assert post(other, "logout").status_code == 200
    assert me(c)["email"] == "ann@example.test"


@pytest.mark.parametrize("method", ["email", "google"])
def test_late_anonymous_bootstrap_cannot_replace_login(method, settings):
    current, late = browser(), browser()
    # Two tabs share a browser but need a new pending session after logout.
    me(current)
    current.cookies.pop(cookie_name(current, settings.LOGIN_COOKIE_PREFIX))
    late.cookies = current.cookies.copy()
    bootstrap = late.get("/auth/session")
    if method == "email":
        assert post(current, "verify", code=start(current)).status_code == 200
        owner = "ann@example.test"
    else:
        assert current.get(approve(current)).status_code == 200
        owner = "demo.google@example.test"
    current.cookies.update(bootstrap.cookies)
    assert me(current)["email"] == owner
    assert post(current, "logout").status_code == 200
    assert me(current)["email"] is None


@pytest.mark.parametrize("pending", ["email", "google"])
def test_logout_revokes_parallel_pending_session(settings, pending):
    current, other = browser(), browser()
    # A second tab can bootstrap a pending session while a login response
    # is in flight. Logout must revoke both keys that reach the browser.
    callback = approve(current)
    binding = cookie_name(current, settings.BROWSER_COOKIE_PREFIX)
    other.cookies[binding] = current.cookies[binding].value
    if pending == "email":
        proof = start(other)
    else:
        other_callback = approve(other)
    assert current.get(callback).status_code == 200
    name = cookie_name(other, settings.LOGIN_COOKIE_PREFIX)
    current.cookies[name] = other.cookies[name].value
    assert post(current, "logout").status_code == 200
    if pending == "email":
        assert post(other, "verify", code=proof).status_code == 410
    else:
        assert other.get(other_callback).status_code == 400
    assert me(current)["email"] is None


def test_retired_authenticated_cookie_cannot_sign_out_next_account(settings):
    c, stale = browser(), browser()
    assert post(c, "verify", code=start(c)).status_code == 200
    csrf = me(c)["csrf"]
    stale.cookies = c.cookies.copy()
    assert post(c, "logout").status_code == 200
    assert c.get(approve(c)).status_code == 200
    response = stale.post("/auth/logout", HTTP_ORIGIN=ORIGIN, HTTP_X_CSRFTOKEN=csrf)
    assert not any(k.startswith(settings.AUTH_COOKIE_PREFIX) for k in response.cookies)
    c.cookies.update(response.cookies)
    assert me(c)["email"] == "demo.google@example.test"


def test_wrong_address_does_not_consume_other_tabs_code():
    c = browser()
    proof = start(c, "second@example.test")
    assert post(c, "verify", email="first@example.test", code=proof).status_code == 410
    assert me(c)["email"] is None
    assert post(c, "verify", email="second@example.test", code=proof).status_code == 200


def test_attempts_left_decrease_to_zero():
    c = browser()
    proof = start(c)
    for remaining in [2, 1, 0]:
        r = post(
            c,
            "verify",
            email="ann@example.test",
            code="000000" if proof != "000000" else "111111",
        )
        assert r.json()["remaining"] == remaining
        assert r.status_code == (400 if remaining else 410)
    assert post(c, "verify", email="ann@example.test", code=proof).status_code == 410


def test_rotating_credential_requires_both_browser_and_current_cookie(settings):
    c = browser()
    assert post(c, "verify", code=start(c)).status_code == 200
    (name,) = [k for k in c.cookies if k.startswith(settings.AUTH_COOKIE_PREFIX)]
    for missing in (name, cookie_name(c, settings.BROWSER_COOKIE_PREFIX)):
        partial = browser()
        partial.cookies = c.cookies.copy()
        del partial.cookies[missing]
        assert me(partial)["email"] is None
    assert me(c)["email"] == "ann@example.test"


def test_resend_retires_same_address_form_without_spending_attempts(monkeypatch):
    from allauth.account.adapter import DefaultAccountAdapter

    c = browser()
    monkeypatch.setattr(
        DefaultAccountAdapter, "generate_login_code", lambda self: "246802"
    )
    previous = post(c, "email", email="same@example.test").json().get("challenge")
    current = post(c, "email", email="same@example.test").json().get("challenge")
    for stale in (previous, "", "unrelated"):
        r = post(c, "verify", challenge=stale or "", code="000000")
        assert r.status_code == 410
    assert previous and current and previous != current
    assert post(c, "verify", challenge=previous, code="246802").status_code == 410
    assert pending_session(c)["email_challenge"]["failed_attempts"] == 0
    assert post(c, "verify", challenge=current, code="246802").status_code == 200


@pytest.mark.parametrize("method", ["email", "google"])
@pytest.mark.parametrize("stage", ["pending", "signed", "logout"])
def test_late_first_visit_does_not_displace_newer_browser(method, stage):
    current = browser()
    late = browser().get("/auth/session")
    if method == "email":
        code = start(current)
        expected = "ann@example.test"
    else:
        callback = approve(current)
        expected = "demo.google@example.test"
    if stage == "pending":
        current.cookies.update(late.cookies)
        assert me(current)["email"] is None
    if method == "email":
        assert post(current, "verify", code=code).status_code == 200
    else:
        assert current.get(callback).status_code == 200
    assert me(current)["email"] == expected
    if stage == "signed":
        current.cookies.update(late.cookies)
        assert me(current)["email"] == expected
    assert post(current, "logout").status_code == 200
    if stage == "logout":
        current.cookies.update(late.cookies)
    assert me(current)["email"] is None
    assert post(current, "verify", code=start(current)).status_code == 200
    assert me(current)["email"] == "ann@example.test"


@pytest.mark.parametrize("method", ["email", "google"])
def test_late_logout_refresh_preserves_pending_challenge(method, settings):
    current, late = browser(), browser()
    assert post(current, "verify", code=start(current)).status_code == 200
    assert post(current, "logout").status_code == 200
    late.cookies = current.cookies.copy()
    held = late.get("/auth/session")
    token = me(current)["csrf"]
    if method == "email":
        proof = start(current, "next@example.test")
    else:
        callback = approve(current)
    current.cookies.update(held.cookies)
    # The next request may already be verification, before either tab refreshes.
    if method == "email":
        response = current.post(
            "/auth/verify",
            {"email": current.address, "challenge": current.challenge, "code": proof},
            HTTP_ORIGIN=ORIGIN,
            HTTP_X_CSRFTOKEN=token,
        )
        owner = "next@example.test"
    else:
        response = current.get(callback)
        owner = "demo.google@example.test"
    assert response.status_code == 200
    assert me(current)["email"] == owner
    assert post(current, "logout").status_code == 200
    assert me(current)["email"] is None
    cookie_name(current, settings.LOGIN_COOKIE_PREFIX)
