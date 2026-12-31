import subprocess
from datetime import timedelta
from pathlib import Path
from smtplib import SMTPException
from uuid import uuid4

import pytest
from allauth.account.models import EmailAddress
from django.contrib.auth import get_user_model
from django.core import mail
from django.utils import timezone
from test_saved_seals import post, signed, url

pytestmark = pytest.mark.django_db(transaction=True)


def verify(name):
    user = get_user_model().objects.get(username=name)
    return EmailAddress.objects.create(
        user=user, email=user.email, verified=True, primary=True
    )


@pytest.fixture
def gift(settings):
    from django.core.cache import cache

    cache.clear()
    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    settings.EMAIL_ENABLED = True
    sender = signed("sender")
    verify("sender")
    raw = subprocess.check_output(
        [
            "node",
            "-e",
            """
        const C=require('./creator'), D=require('./design-file'), F=require('./font-route');
        require('./starter-outlines');
        const gs=[];
        F.hydrateStarter(SealCraftStarterOutlines,gs);
        process.stdout.write(D.encode(C.create(gs,'王安'),gs));""",
        ],
        cwd=Path(__file__).parents[1] / "web",
        text=True,
    )
    body = {
        "document": raw,
        "preview": "<svg/>",
        "title": "Personal",
        "englishName": "Wang An",
        "chineseName": "王安",
        "description": "my private notes",
        "status": "finished",
    }
    path = url + post(sender, body).json()["id"]
    sender.defaults["HTTP_IDEMPOTENCY_KEY"] = str(uuid4())
    data = {
        "email": "Friend@example.invalid",
        "signature": "Ricardo",
        "message": "For <you>!",
        "revision": 1,
    }
    return sender, path, data, body


@pytest.mark.parametrize("signature", ["Ricardo", "小林"])
def test_postcard_subject(gift, settings, signature):
    sender, path, data, _ = gift
    data["signature"] = signature
    assert post(sender, data, path + "/share").status_code == 200
    (email,) = mail.outbox
    assert email.subject == f"A seal for you from {signature}"
    assert email.from_email == settings.DEFAULT_FROM_EMAIL


def test_postcard(gift):
    sender, path, data, body = gift
    assert post(sender, data, path + "/share").status_code == 200
    (email,) = mail.outbox
    assert email.to == ["friend@example.invalid"]
    assert "my private notes" not in email.message().as_string()
    parts = {
        p.get_content_type(): p.get_payload(decode=True)
        for p in email.message().walk()
        if not p.is_multipart()
    }
    assert parts["application/json"].decode() == body["document"]
    assert b"<path" in parts["image/svg+xml"]
    assert parts["image/png"].startswith(b"\x89PNG")
    html = parts["text/html"].decode()
    assert "王安" in html and "Wang An" in html and "For &lt;you&gt;!" in html
    assert "cid:" in html and "free" in html and "Ricardo" in html
    assert "王安" in parts["text/plain"].decode()


def test_verified_recipient_gets_one_independent_copy(gift):
    sender, path, data, body = gift
    friend = signed("friend")
    verify("friend")
    for _ in range(2):
        assert post(sender, data, path + "/share").status_code == 200
    assert len(mail.outbox) == 1
    (row,) = friend.get(url).json()["items"]
    assert row["sharedBy"] == "Ricardo" and row["message"] == data["message"]
    assert row["description"] == ""
    copy = url + row["id"]
    assert friend.get(copy + "/preview").json()["preview"] == body["preview"]
    assert sender.get(copy).status_code == 404
    assert post(friend, dict(body, revision=1, title="Mine"), copy).status_code == 200
    assert sender.get(path).json()["title"] == "Personal"
    assert post(sender, {"revision": 1}, path + "/delete").status_code == 200
    assert friend.get(copy).json()["message"] == data["message"]


def test_later_verification(gift):
    sender, path, data, _body = gift
    assert post(sender, data, path + "/share").status_code == 200
    friend = signed("friend")
    assert not friend.get(url).json()["items"]
    verify("friend")
    assert len(friend.get(url).json()["items"]) == 1


def test_expired_invite(gift):
    from seals.models import Seal

    sender, path, data, _body = gift
    assert post(sender, data, path + "/share").status_code == 200
    Seal.objects.filter(owner=None).update(created=timezone.now() - timedelta(days=31))
    friend = signed("friend")
    verify("friend")
    assert not friend.get(url).json()["items"]


def test_delivery_failure(gift, monkeypatch):
    sender, path, data, _body = gift

    def fail(*args, **kwargs):
        raise SMTPException

    monkeypatch.setattr(mail.EmailMessage, "send", fail)
    assert post(sender, data, path + "/share").status_code == 503
    friend = signed("friend")
    verify("friend")
    assert not friend.get(url).json()["items"]


def test_share_guards(gift, settings):
    sender, path, data, _body = gift
    endpoint = path + "/share"
    assert post(signed("other"), data, endpoint).status_code == 404
    assert post(sender, dict(data, revision=2), endpoint).status_code == 409
    for bad in [
        {"message": "a" * 501},
        {"email": "invalid"},
        {"signature": "x\ny"},
        {"svg": "<svg/>"},
    ]:
        assert post(sender, dict(data, **bad), endpoint).status_code == 400
    settings.HOSTED_TEST = True
    assert post(sender, data, endpoint).status_code == 403
    assert not mail.outbox


def test_existing_account_does_not_expire(gift):
    from seals.models import Seal

    sender, path, data, _ = gift
    friend = signed("friend")
    verify("friend")
    assert post(sender, data, path + "/share").status_code == 200
    Seal.objects.filter(share_key__isnull=False).update(
        created=timezone.now() - timedelta(days=31)
    )
    assert len(friend.get(url).json()["items"]) == 1


def test_rate_limit(gift):
    sender, path, data, _ = gift
    for attempt in range(6):
        sender.defaults["HTTP_IDEMPOTENCY_KEY"] = str(uuid4())
        status = post(sender, data, path + "/share").status_code
        assert status == (200 if attempt < 5 else 429)


def test_signup_claims_even_if_collection_is_opened_later(gift):
    from seal_login import studio_cookies
    from seals.models import Seal

    sender, path, data, _ = gift
    assert post(sender, data, path + "/share").status_code == 200
    user = get_user_model().objects.create_user(
        username="friend", email=data["email"].lower()
    )
    verify("friend")
    studio_cookies(user)
    assert Seal.objects.filter(owner=user, shared_by="Ricardo").exists()
