from datetime import UTC, datetime

import pytest

from trips.services.geometry import (
    cumulative_miles,
    estimate_eta,
    haversine_miles,
    sample_checkpoints,
)

# One degree of latitude is ~69.09 miles everywhere, which makes test routes easy to measure.
MILES_PER_DEGREE_LAT = 69.0934


def north_line(miles: float, steps: int = 7) -> list[tuple[float, float]]:
    """A straight route heading north from (30, -97), split into `steps` segments."""
    degrees = miles / MILES_PER_DEGREE_LAT
    return [(30 + degrees * i / steps, -97.0) for i in range(steps + 1)]


def test_haversine_known_distance():
    # Dallas to Denver, straight line, ~663 miles.
    assert haversine_miles((32.7767, -96.7970), (39.7392, -104.9903)) == pytest.approx(663, abs=3)


def test_cumulative_miles_follows_the_polyline():
    totals = cumulative_miles(north_line(100, steps=4))
    assert totals[0] == 0
    assert totals == pytest.approx([0, 25, 50, 75, 100], abs=0.01)


def test_samples_every_interval_and_the_destination():
    checkpoints = sample_checkpoints(north_line(110), interval_miles=25)
    assert [round(c.mile) for c in checkpoints] == [0, 25, 50, 75, 100, 110]
    assert checkpoints[0].fraction == 0
    assert checkpoints[-1].fraction == 1
    assert [c.index for c in checkpoints] == list(range(6))


def test_exact_multiple_does_not_duplicate_the_destination():
    checkpoints = sample_checkpoints(north_line(100), interval_miles=25)
    assert [round(c.mile) for c in checkpoints] == [0, 25, 50, 75, 100]
    assert checkpoints[-1].fraction == 1


def test_interval_longer_than_route_gives_origin_and_destination():
    checkpoints = sample_checkpoints(north_line(30), interval_miles=50)
    assert [round(c.mile) for c in checkpoints] == [0, 30]


def test_checkpoints_are_interpolated_between_polyline_points():
    points = north_line(100, steps=1)  # one long segment
    middle = sample_checkpoints(points, interval_miles=50)[1]
    assert middle.lat == pytest.approx((points[0][0] + points[1][0]) / 2)
    assert middle.lon == pytest.approx(-97.0)


def test_first_and_last_checkpoints_are_the_route_ends():
    points = north_line(73)
    checkpoints = sample_checkpoints(points, interval_miles=10)
    assert (checkpoints[0].lat, checkpoints[0].lon) == pytest.approx(points[0])
    assert (checkpoints[-1].lat, checkpoints[-1].lon) == pytest.approx(points[-1])


def test_repeated_points_do_not_break_sampling():
    points = [(30.0, -97.0), (30.0, -97.0), (31.0, -97.0)]
    checkpoints = sample_checkpoints(points, interval_miles=10)
    assert checkpoints[0].lat == 30.0
    assert checkpoints[-1].lat == pytest.approx(31.0)


@pytest.mark.parametrize(
    ("points", "interval"),
    [
        ([(30.0, -97.0)], 10),
        ([(30.0, -97.0), (30.0, -97.0)], 10),
        ([(30.0, -97.0), (31.0, -97.0)], 0),
    ],
)
def test_invalid_input_raises(points, interval):
    with pytest.raises(ValueError):
        sample_checkpoints(points, interval)


def test_eta_spreads_route_time_over_distance():
    departure = datetime(2026, 12, 5, 6, 0, tzinfo=UTC)
    ten_hours = 10 * 3600
    assert estimate_eta(departure, ten_hours, 0) == departure
    assert estimate_eta(departure, ten_hours, 0.25) == datetime(2026, 12, 5, 8, 30, tzinfo=UTC)
    assert estimate_eta(departure, ten_hours, 1) == datetime(2026, 12, 5, 16, 0, tzinfo=UTC)
