"""Settings for pytest: the real settings plus fixed values, so tests never depend on a local .env."""

import os

os.environ.setdefault("DJANGO_SECRET_KEY", "test-only-key")

from .settings import *

CORS_ALLOWED_ORIGINS = ["http://localhost:5173"]
TOMTOM_API_KEY = "test-key"
OPEN_METEO_PROXY_URL = ""
OPEN_METEO_PROXY_TOKEN = ""
