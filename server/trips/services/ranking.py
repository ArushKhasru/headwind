"""
Route risk summaries and the recommendation.

Miles per level: every mile of the route takes the risk level of its nearest
checkpoint. So each checkpoint covers half the gap to the checkpoint before
it and half the gap to the one after it, and the covered miles add up to the
route length exactly.

Recommendation order, from the brief, with one addition at the top:
  0. fewest No Travel miles   (added: No Travel is worse than Severe)
  1. fewest Severe miles
  2. fewest High miles
  3. lowest average risk      (mile-weighted mean of levels 0-4)
  4. shortest travel time
No Travel miles retain full precision so even a short blocked stretch counts.
Other mileage comparisons use tenths and average risk uses hundredths.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from .risk import RiskLevel


@dataclass(frozen=True)
class RouteRiskSummary:
    total_miles: float
    miles_by_level: dict[RiskLevel, float]
    average_risk: float
    worst_level: RiskLevel

    @property
    def no_travel_miles(self) -> float:
        return self.miles_by_level[RiskLevel.NO_TRAVEL]

    @property
    def severe_miles(self) -> float:
        return self.miles_by_level[RiskLevel.SEVERE]

    @property
    def high_miles(self) -> float:
        return self.miles_by_level[RiskLevel.HIGH]


def checkpoint_coverage(checkpoint_miles: Sequence[float]) -> list[float]:
    """Miles of road each checkpoint stands for (nearest-checkpoint rule)."""
    n = len(checkpoint_miles)
    coverage = []
    for i, mile in enumerate(checkpoint_miles):
        before = (mile - checkpoint_miles[i - 1]) / 2 if i > 0 else 0.0
        after = (checkpoint_miles[i + 1] - mile) / 2 if i < n - 1 else 0.0
        coverage.append(before + after)
    return coverage


def summarize_route(checkpoint_miles: Sequence[float], levels: Sequence[RiskLevel | None]) -> RouteRiskSummary | None:
    """An unrated checkpoint prevents a whole-route risk summary."""
    if not checkpoint_miles or len(checkpoint_miles) != len(levels):
        raise ValueError("Need one risk level per checkpoint.")

    miles_by_level = dict.fromkeys(RiskLevel, 0.0)
    worst = RiskLevel.LOW
    for covered, level in zip(checkpoint_coverage(checkpoint_miles), levels):
        if level is None:
            return None
        miles_by_level[level] += covered
        worst = max(worst, level)

    total = checkpoint_miles[-1] - checkpoint_miles[0]
    weighted = sum(level * miles for level, miles in miles_by_level.items())
    return RouteRiskSummary(
        total_miles=total,
        miles_by_level=miles_by_level,
        average_risk=weighted / total if total else float(worst),
        worst_level=worst,
    )


@dataclass(frozen=True)
class RouteCandidate:
    route_id: str
    name: str
    duration_seconds: float
    risk: RouteRiskSummary


@dataclass(frozen=True)
class Criterion:
    key: str
    description: str
    value: Callable[[RouteCandidate], float]
    display: Callable[[float], str]


def _miles(value: float) -> str:
    if 0 < value < 0.1:
        return "<0.1 mi"
    return f"{value:.0f} mi" if value >= 10 or value == 0 else f"{value:.1f} mi"


def format_duration(seconds: float) -> str:
    minutes = round(seconds / 60)
    return f"{minutes // 60} h {minutes % 60:02d} min"


CRITERIA: tuple[Criterion, ...] = (
    Criterion("no_travel_miles", "fewest No Travel miles", lambda c: c.risk.no_travel_miles, _miles),
    Criterion("severe_miles", "fewest Severe miles", lambda c: round(c.risk.severe_miles, 1), _miles),
    Criterion("high_miles", "fewest High miles", lambda c: round(c.risk.high_miles, 1), _miles),
    Criterion("average_risk", "lowest average risk", lambda c: round(c.risk.average_risk, 2), lambda v: f"{v:.2f}"),
    Criterion("duration", "shortest travel time", lambda c: round(c.duration_seconds), format_duration),
)


def ranking_key(candidate: RouteCandidate) -> tuple[float, ...]:
    return tuple(criterion.value(candidate) for criterion in CRITERIA)


@dataclass(frozen=True)
class Recommendation:
    route_id: str | None
    ranked_route_ids: list[str]
    decided_by: str | None  # the criterion that separated the top two routes
    reason: str
    no_travel_on_every_route: bool


def recommend(candidates: Sequence[RouteCandidate], *, unrated_count: int = 0) -> Recommendation:
    if not candidates and unrated_count:
        return Recommendation(
            route_id=None, ranked_route_ids=[], decided_by=None,
            reason="No route has enough forecast data for a recommendation.", no_travel_on_every_route=False,
        )
    if not candidates:
        raise ValueError("No routes to rank.")

    ranked = sorted(candidates, key=ranking_key)  # stable: ties keep the routing API's order
    best = ranked[0]
    all_rated_routes_blocked = all(c.risk.no_travel_miles > 0 for c in candidates)

    decided_by, reason = None, "Only one route was found."
    if len(ranked) == 1 and unrated_count:
        reason = f"{best.name} is the only route with enough forecast data to rank."
    if len(ranked) > 1:
        runner_up = ranked[1]
        reason = f"{best.name} and {runner_up.name} score the same on every rule; {best.name} is listed first."
        for criterion in CRITERIA:
            ours, theirs = criterion.value(best), criterion.value(runner_up)
            if ours != theirs:
                decided_by = criterion.key
                left, right = criterion.display(ours), criterion.display(theirs)
                if left == right:
                    reason = f"{best.name} has the {criterion.description} before display rounding."
                    break
                reason = (
                    f"{best.name} has the {criterion.description}: "
                    f"{left} vs {right} on {runner_up.name}."
                )
                break

    if all_rated_routes_blocked:
        scope = "Every rated route" if unrated_count else "Every route"
        reason += f" {scope} has No Travel miles; consider delaying departure."

    return Recommendation(
        route_id=best.route_id,
        ranked_route_ids=[c.route_id for c in ranked],
        decided_by=decided_by,
        reason=reason,
        no_travel_on_every_route=all_rated_routes_blocked and not unrated_count,
    )
