"""Google's authorization-code flow for the Studio."""

import time
from secrets import token_urlsafe
from uuid import uuid4

import jwt
import requests
from allauth.account.models import EmailAddress
from allauth.core import ratelimit
from allauth.socialaccount.models import SocialAccount
from allauth.socialaccount.providers.google.views import GoogleOAuth2Adapter
from allauth.socialaccount.providers.oauth2.client import OAuth2Error
from allauth.socialaccount.providers.oauth2.utils import generate_code_challenge
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from django.views.decorators.http import require_GET, require_POST

from .guard import complete_login

GOOGLE_KEYS = "https://www.googleapis.com/oauth2/v3/certs"


def enabled():
    return bool(
        (settings.LOCAL_LOGIN or settings.HOSTED_LOGIN)
        and settings.GOOGLE_ACCEPTANCE
        and settings.GOOGLE_CLIENT_ID
        and settings.GOOGLE_SECRET
    )


def finish(request, status=200):
    return render(request, "finish.html", {"ok": status == 200}, status=status)


@require_POST
def begin(request):
    if request.user.is_authenticated:
        return JsonResponse({}, status=409)
    if not enabled():
        return JsonResponse({}, status=503)
    if not request.session.session_key:
        return JsonResponse({}, status=409)
    if not ratelimit.consume(request, action="google_login"):
        return JsonResponse({}, status=429)
    pkce = generate_code_challenge()
    pkce["code_challenge"] = pkce["code_challenge"].decode("ascii")
    state, nonce = token_urlsafe(32), token_urlsafe(32)
    request.session.pop("email_challenge", None)
    request.session.pop("email_delivery", None)
    request.session["google"] = {
        "state": state,
        "nonce": nonce,
        "verifier": pkce.pop("code_verifier"),
        "at": time.time(),
        "attempt": token_urlsafe(18),
    }
    params = {**pkce, "nonce": nonce}
    adapter = GoogleOAuth2Adapter(request)
    client = adapter.get_client(request, adapter.get_provider().app)
    client.state = state
    url = client.get_redirect_url(adapter.authorize_url, ["openid", "email"], params)
    return JsonResponse({"url": url, "attempt": request.session["google"]["attempt"]})


def pending(request, state):
    flow = request.session.get("google")
    if (
        not flow
        or request.user.is_authenticated
        or "state" not in flow
        or not constant_time_compare(state, flow["state"])
        or time.time() - flow["at"] > 600
    ):
        return None
    return flow


def locked_flow(request):
    # Call under a transaction. Recheck after locking because a second request
    # may have replaced or consumed this state while we were processing it.
    row = (
        Session.objects.select_for_update()
        .filter(pk=request.session.session_key, expire_date__gt=timezone.now())
        .first()
    )
    return row and row.get_decoded().get("google")


@require_GET
def status(request):
    if not enabled():
        return JsonResponse({}, status=503)
    # An in-flight poll may still carry the old cookie during login rotation.
    # Read a snapshot so SessionMiddleware cannot clear the new cookie.
    row = Session.objects.filter(
        pk=request.session.session_key, expire_date__gt=timezone.now()
    ).first()
    if not row:
        return JsonResponse({}, status=409)
    flow = row.get_decoded().get("google")
    return JsonResponse(
        {
            "pending": flow["attempt"]
            if flow and time.time() - flow["at"] <= 600
            else None
        }
    )


def save_flow(request, flow=None):
    # Save under the row lock and suppress a second, stale middleware write.
    if flow:
        request.session["google"] = flow
    else:
        request.session.pop("google")
    request.session.save()
    request.session.modified = False


@require_POST
def cancel(request):
    if not enabled():
        return JsonResponse({}, status=503)
    with transaction.atomic():
        # A callback may have started the exchange since cancellation was
        # requested. Both stages belong to the same attempt.
        flow = locked_flow(request)
        if not flow or request.POST.get("attempt") != flow["attempt"]:
            return JsonResponse({}, status=409)
        save_flow(request)
    return JsonResponse({})


def verified_claims(raw, key, nonce):
    claims = jwt.decode(
        raw,
        key,
        algorithms=["RS256"],
        audience=settings.GOOGLE_CLIENT_ID,
        issuer=["https://accounts.google.com", "accounts.google.com"],
        options={
            "require": [
                "exp",
                "iat",
                "iss",
                "aud",
                "sub",
                "nonce",
                "email",
                "email_verified",
            ],
            "strict_aud": True,
        },
    )
    if (
        claims.get("azp", settings.GOOGLE_CLIENT_ID) != settings.GOOGLE_CLIENT_ID
        or claims["email_verified"] is not True
        or not isinstance(claims["nonce"], str)
        or not isinstance(claims["email"], str)
        or not claims["sub"]
        or len(claims["sub"]) > 191
        or not constant_time_compare(claims["nonce"], nonce)
    ):
        raise ValueError("Invalid Google identity")
    validate_email(claims["email"])
    return claims


def exchange(request, flow, code):
    adapter = GoogleOAuth2Adapter(request)
    client = adapter.get_client(request, adapter.get_provider().app)
    tokens = client.get_access_token(code, pkce_code_verifier=flow["verifier"])
    raw = tokens["id_token"]
    key = jwt.PyJWKClient(GOOGLE_KEYS, timeout=5).get_signing_key_from_jwt(raw).key
    return verified_claims(raw, key, flow["nonce"])


@transaction.atomic
def google_user(claims):
    identity = (
        SocialAccount.objects.filter(provider="google", uid=claims["sub"])
        .select_related("user")
        .first()
    )
    if identity:
        return identity.user if identity.user.is_active else None
    email = claims["email"].lower()
    if EmailAddress.objects.filter(email=email, verified=True).exists():
        return None
    user = get_user_model().objects.create_user(username=uuid4().hex, email=email)
    EmailAddress.objects.create(user=user, email=email, primary=True, verified=True)
    SocialAccount.objects.create(user=user, provider="google", uid=claims["sub"])
    return user


@require_GET
def callback(request):
    if not enabled():
        return finish(request, 503)
    if len(request.GET.getlist("state")) != 1:
        return finish(request, 400)
    flow = pending(request, request.GET.get("state", ""))
    if not flow:
        return finish(request, 400)
    with transaction.atomic():
        if locked_flow(request) != flow:
            return finish(request, 400)
        # Consume state before contacting Google. Keep only a cancellation handle
        # while the exchange runs outside the database transaction.
        marker = {"attempt": flow["attempt"], "at": flow["at"]}
        save_flow(request, marker)
    code = request.GET.get("code", "")
    claims = None
    if code and "error" not in request.GET and len(request.GET.getlist("code")) == 1:
        try:
            claims = exchange(request, flow, code)
        except (
            OAuth2Error,
            jwt.PyJWTError,
            requests.RequestException,
            KeyError,
            TypeError,
            ValueError,
            ValidationError,
        ):
            pass
    with transaction.atomic():
        if locked_flow(request) != marker:
            return finish(request, 400)
        save_flow(request)
        if not claims or time.time() - flow["at"] > 600:
            return finish(request, 400)
        try:
            user = google_user(claims)
        except IntegrityError:
            user = None
        if not user:
            return finish(request, 409)
        complete_login(request, user)
    return finish(request)
