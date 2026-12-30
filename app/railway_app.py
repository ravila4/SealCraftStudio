"""WSGI entry point for the hosted Studio and verified historical Library."""

from email.message import Message
from http import HTTPStatus
import os
from pathlib import Path
import re

import library
from library_release import verify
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


def create_application():
    host = os.environ["SEALCRAFT_HOST"]
    if not re.fullmatch(r"[a-zA-Z0-9.-]+", host) or host == "healthcheck.railway.app":
        raise ValueError("SEALCRAFT_HOST must be the public hostname")
    volume = Path(os.environ["RAILWAY_VOLUME_MOUNT_PATH"]).resolve()
    root = Path(os.environ["SEALCRAFT_DATA_ROOT"]).resolve()
    if (
        not volume.is_dir()
        or not root.is_relative_to(volume)
        or root != library.DATA_ROOT
    ):
        raise ValueError("Library must be configured on the Railway volume")
    verify(root)

    def application(environ, start_response):
        request = Request(environ, start_response)
        method = environ["REQUEST_METHOD"]
        requested_host = environ.get("HTTP_HOST")
        if (
            method == "GET"
            and request.path == "/healthz"
            and requested_host in (host, "healthcheck.railway.app")
        ):
            request.json({"status": "ok"})
        elif requested_host != host:
            request.json({"error": "Host required"}, 403)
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

    return application
