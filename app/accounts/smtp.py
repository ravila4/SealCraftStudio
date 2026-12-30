"""Authenticated SMTP delivery for SealCraft sign-in codes."""

import os
import threading
import time
from smtplib import SMTPException

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.core.mail.backends.smtp import EmailBackend
from django.core.validators import DomainNameValidator, validate_email


def smtp_settings():
    def required(name):
        value = os.environ.pop(name, "")
        if not (value.strip() and value.isascii() and value.isprintable()):
            raise ImproperlyConfigured(f"Missing or invalid {name}.")
        return value

    host = required("SEALCRAFT_SMTP_HOST")
    port = required("SEALCRAFT_SMTP_PORT")
    security = required("SEALCRAFT_SMTP_SECURITY")
    sender = required("SEALCRAFT_SENDER")
    if not port.isdecimal() or len(port) > 5 or not 1 <= int(port) <= 65535:
        raise ImproperlyConfigured("Invalid SMTP port.")
    if security not in ("starttls", "implicit-tls"):
        raise ImproperlyConfigured("Choose starttls or implicit-tls for SMTP.")
    try:
        validate_domain = DomainNameValidator(accept_idna=False)
        validate_domain(host)
        validate_email(sender)
        validate_domain(sender.rsplit("@", 1)[-1])
    except ValidationError:
        raise ImproperlyConfigured("Invalid SMTP host or sender address.") from None
    return {
        "EMAIL_HOST": host,
        "EMAIL_PORT": int(port),
        "EMAIL_HOST_USER": required("SEALCRAFT_SMTP_USER"),
        "EMAIL_HOST_PASSWORD": required("SEALCRAFT_SMTP_PASSWORD"),
        "EMAIL_USE_TLS": security == "starttls",
        "EMAIL_USE_SSL": security == "implicit-tls",
        "DEFAULT_FROM_EMAIL": f"SealCraft <{sender}>",
    }


# A socket timeout does not bound DNS or a sequence of slow SMTP commands.
_slots = threading.BoundedSemaphore(4)


class SignInBackend(EmailBackend):
    def send_messages(self, email_messages):
        if not (
            settings.EMAIL_ENABLED
            and self.use_tls != self.use_ssl
            and self.username
            and self.password
            and self.timeout
            and len(email_messages) == 1
        ):
            raise SMTPException("Sign-in email unavailable.")

        deadline = time.monotonic() + settings.SIGNIN_DELIVERY_TIMEOUT
        finished = threading.Event()
        delivered = False

        def deliver():
            nonlocal delivered
            try:
                with self:
                    if time.monotonic() >= deadline:
                        return
                    count = super(SignInBackend, self).send_messages(email_messages)
                delivered = count == 1
            except Exception:
                # Provider responses may echo AUTH data, addresses or message content.
                delivered = False
            finally:
                _slots.release()
                finished.set()

        if not _slots.acquire(blocking=False):
            raise SMTPException("Sign-in email busy.")
        try:
            threading.Thread(target=deliver, daemon=True).start()
        except RuntimeError:
            _slots.release()
            raise SMTPException("Sign-in email unavailable.") from None
        if not finished.wait(max(0, deadline - time.monotonic())) or not delivered:
            raise SMTPException("Sign-in email delivery failed.")
        return 1
