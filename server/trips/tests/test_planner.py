from datetime import UTC, datetime, timedelta
from itertools import pairwise

import pytest
from django.utils import timezone

from trips.clients.open_meteo import HourlyForecast, grid_point
from trips.clients.tomtom import NoRouteFound, RouteOption
from trips.services import planner
from trips.services.geometry import (
    cumulative_miles,
    haversine_miles,
    sample_checkpoints,
)
from trips.services.planner import (
    MAX_FORECAST_LOCATIONS,
    TripRequest,
    detour_points,
    forecast_locations,
    get_trip_plan,
    plan_trip,
    sample_within_budget,
)

ORIGIN = (35.0, -100.0)
DESTINATION = (36.5, -100.0)  # ~104 miles north


def path(*waypoints, steps=40):
    """Straight segments through the waypoints."""
    points = [waypoints[0]]
    for (lat_a, lon_a), (lat_b, lon_b) in pairwise(waypoints):
        points += [(lat_a + (lat_b - lat_a) * i / steps, lon_a + (lon_b - lon_a) * i / steps) for i in range(1, steps + 1)]
    return points


def route(points, hours):
    return RouteOption(
        points=points, length_miles=cumulative_miles(points)[-1], duration_seconds=int(hours * 3600), traffic_delay_seconds=0
    )


ROUTE_STRAIGHT = route(path(ORIGIN, DESTINATION), hours=1.8)
ROUTE_WEST = route(path(ORIGIN, (35.75, -100.6), DESTINATION), hours=2.0)  # passes the windy area
ROUTE_EAST = route(path(ORIGIN, (35.75, -99.4), DESTINATION), hours=2.1)


class FakeTomTom:
    def __init__(self, primary, via_result=None):
        self.primary = primary
        self.via_result = via_result or (lambda via: [])
        self.calls = []

    def __call__(self, locations, *, depart_at, load_lb, max_alternatives=2):
        self.calls.append({"locations": locations, "depart_at": depart_at, "max_alternatives": max_alternatives})
        if len(locations) == 2:
            return self.primary
        return self.via_result(locations[1])


def fake_weather(windy_west_of=-100.3, wind=50.0, calm=8.0):
    """Every location gets 10 days of hourly weather; west of a longitude it blows hard."""
    start = int(datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0).timestamp())

    def fetch(locations):
        result = {}
        for lat, lon in locations:
            speed = wind if lon < windy_west_of else calm
            result[grid_point(lat, lon)] = HourlyForecast(
                times=[start + h * 3600 for h in range(240)],
                wind_mph=[speed] * 240,
                gust_mph=[speed + 5] * 240,
                rain_in=[0.0] * 240,
                snow_in=[0.0] * 240,
            )
        return result

    return fetch


@pytest.fixture
def trip():
    return TripRequest(
        origin=ORIGIN,
        destination=DESTINATION,
        departure=timezone.now() + timedelta(hours=2),
        load_lb=42_000,
        interval_miles=25,
    )


@pytest.fixture
def weather(monkeypatch):
    monkeypatch.setattr(planner.open_meteo, "fetch_forecasts", fake_weather())


def use_tomtom(monkeypatch, fake):
    monkeypatch.setattr(planner.tomtom, "calculate_truck_routes", fake)
    return fake


# --- routes -----------------------------------------------------------------


def test_three_tomtom_routes_need_no_detours(monkeypatch, weather, trip):
    tomtom = use_tomtom(monkeypatch, FakeTomTom([ROUTE_STRAIGHT, ROUTE_WEST, ROUTE_EAST]))

    plan = plan_trip(trip)

    assert len(tomtom.calls) == 1
    assert tomtom.calls[0]["depart_at"] == trip.departure
    assert [r["id"] for r in plan["routes"]] == ["A", "B", "C"]
    assert {r["source"] for r in plan["routes"]} == {"tomtom"}
    assert plan["warnings"] == []


def test_detours_fill_up_to_three_routes(monkeypatch, weather, trip):
    tomtom = use_tomtom(
        monkeypatch,
        FakeTomTom([ROUTE_STRAIGHT], via_result=lambda via: [route(path(ORIGIN, via, DESTINATION), hours=2.5)]),
    )

    plan = plan_trip(trip)

    via_calls = [c for c in tomtom.calls if len(c["locations"]) == 3]
    assert len(via_calls) == 2
    assert all(c["max_alternatives"] == 0 for c in via_calls)
    assert [r["source"] for r in plan["routes"]] == ["tomtom", "detour", "detour"]


def test_duplicate_and_failed_detours_are_dropped(monkeypatch, weather, trip):
    def via_result(via):
        if via[1] < ORIGIN[1]:
            raise NoRouteFound("unroutable")
        return [ROUTE_STRAIGHT]  # the same road again

    use_tomtom(monkeypatch, FakeTomTom([ROUTE_STRAIGHT, ROUTE_EAST], via_result=via_result))

    plan = plan_trip(trip)

    assert len(plan["routes"]) == 2
    assert plan["warnings"] == ["Only 2 distinct truck route(s) found between these places."]


def test_past_departure_asks_tomtom_for_now(monkeypatch, weather, trip):
    tomtom = use_tomtom(monkeypatch, FakeTomTom([ROUTE_STRAIGHT, ROUTE_WEST, ROUTE_EAST]))
    past_trip = TripRequest(**{**trip.__dict__, "departure": timezone.now() - timedelta(minutes=30)})

    plan_trip(past_trip)

    assert tomtom.calls[0]["depart_at"] is None


# --- forecast budget (Open-Meteo's per-minute limit) --------------------------


def test_short_trips_keep_the_requested_interval():
    interval, sampled = sample_within_budget([ROUTE_STRAIGHT], [], 10, budget=MAX_FORECAST_LOCATIONS)

    assert interval == 10
    assert [round(c.mile) for c in sampled[0]][:3] == [0, 10, 20]


def test_a_trip_over_the_budget_is_checked_at_the_next_wider_interval():
    at_10 = forecast_locations([sample_checkpoints(ROUTE_STRAIGHT.points, 10)], [])
    at_25 = forecast_locations([sample_checkpoints(ROUTE_STRAIGHT.points, 25)], [])

    interval, sampled = sample_within_budget([ROUTE_STRAIGHT], [], 10, budget=at_10 - 1)

    assert interval == 25
    assert forecast_locations(sampled, []) == at_25 < at_10


def test_the_widest_interval_is_used_even_when_still_over_the_budget():
    interval, _ = sample_within_budget([ROUTE_STRAIGHT], [], 10, budget=0)
    assert interval == 50


def test_heatmap_points_count_towards_the_budget():
    checkpoints = [sample_checkpoints(ROUTE_STRAIGHT.points, 10)]
    heat = [(30 + i * 0.1, -90.0) for i in range(20)]  # far from the route, so all new grid points

    assert forecast_locations(checkpoints, heat) == forecast_locations(checkpoints, []) + 20


def test_a_widened_plan_reports_the_interval_it_used(monkeypatch, weather, trip):
    use_tomtom(monkeypatch, FakeTomTom([ROUTE_STRAIGHT, ROUTE_WEST, ROUTE_EAST]))
    monkeypatch.setattr(planner, "MAX_FORECAST_LOCATIONS", 0)

    plan = plan_trip(TripRequest(**{**trip.__dict__, "interval_miles": 10}))

    assert plan["interval_miles"] == 50
    assert [c["mile"] for c in plan["routes"][0]["checkpoints"]][:2] == [0, 50]
    assert len(plan["warnings"]) == 1
    assert plan["warnings"][0].startswith("Checked every 50 mi instead of 10 mi. At 10 mi this ")


def test_same_route_compares_roads_not_just_length():
    west_mirror = route(path(ORIGIN, (35.75, -100.6), DESTINATION), hours=2.0)
    east_mirror = route(path(ORIGIN, (35.75, -99.4), DESTINATION), hours=2.0)

    assert planner.same_route(west_mirror, ROUTE_WEST)
    assert not planner.same_route(west_mirror, east_mirror)  # same length, different roads
    assert not planner.same_route(ROUTE_STRAIGHT, ROUTE_WEST)


def test_detour_points_sit_either_side_of_the_midpoint():
    left, right = detour_points(ORIGIN, DESTINATION)
    midpoint = ((ORIGIN[0] + DESTINATION[0]) / 2, (ORIGIN[1] + DESTINATION[1]) / 2)
    straight = haversine_miles(ORIGIN, DESTINATION)

    assert haversine_miles(left, midpoint) == pytest.approx(0.2 * straight, rel=0.02)
    assert haversine_miles(right, midpoint) == pytest.approx(0.2 * straight, rel=0.02)
    assert left[0] == pytest.approx(midpoint[0]) and right[0] == pytest.approx(midpoint[0])  # due east/west of it


# --- risk, recommendation and payload ---------------------------------------


def test_recommends_the_route_that_avoids_the_wind(monkeypatch, weather, trip):
    use_tomtom(monkeypatch, FakeTomTom([ROUTE_WEST, ROUTE_STRAIGHT, ROUTE_EAST]))

    plan = plan_trip(trip)
    west = plan["routes"][0]

    # 50 mph with 42,000 lb is No Travel (load rule) on the western route
    assert west["risk"]["miles_by_level"]["no_travel"] > 0
    assert "wind" in next(c for c in west["checkpoints"] if c["level"] == "no_travel")["drivers"]
    assert plan["recommendation"]["route_id"] == "B"  # straight route: calm and faster than the eastern one
    assert plan["recommendation"]["ranked_route_ids"] == ["B", "C", "A"]
    assert plan["recommendation"]["decided_by"] == "duration"


def test_checkpoints_carry_eta_weather_and_level(monkeypatch, weather, trip):
    use_tomtom(monkeypatch, FakeTomTom([ROUTE_STRAIGHT, ROUTE_WEST, ROUTE_EAST]))

    checkpoints = plan_trip(trip)["routes"][0]["checkpoints"]

    assert [round(c["mile"]) for c in checkpoints][:3] == [0, 25, 50]
    etas = [datetime.fromisoformat(c["eta"]) for c in checkpoints]
    assert etas == sorted(etas)
    assert etas[0] == trip.departure.replace(microsecond=0)
    assert checkpoints[0]["weather"]["wind_mph"] == 8.0
    assert checkpoints[0]["level"] == "low"


def test_route_with_unrated_checkpoint_is_shown_but_excluded_from_ranking(monkeypatch, trip):
    use_tomtom(monkeypatch, FakeTomTom([ROUTE_STRAIGHT, ROUTE_EAST, ROUTE_WEST]))

    def forecasts_with_gaps(locations):
        forecasts = fake_weather()(locations)
        # Drop wind readings on the straight route's interior, away from the shared endpoints.
        for (lat, lon), forecast in forecasts.items():
            if 35.5 <= lat <= 36.0 and lon == -100.0:
                forecast.wind_mph[:] = [None] * len(forecast.times)
        return forecasts

    monkeypatch.setattr(planner.open_meteo, "fetch_forecasts", forecasts_with_gaps)
    plan = plan_trip(trip)
    first = plan["routes"][0]
    assert first["risk"] is None
    assert any(c["level"] is None and c["weather"]["wind_mph"] is None for c in first["checkpoints"])
    assert plan["recommendation"]["ranked_route_ids"] == ["B", "C"]
    assert plan["recommendation"]["route_id"] == "B"
    assert any("Route A was excluded" in warning for warning in plan["warnings"])


def test_all_routes_without_forecasts_return_no_recommendation(monkeypatch, trip):
    use_tomtom(monkeypatch, FakeTomTom([ROUTE_STRAIGHT, ROUTE_EAST, ROUTE_WEST]))
    monkeypatch.setattr(planner.open_meteo, "fetch_forecasts", lambda locations: {})
    plan = plan_trip(trip)
    assert len(plan["routes"]) == 3
    assert all(route["risk"] is None for route in plan["routes"])
    assert all(c["level"] is None for route in plan["routes"] for c in route["checkpoints"])
    assert plan["recommendation"]["route_id"] is None
    assert plan["recommendation"]["ranked_route_ids"] == []
    assert "forecast" in plan["recommendation"]["reason"]


def test_route_payload_is_map_ready(monkeypatch, weather, trip):
    use_tomtom(monkeypatch, FakeTomTom([ROUTE_STRAIGHT, ROUTE_WEST, ROUTE_EAST]))

    plan = plan_trip(trip)
    first = plan["routes"][0]

    assert first["geometry"][0] == [ORIGIN[1], ORIGIN[0]]  # GeoJSON order: [lon, lat]
    assert len(first["geometry"]) == 2  # a straight line simplifies to its ends
    assert first["duration_text"] == "1 h 48 min"
    assert sum(first["risk"]["miles_by_level"].values()) == pytest.approx(first["length_miles"], abs=0.2)
    assert plan["levels"] == ["low", "moderate", "high", "severe", "no_travel"]


def test_heatmap_has_49_hours_per_point(monkeypatch, weather, trip):
    use_tomtom(monkeypatch, FakeTomTom([ROUTE_STRAIGHT, ROUTE_WEST, ROUTE_EAST]))

    heatmap = plan_trip(trip)["heatmap"]

    assert heatmap["hours"] == 49
    assert len(heatmap["points"]) > 10
    assert all(len(p["risk"]) == 49 for p in heatmap["points"])
    windy = [p for p in heatmap["points"] if p["lon"] < -100.3]
    assert windy and all(p["risk"][0] == 4 for p in windy)


def test_plans_are_cached(monkeypatch, weather, trip):
    tomtom = use_tomtom(monkeypatch, FakeTomTom([ROUTE_STRAIGHT, ROUTE_WEST, ROUTE_EAST]))

    first = get_trip_plan(trip)
    second = get_trip_plan(trip)

    assert first == second
    assert len(tomtom.calls) == 1
