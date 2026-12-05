"""
Plans a trip: routes -> checkpoints -> weather at each ETA -> risk -> ranking,
plus the corridor heatmap. This is the only module that calls the API clients;
everything it uses from `services` is pure and tested on its own.
"""

from __future__ import annotations

import hashlib
import json
import math
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime

from django.core.cache import cache
from django.utils import timezone

from ..clients import open_meteo, tomtom
from ..clients.open_meteo import grid_point
from ..clients.tomtom import RouteOption, TomTomError
from .geometry import (
    Checkpoint,
    LatLon,
    estimate_eta,
    haversine_miles,
    sample_checkpoints,
    simplify_polyline,
)
from .heatmap import HOURS, corridor_grid, hourly_risk
from .ranking import RouteCandidate, format_duration, recommend, summarize_route
from .risk import RiskLevel, classify_checkpoint

ROUTE_IDS = "ABC"
TARGET_ROUTES = 3
DETOUR_OFFSET = 0.2  # detour via point sits this fraction of the trip's straight-line distance off the midpoint
SAME_ROUTE_LENGTH_TOLERANCE = 0.05  # lengths more than 5% apart are always different routes
SAME_ROUTE_MILES = 2.0
SAME_ROUTE_SHARE = 0.9
PLAN_CACHE_SECONDS = 10 * 60
# Open-Meteo's free tier allows 600 forecast locations a minute and counts each location in a
# request. One plan stays under this, so a coast-to-coast trip never trips the limit on its own.
MAX_FORECAST_LOCATIONS = 550
WIDER_INTERVALS_MILES = (25, 50)  # what a trip over that budget is checked at instead, in order


@dataclass(frozen=True)
class TripRequest:
    origin: LatLon
    destination: LatLon
    departure: datetime
    load_lb: int
    interval_miles: int


# --- routes -----------------------------------------------------------------


def detour_points(origin: LatLon, destination: LatLon) -> list[LatLon]:
    """Two via points, one on each side of the straight line, used to force extra alternatives."""
    mid_lat = (origin[0] + destination[0]) / 2
    mid_lon = (origin[1] + destination[1]) / 2
    lon_scale = math.cos(math.radians(mid_lat))
    dx = (destination[1] - origin[1]) * lon_scale
    dy = destination[0] - origin[0]
    length = math.hypot(dx, dy)
    if length == 0:
        return []
    offset = DETOUR_OFFSET * length
    # unit perpendicular (-dy, dx), converted back to degrees of longitude
    return [
        (mid_lat + side * offset * dx / length, mid_lon + side * offset * -dy / length / lon_scale)
        for side in (1, -1)
    ]


def same_route(a: RouteOption, b: RouteOption) -> bool:
    """
    True when `a` follows the same roads as `b`: at least 90% of 11 points
    spread along `a` lie within 2 miles of `b`. Length alone is not enough,
    since two mirror-image detours can have identical length and time.
    """
    if abs(a.length_miles - b.length_miles) > SAME_ROUTE_LENGTH_TOLERANCE * b.length_miles:
        return False
    probes = sample_checkpoints(a.points, a.length_miles / 10)
    reference = [(c.lat, c.lon) for c in sample_checkpoints(b.points, max(0.5, b.length_miles / 400))]
    near = sum(
        1 for probe in probes if min(haversine_miles((probe.lat, probe.lon), p) for p in reference) <= SAME_ROUTE_MILES
    )
    return near >= SAME_ROUTE_SHARE * len(probes)


def find_routes(trip: TripRequest) -> tuple[list[tuple[RouteOption, str]], list[str]]:
    """
    Up to three distinct truck routes, each tagged with where it came from
    ("tomtom" or "detour"). TomTom is asked for two alternatives first; if it
    returns fewer, routes through a via point on each side fill the gap.
    """
    depart_at = trip.departure if trip.departure > timezone.now() else None
    routes = [
        (route, "tomtom")
        for route in tomtom.calculate_truck_routes(
            [trip.origin, trip.destination], depart_at=depart_at, load_lb=trip.load_lb
        )
    ][:TARGET_ROUTES]

    if len(routes) < TARGET_ROUTES:

        def via(point: LatLon) -> list[RouteOption]:
            try:
                return tomtom.calculate_truck_routes(
                    [trip.origin, point, trip.destination],
                    depart_at=depart_at,
                    load_lb=trip.load_lb,
                    max_alternatives=0,
                )
            except TomTomError:
                return []  # a via point can land somewhere unroutable; just skip it

        points = detour_points(trip.origin, trip.destination)
        with ThreadPoolExecutor(max_workers=len(points) or 1) as pool:
            for candidates in pool.map(via, points):
                for candidate in candidates:
                    if len(routes) < TARGET_ROUTES and not any(same_route(candidate, r) for r, _ in routes):
                        routes.append((candidate, "detour"))

    warnings = []
    if len(routes) < TARGET_ROUTES:
        warnings.append(f"Only {len(routes)} distinct truck route(s) found between these places.")
    return routes, warnings


# --- response building ------------------------------------------------------


def _round(value: float | None, digits: int) -> float | None:
    return None if value is None else round(value, digits)


def _iso(moment: datetime) -> str:
    return moment.isoformat(timespec="seconds").replace("+00:00", "Z")


def _checkpoint_payload(checkpoint: Checkpoint, eta: datetime, sample, risk) -> dict:
    return {
        "index": checkpoint.index,
        "mile": round(checkpoint.mile, 1),
        "lat": round(checkpoint.lat, 5),
        "lon": round(checkpoint.lon, 5),
        "eta": _iso(eta),
        "level": risk.level.label if risk.level is not None else None,
        "drivers": risk.drivers,
        "load_raised_wind": risk.load_raised_wind,
        "weather": None
        if sample is None
        else {
            "forecast_time": _iso(datetime.fromtimestamp(sample.time, tz=eta.tzinfo)),
            "wind_mph": _round(sample.wind_mph, 1),
            "gust_mph": _round(sample.gust_mph, 1),
            "rain_in_per_hr": _round(sample.rain_in_per_hr, 2),
            "snow_in_per_hr": _round(sample.snow_in_per_hr, 2),
        },
    }


def forecast_locations(sampled: list[list[Checkpoint]], heat_points: list[LatLon]) -> int:
    """How many distinct weather grid points a plan asks Open-Meteo for."""
    cells = {grid_point(c.lat, c.lon) for checkpoints in sampled for c in checkpoints}
    cells.update(grid_point(lat, lon) for lat, lon in heat_points)
    return len(cells)


def sample_within_budget(
    routes: list[RouteOption], heat_points: list[LatLon], interval_miles: int, *, budget: int
) -> tuple[int, list[list[Checkpoint]]]:
    """
    Checkpoints at the requested interval, or at the next wider one when the trip
    would need more than `budget` forecast locations. Returns the interval used.
    """
    intervals = [interval_miles, *(wider for wider in WIDER_INTERVALS_MILES if wider > interval_miles)]
    for interval in intervals:
        sampled = [sample_checkpoints(route.points, interval) for route in routes]
        if forecast_locations(sampled, heat_points) <= budget:
            break
    return interval, sampled


def plan_trip(trip: TripRequest) -> dict:
    routes, warnings = find_routes(trip)
    heat_points = corridor_grid([route.points for route, _ in routes])
    interval, sampled = sample_within_budget(
        [route for route, _ in routes], heat_points, trip.interval_miles, budget=MAX_FORECAST_LOCATIONS
    )
    if interval != trip.interval_miles:
        longest = max(route.length_miles for route, _ in routes)
        warnings.append(
            f"Checked every {interval} mi instead of {trip.interval_miles} mi. At {trip.interval_miles} mi this "
            f"{longest:,.0f}-mile trip needs more forecasts than the free weather service allows per minute."
        )

    # One weather fetch for every checkpoint and heatmap point (deduplicated and cached inside).
    forecasts = open_meteo.fetch_forecasts([(c.lat, c.lon) for checkpoints in sampled for c in checkpoints] + heat_points)

    route_payloads, candidates = [], []
    for route_id, (route, source), checkpoints in zip(ROUTE_IDS, routes, sampled):
        checkpoint_payloads, levels = [], []
        for checkpoint in checkpoints:
            eta = estimate_eta(trip.departure, route.duration_seconds, checkpoint.fraction)
            forecast = forecasts.get(grid_point(checkpoint.lat, checkpoint.lon))
            sample = forecast.at(eta) if forecast else None
            risk = classify_checkpoint(
                wind_mph=sample.wind_mph if sample else None,
                rain_in_per_hr=sample.rain_in_per_hr if sample else None,
                snow_in_per_hr=sample.snow_in_per_hr if sample else None,
                load_lb=trip.load_lb,
            )
            levels.append(risk.level)
            checkpoint_payloads.append(_checkpoint_payload(checkpoint, eta, sample, risk))

        summary = summarize_route([c.mile for c in checkpoints], levels)
        if summary is None:
            warnings.append(f"Route {route_id} was excluded from ranking because checkpoint weather is incomplete.")
        else:
            candidates.append(RouteCandidate(route_id, f"Route {route_id}", route.duration_seconds, summary))
        route_payloads.append(
            {
                "id": route_id,
                "name": f"Route {route_id}",
                "source": source,
                "length_miles": round(route.length_miles, 1),
                "duration_seconds": route.duration_seconds,
                "duration_text": format_duration(route.duration_seconds),
                "traffic_delay_seconds": route.traffic_delay_seconds,
                "arrival": _iso(estimate_eta(trip.departure, route.duration_seconds, 1.0)),
                "geometry": [[round(lon, 5), round(lat, 5)] for lat, lon in simplify_polyline(route.points)],
                "risk": None if summary is None else {
                    "miles_by_level": {level.label: round(miles, 1) for level, miles in summary.miles_by_level.items()},
                    "average_risk": round(summary.average_risk, 2),
                    "worst_level": summary.worst_level.label,
                },
                "checkpoints": checkpoint_payloads,
            }
        )

    recommendation = recommend(candidates, unrated_count=len(route_payloads) - len(candidates))
    return {
        "departure": _iso(trip.departure),
        "load_lb": trip.load_lb,
        "interval_miles": interval,  # can be wider than requested: see sample_within_budget
        "levels": [level.label for level in RiskLevel],
        "recommendation": {
            "route_id": recommendation.route_id,
            "ranked_route_ids": recommendation.ranked_route_ids,
            "decided_by": recommendation.decided_by,
            "reason": recommendation.reason,
            "no_travel_on_every_route": recommendation.no_travel_on_every_route,
        },
        "routes": route_payloads,
        "heatmap": {
            "start": _iso(trip.departure),
            "hours": HOURS,
            "points": [
                {"lat": lat, "lon": lon, "risk": row}
                for (lat, lon), row in zip(
                    heat_points, hourly_risk(heat_points, forecasts, start=trip.departure, load_lb=trip.load_lb)
                )
            ],
        },
        "warnings": warnings,
    }


def get_trip_plan(trip: TripRequest) -> dict:
    """plan_trip with a 10-minute cache, so re-running the same plan is instant and saves API quota."""
    key_source = json.dumps(
        [
            [round(c, 4) for c in trip.origin],
            [round(c, 4) for c in trip.destination],
            trip.departure.replace(second=0, microsecond=0).isoformat(),
            trip.load_lb,
            trip.interval_miles,
        ]
    )
    cache_key = "plan:v2:" + hashlib.sha256(key_source.encode()).hexdigest()[:32]
    plan = cache.get(cache_key)
    if plan is None:
        plan = plan_trip(trip)
        cache.set(cache_key, plan, PLAN_CACHE_SECONDS)
    return plan
