from datetime import UTC, datetime
from urllib.parse import parse_qs, urlparse

import pytest
import requests
import responses

from trips.clients import tomtom
from trips.clients.tomtom import (
    NoRouteFound,
    TomTomError,
    calculate_truck_routes,
    search_places,
)

DALLAS = (32.7767, -96.7970)
DENVER = (39.7392, -104.9903)
DEPART = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)
ROUTE_URL_PREFIX = "https://api.tomtom.com/routing/1/calculateRoute/"


def route_json(length_m, seconds, legs):
    return {
        "summary": {"lengthInMeters": length_m, "travelTimeInSeconds": seconds, "trafficDelayInSeconds": 60},
        "legs": [{"points": [{"latitude": lat, "longitude": lon} for lat, lon in leg]} for leg in legs],
    }


def query_of(call):
    return {k: v[0] for k, v in parse_qs(urlparse(call.request.url).query).items()}


@responses.activate
def test_requests_truck_routes_with_gross_weight_and_departure():
    responses.get(
        url=f"{ROUTE_URL_PREFIX}32.776700,-96.797000:39.739200,-104.990300/json",
        json={"routes": [route_json(1_260_000, 47_000, [[DALLAS, DENVER]])]},
    )

    calculate_truck_routes([DALLAS, DENVER], depart_at=DEPART, load_lb=40_000)

    query = query_of(responses.calls[0])
    assert query["travelMode"] == "truck"
    assert query["vehicleCommercial"] == "true"
    assert query["vehicleWeight"] == str(round(75_000 * 0.45359237))  # 35,000 lb tare + 40,000 lb load, in kg
    assert query["departAt"] == "2026-12-05T12:00:00+00:00"
    assert query["maxAlternatives"] == "2"
    assert query["key"] == "test-key"


@responses.activate
def test_no_departure_means_now():
    responses.get(
        url=f"{ROUTE_URL_PREFIX}32.776700,-96.797000:39.739200,-104.990300/json",
        json={"routes": [route_json(1_260_000, 47_000, [[DALLAS, DENVER]])]},
    )
    calculate_truck_routes([DALLAS, DENVER], depart_at=None, load_lb=0)
    assert "departAt" not in query_of(responses.calls[0])


@responses.activate
def test_parses_every_route_and_joins_legs():
    via = (36.0, -101.0)
    responses.get(
        url=f"{ROUTE_URL_PREFIX}32.776700,-96.797000:36.000000,-101.000000:39.739200,-104.990300/json",
        json={
            "routes": [
                route_json(1_609_344, 36_000, [[DALLAS, via], [via, DENVER]]),
                route_json(3_218_688, 40_000, [[DALLAS, DENVER]]),
            ]
        },
    )

    routes = calculate_truck_routes([DALLAS, via, DENVER], depart_at=DEPART, load_lb=0)

    assert len(routes) == 2
    assert routes[0].points == [DALLAS, via, via, DENVER]
    assert routes[0].length_miles == pytest.approx(1000)
    assert routes[0].duration_seconds == 36_000
    assert routes[1].length_miles == pytest.approx(2000)


@responses.activate
def test_no_route_found():
    responses.get(
        url=f"{ROUTE_URL_PREFIX}32.776700,-96.797000:39.739200,-104.990300/json",
        status=400,
        json={"detailedError": {"code": "NO_ROUTE_FOUND", "message": "No valid route could be found."}},
    )
    with pytest.raises(NoRouteFound) as error:
        calculate_truck_routes([DALLAS, DENVER], depart_at=DEPART, load_lb=0)
    assert error.value.status == 422


@responses.activate
def test_empty_route_list_is_no_route():
    responses.get(url=f"{ROUTE_URL_PREFIX}32.776700,-96.797000:39.739200,-104.990300/json", json={"routes": []})
    with pytest.raises(NoRouteFound):
        calculate_truck_routes([DALLAS, DENVER], depart_at=DEPART, load_lb=0)


@pytest.mark.parametrize(
    ("status", "expected_status", "words"),
    [(403, 502, "API key"), (429, 503, "Too many"), (500, 502, "error (500)")],
)
@responses.activate
def test_http_errors_become_clear_messages(status, expected_status, words):
    responses.get(url=f"{ROUTE_URL_PREFIX}32.776700,-96.797000:39.739200,-104.990300/json", status=status)
    with pytest.raises(TomTomError) as error:
        calculate_truck_routes([DALLAS, DENVER], depart_at=DEPART, load_lb=0)
    assert error.value.status == expected_status
    assert words in error.value.message


@responses.activate
def test_timeout_is_a_gateway_timeout():
    responses.get(
        url=f"{ROUTE_URL_PREFIX}32.776700,-96.797000:39.739200,-104.990300/json",
        body=requests.Timeout(),
    )
    with pytest.raises(TomTomError) as error:
        calculate_truck_routes([DALLAS, DENVER], depart_at=DEPART, load_lb=0)
    assert error.value.status == 504


def test_missing_api_key(settings):
    settings.TOMTOM_API_KEY = "  "
    with pytest.raises(TomTomError) as error:
        calculate_truck_routes([DALLAS, DENVER], depart_at=DEPART, load_lb=0)
    assert error.value.status == 500


def test_departure_must_have_a_timezone():
    with pytest.raises(ValueError):
        calculate_truck_routes([DALLAS, DENVER], depart_at=datetime(2026, 12, 5, 12), load_lb=0)


# --- search ---------------------------------------------------------------

SEARCH_RESULTS = {
    "results": [
        {"type": "Geography", "address": {"freeformAddress": "Dallas, TX"}, "position": {"lat": 32.78, "lon": -96.8}},
        {
            "type": "POI",
            "poi": {"name": "Dallas Love Field"},
            "address": {"freeformAddress": "8008 Herb Kelleher Way, Dallas, TX 75235"},
            "position": {"lat": 32.85, "lon": -96.85},
        },
        {"type": "Street", "address": {"freeformAddress": "No position"}},
    ]
}


@responses.activate
def test_search_returns_labelled_places():
    responses.get(url="https://api.tomtom.com/search/2/search/dallas.json", json=SEARCH_RESULTS)

    places = search_places("Dallas")

    assert [p.label for p in places] == ["Dallas, TX", "Dallas Love Field, 8008 Herb Kelleher Way, Dallas, TX 75235"]
    assert (places[0].lat, places[0].lon, places[0].kind) == (32.78, -96.8, "Geography")
    query = query_of(responses.calls[0])
    assert query["typeahead"] == "true"
    assert query["countrySet"] == tomtom.SEARCH_COUNTRIES


@responses.activate
def test_search_is_cached_per_normalized_query():
    responses.get(url="https://api.tomtom.com/search/2/search/new%20york.json", json={"results": []})

    search_places("New York")
    search_places("  new   YORK ")

    assert len(responses.calls) == 1
