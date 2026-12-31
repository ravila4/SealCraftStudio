from uuid import uuid4

from django.conf import settings
from django.contrib.auth import SESSION_KEY, login
from django.contrib.sessions.backends.db import SessionStore
from django.contrib.sessions.middleware import SessionMiddleware
from django.contrib.sessions.models import Session
from django.core.exceptions import DisallowedHost
from django.db import transaction
from django.http import HttpResponseBadRequest, HttpResponseForbidden
from django.utils.cache import add_never_cache_headers


def set_cookie(response, name, key):
    response.set_cookie(
        name,
        key,
        max_age=settings.SESSION_COOKIE_AGE,
        httponly=True,
        samesite=settings.SESSION_COOKIE_SAMESITE,
        secure=settings.SESSION_COOKIE_SECURE,
    )


def bootstrap(request, response):
    if not request.browser.session_key:
        # Concurrent first visits must never overwrite each other's cookies.
        request.browser["scope"] = uuid4().hex
        request.browser["active"] = None
        request.browser.create()
        set_cookie(
            response,
            settings.BROWSER_COOKIE_PREFIX + request.browser["scope"],
            request.browser.session_key,
        )
    if not request.session.session_key:
        # After logout two refreshes can share a browser but create different
        # pending sessions. Their headers can reach the browser in either order.
        name = settings.LOGIN_COOKIE_PREFIX + uuid4().hex
        request.session["pending_name"] = name
        request.session["browser"] = request.browser.session_key
        request.session.create()
        set_cookie(response, name, request.session.session_key)


def complete_login(request, user):
    # Called inside the transaction consuming the email code or Google state.
    # A previous success may still be in transit, with no cookie in this request.
    key = request.browser.session_key
    Session.objects.select_for_update().get(pk=key)
    browser = SessionStore(key)
    previous = browser["active"]
    if previous:
        Session.objects.filter(pk=previous["key"]).delete()
    from seals.models import collect_gifts

    login(request, user)
    collect_gifts(user)
    name = settings.AUTH_COOKIE_PREFIX + uuid4().hex
    browser["active"] = {"name": name, "key": request.session.session_key}
    browser.save()
    request.new_cookie = name


class LoginSessions(SessionMiddleware):
    """A browser record selects one rotating credential. It cannot sign in alone."""

    def pending_sessions(self, cookies):
        by_browser = {}
        for name, key in sorted(cookies.items()):
            if not name.startswith(settings.LOGIN_COOKIE_PREFIX) or not key:
                continue
            pending = self.SessionStore(key)
            if pending.get("pending_name") == name and SESSION_KEY not in pending:
                by_browser.setdefault(pending["browser"], []).append(pending)
        return by_browser

    def process_request(self, request):
        # Prefer an existing login or challenge over an empty late bootstrap.
        pending = self.pending_sessions(request.COOKIES)
        request.browser = self.SessionStore()
        request.session = self.SessionStore()
        request.signed_session = False
        best = None
        for name, key in sorted(request.COOKIES.items()):
            if not name.startswith(settings.BROWSER_COOKIE_PREFIX) or not key:
                continue
            scope = name.removeprefix(settings.BROWSER_COOKIE_PREFIX)
            browser = self.SessionStore(key)
            if browser.get("scope") != scope:
                continue
            active = browser["active"]
            if active and request.COOKIES.get(active["name"]) == active["key"]:
                signed = self.SessionStore(active["key"])
                if SESSION_KEY in signed:
                    request.browser, request.session = browser, signed
                    request.signed_session = True
                    request.parallel_pending = pending.get(key, [])
                    return
            for candidate in pending.get(key) or [self.SessionStore()]:
                busy = any(
                    k in candidate
                    for k in ("google", "email_delivery", "email_challenge")
                )
                priority = (bool(active), busy)
                if best is None or priority > best:
                    request.browser, request.session = browser, candidate
                    best = priority

    def process_response(self, request, response):
        response = super().process_response(request, response)
        # Keep Django's session persistence but never reuse a credential name:
        # the browser can apply Set-Cookie in any order, even after logout.
        cookie = response.cookies.pop(settings.SESSION_COOKIE_NAME, None)
        if cookie and hasattr(request, "new_cookie"):
            set_cookie(response, request.new_cookie, cookie.value)
        if request.path != "/auth/session" and not (
            request.signed_session
            and request.path == "/auth/logout"
            and response.status_code == 200
        ):
            return response
        scope = request.browser.get("scope", "")
        keep = {settings.BROWSER_COOKIE_PREFIX + scope}
        active = request.browser.get("active")
        if active:
            keep.add(active["name"])
        if request.signed_session and active:
            keep.update(p["pending_name"] for p in request.parallel_pending)
        elif not request.signed_session:
            keep.add(request.session.get("pending_name"))
        prefixes = (
            settings.AUTH_COOKIE_PREFIX,
            settings.BROWSER_COOKIE_PREFIX,
            settings.LOGIN_COOKIE_PREFIX,
        )
        for name in request.COOKIES:
            if name.startswith(prefixes) and name not in keep:
                response.delete_cookie(name, samesite=settings.SESSION_COOKIE_SAMESITE)
        return response


def OriginGuard(get_response):
    def guard(request):
        try:
            host = request.get_host()
        except DisallowedHost:
            return HttpResponseBadRequest()
        if settings.LOCAL_LOGIN:
            if (
                host != f"127.0.0.1:{settings.LOCAL_PORT}"
                or request.META.get("REMOTE_ADDR") != "127.0.0.1"
                or any(
                    k.startswith(("HTTP_X_FORWARDED", "HTTP_FORWARDED"))
                    for k in request.META
                )
            ):
                return HttpResponseForbidden()
        elif not request.is_secure():
            return HttpResponseForbidden()
        if (
            request.method == "POST"
            and request.headers.get("Origin") != f"{request.scheme}://{host}"
        ):
            return HttpResponseForbidden()
        if (
            request.path in ("/auth/verify", "/auth/logout")
            and request.method == "POST"
        ):
            # Serialize consumption through SessionMiddleware's writeback. SQLite
            # takes the write lock at BEGIN IMMEDIATE, PostgreSQL locks this row.
            with transaction.atomic():
                keys = [
                    value
                    for name, value in request.COOKIES.items()
                    if name.startswith(
                        (settings.LOGIN_COOKIE_PREFIX, settings.BROWSER_COOKIE_PREFIX)
                    )
                ]
                list(
                    Session.objects.select_for_update()
                    .filter(pk__in=keys)
                    .order_by("pk")
                )
                response = get_response(request)
        else:
            response = get_response(request)
        add_never_cache_headers(response)
        response["X-Frame-Options"] = "DENY"
        response["Referrer-Policy"] = "no-referrer"
        response["Content-Security-Policy"] = (
            "default-src 'none'; img-src 'self'; script-src 'self'; style-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
        )
        return response

    return guard
