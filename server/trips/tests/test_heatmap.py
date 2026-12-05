from datetime import UTC, datetime

from trips.clients.open_meteo import HourlyForecast
from trips.services.geometry import haversine_miles, simplify_polyline
from trips.services.heatmap import MAX_POINTS, corridor_grid, hourly_risk

START = datetime(2026, 12, 5, 0, 0, tzinfo=UTC)


def straight_route(start, end, steps=200):
    (lat_a, lon_a), (lat_b, lon_b) = start, end
    return [(lat_a + (lat_b - lat_a) * i / steps, lon_a + (lon_b - lon_a) * i / steps) for i in range(steps + 1)]


DALLAS_DENVER = straight_route((32.78, -96.80), (39.74, -104.99))


# --- simplify_polyline ------------------------------------------------------


def test_simplify_drops_points_on_a_straight_line_and_keeps_ends():
    assert simplify_polyline(DALLAS_DENVER) == [DALLAS_DENVER[0], DALLAS_DENVER[-1]]


def test_simplify_keeps_corners():
    corner = straight_route((30, -100), (31, -100), 10) + straight_route((31, -100), (31, -99), 10)[1:]
    assert simplify_polyline(corner) == [(30, -100), (31, -100), (31, -99)]


def test_simplify_keeps_short_lines():
    assert simplify_polyline([(30, -100), (31, -100)]) == [(30, -100), (31, -100)]


# --- corridor_grid ----------------------------------------------------------


def test_grid_stays_inside_the_corridor():
    points = corridor_grid([DALLAS_DENVER], buffer_miles=30)
    assert points
    for point in points:
        assert min(haversine_miles(point, p) for p in DALLAS_DENVER) <= 31


def test_grid_aligns_with_the_weather_grid():
    for lat, lon in corridor_grid([DALLAS_DENVER]):
        assert round(lat, 1) == lat and round(lon, 1) == lon


def test_grid_size_stays_bounded_for_long_trips():
    coast_to_coast = straight_route((34.05, -118.24), (40.71, -74.0), 600)
    assert len(corridor_grid([coast_to_coast])) <= MAX_POINTS


def test_short_trip_still_gets_a_usable_grid():
    dallas_fort_worth = straight_route((32.78, -96.80), (32.75, -97.33), 20)
    assert len(corridor_grid([dallas_fort_worth])) >= 10


def test_overlapping_routes_do_not_duplicate_points():
    points = corridor_grid([DALLAS_DENVER, DALLAS_DENVER])
    assert len(points) == len(set(points))


# --- hourly_risk ------------------------------------------------------------


def forecast(wind):
    hours = 3
    return HourlyForecast(
        times=[int(START.timestamp()) + h * 3600 for h in range(hours)],
        wind_mph=wind,
        gust_mph=[None] * hours,
        rain_in=[0.0] * hours,
        snow_in=[0.0] * hours,
    )


def test_hourly_risk_classifies_each_hour_with_the_load():
    forecasts = {(40.0, -100.0): forecast([10, 40, 50])}
    rows = hourly_risk([(40.0, -100.0)], forecasts, start=START, load_lb=42_000, hours=3)
    # 10 mph Low; 40 mph High -> Severe (>40,000 lb); 50 mph Severe -> No Travel (>30,000 lb)
    assert rows == [[0, 3, 4]]


def test_hourly_risk_marks_missing_forecast_hours():
    forecasts = {(40.0, -100.0): forecast([10, 10, 10])}
    rows = hourly_risk([(40.0, -100.0), (41.0, -100.0)], forecasts, start=START, load_lb=0, hours=5)
    assert rows[0] == [0, 0, 0, None, None]
    assert rows[1] == [None] * 5


def test_hourly_risk_marks_missing_measurement_within_forecast():
    point = (40.0, -100.0)
    rows = hourly_risk([point], {point: forecast([10, None, 55])}, start=START, load_lb=0, hours=3)
    assert rows == [[0, None, 4]]
