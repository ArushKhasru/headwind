"""HTTP clients for the third-party APIs (TomTom, Open-Meteo)."""

from __future__ import annotations


class ExternalServiceError(Exception):
    """A third-party API failed. `message` is safe to show to the user; `status` is the HTTP status for our API."""

    status = 502

    def __init__(self, message: str, *, status: int | None = None):
        super().__init__(message)
        self.message = message
        if status is not None:
            self.status = status
