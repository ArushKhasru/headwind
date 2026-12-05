"""
Weather risk heatmap along the trip corridor, for hours 0-48 after departure.

The corridor is every grid cell within BUFFER_MILES of any route. Grid
spacing grows with trip length so a long trip and a short one both get
roughly TARGET_POINTS points, and it is a multiple of 0.1 degrees so heatmap
points land on the same grid the weather cache uses.

Each point gets one risk level per hour (same rules and load as the
checkpoints). The browser receives all 49 hours at once, so moving the
forecast slider never waits on the network.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from datetime import datetime, timedelta

from ..clients.open_meteo import HourlyForecast, grid_point
from .geometry import LatLon, sample_checkpoints
from .risk import classify_checkpoint

BUFFER_MILES = 30
TARGET_POINTS = 160
MAX_POINTS = 250
MIN_SPACING_MILES = 7  # about the weather grid; finer adds points without new information
HOURS = 49  # 0 through 48 inclusive
MILES_PER_DEGREE_LAT = 69.0
_ROUTE_SAMPLE_MILES = 5


def _round_up_to_tenth(degrees: float) -> float:
    return math.ceil(degrees * 10) / 10


def _cells_near(samples: Sequence[LatLon], spacing_miles: float, buffer_miles: float) -> list[LatLon]:
    mean_lat = sum(lat for lat, _ in samples) / len(samples)
    miles_per_degree_lon = MILES_PER_DEGREE_LAT * math.cos(math.radians(mean_lat))
    dlat = _round_up_to_tenth(spacing_miles / MILES_PER_DEGREE_LAT)
    dlon = _round_up_to_tenth(spacing_miles / miles_per_degree_lon)
    reach_i = math.ceil(buffer_miles / (dlat * MILES_PER_DEGREE_LAT))
    reach_j = math.ceil(buffer_miles / (dlon * miles_per_degree_lon))

    cells: set[tuple[int, int]] = set()
    for lat, lon in samples:
        ci, cj = round(lat / dlat), round(lon / dlon)
        for i in range(ci - reach_i, ci + reach_i + 1):
            for j in range(cj - reach_j, cj + reach_j + 1):
                dy = (i * dlat - lat) * MILES_PER_DEGREE_LAT
                dx = (j * dlon - lon) * miles_per_degree_lon
                if dx * dx + dy * dy <= buffer_miles * buffer_miles:
                    cells.add((i, j))
    return sorted((round(i * dlat, 1), round(j * dlon, 1)) for i, j in cells)


def corridor_grid(
    routes: Sequence[Sequence[LatLon]],
    *,
    buffer_miles: float = BUFFER_MILES,
    target_points: int = TARGET_POINTS,
) -> list[LatLon]:
    """Grid points covering the corridor around every route."""
    samples: list[LatLon] = []
    for points in routes:
        samples.extend((c.lat, c.lon) for c in sample_checkpoints(points, _ROUTE_SAMPLE_MILES))
    if not samples:
        return []

    # Road length of the corridor, counting shared stretches once: distinct
    # ~5-mile cells the routes pass through, times 5 miles.
    distinct_cells = {(round(lat / 0.07), round(lon / 0.09)) for lat, lon in samples}
    corridor_miles = len(distinct_cells) * _ROUTE_SAMPLE_MILES

    # corridor area ~ length x width; one point per (area / target)
    spacing = max(MIN_SPACING_MILES, math.sqrt(corridor_miles * 2 * buffer_miles / target_points))
    cells = _cells_near(samples, spacing, buffer_miles)
    while len(cells) > MAX_POINTS:
        spacing *= 1.25
        cells = _cells_near(samples, spacing, buffer_miles)
    return cells


def hourly_risk(
    points: Sequence[LatLon],
    forecasts: dict[LatLon, HourlyForecast],
    *,
    start: datetime,
    load_lb: float,
    hours: int = HOURS,
) -> list[list[int | None]]:
    """Risk level per point per hour after `start`; None where there is no forecast."""
    times = [start + timedelta(hours=h) for h in range(hours)]
    rows = []
    for lat, lon in points:
        forecast = forecasts.get(grid_point(lat, lon))
        row: list[int | None] = []
        for when in times:
            sample = forecast.at(when) if forecast else None
            if sample is None:
                row.append(None)
                continue
            risk = classify_checkpoint(
                wind_mph=sample.wind_mph,
                rain_in_per_hr=sample.rain_in_per_hr,
                snow_in_per_hr=sample.snow_in_per_hr,
                load_lb=load_lb,
            )
            row.append(int(risk.level) if risk.level is not None else None)
        rows.append(row)
    return rows
