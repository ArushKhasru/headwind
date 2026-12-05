import pytest

from trips.services.risk import (
    RiskLevel,
    classify_checkpoint,
    classify_rain,
    classify_snow,
    classify_wind,
)

L, M, H, S, NT = (
    RiskLevel.LOW,
    RiskLevel.MODERATE,
    RiskLevel.HIGH,
    RiskLevel.SEVERE,
    RiskLevel.NO_TRAVEL,
)


@pytest.mark.parametrize(
    ("mph", "expected"),
    [
        (0, L),
        (24.9, L),
        (25, M),
        (34.9, M),
        (35, H),
        (44.9, H),
        (45, S),
        (54.9, S),
        (55, NT),
        (80, NT),
    ],
)
def test_wind_bands_with_light_load(mph, expected):
    assert classify_wind(mph, load_lb=10_000) == expected


@pytest.mark.parametrize(
    ("in_per_hr", "expected"),
    [
        (0, L),
        (0.09, L),
        (0.10, M),
        (0.24, M),
        (0.25, H),  # on two bands -> the worse one
        (0.49, H),
        (0.50, S),
        (1.00, S),  # No Travel is strictly ">1.00"
        (1.01, NT),
    ],
)
def test_rain_bands(in_per_hr, expected):
    assert classify_rain(in_per_hr) == expected


@pytest.mark.parametrize(
    ("in_per_hr", "expected"),
    [
        (0, L),
        (0.49, L),
        (0.5, M),
        (0.99, M),
        (1.0, H),
        (1.99, H),
        (2.0, S),
        (3.0, S),  # No Travel is strictly ">3.0"
        (3.01, NT),
    ],
)
def test_snow_bands(in_per_hr, expected):
    assert classify_snow(in_per_hr) == expected


@pytest.mark.parametrize(
    ("mph", "load_lb", "expected"),
    [
        # >=55 mph is No Travel for any load
        (55, 0, NT),
        # 45-54 mph + >30,000 lb -> No Travel
        (45, 30_000, S),
        (45, 30_001, NT),
        (54.9, 80_000, NT),
        # 35-44 mph + >40,000 lb -> Severe
        (35, 40_000, H),
        (35, 40_001, S),
        (44.9, 80_000, S),
        # load rules never touch lower wind bands
        (34.9, 80_000, M),
        (10, 80_000, L),
    ],
)
def test_load_rules(mph, load_lb, expected):
    assert classify_wind(mph, load_lb) == expected


@pytest.mark.parametrize("wind,rain,snow", [(None, None, None), (None, 0, 0), (40, None, 0), (0, 0, None)])
def test_missing_measurement_leaves_checkpoint_unrated(wind, rain, snow):
    risk = classify_checkpoint(wind_mph=wind, rain_in_per_hr=rain, snow_in_per_hr=snow, load_lb=0)
    assert risk.level is None
    assert risk.drivers == []


def test_known_no_travel_still_blocks_a_partially_observed_checkpoint():
    risk = classify_checkpoint(wind_mph=50, rain_in_per_hr=None, snow_in_per_hr=0, load_lb=40_000)
    assert risk.level == NT
    assert risk.rain is None
    assert risk.drivers == ["wind"]


def test_checkpoint_takes_the_worst_condition():
    risk = classify_checkpoint(wind_mph=30, rain_in_per_hr=0.6, snow_in_per_hr=0.0, load_lb=20_000)
    assert (risk.wind, risk.rain, risk.snow) == (M, S, L)
    assert risk.level == S
    assert risk.drivers == ["rain"]


def test_checkpoint_reports_load_rule():
    risk = classify_checkpoint(wind_mph=40, rain_in_per_hr=0, snow_in_per_hr=0, load_lb=42_000)
    assert risk.level == S
    assert risk.load_raised_wind is True
    assert risk.drivers == ["wind"]


def test_checkpoint_lists_every_condition_at_the_top_level():
    risk = classify_checkpoint(wind_mph=36, rain_in_per_hr=0.3, snow_in_per_hr=0, load_lb=0)
    assert risk.level == H
    assert risk.drivers == ["wind", "rain"]
    assert risk.load_raised_wind is False


def test_levels_have_stable_api_labels():
    assert [level.label for level in RiskLevel] == ["low", "moderate", "high", "severe", "no_travel"]
