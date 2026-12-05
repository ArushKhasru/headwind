from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from trips import views
from trips.clients import ExternalServiceError
from trips.clients.tomtom import NoRouteFound, Place

DALLAS = {"lat": 32.7767, "lon": -96.7970, "label": "Dallas, TX"}
DENVER = {"lat": 39.7392, "lon": -104.9903, "label": "Denver, CO"}


@pytest.fixture
def client():
    return APIClient()


def valid_body(**overrides):
    body = {
        "origin": DALLAS,
        "destination": DENVER,
        "departure": (timezone.now() + timedelta(hours=3)).isoformat(),
        "load_lb": 42_000,
        "interval_miles": 25,
    }
    body.update(overrides)
    return body


@pytest.fixture
def fake_plan(monkeypatch):
    received = []

    def plan(trip):
        received.append(trip)
        return {"routes": [], "recommendation": {"route_id": "A"}}

    monkeypatch.setattr(views, "get_trip_plan", plan)
    return received


# --- POST /api/trips/plan/ ------------------------------------------------


def test_plan_passes_validated_input_to_the_planner(client, fake_plan):
    response = client.post(reverse("plan-trip"), valid_body(interval_miles="10"), format="json")

    assert response.status_code == 200
    trip = fake_plan[0]
    assert trip.origin == (32.7767, -96.7970)
    assert trip.destination == (39.7392, -104.9903)
    assert trip.load_lb == 42_000
    assert trip.interval_miles == 10
    assert trip.departure.tzinfo is not None


def test_interval_defaults_to_25(client, fake_plan):
    body = valid_body()
    del body["interval_miles"]
    client.post(reverse("plan-trip"), body, format="json")
    assert fake_plan[0].interval_miles == 25


@pytest.mark.parametrize(
    ("override", "field"),
    [
        ({"interval_miles": 30}, "interval_miles"),
        ({"load_lb": -1}, "load_lb"),
        ({"load_lb": 80_001}, "load_lb"),
        ({"departure": (timezone.now() - timedelta(hours=2)).isoformat()}, "departure"),
        ({"departure": (timezone.now() + timedelta(days=8)).isoformat()}, "departure"),
        ({"departure": "tomorrow morning"}, "departure"),
        ({"origin": {"lat": 95, "lon": 0}}, "origin"),
        ({"destination": DALLAS}, "destination"),
    ],
)
def test_plan_rejects_invalid_input(client, fake_plan, override, field):
    response = client.post(reverse("plan-trip"), valid_body(**override), format="json")

    assert response.status_code == 400
    assert field in response.json()
    assert fake_plan == []


def test_plan_reports_api_failures_with_their_status(client, monkeypatch):
    def fail(trip):
        raise NoRouteFound("No truck route connects these places.")

    monkeypatch.setattr(views, "get_trip_plan", fail)
    response = client.post(reverse("plan-trip"), valid_body(), format="json")

    assert response.status_code == 422
    assert response.json() == {"detail": "No truck route connects these places."}


def test_plan_responses_are_gzipped_when_the_browser_accepts_it(client, monkeypatch):
    monkeypatch.setattr(views, "get_trip_plan", lambda trip: {"routes": [{"geometry": [[-96.8, 32.7]] * 200}]})

    response = client.post(reverse("plan-trip"), valid_body(), format="json", HTTP_ACCEPT_ENCODING="gzip")

    assert response["Content-Encoding"] == "gzip"


def test_plan_only_accepts_post(client):
    assert client.get(reverse("plan-trip")).status_code == 405


# --- GET /api/places/ -----------------------------------------------------


def test_places_returns_results(client, monkeypatch):
    monkeypatch.setattr(views, "search_places", lambda q: [Place("Dallas, TX", 32.78, -96.8, "Geography")])

    response = client.get(reverse("places"), {"q": "dal"})

    assert response.status_code == 200
    assert response.json() == {"results": [{"label": "Dallas, TX", "lat": 32.78, "lon": -96.8, "kind": "Geography"}]}


def test_places_ignores_short_queries_without_calling_tomtom(client, monkeypatch):
    def must_not_run(q):
        raise AssertionError("searched for a short query")

    monkeypatch.setattr(views, "search_places", must_not_run)

    assert client.get(reverse("places"), {"q": " da "}).json() == {"results": []}


def test_places_rejects_long_queries(client):
    assert client.get(reverse("places"), {"q": "x" * 101}).status_code == 400


def test_places_reports_api_failures(client, monkeypatch):
    def fail(q):
        raise ExternalServiceError("Could not reach TomTom.")

    monkeypatch.setattr(views, "search_places", fail)
    response = client.get(reverse("places"), {"q": "dallas"})

    assert response.status_code == 502
    assert response.json() == {"detail": "Could not reach TomTom."}


# --- throttling -------------------------------------------------------------


def limit_plans(monkeypatch, rate):
    from rest_framework.throttling import ScopedRateThrottle

    # DRF reads the rates once at import, so patch the class attribute directly.
    monkeypatch.setattr(ScopedRateThrottle, "THROTTLE_RATES", {**ScopedRateThrottle.THROTTLE_RATES, "plan": rate})


def plan_status(client, **headers):
    return client.post(reverse("plan-trip"), valid_body(), format="json", **headers).status_code


def test_plan_is_rate_limited_per_client(client, fake_plan, monkeypatch):
    limit_plans(monkeypatch, "2/hour")

    codes = [plan_status(client) for _ in range(3)]

    assert codes == [200, 200, 429]


def test_a_forged_forwarded_for_header_does_not_reset_the_limit(client, fake_plan, monkeypatch):
    limit_plans(monkeypatch, "1/hour")

    codes = [plan_status(client, HTTP_X_FORWARDED_FOR=f"203.0.113.{i}") for i in range(2)]

    assert codes == [200, 429]


def test_on_render_callers_are_counted_by_cloudflares_address(client, fake_plan, monkeypatch, settings):
    settings.TRUST_CF_CONNECTING_IP = True
    limit_plans(monkeypatch, "1/hour")

    first = plan_status(client, HTTP_CF_CONNECTING_IP="198.51.100.1", HTTP_X_FORWARDED_FOR="203.0.113.1")
    same_caller_new_forwarded_for = plan_status(client, HTTP_CF_CONNECTING_IP="198.51.100.1", HTTP_X_FORWARDED_FOR="203.0.113.2")
    another_caller = plan_status(client, HTTP_CF_CONNECTING_IP="198.51.100.2")

    assert (first, same_caller_new_forwarded_for, another_caller) == (200, 429, 200)
