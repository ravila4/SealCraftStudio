"""Deployment boundary tests without Railway or a live HTTP listener."""

from io import BytesIO
from unittest.mock import patch
from wsgiref.util import setup_testing_defaults

import pytest

import railway_app


def request(app, path="/", host="studio.example.org", method="GET", **headers):
    environ = {}
    setup_testing_defaults(environ)
    environ.update(PATH_INFO=path, HTTP_HOST=host, REQUEST_METHOD=method, **headers)
    response = {}

    def start(status, response_headers):
        response.update(status=int(status.split()[0]), headers=dict(response_headers))

    response["body"] = b"".join(app(environ, start))
    return response


@pytest.fixture
def application(tmp_path, monkeypatch):
    volume = tmp_path / "volume"
    root = volume / "library" / "v1" / "payload"
    root.mkdir(parents=True)
    monkeypatch.setenv("RAILWAY_VOLUME_MOUNT_PATH", str(volume))
    monkeypatch.setenv("SEALCRAFT_DATA_ROOT", str(root))
    monkeypatch.setenv("SEALCRAFT_HOST", "studio.example.org")
    monkeypatch.setattr(railway_app.library, "DATA_ROOT", root)
    with patch.object(railway_app, "verify") as verify:
        app = railway_app.create_application()
        verify.assert_called_once_with(root)
    return app


def test_public_host_serves_studio(application):
    response = request(application)
    assert response["status"] == 200
    assert b"SealCraft" in response["body"]
    assert response["headers"]["X-Content-Type-Options"] == "nosniff"


def test_healthcheck_host_is_only_allowed_on_healthcheck(application):
    assert request(application, "/healthz", "healthcheck.railway.app")["status"] == 200
    assert request(application, "/", "healthcheck.railway.app")["status"] == 403


def test_unknown_host_is_rejected(application):
    assert request(application, host="other.example.org")["status"] == 403


def test_cross_origin_upload_is_rejected(application):
    response = request(
        application,
        "/api/cff-outline",
        method="POST",
        HTTP_ORIGIN="https://other.example.org",
    )
    assert response["status"] == 403


def test_same_origin_upload_reaches_existing_validation(application):
    response = request(
        application,
        "/api/cff-outline",
        method="POST",
        HTTP_ORIGIN="https://studio.example.org",
        CONTENT_TYPE="application/octet-stream",
        CONTENT_LENGTH="0",
        **{"wsgi.input": BytesIO()},
    )
    assert response["status"] == 400
    assert b"cff_unavailable" in response["body"]


def test_accounts_are_unavailable(application):
    assert request(application, "/auth/session")["status"] == 404
    assert request(application, "/seals/")["status"] == 404


def test_startup_requires_library_on_mounted_volume(tmp_path, monkeypatch):
    root = tmp_path / "outside"
    root.mkdir()
    monkeypatch.setenv("RAILWAY_VOLUME_MOUNT_PATH", str(tmp_path / "volume"))
    monkeypatch.setenv("SEALCRAFT_DATA_ROOT", str(root))
    monkeypatch.setenv("SEALCRAFT_HOST", "studio.example.org")
    monkeypatch.setattr(railway_app.library, "DATA_ROOT", root)
    with patch.object(railway_app, "verify") as verify:
        with pytest.raises(ValueError, match="volume"):
            railway_app.create_application()
        verify.assert_not_called()


def test_startup_rejects_unverified_release(tmp_path, monkeypatch):
    root = tmp_path / "volume"
    root.mkdir()
    monkeypatch.setenv("RAILWAY_VOLUME_MOUNT_PATH", str(root))
    monkeypatch.setenv("SEALCRAFT_DATA_ROOT", str(root))
    monkeypatch.setenv("SEALCRAFT_HOST", "studio.example.org")
    monkeypatch.setattr(railway_app.library, "DATA_ROOT", root)
    with pytest.raises(OSError):
        railway_app.create_application()
