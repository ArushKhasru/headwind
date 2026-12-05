"""Gunicorn settings for production (Render). Gunicorn reads this file from the working directory."""

import os

bind = f"0.0.0.0:{os.environ.get('PORT', '8000')}"

# One process, because the forecast cache and the rate-limit counters live in its memory.
workers = 1
# Threads let that process serve several requests while a plan waits on TomTom and Open-Meteo.
threads = int(os.environ.get("GUNICORN_THREADS", "4"))
# A plan on a cold free instance can take well over gunicorn's default of 30 seconds.
timeout = 120

accesslog = "-"
