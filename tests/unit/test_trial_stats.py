"""`tools/trial_stats.py` must reproduce the effort trial's published plan and textbook results.

`docs/model-review.md` publishes the failures the trial needs and the boundary
at each of its looks, which were first worked out with SciPy by a script that
was not kept. The first tests here pin those values. The others compare each
estimator with a value worked by hand or by a second method written out in the
test, so an error in the module cannot also be in the expected value.
"""

from __future__ import annotations

import math
import sys
from itertools import pairwise
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))

import trial_stats as stats
from trial_stats import Followed


@pytest.mark.parametrize(("ratio", "failures"), [(1.3, 476), (1.5, 200), (2.0, 69), (3.0, 28)])
def test_failures_needed_are_the_published_ones(ratio: float, failures: int) -> None:
    assert math.ceil(stats.failures_needed(ratio)) == failures


def test_a_margin_moves_the_ratio_the_failures_must_separate() -> None:
    # Point 10 of the plan: 200 failures when the arms are equal, and about
    # 1,600 when the true ratio is 1.3.
    assert math.ceil(stats.failures_needed(1.0, 1.5)) == 200
    assert math.ceil(stats.failures_needed(1.3, 1.5)) == 1599
    assert stats.failures_needed(1.0, 1.5) == pytest.approx(stats.failures_needed(1.5))


def test_no_number_of_failures_separates_a_ratio_from_itself() -> None:
    with pytest.raises(ValueError, match="separates a hazard ratio from itself"):
        stats.failures_needed(1.5, 1.5)


def test_boundaries_are_the_published_ones() -> None:
    found = stats.boundaries([look / 6 for look in range(1, 7)])
    assert [f"{bound:.2f}" for bound in found] == ["4.80", "3.40", "2.79", "2.45", "2.23", "2.08"]


def test_one_look_at_full_information_is_the_ordinary_test() -> None:
    assert stats.boundaries([1.0]) == pytest.approx([1.959964], abs=1e-6)


def test_a_look_with_almost_no_information_cannot_be_crossed() -> None:
    assert stats.boundaries([0.0005]) == [math.inf]


def test_a_look_past_full_information_spends_nothing_more() -> None:
    assert stats.boundaries([1.0, 1.2])[1] == math.inf


@pytest.mark.parametrize("information", [[0.0, 0.5], [-0.1]])
def test_a_first_look_without_information_is_refused(information: list[float]) -> None:
    with pytest.raises(ValueError, match="first look must hold some information"):
        stats.boundaries(information)


def test_looks_out_of_order_are_refused() -> None:
    with pytest.raises(ValueError, match="more information than the look before it"):
        stats.boundaries([0.5, 0.5])


def test_spending_reaches_the_significance_level_and_stops() -> None:
    assert stats.spent(0) == 0
    assert stats.spent(1) == pytest.approx(0.05)
    assert stats.spent(2) == pytest.approx(0.05)
    shares = [stats.spent(step / 10) for step in range(1, 11)]
    assert all(earlier < later for earlier, later in pairwise(shares))


def test_the_largest_statistics_are_the_score_statistics_of_the_extreme_splits() -> None:
    """The bounds equal the log-rank score statistic with every failure in one arm.

    With a share p of the items in the `high` arm and D failures, the statistic
    is (observed - Dp') / sqrt(D p' (1 - p')), where p' is the `high` arm's
    share of the hazard under the ratio being tested.
    """
    failures, share, margin = 8, 0.4, 1.5
    equal = (failures - failures * share) / math.sqrt(failures * share * (1 - share))
    under = share * margin / (share * margin + 1 - share)
    within = (failures * under - 0) / math.sqrt(failures * under * (1 - under))
    assert stats.largest_statistics(failures, share, margin) == pytest.approx((equal, within))


@pytest.mark.parametrize("share", [0.0, 1.0])
def test_no_statistic_can_be_reached_with_one_arm_empty(share: float) -> None:
    assert stats.largest_statistics(8, share, 1.5) == (0.0, 0.0)


def test_survival_by_hand() -> None:
    """Six items: failures on days 1 and 3, and one item lost to follow-up on day 2.

    Failure-free: 5/6 after day 1, then 5/6 x 3/4 = 0.625 after day 3. The mean
    over 10 days is 1 + 2 x 5/6 + 7 x 0.625.
    """
    items = [Followed(1, True), Followed(2, False), Followed(3, True), *[Followed(10, False)] * 3]
    curve = stats.survival(items, 10)
    assert curve is not None
    assert curve.failed_share == pytest.approx(0.375)
    assert curve.mean_days == pytest.approx(1 + 2 * 5 / 6 + 7 * 0.625)
    # Greenwood's sum on the log-log scale.
    spread = 1.959964 * math.sqrt(1 / (6 * 5) + 1 / (4 * 3)) / abs(math.log(0.625))
    assert curve.low == pytest.approx(1 - 0.625 ** math.exp(-spread), rel=1e-5)
    assert curve.high == pytest.approx(1 - 0.625 ** math.exp(spread), rel=1e-5)


def test_an_item_lost_on_the_day_of_a_failure_was_still_followed() -> None:
    curve = stats.survival([Followed(5, True), Followed(5, False)], 10)
    assert curve is not None
    assert curve.failed_share == pytest.approx(0.5)


def test_a_failure_after_the_horizon_is_not_counted() -> None:
    curve = stats.survival([Followed(31, True), Followed(40, False)], 30)
    assert curve is not None
    assert (curve.failed_share, curve.mean_days) == (0.0, 30.0)


def test_no_failure_leaves_the_bound_of_the_fully_followed_items() -> None:
    curve = stats.survival([*[Followed(30, False)] * 10, *[Followed(3, False)] * 90], 30)
    assert curve is not None
    # 1 - 0.05^(1/10), from the ten items followed for all 30 days.
    assert (curve.low, curve.high) == pytest.approx((0.0, 0.25887), abs=1e-5)


def test_every_item_failing_leaves_the_widest_interval() -> None:
    assert stats.survival([Followed(0, True)] * 3, 30) == stats.Survival(1.0, 0.0, 1.0, 0.0)


def test_no_items_have_no_survival() -> None:
    assert stats.survival([], 30) is None
    assert stats.no_failure_bound(0) == 1.0


def test_items_that_share_any_session_share_a_cluster() -> None:
    found = stats.clusters([["a"], ["b"], ["a", "c"], ["c", "d"], ["b"], []])
    assert found[0] == found[2] == found[3]
    assert found[1] == found[4]
    assert len(set(found)) == 3


def test_a_design_effect_by_hand() -> None:
    """Two clusters of two items, one of which failed entirely.

    The rate is 1/2, so the totals are +1 and -1. The robust variance is
    2/1 x 2 / 16 = 0.25, against 0.25 / 4 for independent items.
    """
    failed = [True, True, False, False]
    assert stats.design_effect(failed, [0, 0, 1, 1]) == pytest.approx(4.0)
    # Alone in its cluster, each item gives only the k/(k - 1) correction.
    assert stats.design_effect(failed, [0, 1, 2, 3]) == pytest.approx(4 / 3)


@pytest.mark.parametrize(
    ("failed", "members"), [([], []), ([True, False], [0, 0]), ([False, False], [0, 1])]
)
def test_a_design_effect_that_cannot_be_measured_is_none(
    failed: list[bool], members: list[int]
) -> None:
    assert stats.design_effect(failed, members) is None


def _rows(stratum: str, a: int, b: int, c: int, d: int) -> list[tuple[str, bool, bool]]:
    """One 2x2 table: a and b with the feature, c and d without, a and c with the outcome."""
    return [
        *[(stratum, True, True)] * a,
        *[(stratum, True, False)] * b,
        *[(stratum, False, True)] * c,
        *[(stratum, False, False)] * d,
    ]


def test_one_stratum_gives_the_crude_odds_ratio_and_woolfs_interval() -> None:
    """With one table the Robins-Breslow-Greenland variance is 1/a + 1/b + 1/c + 1/d."""
    odds = stats.pooled_odds(_rows("only", 10, 20, 5, 40))
    assert odds is not None
    assert odds.ratio == pytest.approx(10 * 40 / (20 * 5))
    error = math.sqrt(1 / 10 + 1 / 20 + 1 / 5 + 1 / 40)
    assert math.log(odds.high / odds.ratio) == pytest.approx(1.959964 * error, rel=1e-5)
    assert math.log(odds.ratio / odds.low) == pytest.approx(1.959964 * error, rel=1e-5)
    assert odds.p == pytest.approx(math.erfc(math.log(4) / error / math.sqrt(2)))


def test_strata_are_pooled_by_mantel_and_haenszel() -> None:
    """Two strata with no association inside either give 1, though the crude ratio does not."""
    rows = _rows("early", 40, 10, 8, 2) + _rows("late", 1, 9, 10, 90)
    crude = 41 * 92 / (19 * 18)
    odds = stats.pooled_odds(rows)
    assert odds is not None
    assert crude > 10
    assert odds.ratio == pytest.approx(1.0)
    assert odds.p == pytest.approx(1.0)


@pytest.mark.parametrize("table", [(0, 5, 5, 5), (5, 0, 5, 5), (5, 5, 0, 0)])
def test_a_ratio_that_cannot_be_worked_out_is_none(table: tuple[int, int, int, int]) -> None:
    assert stats.pooled_odds(_rows("only", *table)) is None


def test_discoveries_by_hand() -> None:
    """At a rate of 0.10 over five values the lines are 0.02, 0.04, 0.06, 0.08 and 0.10.

    The third smallest value, 0.055, is the last one below its line. The second,
    0.045, is above its own line and is kept all the same, as the procedure says.
    """
    assert stats.discoveries([0.045, 0.9, 0.055, 0.01, 0.085]) == [True, False, True, True, False]
    assert stats.discoveries([0.5, 0.6]) == [False, False]
    assert stats.discoveries([]) == []
