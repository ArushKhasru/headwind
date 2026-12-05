import json
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request, urlopen

import responses


def tomtom_route(midpoint_lon, distance_m, duration_s):
    points = [(35.0, -100.0), (35.75, midpoint_lon), (36.5, -100.0)]
    return {
        "summary": {"lengthInMeters": distance_m, "travelTimeInSeconds": duration_s},
        "legs": [{"points": [{"latitude": lat, "longitude": lon} for lat, lon in points]}],
    }


def test_plan_over_http_recommends_slower_route_around_forecast_wind(live_server):
    departure = datetime.now(UTC).replace(minute=0, second=0, microsecond=0) + timedelta(hours=2)
    times = [int(departure.timestamp()) + hour * 3600 for hour in range(49)]

    def weather_at_requested_locations(request):
        longitudes = parse_qs(urlsplit(request.url).query)["longitude"][0].split(",")
        locations = []
        for longitude in longitudes:
            # The western corridor is calm at departure, then windy for the rest of the trip.
            wind = [8] + [48 if float(longitude) < -100.2 else 8] * 48
            locations.append({"hourly": {
                "time": times, "wind_speed_10m": wind, "wind_gusts_10m": wind,
                "rain": [0] * 49, "showers": [0] * 49, "snowfall": [0] * 49,
            }})
        body = locations[0] if len(locations) == 1 else locations
        return 200, {"Content-Type": "application/json"}, json.dumps(body)

    trip = {
        "origin": {"lat": 35.0, "lon": -100.0},
        "destination": {"lat": 36.5, "lon": -100.0},
        "departure": departure.isoformat(),
        "load_lb": 40_000,
        "interval_miles": 25,
    }
    with responses.RequestsMock() as providers:
        providers.get(
            "https://api.tomtom.com/routing/1/calculateRoute/35.000000,-100.000000:36.500000,-100.000000/json",
            json={"routes": [
                tomtom_route(-100.6, 195_000, 7200),
                tomtom_route(-100.0, 167_000, 8100),
                tomtom_route(-99.4, 195_000, 9000),
            ]},
        )
        providers.add_callback(responses.GET, "https://api.open-meteo.com/v1/forecast", weather_at_requested_locations)
        request = Request(
            f"{live_server.url}/api/trips/plan/",
            data=json.dumps(trip).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=10) as response:
            assert response.status == 200
            plan = json.load(response)

    west, straight, east = plan["routes"]
    assert west["duration_seconds"] < straight["duration_seconds"] < east["duration_seconds"]
    assert west["checkpoints"][0]["level"] == "low"
    blocked = next(c for c in west["checkpoints"] if c["level"] == "no_travel")
    assert blocked["weather"]["wind_mph"] == 48
    assert blocked["load_raised_wind"] is True
    assert datetime.fromisoformat(blocked["eta"]) > departure
    assert west["risk"]["miles_by_level"]["no_travel"] > 0
    assert plan["recommendation"]["route_id"] == straight["id"]
    assert plan["recommendation"]["ranked_route_ids"] == [straight["id"], east["id"], west["id"]]
    assert any(p["risk"][0] == 0 and p["risk"][48] == 4 for p in plan["heatmap"]["points"])
