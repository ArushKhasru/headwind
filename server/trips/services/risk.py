"""
Weather risk classification for a single checkpoint.

The thresholds come straight from the assessment brief:

    Condition  Low          Moderate    High        Severe      No Travel
    Wind       <25 mph      25-34       35-44       45-54       >=55 mph
    Rain       <0.10 in/hr  0.10-0.25   0.25-0.50   0.50-1.00   >1.00
    Snow       <0.5 in/hr   0.5-1.0     1.0-2.0     2.0-3.0     >3.0

    Load rules:
      >=55 mph            -> No Travel for any load
      45-54 mph + >30,000 lb -> No Travel
      35-44 mph + >40,000 lb -> Severe

Edge values the table leaves ambiguous are resolved like this:
  * Each band starts at its lower number (inclusive), so a value that sits on
    two bands (rain 0.25, snow 1.0) takes the worse one.
  * "No Travel" for rain and snow is strictly greater than the top number, as
    written (">1.00"), so rain 1.00 is Severe and 1.01 is No Travel.
  * Wind bands are written as whole numbers; values in between (34.6 mph)
    belong to the band below the next whole-number start (Moderate).
  * Load thresholds are strict: 30,000 lb exactly does not trigger the rule.
"""

from __future__ import annotations

import operator
from collections.abc import Callable
from dataclasses import dataclass
from enum import IntEnum


class RiskLevel(IntEnum):
    """Ordered so that comparisons and max() mean 'worse'."""

    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4

    @property
    def label(self) -> str:
        """Stable string used in the API response."""
        return self.name.lower()


# (level, comparison, threshold), checked from worst to best; first match wins.
Band = tuple[RiskLevel, Callable[[float, float], bool], float]

WIND_BANDS_MPH: tuple[Band, ...] = (
    (RiskLevel.NO_TRAVEL, operator.ge, 55),
    (RiskLevel.SEVERE, operator.ge, 45),
    (RiskLevel.HIGH, operator.ge, 35),
    (RiskLevel.MODERATE, operator.ge, 25),
)

RAIN_BANDS_IN_PER_HR: tuple[Band, ...] = (
    (RiskLevel.NO_TRAVEL, operator.gt, 1.00),
    (RiskLevel.SEVERE, operator.ge, 0.50),
    (RiskLevel.HIGH, operator.ge, 0.25),
    (RiskLevel.MODERATE, operator.ge, 0.10),
)

SNOW_BANDS_IN_PER_HR: tuple[Band, ...] = (
    (RiskLevel.NO_TRAVEL, operator.gt, 3.0),
    (RiskLevel.SEVERE, operator.ge, 2.0),
    (RiskLevel.HIGH, operator.ge, 1.0),
    (RiskLevel.MODERATE, operator.ge, 0.5),
)

# Load rules only ever raise a wind level, never lower it.
HEAVY_LOAD_NO_TRAVEL_LB = 30_000  # Severe wind (45-54 mph) + more than this -> No Travel
HEAVY_LOAD_SEVERE_LB = 40_000  # High wind (35-44 mph) + more than this -> Severe


def _classify(value: float | None, bands: tuple[Band, ...]) -> RiskLevel | None:
    if value is None:
        return None
    for level, compare, threshold in bands:
        if compare(value, threshold):
            return level
    return RiskLevel.LOW


def classify_wind(wind_mph: float | None, load_lb: float) -> RiskLevel | None:
    level = _classify(wind_mph, WIND_BANDS_MPH)
    if level == RiskLevel.SEVERE and load_lb > HEAVY_LOAD_NO_TRAVEL_LB:
        return RiskLevel.NO_TRAVEL
    if level == RiskLevel.HIGH and load_lb > HEAVY_LOAD_SEVERE_LB:
        return RiskLevel.SEVERE
    return level


def classify_rain(rain_in_per_hr: float | None) -> RiskLevel | None:
    return _classify(rain_in_per_hr, RAIN_BANDS_IN_PER_HR)


def classify_snow(snow_in_per_hr: float | None) -> RiskLevel | None:
    return _classify(snow_in_per_hr, SNOW_BANDS_IN_PER_HR)


@dataclass(frozen=True)
class CheckpointRisk:
    level: RiskLevel | None
    wind: RiskLevel | None
    rain: RiskLevel | None
    snow: RiskLevel | None
    load_raised_wind: bool  # True when a load rule made the wind level worse

    @property
    def drivers(self) -> list[str]:
        """Which conditions produced the overall level (empty when Low)."""
        if self.level is None or self.level == RiskLevel.LOW:
            return []
        return [
            name
            for name, level in (("wind", self.wind), ("rain", self.rain), ("snow", self.snow))
            if level == self.level
        ]


def classify_checkpoint(
    *,
    wind_mph: float | None,
    rain_in_per_hr: float | None,
    snow_in_per_hr: float | None,
    load_lb: float,
) -> CheckpointRisk:
    """The checkpoint takes the worst of its wind (after load rules), rain and snow levels."""
    wind = classify_wind(wind_mph, load_lb)
    rain = classify_rain(rain_in_per_hr)
    snow = classify_snow(snow_in_per_hr)
    # A missing measurement could raise the overall risk, unless it is already at the maximum.
    if RiskLevel.NO_TRAVEL in (wind, rain, snow):
        level = RiskLevel.NO_TRAVEL
    elif wind is None or rain is None or snow is None:
        level = None
    else:
        level = max(wind, rain, snow)
    return CheckpointRisk(
        level=level,
        wind=wind,
        rain=rain,
        snow=snow,
        load_raised_wind=wind != _classify(wind_mph, WIND_BANDS_MPH),
    )
