"""
TomTom Routing API (truck routes) and Search API (place autocomplete).

Docs:
  https://docs.tomtom.com/routing-api/documentation/tomtom-maps/calculate-route
  https://docs.tomtom.com/search-api/documentation/search-service/fuzzy-search

Free tier: 20,000 routing and 2,500 search requests per month, so search
results are cached for a day and the frontend debounces typing.
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import quote

import requests
from django.conf import settings
from django.core.cache import cache

from . import ExternalServiceError

BASE_URL = "https://api.tomtom.com"
TIMEOUT_SECONDS = (5, 25)  # (connect, read); long truck routes with alternatives take a few seconds

KG_PER_LB = 0.45359237
METERS_PER_MILE = 1609.344

# TomTom wants the whole vehicle's weight; the user enters the load. An empty
# tractor-trailer weighs roughly 35,000 lb, so gross = tare + load.
TRUCK_TARE_LB = 35_000

SEARCH_COUNTRIES = "US,CA"
SEARCH_CACHE_SECONDS = 24 * 3600

LatLon = tuple[float, float]


class TomTomError(ExternalServiceError):
    pass


class NoRouteFound(TomTomError):
    status = 422


@dataclass(frozen=True)
class RouteOption:
    points: list[LatLon]
    length_miles: float
    duration_seconds: int
    traffic_delay_seconds: int


@dataclass(frozen=True)
class Place:
    label: str
    lat: float
    lon: float
    kind: str  # TomTom result type: "Geography", "Point Address", "POI", ...


def _api_key() -> str:
    key = settings.TOMTOM_API_KEY.strip()
    if not key:
        raise TomTomError("The server has no TomTom API key (TOMTOM_API_KEY).", status=500)
    return key


def _error_detail(response: requests.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return ""
    detailed = body.get("detailedError") or {}
    error = body.get("error") or {}
    return detailed.get("code") or detailed.get("message") or error.get("description") or ""


def _get(url: str, params: dict) -> dict:
    try:
        response = requests.get(url, params={**params, "key": _api_key()}, timeout=TIMEOUT_SECONDS)
    except requests.Timeout as exc:
        raise TomTomError("TomTom did not answer in time. Try again.", status=504) from exc
    except requests.RequestException as exc:
        raise TomTomError("Could not reach TomTom.") from exc

    if response.ok:
        return response.json()

    detail = _error_detail(response)
    if response.status_code == 403:
        raise TomTomError("TomTom rejected the API key or the free quota is used up.")
    if response.status_code == 429:
        raise TomTomError("Too many requests to TomTom. Wait a moment and try again.", status=503)
    if response.status_code == 400 and ("NO_ROUTE" in detail.upper() or "not connected" in detail.lower()):
        raise NoRouteFound("No truck route connects these places.")
    raise TomTomError(f"TomTom returned an error ({response.status_code}).")


def _parse_route(route: dict) -> RouteOption:
    summary = route["summary"]
    points = [(p["latitude"], p["longitude"]) for leg in route["legs"] for p in leg["points"]]
    return RouteOption(
        points=points,
        length_miles=summary["lengthInMeters"] / METERS_PER_MILE,
        duration_seconds=int(summary["travelTimeInSeconds"]),
        traffic_delay_seconds=int(summary.get("trafficDelayInSeconds", 0)),
    )


def calculate_truck_routes(
    locations: Sequence[LatLon],
    *,
    depart_at: datetime | None,
    load_lb: float,
    max_alternatives: int = 2,
) -> list[RouteOption]:
    """
    Fastest truck route through `locations` (origin, optional via points, destination)
    plus up to `max_alternatives` alternatives. TomTom may return fewer than asked.
    `depart_at=None` means "now" (TomTom's default).
    """
    params = {
        "travelMode": "truck",
        "vehicleCommercial": "true",
        "vehicleWeight": round((TRUCK_TARE_LB + load_lb) * KG_PER_LB),
        "routeType": "fastest",
        "traffic": "true",
        "maxAlternatives": max_alternatives,
    }
    if depart_at is not None:
        if depart_at.tzinfo is None:
            raise ValueError("depart_at must be timezone-aware.")
        params["departAt"] = depart_at.isoformat(timespec="seconds")

    path = ":".join(f"{lat:.6f},{lon:.6f}" for lat, lon in locations)
    data = _get(f"{BASE_URL}/routing/1/calculateRoute/{path}/json", params)
    routes = [_parse_route(route) for route in data.get("routes", [])]
    if not routes:
        raise NoRouteFound("No truck route connects these places.")
    return routes


def _place_label(result: dict) -> str:
    address = result.get("address", {}).get("freeformAddress", "")
    poi_name = result.get("poi", {}).get("name")
    return f"{poi_name}, {address}" if poi_name and address else poi_name or address


def search_places(query: str, *, limit: int = 5) -> list[Place]:
    """Autocomplete for the origin/destination fields, cached per normalized query."""
    normalized = " ".join(query.lower().split())
    digest = hashlib.sha256(normalized.encode()).hexdigest()[:32]  # keys must not contain spaces
    cache_key = f"tomtom:search:v1:{limit}:{digest}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    data = _get(
        f"{BASE_URL}/search/2/search/{quote(normalized, safe='')}.json",
        {"typeahead": "true", "limit": limit, "countrySet": SEARCH_COUNTRIES},
    )
    places = [
        Place(label=_place_label(r), lat=r["position"]["lat"], lon=r["position"]["lon"], kind=r.get("type", ""))
        for r in data.get("results", [])
        if "position" in r
    ]
    cache.set(cache_key, places, SEARCH_CACHE_SECONDS)
    return places
