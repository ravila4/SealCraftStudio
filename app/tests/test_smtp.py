"""Exercise Django's mail path without opening a socket."""

import socket
import ssl
import subprocess
import sys
import time
from email import policy
from email.parser import BytesParser
from pathlib import Path
from smtplib import SMTPAuthenticationError, SMTPRecipientsRefused
from tempfile import TemporaryDirectory
from threading import Event

import pytest
from allauth.account.adapter import DefaultAccountAdapter
from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.mail.backends import smtp
from django.test import Client

APP = Path(__file__).resolve().parents[1]
HOST = "127.0.0.1:8765"
ORIGIN = "http://" + HOST
PASSWORD = "synthetic-secret-for-tests"
USER = "synthetic-user"
SENDER = "sender@example.test"
RECIPIENT = "test@example.test"
CONFIG = {
    "SEALCRAFT_SMTP_HOST": "smtp.example.test",
    "SEALCRAFT_SMTP_PORT": "587",
    "SEALCRAFT_SMTP_SECURITY": "starttls",
    "SEALCRAFT_SMTP_USER": USER,
    "SEALCRAFT_SMTP_PASSWORD": PASSWORD,
    "SEALCRAFT_SENDER": SENDER,
}


@pytest.fixture
def private_dir():
    with TemporaryDirectory(dir=APP.parent / ".scratch") as folder:
        yield Path(folder)


def load_settings(folder, **changes):
    env = {
        "PYTHONPATH": str(APP),
        "SEALCRAFT_LOCAL_LOGIN": "1",
        "SEALCRAFT_LOCAL_PORT": "8765",
        "SEALCRAFT_DEV_DIR": str(folder),
        "SEALCRAFT_LOGIN_MODE": "email-acceptance",
        **CONFIG,
        **changes,
    }
    return subprocess.run(
        [
            sys.executable,
            "-B",
            "-c",
            """
import os
from accounts import settings as s
assert s.EMAIL_ENABLED and not s.GOOGLE_ACCEPTANCE
assert not any(k.startswith('SEALCRAFT_SMTP_') for k in os.environ)
assert 'SEALCRAFT_SENDER' not in os.environ
assert s.EMAIL_USE_TLS != s.EMAIL_USE_SSL
assert 0 < s.EMAIL_TIMEOUT < 10
assert s.DB_PATH.name == 'email-acceptance.sqlite'
assert s.EMAIL_HOST_USER and s.EMAIL_HOST_PASSWORD
assert s.DEFAULT_FROM_EMAIL == 'SealCraft <sender@example.test>'
print(s.EMAIL_USE_TLS,s.EMAIL_USE_SSL,s.EMAIL_PORT)
""",
        ],
        env=env,
        capture_output=True,
        timeout=8,
    )


@pytest.mark.parametrize(
    "security,port,expected",
    [
        ("starttls", "587", b"True False 587"),
        ("implicit-tls", "465", b"False True 465"),
    ],
)
def test_valid_local_settings(private_dir, security, port, expected):
    r = load_settings(
        private_dir, SEALCRAFT_SMTP_SECURITY=security, SEALCRAFT_SMTP_PORT=port
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == expected


@pytest.mark.parametrize(
    "change",
    [
        {"SEALCRAFT_LOGIN_MODE": "disabled"},
        {"SEALCRAFT_LOCAL_LOGIN": "0"},
        {"SEALCRAFT_SMTP_HOST": "smtp://bad.example.test"},
        {"SEALCRAFT_SMTP_HOST": "mail.example.test:25"},
        {"SEALCRAFT_SMTP_PORT": "0"},
        {"SEALCRAFT_SMTP_PORT": "65536"},
        {"SEALCRAFT_SMTP_PORT": "587.0"},
        {"SEALCRAFT_SMTP_SECURITY": "none"},
        {"SEALCRAFT_SMTP_SECURITY": ""},
        {"SEALCRAFT_SMTP_USER": "   "},
        {"SEALCRAFT_SMTP_PASSWORD": ""},
        {"SEALCRAFT_SMTP_PASSWORD": PASSWORD + "\nextra"},
        {"SEALCRAFT_SENDER": "not an address"},
        {"SEALCRAFT_SENDER": "sender@example.test\r\nBcc:other@example.test"},
        {"SEALCRAFT_SENDER": "sender@example.test,other@example.test"},
        {"SEALCRAFT_GOOGLE_SECRET": "unexpected"},
        {"SEALCRAFT_SMTP_INSECURE": "true"},
    ],
)
def test_invalid_settings_do_not_disclose_inputs(private_dir, change):
    r = load_settings(private_dir, **change)
    assert r.returncode and b"ImproperlyConfigured" in r.stderr
    for value in (PASSWORD, USER, SENDER):
        assert value.encode() not in r.stderr + r.stdout


def test_email_storage_is_private_and_separate(private_dir):
    private_dir.chmod(0o755)
    assert load_settings(private_dir).returncode
    private_dir.chmod(0o700)
    db = private_dir / "email-acceptance.sqlite"
    db.touch()
    db.chmod(0o644)
    assert load_settings(private_dir).returncode
    db.chmod(0o600)
    assert load_settings(private_dir).returncode == 0
    (private_dir / "google-acceptance.sqlite").touch()
    assert load_settings(private_dir).returncode


@pytest.mark.parametrize("combined", [False, True])
def test_email_launcher_starts_isolated_without_sending(private_dir, combined):
    program = """
from unittest.mock import patch
import login
import os, sys
combined = "--combined-acceptance" in sys.argv
with patch.object(login.ThreadedWSGIServer, "serve_forever"), \\
     patch("socket.getfqdn", return_value="localhost"), \\
     patch("socket.socket.connect", side_effect=AssertionError) as connect:
    login.main()
    from django.conf import settings
    from django.test import Client
    response = Client(HTTP_HOST=f"127.0.0.1:{settings.LOCAL_PORT}").get("/auth/session")
    assert response.json()["providers"] == {"email": True, "google": combined}
    assert not any(k.startswith(("SEALCRAFT_GOOGLE_", "SEALCRAFT_SMTP_")) for k in os.environ)
    assert "SEALCRAFT_SENDER" not in os.environ
    assert settings.EMAIL_BACKEND == "accounts.smtp.SignInBackend"
    prefix = "sealcraft_combined" if combined else "sealcraft_email"
    assert settings.SESSION_COOKIE_NAME.startswith(prefix+"_session_")
    assert settings.CSRF_USE_SESSIONS and settings.BROWSER_COOKIE_PREFIX.startswith(prefix+"_session_")
    connect.assert_not_called()
"""
    env = {"PYTHONPATH": str(APP), **CONFIG}
    mode = "combined" if combined else "email"
    flags = []
    if combined:
        import socket

        env.update(
            SEALCRAFT_GOOGLE_ID="synthetic.apps.googleusercontent.com",
            SEALCRAFT_GOOGLE_SECRET="synthetic-google-secret",
        )
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            flags = ["--port", str(listener.getsockname()[1])]
    result = subprocess.run(
        [
            sys.executable,
            "-B",
            "-c",
            program,
            f"--{mode}-acceptance",
            *flags,
            "--local-dir",
            str(private_dir),
        ],
        env=env,
        capture_output=True,
        timeout=10,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.startswith(b"http://127.0.0.1:")
    assert PASSWORD.encode() not in result.stdout + result.stderr
    assert b"synthetic-google-secret" not in result.stdout + result.stderr
    assert (private_dir / f"{mode}-acceptance.sqlite").stat().st_mode & 0o077 == 0


def test_launcher_requires_explicit_email_opt_in(private_dir):
    command = [
        sys.executable,
        "-B",
        str(APP / "login.py"),
        "--local-dir",
        str(private_dir),
    ]
    for flags in ([], ["--email-acceptance", "--google-acceptance"]):
        result = subprocess.run(
            command + flags, env=CONFIG, capture_output=True, timeout=6
        )
        assert result.returncode and PASSWORD.encode() not in result.stderr
    result = subprocess.run(
        command + ["--help"], env={}, capture_output=True, timeout=6
    )
    assert b"--email-acceptance" in result.stdout
    missing = subprocess.run(
        command + ["--email-acceptance"], env={}, capture_output=True, timeout=6
    )
    assert missing.returncode and b"SEALCRAFT_SMTP_HOST" in missing.stderr


@pytest.fixture
def mail(settings, monkeypatch):
    cache.clear()
    settings.EMAIL_ENABLED = True
    settings.EMAIL_BACKEND = "accounts.smtp.SignInBackend"
    settings.EMAIL_HOST = CONFIG["SEALCRAFT_SMTP_HOST"]
    settings.EMAIL_PORT = 587
    settings.EMAIL_HOST_USER = USER
    settings.EMAIL_HOST_PASSWORD = PASSWORD
    settings.DEFAULT_FROM_EMAIL = "SealCraft <" + SENDER + ">"
    settings.EMAIL_USE_TLS = True
    settings.EMAIL_USE_SSL = False
    settings.EMAIL_TIMEOUT = 4
    codes = iter(["382519", "762105", "106923"])
    monkeypatch.setattr(
        DefaultAccountAdapter, "generate_login_code", lambda self: next(codes)
    )

    def blocked(*args, **kwargs):
        pytest.fail("Unexpected network")

    monkeypatch.setattr(socket, "getaddrinfo", blocked)
    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(smtp.DNS_NAME, "get_fqdn", lambda: "test.example.test")

    class Transport:
        events = []
        messages = []
        failure = None
        delayed = Event()
        closed = Event()

        def __init__(self, host, port, **kwargs):
            assert host == "smtp.example.test" and port == settings.EMAIL_PORT
            assert kwargs["timeout"] == 4
            self.events.append("connect")
            if settings.EMAIL_USE_SSL:
                self.tls(kwargs["context"])

        def tls(self, context):
            assert context.check_hostname and context.verify_mode == ssl.CERT_REQUIRED
            self.events.append("tls")

        def starttls(self, context):
            if self.failure == "tls":
                raise ssl.SSLError(PASSWORD)
            self.tls(context)

        def login(self, user, password):
            assert self.events[-1] == "tls" and user == USER and password == PASSWORD
            self.events.append("login")
            if self.failure == "auth":
                raise SMTPAuthenticationError(535, PASSWORD.encode())
            if self.failure == "delay":
                self.delayed.wait(3)

        def sendmail(self, sender, recipients, body):
            assert sender == settings.DEFAULT_FROM_EMAIL and recipients == [RECIPIENT]
            self.events.append("send")
            self.messages.append(BytesParser(policy=policy.default).parsebytes(body))
            if self.failure == "reject":
                raise SMTPRecipientsRefused({RECIPIENT: (550, b"382519")})
            if self.failure == "timeout":
                raise TimeoutError(PASSWORD)
            if self.failure == "malformed":
                raise ValueError(PASSWORD + " 382519")
            return {}

        def quit(self):
            self.events.append("quit")
            self.closed.set()

        def close(self):
            pass

    monkeypatch.setattr(smtp.smtplib, "SMTP", Transport)
    monkeypatch.setattr(smtp.smtplib, "SMTP_SSL", Transport)
    return Transport


@pytest.fixture
def submit(mail):
    c = Client(enforce_csrf_checks=True, HTTP_HOST=HOST)

    challenge = ""

    def post(action="email", lang="en", **data):
        nonlocal challenge
        csrf = c.get("/auth/session").json()["csrf"]
        if action in ("email", "verify"):
            data["email"] = RECIPIENT
        if action == "verify":
            data["challenge"] = challenge
        response = c.post(
            "/auth/" + action,
            data,
            HTTP_ORIGIN=ORIGIN,
            HTTP_X_CSRFTOKEN=csrf,
            HTTP_ACCEPT_LANGUAGE=lang,
        )

        if action == "email" and response.status_code == 200:
            challenge = response.json()["challenge"]
        return response

    return post


pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    "security,lang,subject,expiry",
    [
        ("starttls", "en-US", "SealCraft sign-in code", "5 minutes"),
        ("implicit-tls", "zh-TW,en;q=0.5", "SealCraft 登入驗證碼", "5 分鐘"),
        ("starttls", "fr", "SealCraft sign-in code", "5 minutes"),
    ],
)
def test_verified_transport_and_login(
    mail, submit, settings, caplog, security, lang, subject, expiry
):
    if security == "implicit-tls":
        settings.EMAIL_PORT = 465
        settings.EMAIL_USE_TLS = False
        settings.EMAIL_USE_SSL = True
    r = submit(lang=lang)
    assert mail.events == ["connect", "tls", "login", "send", "quit"]
    assert r.status_code == 200 and set(r.json()) == {"challenge"}
    (msg,) = mail.messages
    assert str(msg["Subject"]) == subject
    assert msg["From"].addresses[0].display_name == "SealCraft"
    body = msg.get_content()
    assert body.count("382519") == 1 and "SealCraft" in body and expiry in body
    assert HOST not in body and PASSWORD not in body
    assert not User.objects.exists()
    verified = submit("verify", code="382519")
    assert verified.status_code == 200 and verified.json() == {}
    assert User.objects.get().email == RECIPIENT
    assert submit("verify", code="382519").status_code != 200
    for secret in ("382519", PASSWORD, USER):
        assert secret not in caplog.text


@pytest.mark.parametrize(
    "failure", ["tls", "auth", "reject", "timeout", "malformed", "zero"]
)
def test_delivery_failures_are_closed_and_redacted(
    mail, submit, monkeypatch, caplog, failure
):
    mail.failure = failure
    if failure == "zero":
        monkeypatch.setattr(smtp.EmailBackend, "send_messages", lambda *args: 0)
    r = submit()
    assert r.status_code == 503 and r.json() == {}
    if failure in ("auth", "tls"):
        assert "send" not in mail.events
    elif failure != "zero":
        assert len(mail.messages) == 1
    assert submit("verify", code="382519").status_code == 410
    assert not User.objects.exists()
    for secret in ("382519", PASSWORD, USER, RECIPIENT):
        assert secret not in caplog.text and secret.encode() not in r.content


def test_resend_invalidates_previous_even_if_delivery_fails(mail, submit):
    assert submit().status_code == 200
    mail.failure = "reject"
    assert submit().status_code == 503
    for code in ("382519", "762105"):
        assert submit("verify", code=code).status_code == 410
    assert not User.objects.exists()


def test_unavailable_verification_revokes_pending_code(submit, settings):
    assert submit().status_code == 200
    settings.EMAIL_ENABLED = False
    assert submit("verify", code="382519").status_code == 503
    settings.EMAIL_ENABLED = True
    assert submit("verify", code="382519").status_code == 410
    assert not User.objects.exists()


def test_resend_and_expiry(mail, submit, monkeypatch):
    assert submit().status_code == 200
    assert submit().status_code == 200
    assert submit("verify", code="382519").status_code == 400
    now = time.time()
    monkeypatch.setattr(time, "time", lambda: now + 301)
    assert submit("verify", code="762105").status_code == 410
    assert not User.objects.exists()


def test_total_deadline_stops_late_delivery(mail, submit, settings):
    settings.SIGNIN_DELIVERY_TIMEOUT = 0.2
    mail.failure = "delay"
    started = time.monotonic()
    try:
        r = submit()
        assert r.status_code == 503 and time.monotonic() - started < 1.5
    finally:
        mail.delayed.set()
    assert mail.closed.wait(2)
    assert "send" not in mail.events
    assert submit("verify", code="382519").status_code == 410
    assert not User.objects.exists()


@pytest.mark.parametrize(
    "bad", ["google", "smtp", "nonlocal", "port", "storage", "private"]
)
def test_combined_configuration_fails_closed(private_dir, bad):
    options = {
        "SEALCRAFT_LOGIN_MODE": "combined-acceptance",
        "SEALCRAFT_GOOGLE_ID": "synthetic.apps.googleusercontent.com",
        "SEALCRAFT_GOOGLE_SECRET": "synthetic-google-secret",
    }
    if bad == "storage":
        (private_dir / "email-acceptance.sqlite").touch()
    elif bad == "private":
        private_dir.chmod(0o755)
    else:
        options.update(
            {
                "google": {"SEALCRAFT_GOOGLE_SECRET": ""},
                "smtp": {"SEALCRAFT_SMTP_PASSWORD": ""},
                "nonlocal": {"SEALCRAFT_LOCAL_LOGIN": "0"},
                "port": {"SEALCRAFT_LOCAL_PORT": "0"},
            }[bad]
        )
    result = load_settings(private_dir, **options)
    assert result.returncode and b"ImproperlyConfigured" in result.stderr
    assert all(
        secret not in result.stderr + result.stdout
        for secret in (PASSWORD.encode(), b"synthetic-google-secret")
    )
