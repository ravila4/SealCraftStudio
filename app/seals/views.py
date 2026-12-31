import json
import shutil
import subprocess
from pathlib import Path
from uuid import UUID

from django.db.models import F
from django.http import JsonResponse
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .models import Seal, collect_gifts


def seal_session(request):
    if request.user.is_authenticated:
        return salted_hmac(
            "seals", request.session.session_key, algorithm="sha256"
        ).hexdigest()


def access_error(request):
    if not request.user.is_authenticated:
        return JsonResponse({}, status=401)
    if not constant_time_compare(
        request.headers.get("X-Seal-Session", ""), seal_session(request)
    ):
        return JsonResponse({}, status=403)


def decode(body, updating):
    data = json.loads(body.decode("utf8"))
    fields = {
        "title": 120,
        "englishName": 120,
        "chineseName": 120,
        "description": 2000,
        "status": 8,
    }
    if not isinstance(data, dict):
        raise ValueError
    if not updating or "document" in data:
        fields["document"] = 4194304
        fields["preview"] = 262144
    if set(data) != set(fields) | (
        {"revision"} if updating else set()
    ):
        raise ValueError
    for key, limit in fields.items():
        value = data[key]
        if not isinstance(value, str) or len(value) > limit or "\0" in value:
            raise ValueError
        value.encode()
    if updating and (
        type(data["revision"]) is not int or not 1 <= data["revision"] < 2147483647
    ):
        raise ValueError
    if not data["title"].strip() or data["status"] not in ("draft", "finished"):
        raise ValueError
    details = dict(
        title=data["title"].strip(),
        english_name=data["englishName"],
        chinese_name=data["chineseName"],
        description=data["description"],
        status=data["status"],
    )
    if "document" not in data:
        return details, data["revision"]
    # Run the same bounded document decoder as Studio with no inherited secrets.
    result = subprocess.run(
        [
            shutil.which("node") or "node",
            "--max-old-space-size=96",
            Path(__file__).with_name("validate.cjs"),
        ],
        input=data["document"].encode(),
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        timeout=4,
        env={},
        check=True,
    )
    summary = json.loads(result.stdout)
    if "\0" in summary["inscription"]:
        raise ValueError
    return dict(
        details,
        document=data["document"],
        preview=data["preview"],
        **summary,
    ), data.get("revision")


def item(row):
    return {
        "id": str(row.pk),
        "title": row.title,
        "englishName": row.english_name,
        "chineseName": row.chinese_name,
        "description": row.description,
        "inscription": row.inscription,
        "shape": row.shape,
        "status": row.status,
        "updated": row.updated.isoformat(),
        "revision": row.revision,
        "sharedBy": row.shared_by,
        "message": row.message,
    }


@require_POST
def delete_seal(request, pk):
    if denied := access_error(request):
        return denied
    if request.content_type != "application/json" or len(request.body) > 1024:
        return JsonResponse({}, status=400)
    try:
        data = json.loads(request.body.decode("utf8"))
    except (ValueError, RecursionError):
        return JsonResponse({}, status=400)
    if not isinstance(data, dict) or set(data) != {"revision"}:
        return JsonResponse({}, status=400)
    revision = data["revision"]
    if type(revision) is not int or not 1 <= revision <= 2147483647:
        return JsonResponse({}, status=400)
    target = Seal.objects.filter(owner=request.user, pk=pk)
    deleted, _ = target.filter(revision=revision).delete()
    if not deleted:
        return JsonResponse({}, status=409 if target.exists() else 404)
    return JsonResponse({})


@require_GET
def preview(request, pk):
    if denied := access_error(request):
        return denied
    row = Seal.objects.filter(owner=request.user, pk=pk).first()
    if row is None:
        return JsonResponse({}, status=404)
    if not row.preview:
        # Studio draws this seal from its document.
        return JsonResponse({**item(row), "document": row.document})
    dimensions = json.loads(row.document)["state"].get("dimensions")
    return JsonResponse({**item(row), "preview": row.preview, "dimensions": dimensions})


@require_http_methods(["GET", "POST"])
def designs(request, pk=None):
    if denied := access_error(request):
        return denied
    owned = Seal.objects.filter(owner=request.user)
    if request.method == "GET" and pk is None:
        collect_gifts(request.user)
        return JsonResponse(
            {
                "items": [
                    item(row)
                    for row in owned.defer("document", "preview").order_by(
                        "-updated", "id"
                    )
                ]
            }
        )
    if pk:
        target = owned.filter(pk=pk)
        if request.method == "POST":
            target = target.defer("document", "preview")
        row = target.first()
        if row is None:
            return JsonResponse({}, status=404)
        if request.method == "GET":
            return JsonResponse({**item(row), "document": row.document})
    if request.content_type != "application/json":
        return JsonResponse({}, status=415)
    try:
        if pk is None:
            key = UUID(request.headers.get("Idempotency-Key", ""))
        fields, revision = decode(request.body, pk is not None)
    except (ValueError, RecursionError, subprocess.CalledProcessError):
        return JsonResponse({}, status=400)
    except (OSError, subprocess.TimeoutExpired):
        return JsonResponse({}, status=503)
    if pk is None:
        row, created = Seal.objects.get_or_create(
            owner=request.user, create_key=key, defaults=fields
        )
        if not created and (
            row.revision != 1 or any(getattr(row, k) != v for k, v in fields.items())
        ):
            return JsonResponse({}, status=409)
        return JsonResponse(item(row), status=201 if created else 200)
    now = timezone.now()
    changed = owned.filter(pk=pk, revision=revision).update(
        **fields, revision=F("revision") + 1, updated=now
    )
    if not changed:
        return JsonResponse({}, status=409)
    for name, value in fields.items():
        setattr(row, name, value)
    row.revision = revision + 1
    row.updated = now
    return JsonResponse(item(row))
