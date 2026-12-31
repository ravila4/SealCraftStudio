import json
import sqlite3
from uuid import uuid4
import subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

import pytest
from django.contrib.auth import get_user_model
from django.db import connection, connections
from django.test import Client
from seal_login import studio_cookies

pytestmark = pytest.mark.django_db(transaction=True)
host = "127.0.0.1:8765"
url = "/seals/"


def signed(name):
    user = get_user_model().objects.create_user(
        username=name, email=name + "@example.invalid"
    )
    client = Client(
        enforce_csrf_checks=True, HTTP_HOST=host, HTTP_ORIGIN="http://" + host
    )
    for name, value in studio_cookies(user).items():
        client.cookies[name] = value
    session = client.get("/auth/session").json()
    client.defaults.update(
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        HTTP_X_CSRFTOKEN=session["csrf"],
        HTTP_X_SEAL_SESSION=session["sealSession"],
    )
    return client


@pytest.fixture
def body():
    script = "const C=require('./creator'), D=require('./design-file');process.stdout.write(D.encode(C.create([],'王安'),[]))"
    raw = subprocess.check_output(
        ["node", "-e", script], cwd=Path(__file__).parents[1] / "web", text=True
    )
    return dict(
        document=raw,
        preview="<svg/>",
        title="Library",
        englishName="Longevity",
        chineseName="長壽",
        description="red stamp",
        status="draft",
    )


def post(client, data, path=url):
    return client.post(path, data, content_type="application/json")


def test_edit_details_preserves_artwork_and_checks_revision(body):
    client = signed("details")
    original = post(client, body).json()
    path = url + original["id"]
    details = {k: v for k, v in body.items() if k not in ("document", "preview")}
    details.update(title="Renamed", description="New notes", revision=1)
    assert post(client, details, path).status_code == 200
    saved = client.get(path).json()
    assert saved["document"] == body["document"]
    assert client.get(path + "/preview").json()["preview"] == body["preview"]
    assert saved["inscription"] == original["inscription"]
    assert saved["title"] == "Renamed" and saved["description"] == "New notes"
    assert post(client, details, path).status_code == 409
    assert post(client, {**details, "revision": 2, "shape": "circle"}, path).status_code == 400


def test_delete_requires_owner_session_and_current_revision(body):
    owner, other = signed("owner"), signed("other")
    path = url + post(owner, body).json()["id"]
    remove = path + "/delete"
    revision = {"revision": 1}
    assert owner.get(remove).status_code == 405
    assert post(other, revision, remove).status_code == 404
    assert owner.post(
        remove, revision, content_type="application/json", HTTP_X_SEAL_SESSION="expired"
    ).status_code == 403
    for invalid in ({}, {"revision": True}, {"revision": 0}, {**revision, "all": True}):
        assert post(owner, invalid, remove).status_code == 400
    assert post(owner, {**body, **revision}, path).status_code == 200
    assert post(owner, revision, remove).status_code == 409
    assert owner.get(path).json()["revision"] == 2
    assert post(owner, {"revision": 2}, remove).status_code == 200
    assert owner.get(path).status_code == 404
    assert owner.get(url).json()["items"] == []


def test_private_collection(body):
    a, b = signed("alpha"), signed("beta")
    assert Client(HTTP_HOST=host).get(url).status_code == 401
    row = post(a, body).json()
    path = url + row["id"]
    assert a.get(path).json()["document"] == body["document"]
    assert b.get(url).json()["items"] == []
    assert b.get(path).status_code == 404
    assert post(b, {**body, "revision": 1}, path).status_code == 404
    assert post(a, {**body, "owner": 2}).status_code == 400
    assert "document" not in a.get(url).json()["items"][0]
    assert "no-store" in a.get(path)["Cache-Control"]


def test_stored_preview_replaces_the_document(body):
    client = signed("alpha")
    row = post(client, body).json()
    path = url + row["id"]
    assert client.get(path + "/preview").json() == {
        **row,
        "preview": "<svg/>",
        "dimensions": None,
    }
    assert "preview" not in client.get(url).json()["items"][0]
    assert "preview" not in client.get(path).json()


def test_preview_follows_the_saved_revision(body):
    client = signed("alpha")
    path = url + post(client, body).json()["id"]
    document = json.loads(body["document"])
    document["state"]["dimensions"] = {"width": 50, "height": 45}
    change = {
        **body,
        "revision": 1,
        "preview": "<svg>new</svg>",
        "document": json.dumps(document),
    }
    assert post(client, change, path).status_code == 200
    saved = client.get(path + "/preview").json()
    assert (saved["preview"], saved["revision"]) == ("<svg>new</svg>", 2)
    assert saved["dimensions"] == {"width": 50, "height": 45}


def test_seal_without_preview_returns_its_document(body):
    client = signed("alpha")
    path = url + post(client, {**body, "preview": ""}).json()["id"]
    assert client.get(path + "/preview").json() == client.get(path).json()


def test_preview_is_private(body):
    owner = signed("alpha")
    path = url + post(owner, body).json()["id"] + "/preview"
    assert Client(HTTP_HOST=host).get(path).status_code == 401
    assert owner.get(path, HTTP_X_SEAL_SESSION="expired").status_code == 403
    assert signed("beta").get(path).status_code == 404
    assert post(owner, body, path).status_code == 405
    assert "no-store" in owner.get(path)["Cache-Control"]


def test_guards(body):
    a = signed("alpha")
    assert (
        a.post(
            url,
            body,
            content_type="application/json",
            HTTP_ORIGIN="https://invalid.example",
        ).status_code
        == 403
    )
    assert a.get(url, HTTP_X_SEAL_SESSION="expired").status_code == 403
    del a.defaults["HTTP_X_CSRFTOKEN"]
    assert post(a, body).status_code == 403


def test_validation(body):
    a = signed("alpha")
    invalid = json.loads(body["document"])
    invalid["state"]["positions"][0]["scale"] = 100
    for change in [
        {"document": json.dumps(invalid)},
        {"document": "{}"},
        {"title": "甲" * 121},
        {"status": "sold"},
        {"document": "a" * (4 * 1024 * 1024 + 1)},
        {"revision": 0},
        {"preview": None},
        {"preview": "a" * 262145},
    ]:
        assert post(a, {**body, **change}).status_code in (400, 413)
    assert not a.get(url).json()["items"]


def test_conflicting_writers(body):
    a = signed("alpha")
    path = url + post(a, body).json()["id"]

    def write(title):
        try:
            client = Client(enforce_csrf_checks=True, **a.defaults)
            client.cookies = a.cookies.copy()
            return post(
                client, {**body, "title": title, "revision": 1}, path
            ).status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(write, ["first", "second"])) == [200, 409]
    assert a.get(path).json()["revision"] == 2


def test_restorable_snapshot(body, tmp_path):
    a = signed("alpha")
    row = post(a, body).json()
    with sqlite3.connect(tmp_path / "backup.sqlite") as backup:
        connection.connection.backup(backup)
        with sqlite3.connect(":memory:") as restored:
            backup.backup(restored)
            assert restored.execute("pragma integrity_check").fetchone() == ("ok",)
            assert not restored.execute("pragma foreign_key_check").fetchall()
            assert restored.execute(
                "select username,document,revision from seals_seal join auth_user on auth_user.id=owner_id where seals_seal.id=?",
                (row["id"].replace("-", ""),),
            ).fetchone() == ("alpha", body["document"], 1)


def test_whole_snapshot(body):
    client = signed("alpha")
    source = dict.fromkeys(
        (
            "title",
            "creator",
            "holder",
            "provider",
            "dataset",
            "record",
            "sourceId",
            "license",
            "notice",
        ),
        "Synthetic",
    )
    source.update(
        url="https://example.invalid", cropSha256="a" * 64, svgSha256="b" * 64
    )
    whole = dict(
        id="fixture",
        viewBox="0 0 10 10",
        fillRule="evenodd",
        path="M0 0 L10 0 L10 10 L0 10 Z",
        source=source,
    )

    def document():
        return json.dumps(
            {"format": "SealCraft-design", "version": 4, "state": {"whole": whole}}
        )

    raw = document()
    row = post(client, {**body, "document": raw}).json()
    assert row["shape"] == "whole"
    assert client.get(url + row["id"]).json()["document"] == raw
    whole["path"] = "<svg/>"
    assert post(client, {**body, "document": document()}).status_code == 400
    assert len(client.get(url).json()["items"]) == 1


def test_byte_limit(body):
    client = signed("alpha")
    padded = body["document"] + " " * (4194304 - len(body["document"].encode()))
    assert post(client, {**body, "document": padded}).status_code == 201
    assert post(client, {**body, "document": padded + " "}).status_code == 400


def test_conflicting_source_identity(body):
    client = signed("alpha")
    document = json.loads(body["document"])
    source = dict.fromkeys(
        "title creator holder provider dataset record sourceId license notice".split(),
        "Synthetic",
    )
    source.update(
        url="https://example.invalid", cropSha256="a" * 64, svgSha256="b" * 64
    )
    for position in document["state"]["positions"]:
        record = dict(
            id="same",
            character=position["char"],
            readingStatus="source_label",
            path="M0 0 L10 0 L10 10 Z",
            fillRule="evenodd",
            source=source,
        )
        position.update(autoForm=False, form=dict(kind="source-svg", record=record))
    assert post(client, {**body, "document": json.dumps(document)}).status_code == 400
    assert not client.get(url).json()["items"]


def test_lost_create_response(body):
    client = signed("alpha")
    client.defaults["HTTP_IDEMPOTENCY_KEY"] = "39d019ca-2ec2-45fe-807e-7c33fab79ed4"
    first = post(client, body)
    assert first.status_code == 201
    assert post(client, body).json() == first.json()
    assert len(client.get(url).json()["items"]) == 1
    assert post(client, {**body, "title": "different"}).status_code == 409
    other = signed("beta")
    other.defaults["HTTP_IDEMPOTENCY_KEY"] = client.defaults["HTTP_IDEMPOTENCY_KEY"]
    assert post(other, body).json()["id"] != first.json()["id"]


def test_create_key_required(body):
    client = signed("alpha")
    for invalid in ("", "invalid"):
        client.defaults["HTTP_IDEMPOTENCY_KEY"] = invalid
        assert post(client, body).status_code == 400
    del client.defaults["HTTP_IDEMPOTENCY_KEY"]
    assert post(client, body).status_code == 400
    assert not client.get(url).json()["items"]


def test_create_retry_after_edit(body):
    client = signed("alpha")
    first = post(client, body).json()
    path = url + first["id"]
    change = {**body, "title": "Edited", "revision": 1}
    assert post(client, change, path).status_code == 200
    assert post(client, body).status_code == 409
    assert client.get(path).json()["title"] == "Edited"
    client.defaults["HTTP_IDEMPOTENCY_KEY"] = str(uuid4())
    assert post(client, body).json()["id"] != first["id"]


def test_checksum_only_source_needs_legacy_record(body):
    client = signed("alpha")
    doc = json.loads(body["document"])
    doc["state"]["positions"][0].update(
        autoForm=False,
        form=dict(kind="source", id="unavailable", traceChecksum="12345678"),
    )
    assert post(client, {**body, "document": json.dumps(doc)}).status_code == 400
    assert client.get(url).json()["items"] == []


def test_repeated_embedded_form_requires_consistent_metadata(body):
    client = signed("alpha")
    doc = json.loads(body["document"])
    doc["state"]["inscriptionText"] = "王王"
    first, second = doc["state"]["positions"]
    second["char"] = first["char"]
    source = dict.fromkeys(
        "title creator holder provider dataset record sourceId license notice".split(),
        "Synthetic",
    )
    source.update(
        url="https://example.invalid", cropSha256="a" * 64, svgSha256="b" * 64
    )
    record = dict(
        id="shared",
        character="王",
        readingStatus="source_label",
        path="M0 0 L10 0 L10 10 Z",
        fillRule="evenodd",
        source=source,
    )
    for position in (first, second):
        position.update(autoForm=False, form=dict(kind="source-svg", record=record))
    raw = json.dumps(doc)
    result = post(client, {**body, "document": raw})
    assert result.status_code == 201
    path = url + result.json()["id"]
    second["form"]["record"] = {**record, "source": {**source, "title": "Conflicting"}}
    assert (
        post(
            client, {**body, "revision": 1, "document": json.dumps(doc)}, path
        ).status_code
        == 400
    )
    assert client.get(path).json()["document"] == raw


def test_unsupported_node_edits_cannot_replace_saved_design(body):
    client = signed("alpha")
    path = url + post(client, body).json()["id"]
    original = client.get(path).json()
    doc = json.loads(body["document"])
    doc["state"]["positions"][0]["edits"]["balanced"] = [[[1, 2], [3, 4]]]
    changed = {**body, "document": json.dumps(doc)}
    assert post(client, {**changed, "revision": 1}, path).status_code == 400
    assert client.get(path).json() == original
    client.defaults["HTTP_IDEMPOTENCY_KEY"] = str(uuid4())
    assert post(client, changed).status_code == 400


def test_logout_marks_only_the_ended_credential():
    client = signed("owner")
    marker = client.defaults["HTTP_X_SEAL_SESSION"]
    assert marker and marker not in [cookie.value for cookie in client.cookies.values()]
    assert client.get("/auth/session").json()["sealSession"] == marker
    rejected = client.post("/auth/logout", HTTP_X_CSRFTOKEN="bad")
    assert rejected.status_code == 403 and "X-Seal-Session" not in rejected
    assert client.get("/auth/session").json()["sealSession"] == marker
    ended = client.post("/auth/logout", HTTP_X_SEAL_SESSION="untrusted")
    assert ended.status_code == 200 and ended["X-Seal-Session"] == marker
    anonymous = client.get("/auth/session").json()
    assert anonymous["sealSession"] is None
    again = client.post("/auth/logout", HTTP_X_CSRFTOKEN=anonymous["csrf"])
    assert again.status_code == 200 and "X-Seal-Session" not in again
