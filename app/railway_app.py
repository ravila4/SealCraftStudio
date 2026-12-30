"""WSGI entry point for the hosted Studio and provisioned historical Library."""

from contextlib import closing
from email.message import Message
from http import HTTPStatus
from ipaddress import ip_address
import os
from pathlib import Path
import re

import library
from library_release import (
    ATTRIBUTION,
    COMPATIBILITY,
    DATABASES,
    MANIFEST,
    OPTIONAL,
    REVIEW,
    readonly,
)
from private_gate import PrivateGate
from private_library import MANIFEST as PRIVATE_MANIFEST, SHA256 as PRIVATE_SHA256
from server import CONTENT_SECURITY_POLICY, Studio


class Request(Studio):
    def __init__(self, environ, start_response):
        self.path = environ["PATH_INFO"]
        if environ.get("QUERY_STRING"):
            self.path += "?" + environ["QUERY_STRING"]
        self.headers = Message()
        for key, name in (
            ("CONTENT_TYPE", "Content-Type"),
            ("CONTENT_LENGTH", "Content-Length"),
        ):
            if environ.get(key):
                self.headers[name] = environ[key]
        self.rfile = environ["wsgi.input"]
        self.start_response = start_response

    def reply(self, data, content_type, status=200):
        self.start_response(
            f"{status} {HTTPStatus(status).phrase}",
            [
                ("Content-Type", content_type),
                ("Content-Length", str(len(data))),
                ("X-Content-Type-Options", "nosniff"),
                ("Content-Security-Policy", CONTENT_SECURITY_POLICY),
            ],
        )
        self.body = data


def railway_client_ip(environ):
    # Only the Railway HTTPS edge may reach the app with these headers.
    if environ.get("HTTP_X_FORWARDED_PROTO") != "https":
        return None
    try:
        return str(ip_address(environ.get("HTTP_X_REAL_IP", "")))
    except ValueError:
        return None


def check_release_path(root, relative, *, required=True, directory=False):
    path = root / relative
    if path.resolve() != path:
        raise ValueError(f"Library path contains a symlink: {relative}")
    if not path.exists():
        if required:
            raise FileNotFoundError(path)
        return path
    if not (path.is_dir() if directory else path.is_file()):
        raise ValueError(f"Invalid Library path type: {relative}")
    access = os.R_OK | (os.X_OK if directory else 0)
    if not os.access(path, access):
        raise PermissionError(path)
    return path


def check_provisioned_library(root, private):
    """Check fixed configuration and schema without walking or hashing the release."""
    manifest = PRIVATE_MANIFEST if private else MANIFEST
    other_manifest = MANIFEST if private else PRIVATE_MANIFEST
    check_release_path(root, manifest)
    if (root / other_manifest).exists() or (root / other_manifest).is_symlink():
        raise ValueError(f"Unexpected Library manifest: {other_manifest}")
    if not private:
        check_release_path(root, REVIEW)

    config_path = check_release_path(root, COMPATIBILITY)
    config, error = library.load_compatibility(config_path)
    if error:
        raise ValueError(f"Invalid Library compatibility: {error}")
    for directory in config["assetRoots"].values():
        check_release_path(root, directory, required=False, directory=True)
    for name in (*OPTIONAL, *ATTRIBUTION):
        check_release_path(root, name, required=False)

    # LIMIT 0 prepares queries against the schema without reading catalog rows.
    queries = (
        (
            "SELECT " + library.FIELDS + " FROM records r" + library.JOINS + " LIMIT 0",
            "SELECT record_key FROM claims LIMIT 0",
        ),
        (
            "SELECT impression_id, text FROM seal_transcriptions LIMIT 0",
            "SELECT impression_id, character FROM seal_character_index LIMIT 0",
        ),
        (
            "SELECT source_id FROM work_sources LIMIT 0",
            "SELECT record_key FROM full_inscriptions LIMIT 0",
        ),
    )
    for name, statements in zip(DATABASES, queries, strict=True):
        path = check_release_path(root, name)
        with closing(readonly(path, immutable=True)) as db:
            for statement in statements:
                db.execute(statement)


def create_application():
    host = os.environ["SEALCRAFT_HOST"]
    if not re.fullmatch(r"[a-zA-Z0-9.-]+", host) or host == "healthcheck.railway.app":
        raise ValueError("SEALCRAFT_HOST must be the public hostname")
    volume = Path(os.environ["RAILWAY_VOLUME_MOUNT_PATH"]).resolve()
    mode = os.environ.get("SEALCRAFT_LOGIN_MODE", "disabled")
    if mode not in {"disabled", "hosted-test", "private-test", "production"}:
        raise ValueError("Invalid Railway login mode")
    private = mode == "private-test"
    production = mode == "production"
    gate_digest = os.environ.pop("SEALCRAFT_PRIVATE_GATE_SHA256", None)
    if private and not re.fullmatch(r"[0-9a-f]{64}", gate_digest or ""):
        raise ValueError("Private test requires a configured acceptance gate digest")
    if not private and gate_digest is not None:
        raise ValueError("Acceptance gate configuration requires private-test mode")
    hosted_login = production or mode in {"hosted-test", "private-test"}
    data_root = os.environ.get("SEALCRAFT_DATA_ROOT")
    if not data_root:
        raise ValueError("SEALCRAFT_DATA_ROOT must point to a Library release")
    root = Path(data_root).resolve()
    if (
        not volume.is_dir()
        or not root.is_dir()
        or not root.is_relative_to(volume)
        or root != library.DATA_ROOT
    ):
        raise ValueError("Library must be configured on the Railway volume")
    manifest_digest = os.environ.get("SEALCRAFT_PRIVATE_MANIFEST_SHA256")
    if private:
        if not PRIVATE_SHA256.fullmatch(manifest_digest or ""):
            raise ValueError("Private test requires a configured manifest digest")
        if Path(data_root).is_symlink():
            raise ValueError("Private Library release must not be a symlink")
    else:
        if manifest_digest is not None:
            raise ValueError(
                "Private test manifest configuration requires private-test mode"
            )
    # Full release and manifest digest verification is an explicit offline task.
    check_provisioned_library(root, private)

    if hosted_login:
        from django.core.management import call_command
        from django.core.wsgi import get_wsgi_application
        from django.db import connections

        database = Path(os.environ["SEALCRAFT_ACCOUNT_DB"])
        if (
            os.environ.get("SEALCRAFT_LOCAL_LOGIN") == "1"
            or not database.is_absolute()
            or database.is_symlink()
            or not database.resolve().is_relative_to(volume)
            or not database.parent.is_dir()
            or database.resolve().is_relative_to(root)
        ):
            raise ValueError("Hosted accounts require a database on the Railway volume")
        os.environ["DJANGO_SETTINGS_MODULE"] = "accounts.settings"
        os.umask(0o077)
        accounts = get_wsgi_application()
        try:
            call_command("migrate", interactive=False, verbosity=0)
        finally:
            # Gunicorn preloads the app before it forks workers.
            connections.close_all()

    def application(environ, start_response):
        request = Request(environ, start_response)
        method = environ["REQUEST_METHOD"]
        requested_host = environ.get("HTTP_HOST")
        account_route = hosted_login and environ["PATH_INFO"].startswith(
            ("/auth/", "/seals/")
        )
        client_ip = railway_client_ip(environ) if production or account_route else None
        if (
            method == "GET"
            and request.path == "/healthz"
            and requested_host in (host, "healthcheck.railway.app")
        ):
            request.json({"status": "ok"})
        elif requested_host != host:
            request.json({"error": "Host required"}, 403)
        elif (production or account_route) and client_ip is None:
            request.json({"error": "Railway HTTPS ingress required"}, 403)
        elif account_route:
            if method == "POST" and not re.fullmatch(
                r"[0-9]{1,8}", environ.get("CONTENT_LENGTH", "")
            ):
                request.json({"error": "Content length required"}, 411)
            elif method == "POST" and int(environ["CONTENT_LENGTH"]) > (
                6 * 1024 * 1024 if environ["PATH_INFO"].startswith("/seals/") else 8192
            ):
                request.json({"error": "Request too large"}, 413)
            else:
                return accounts(
                    {**environ, "wsgi.url_scheme": "https", "REMOTE_ADDR": client_ip},
                    start_response,
                )
        elif method == "GET":
            request.get()
        elif method == "POST":
            if environ.get("HTTP_ORIGIN") != "https://" + host:
                request.json({"error": "Same origin required"}, 403)
            else:
                request.post()
        else:
            request.json({"error": "Method not allowed"}, 405)
        return [request.body]

    return (
        PrivateGate(application, host, bytes.fromhex(gate_digest))
        if private
        else application
    )
