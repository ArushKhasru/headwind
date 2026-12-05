"""
Distances along a route polyline, checkpoint sampling and checkpoint ETAs.

A route is a list of (lat, lon) points as the routing API returns them.
Checkpoints sit every `interval_miles` along the road (not in a straight line
from the origin), plus the origin and the destination.
"""

from __future__ import annotations

import math
from bisect import bisect_right
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import pairwise

LatLon = tuple[float, float]

EARTH_RADIUS_MILES = 3958.7613

# A sample closer than this to the destination is the destination itself.
_SAME_POINT_MILES = 0.01


def haversine_miles(a: LatLon, b: LatLon) -> float:
    """Great-circle distance between two points, in miles."""
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_RADIUS_MILES * math.asin(math.sqrt(h))


def cumulative_miles(points: Sequence[LatLon]) -> list[float]:
    """Distance from the start to each point, following the polyline."""
    totals = [0.0]
    for previous, current in pairwise(points):
        totals.append(totals[-1] + haversine_miles(previous, current))
    return totals


@dataclass(frozen=True)
class Checkpoint:
    index: int
    mile: float  # distance along the route from the origin
    lat: float
    lon: float
    fraction: float  # mile / route length, 0.0 at the origin and 1.0 at the destination


def _point_at_mile(points: Sequence[LatLon], totals: Sequence[float], mile: float) -> LatLon:
    """Linear interpolation inside the polyline segment that contains `mile`."""
    j = min(bisect_right(totals, mile) - 1, len(points) - 2)
    segment = totals[j + 1] - totals[j]
    t = 0.0 if segment == 0 else (mile - totals[j]) / segment
    (lat_a, lon_a), (lat_b, lon_b) = points[j], points[j + 1]
    return lat_a + t * (lat_b - lat_a), lon_a + t * (lon_b - lon_a)


def sample_checkpoints(points: Sequence[LatLon], interval_miles: float) -> list[Checkpoint]:
    """Checkpoints at 0, interval, 2*interval, ... along the route, and always the destination."""
    if len(points) < 2:
        raise ValueError("A route needs at least two points.")
    if interval_miles <= 0:
        raise ValueError("The checkpoint interval must be positive.")

    totals = cumulative_miles(points)
    length = totals[-1]
    if length == 0:
        raise ValueError("The route has no length.")

    miles = [i * interval_miles for i in range(math.floor(length / interval_miles) + 1)]
    if length - miles[-1] > _SAME_POINT_MILES:
        miles.append(length)
    else:
        miles[-1] = length  # the last sample is the destination; snap it exactly

    checkpoints = []
    for index, mile in enumerate(miles):
        lat, lon = _point_at_mile(points, totals, mile)
        checkpoints.append(Checkpoint(index=index, mile=mile, lat=lat, lon=lon, fraction=mile / length))
    return checkpoints


def simplify_polyline(points: Sequence[LatLon], tolerance_degrees: float = 0.0003) -> list[LatLon]:
    """
    Douglas-Peucker simplification for drawing the route on a map.

    Drops points that lie within `tolerance_degrees` (0.0003 deg is about 30 m)
    of the line between the points kept around them. Only the response is
    simplified; checkpoints are always sampled from the full polyline.
    Longitude is scaled by cos(latitude) so distances are roughly even.
    """
    n = len(points)
    if n < 3:
        return list(points)

    lon_scale = math.cos(math.radians(sum(lat for lat, _ in points) / n))
    xs = [lon * lon_scale for _, lon in points]
    ys = [lat for lat, _ in points]
    tolerance_sq = tolerance_degrees * tolerance_degrees

    keep = [False] * n
    keep[0] = keep[-1] = True
    stack = [(0, n - 1)]
    while stack:
        start, end = stack.pop()
        ax, ay, bx, by = xs[start], ys[start], xs[end], ys[end]
        dx, dy = bx - ax, by - ay
        length_sq = dx * dx + dy * dy
        farthest, farthest_sq = -1, tolerance_sq
        for i in range(start + 1, end):
            px, py = xs[i] - ax, ys[i] - ay
            if length_sq == 0:
                dist_sq = px * px + py * py
            else:
                t = (px * dx + py * dy) / length_sq
                t = 0.0 if t < 0 else 1.0 if t > 1 else t
                ex, ey = px - t * dx, py - t * dy
                dist_sq = ex * ex + ey * ey
            if dist_sq > farthest_sq:
                farthest, farthest_sq = i, dist_sq
        if farthest != -1:
            keep[farthest] = True
            stack.append((start, farthest))
            stack.append((farthest, end))
    return [point for point, kept in zip(points, keep) if kept]


def estimate_eta(departure: datetime, route_seconds: float, fraction: float) -> datetime:
    """
    When the truck reaches a point `fraction` of the way along the route.

    Assumes an even pace: the routing API's total travel time (which already
    includes traffic and the truck profile) is spread over the distance.
    Hours-of-service rest breaks are not modelled.
    """
    return departure + timedelta(seconds=route_seconds * fraction)
