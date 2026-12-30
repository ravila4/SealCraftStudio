"""Isolate pytest from any running studio or provider configuration."""

import os
import tempfile
from pathlib import Path

scratch = Path(__file__).resolve().parents[2] / ".scratch"
scratch.mkdir(exist_ok=True)
_test_folder = tempfile.TemporaryDirectory(dir=scratch, prefix="login-tests-")
os.environ.update(
    SEALCRAFT_DEV_DIR=_test_folder.name,
    SEALCRAFT_LOCAL_LOGIN="1",
    SEALCRAFT_LOGIN_MODE="disabled",
    SEALCRAFT_LOCAL_PORT="8765",
)
from .settings import *  # noqa: E402, F403

DATABASES["default"]["TEST"] = {"NAME": str(Path(_test_folder.name) / "test.sqlite")}  # noqa: F405
