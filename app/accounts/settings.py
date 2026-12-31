"""Django settings for the account endpoints. Sign-in is disabled until configured.

Before enabling production providers, configure HTTPS, trusted proxy and client IP
handling, shared rate limits, and a persistent signing secret. Mount persistent
storage before applying the database schema and test backup and restore.

The hosted test uses an isolated Railway service. Cross-origin navigation
can sever the popup handle, so the editor checks server state for completion.
Test consent, cancellation, and provider exchange before considering release.
"""

import os
import secrets
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from django.core.validators import validate_email

ROOT = Path(__file__).resolve().parents[2]
LOCAL_LOGIN = os.environ.get("SEALCRAFT_LOCAL_LOGIN") == "1"
mode = os.environ.get("SEALCRAFT_LOGIN_MODE", "disabled")
HOSTED_TEST = mode in ("hosted-test", "private-test") and not LOCAL_LOGIN
PRODUCTION = mode == "production" and not LOCAL_LOGIN
HOSTED_LOGIN = HOSTED_TEST or PRODUCTION
GOOGLE_ACCEPTANCE = HOSTED_LOGIN or mode in ("google-acceptance", "combined-acceptance")
EMAIL_ENABLED = HOSTED_LOGIN or mode in ("email-acceptance", "combined-acceptance")
databases = {
    "disabled": "unconfigured.sqlite",
    "google-acceptance": "google-acceptance.sqlite",
    "email-acceptance": "email-acceptance.sqlite",
    "combined-acceptance": "combined-acceptance.sqlite",
}
if not HOSTED_LOGIN and (
    mode not in databases or (mode != "disabled" and not LOCAL_LOGIN)
):
    raise ImproperlyConfigured("Invalid local sign-in mode.")

TEST_EMAIL = ""
if HOSTED_TEST:
    TEST_EMAIL = os.environ["SEALCRAFT_TEST_EMAIL"].strip().lower()
    validate_email(TEST_EMAIL)

GOOGLE_CLIENT_ID = ""
GOOGLE_SECRET = ""
if GOOGLE_ACCEPTANCE:
    # Do not pass provider credentials to child processes such as font extraction.
    GOOGLE_CLIENT_ID = os.environ.pop("SEALCRAFT_GOOGLE_ID", "")
    GOOGLE_SECRET = os.environ.pop("SEALCRAFT_GOOGLE_SECRET", "")
    if not all(
        value.isascii() and value.isprintable() and value and " " not in value
        for value in (GOOGLE_CLIENT_ID, GOOGLE_SECRET)
    ):
        raise ImproperlyConfigured("Google acceptance requires a client ID and secret.")
EMAIL_BACKEND = "accounts.smtp.SignInBackend"
EMAIL_TIMEOUT = 4
SIGNIN_DELIVERY_TIMEOUT = 8
ACCOUNT_EMAIL_SUBJECT_PREFIX = ""
if EMAIL_ENABLED:
    from .smtp import smtp_settings

    globals().update(smtp_settings())
if any(
    name.startswith(("SEALCRAFT_GOOGLE_", "SEALCRAFT_SMTP_"))
    or name in {"SEALCRAFT_EMAIL_BACKEND", "SEALCRAFT_SENDER"}
    for name in os.environ
):
    raise ImproperlyConfigured("Live providers are disabled in the local login build.")

if LOCAL_LOGIN:
    folder = Path(os.environ["SEALCRAFT_DEV_DIR"]).resolve()
    if ROOT / ".scratch" not in folder.parents or not folder.is_dir():
        raise ImproperlyConfigured("Use an isolated local preview directory.")
    DB_PATH = folder / databases[mode]
    other_databases = {"accounts.sqlite", *databases.values()} - {DB_PATH.name}
    if (
        any((folder / name).exists() for name in other_databases)
        or DB_PATH.is_symlink()
        or (
            DB_PATH.exists() and (not DB_PATH.is_file() or DB_PATH.stat().st_nlink != 1)
        )
    ):
        raise ImproperlyConfigured("Use a separate private sign-in directory per mode.")
    if EMAIL_ENABLED or GOOGLE_ACCEPTANCE:
        for path in (folder, DB_PATH):
            if path.exists():
                info = path.stat()
                if info.st_uid != os.getuid() or info.st_mode & 0o077:
                    raise ImproperlyConfigured("Use private sign-in storage.")
    SECRET_KEY = secrets.token_urlsafe(48)
    ALLOWED_HOSTS = ["127.0.0.1"]
    LOCAL_PORT = int(
        os.environ.get("SEALCRAFT_LOCAL_PORT", "0" if GOOGLE_ACCEPTANCE else "8765")
    )
    if GOOGLE_ACCEPTANCE and not 1024 <= LOCAL_PORT <= 65535:
        raise ImproperlyConfigured("Google acceptance requires a fixed loopback port.")
    cookie_prefix = {
        "google-acceptance": "sealcraft_google",
        "email-acceptance": "sealcraft_email",
        "combined-acceptance": "sealcraft_combined",
    }.get(mode, "sealcraft")
else:
    DB_PATH = Path(os.environ["SEALCRAFT_ACCOUNT_DB"])
    SECRET_KEY = os.environ.pop("SEALCRAFT_SECRET_KEY")
    if not SECRET_KEY.strip():
        raise ImproperlyConfigured("A persistent signing secret is required.")
    ALLOWED_HOSTS = [os.environ["SEALCRAFT_HOST"]]
if PRODUCTION:
    SECURE_HSTS_SECONDS = 31536000
    SECURE_REFERRER_POLICY = "no-referrer"
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": DB_PATH,
        "OPTIONS": {"transaction_mode": "IMMEDIATE", "timeout": 5},
    }
}
ROOT_URLCONF = "accounts.urls"
DATA_UPLOAD_MAX_MEMORY_SIZE = 6 * 1024 * 1024
INSTALLED_APPS = [
    "seals",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "allauth.socialaccount.providers.google",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "accounts.guard.OriginGuard",
    "accounts.guard.LoginSessions",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "allauth.account.middleware.AccountMiddleware",
]
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "DIRS": [Path(__file__).parent / "templates"],
    }
]
SESSION_COOKIE_NAME = (
    f"{cookie_prefix}_session_{LOCAL_PORT}" if LOCAL_LOGIN else "__Host-sealcraft"
)
LOGIN_COOKIE_PREFIX = SESSION_COOKIE_NAME + "-pending-"
BROWSER_COOKIE_PREFIX = SESSION_COOKIE_NAME + "-browser-"
AUTH_COOKIE_PREFIX = SESSION_COOKIE_NAME + "-auth-"
CSRF_USE_SESSIONS = True
SESSION_COOKIE_SECURE = not LOCAL_LOGIN
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_AGE = 30 * 86400
SESSION_COOKIE_SAMESITE = "Lax"
ACCOUNT_LOGIN_METHODS = {"email"}
ACCOUNT_SIGNUP_FIELDS = ["email*"]
ACCOUNT_EMAIL_VERIFICATION = "mandatory"
ACCOUNT_LOGIN_BY_CODE_ENABLED = True
ACCOUNT_LOGIN_BY_CODE_TIMEOUT = 300
ACCOUNT_LOGIN_BY_CODE_MAX_ATTEMPTS = 3
ACCOUNT_LOGIN_BY_CODE_FORMAT = {"length": 6, "numeric": True, "dashed": False}
ACCOUNT_RATE_LIMITS = {
    "session_bootstrap": "90/m/key,12/m/ip",
    "request_login_code": "20/m/ip,3/m/key",
    "google_login": "20/m/ip",
    "share_seal": "15/h/ip,10/h/user,5/h/key",
}
ACCOUNT_EMAIL_NOTIFICATIONS = False
SOCIALACCOUNT_EMAIL_AUTHENTICATION = SOCIALACCOUNT_EMAIL_AUTHENTICATION_AUTO_CONNECT = (
    False
)
SOCIALACCOUNT_REQUESTS_TIMEOUT = 5
SOCIALACCOUNT_STORE_TOKENS = False
SOCIALACCOUNT_PROVIDERS = {
    "google": {
        "OAUTH_PKCE_ENABLED": True,
        "APP": {"client_id": GOOGLE_CLIENT_ID, "secret": GOOGLE_SECRET},
    }
}
LOGIN_REDIRECT_URL = "/"
