"""Loopback-only studio preview with optional Google and email sign-in."""

import argparse
import os
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from wsgiref.simple_server import ServerHandler, WSGIRequestHandler

from django.core.management import call_command
from django.core.servers.basehttp import ThreadedWSGIServer
from django.core.wsgi import get_wsgi_application
from server import Handler


class PreviewHandler(Handler, WSGIRequestHandler):
    handle = BaseHTTPRequestHandler.handle

    def end_headers(self):
        # Keep the editor isolated even when Google replaces the popup context.
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        super().end_headers()

    def dispatch(self):
        if self.path.startswith(("/auth/", "/seals/")):
            if (
                self.headers.get("Transfer-Encoding")
                or not self.headers.get("Content-Length", "0").isdigit()
            ):
                return self.send_error(400)
            limit = 6 * 1024 * 1024 if self.path.startswith("/seals/") else 8192
            if int(self.headers.get("Content-Length", "0")) > limit:
                return self.send_error(413)
            handler = ServerHandler(
                self.rfile, self.wfile, sys.stderr, self.get_environ(), multithread=True
            )
            # wsgiref otherwise copies the process environment into each request.
            handler.os_environ = {}
            handler.request_handler = self
            handler.run(self.server.get_app())
        elif self.command == "GET":
            super().do_GET()
        else:
            super().do_POST()

    do_GET = do_POST = dispatch

    def log_message(self, *args):
        # Requests may contain OAuth codes or private Library searches.
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local-dir", type=Path, required=True)
    parser.add_argument("--port", type=int, default=0)
    providers = parser.add_mutually_exclusive_group()
    providers.add_argument(
        "--google-acceptance",
        action="store_true",
        help="Use Google only, with a fixed loopback port and separate test directory.",
    )
    providers.add_argument(
        "--email-acceptance",
        action="store_true",
        help="Use authenticated SMTP only, with an isolated private directory.",
    )
    providers.add_argument(
        "--combined-acceptance",
        action="store_true",
        help="Use Google and authenticated SMTP together in a separate private directory.",
    )
    args = parser.parse_args()
    if args.google_acceptance or args.combined_acceptance:
        if not 1024 <= args.port <= 65535:
            parser.error("Google acceptance needs an explicit port from 1024 to 65535.")
    mode = "disabled"
    if args.combined_acceptance:
        mode = "combined-acceptance"
    elif args.google_acceptance:
        mode = "google-acceptance"
    elif args.email_acceptance:
        mode = "email-acceptance"
    if mode != "disabled":
        os.umask(0o077)
    os.environ["SEALCRAFT_LOGIN_MODE"] = mode
    with ThreadedWSGIServer(("127.0.0.1", args.port), PreviewHandler) as server:
        os.environ.update(
            DJANGO_SETTINGS_MODULE="accounts.settings",
            SEALCRAFT_LOCAL_LOGIN="1",
            SEALCRAFT_DEV_DIR=str(args.local_dir),
            SEALCRAFT_LOCAL_PORT=str(server.server_port),
        )
        server.set_app(get_wsgi_application())
        call_command("migrate", interactive=False, verbosity=0)
        call_command("clearsessions", verbosity=0)
        print(f"http://127.0.0.1:{server.server_port}/", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
