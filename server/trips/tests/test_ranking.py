import pytest

from trips.services.ranking import (
    RouteCandidate,
    RouteRiskSummary,
    checkpoint_coverage,
    format_duration,
    recommend,
    summarize_route,
)
from trips.services.risk import RiskLevel

L, M, H, S, NT = (
    RiskLevel.LOW,
    RiskLevel.MODERATE,
    RiskLevel.HIGH,
    RiskLevel.SEVERE,
    RiskLevel.NO_TRAVEL,
)


def candidate(route_id, *, no_travel=0.0, severe=0.0, high=0.0, avg=0.0, hours=10.0):
    miles = dict.fromkeys(RiskLevel, 0.0)
    miles.update({NT: no_travel, S: severe, H: high})
    summary = RouteRiskSummary(total_miles=500, miles_by_level=miles, average_risk=avg, worst_level=L)
    return RouteCandidate(route_id=route_id, name=f"Route {route_id}", duration_seconds=hours * 3600, risk=summary)


# --- miles per level -------------------------------------------------------


def test_each_checkpoint_covers_half_the_gap_on_each_side():
    assert checkpoint_coverage([0, 25, 50, 60]) == [12.5, 25, 17.5, 5]


def test_coverage_adds_up_to_route_length():
    miles = [0, 10, 20, 30, 37.4]
    assert sum(checkpoint_coverage(miles)) == pytest.approx(37.4)


def test_summary_counts_miles_and_mile_weighted_average():
    summary = summarize_route([0, 25, 50, 75], [L, S, S, L])
    assert summary.severe_miles == 50  # 25 + 25
    assert summary.miles_by_level[L] == 25  # 12.5 at each end
    assert summary.average_risk == pytest.approx(3 * 50 / 75)
    assert summary.worst_level == S


def test_unknown_checkpoint_prevents_whole_route_risk_summary():
    assert summarize_route([0, 25, 50], [L, None, S]) is None


def test_summary_rejects_mismatched_input():
    with pytest.raises(ValueError):
        summarize_route([0, 25], [L])


# --- recommendation order --------------------------------------------------


@pytest.mark.parametrize(
    ("winner", "loser", "decided_by"),
    [
        # No Travel miles beat everything else, even a much faster route
        (candidate("A", no_travel=0, severe=100, hours=20), candidate("B", no_travel=10, hours=5), "no_travel_miles"),
        (candidate("A", severe=0, high=200, hours=20), candidate("B", severe=25, hours=5), "severe_miles"),
        (candidate("A", severe=25, high=0, avg=3, hours=20), candidate("B", severe=25, high=25, avg=0.1), "high_miles"),
        (candidate("A", high=25, avg=0.4, hours=20), candidate("B", high=25, avg=0.9, hours=5), "average_risk"),
        (candidate("A", high=25, avg=0.4, hours=9), candidate("B", high=25, avg=0.4, hours=10), "duration"),
    ],
)
def test_each_rule_decides_only_when_earlier_rules_tie(winner, loser, decided_by):
    result = recommend([loser, winner])
    assert result.route_id == "A"
    assert result.ranked_route_ids == ["A", "B"]
    assert result.decided_by == decided_by


def test_short_no_travel_stretch_outranks_the_time_difference():
    miles = [0, 100, 100.04]
    blocked = RouteCandidate("A", "Route A", 7200, summarize_route(miles, [L, L, NT]))
    clear = RouteCandidate("B", "Route B", 7260, summarize_route(miles, [L, L, L]))
    result = recommend([blocked, clear])
    assert result.route_id == "B"
    assert result.decided_by == "no_travel_miles"
    assert "0 mi vs <0.1 mi" in result.reason


def test_float_noise_does_not_decide():
    # 50.0000001 vs 50.0 severe miles is a tie, so the faster route wins.
    slow = candidate("A", severe=50.0000001, hours=8)
    fast = candidate("B", severe=50.0, hours=9)
    assert recommend([fast, slow]).decided_by == "duration"
    assert recommend([fast, slow]).route_id == "A"


def test_reason_names_the_rule_and_both_values():
    result = recommend([candidate("C", severe=50, hours=12.8), candidate("A", severe=0, hours=13.1)])
    assert result.reason == "Route A has the fewest Severe miles: 0 mi vs 50 mi on Route C."


def test_full_tie_keeps_routing_api_order():
    result = recommend([candidate("A"), candidate("B")])
    assert result.route_id == "A"
    assert result.decided_by is None
    assert "score the same" in result.reason


def test_single_route():
    result = recommend([candidate("A")])
    assert result.route_id == "A"
    assert result.reason == "Only one route was found."


def test_unrated_routes_do_not_hide_a_known_hazard_or_get_ranked():
    result = recommend([candidate("A", no_travel=1)], unrated_count=1)
    assert result.ranked_route_ids == ["A"]
    assert not result.no_travel_on_every_route
    assert "Every rated route has No Travel" in result.reason


def test_no_rated_routes_means_no_recommendation():
    result = recommend([], unrated_count=2)
    assert result.route_id is None
    assert result.ranked_route_ids == []
    assert "forecast" in result.reason


def test_warns_when_every_route_has_no_travel_miles():
    result = recommend([candidate("A", no_travel=5), candidate("B", no_travel=30)])
    assert result.route_id == "A"
    assert result.no_travel_on_every_route is True
    assert result.reason.endswith("consider delaying departure.")


def test_no_warning_when_a_route_is_clear():
    assert recommend([candidate("A"), candidate("B", no_travel=30)]).no_travel_on_every_route is False


def test_recommend_needs_routes():
    with pytest.raises(ValueError):
        recommend([])


def test_format_duration():
    assert format_duration(13 * 3600 + 5 * 60) == "13 h 05 min"
    assert format_duration(59) == "0 h 01 min"
