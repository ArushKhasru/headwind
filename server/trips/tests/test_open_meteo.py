from datetime import UTC, datetime
from urllib.parse import parse_qs, urlparse

import pytest
import responses

from trips.clients.open_meteo import (
    FORECAST_URL,
    HourlyForecast,
    WeatherError,
    fetch_forecasts,
    grid_point,
)

START = int(datetime(2026, 12, 5, 0, 0, tzinfo=UTC).timestamp())


def location_json(wind=10.0, hours=3):
    return {
        "hourly": {
            "time": [START + h * 3600 for h in range(hours)],
            "wind_speed_10m": [wind] * hours,
            "wind_gusts_10m": [wind + 10] * hours,
            "rain": [0.0] * hours,
            "showers": [0.0] * hours,
            "snowfall": [0.0] * hours,
        }
    }


def respond_per_location(request):
    """Echo one forecast per requested latitude, like the real API."""
    import json

    query = parse_qs(urlparse(request.url).query)
    count = len(query["latitude"][0].split(","))
    body = [location_json(wind=i) for i in range(count)] if count > 1 else location_json()
    return 200, {}, json.dumps(body)


def query_of(call):
    return {k: v[0] for k, v in parse_qs(urlparse(call.request.url).query).items()}


@responses.activate
def test_requests_units_and_variables_the_risk_rules_need():
    responses.add_callback(responses.GET, FORECAST_URL, callback=respond_per_location)

    fetch_forecasts([(32.78, -96.80), (39.74, -104.99)])

    query = query_of(responses.calls[0])
    assert query["latitude"] == "32.8,39.7"
    assert query["longitude"] == "-96.8,-105.0"
    assert query["hourly"] == "wind_speed_10m,wind_gusts_10m,rain,showers,snowfall"
    assert query["wind_speed_unit"] == "mph"
    assert query["precipitation_unit"] == "inch"
    assert query["timeformat"] == "unixtime"


@responses.activate
def test_rain_includes_showers_and_preserves_missing_measurements():
    location = location_json(hours=4)
    location["hourly"].update(rain=[0, 0.09, None, 0.1], showers=[0.6, 0.01, 0.5, None], snowfall=[1.0] * 4)
    responses.get(FORECAST_URL, json=location)
    forecast = fetch_forecasts([(40, -100)])[(40, -100)]
    assert forecast.rain_in == [0.6, 0.1, None, None]
    assert forecast.snow_in == [1.0] * 4


@responses.activate
def test_nearby_points_share_one_grid_forecast():
    responses.add_callback(responses.GET, FORECAST_URL, callback=respond_per_location)

    forecasts = fetch_forecasts([(32.781, -96.801), (32.779, -96.799), (33.5, -97.0)])

    assert set(forecasts) == {(32.8, -96.8), (33.5, -97.0)}
    assert query_of(responses.calls[0])["latitude"] == "32.8,33.5"


@responses.activate
def test_single_location_response_is_not_a_list():
    responses.get(FORECAST_URL, json=location_json(wind=12.5))
    forecasts = fetch_forecasts([(40.0, -100.0)])
    assert forecasts[(40.0, -100.0)].wind_mph[0] == 12.5


@responses.activate
def test_large_requests_are_split_into_batches():
    responses.add_callback(responses.GET, FORECAST_URL, callback=respond_per_location)

    points = [(30 + i * 0.1, -100.0) for i in range(150)]
    forecasts = fetch_forecasts(points)

    assert len(forecasts) == 150
    assert sorted(len(query_of(c)["latitude"].split(",")) for c in responses.calls) == [50, 100]


@responses.activate
def test_cached_points_are_not_fetched_again():
    responses.add_callback(responses.GET, FORECAST_URL, callback=respond_per_location)

    fetch_forecasts([(32.8, -96.8), (33.5, -97.0)])
    fetch_forecasts([(32.8, -96.8), (34.0, -98.0)])

    assert len(responses.calls) == 2
    assert query_of(responses.calls[1])["latitude"] == "34.0"


@pytest.mark.parametrize(("status", "expected"), [(429, 503), (500, 502)])
@responses.activate
def test_http_errors(status, expected):
    responses.get(FORECAST_URL, status=status)
    with pytest.raises(WeatherError) as error:
        fetch_forecasts([(40.0, -100.0)])
    assert error.value.status == expected


@responses.activate
def test_a_refusal_logs_the_reason_open_meteo_gives(caplog):
    responses.get(FORECAST_URL, status=429, json={"error": True, "reason": "Daily API request limit exceeded."})

    with pytest.raises(WeatherError):
        fetch_forecasts([(40.0, -100.0)])

    assert "(429): Daily API request limit exceeded." in caplog.text


# --- the Cloudflare Worker proxy (settings.OPEN_METEO_PROXY_URL) ----------

PROXY_URL = "https://headwind-weather.example.workers.dev/"


@responses.activate
def test_a_configured_proxy_gets_the_request_and_its_token(settings):
    settings.OPEN_METEO_PROXY_URL = PROXY_URL
    settings.OPEN_METEO_PROXY_TOKEN = "proxy-token"
    responses.add_callback(responses.GET, PROXY_URL, callback=respond_per_location)

    fetch_forecasts([(32.8, -96.8), (39.7, -105.0)])

    request = responses.calls[0].request
    assert request.url.startswith(PROXY_URL + "?")
    assert query_of(responses.calls[0])["latitude"] == "32.8,39.7"
    assert request.headers["Authorization"] == "Bearer proxy-token"


@responses.activate
def test_open_meteo_itself_never_receives_the_proxy_token(settings):
    settings.OPEN_METEO_PROXY_TOKEN = "proxy-token"
    responses.get(FORECAST_URL, json=location_json())

    fetch_forecasts([(40.0, -100.0)])

    assert "Authorization" not in responses.calls[0].request.headers


@responses.activate
def test_wrong_number_of_locations_is_an_error():
    responses.get(FORECAST_URL, json=[location_json()])
    with pytest.raises(WeatherError):
        fetch_forecasts([(40.0, -100.0), (41.0, -100.0)])


def test_empty_input_makes_no_request():
    assert fetch_forecasts([]) == {}


def test_grid_point_rounds_to_a_tenth_of_a_degree():
    assert grid_point(32.7767, -96.7970) == (32.8, -96.8)


# --- picking the forecast hour for an ETA ---------------------------------


def forecast():
    return HourlyForecast(
        times=[START, START + 3600, START + 7200],
        wind_mph=[10, 20, 30],
        gust_mph=[15, 25, 35],
        rain_in=[0, 0.1, 0.2],
        snow_in=[0, 0, 0.5],
    )


@pytest.mark.parametrize(
    ("minutes_after_start", "expected_wind"),
    [(0, 10), (29, 10), (31, 20), (90, 30), (150, 30)],
)
def test_uses_the_nearest_forecast_hour(minutes_after_start, expected_wind):
    when = datetime.fromtimestamp(START + minutes_after_start * 60, tz=UTC)
    assert forecast().at(when).wind_mph == expected_wind


@pytest.mark.parametrize("minutes_after_start", [-31, 151])
def test_outside_the_forecast_is_none(minutes_after_start):
    when = datetime.fromtimestamp(START + minutes_after_start * 60, tz=UTC)
    assert forecast().at(when) is None


def test_sample_carries_every_variable():
    sample = forecast().at(datetime.fromtimestamp(START + 7200, tz=UTC))
    assert (sample.wind_mph, sample.gust_mph, sample.rain_in_per_hr, sample.snow_in_per_hr) == (30, 35, 0.2, 0.5)
    assert sample.time == START + 7200
