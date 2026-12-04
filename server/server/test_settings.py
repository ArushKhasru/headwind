"""Settings for pytest: the real settings plus fixed values, so tests never depend on a local .env."""

import os

os.environ.setdefault("DJANGO_SECRET_KEY", "test-only-key")

from .settings import *  # noqa: E402,F403

CORS_ALLOWED_ORIGINS = ["http://localhost:5173"]
TOMTOM_API_KEY = "test-key"
