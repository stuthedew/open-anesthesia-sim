"""`core/rounding.py` states each bound and each fixed allowance, and nothing else in `src/` does.

The expected values here are worked out in the tests themselves, from powers
of two and from the supported ranges, and not read back from the module.
"""

import ast
import math
import re
from collections.abc import Callable
from decimal import ROUND_CEILING, ROUND_FLOOR, Context, Decimal, localcontext
from functools import partial
from pathlib import Path

import pytest
from hypothesis import given, settings, target
from hypothesis import strategies as st
from test_generated_runs import _COEFFICIENTS, _POSITIONS, _VOLUMES_L, ONE_STEP, Plan, _build
from test_numerical_envelope import _decimal_exponential, _squarings
from test_numerical_envelope_sweep import CEILING, Corner

from anesthesia_sim.core.concentration import Fraction
from anesthesia_sim.core.exceptions import SimulationConfigurationError
from anesthesia_sim.core.governing_equations import (
    DELIVERED_AGENT_L,
    STATE_SIZE,
    UNIT_STATE,
    build_system_matrix,
)
from anesthesia_sim.core.matrix_exponential import (
    MAXIMUM_SERIES_ARGUMENT_NORM,
    MAXIMUM_SQUARINGS,
    SERIES_TERMS,
    SquaringCount,
    matrix_exponential,
    propagate,
)
from anesthesia_sim.core.numerical_envelope import MINIMUM_VOLUME_L
from anesthesia_sim.core.rounding import (
    AGENT_ACCOUNTING_RELATIVE_TOLERANCE,
    CARDIAC_OUTPUT_RELATIVE_TOLERANCE,
    CARDIAC_OUTPUT_TOLERANCE_L_S,
    FLOW_FRACTION_TOLERANCE,
    MACHINE_EPSILON,
    MAXIMUM_SQUARING_ALLOWANCE,
    PROPAGATOR_ROUNDING_UNITS,
    RUNNING_TOTAL_ROUNDING,
    SMALLEST_FULL_PRECISION_MAGNITUDE,
    WHOLE_COUNT_TOLERANCE,
    SquaringAllowance,
    largest_squaring_allowance,
    propagator_rounding,
    require_squaring_allowance,
    run_rounding,
    squaring_allowance,
)
from anesthesia_sim.core.simulation_step import SIMULATION_STEP_S
from anesthesia_sim.core.supported_ranges import (
    MAXIMUM_CARDIAC_OUTPUT_L_MIN,
    MAXIMUM_ELAPSED_SIMULATION_TIME_S,
    MAXIMUM_STEP_COUNT,
    MINIMUM_TIME_STEP_S,
    StepCount,
    TimeStep,
)
from anesthesia_sim.core.units import SECONDS_PER_MINUTE

SOURCE_ROOT = Path(__file__).resolve().parents[2] / "src" / "anesthesia_sim"

STEPS_IN_THE_LONGEST_RUN = int(MAXIMUM_STEP_COUNT)
"""The most steps a run can take: one for each second of the longest supported run."""

MOST_SQUARINGS_IN_A_SHIPPED_STEP = SquaringCount(3)
"""The most squarings that a shipped agent's one-second step needs.

`tests/unit/test_numerical_envelope_sweep.py` counts them at every corner of
the supported flows and fails when a shipped agent needs more.
"""

AGENT_CREATED_IN_ONE_INTERVAL = 2.0**-9
"""The most agent that the fraction rows may create in one propagator's interval, as a share.

The derivation of `PROPAGATOR_ROUNDING_UNITS` assumes this as its third
condition. Tissue flows that exceed cardiac output are what could create
agent, so the cardiac-output allowance is held to it below.
"""

_INTERVALS_S = st.sampled_from((float(SIMULATION_STEP_S), 0.1, MINIMUM_TIME_STEP_S)) | st.floats(
    MINIMUM_TIME_STEP_S, float(SIMULATION_STEP_S)
)
"""The interval of one propagator, from a millisecond to the one-second step that a run takes.

A run steps by one second, and `RunDefinition.state_at` forms a propagator
over any interval. The bound is stated for a propagator, so these steps are
drawn across the intervals that the envelope was measured for.
"""


def test_the_arithmetic_constants_are_those_of_a_64_bit_float() -> None:
    """The spacing above 1 is 2**-52, and full precision ends at 2**-1022 divided by that."""

    assert MACHINE_EPSILON == 2.0**-52
    assert SMALLEST_FULL_PRECISION_MAGNITUDE == 2.0**-970
    assert RUNNING_TOTAL_ROUNDING == 2.0**-51


@pytest.mark.parametrize("squarings", [0, 1, 16, 19, MAXIMUM_SQUARINGS])
def test_one_propagator_is_bounded_by_ten_times_the_doubled_spacing(squarings: int) -> None:
    """The bound is 10 times 2**squarings times 2**-52.

    Ten is exact in binary and the other factors are powers of two, so the
    product is exact and the comparison needs no tolerance.
    """

    assert PROPAGATOR_ROUNDING_UNITS == 10.0
    assert propagator_rounding(SquaringCount(squarings)) == 10.0 * 2.0 ** (squarings - 52)


def test_the_bound_at_the_cap_on_squarings_is_under_one_part_in_100_000() -> None:
    """At 32 squarings the bound is 10 times 2**-20, which is 9.54e-6."""

    assert MAXIMUM_SQUARINGS == 32
    assert propagator_rounding(SquaringCount(MAXIMUM_SQUARINGS)) == 10.0 * 2.0**-20
    assert propagator_rounding(SquaringCount(MAXIMUM_SQUARINGS)) < 1e-5


_DOWNWARD = Context(prec=40, rounding=ROUND_FLOOR)
"""Decimal arithmetic that rounds down, for a denominator under an upper bound."""


def _exp_upper_bound(x: Decimal) -> Decimal:
    """Return an upper bound on e**x for 0 <= x < 1: e**x <= 1 / (1 - x), because e**-x >= 1 - x."""

    return 1 / _DOWNWARD.subtract(1, x)


def _derived_step_error_in_leading_terms(squarings: int) -> Decimal:
    """Return the derived bound on one step's error, in units of 2**squarings times 2**-52.

    This is the derivation in the docstring of `PROPAGATOR_ROUNDING_UNITS`,
    computed here from the matrix exponential module's constants and the size
    of the state, and not read from `core/rounding.py`. Every quantity is
    nonnegative, so a relative bound on each number carries through sums and
    products. A product of m rounded results lies within (1 + u)**m - 1 of the
    exact one, where u = 2**-53. Errors are measured in the row sums of the
    fraction rows, with the forcing column divided by the delivered fraction.
    Every operation rounds up, and each denominator rounds down, so the result
    is an upper bound on the derivation's figure.
    """

    with localcontext(Context(prec=40, rounding=ROUND_CEILING)):
        u = Decimal(2) ** -53
        # The scaled argument's rows sum to at most 1/16. The fraction rows may
        # add up to 2**-9 of agent over the step, and the squarings' rounding
        # adds a few parts in 10**15 to the norm. 0.065 is above all three.
        theta = Decimal("0.065")
        assert Decimal(MAXIMUM_SERIES_ARGUMENT_NORM) + Decimal(
            AGENT_CREATED_IN_ONE_INTERVAL
        ) < Decimal("0.0646")
        # Agent created at a rate r with r * dt <= 2**-9 lets the exact
        # propagator's rows sum to e**(r * dt) over the step.
        creation = Decimal(AGENT_CREATED_IN_ONE_INTERVAL)

        # One compensated sum of n nonnegative terms lies within
        # u + gamma_(n-1)**2 of the exact sum (Ogita, Rump and Oishi,
        # Proposition 4.5). One entry of a product of nonnegative matrices
        # rounds each product and then the sum.
        gamma = (STATE_SIZE - 1) * u / _DOWNWARD.subtract(1, (STATE_SIZE - 1) * u)
        compensated = u + gamma * gamma
        product = (1 + u) * (1 + compensated) - 1

        # The series. For each order, term k has four roundings of at most u
        # (the shift, the scaling by the interval, the product and the
        # division by k) and one compensated sum. It then passes through
        # SERIES_TERMS - k + 1 plain additions. The identity term passes
        # through every addition.
        series = (1 + u) ** SERIES_TERMS - 1

        for order in range(1, SERIES_TERMS + 1):
            rounding = (1 + u) ** (3 * order + SERIES_TERMS + 1) * (1 + compensated) ** order - 1
            series += rounding * theta**order / math.factorial(order)

        truncation = (
            theta ** (SERIES_TERMS + 1)
            / math.factorial(SERIES_TERMS + 1)
            / _DOWNWARD.subtract(1, _DOWNWARD.divide(theta, SERIES_TERMS + 2))
        )

        # The decay factor: the argument rounds once, `exp` is within one unit
        # in the last place (2u), and the product with the series rounds once.
        decay = _exp_upper_bound(theta * u) * (1 + 2 * u) * (1 + u) - 1
        error = decay * (_exp_upper_bound(creation) + series) + series + truncation

        # Squaring k multiplies two copies of the propagator over 2**k scaled
        # intervals, whose rows sum to at most e**(r * dt * 2**(k - s)).
        for squaring in range(squarings):
            growth = _exp_upper_bound(creation / 2 ** (squarings - squaring))
            error = error * (2 * growth + error) + product * (growth + error) ** 2

        # Applying the propagator to the state is one more product.
        error += product * (_exp_upper_bound(creation) + error)

        leading_term: Decimal = 2**squarings * Decimal(2) ** -52
        bound: Decimal = error / leading_term

        return bound


def test_the_bound_is_the_derivation_rounded_up_to_a_whole_number() -> None:
    """The derivation gives at most 9.13 leading terms at any number of squarings, rounded up to 10.

    A change to the series, its scaling or the size of the state changes the
    derivation, and this test then fails until the constant is derived again.
    """

    derived = [_derived_step_error_in_leading_terms(s) for s in range(MAXIMUM_SQUARINGS + 1)]

    assert Decimal("9.11") < derived[0] < Decimal("9.12")
    assert max(derived) < Decimal("9.13")
    assert math.ceil(max(derived)) == PROPAGATOR_ROUNDING_UNITS


WORST_STEPS_FOUND = (
    # Found by the blind review of the rounding module: 5 squarings, 3.35.
    (
        Corner(
            circuit_l=918.8696053890402,
            alveolar_l=1662.2739873313274,
            venous_l=0.013309137204588203,
            tissue_l=0.05379281056928648,
            blood_gas=775.1252855300395,
            tissue_blood=1.453520370492207,
        ),
        (0.4428973210177197, 0.42985577848716605, 1.0),
        0.1,
    ),
    # 4 squarings, 3.33.
    (
        Corner(
            circuit_l=0.01,
            alveolar_l=0.145075755865501,
            venous_l=5.7161830603660375,
            tissue_l=10000.0,
            blood_gas=0.397271461156513,
            tissue_blood=0.5074610095330717,
        ),
        (0.33396054011682375, 0.17749199346523858, 0.7383306882317353),
        0.1,
    ),
    # 7 squarings, 3.47, the largest found.
    (
        Corner(
            circuit_l=10000.0,
            alveolar_l=0.03119749772434302,
            venous_l=96.08952938553124,
            tissue_l=0.01,
            blood_gas=0.07344877286040184,
            tissue_blood=0.015801676017017346,
        ),
        (1.0, 1.0, 1.0),
        0.006962811064408954,
    ),
    # 9 squarings, 3.24.
    (
        Corner(
            circuit_l=272.1103431518297,
            alveolar_l=0.01,
            venous_l=54.72899174820302,
            tissue_l=0.01,
            blood_gas=305.7960665790651,
            tissue_blood=4.740562115912101,
        ),
        (0.0651042623088064, 0.02944111131744198, 0.0610483163381339),
        0.08528640004880768,
    ),
)
"""The steps with the largest propagator error among 240 000 drawn across the numerical envelope.

Each entry gives the volumes and coefficients, the three flows as shares of
their supported ranges, and the propagator's interval in seconds. The comment
on each gives the squarings that the propagator needs and its error on
2026-11-11, in leading terms. The intervals are those of the search, which
drew them from 1 ms to 0.1 s.
"""


def _propagator_error_in_leading_terms(
    corner: Corner, flows: tuple[float, float, float], step_s: float
) -> float:
    """Return the largest error in one fraction's row of the propagator, in leading terms.

    The propagator is compared with a 50-digit evaluation of the same
    exponential. A row's error is the sum of its entries' errors, which bounds
    how far the row can move a fraction, as a share of the largest value in
    the state. One leading term is 2**squarings times 2**-52. The squarings
    are counted by `test_numerical_envelope._squarings`, independently of the
    module under test.
    """

    system = _build(Plan(None, corner, 0.5, flows, 0.5, ONE_STEP))
    matrix = build_system_matrix(system.equation_settings())
    computed = matrix_exponential(matrix, TimeStep(step_s))
    exact = _decimal_exponential(matrix, str(Decimal(step_s)))
    leading_term = 2.0 ** (_squarings(matrix, step_s) - 52)

    return (
        max(
            float(
                sum(
                    abs(Decimal(value) - reference)
                    for value, reference in zip(row, exact_row, strict=True)
                )
            )
            for row, exact_row in zip(
                computed[:DELIVERED_AGENT_L], exact[:DELIVERED_AGENT_L], strict=True
            )
        )
        / leading_term
    )


def test_the_worst_steps_found_pass_three_leading_terms_and_stay_inside_the_derived_bound() -> None:
    """The derived bound of 10 holds at the worst steps found, which reach about a third of it.

    The 10 and the 3 are literals here. The largest error must pass 3 leading
    terms. That shows these steps still measure what they were listed for, and
    that the derived bound is within a factor of about three of an error that
    correct arithmetic makes. The comparison with 3 is made on the largest of
    the four and not on each, because another computer's `exp` may round one
    entry differently.
    """

    errors = [_propagator_error_in_leading_terms(*step) for step in WORST_STEPS_FOUND]

    assert all(error <= 10.0 for error in errors), errors
    assert max(errors) > 3.0, errors


@st.composite
def _one_step_from_a_drawn_state(
    draw: st.DrawFn,
) -> tuple[Corner, tuple[float, float, float], float, float, tuple[float, ...]]:
    """Draw a system inside the numerical envelope, an interval and a state of its fractions.

    The volumes, coefficients, flows and dial are drawn as the generated runs
    draw them, and the interval from `_INTERVALS_S`. Each fraction is drawn on
    its own, from 0 to the input ceiling, so the state need not be one that a
    run reaches.
    """

    corner = Corner(
        draw(_VOLUMES_L), draw(_VOLUMES_L), draw(_VOLUMES_L), draw(_VOLUMES_L), *draw(_COEFFICIENTS)
    )
    flows = (draw(_POSITIONS), draw(_POSITIONS), draw(_POSITIONS))
    fractions = tuple(draw(_POSITIONS) * CEILING for _ in range(DELIVERED_AGENT_L))

    return corner, flows, draw(_POSITIONS), draw(_INTERVALS_S), fractions


@settings(max_examples=200)
@given(_one_step_from_a_drawn_state())
def test_a_step_drawn_across_the_envelope_stays_inside_the_derived_bound(
    drawn: tuple[Corner, tuple[float, float, float], float, float, tuple[float, ...]],
) -> None:
    """One step's error in every fraction stays within 10 leading terms of the scale.

    The expected state is a 50-digit evaluation of the same exponential,
    applied to the same state. The scale is the larger of the largest fraction
    in the state and the delivered fraction, which is what the bound is stated
    against. One leading term is 2**squarings times 2**-52, with the squarings
    counted by `test_numerical_envelope._squarings`. On 2026-11-14 the largest
    error among 240 000 such steps, each from four drawn states, was 3.5
    leading terms.
    """

    corner, flows, dial, step_s, fractions = drawn
    system = _build(Plan(None, corner, 0.5, flows, dial, ONE_STEP))
    settings_now = system.equation_settings()
    matrix = build_system_matrix(settings_now)
    state = (*fractions, 0.0, 0.0, 1.0)
    assert len(state) == STATE_SIZE and state[UNIT_STATE] == 1.0
    scale = max(*fractions, settings_now.delivered_partial_pressure_fraction)

    stepped = propagate(matrix_exponential(matrix, TimeStep(step_s)), state)
    exact = _decimal_exponential(matrix, str(Decimal(step_s)))
    leading_term = 2.0 ** (_squarings(matrix, step_s) - 52)

    if scale == 0.0:
        assert stepped[:DELIVERED_AGENT_L] == (0.0,) * DELIVERED_AGENT_L
        return

    error = max(
        abs(
            Decimal(stepped[row])
            - sum(exact[row][column] * Decimal(state[column]) for column in range(STATE_SIZE))
        )
        for row in range(DELIVERED_AGENT_L)
    )
    in_leading_terms = float(error) / scale / leading_term

    target(in_leading_terms, label="one step's error, in leading terms")
    assert in_leading_terms <= PROPAGATOR_ROUNDING_UNITS


@pytest.mark.parametrize(
    "bound",
    [propagator_rounding, squaring_allowance, partial(run_rounding, steps=StepCount(1))],
    ids=["propagator", "allowance", "run"],
)
@pytest.mark.parametrize(
    ("not_a_count", "shown_and_type"),
    [
        (3, "3 was not built as SquaringCount, it is int"),
        (True, "True was not built as SquaringCount, it is bool"),
        (2.5, "2.5 was not built as SquaringCount, it is float"),
    ],
    ids=["int", "bool", "float"],
)
def test_each_bound_refuses_a_count_not_built_as_a_squaring_count(
    bound: Callable[[SquaringCount], float], not_a_count: object, shown_and_type: str
) -> None:
    """`PL-LHCL`: a bare count carries no proof that a propagator performs it, so it is refused.

    Until `SquaringCount`, each bound checked a bare `int` against the cap by
    hand. The count's own refusals are tested with the type, in
    `tests/unit/test_matrix_exponential.py`.
    """

    with pytest.raises(TypeError) as refusal:
        bound(not_a_count)  # type: ignore[arg-type]

    assert str(refusal.value) == (
        f"squarings of {shown_and_type}: build it as SquaringCount(...) where the count is "
        "taken, which checks once that core/matrix_exponential.py performs that many"
    )


@pytest.mark.parametrize(
    "bound",
    [propagator_rounding, squaring_allowance, partial(run_rounding, steps=StepCount(1))],
    ids=["propagator", "allowance", "run"],
)
def test_each_bound_refuses_a_count_of_steps_as_a_count_of_squarings(
    bound: Callable[[SquaringCount], float],
) -> None:
    """A `StepCount` of 3 counts steps, not squarings, so each bound refuses it by name.

    Before `PL-LHCL` step (e), each bound took any `int` from 0 to 32, a
    `StepCount` included.
    """

    with pytest.raises(TypeError) as refusal:
        bound(StepCount(3))  # type: ignore[arg-type]

    assert str(refusal.value) == (
        "squarings of 3 was built as StepCount, which is not SquaringCount: it is another "
        "quantity, so build SquaringCount from the value that squarings should hold, not from "
        "this one (core/checked_number.py)"
    )


def test_a_number_of_steps_not_built_as_a_step_count_is_refused() -> None:
    """A bare `int` carries no proof that it is whole and nonnegative, so it is refused."""

    with pytest.raises(TypeError, match="StepCount"):
        run_rounding(SquaringCount(0), 5)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("steps", "shown"),
    [(MAXIMUM_STEP_COUNT + 1, "86401"), (10**5000, "<more than 4,300 digits>")],
    ids=["one-step-past", "5001-digits"],
)
def test_a_bound_for_more_steps_than_the_longest_run_is_refused(steps: int, shown: str) -> None:
    """Both bounds on a run's rounding are derived only for a run of the supported length.

    Before `PL-LHCL`, 86,401 steps returned a bound that no derivation covers,
    and a count of 5,001 digits raised `OverflowError` where it was turned
    into a `float`. The refusal names a count that long without printing its
    digits.
    """

    message = (
        f"a run of {shown} steps of 1 s is past the supported run length of 86400 s (24 h), "
        "which allows at most 86400 steps of that size; past it this model is not claimed "
        'to represent a patient (docs/INTERFACE.md, "Supported run length")'
    )

    for bound in (partial(run_rounding, SquaringCount(0)), largest_squaring_allowance):
        with pytest.raises(SimulationConfigurationError) as refusal:
            bound(StepCount(steps))

        assert str(refusal.value) == message


@given(st.integers(0, MAXIMUM_SQUARINGS), st.integers(0, STEPS_IN_THE_LONGEST_RUN))
def test_a_run_is_bounded_by_the_sum_of_its_steps_bounds(squarings: int, steps: int) -> None:
    """The bound for n steps is n times the bound for one, and no steps carry no rounding.

    Ten times the count is below 2**53 and the other factors are powers of
    two, so the product is exact in either order and the comparison needs no
    tolerance.
    """

    expected = steps * 10.0 * 2.0 ** (squarings - 52)

    bound = run_rounding(SquaringCount(squarings), StepCount(steps))

    assert bound == expected
    assert run_rounding(SquaringCount(squarings), StepCount(0)) == 0.0


@pytest.mark.parametrize("squarings", [0, 1, 3, 22, MAXIMUM_SQUARINGS])
def test_a_steps_squarings_add_ten_times_one_less_than_their_power_of_two(squarings: int) -> None:
    """The allowance is 10 times (2**squarings - 1) times 2**-52, and none without squaring.

    `2**squarings - 1` is exact below 2**53, and the product with 10 and a power
    of two rounds once, so the expected value is the same double.
    """

    allowance = squaring_allowance(SquaringCount(squarings))

    assert type(allowance) is SquaringAllowance
    assert allowance == 10.0 * (2.0**squarings - 1.0) * 2.0**-52
    assert squaring_allowance(SquaringCount(0)) == 0.0


def test_the_largest_allowance_of_the_longest_run_is_about_8_parts_in_10_000() -> None:
    """The cap on an allowance is what 86 400 steps of 22 squarings add, about 8.05e-4.

    Worked by hand: one step of 22 squarings adds 10 times (2**22 - 1) times
    2**-52, which is 9.313e-9. Over 86 400 steps that is 8.0466e-4, and the
    factor for the rounding of the sum, 1 + 86 400 times 2**-52, moves it by
    less than one part in 10**10. So the cap lies between 8.046e-4 and
    8.047e-4, and it is the bound that `largest_squaring_allowance` returns
    for the longest run.
    """

    largest = largest_squaring_allowance(StepCount(STEPS_IN_THE_LONGEST_RUN))

    assert 8.046e-4 < MAXIMUM_SQUARING_ALLOWANCE < 8.047e-4
    assert type(largest) is SquaringAllowance
    assert largest == MAXIMUM_SQUARING_ALLOWANCE


@pytest.mark.parametrize("allowance", [0.0, -0.0, 1e-12, MAXIMUM_SQUARING_ALLOWANCE])
def test_an_allowance_from_none_to_the_cap_is_built(allowance: float) -> None:
    """Every allowance a supported run can carry is built, and minus zero is stored as zero."""

    built = SquaringAllowance(allowance)

    require_squaring_allowance(built)
    assert built == allowance
    assert math.copysign(1.0, built) == 1.0


@pytest.mark.parametrize(
    ("allowance", "failure"),
    [
        (-1e-300, "-1e-300 is negative"),
        (float("nan"), "nan is not finite"),
        (float("inf"), "inf is not finite"),
    ],
)
def test_an_allowance_that_is_negative_or_not_finite_is_refused(
    allowance: float, failure: str
) -> None:
    """A negative allowance would narrow the limit, and one that is not finite would void it."""

    message = f"squaring_allowance must be nonnegative and finite, and {failure}"

    with pytest.raises(SimulationConfigurationError, match=f"^{re.escape(message)}$"):
        SquaringAllowance(allowance)


def test_an_allowance_above_what_the_longest_run_carries_is_refused() -> None:
    """The next float above the cap is refused, so no allowance can widen the limit past a run.

    The cap is the derived bound for 86 400 steps of 22 squarings. An
    allowance above it would let a loss or a gain of agent pass that rounding
    does not explain.
    """

    above = math.nextafter(MAXIMUM_SQUARING_ALLOWANCE, math.inf)
    message = (
        f"squaring_allowance must be at most {MAXIMUM_SQUARING_ALLOWANCE!r}, what 86400 steps "
        f"of 22 squarings add, and {above!r} is not; no run of the supported length reaches it "
        "(MAXIMUM_SQUARING_ALLOWANCE in core/rounding.py)"
    )

    with pytest.raises(SimulationConfigurationError, match=f"^{re.escape(message)}$"):
        SquaringAllowance(above)


@pytest.mark.parametrize(
    ("allowance", "type_name"), [(True, "bool"), ("0.0", "str"), (None, "NoneType")]
)
def test_an_allowance_is_built_only_from_a_number(allowance: object, type_name: str) -> None:
    """A bool, a string or nothing is refused as a programming error, before its value is read."""

    message = (
        f"squaring_allowance of {allowance!r} has type {type_name}, not int or float: build it "
        "from an int or a float, which is then checked against its range "
        "(core/checked_number.py)"
    )

    with pytest.raises(TypeError, match=f"^{re.escape(message)}$"):
        SquaringAllowance(allowance)  # type: ignore[arg-type]


@pytest.mark.parametrize("allowance", [0.0, 1e-12, -1.0])
def test_an_allowance_not_built_as_one_is_refused_whatever_its_value(allowance: float) -> None:
    """A bare `float` is refused where an allowance is stored, even one inside the range."""

    message = (
        f"squaring_allowance of {allowance!r} was not built as SquaringAllowance, it is float: "
        "build it as SquaringAllowance(...) where it is summed, which checks once that a run "
        "of the supported length could carry it"
    )

    with pytest.raises(TypeError, match=f"^{re.escape(message)}$"):
        require_squaring_allowance(allowance)


@pytest.mark.parametrize(
    ("other", "shown_as"),
    [(SquaringCount(3), "3"), (Fraction(1e-9), "1e-09")],
    ids=["squaring-count", "fraction"],
)
def test_another_quantity_is_not_taken_as_an_allowance(other: object, shown_as: str) -> None:
    """A count of squarings or a fraction of one atmosphere is refused by name as an allowance.

    Before `PL-LHCL` step (e), the allowance's hand check took any number in
    its range, so a `Fraction` of 1e-9 was stored as an allowance of 1e-9.
    """

    message = (
        f"squaring_allowance of {shown_as} was built as {type(other).__name__}, which is not "
        "SquaringAllowance: it is another quantity, so build SquaringAllowance from the value "
        "that squaring_allowance should hold, not from this one (core/checked_number.py)"
    )

    for refuse in (SquaringAllowance, require_squaring_allowance):
        with pytest.raises(TypeError, match=f"^{re.escape(message)}$"):
            refuse(other)  # type: ignore[arg-type]


def test_the_agent_balance_limit_of_the_longest_shipped_run_is_2_3_parts_in_10_9() -> None:
    """The limit is 1e-9 widened by what 86 400 steps of three squarings add.

    The fixed share is written here as a literal, so that a change to it fails
    this test. `docs/VERIFICATION.md` § "Mass-balance identity" publishes it. A
    shipped agent's step needs at most three squarings, and each adds 10 times
    7 times 2**-52, which is 1.55e-14. Over 86 400 steps that is 1.34e-9, so
    the limit for the longest run is 2.34e-9 (`PL-TLKY`). A longer run limit
    or a fourth squaring moves it, and the figures in `core/rounding.py` and
    `docs/VERIFICATION.md` must then be read again.
    """

    assert AGENT_ACCOUNTING_RELATIVE_TOLERANCE == 1e-9
    assert STEPS_IN_THE_LONGEST_RUN == 86_400

    widening = STEPS_IN_THE_LONGEST_RUN * squaring_allowance(MOST_SQUARINGS_IN_A_SHIPPED_STEP)

    assert 2.34e-9 < 1e-9 + widening < 2.35e-9


@pytest.mark.parametrize("squarings", range(MAXIMUM_SQUARINGS + 1))
def test_the_widened_limit_is_never_below_the_summed_bound_of_a_supported_run(
    squarings: int,
) -> None:
    """Over any supported run, 1e-9 plus the steps' allowances exceeds their summed bound.

    The summed bound adds 10 times 2**s times 2**-52 for each step
    (`run_rounding`), and the allowance adds 10 times (2**s - 1) times 2**-52.
    So the summed bound gains 10 times 2**-52, 2.2e-15, more than the allowance
    on every step. Over the 86 400 steps of the longest supported run that is
    1.9e-10, less than the 1e-9 the limit starts from, so the limit stays above
    the summed bound however many squarings each step needs. A run limit past
    450 359 steps would end that, and this test would fail.
    """

    steps = STEPS_IN_THE_LONGEST_RUN
    count = SquaringCount(squarings)
    limit = AGENT_ACCOUNTING_RELATIVE_TOLERANCE + steps * squaring_allowance(count)

    assert limit > run_rounding(count, StepCount(steps))


def test_the_perfusion_allowance_admits_rounding_and_refuses_a_transcription_error() -> None:
    """The stored fractions pass, and the fractions De Wolf et al. print do not.

    0.76, 0.18 and 0.06 are the stored fractions, and 0.758, 0.18 and 0.06 are
    the printed ones, which sum to 0.998 (both from the `sources` note in
    `data/patients/reference_adult.json`). The first sum is within a few
    roundings of 1, and the second is 0.002 away.
    """

    assert abs((0.76 + 0.18 + 0.06) - 1.0) <= 4.0 * MACHINE_EPSILON
    assert 4.0 * MACHINE_EPSILON < FLOW_FRACTION_TOLERANCE
    assert abs((0.758 + 0.18 + 0.06) - 1.0) > FLOW_FRACTION_TOLERANCE


def test_the_perfusion_allowance_is_below_the_cardiac_output_allowance_by_more_than_rounding() -> (
    None
):
    """Fractions that the loader accepts give tissue flows that the settings accept.

    Each flow is its fraction times the cardiac output, in L/min, divided by
    60 for L/s. The flows are then summed and compared with the cardiac output
    in L/s. That is one rounding in each product, one in each division, one in
    the compensated sum and one in the cardiac output's own division, so four
    times `MACHINE_EPSILON` covers the rounding with room to spare. The
    perfusion allowance plus that rounding must stay inside the cardiac-output
    allowance. Then the flows of every fraction set that the loader accepts
    pass the settings at every cardiac output, without the fixed part of the
    settings' allowance. `test_governing_equations.py` builds the settings of
    such a patient at the edge of the perfusion allowance.
    """

    assert FLOW_FRACTION_TOLERANCE + 4.0 * MACHINE_EPSILON < CARDIAC_OUTPUT_RELATIVE_TOLERANCE


def test_the_cardiac_output_allowance_creates_less_agent_than_the_propagator_bound_assumes() -> (
    None
):
    """Tissue flows at the edge of the allowance create at most 2**-9 of the state in one interval.

    Flows that exceed cardiac output return more blood to the venous pool than
    leaves it, which creates agent there at a rate of the excess flow over the
    pool's volume. The worst case is the highest supported cardiac output, the
    smallest volume that the numerical envelope allows and the longest
    interval, 24 h. The docstring of `CARDIAC_OUTPUT_RELATIVE_TOLERANCE` gives
    the largest allowance that meets the condition as 1.35e-9, and that figure
    is checked here too.
    """

    longest_interval_s = float(MAXIMUM_ELAPSED_SIMULATION_TIME_S)
    highest_cardiac_output_l_s = MAXIMUM_CARDIAC_OUTPUT_L_MIN / SECONDS_PER_MINUTE
    excess_flow_l_s = (
        CARDIAC_OUTPUT_TOLERANCE_L_S
        + CARDIAC_OUTPUT_RELATIVE_TOLERANCE * highest_cardiac_output_l_s
    )

    created = excess_flow_l_s / MINIMUM_VOLUME_L * longest_interval_s

    assert created <= AGENT_CREATED_IN_ONE_INTERVAL

    largest_allowance = (
        AGENT_CREATED_IN_ONE_INTERVAL * MINIMUM_VOLUME_L / longest_interval_s
        - CARDIAC_OUTPUT_TOLERANCE_L_S
    ) / highest_cardiac_output_l_s

    assert 1.35e-9 < largest_allowance < 1.36e-9


def test_the_whole_count_allowance_separates_rounding_from_a_fractional_count() -> None:
    """0.7 over 0.1 is just below 7 and counts as 7, and two and a half steps do not count as 3.

    The quotient 0.7 / 0.1 is 6.999999999999999 in 64-bit floats, one unit in
    the last place below 7.
    """

    quotient = 0.7 / 0.1

    assert quotient == math.nextafter(7.0, 0.0)
    assert math.floor(quotient + WHOLE_COUNT_TOLERANCE) == 7
    assert math.isclose(quotient, 7, rel_tol=WHOLE_COUNT_TOLERANCE)
    assert not math.isclose(2.5, 3, rel_tol=WHOLE_COUNT_TOLERANCE)
    assert math.floor(2.5 + WHOLE_COUNT_TOLERANCE) == 2


@given(st.lists(st.floats(0.0, 1e3), min_size=1, max_size=2_000))
def test_a_compensated_total_stays_inside_the_running_total_allowance(terms: list[float]) -> None:
    """Kahan's sum of nonnegative terms lies within the allowance of the exactly rounded sum.

    The sum is formed here by the textbook algorithm, and `math.fsum` gives
    the exactly rounded sum to compare it with.
    """

    total = 0.0
    compensation = 0.0

    for term in terms:
        corrected = term - compensation
        summed = total + corrected
        compensation = (summed - total) - corrected
        total = summed

    exact = math.fsum(terms)

    assert abs(total - exact) <= RUNNING_TOTAL_ROUNDING * exact


def test_a_plain_running_total_leaves_the_allowance() -> None:
    """Ten thousand additions of 0.1 by plain `+` leave the allowance by a factor of over 100.

    The allowance therefore tells plain addition from compensated addition.
    """

    total = 0.0

    for _ in range(10_000):
        total += 0.1

    exact = math.fsum([0.1] * 10_000)

    assert abs(total - exact) > 100.0 * RUNNING_TOTAL_ROUNDING * exact


_ALLOWANCE_WORDS = ("TOLERANCE", "ALLOWANCE", "ROUNDING", "EPSILON")
"""A module-level name holding one of these words is treated as a rounding allowance."""


def _module_level_names(path: Path) -> list[str]:
    """Return every name that the module at `path` assigns at its top level."""

    names = []

    for statement in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(statement, ast.Assign):
            targets = statement.targets
        elif isinstance(statement, ast.AnnAssign):
            targets = [statement.target]
        else:
            continue

        names.extend(target.id for target in targets if isinstance(target, ast.Name))

    return names


def test_no_other_module_in_core_or_app_defines_a_rounding_allowance() -> None:
    """Each allowance has one definition, in `core/rounding.py`.

    The test reads every module under `core/` and `app/` for a module-level
    name that says it is a tolerance, an allowance or a rounding figure, or
    that `core/rounding.py` already defines. It finds an allowance by its
    name, so one given another kind of name passes it.
    `MINIMUM_RELATIVE_SCALE_L` guards a division by zero and allows for no
    rounding, so it stays in `core/agent_simulation_validation.py`.
    """

    stated = set(_module_level_names(SOURCE_ROOT / "core" / "rounding.py"))
    elsewhere = []

    assert "AGENT_ACCOUNTING_RELATIVE_TOLERANCE" in stated
    assert "WHOLE_COUNT_TOLERANCE" in stated
    assert "HEIGHT_BAND" in stated

    for package in ("core", "app"):
        for path in sorted((SOURCE_ROOT / package).glob("*.py")):
            if path.name == "rounding.py":
                continue

            for name in _module_level_names(path):
                if name in stated or any(word in name for word in _ALLOWANCE_WORDS):
                    elsewhere.append(f"{package}/{path.name}: {name}")

    assert elsewhere == []
