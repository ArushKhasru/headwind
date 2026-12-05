"""
Django settings for the Headwind API.

Everything that differs between a laptop and production (secret key, debug,
allowed hosts, CORS origins, API keys) comes from environment variables.
For local work, copy `.env.example` to `.env`; it is loaded below and never
committed.
"""

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


def env_bool(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


DEBUG = env_bool("DJANGO_DEBUG", default=False)

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured("DJANGO_SECRET_KEY must be set when DJANGO_DEBUG is off.")
    SECRET_KEY = "dev-only-insecure-key"  # never used in production: see the check above

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")

# Render sets RENDER=true and RENDER_EXTERNAL_HOSTNAME (e.g. headwind-api.onrender.com) on its services.
# Its health checks use that hostname; its port detector calls localhost, which the default above keeps.
ON_RENDER = env_bool("RENDER")
if render_host := os.environ.get("RENDER_EXTERNAL_HOSTNAME", "").strip():
    ALLOWED_HOSTS.append(render_host)


# Application definition
# The API has no users, admin pages or sessions, so only what DRF needs is installed.

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "trips",
]

MIDDLEWARE = [
    "django.middleware.gzip.GZipMiddleware",  # first, so it compresses the final response (plans are ~110 KB -> ~16 KB)
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",  # must run before CommonMiddleware
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"


# HTTPS. Render ends TLS at its edge, redirects http:// to https:// itself, and tells
# Django the original scheme in X-Forwarded-Proto. Only trust that header behind Render.

if ON_RENDER:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
if not DEBUG:
    SECURE_HSTS_SECONDS = int(os.environ.get("DJANGO_HSTS_SECONDS", "86400"))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    CSRF_COOKIE_SECURE = True
    SESSION_COOKIE_SECURE = True
    SILENCED_SYSTEM_CHECKS = [
        "security.W008",  # SECURE_SSL_REDIRECT: the host redirects to HTTPS, so health checks stay plain HTTP
        "security.W021",  # SECURE_HSTS_PRELOAD: only a domain we own could go on the preload list
    ]


# Database: only Django's own tables live here; trip plans are not stored.

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}


# Cache: weather forecasts (30 min) and place searches (24 h).
# In-process memory for now; production settings may swap the backend.

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "headwind",
        "OPTIONS": {"MAX_ENTRIES": 5000},
    }
}


# Internationalization

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True


# Static files (only the DRF browsable API uses them)

STATIC_URL = "static/"


# CORS: the React app runs on another origin (Vite dev server, then Vercel).

CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS", "http://localhost:5173")


# Django REST Framework: a public, read-only-style API with no login.

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    "UNAUTHENTICATED_USER": None,
    "DEFAULT_RENDERER_CLASSES": (
        ["rest_framework.renderers.JSONRenderer", "rest_framework.renderers.BrowsableAPIRenderer"]
        if DEBUG
        else ["rest_framework.renderers.JSONRenderer"]
    ),
    # Per-IP limits that keep the free TomTom / Open-Meteo quotas safe on a public demo.
    "DEFAULT_THROTTLE_CLASSES": ["trips.throttling.ClientIPScopedRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {
        "plan": os.environ.get("THROTTLE_PLAN", "60/hour"),
        "places": os.environ.get("THROTTLE_PLACES", "60/minute"),
    },
}

# Which address the rate limits count by: see trips/throttling.py.
TRUST_CF_CONNECTING_IP = ON_RENDER


# Third-party API keys

TOMTOM_API_KEY = os.environ.get("TOMTOM_API_KEY", "")

# Open-Meteo needs no key but counts its free limits per IP address, and hosts such as
# Render share outbound IPs between customers. OPEN_METEO_PROXY_URL sends forecast requests
# through the Cloudflare Worker in open-meteo-proxy/ instead; leave it empty to call
# Open-Meteo directly.
OPEN_METEO_PROXY_URL = os.environ.get("OPEN_METEO_PROXY_URL", "").strip()
OPEN_METEO_PROXY_TOKEN = os.environ.get("OPEN_METEO_PROXY_TOKEN", "").strip()
if OPEN_METEO_PROXY_URL and not OPEN_METEO_PROXY_TOKEN:
    raise ImproperlyConfigured("OPEN_METEO_PROXY_TOKEN must be set when OPEN_METEO_PROXY_URL is.")


# Logging: warnings from the API clients (for example why Open-Meteo refused a request)
# go to stderr, which Render shows in the service's logs.

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"plain": {"format": "%(levelname)s %(name)s: %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "plain"}},
    "loggers": {"trips": {"handlers": ["console"], "level": "INFO"}},
}
