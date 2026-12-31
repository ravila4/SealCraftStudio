import json
import shutil
import subprocess
import sys
from email.mime.image import MIMEImage
from email.mime.multipart import MIMEMultipart
from email.utils import make_msgid
from pathlib import Path
from smtplib import SMTPException
from uuid import UUID, uuid4

import resvg_py
from allauth.account.models import EmailAddress
from allauth.core import ratelimit
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.mail import EmailMultiAlternatives
from django.core.validators import validate_email
from django.db import IntegrityError
from django.http import JsonResponse
from django.template.loader import render_to_string
from django.utils.crypto import constant_time_compare, salted_hmac
from django.views.decorators.http import require_POST

from .models import Seal, address_key
from .views import seal_session


class Postcard(EmailMultiAlternatives):
    """Keep the inline image with the HTML alternative, outside the file list."""

    def _create_alternatives(self, msg):
        alternatives = super()._create_alternatives(msg)
        related = MIMEMultipart("related")
        parts = alternatives.get_payload()
        related.attach(parts.pop())
        related.attach(self.impression)
        alternatives.attach(related)
        return alternatives


def postcard(row, recipient, url):
    svg = subprocess.run(
        [
            shutil.which("node") or "node",
            "--max-old-space-size=256",
            Path(__file__).with_name("validate.cjs"),
            "--artwork",
            sys.executable,
        ],
        input=row.document.encode(),
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        timeout=9,
        env={},
        check=True,
    ).stdout
    png = resvg_py.svg_to_bytes(
        svg_string=svg.decode(), width=480, height=480, skip_system_fonts=True
    )
    cid = make_msgid(domain="sealcraft.studio")
    context = {
        "seal": row,
        "characters": row.inscription or row.chinese_name,
        "url": url,
        "cid": cid[1:-1],
    }
    email = Postcard(
        "A seal for you from SealCraft Studio",
        render_to_string("seals/postcard.txt", context),
        to=[recipient],
    )
    email.attach_alternative(
        render_to_string("seals/postcard.html", context), "text/html"
    )
    email.impression = MIMEImage(png, _subtype="png")
    email.impression["Content-ID"] = cid
    email.impression["Content-Disposition"] = "inline"
    email.attach("sealcraft-seal.svg", svg, "image/svg+xml")
    email.attach("sealcraft-design.json", row.document.encode(), "application/json")
    return email


def parse_request(request):
    key = UUID(request.headers.get("Idempotency-Key", ""))
    data = json.loads(request.body)
    if not isinstance(data, dict) or set(data) != {
        "email",
        "signature",
        "message",
        "revision",
    }:
        raise ValueError
    if type(data["revision"]) is not int:
        raise ValueError
    for field, limit in (("email", 254), ("signature", 60), ("message", 500)):
        value = data[field]
        if not isinstance(value, str) or len(value) > limit or "\0" in value:
            raise ValueError
        value.encode()
        data[field] = value.strip()
    if not data["signature"] or len(data["signature"].splitlines()) > 1:
        raise ValueError
    data["email"] = data["email"].lower()
    validate_email(data["email"])
    return key, data


@require_POST
def share(request, pk):
    if not request.user.is_authenticated:
        return JsonResponse({}, status=401)
    if not constant_time_compare(
        request.headers.get("X-Seal-Session", ""), seal_session(request)
    ):
        return JsonResponse({}, status=403)
    source = Seal.objects.filter(pk=pk, owner=request.user).first()
    if not source:
        return JsonResponse({}, status=404)
    if request.content_type != "application/json" or len(request.body) > 8192:
        return JsonResponse({}, status=400)
    try:
        key, data = parse_request(request)
    except (ValidationError, ValueError, RecursionError):
        return JsonResponse({}, status=400)
    recipient = data["email"]
    if not settings.EMAIL_ENABLED or (
        settings.HOSTED_TEST and recipient != settings.TEST_EMAIL
    ):
        return JsonResponse({}, status=403)
    if source.revision != data["revision"]:
        return JsonResponse({}, status=409)
    # Scope the retry key to this sender, saved revision and postcard.
    identity = json.dumps([request.user.pk, str(pk), str(key), data], sort_keys=True)
    share_key = UUID(
        bytes=salted_hmac("seal-share", identity, algorithm="sha256").digest()[:16]
    )
    existing = Seal.objects.filter(share_key=share_key).first()
    if existing:
        return JsonResponse(
            {}, status=200 if existing.owner_id or existing.pending_address else 409
        )
    if not ratelimit.consume(
        request, action="share_seal", key=address_key(recipient), user=request.user
    ):
        return JsonResponse({}, status=429)
    copy = Seal(
        share_key=share_key,
        create_key=uuid4(),
        shared_by=data["signature"],
        message=data["message"],
        title=source.title,
        english_name=source.english_name,
        chinese_name=source.chinese_name,
        inscription=source.inscription,
        shape=source.shape,
        status=source.status,
        document=source.document,
    )
    try:
        email = postcard(copy, recipient, request.build_absolute_uri("/#my-seals"))
    except (subprocess.CalledProcessError, ValueError):
        return JsonResponse({}, status=422)
    except (OSError, subprocess.TimeoutExpired):
        return JsonResponse({}, status=503)
    # Reserve before SMTP without holding a database lock during delivery.
    try:
        copy.save(force_insert=True)
    except IntegrityError:
        return JsonResponse({}, status=409)
    try:
        if email.send() != 1:
            raise SMTPException
    except (OSError, ValueError):
        copy.delete()
        return JsonResponse({}, status=503)
    copy.owner_id = (
        EmailAddress.objects.filter(verified=True, email=recipient)
        .values_list("user_id", flat=True)
        .first()
    )
    if not copy.owner_id:
        copy.pending_address = address_key(recipient)
    copy.save(update_fields=["owner", "pending_address"])
    return JsonResponse({})
