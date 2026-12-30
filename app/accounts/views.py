from smtplib import SMTPException
from uuid import uuid4

from allauth.account.adapter import get_adapter
from allauth.account.forms import ConfirmLoginCodeForm, RequestLoginCodeForm
from allauth.account.internal.flows.code_verification import (
    AbstractCodeVerificationProcess,
)
from allauth.account.models import EmailAddress
from allauth.core import ratelimit
from django.conf import settings
from django.contrib.auth import get_user_model, logout
from django.contrib.sessions.backends.base import UpdateError
from django.contrib.sessions.exceptions import SessionInterrupted
from django.contrib.sessions.models import Session
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.utils import timezone
from django.utils.translation import get_language_from_request
from django.views.decorators.http import require_GET, require_POST

from seals.views import seal_session

from . import google
from .guard import bootstrap, complete_login


class EmailChallenge(AbstractCodeVerificationProcess):
    """Use allauth's verification lifecycle before an account exists."""

    def __init__(self, request, state):
        super().__init__(
            state=state,
            timeout=settings.ACCOUNT_LOGIN_BY_CODE_TIMEOUT,
            max_attempts=settings.ACCOUNT_LOGIN_BY_CODE_MAX_ATTEMPTS,
        )
        self.request = request

    def persist(self):
        self.request.session["email_challenge"] = self.state

    def abort(self):
        self.request.session.pop("email_challenge", None)

    def send(self):
        adapter = get_adapter(self.request)
        self.state["code"] = adapter.generate_login_code()
        adapter.send_mail(
            "account/email/login_code",
            self.state["email"],
            {
                "request": self.request,
                "code": self.code,
                "minutes": settings.ACCOUNT_LOGIN_BY_CODE_TIMEOUT // 60,
                "zh": get_language_from_request(self.request).split("-")[0] == "zh",
            },
        )


def email_enabled():
    return (
        settings.EMAIL_ENABLED
        and settings.EMAIL_BACKEND == "accounts.smtp.SignInBackend"
    )


@require_GET
def session(request):
    if settings.HOSTED_LOGIN and (
        not request.browser.session_key or not request.session.session_key
    ):
        limited = ratelimit.consume_or_429(
            request, action="session_bootstrap", key="hosted", limit_get=True
        )
        if limited is not None:
            return limited
    response = JsonResponse(
        {
            "email": request.user.email if request.user.is_authenticated else None,
            "csrf": get_token(request),
            "sealSession": seal_session(request),
            "providers": {"google": google.enabled(), "email": email_enabled()},
        }
    )
    bootstrap(request, response)
    return response


def address_owner(email):
    row = (
        EmailAddress.objects.select_related("user")
        .filter(email=email, verified=True)
        .first()
    )
    return row.user if row else None


def email_allowed(user):
    return user.is_active and not user.socialaccount_set.exists()


def save_session(request):
    # Never let middleware write this snapshot again after another request wins.
    try:
        request.session.save()
    except UpdateError:
        raise SessionInterrupted from None
    request.session.modified = False


def reserve_delivery(request):
    request.session.pop("google", None)
    request.session.pop("email_challenge", None)
    attempt = uuid4().hex
    request.session["email_delivery"] = attempt
    save_session(request)
    return attempt


@transaction.atomic
def finish_delivery(request, attempt, challenge):
    row = (
        Session.objects.select_for_update()
        .filter(pk=request.session.session_key, expire_date__gt=timezone.now())
        .first()
    )
    if not row or row.get_decoded().get("email_delivery") != attempt:
        return False
    request.session.pop("email_delivery")
    if challenge:
        challenge.persist()
    save_session(request)
    return True


@require_POST
def send_code(request):
    if request.user.is_authenticated:
        return JsonResponse({}, status=409)
    if not email_enabled():
        return JsonResponse({}, status=503)
    if not request.session.session_key:
        return JsonResponse({}, status=409)
    form = RequestLoginCodeForm(request.POST)
    if not form.is_valid():
        return JsonResponse(
            {},
            status=429 if form.has_error("email", "too_many_login_attempts") else 400,
        )
    email = form.cleaned_data["email"].lower()
    if settings.HOSTED_TEST and email != settings.TEST_EMAIL:
        return JsonResponse({}, status=403)
    # Commit revocation before SMTP, which can block or fail. A later resend,
    # Google attempt or logout must take precedence over late delivery.
    attempt = reserve_delivery(request)
    user = address_owner(email)
    challenge = None
    status = 200
    if not user or email_allowed(user):
        challenge = EmailChallenge(
            request, EmailChallenge.initial_state(user=user, email=email)
        )
        challenge.state["challenge"] = attempt
        try:
            challenge.send()
        except (SMTPException, OSError):
            challenge = None
            status = 503
    if not finish_delivery(request, attempt, challenge):
        return JsonResponse({}, status=409)
    # Return the same response shape when an address belongs to Google.
    return JsonResponse({"challenge": attempt} if status == 200 else {}, status=status)


def verified_user(email):
    user = address_owner(email)
    if not user:
        try:
            with transaction.atomic():
                user = get_user_model().objects.create_user(
                    username=uuid4().hex, email=email
                )
                # The unique verified address arbitrates concurrent signups across providers.
                EmailAddress.objects.create(
                    user=user, email=email, primary=True, verified=True
                )
        except IntegrityError:
            user = address_owner(email)
            if not user:
                raise
    return user if email_allowed(user) else None


@require_POST
def verify(request):
    if not email_enabled():
        if "email_delivery" in request.session or "email_challenge" in request.session:
            request.session.pop("email_delivery", None)
            request.session.pop("email_challenge", None)
            save_session(request)
        return JsonResponse({}, status=503)
    if request.user.is_authenticated:
        return JsonResponse({}, status=409)
    state = request.session.get("email_challenge")
    if (
        not state
        or not state.get("challenge")
        or request.POST.get("challenge") != state["challenge"]
        or request.POST.get("email", "").strip().lower() != state["email"]
    ):
        return JsonResponse({}, status=410)
    process = EmailChallenge(request, state)
    if not process.abort_if_invalid():
        return JsonResponse({}, status=410)
    if not ConfirmLoginCodeForm(request.POST, code=process.code).is_valid():
        process.record_invalid_attempt()
        remaining = process.max_attempts - state["failed_attempts"]
        return JsonResponse({"remaining": remaining}, status=400 if remaining else 410)
    process.abort()
    user = verified_user(state["email"])
    if not user or (process.user and process.user != user):
        return JsonResponse({}, status=409)
    complete_login(request, user)
    return JsonResponse({})


@require_POST
def sign_out(request):
    ended = seal_session(request) if request.signed_session else None
    if request.signed_session:
        # Revoke every anonymous session bound to this browser, including
        # challenges started while the login response was still in flight.
        Session.objects.filter(
            pk__in=[p.session_key for p in request.parallel_pending]
        ).delete()
        request.browser["active"] = None
        request.browser.save()
    logout(request)
    response = JsonResponse({})
    if ended:
        response["X-Seal-Session"] = ended
    return response
