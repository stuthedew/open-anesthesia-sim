"""Verify the propagator against solutions written out by hand.

Every expected value below is an analytic solution of the same system, not a
second run of the code under test. The solutions are a scalar decay, the
closed form of two well-mixed volumes exchanging with each other, the exact
integral of a constant rate, and the semigroup identity that the exponential
of a constant matrix must satisfy. One test applies that identity to the
shipped uptake system. It checks that the propagator the system caches
belongs to the step the system is asked to take.

The tests also check what the module promises beyond accuracy, on the class
of matrix for which the promise is made. The promise is an entrywise
nonnegative propagator. With it, an exact step cannot carry a compartment
below zero through a rounding artifact, which would then be reported as a
numerical failure of the model.
"""

import copy
import pickle
import re
from math import exp, expm1, isclose

import pytest
from test_checked_number import _tampered

from anesthesia_sim.core.exceptions import SimulationConfigurationError
from anesthesia_sim.core.matrix_exponential import (
    MAXIMUM_SERIES_ARGUMENT_NORM,
    MAXIMUM_SQUARINGS,
    Propagator,
    SquaringCount,
    SystemMatrix,
    matrix_exponential,
    propagate,
    require_propagator,
    require_squaring_count,
    require_system_matrix,
    squarings_for,
)
from anesthesia_sim.core.supported_ranges import TimeStep

WORST_RELATIVE_ERROR_MEASURED = {
    0.1: 2.3e-16,
    1.0: 1.8e-15,
    37.5: 3.4e-15,
    60.0: 2.5e-14,
    600.0: 4.5e-14,
    3600.0: 2.0e-12,
}
"""The worst relative difference from the analytic result, for each interval.

The figures were measured on 2026-09-06 across every comparison in this
file. They grow with the interval because the number of squarings grows
with it. There are none at 0.1 s and sixteen at 3600 s, and each squaring can
at most double the relative error. One flat tolerance would therefore either pass a real
regression at 0.1 s or fail correct arithmetic at 3600 s. The module's
truncation error is ten orders of magnitude below all of these figures (see
its docstring). So what is bounded here is the roundoff from squaring and
nothing else.
"""

TOLERANCE_MARGIN = 20.0
"""The factor by which the tests' tolerance exceeds the measured error.

The margin is wide enough that a different machine's rounding does not fail
the suite, and narrow enough that losing an order of magnitude of accuracy
does.
"""


def _relative_tolerance(interval_s: float) -> float:
    return WORST_RELATIVE_ERROR_MEASURED[interval_s] * TOLERANCE_MARGIN


def _identity(size: int) -> Propagator:
    return Propagator(
        tuple(tuple(float(row == column) for column in range(size)) for row in range(size))
    )


def _two_compartment_exchange(rate_left: float, rate_right: float) -> SystemMatrix:
    """Return the matrix of two well-mixed volumes exchanging with each other.

    The equations are `d x0/dt = rate_left (x1 - x0)` and
    `d x1/dt = rate_right (x0 - x1)`. They are the circuit and alveolar pair
    of `docs/MODEL.md` § "Equations", with ventilation as the only transfer
    between them.
    A test below writes out their closed form.
    """

    return SystemMatrix(((-rate_left, rate_left), (rate_right, -rate_right)))


def test_zero_matrix_propagates_nothing() -> None:
    assert matrix_exponential(SystemMatrix(((0.0, 0.0), (0.0, 0.0))), TimeStep(12.5)) == _identity(
        2
    )


@pytest.mark.parametrize("interval_s", [0.1, 1.0, 60.0, 3600.0])
def test_diagonal_matrix_matches_scalar_decay(interval_s: float) -> None:
    """A diagonal matrix decouples, so each entry is a scalar exponential."""

    rates = (-0.5, -0.0125, 0.0)
    matrix = SystemMatrix(
        tuple(rate if row == column else 0.0 for column in range(3))
        for row, rate in enumerate(rates)
    )

    propagator = matrix_exponential(matrix, TimeStep(interval_s))

    for row, rate in enumerate(rates):
        for column in range(3):
            expected = exp(rate * interval_s) if row == column else 0.0
            assert propagator[row][column] == pytest.approx(
                expected, rel=_relative_tolerance(interval_s), abs=1e-300
            )


@pytest.mark.parametrize("interval_s", [0.1, 37.5, 600.0])
def test_two_compartment_exchange_matches_its_closed_form(interval_s: float) -> None:
    """Compare against the analytic solution of the same pair.

    Two volumes exchanging with each other relax towards a common equilibrium
    with the single rate constant `rate_left + rate_right`. The equilibrium is
    the flow-weighted mean of their starting values. The test writes that
    closed form out here, and the module under test never sees it.

    The share of the gap closed, `1 - exp(-k t)`, is computed with `expm1`.
    Written as a subtraction from 1 it loses digits at short intervals: at
    0.1 s the second volume's expected value was then off by 1.1 parts in
    10^14, more than the 4.6e-15 the comparison allows (`PL-73TD`).
    """

    rate_left, rate_right = 0.0111, 0.0267
    total_rate = rate_left + rate_right
    start = (0.05, 0.0)

    equilibrium = (rate_right * start[0] + rate_left * start[1]) / total_rate
    closed = -expm1(-total_rate * interval_s)
    expected = (
        start[0] + (equilibrium - start[0]) * closed,
        start[1] + (equilibrium - start[1]) * closed,
    )

    advanced = propagate(
        matrix_exponential(_two_compartment_exchange(rate_left, rate_right), TimeStep(interval_s)),
        start,
    )

    assert advanced == pytest.approx(expected, rel=_relative_tolerance(interval_s), abs=0)


def test_a_constant_forcing_row_integrates_exactly() -> None:
    """An augmented constant state turns an affine system into a linear one.

    `d x/dt = k`, with the constant carried as a state of its own, is the form
    that every accumulator row of the uptake system uses. Its exact solution
    over the interval is `k * interval_s`, with no approximation anywhere in it.
    """

    rate = 0.00333
    interval_s = 90.0
    propagator = matrix_exponential(SystemMatrix(((0.0, rate), (0.0, 0.0))), TimeStep(interval_s))

    advanced = propagate(propagator, (0.0, 1.0))

    assert advanced[0] == pytest.approx(rate * interval_s, rel=1e-14, abs=0)


FORCED_DECAY_LEVEL = 0.04
"""The level at which `_forced_decay` settles: the forcing column's exact long-run entry."""


def _forced_decay(rate_per_s: float) -> SystemMatrix:
    """Return the matrix of `d x/dt = rate (level - x)`, with the level carried by a constant state.

    Every forcing term in the uptake system has this form: a state driven
    toward a level that the constant state supplies, as the circuit is driven
    toward the dialed fraction. Starting from `x = 0`, its closed form over an
    interval `t` is `x(t) = level (1 - exp(-rate t))`. That is the forcing
    column's entry, and the constant's row is the identity's row.
    """

    return SystemMatrix(((-rate_per_s, rate_per_s * FORCED_DECAY_LEVEL), (0.0, 0.0)))


@pytest.mark.parametrize(
    ("matrix", "interval_s"),
    [
        (SystemMatrix(((-0.5, 0.5, 0.0), (0.0125, -0.0125, 0.0), (0.0, 0.0, 0.0))), 0.1),
        (SystemMatrix(((-0.5, 0.5, 0.0), (0.0125, -0.0125, 0.0), (0.0, 0.0, 0.0))), 60.0),
        (SystemMatrix(((-0.5, 0.5, 0.0), (0.0125, -0.0125, 0.0), (0.0, 0.0, 0.0))), 3600.0),
        (_forced_decay(1e4), 60.0),
        (_forced_decay(1e7), 1.0),
        (_forced_decay(2e8), 0.1),
        (_forced_decay(2.0**28), 1.0),
    ],
)
def test_a_zero_row_propagates_to_its_exact_basis_row(
    matrix: SystemMatrix, interval_s: float
) -> None:
    """`PL-2MD9`: a state that nothing moves stays exactly unchanged over any interval.

    A zero row of `A` is a zero row of every power of `A`, so the same row of
    `exp(A * t)` is exactly the identity's row. The shift used to recover
    that row as a product of two rounded factors, `1 + delta`, and the
    squarings raised the product to `(1 + delta) ** 2**s`. The last four cases
    take 24, 28, 29 and 32 squarings, the most the module performs. The first
    three of those are where the drift was measured before the fix:
    0.9999999981 at 24, 0.99999997 at 28 and 0.99999994 at 29. Yet
    `governing_equations.UNIT_STATE`'s guarantee is that no step can perturb
    the constant state.
    """

    constant_row = len(matrix) - 1
    basis_row = tuple(float(column == constant_row) for column in range(len(matrix)))

    assert matrix_exponential(matrix, TimeStep(interval_s))[constant_row] == basis_row


@pytest.mark.parametrize(("rate_per_s", "interval_s"), [(1e4, 60.0), (1e7, 1.0), (2e8, 0.1)])
def test_the_forcing_integral_does_not_carry_the_constant_rows_drift(
    rate_per_s: float, interval_s: float
) -> None:
    """The drift reached every state that reads the constant, not only the constant.

    Each squaring multiplies the constant's entry into the forcing column.
    Before `PL-2MD9`, this column was therefore off by the same factor as the
    constant: -1.9e-9, -3.0e-8 and -6.0e-8 relative error in these three
    cases. The result was a delivered fraction scaled without any setting
    changing. With the row restored, the column is within 1.4e-15 of the
    closed form in all three cases, measured on 2026-10-03. The tolerance
    below is ten times above that and five orders of magnitude below the
    drift.
    """

    propagator = matrix_exponential(_forced_decay(rate_per_s), TimeStep(interval_s))

    assert propagator[0][1] == pytest.approx(
        FORCED_DECAY_LEVEL * -expm1(-rate_per_s * interval_s), rel=1.4e-14, abs=0
    )


@pytest.mark.parametrize(
    ("first_s", "second_s", "horizon_s"),
    [(0.1, 0.1, 1.0), (0.1, 3599.9, 3600.0), (12.0, 48.0, 60.0)],
)
def test_propagating_twice_matches_propagating_once(
    first_s: float, second_s: float, horizon_s: float
) -> None:
    """exp(A s) exp(A t) = exp(A (s + t)) for a constant A, at any split.

    This identity is what lets the interval be an argument rather than a
    fixed step. A caller taking many small steps and a caller asking for the
    whole horizon at once must reach the same state.

    `horizon_s` selects the row of `WORST_RELATIVE_ERROR_MEASURED` whose
    tolerance this pair must meet. It is the nearest measured interval at or
    above the total, because the total sets how many squarings are done.
    """

    matrix = SystemMatrix(
        (
            (-0.0333, 0.0222, 0.0, 0.004),
            (0.0111, -0.0484, 0.0342, 0.0),
            (0.0, 0.0238, -0.0238, 0.0),
            (0.0, 0.0, 0.0, 0.0),
        )
    )
    later = matrix_exponential(matrix, TimeStep(second_s))
    earlier = matrix_exponential(matrix, TimeStep(first_s))
    composed = [
        [sum(later[row][k] * earlier[k][column] for k in range(4)) for column in range(4)]
        for row in range(4)
    ]
    direct = matrix_exponential(matrix, TimeStep(first_s + second_s))
    tolerance = _relative_tolerance(horizon_s)

    for row in range(4):
        for column in range(4):
            assert composed[row][column] == pytest.approx(
                direct[row][column], rel=tolerance, abs=1e-300
            )


def test_many_small_steps_match_one_long_one() -> None:
    """Stepping is exact, so repeating the step must reach the exact horizon.

    A shipped run depends on this property, and an operator split does not
    have it. Taking 600 steps of 0.1 s lands on the same state as a single
    60 s propagation, within rounding rather than within a step-size error.
    """

    matrix = _two_compartment_exchange(0.0111, 0.0267)
    step = matrix_exponential(matrix, TimeStep(0.1))

    state: tuple[float, ...] = (0.05, 0.0)

    for _ in range(600):
        state = propagate(step, state)

    assert state == pytest.approx(
        propagate(matrix_exponential(matrix, TimeStep(60.0)), (0.05, 0.0)),
        rel=_relative_tolerance(60.0),
        abs=0,
    )


@pytest.mark.parametrize("interval_s", [0.1, 1.0, 100.0, 86_400.0])
def test_propagator_of_a_transfer_system_is_entrywise_nonnegative(interval_s: float) -> None:
    """Check the guarantee that the shift exists to provide, on a stiff, sparse system.

    The longest interval is the supported run length, the longest that a
    `TimeStep` holds.

    The rates below span five orders of magnitude, which is where a series in
    the unshifted matrix cancels hardest. No entry may be negative. A
    negative entry is what would carry a compartment below zero, and that
    would be reported as a numerical failure of the model rather than of the
    summation.
    """

    fast, slow = 5.0, 5e-5
    matrix = SystemMatrix(
        (
            (-fast, fast, 0.0, 0.0),
            (slow, -(slow + fast), fast, 0.0),
            (0.0, slow, -(slow + slow), slow),
            (0.0, 0.0, slow, -slow),
        )
    )

    for row in matrix_exponential(matrix, TimeStep(interval_s)):
        for value in row:
            assert value >= 0.0


def test_the_scaling_threshold_is_what_decides_a_squaring() -> None:
    """Crossing the documented bound must not change the result.

    Two intervals on either side of `MAXIMUM_SERIES_ARGUMENT_NORM / ||B||`
    take different paths through the routine. One takes no squarings and the
    other takes one. Agreement across the boundary is what shows that the
    scaling is undone correctly.
    """

    matrix = _two_compartment_exchange(0.5, 0.5)
    boundary_s = MAXIMUM_SERIES_ARGUMENT_NORM

    below = matrix_exponential(matrix, TimeStep(boundary_s * 0.999))
    above = matrix_exponential(matrix, TimeStep(boundary_s * 1.001))

    assert isclose(below[0][0], above[0][0], rel_tol=2e-3)
    assert below[0][0] == pytest.approx(0.5 * (1.0 + exp(-boundary_s * 0.999)), rel=1e-14, abs=0)
    assert above[0][0] == pytest.approx(0.5 * (1.0 + exp(-boundary_s * 1.001)), rel=1e-14, abs=0)


@pytest.mark.parametrize(
    ("matrix", "message"),
    [
        ((), "^matrix has no rows$"),
        (((0.0, 0.0),), "^matrix has 1 rows but row 0 has 2 entries, so it is not square$"),
        (((float("nan"),),), r"^matrix\[0\]\[0\] is nan, which is not finite$"),
        (((float("inf"),),), r"^matrix\[0\]\[0\] is inf, which is not finite$"),
    ],
)
def test_a_system_matrix_refuses_a_matrix_no_system_has(
    matrix: tuple[tuple[float, ...], ...], message: str
) -> None:
    """An empty, ragged or non-finite matrix is refused when it is built, before any arithmetic."""

    with pytest.raises(SimulationConfigurationError, match=message):
        SystemMatrix(matrix)


def _row_sum_of(rate_per_s: float) -> SystemMatrix:
    """Return a matrix whose shifted form has a largest row sum of `rate_per_s`.

    The shift is the rate on the diagonal, and each shifted row sums to the
    rate. So over one second, the series argument's norm is the rate itself.
    """

    return SystemMatrix(((-rate_per_s, rate_per_s), (0.0, 0.0)))


ONE_SECOND = TimeStep(1.0)


@pytest.mark.parametrize(
    ("rate_per_s", "squarings"),
    [
        (MAXIMUM_SERIES_ARGUMENT_NORM, 0),
        (2.0 * MAXIMUM_SERIES_ARGUMENT_NORM, 1),
        (3.0 * MAXIMUM_SERIES_ARGUMENT_NORM, 2),
        (2.0**22 * MAXIMUM_SERIES_ARGUMENT_NORM, 22),
        (2.0**MAXIMUM_SQUARINGS * MAXIMUM_SERIES_ARGUMENT_NORM, MAXIMUM_SQUARINGS),
    ],
)
def test_the_count_of_squarings_halves_the_norm_to_the_series_bound(
    rate_per_s: float, squarings: int
) -> None:
    """The count is the least s for which the norm over 2**s is at most the series bound.

    `squarings_for` reports the count that `matrix_exponential` performs, and
    the agent balance's limit widens by what it adds (`PL-TLKY`). Each expected
    count is worked out from the norm, which is the rate for this matrix over
    one second. The norm is set by the rate rather than by the interval,
    because a `TimeStep` is at most the supported run length, 86 400 s, and the
    most squarings need a norm of 2**32 times the series bound.
    """

    assert squarings_for(_row_sum_of(rate_per_s), ONE_SECOND) == squarings


@pytest.mark.parametrize(
    ("interval_s", "squarings"),
    [
        (MAXIMUM_SERIES_ARGUMENT_NORM, 0),
        (2.0 * MAXIMUM_SERIES_ARGUMENT_NORM, 1),
        (3.0 * MAXIMUM_SERIES_ARGUMENT_NORM, 2),
        # 86 400 s over the bound of 0.0625 is 1 382 400, between 2**20 and 2**21.
        (86_400.0, 21),
    ],
)
def test_the_count_of_squarings_grows_with_the_interval(interval_s: float, squarings: int) -> None:
    """At a rate of 1 per second the norm is the interval itself, so the count follows it.

    The test above holds the interval at one second and varies the rate. This
    one holds the rate and varies the interval, from 0.0625 s to the
    supported run length. Each expected count is worked out by hand from the
    interval and the series bound.
    """

    assert squarings_for(_row_sum_of(1.0), TimeStep(interval_s)) == squarings


def test_a_count_above_the_cap_is_refused_as_the_exponential_refuses_it() -> None:
    rate_per_s = 2.0 ** (MAXIMUM_SQUARINGS + 1) * MAXIMUM_SERIES_ARGUMENT_NORM

    for compute in (matrix_exponential, squarings_for):
        with pytest.raises(SimulationConfigurationError, match="takes 33 squarings"):
            compute(_row_sum_of(rate_per_s), ONE_SECOND)


def test_the_count_is_returned_as_a_squaring_count() -> None:
    """The count comes back built as its type, so the rounding bounds can take it unchecked again.

    The norm here is three times the series bound, which takes two squarings
    to halve below it, worked out by hand as in the tests above.
    """

    squarings = squarings_for(_row_sum_of(3.0 * MAXIMUM_SERIES_ARGUMENT_NORM), ONE_SECOND)

    assert type(squarings) is SquaringCount
    assert squarings == 2


@pytest.mark.parametrize("squarings", [0, 1, MAXIMUM_SQUARINGS])
def test_a_squaring_count_holds_each_count_the_module_performs(squarings: int) -> None:
    """A count of none, of one, and of 32, the most that `matrix_exponential` performs, is built."""

    count = SquaringCount(squarings)

    require_squaring_count(count)
    assert count == squarings


@pytest.mark.parametrize(
    ("squarings", "message"),
    [
        (-1, "squarings must be at least zero, and -1 is not"),
        (
            MAXIMUM_SQUARINGS + 1,
            "squarings must be at most 32, and 33 is not; core/matrix_exponential.py refuses a "
            "propagator that needs more, so its rounding has no stated bound",
        ),
    ],
)
def test_a_squaring_count_outside_what_the_module_performs_is_refused(
    squarings: int, message: str
) -> None:
    """A count below zero, or above the 32 squarings the module performs, cannot be built.

    A count above 32 has no rounding bound, because `matrix_exponential`
    refuses the propagator that would need it.
    """

    with pytest.raises(SimulationConfigurationError, match=f"^{re.escape(message)}$"):
        SquaringCount(squarings)


@pytest.mark.parametrize(
    ("squarings", "shown_as", "type_name"),
    [(2.0, "2.0", "float"), (True, "True", "bool"), ("2", "'2'", "str")],
)
def test_a_squaring_count_is_built_only_from_an_int(
    squarings: object, shown_as: str, type_name: str
) -> None:
    """A float, a bool or a string is refused as a programming error, whatever its value."""

    message = (
        f"squarings of {shown_as} has type {type_name}, not int: build it from the count "
        "itself, which is then checked against the squarings that "
        "core/matrix_exponential.py performs"
    )

    with pytest.raises(TypeError, match=f"^{re.escape(message)}$"):
        SquaringCount(squarings)  # type: ignore[arg-type]


@pytest.mark.parametrize("squarings", [2, 0, -1])
def test_a_count_not_built_as_a_squaring_count_is_refused_whatever_its_value(
    squarings: int,
) -> None:
    """A bare `int` is refused even when it is a count the module performs.

    Before `PL-LHCL` step (e), each rounding bound checked the count it took
    by hand. Now the count is checked once, where it is built.
    """

    message = (
        f"squarings of {squarings} was not built as SquaringCount, it is int: build it as "
        "SquaringCount(...) where the count is taken, which checks once that "
        "core/matrix_exponential.py performs that many"
    )

    with pytest.raises(TypeError, match=f"^{re.escape(message)}$"):
        require_squaring_count(squarings)


def test_a_system_matrix_refuses_a_negative_off_diagonal_entry() -> None:
    """A negative transfer rate is refused, not shifted around.

    The nonnegativity guarantee applies to Metzler matrices only. Accepting a
    matrix outside that class would return a propagator that silently lacks
    the property the rest of `core/` relies on. Moler and Van Loan's own
    counterexample for Method 1 is such a matrix. It is a reminder that the
    class is a real restriction rather than a formality.
    """

    with pytest.raises(
        SimulationConfigurationError,
        match=(
            r"^matrix\[1\]\[0\] is -64\.0, but an off-diagonal entry is a transfer rate "
            "and must not be negative$"
        ),
    ):
        SystemMatrix(((-49.0, 24.0), (-64.0, 31.0)))


@pytest.mark.parametrize(
    ("interval_s", "failure"),
    [
        (0.0, "0.0 is not greater than zero"),
        (-0.1, "-0.1 is not greater than zero"),
        (float("nan"), "nan is not finite"),
        (float("inf"), "inf is not finite"),
    ],
)
def test_an_interval_that_is_not_a_positive_duration_cannot_be_built(
    interval_s: float, failure: str
) -> None:
    """The interval's own type refuses it by its name, with the value that failed."""

    message = f"^{re.escape(f'interval_s must be positive and finite, and {failure}')}$"

    with pytest.raises(SimulationConfigurationError, match=message):
        TimeStep(interval_s, name="interval_s")


@pytest.mark.parametrize("interval_s", [1.0, 0.0, float("nan")])
def test_both_entry_points_refuse_an_interval_not_built_as_a_time_step(interval_s: float) -> None:
    """A bare number is refused whatever its value, so only a checked interval is propagated over.

    Before `PL-LHCL` step (e), each entry point checked that the interval was
    positive and finite and nothing more. So a propagator could be formed over
    a millisecond's thousandth or a century, outside the steps the model
    supports. The refusal names the type to build.
    """

    message = f"^interval_s of {re.escape(repr(interval_s))} was not built as TimeStep, it is float"

    with pytest.raises(TypeError, match=message):
        matrix_exponential(SystemMatrix(((0.0,),)), interval_s)  # type: ignore[arg-type]

    with pytest.raises(TypeError, match=message):
        squarings_for(SystemMatrix(((0.0,),)), interval_s)  # type: ignore[arg-type]


def test_the_refusal_of_a_bare_interval_says_what_to_build_and_where_the_limits_are() -> None:
    """The whole refusal is compared, so a change to any of its words fails here."""

    with pytest.raises(TypeError) as refused:
        matrix_exponential(SystemMatrix(((0.0,),)), 1.0)  # type: ignore[arg-type]

    assert str(refused.value) == (
        "interval_s of 1.0 was not built as TimeStep, it is float: build it as TimeStep(...) "
        "where the step is chosen, which checks it against the supported steps once "
        '(docs/VERIFICATION.md, "Supported simulation step")'
    )


def test_propagate_rejects_a_state_of_the_wrong_length() -> None:
    with pytest.raises(
        SimulationConfigurationError, match="^state has 3 entries but the propagator is 2x2$"
    ):
        propagate(_identity(2), (0.0, 0.0, 0.0))


def test_propagate_rejects_a_non_finite_state_entry() -> None:
    with pytest.raises(
        SimulationConfigurationError, match=r"^state\[1\] is nan, which is not finite$"
    ):
        propagate(_identity(2), (0.0, float("nan")))


def test_both_entry_points_refuse_a_matrix_not_built_as_a_system_matrix() -> None:
    """A tuple of tuples is refused whatever its entries, so only a checked matrix is used.

    Before `PL-LHCL` step (e), the two entry points ran the three checks on any tuple they
    were given. The checks now run once, when a `SystemMatrix` is built.
    """

    message = (
        "matrix is a tuple, not a SystemMatrix: build it as SystemMatrix(...), which checks "
        "once that it is square, finite and Metzler; build_system_matrix in "
        "core/governing_equations.py builds the model's"
    )

    for compute in (matrix_exponential, squarings_for):
        with pytest.raises(TypeError) as refused:
            compute(((0.0,),), TimeStep(1.0))  # type: ignore[arg-type]

        assert str(refused.value) == message

    require_system_matrix(SystemMatrix(((0.0,),)))


def test_propagate_refuses_a_matrix_not_built_as_a_propagator() -> None:
    """`PL-LHCL` step (e): a step through an unchecked matrix is refused, not taken.

    Before, `propagate` checked only the shape of the matrix it was given. A NaN in it
    became a NaN in every state it reached, and a negative entry could take more agent out
    of a compartment than it held.
    """

    with pytest.raises(TypeError) as refused:
        propagate(((float("nan"), 0.0), (0.0, 1.0)), (0.5, 1.0))  # type: ignore[arg-type]

    assert str(refused.value) == (
        "propagator is a tuple, not a Propagator: take it from matrix_exponential, which "
        "checks it once (core/matrix_exponential.py)"
    )

    require_propagator(_identity(2))


@pytest.mark.parametrize(
    ("rows", "message"),
    [
        ((), "the propagator has no rows"),
        (((1.0, 0.0),), "the propagator has 1 rows but row 0 has 2 entries, so it is not square"),
        (((1.0, float("inf")), (0.0, 1.0)), "the propagator[0][1] is inf, which is not finite"),
        (
            ((1.0, 0.0), (-1e-18, 1.0)),
            "the propagator[1][0] is -1e-18, but the exponential of a Metzler matrix has no "
            "negative entry, and a step through this one could leave a compartment holding "
            "less than no agent",
        ),
        (
            ((0.0, 0.0), (0.0, 0.0)),
            "the propagator is the 2x2 zero matrix, which is singular and so is the "
            "exponential of nothing; its entries have underflowed and it no longer solves "
            "the system",
        ),
    ],
)
def test_a_propagator_refuses_a_matrix_that_is_no_exponential(
    rows: tuple[tuple[float, ...], ...], message: str
) -> None:
    """Each refusal gives the whole message, with the entry that failed."""

    with pytest.raises(SimulationConfigurationError) as refused:
        Propagator(rows)

    assert str(refused.value) == message


def test_a_propagator_accepts_zero_entries_and_stores_its_rows_as_tuples() -> None:
    """A mode that has decayed below the smallest subnormal is 0.0, which a propagator holds."""

    propagator = Propagator([[0.0, 0.5], [0.0, 1.0]])

    assert propagator == ((0.0, 0.5), (0.0, 1.0))
    assert {type(row) for row in propagator} == {tuple}


@pytest.mark.parametrize("protocol", range(pickle.HIGHEST_PROTOCOL + 1))
@pytest.mark.parametrize(
    "checked", [SystemMatrix, Propagator], ids=lambda checked: checked.__name__
)
def test_a_matrix_restored_from_a_pickle_or_a_copy_is_checked_again(
    checked: type[SystemMatrix | Propagator], protocol: int
) -> None:
    """A copy and a pickle rebuild the matrix through its constructor, so a bad one is refused.

    The saved matrix holds 0.125 above the diagonal. The edited pickle holds
    -0.125 there, which neither type accepts: no Metzler matrix has a negative
    entry off its diagonal, and no propagator has a negative entry at all. The
    expected refusal is the one the constructor gives when it is called
    directly with the edited rows. Before `CheckedTuple.__reduce__`, protocols
    0 and 1 loaded the edited matrix without its checks (`PL-LHCL` step (e)).
    """

    built = checked([[0.75, 0.125], [0.25, 0.625]])
    saved = pickle.dumps(built, protocol=protocol)

    for restored in (copy.copy(built), copy.deepcopy(built), pickle.loads(saved)):
        assert type(restored) is checked
        assert restored == built

    with pytest.raises(SimulationConfigurationError) as built_directly:
        checked([[0.75, -0.125], [0.25, 0.625]])

    with pytest.raises(
        SimulationConfigurationError, match=f"^{re.escape(str(built_directly.value))}$"
    ):
        pickle.loads(_tampered(saved, 0.125, -0.125, protocol))


# `PL-3PRZ`: the squarings can produce a result that is finite and entrywise
# nonnegative but is still not a propagator. `_require_finite` accepted both of
# the states below. `AgentUptakeSystem` then stepped on them and reported a
# concentration of exactly zero while its mass-balance check passed.


def test_refuses_the_zero_matrix_the_squarings_can_produce() -> None:
    """Every mode decays below the smallest subnormal, in a system with no constant state.

    Over 100 s the two modes fall to `exp(-1000)` and `exp(-900)`, and eleven
    squarings carry both below the smallest subnormal. The zero matrix is
    finite and entrywise nonnegative, so it satisfies both properties that
    this module states.

    The zero matrix was first reached at an alveolar volume of 1e-300 L
    (`PL-3PRZ`). Since `PL-2MD9`, that case stops earlier, at
    `MAXIMUM_SQUARINGS`. A matrix with a constant state no longer reaches the
    zero matrix at all, because that state's row is kept as the identity's row.
    """

    with pytest.raises(
        SimulationConfigurationError,
        match=(
            r"^the propagator is the 2x2 zero matrix, which is singular and so is the "
            r"exponential of nothing; its entries have underflowed and it no longer "
            r"solves the system$"
        ),
    ):
        matrix_exponential(SystemMatrix(((-10.0, 0.0), (0.0, -9.0))), TimeStep(100.0))


def test_refuses_an_interval_needing_more_squarings_than_its_error_bound_allows() -> None:
    """`PL-2MD9`: past `MAXIMUM_SQUARINGS` the result is refused, not returned.

    Each squaring can double the error that the scaled propagator carries.
    Past 32 squarings, that error bound exceeds one part in a million. A rate
    of 2**29 per second over 1 s needs 33. The refusal comes before any
    arithmetic. That is what stops an alveolar volume of 1e-18 L from
    returning a propagator that is wrong in every entry.
    """

    with pytest.raises(
        SimulationConfigurationError,
        match=(
            r"^the shifted matrix has a row sum of 536870912\.0 over 1\.0 s, which takes "
            r"33 squarings to scale to the series bound of 0\.0625; past 32 the rounding "
            r"error they amplify can exceed one part in a million, so the result could not "
            r"be established in double precision$"
        ),
    ):
        matrix_exponential(SystemMatrix(((-(2.0**29), 0.0), (0.0, 0.0))), TimeStep(1.0))


def test_the_most_squarings_the_module_performs_are_still_performed() -> None:
    """Test the boundary of the refusal above, from the side that it must not catch.

    A rate of 2**28 per second over 1 s needs exactly `MAXIMUM_SQUARINGS`
    squarings, and it is propagated. Its decaying mode is far below the
    smallest subnormal, and its constant state's row is the identity's row.
    """

    shifted_row_sum = 2.0**28

    assert MAXIMUM_SQUARINGS == 32
    assert shifted_row_sum / MAXIMUM_SERIES_ARGUMENT_NORM == 2.0**MAXIMUM_SQUARINGS
    assert matrix_exponential(
        SystemMatrix(((-shifted_row_sum, 0.0), (0.0, 0.0))), TimeStep(1.0)
    ) == ((0.0, 0.0), (0.0, 1.0))


def test_a_single_mode_decaying_past_the_subnormal_floor_is_not_refused() -> None:
    """This is a case that the refusal of the zero matrix above must not catch.

    `exp(-0.5 * 3600)` is a real number that no double can hold, so 0.0 is
    the correct entry for that mode over that horizon. What separates this
    case from the failure is that the undamped mode beside it still
    propagates.
    """

    propagator = matrix_exponential(SystemMatrix(((-0.5, 0.0), (0.0, 0.0))), TimeStep(3600.0))

    assert propagator[0][0] == 0.0
    assert propagator[1][1] == 1.0


def test_refuses_a_matrix_whose_scaled_norm_overflows_rather_than_raising_overflowerror() -> None:
    """`ceil(log2(inf))` raises `OverflowError`, which no caller here keys on.

    The row sum is finite, at 1.3e+307 over 0.1 s. The division by
    `MAXIMUM_SERIES_ARGUMENT_NORM` is what reaches `inf`. The model reached
    this case at an alveolar volume of 1e-309 L.
    """

    with pytest.raises(
        SimulationConfigurationError,
        match=(
            r"^the shifted matrix has a row sum of 1\.3000000000000002e\+307 over 0\.1 s, "
            r"and scaling it to the series bound of 0\.0625 overflows, so the number of "
            r"squarings is not computable; the rates in this matrix are too large to "
            r"propagate in double precision$"
        ),
    ):
        matrix_exponential(SystemMatrix(((-1.3e308, 0.0), (0.0, 0.0))), TimeStep(0.1))


def test_propagate_sums_each_row_with_the_compensation_sum_provides() -> None:
    """`PL-R460`: the property that let the inner product be rewritten without changing results.

    `propagate()` sums each row's products with the built-in `sum`, whose
    float path is Neumaier-compensated. The products below are `1.0`, `1e16`
    and `-1e16`. A naive left fold loses the `1.0` when it adds it to `1e16`,
    and returns `0.0`. `sum` returns the exact `1.0`.

    That is why `sum(map(mul, row, state))` and the generator over
    `range(size)` that it replaced are bit-identical rather than merely close.
    Both hand `sum` the same floats, and the compensation makes the result
    independent of how they were produced. A rewrite to an explicit
    accumulator loop would be neither bit-identical nor close. It would change
    a safety-critical result without failing a test that only checked the
    products. This test pins the property.
    """

    ones = Propagator(((1.0, 1.0, 1.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0)))

    advanced = propagate(ones, (1.0, 1e16, -1e16))

    assert advanced[0] == 1.0
    assert advanced[1] == 1.0
    assert advanced[2] == -1e16
