"""The statistics that the monthly model review computes, on the standard library alone.

`tools/model_review.py` reads the review's records and calls these functions.
They are kept apart from it so that each can be tested against a published or
an independently worked value without a repository to read (`PL-3H3M`).
`docs/model-review.md` states the plan these functions carry out, and
`PL-JT1C` and `PL-1WTY` hold its sources.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Hashable, Iterable, Sequence
from dataclasses import dataclass
from statistics import NormalDist

NORMAL = NormalDist()
#: The trial's significance level, two-sided, and its power (point 5 of the plan).
SIGNIFICANCE = 0.05
POWER = 0.80
#: How much the six monthly looks raise the sample size (point 3 of the plan).
LOOKS_INFLATION = 1.0425
Z_95 = NORMAL.inv_cdf(1 - SIGNIFICANCE / 2)


def failures_needed(true_ratio: float, margin: float = 1.0) -> float:
    """The failures that a two-arm trial with equal arms needs, before rounding up.

    With `margin` at 1 this is the number that detects a hazard ratio of
    `true_ratio` (Schoenfeld 1981 and 1983, point 5 of the plan). With a
    larger margin it is the number that shows the ratio lies below the margin
    when it is truly `true_ratio` (point 10). The design effect for sessions
    is taken as 1.0, so a caller that measures a larger one multiplies by it.
    """
    distance = math.log(margin) - math.log(true_ratio)
    if distance == 0:
        raise ValueError("no number of failures separates a hazard ratio from itself")
    z = Z_95 + NORMAL.inv_cdf(POWER)
    return 4 * z**2 / distance**2 * LOOKS_INFLATION


def spent(information: float) -> float:
    """The two-sided significance spent once `information` (0 to 1) has been gathered.

    This is the Lan-DeMets spending function of O'Brien-Fleming type. It is
    `SIGNIFICANCE` at full information and stays there beyond it.
    """
    if information <= 0:
        return 0.0
    return 2 * NORMAL.cdf(-Z_95 / math.sqrt(min(information, 1.0)))


#: How far, in standard deviations, `boundaries` integrates to either side, and
#: in how many steps. Simpson's rule needs an even number of them.
GRID_REACH = 8.0
GRID_STEPS = 600
#: The largest |z| `boundaries` looks for. A normal tail beyond it is too small
#: for a float to hold.
LARGEST_Z = 37.0


def boundaries(information: Sequence[float]) -> list[float]:
    """The boundary for |z| at each look, given the information gathered by each look.

    Each look spends what `spent` allows beyond the looks before it, half on
    each side. The chance of first crossing at a look is found by carrying
    forward the density of the running score among trials that have not yet
    crossed, integrated by Simpson's rule. The boundary is infinite at a look
    whose share is too small for a float to express, and at a look past full
    information, where nothing is left to spend.
    """
    if information and information[0] <= 0:
        raise ValueError("the first look must hold some information")
    if any(later <= earlier for earlier, later in zip(information, information[1:], strict=False)):
        raise ValueError("each look must hold more information than the look before it")
    found: list[float] = []
    #: Points of the running score just before this look's step, each with the
    #: chance that a trial still inside every earlier boundary is near it.
    inside: list[tuple[float, float]] = [(0.0, 1.0)]
    before = 0.0
    for gathered in information:
        share = (spent(gathered) - spent(before)) / 2
        step = gathered - before
        bound = _boundary(inside, math.sqrt(gathered), math.sqrt(step), share)
        found.append(bound)
        inside = _still_inside(inside, math.sqrt(gathered), math.sqrt(step), bound)
        before = gathered
    return found


def _boundary(inside: list[tuple[float, float]], root: float, width: float, share: float) -> float:
    """The z that a trial first passes, on one side, with chance `share` at this look."""

    def beyond(z: float) -> float:
        return math.fsum(chance * NORMAL.cdf((at - z * root) / width) for at, chance in inside)

    if share <= 0 or beyond(LARGEST_Z) >= share:
        return math.inf
    low, high = 0.0, LARGEST_Z
    for _ in range(50):
        middle = (low + high) / 2
        low, high = (middle, high) if beyond(middle) > share else (low, middle)
    return high


def _still_inside(
    inside: list[tuple[float, float]], root: float, width: float, bound: float
) -> list[tuple[float, float]]:
    """Where the running score lies after this look, among trials that did not cross."""
    reach = min(bound, GRID_REACH) * root
    gap = 2 * reach / GRID_STEPS
    kept: list[tuple[float, float]] = []
    for index in range(GRID_STEPS + 1):
        score = -reach + index * gap
        density = (
            math.fsum(chance * NORMAL.pdf((score - at) / width) for at, chance in inside) / width
        )
        weight = 1 if index in (0, GRID_STEPS) else 4 if index % 2 else 2
        kept.append((score, density * weight * gap / 3))
    return kept


def largest_statistics(failures: int, high_share: float, margin: float) -> tuple[float, float]:
    """The largest values the trial's two test statistics could take with so few failures.

    The first is for "`high` fails more often", were every failure in the
    `high` arm. The second is for "`high` is within the margin", were none
    there. Each is the score statistic, with `high_share` of the followed
    items in the `high` arm throughout. While both lie below a look's boundary
    no comparison between the arms could cross it, so none is made and the
    arms' outcomes stay unread.
    """
    if not 0 < high_share < 1:
        return 0.0, 0.0
    odds = high_share / (1 - high_share)
    return math.sqrt(failures / odds), math.sqrt(failures * margin * odds)


@dataclass(frozen=True)
class Followed:
    """One item's follow-up: for how many days, and whether a failure ended it."""

    days: float
    failed: bool


@dataclass(frozen=True)
class Survival:
    """The share failed by the horizon with its 95% interval, and the mean failure-free days."""

    failed_share: float
    low: float
    high: float
    mean_days: float


def survival(items: Iterable[Followed], horizon: float) -> Survival | None:
    """The Kaplan-Meier share failed by `horizon` and the restricted mean, `None` with no items.

    An item whose follow-up ends on the day another fails counts as still
    followed that day. The interval is Greenwood's on the log-log scale, and is
    not widened for items that share a session. With no failure that interval
    is not defined, so it runs from 0 to the upper bound that no failures leave
    among the items followed to the horizon.
    """
    followed = list(items)
    if not followed:
        return None
    failures = Counter(item.days for item in followed if item.failed and item.days <= horizon)
    alive, variance, mean, last = 1.0, 0.0, 0.0, 0.0
    for day in sorted(failures):
        at_risk = sum(item.days >= day for item in followed)
        mean += alive * (day - last)
        last = day
        alive *= 1 - failures[day] / at_risk
        if at_risk > failures[day]:
            variance += failures[day] / (at_risk * (at_risk - failures[day]))
    mean += alive * (horizon - last)
    if not failures:
        full = sum(item.days >= horizon for item in followed)
        return Survival(0.0, 0.0, no_failure_bound(full), mean)
    if alive == 0:
        return Survival(1.0, 0.0, 1.0, mean)
    spread = Z_95 * math.sqrt(variance) / abs(math.log(alive))
    return Survival(1 - alive, 1 - alive ** math.exp(-spread), 1 - alive ** math.exp(spread), mean)


def no_failure_bound(items: int) -> float:
    """The 95% upper bound on a failure rate after no failures in `items`, 1 with no items.

    It is 1 - 0.05^(1/n), as the model-review skill's table gives it.
    """
    return 1 - 0.05 ** (1 / items) if items else 1.0


def design_effect(failed: Sequence[bool], members: Sequence[Hashable]) -> float | None:
    """How far sharing a session widens the variance of the failure rate, 1.0 meaning not at all.

    `members` gives each item's cluster. The result is the cluster-robust
    variance of the rate, corrected by k/(k - 1) for k clusters, over the
    variance that independent items would have. It is `None` where either
    variance cannot be worked out: fewer than two clusters, or items that all
    failed or all held.
    """
    count = len(failed)
    rate = sum(failed) / count if count else 0.0
    totals: dict[Hashable, float] = {}
    for outcome, cluster in zip(failed, members, strict=True):
        totals[cluster] = totals.get(cluster, 0.0) + outcome - rate
    groups = len(totals)
    if groups < 2 or rate in (0.0, 1.0):
        return None
    robust = groups / (groups - 1) * sum(total**2 for total in totals.values()) / count**2
    return robust / (rate * (1 - rate) / count)


def clusters(memberships: Sequence[Iterable[str]]) -> list[int]:
    """The cluster each item falls in, where two items that share any session share a cluster."""
    parent = list(range(len(memberships)))

    def head(at: int) -> int:
        while parent[at] != at:
            at = parent[at]
        return at

    first: dict[str, int] = {}
    for index, sessions in enumerate(memberships):
        for session in sessions:
            if session in first:
                parent[head(index)] = head(first[session])
            else:
                first[session] = index
    return [head(index) for index in range(len(memberships))]


@dataclass(frozen=True)
class Odds:
    """An odds ratio pooled across strata, its 95% interval and its two-sided p value."""

    ratio: float
    low: float
    high: float
    p: float


def pooled_odds(rows: Iterable[tuple[Hashable, bool, bool]]) -> Odds | None:
    """The Mantel-Haenszel odds ratio of an outcome with a feature, pooled across strata.

    Each row is an item's stratum, whether it has the feature, and whether it
    has the outcome. The interval and the p value use the variance of Robins,
    Breslow and Greenland. The result is `None` where the ratio is zero, is
    infinite, or cannot be worked out.
    """
    tables: dict[Hashable, Counter[tuple[bool, bool]]] = {}
    for stratum, feature, outcome in rows:
        tables.setdefault(stratum, Counter())[feature, outcome] += 1
    agree = oppose = first = middle = last = 0.0
    for table in tables.values():
        total = table.total()
        both, only = table[True, True], table[True, False]
        other, neither = table[False, True], table[False, False]
        r, s = both * neither / total, only * other / total
        p, q = (both + neither) / total, (only + other) / total
        agree += r
        oppose += s
        first += p * r
        middle += p * s + q * r
        last += q * s
    if not agree or not oppose:
        return None
    variance = first / (2 * agree**2) + middle / (2 * agree * oppose) + last / (2 * oppose**2)
    error = math.sqrt(variance)
    centre = math.log(agree / oppose)
    return Odds(
        math.exp(centre),
        math.exp(centre - Z_95 * error),
        math.exp(centre + Z_95 * error),
        2 * NORMAL.cdf(-abs(centre) / error),
    )


def discoveries(p_values: Sequence[float], rate: float = 0.10) -> list[bool]:
    """Which comparisons survive the Benjamini-Hochberg procedure at false discovery `rate`."""
    ranked = sorted(p_values)
    passing = [p for place, p in enumerate(ranked, start=1) if p <= rate * place / len(ranked)]
    return [bool(passing) and p <= passing[-1] for p in p_values]
