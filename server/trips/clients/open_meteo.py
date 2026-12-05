"""
Open-Meteo hourly forecasts (free, no key): https://open-meteo.com/en/docs

One request can carry many locations (comma-separated latitude/longitude
lists) and returns a list with one forecast per location. We ask for 10 days
of hourly wind, gusts, rain and snowfall in mph and inches, with Unix
timestamps in GMT. Rain and snowfall are the amount that fell in the hour
before each timestamp, so they read directly as inches per hour.

Locations are rounded to 0.1 degrees (about 7 miles), close to the weather
models' own grid spacing. Nearby checkpoints then share one forecast, and the
cache is reused across routes and requests.

In production the requests can go through a Cloudflare Worker instead
(settings.OPEN_METEO_PROXY_URL), because Open-Meteo counts its free limits per
IP and Render's outbound IPs are shared. See open-meteo-proxy/worker.js.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

import requests
from django.conf import settings
from django.core.cache import cache

from . import ExternalServiceError

logger = logging.getLogger(__name__)

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
TIMEOUT_SECONDS = (5, 20)
FORECAST_DAYS = 10  # departure up to 7 days out + a multi-day trip
HOURLY_VARIABLES = ("wind_speed_10m", "wind_gusts_10m", "rain", "showers", "snowfall")
BATCH_SIZE = 100  # locations per request; keeps the URL a sensible length
MAX_PARALLEL_REQUESTS = 4
CACHE_SECONDS = 30 * 60  # forecasts update about hourly
GRID_DEGREES = 0.1

LatLon = tuple[float, float]


class WeatherError(ExternalServiceError):
    pass


@dataclass(frozen=True)
class WeatherSample:
    time: int  # Unix seconds (UTC) of the forecast hour used
    wind_mph: float | None
    gust_mph: float | None
    rain_in_per_hr: float | None
    snow_in_per_hr: float | None


@dataclass(frozen=True)
class HourlyForecast:
    times: list[int]
    wind_mph: list[float | None]
    gust_mph: list[float | None]
    rain_in: list[float | None]
    snow_in: list[float | None]

    def hour_index(self, when: datetime) -> int | None:
        """Index of the forecast hour nearest to `when`, or None outside the forecast."""
        if not self.times:
            return None
        index = round((when.timestamp() - self.times[0]) / 3600)
        return index if 0 <= index < len(self.times) else None

    def at(self, when: datetime) -> WeatherSample | None:
        i = self.hour_index(when)
        if i is None:
            return None
        return WeatherSample(
            time=self.times[i],
            wind_mph=self.wind_mph[i],
            gust_mph=self.gust_mph[i],
            rain_in_per_hr=self.rain_in[i],
            snow_in_per_hr=self.snow_in[i],
        )


def grid_point(lat: float, lon: float) -> LatLon:
    return round(lat, 1), round(lon, 1)


def _cache_key(point: LatLon) -> str:
    return f"open-meteo:v2:{point[0]:.1f}:{point[1]:.1f}"


def _parse(location: dict) -> HourlyForecast:
    hourly = location["hourly"]
    # Both components are hourly liquid precipitation. Snowfall is scored separately.
    # Use the reported decimal amounts so 0.09 + 0.01 reaches the 0.10 risk threshold.
    rain = [
        float(Decimal(str(steady)) + Decimal(str(showers))) if steady is not None and showers is not None else None
        for steady, showers in zip(hourly["rain"], hourly["showers"], strict=True)
    ]
    return HourlyForecast(
        times=hourly["time"],
        wind_mph=hourly["wind_speed_10m"],
        gust_mph=hourly["wind_gusts_10m"],
        rain_in=rain,
        snow_in=hourly["snowfall"],
    )


def _endpoint() -> tuple[str, dict[str, str]]:
    """Open-Meteo itself, or the proxy from settings with its token. Open-Meteo never sees the token."""
    if settings.OPEN_METEO_PROXY_URL:
        return settings.OPEN_METEO_PROXY_URL, {"Authorization": f"Bearer {settings.OPEN_METEO_PROXY_TOKEN}"}
    return FORECAST_URL, {}


def _reason(response: requests.Response) -> str:
    """Open-Meteo explains refusals in a JSON `reason` (e.g. which rate limit was hit)."""
    try:
        body = response.json()
    except ValueError:
        body = None
    reason = body.get("reason") if isinstance(body, dict) else None
    return str(reason or response.text or "no reason given")[:200]


def _fetch_batch(points: Sequence[LatLon]) -> dict[LatLon, HourlyForecast]:
    url, headers = _endpoint()
    params = {
        "latitude": ",".join(f"{lat:.1f}" for lat, _ in points),
        "longitude": ",".join(f"{lon:.1f}" for _, lon in points),
        "hourly": ",".join(HOURLY_VARIABLES),
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",
        "timeformat": "unixtime",
        "timezone": "GMT",
        "forecast_days": FORECAST_DAYS,
    }
    try:
        response = requests.get(url, params=params, headers=headers, timeout=TIMEOUT_SECONDS)
    except requests.Timeout as exc:
        raise WeatherError("The weather service did not answer in time. Try again.", status=504) from exc
    except requests.RequestException as exc:
        raise WeatherError("Could not reach the weather service.") from exc

    if not response.ok:
        logger.warning("Forecast request for %d locations failed (%d): %s", len(points), response.status_code, _reason(response))
    if response.status_code == 429:
        raise WeatherError("The weather service's free limit is reached. Try again later.", status=503)
    if not response.ok:
        raise WeatherError(f"The weather service returned an error ({response.status_code}).")

    body = response.json()
    locations = body if isinstance(body, list) else [body]  # a single location comes back unwrapped
    if len(locations) != len(points):
        raise WeatherError("The weather service returned an unexpected response.")
    return {point: _parse(location) for point, location in zip(points, locations)}


def fetch_forecasts(locations: Iterable[LatLon]) -> dict[LatLon, HourlyForecast]:
    """
    Forecasts keyed by grid point (see `grid_point`). Cached points are not
    fetched again; the rest go out in parallel batches.
    """
    wanted = list(dict.fromkeys(grid_point(lat, lon) for lat, lon in locations))
    if not wanted:
        return {}

    cached = cache.get_many([_cache_key(p) for p in wanted])
    forecasts = {p: cached[_cache_key(p)] for p in wanted if _cache_key(p) in cached}
    missing = [p for p in wanted if p not in forecasts]

    batches = [missing[i : i + BATCH_SIZE] for i in range(0, len(missing), BATCH_SIZE)]
    if batches:
        with ThreadPoolExecutor(max_workers=min(MAX_PARALLEL_REQUESTS, len(batches))) as pool:
            for fetched in pool.map(_fetch_batch, batches):
                forecasts.update(fetched)
                cache.set_many({_cache_key(p): f for p, f in fetched.items()}, CACHE_SECONDS)

    return forecasts
