import copy
import pickle
import re
from dataclasses import astuple, replace
from fractions import Fraction
from math import inf, nan

import pytest

from anesthesia_sim.core.agent_amount import AgentAmount, AgentChange
from anesthesia_sim.core.agent_simulation_validation import (
    MINIMUM_RELATIVE_SCALE_L,
    AgentSimulationValidationResult,
    AgentSimulationValidator,
    ShareOfAgentHandled,
    rejected_check,
    require_totals_compensation,
)
from anesthesia_sim.core.exceptions import (
    AgentSimulationValidationError,
    AnesthesiaSimulationError,
    SimulationConfigurationError,
    SimulationExecutionError,
    SimulationNumericalError,
)
from anesthesia_sim.core.matrix_exponential import SquaringCount
from anesthesia_sim.core.numerical_envelope import CompartmentVolume
from anesthesia_sim.core.rounding import (
    AGENT_ACCOUNTING_ABSOLUTE_TOLERANCE_L,
    AGENT_ACCOUNTING_RELATIVE_TOLERANCE,
    MACHINE_EPSILON,
    SquaringAllowance,
)
from anesthesia_sim.core.simulation_step import SIMULATION_STEP_S
from anesthesia_sim.core.supported_ranges import MAXIMUM_STEP_COUNT
from anesthesia_sim.core.uptake_system import AgentUptakeSystem

# These are the three constants that set how far a run's numbers may drift
# before `require_valid_agent_accounting()` halts the run. They are restated
# here rather than imported. Every test below uses these restated values and
# never the imported names. A boundary case measured against the constant it
# tests would move with that constant wherever it moved, so it could never
# catch a change to it. That was the whole defect in `PL-B7ZV`. Moving one of
# the constants in `core/` therefore fails
# `test_the_accounting_tolerances_are_the_documented_halt_thresholds`,
# which is the only place that compares the two sets of values.
# `tests/reference/test_coupled_dynamics.py` uses the same idiom twice: for
# the model's supported input ranges and for the interface's displayed
# resolution.
#
# `docs/VERIFICATION.md` § "Mass-balance identity" lists all three as the run-time
# halt thresholds, and keeps them apart from the mass-balance tolerance, which
# bounds the relative residual alone. The third is a minimum scale: the relative
# error divides by the starting plus delivered amount, or by 1e-15 L if that is
# larger, so it stays finite before any agent has been delivered.
DOCUMENTED_ABSOLUTE_TOLERANCE_L = 1e-12
DOCUMENTED_RELATIVE_TOLERANCE = 1e-9
DOCUMENTED_MINIMUM_RELATIVE_SCALE_L = 1e-15

# These set how far on either side of a threshold the boundary cases probe.
# 10% is far enough out that the floating-point error in building the residual
# cannot carry a case across the threshold from either side. That error is at
# most 4.1e-8 relative, measured across the four cases. 10% is also close
# enough in that a tolerance loosened by the orders of magnitude that
# `PL-B7ZV` measured cannot still fall between the two probes.
INSIDE_THE_THRESHOLD = 0.9
OUTSIDE_THE_THRESHOLD = 1.1

# These are the delivered amounts that each pair of boundary cases is measured
# against. Each amount puts the other branch of the pass condition out of
# reach. Each case therefore probes one threshold, rather than the disjunction
# of two (a pass on either branch). Each case asserts that the other branch is
# out of reach rather than assuming it.
#
# With 1 L delivered, a residual at the relative threshold is near 1e-9 L.
# That is three orders of magnitude above the absolute tolerance, so only the
# relative branch can pass it. 1 µL is about what an accounting period a few
# steps old has delivered. With 1 µL delivered, a residual at the absolute
# threshold is near 1e-6 relative. That is three orders above the relative
# tolerance, so only the absolute branch can pass it. Any delivered amount
# less than 9e-4 L would serve for the second pair. 1 µL keeps the arithmetic
# easy to read.
RELATIVE_BRANCH_DELIVERED_L = 1.0
ABSOLUTE_BRANCH_DELIVERED_L = 1e-6


# This pattern matches the end of a shared guard's error message. The message
# names the refused value and the reason it was refused (`PL-T137`). The
# guard's own tests pin each reason. The tests here pin the field's name.
REFUSAL_REASON = r", and [^ ]+ is (?:not finite|not greater than zero|negative)$"


def _period_short_by(
    delivered_agent_l: float, residual_l: float
) -> tuple[AgentSimulationValidator, AgentSimulationValidationResult]:
    """Return a completed accounting period whose store is short by `residual_l`.

    The validator is returned with its result so that a case can pass the same
    store, `check.currently_stored_agent_l`, back through
    `require_valid_agent_accounting()`. That guard is what actually halts a
    run, so it is what these cases test. The guard recomputes the check from
    the validator it is called on. Reading the store back from the result keeps
    the two calls measuring the same accounting period.

    The residual is built by subtraction, so the value the check sees matches
    the requested value only to within rounding. This function asserts that
    match rather than assuming it. If a constructed residual landed on the
    wrong side of a threshold, its case would pass or fail for a reason that
    has nothing to do with the guard, and would still look correct. Measured
    across the four boundary cases, the constructed residual is within 4.1e-8
    relative of the requested value. The probes sit 10% on either side of a
    threshold.
    """

    validator = AgentSimulationValidator()
    validator.record_external_agent_transfer(
        delivered_agent_l=delivered_agent_l, exhausted_agent_l=0.0
    )
    check = validator.check_agent_accounting(
        currently_stored_agent_l=AgentAmount(delivered_agent_l - residual_l)
    )

    assert check.absolute_error_l == pytest.approx(residual_l, rel=1e-6, abs=0)

    return validator, check


def test_the_check_reports_its_error_and_limit_as_shares_of_the_agent_handled() -> None:
    validator = AgentSimulationValidator()
    validator.record_external_agent_transfer(delivered_agent_l=1.0, exhausted_agent_l=0.0)

    check = validator.check_agent_accounting(AgentAmount(0.5))

    assert type(check.relative_error) is ShareOfAgentHandled
    assert type(check.relative_limit) is ShareOfAgentHandled
    assert type(validator.relative_limit) is ShareOfAgentHandled
    assert check.relative_error == 0.5
    assert check.relative_limit == AGENT_ACCOUNTING_RELATIVE_TOLERANCE


@pytest.mark.parametrize("field", ["relative_error", "relative_limit"])
def test_the_result_refuses_a_share_that_was_not_checked(field: str) -> None:
    """A bare number in either field is refused with the whole message."""

    check = AgentSimulationValidator().check_agent_accounting(AgentAmount(0.0))
    expected = (
        f"{field} of 0.1 was not built as ShareOfAgentHandled, it is float: build it as "
        "ShareOfAgentHandled(...) where it is computed, which checks it once "
        "(core/agent_simulation_validation.py)"
    )

    with pytest.raises(TypeError, match=f"^{re.escape(expected)}$"):
        replace(check, **{field: 0.1})


def test_the_result_refuses_another_quantity_as_a_share() -> None:
    check = AgentSimulationValidator().check_agent_accounting(AgentAmount(0.0))

    with pytest.raises(TypeError, match="^relative_error of 0.1 was built as AgentAmount"):
        replace(check, relative_error=AgentAmount(0.1))


@pytest.mark.parametrize("share", [0.0, 5e-324, 0.5, 1.7976931348623157e308])
def test_a_share_admits_every_nonnegative_finite_value(share: float) -> None:
    assert ShareOfAgentHandled(share) == share


@pytest.mark.parametrize("share", [-5e-324, -1.0, nan, inf])
def test_a_share_refuses_a_value_that_is_negative_or_not_finite(share: float) -> None:
    with pytest.raises(SimulationConfigurationError, match="^share_of_agent_handled must be"):
        ShareOfAgentHandled(share)


def test_exact_accounting_passes_validation() -> None:
    validator = AgentSimulationValidator()
    validator.record_external_agent_transfer(delivered_agent_l=1.0, exhausted_agent_l=0.25)

    check = validator.check_agent_accounting(currently_stored_agent_l=AgentAmount(0.75))

    assert check.unaccounted_agent_l == pytest.approx(0.0)
    assert check.absolute_error_l == pytest.approx(0.0)
    assert check.passes_validation is True


def test_missing_agent_fails_validation() -> None:
    validator = AgentSimulationValidator()
    validator.record_external_agent_transfer(delivered_agent_l=1.0, exhausted_agent_l=0.25)

    check = validator.check_agent_accounting(currently_stored_agent_l=AgentAmount(0.70))

    assert check.unaccounted_agent_l == pytest.approx(0.05)
    assert check.absolute_error_l == pytest.approx(0.05)
    assert check.passes_validation is False


def test_unexpected_extra_agent_fails_validation() -> None:
    validator = AgentSimulationValidator()
    validator.record_external_agent_transfer(delivered_agent_l=1.0, exhausted_agent_l=0.25)

    check = validator.check_agent_accounting(currently_stored_agent_l=AgentAmount(0.80))

    assert check.unaccounted_agent_l == pytest.approx(-0.05)
    assert check.absolute_error_l == pytest.approx(0.05)
    assert check.passes_validation is False


def test_initial_agent_is_included_in_accounting() -> None:
    validator = AgentSimulationValidator(initial_agent_l=AgentAmount(0.5))

    check = validator.check_agent_accounting(currently_stored_agent_l=AgentAmount(0.5))

    assert check.unaccounted_agent_l == pytest.approx(0.0)
    assert check.passes_validation is True


def test_require_valid_raises_specific_project_exception() -> None:
    validator = AgentSimulationValidator()
    validator.record_external_agent_transfer(delivered_agent_l=1.0, exhausted_agent_l=0.25)

    with pytest.raises(AgentSimulationValidationError, match="Agent accounting validation failed"):
        validator.require_valid_agent_accounting(currently_stored_agent_l=AgentAmount(0.70))


def test_require_valid_agent_accounting_reads_the_validators_own_state() -> None:
    """The verdict and the halt message describe the validator the guard is called on.

    The guard used to take a completed `AgentSimulationValidationResult` and
    read only that result, never `self`. So one validator could silently judge
    another validator's accounting period. The halt message would then have
    named that other period's totals, and that message is the only explanation
    a user gets of why a run stopped (`PL-X204`). The guard now takes the
    store instead. That makes the mismatch impossible to express, not merely
    absent from the current callers, because there is no result to pass in.

    The test shows this with two accounting periods and one store. Both
    validators are checked against the same store of 0.75 L. That store
    balances the first period exactly and leaves the second period a liter
    short. So the store alone decides nothing, and each validator's own state
    decides everything.
    """

    balanced = AgentSimulationValidator()
    balanced.record_external_agent_transfer(delivered_agent_l=1.0, exhausted_agent_l=0.25)

    short = AgentSimulationValidator()
    short.record_external_agent_transfer(delivered_agent_l=2.0, exhausted_agent_l=0.25)

    passing = balanced.require_valid_agent_accounting(currently_stored_agent_l=AgentAmount(0.75))

    assert passing.passes_validation is True
    assert passing.delivered_agent_l == 1.0
    assert passing.currently_stored_agent_l == 0.75

    with pytest.raises(AgentSimulationValidationError) as raised:
        short.require_valid_agent_accounting(currently_stored_agent_l=AgentAmount(0.75))

    assert "delivered=2.000000e+00 L" in str(raised.value)
    assert "rolled back. The rejected step's totals: unaccounted=1.000000e+00 L, " in str(
        raised.value
    )


def test_the_rejected_check_travels_with_the_error_and_nothing_else_does() -> None:
    """The error carries the rejected step's own check, which the panel shows (`PL-HF4B`).

    The check is held as `object` on the error, because `core/exceptions.py`
    imports nothing from the core. `rejected_check` gives it back its type, and
    refuses anything that is not a check rather than passing it on. The
    expected totals are the ones this test recorded: 2.0 L delivered, 0.25 L
    exhausted and 0.75 L stored leave 1.0 L unaccounted.
    """

    short = AgentSimulationValidator()
    short.record_external_agent_transfer(delivered_agent_l=2.0, exhausted_agent_l=0.25)

    with pytest.raises(AgentSimulationValidationError) as raised:
        short.require_valid_agent_accounting(currently_stored_agent_l=AgentAmount(0.75))

    check = rejected_check(raised.value)

    assert check is not None
    assert check.passes_validation is False
    assert (check.delivered_agent_l, check.exhausted_agent_l) == (2.0, 0.25)
    assert check.currently_stored_agent_l == 0.75
    assert check.unaccounted_agent_l == 1.0
    assert rejected_check(AgentSimulationValidationError("no check")) is None

    with pytest.raises(
        TypeError,
        match=(
            r"^an AgentSimulationValidationError carries str, but its check must be an "
            r"AgentSimulationValidationResult or None$"
        ),
    ):
        rejected_check(AgentSimulationValidationError("wrong", check="not a check"))


def test_accounting_exception_inherits_project_hierarchy() -> None:
    error = AgentSimulationValidationError("test failure")

    assert isinstance(error, SimulationNumericalError)
    assert isinstance(error, SimulationExecutionError)
    assert isinstance(error, AnesthesiaSimulationError)


def test_reset_clears_recorded_external_agent() -> None:
    validator = AgentSimulationValidator()
    validator.record_external_agent_transfer(delivered_agent_l=1.0, exhausted_agent_l=0.25)

    validator.reset(initial_agent_l=AgentAmount(0.2))

    assert validator.initial_agent_l == 0.2
    assert validator.delivered_agent_l == 0.0
    assert validator.exhausted_agent_l == 0.0


@pytest.mark.parametrize("total", ["initial_agent_l", "delivered_agent_l", "exhausted_agent_l"])
@pytest.mark.parametrize(
    ("value", "message"),
    [
        pytest.param(-0.1, " of -0.1 was not built as AgentAmount, it is float", id="negative"),
        pytest.param(nan, " of nan was not built as AgentAmount, it is float", id="nan"),
        pytest.param(inf, " of inf was not built as AgentAmount, it is float", id="infinite"),
        pytest.param(0.5, " of 0.5 was not built as AgentAmount, it is float", id="bare"),
        pytest.param(AgentChange(0.5), " of 0.5 was built as AgentChange", id="change"),
        pytest.param("1", " of '1' was not built as AgentAmount, it is str", id="str"),
        pytest.param(True, " of True was not built as AgentAmount, it is bool", id="bool"),
    ],
)
def test_a_direct_write_is_held_to_the_constructors_checks(
    total: str, value: object, message: str
) -> None:
    """An assignment after construction is refused unless the value was built as an amount.

    Until `PL-19Y0`, only `__post_init__` checked the three totals. A negative
    or infinite total assigned to a validator after construction was stored,
    and every later check of the identity used it. Since `PL-LHCL` step (e),
    a total is stored only as an `AgentAmount`, which refuses a negative or
    non-finite amount where it is built (`tests/unit/test_agent_amount.py`).
    So any other value is refused here, a valid bare amount and a change
    among them. When a value is refused, nothing is written.
    """

    validator = AgentSimulationValidator(
        initial_agent_l=AgentAmount(0.31),
        delivered_agent_l=AgentAmount(0.79),
        exhausted_agent_l=AgentAmount(0.17),
    )
    held = astuple(validator)

    with pytest.raises(TypeError, match=f"^{total}{message}"):
        setattr(validator, total, value)

    assert astuple(validator) == held


def test_a_total_that_overflows_is_refused_where_it_is_written() -> None:
    """A running total above the largest float is refused when written, not stored as infinity.

    `record_external_agent_transfer` checks each transfer that it receives.
    Until `PL-19Y0`, nothing checked the sum that it stored, so two transfers
    of 1.7e308 L made an infinity. No run delivers anywhere near that amount.
    The write now applies the same check to the total that the constructor
    applies, and a refused write leaves the total as it was.
    """

    validator = AgentSimulationValidator()
    validator.record_external_agent_transfer(delivered_agent_l=1.7e308, exhausted_agent_l=0.0)

    with pytest.raises(
        SimulationConfigurationError,
        match="^delivered_agent_l must be nonnegative and finite" + REFUSAL_REASON,
    ):
        validator.record_external_agent_transfer(delivered_agent_l=1.7e308, exhausted_agent_l=0.0)

    assert validator.delivered_agent_l == 1.7e308


def test_a_copy_of_the_validator_is_held_to_the_same_checks() -> None:
    """`replace`, a copy and a pickle each write through `__setattr__`, so they refuse what it does.

    `dataclasses.replace` builds a new validator through the writes that its
    constructor makes. A copy and a pickle restore the totals one at a time
    through `__setattr__`. So a total planted by bypassing the guard is refused
    when a copy or a pickle is made (`PL-19Y0`). The planted total is a bare
    `float`, so the refusal is that it was not built as an `AgentAmount`.
    """

    validator = AgentSimulationValidator(
        initial_agent_l=AgentAmount(0.31),
        delivered_agent_l=AgentAmount(0.79),
        exhausted_agent_l=AgentAmount(0.17),
    )
    refused = "^exhausted_agent_l of -0.17 was not built as AgentAmount, it is float"

    with pytest.raises(TypeError, match=refused):
        replace(validator, exhausted_agent_l=-0.17)  # type: ignore[arg-type]

    smuggled = copy.copy(validator)
    object.__setattr__(smuggled, "exhausted_agent_l", -0.17)

    with pytest.raises(TypeError, match=refused):
        copy.copy(smuggled)

    with pytest.raises(TypeError, match=refused):
        pickle.loads(pickle.dumps(smuggled))


def test_the_check_refuses_a_stored_amount_not_built_as_its_type() -> None:
    """A stored amount passed as a bare number is refused, by the name of the parameter.

    A caller that `mypy` does not check can pass the compartments' summed
    amount as a plain `float`, which carries no check that it is nonnegative
    and finite. The whole message is compared, so a refusal under another
    name fails.
    """

    validator = AgentSimulationValidator(initial_agent_l=AgentAmount(0.31))
    message = (
        "currently_stored_agent_l of 0.31 was not built as AgentAmount, it is float: "
        "build it as AgentAmount(...) where it is computed, which checks it once "
        "(core/agent_amount.py)"
    )

    with pytest.raises(TypeError) as refused:
        validator.check_agent_accounting(0.31)  # type: ignore[arg-type]

    assert str(refused.value) == message


# At desflurane's 18% vaporizer maximum and 10 L/min of fresh gas, one 1 s step
# delivers 0.18 * 10 L/min * (1 s / 60 s/min) = 0.03 L. No supported setting
# transfers more in a step. The value is computed here rather than read from the
# model.
WORST_CASE_TRANSFER_PER_STEP_L = 0.18 * 10.0 * SIMULATION_STEP_S / 60.0

# A run is supported for this many steps, 24 h of 1 s steps, so the totals reach
# at most 2592 L. The case runs the whole day, so it ends at that largest total.
STEPS_IN_THE_LONGEST_RUN = MAXIMUM_STEP_COUNT

# A numerical limit on the plain sum, used only to show that the case can tell
# plain addition from compensated summation. Plain addition of these transfers
# drifted 7.7e-13 relative to the exact sum over the whole day, measured
# 2026-11-22, which is about 3,500 times `COMPENSATED_SUM_BOUND`. A thousand times
# leaves room for a platform that rounds a little more kindly.
PLAIN_SUM_DRIFT_FLOOR_IN_BOUNDS = 1_000

# Kahan summation's error bound is 2u + O(n u^2) relative to the sum of the
# addends, where u = 2**-53 (Higham, *Accuracy and Stability of Numerical
# Algorithms*, 2nd ed., SIAM, 2002, equation 4.8). Over the 86 400 steps of a
# day, the O(n u^2) term is about 1e-27, so 2u is the bound at every supported
# run length. That bound is about 450,000 times smaller than a tenth of
# `DOCUMENTED_RELATIVE_TOLERANCE`.
COMPENSATED_SUM_BOUND = 2 * 2.0**-53


def _relative_drift(total_l: float, exact_l: Fraction) -> float:
    return float(abs(Fraction(total_l) - exact_l) / exact_l)


def test_the_running_agent_totals_stay_within_a_tenth_of_the_accounting_tolerance() -> None:
    """Each running total stays within Kahan summation's bound of the exact sum.

    Until `PL-XST1`, each step's transfer was added to its total with a plain
    `+=`. Each addition could then round by up to half a unit in the last
    place, always in the same direction for a nearly constant transfer. Over a
    24 h run at the 1 ms step that the model then allowed, that drift brought
    the residual of a correct run within a few percent of the relative
    tolerance at which the run is halted (`docs/VERIFICATION.md` §
    "Mass-balance identity"). The residual is the gap between the two sides of
    the accounting identity. The case runs a whole supported day at the
    largest transfer, so it reaches the largest totals a run can hold. The
    expected sums are computed exactly, with `Fraction`, rather than by the
    code under test. The test also computes the plain sum of the same
    transfers, which drifts from the exact sum by thousands of times the
    bound. This shows that the test would fail if the code returned to plain
    addition.
    """

    validator = AgentSimulationValidator()
    exhausted_per_step_l = WORST_CASE_TRANSFER_PER_STEP_L * 0.97
    plain_delivered_l = 0.0

    for _ in range(STEPS_IN_THE_LONGEST_RUN):
        validator.record_external_agent_transfer(
            delivered_agent_l=WORST_CASE_TRANSFER_PER_STEP_L, exhausted_agent_l=exhausted_per_step_l
        )
        plain_delivered_l += WORST_CASE_TRANSFER_PER_STEP_L

    exact_delivered_l = Fraction(WORST_CASE_TRANSFER_PER_STEP_L) * STEPS_IN_THE_LONGEST_RUN
    exact_exhausted_l = Fraction(exhausted_per_step_l) * STEPS_IN_THE_LONGEST_RUN

    assert _relative_drift(validator.delivered_agent_l, exact_delivered_l) <= (
        COMPENSATED_SUM_BOUND
    )
    assert _relative_drift(validator.exhausted_agent_l, exact_exhausted_l) <= (
        COMPENSATED_SUM_BOUND
    )
    assert _relative_drift(plain_delivered_l, exact_delivered_l) > (
        PLAIN_SUM_DRIFT_FLOOR_IN_BOUNDS * COMPENSATED_SUM_BOUND
    )
    assert COMPENSATED_SUM_BOUND < DOCUMENTED_RELATIVE_TOLERANCE / 10


def test_a_transfer_whose_second_total_is_refused_writes_neither_total() -> None:
    """A refused transfer leaves both totals and both compensations as they were.

    Until `PL-XST1`, the delivered total was written before the exhausted total
    was checked. So a transfer whose exhausted total overflowed had already
    added to the delivered total when it was refused.
    """

    validator = AgentSimulationValidator()
    validator.record_external_agent_transfer(delivered_agent_l=0.79, exhausted_agent_l=1.7e308)
    held = astuple(validator)

    with pytest.raises(
        SimulationConfigurationError,
        match="^exhausted_agent_l must be nonnegative and finite" + REFUSAL_REASON,
    ):
        validator.record_external_agent_transfer(delivered_agent_l=0.11, exhausted_agent_l=1.7e308)

    assert astuple(validator) == held


def test_a_refused_transfer_names_its_own_field() -> None:
    """A negative transfer is refused with an error that names the transfer that was negative.

    `record_external_agent_transfer` checks each transfer and then each running
    total. Both checks report errors under the same two field names. On a fresh
    validator, a negative transfer makes a negative total, so the total's check
    would raise the same message if the transfer's check were missing. Here each
    total already holds 2.0 L, so a transfer of -1.0 L would leave a total of
    1.0 L that passes its own check. Only the transfer's check can refuse it.
    Without that check, the transfer is accepted and silently lowers the total
    in the mass balance. Until `PL-B3YV`, no test checked which field name each
    transfer check reports. A refused delivered transfer could therefore have
    been reported under the exhausted transfer's name.
    """

    validator = AgentSimulationValidator()
    validator.record_external_agent_transfer(delivered_agent_l=2.0, exhausted_agent_l=2.0)
    held = astuple(validator)

    with pytest.raises(
        SimulationConfigurationError,
        match="^delivered_agent_l must be nonnegative and finite" + REFUSAL_REASON,
    ):
        validator.record_external_agent_transfer(delivered_agent_l=-1.0, exhausted_agent_l=0.0)

    with pytest.raises(
        SimulationConfigurationError,
        match="^exhausted_agent_l must be nonnegative and finite" + REFUSAL_REASON,
    ):
        validator.record_external_agent_transfer(delivered_agent_l=0.0, exhausted_agent_l=-1.0)

    assert astuple(validator) == held


@pytest.mark.parametrize("term", ["delivered_compensation_l", "exhausted_compensation_l"])
@pytest.mark.parametrize(("value", "written"), [(nan, "nan"), (inf, "inf"), (-inf, "-inf")])
def test_a_compensation_term_must_be_finite(term: str, value: float, written: str) -> None:
    """A compensation term that is not finite is refused, and nothing is written.

    A term may be negative, because rounding can leave a total too small as
    well as too large. A term that is not finite would make the next total
    that it corrects not finite either. The term is stored only as an
    `AgentChange`, which refuses it where it is built. A bare `float` is
    refused by the write whatever its value, a negative one included.
    """

    validator = AgentSimulationValidator()
    setattr(validator, term, AgentChange(-1e-17))
    held = astuple(validator)

    with pytest.raises(SimulationConfigurationError, match=f"^{term} must be finite, and "):
        setattr(validator, term, AgentChange(value, name=term))

    with pytest.raises(
        TypeError, match=f"^{term} of {written} was not built as AgentChange, it is float"
    ):
        setattr(validator, term, value)

    with pytest.raises(
        TypeError, match=f"^{term} of -1e-17 was not built as AgentChange, it is float"
    ):
        setattr(validator, term, -1e-17)

    assert astuple(validator) == held


def test_terms_not_built_as_a_totals_compensation_are_refused_by_name() -> None:
    """The refusal names the type it was given and what the right type checks."""

    with pytest.raises(TypeError) as refusal:
        require_totals_compensation((1e-17, 2e-17))  # type: ignore[arg-type]

    assert str(refusal.value) == (
        "compensation has type tuple, not TotalsCompensation: the compensation terms of "
        "the running totals and the squaring allowance are built as a TotalsCompensation, "
        "which checks that each term is a finite number of liters and that the allowance "
        "is one a supported run can reach"
    )


def test_reset_clears_the_compensation_terms() -> None:
    """A new accounting period starts with no rounding carried over from the last one."""

    validator = AgentSimulationValidator()
    validator.record_external_agent_transfer(delivered_agent_l=2500.0, exhausted_agent_l=2500.0)
    validator.record_external_agent_transfer(
        delivered_agent_l=WORST_CASE_TRANSFER_PER_STEP_L,
        exhausted_agent_l=WORST_CASE_TRANSFER_PER_STEP_L,
    )

    assert validator.delivered_compensation_l != 0.0

    validator.reset(initial_agent_l=AgentAmount(0.2))

    assert validator.delivered_compensation_l == 0.0
    assert validator.exhausted_compensation_l == 0.0


@pytest.mark.parametrize(
    ("initial_agent_l", "written"), [(-0.1, "-0.1"), (nan, "nan"), (inf, "inf"), (0.2, "0.2")]
)
def test_a_refused_reset_changes_nothing(initial_agent_l: float, written: str) -> None:
    """`reset` writes the new initial total first, so a refused reset clears neither other total.

    Since `PL-19Y0`, the write itself makes the check, and `reset` makes no
    check of its own. Suppose a reset cleared the two transfer totals and then
    refused the initial total. It would leave a validator that describes no
    accounting period. The anchor is an `AgentAmount`, so a bare `float` is
    refused whatever its value.
    """

    validator = AgentSimulationValidator(
        initial_agent_l=AgentAmount(0.31),
        delivered_agent_l=AgentAmount(0.79),
        exhausted_agent_l=AgentAmount(0.17),
    )
    held = astuple(validator)

    with pytest.raises(
        TypeError, match=f"^initial_agent_l of {written} was not built as AgentAmount, it is float"
    ):
        validator.reset(initial_agent_l)  # type: ignore[arg-type]

    assert astuple(validator) == held


def test_the_accounting_tolerances_are_the_documented_halt_thresholds() -> None:
    """The guard's three sensitivity constants are the ones the model documents.

    `require_valid_agent_accounting()` stops a run whose numbers can no longer
    be trusted. These three constants decide how far the numbers must drift
    before it stops the run. Until this test existed, nothing in `tests/`,
    `tools/` or `docs/` named any of them. A measurement on 2026-09-03 found
    that each could be loosened, one at a time, with the whole suite still
    passing: the relative tolerance to 1e-3, the absolute tolerance to 1e-3 L
    and the scale floor to 1e3 L (`PL-B7ZV`). At 1e-3 relative, an eight-hour
    case at the envelope corner delivers 384 L and would carry 0.38 L
    unaccounted for, with the guard silent. That is roughly a fifth of the
    agent stored in the circuit and the alveoli.

    So this test pins the values rather than describing them. The boundary
    cases below prove that the guard changes its verdict at whatever values
    these constants are set to. This test proves that the values are still the
    ones the specification gives.
    """

    assert (
        AGENT_ACCOUNTING_ABSOLUTE_TOLERANCE_L,
        AGENT_ACCOUNTING_RELATIVE_TOLERANCE,
        MINIMUM_RELATIVE_SCALE_L,
    ) == (
        DOCUMENTED_ABSOLUTE_TOLERANCE_L,
        DOCUMENTED_RELATIVE_TOLERANCE,
        DOCUMENTED_MINIMUM_RELATIVE_SCALE_L,
    ), (
        "the conservation guard's sensitivity has changed; a deliberate change "
        'revises docs/VERIFICATION.md § "Mass-balance identity" — which states both '
        "run-time halt thresholds and the scale floor that keeps the relative error "
        "finite — and updates these restated values with it"
    )


def test_a_residual_inside_the_relative_tolerance_passes_on_the_relative_branch() -> None:
    """A residual of 9e-10 of 1 L delivered passes, and only the relative branch can pass it.

    At 9e-10 L the residual is 900 times the absolute tolerance, so this case
    tests the relative threshold on its own. The relative branch is the one
    that decides any real case. A case that delivers liters of agent reaches an
    absolute residual of 1e-12 L within its first minute.
    """

    residual_l = INSIDE_THE_THRESHOLD * DOCUMENTED_RELATIVE_TOLERANCE * RELATIVE_BRANCH_DELIVERED_L

    validator, check = _period_short_by(RELATIVE_BRANCH_DELIVERED_L, residual_l)

    assert check.absolute_error_l > DOCUMENTED_ABSOLUTE_TOLERANCE_L
    assert check.relative_error < DOCUMENTED_RELATIVE_TOLERANCE
    assert check.passes_validation is True
    validator.require_valid_agent_accounting(check.currently_stored_agent_l)  # Does not raise.


def test_a_residual_outside_the_relative_tolerance_halts_the_run() -> None:
    """A residual of 1.1e-9 of 1 L delivered fails, because neither branch can pass it."""

    residual_l = OUTSIDE_THE_THRESHOLD * DOCUMENTED_RELATIVE_TOLERANCE * RELATIVE_BRANCH_DELIVERED_L

    validator, check = _period_short_by(RELATIVE_BRANCH_DELIVERED_L, residual_l)

    assert check.absolute_error_l > DOCUMENTED_ABSOLUTE_TOLERANCE_L
    assert check.relative_error > DOCUMENTED_RELATIVE_TOLERANCE
    assert check.passes_validation is False
    with pytest.raises(AgentSimulationValidationError, match="Agent accounting validation failed"):
        validator.require_valid_agent_accounting(check.currently_stored_agent_l)


def test_a_residual_inside_the_absolute_tolerance_passes_on_the_absolute_branch() -> None:
    """A residual of 9e-13 L passes against 1 µL delivered, with the relative branch out of reach.

    The relative error here is 9e-7, nine hundred times the relative
    tolerance. So this residual passes only because `check_agent_accounting()`
    passes a residual that meets either branch. A rounding error at the scale
    of a few steps' delivery is not a conservation failure, and the absolute
    branch is what lets it pass.
    """

    residual_l = INSIDE_THE_THRESHOLD * DOCUMENTED_ABSOLUTE_TOLERANCE_L

    validator, check = _period_short_by(ABSOLUTE_BRANCH_DELIVERED_L, residual_l)

    assert check.relative_error > DOCUMENTED_RELATIVE_TOLERANCE
    assert check.absolute_error_l < DOCUMENTED_ABSOLUTE_TOLERANCE_L
    assert check.passes_validation is True
    validator.require_valid_agent_accounting(check.currently_stored_agent_l)  # Does not raise.


def test_a_residual_outside_the_absolute_tolerance_halts_the_run() -> None:
    """A residual of 1.1e-12 L fails against 1 µL delivered, because neither branch can pass it."""

    residual_l = OUTSIDE_THE_THRESHOLD * DOCUMENTED_ABSOLUTE_TOLERANCE_L

    validator, check = _period_short_by(ABSOLUTE_BRANCH_DELIVERED_L, residual_l)

    assert check.relative_error > DOCUMENTED_RELATIVE_TOLERANCE
    assert check.absolute_error_l > DOCUMENTED_ABSOLUTE_TOLERANCE_L
    assert check.passes_validation is False
    with pytest.raises(AgentSimulationValidationError, match="Agent accounting validation failed"):
        validator.require_valid_agent_accounting(check.currently_stored_agent_l)


def test_the_absolute_tolerance_admits_a_residual_exactly_at_the_threshold() -> None:
    """A residual of exactly 1e-12 L passes, because the specification is inclusive.

    `docs/VERIFICATION.md` § "Mass-balance test" writes the condition as
    |epsilon_M| <= epsilon_absolute,max, so a residual exactly equal to the
    tolerance passes. Tightening the comparison to `<` would change the
    documented condition rather than a value. The cases above sit 10% on either
    side of the threshold, so they cannot detect that change. This is the only
    case that can.

    The residual is built exactly rather than approximately, which is what
    makes an equality boundary testable at all. With a picolitre delivered,
    nothing exhausted and nothing stored, the residual is the delivered amount
    itself. No nearly equal quantities are subtracted, so nothing is rounded,
    and the residual is the same double as the tolerance. The relative branch
    is far out of reach, at a relative error of 1.
    """

    validator = AgentSimulationValidator()
    validator.record_external_agent_transfer(
        delivered_agent_l=DOCUMENTED_ABSOLUTE_TOLERANCE_L, exhausted_agent_l=0.0
    )

    check = validator.check_agent_accounting(currently_stored_agent_l=AgentAmount(0.0))

    assert check.absolute_error_l == DOCUMENTED_ABSOLUTE_TOLERANCE_L
    assert check.relative_error > DOCUMENTED_RELATIVE_TOLERANCE
    assert check.passes_validation is True
    validator.require_valid_agent_accounting(check.currently_stored_agent_l)  # Does not raise.


def test_the_relative_tolerance_admits_a_residual_exactly_at_the_threshold() -> None:
    """A relative residual of exactly 1e-9 passes, because this condition is inclusive too.

    This residual is also built exactly, by a different route. A liter
    delivered and a liter exhausted cancel to zero, so the residual is the
    nanolitre left in the store, and nothing is rounded. Dividing that residual
    by an accounting scale of exactly 1 L gives the same double as the
    tolerance. The obvious construction would store a liter less a nanolitre.
    That would round the residual by about 5e-17, and the case would land on
    whichever side of the threshold the rounding happened to put it.

    The residual is negative here. The store holds agent that the identity
    says should not be there. Both branches use `absolute_error_l`, so the
    guard treats a surplus and a shortfall alike. The tests above approach each
    threshold from the other side.
    """

    residual_l = DOCUMENTED_RELATIVE_TOLERANCE * RELATIVE_BRANCH_DELIVERED_L

    validator = AgentSimulationValidator()
    validator.record_external_agent_transfer(
        delivered_agent_l=RELATIVE_BRANCH_DELIVERED_L, exhausted_agent_l=RELATIVE_BRANCH_DELIVERED_L
    )

    check = validator.check_agent_accounting(currently_stored_agent_l=AgentAmount(residual_l))

    assert check.unaccounted_agent_l == -residual_l
    assert check.relative_error == DOCUMENTED_RELATIVE_TOLERANCE
    assert check.absolute_error_l > DOCUMENTED_ABSOLUTE_TOLERANCE_L
    assert check.passes_validation is True
    validator.require_valid_agent_accounting(check.currently_stored_agent_l)  # Does not raise.


# What one step of 22 squarings adds to the relative limit, worked out here from
# the bound on one propagator's rounding, 10 times 2**s times 2**-52, less the
# same bound with no squaring (`PL-TLKY`). 22 is the most squarings any step in
# the numerical envelope needs. It is 9.3e-9.
STIFFEST_STEP_WIDENING = 10.0 * (2.0**22 - 1.0) * 2.0**-52


def test_the_relative_limit_widens_by_what_each_steps_squarings_add() -> None:
    """A step with no squaring leaves the limit at 1e-9, and each squared step adds its share.

    This is `PL-D88N`'s option C, as the project owner chose it on 2026-11-22
    (`PL-TLKY`). Three steps of 22 squarings widen the limit by three times
    one step's widening, and `reset` starts a new period at 1e-9 again.
    """

    validator = AgentSimulationValidator(initial_agent_l=AgentAmount(1.0))

    validator.record_step_squarings(SquaringCount(0))

    assert validator.relative_limit == DOCUMENTED_RELATIVE_TOLERANCE

    for _ in range(3):
        validator.record_step_squarings(SquaringCount(22))

    # A numerical limit from the rounding of the sum: the validator makes four
    # additions, and each rounds by at most half of MACHINE_EPSILON of the sum.
    # abs=0 because pytest.approx otherwise also allows 1e-12, whatever rel says.
    assert validator.relative_limit == pytest.approx(
        DOCUMENTED_RELATIVE_TOLERANCE + 3 * STIFFEST_STEP_WIDENING, rel=4 * MACHINE_EPSILON, abs=0
    )
    assert (
        validator.check_agent_accounting(AgentAmount(1.0)).relative_limit
        == validator.relative_limit
    )

    validator.reset(initial_agent_l=AgentAmount(1.0))

    assert validator.squaring_allowance == 0.0
    assert validator.relative_limit == DOCUMENTED_RELATIVE_TOLERANCE


def test_a_residual_just_inside_the_widened_limit_passes_and_just_outside_it_halts() -> None:
    """After a step of 22 squarings, 10% inside the widened limit passes and 10% outside halts.

    The widened limit is 1e-9 + 9.3e-9 of the agent handled. Both residuals are
    above the fixed share of 1e-9, so the first passes only because the limit
    widened. With 1 L handled the absolute branch is out of reach.
    """

    widened = DOCUMENTED_RELATIVE_TOLERANCE + STIFFEST_STEP_WIDENING

    for probe, passes in ((INSIDE_THE_THRESHOLD, True), (OUTSIDE_THE_THRESHOLD, False)):
        residual_l = probe * widened * RELATIVE_BRANCH_DELIVERED_L
        validator, _ = _period_short_by(RELATIVE_BRANCH_DELIVERED_L, residual_l)
        validator.record_step_squarings(SquaringCount(22))
        check = validator.check_agent_accounting(
            AgentAmount(RELATIVE_BRANCH_DELIVERED_L - residual_l)
        )

        assert check.relative_error > DOCUMENTED_RELATIVE_TOLERANCE
        assert check.absolute_error_l > DOCUMENTED_ABSOLUTE_TOLERANCE_L
        assert check.passes_validation is passes

        if passes:
            validator.require_valid_agent_accounting(check.currently_stored_agent_l)
        else:
            with pytest.raises(
                AgentSimulationValidationError, match=r"against a relative limit of 1\.031\d+e-08"
            ):
                validator.require_valid_agent_accounting(check.currently_stored_agent_l)


@pytest.mark.parametrize(
    ("squarings", "error", "message"),
    [
        (True, TypeError, "squarings of True was not built as SquaringCount, it is bool"),
        (3, TypeError, "squarings of 3 was not built as SquaringCount, it is int"),
        (
            SquaringCount(23),
            SimulationConfigurationError,
            "a step's squarings must be at most 22, the most that the one-second step "
            "needs inside the numerical envelope, and 23 is not",
        ),
    ],
    ids=["bool", "bare-int", "above-the-envelope"],
)
def test_a_count_of_squarings_the_propagator_cannot_take_is_refused_and_changes_nothing(
    squarings: object, error: type[Exception], message: str
) -> None:
    """A count not built as a `SquaringCount`, or above the envelope's most, is refused.

    A count below zero or above the cap cannot be built at all, and the type's
    own tests show that (`tests/unit/test_matrix_exponential.py`).
    """

    validator = AgentSimulationValidator(initial_agent_l=AgentAmount(1.0))
    validator.record_step_squarings(SquaringCount(3))
    held = astuple(validator)

    with pytest.raises(error, match=f"^{message}"):
        validator.record_step_squarings(squarings)  # type: ignore[arg-type]

    assert astuple(validator) == held


def test_a_squaring_allowance_not_built_as_one_is_refused_where_it_is_written() -> None:
    """`PL-LHCL`: a bare number carries no proof of its range, so it is refused whatever it is.

    A negative or non-finite allowance cannot be built as a
    `SquaringAllowance` at all (`tests/unit/test_rounding.py`).
    """

    validator = AgentSimulationValidator()

    for value in (-1e-15, nan, inf, 0.0):
        with pytest.raises(TypeError) as refused:
            validator.squaring_allowance = value

        assert str(refused.value) == (
            f"squaring_allowance of {value!r} was not built as SquaringAllowance, it is float: "
            "build it as SquaringAllowance(...) where it is summed, which checks once that a run "
            "of the supported length could carry it"
        )

    assert type(validator.squaring_allowance) is SquaringAllowance
    assert validator.squaring_allowance == 0.0


# 86 400 steps of 22 squarings, worked out here as `STIFFEST_STEP_WIDENING` is:
# about 8.05e-4. The cap in core also allows for the rounding of the sum, less
# than 2e-11 of it, so 1% above this is above the cap.
LARGEST_DAY_WIDENING = 86_400 * STIFFEST_STEP_WIDENING
ALLOWANCE_ABOVE_ANY_RUN = r"^squaring_allowance must be at most 0\.000804662\d+, what 86400 steps"


def test_a_squaring_allowance_no_supported_run_reaches_is_refused_where_it_is_written() -> None:
    """A write, a restore and a pickle each refuse an allowance above a day of the stiffest steps.

    The allowance widens the agent balance's limit, so an allowance of 0.1
    would let a tenth of the agent handled go missing without a halt. Such an
    allowance cannot be built as a `SquaringAllowance`. A bare number is
    refused by a write and a restore, and an allowance forced past its check
    is refused when a pickle rebuilds it. Each refusal changes nothing
    (`PL-TLKY`, `PL-LHCL`).
    """

    validator = AgentSimulationValidator(initial_agent_l=AgentAmount(1.0))
    validator.record_step_squarings(SquaringCount(3))
    held = astuple(validator)

    for value in (0.1, 1.01 * LARGEST_DAY_WIDENING):
        with pytest.raises(SimulationConfigurationError, match=ALLOWANCE_ABOVE_ANY_RUN):
            SquaringAllowance(value)

        with pytest.raises(TypeError, match="^squaring_allowance of .* was not built as"):
            validator.squaring_allowance = value

        with pytest.raises(TypeError, match="^squaring_allowance of .* was not built as"):
            validator.restore_state(replace(validator.capture_state(), squaring_allowance=value))

        smuggled = copy.copy(validator)
        object.__setattr__(smuggled, "squaring_allowance", float.__new__(SquaringAllowance, value))

        with pytest.raises(SimulationConfigurationError, match=ALLOWANCE_ABOVE_ANY_RUN):
            pickle.loads(pickle.dumps(smuggled))

    assert astuple(validator) == held


def test_an_allowance_exactly_at_the_cap_is_accepted_where_it_is_written() -> None:
    """The cap is the largest allowance a supported run can reach, so the cap itself is kept.

    It is a day of the stiffest steps times 1 + 86 400 times 2**-52 for the
    rounding of their sum, worked out here (`PL-TLKY`).
    """

    cap = LARGEST_DAY_WIDENING * (1.0 + MAXIMUM_STEP_COUNT * MACHINE_EPSILON)
    validator = AgentSimulationValidator(initial_agent_l=AgentAmount(1.0))

    validator.squaring_allowance = SquaringAllowance(cap)
    restored = AgentSimulationValidator(initial_agent_l=AgentAmount(1.0))
    restored.restore_state(validator.capture_state())

    assert validator.squaring_allowance == cap
    assert restored.squaring_allowance == cap
    assert pickle.loads(pickle.dumps(validator)).squaring_allowance == cap


def test_each_refusal_of_the_squarings_names_the_limit_and_the_value() -> None:
    """The two refusals that keep the limit derived, compared whole.

    The cap is 86 400 times 10 times (2**22 - 1) times 2**-52, times
    1 + 86 400 times 2**-52 for the rounding of the sum, printed in full.
    """

    validator = AgentSimulationValidator(initial_agent_l=AgentAmount(1.0))

    with pytest.raises(SimulationConfigurationError) as too_many:
        validator.record_step_squarings(SquaringCount(23))

    assert str(too_many.value) == (
        "a step's squarings must be at most 22, the most that the one-second step needs "
        'inside the numerical envelope, and 23 is not (docs/VERIFICATION.md, "The numerical '
        'envelope")'
    )

    with pytest.raises(SimulationConfigurationError) as too_wide:
        SquaringAllowance(0.1)

    assert str(too_wide.value) == (
        "squaring_allowance must be at most 0.000804662512636672, what 86400 steps of 22 "
        "squarings add, and 0.1 is not; no run of the supported length reaches it "
        "(MAXIMUM_SQUARING_ALLOWANCE in core/rounding.py)"
    )


def test_a_day_of_the_stiffest_steps_stays_inside_the_largest_allowance() -> None:
    """86 400 steps of 22 squarings, summed one at a time as a run sums them, are accepted.

    This is the end of the supported range: a correct run at the stiffest
    corner for the supported length is not refused. A sum of steps that need
    different numbers of squarings rounds at each addition and can end a
    little above its exact value, and the cap allows for that as well.
    """

    validator = AgentSimulationValidator(initial_agent_l=AgentAmount(1.0))

    for _ in range(MAXIMUM_STEP_COUNT):
        validator.record_step_squarings(SquaringCount(22))

    # A numerical limit from the rounding of the sum: 86 400 additions, each
    # rounding by at most half of MACHINE_EPSILON of the running sum. abs=0
    # because pytest.approx otherwise also allows 1e-12, whatever rel says.
    assert validator.squaring_allowance == pytest.approx(
        LARGEST_DAY_WIDENING, rel=MAXIMUM_STEP_COUNT * MACHINE_EPSILON, abs=0
    )


def test_the_scale_floor_carries_the_relative_error_before_anything_is_delivered() -> None:
    """`MINIMUM_RELATIVE_SCALE_L` is the denominator when the accounting scale is zero.

    A period with no initial agent and nothing delivered has an accounting
    scale of zero, so without the floor the relative error would be 0/0. The
    test has two cases. The first is an exact accounting, which is the
    division that would raise. The second is a store with agent unaccounted
    for, whose relative error is the residual divided by the floor and nothing
    else.

    The floor decides no verdict here, and cannot. With the scale at 1e-15 L,
    the relative branch passes only a residual at or below 1e-24 L, and the
    absolute branch at 1e-12 L already passes any such residual. So there is no
    pass/fail boundary on either side of the floor to probe. The floor's job is
    to keep the reported relative error finite and meaningful. These assertions
    enforce that job. Moving the floor by the twelve orders of magnitude that
    `PL-B7ZV` measured moves the relative error in the second assertion by the
    same twelve.
    """

    validator = AgentSimulationValidator()

    exact = validator.check_agent_accounting(currently_stored_agent_l=AgentAmount(0.0))

    assert exact.absolute_error_l == 0.0
    assert exact.relative_error == 0.0

    residual_l = 1e-13
    unaccounted = validator.check_agent_accounting(currently_stored_agent_l=AgentAmount(residual_l))

    assert unaccounted.absolute_error_l == pytest.approx(residual_l)
    assert unaccounted.relative_error == pytest.approx(
        residual_l / DOCUMENTED_MINIMUM_RELATIVE_SCALE_L
    )


def test_an_annihilated_propagator_cannot_reach_the_accounting_check(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Regression test for `PL-3PRZ`, at an alveolar volume of 1e-300 L.

    The accounting identity tested above is not what failed here, and making
    it stricter would not have helped. At 1e-300 L the repeated squarings drove
    the propagator to the zero matrix, and `propagate()` returned the zero
    state vector. The identity was then given 0 + 0 - 0 - 0. It balanced
    correctly, on totals that had all been wiped out together. Nothing was
    delivered, exhausted or stored, and the reported alveolar fraction was
    exactly 0.0. That is the plausible-looking number that `CLAUDE.md` ranks
    as worse than every other failure, and every guard in the path was
    satisfied when it was produced.

    The first fix was upstream, in `core/matrix_exponential.py`. It refused a
    zero propagator, because `exp(A*dt)` is nonsingular. Since `PL-2MD9`, the
    run at this volume stopped earlier, at `MAXIMUM_SQUARINGS`. Since
    `PL-QX2G`, the numerical envelope refuses the volume itself, so it can no
    longer reach a step. `tests/unit/test_matrix_exponential.py` still tests
    both refusals of the propagator.
    """

    with pytest.raises(
        SimulationConfigurationError,
        match=r"^gas_volume_l of 1e-300 is outside the numerical envelope of 0\.01 to 10000 L,",
    ):
        CompartmentVolume(1e-300, name="gas_volume_l")

    system = AgentUptakeSystem.for_agent("sevoflurane")
    held_l = system.alveoli.gas_volume_l

    with pytest.raises(
        TypeError, match=r"^gas_volume_l of 1e-300 was not built as CompartmentVolume, it is float"
    ):
        system.alveoli.gas_volume_l = 1e-300  # type: ignore[assignment]

    assert system.alveoli.gas_volume_l == held_l


def test_a_propagator_wrong_in_every_entry_cannot_reach_the_accounting_check() -> None:
    """Regression test for `PL-2MD9`, at an alveolar volume of 1e-18 L.

    At that volume the propagator needs 58 squarings, and each squaring can
    double the error that the scaled propagator carries. Before the cap on
    squarings, every entry came back wrong by about 100%, and the run advanced
    three steps with its accounting check passing. It recorded 6.4e-32 L
    delivered where the vaporizer had delivered 0.0004 L, and the stored and
    exhausted totals were destroyed to match. That is the same failure as
    `PL-3PRZ`. The accounting residual was formed from quantities that one
    failure had corrupted together. Since `PL-QX2G`, the numerical envelope
    refuses the volume itself, before any step.
    `tests/unit/test_matrix_exponential.py` still tests the propagator's
    refusal past `MAXIMUM_SQUARINGS`.
    """

    with pytest.raises(
        SimulationConfigurationError,
        match=r"^gas_volume_l of 1e-18 is outside the numerical envelope of 0\.01 to 10000 L,",
    ):
        CompartmentVolume(1e-18, name="gas_volume_l")

    system = AgentUptakeSystem.for_agent("sevoflurane")
    held_l = system.alveoli.gas_volume_l

    with pytest.raises(
        TypeError, match=r"^gas_volume_l of 1e-18 was not built as CompartmentVolume, it is float"
    ):
        system.alveoli.gas_volume_l = 1e-18  # type: ignore[assignment]

    assert system.alveoli.gas_volume_l == held_l


def test_an_alveolar_volume_the_model_can_still_step_is_not_refused() -> None:
    """The fix for the regressions above must not have moved this boundary.

    1e-6 L is four orders of magnitude less than any real lung volume, and the
    model stepped it without complaint. `PL-3PRZ`'s table recorded that behavior
    before the fix. A guard that also refused this volume would have traded a
    silent wrong answer for a refusal of the model's own working range. Since
    `PL-QX2G` the working range is the numerical envelope, so the test steps at
    its smallest volume, 0.01 L.
    """

    system = AgentUptakeSystem.for_agent("sevoflurane")
    system.alveoli.gas_volume_l = CompartmentVolume(0.01)

    result = system.advance()

    assert result.agent_accounting.passes_validation
    assert result.fresh_gas_exchange.delivered_agent_l > 0.0


def test_an_accounting_whose_unaccounted_agent_is_not_finite_is_refused() -> None:
    """Totals too large to subtract are refused by name, rather than reported as infinite.

    Each total is a finite amount, but an anchor and a delivered total of
    1.7e308 L each sum past the largest `float`. No case holds an amount near
    that size.
    """

    validator = AgentSimulationValidator()
    validator.reset(initial_agent_l=AgentAmount(1.7e308))
    validator.record_external_agent_transfer(delivered_agent_l=1.7e308, exhausted_agent_l=0.0)

    with pytest.raises(SimulationConfigurationError) as refusal:
        validator.check_agent_accounting(currently_stored_agent_l=AgentAmount(0.0))

    assert str(refusal.value) == "unaccounted_agent_l must be finite, and inf is not"


def test_an_accounting_whose_share_cannot_be_stated_is_refused() -> None:
    """A store so large that its share of the agent handled overflows is refused, not shown as inf.

    Nothing has been handled, so the share divides by the 1e-15 L floor, and
    1e300 L unaccounted for would be a share of 1e315, which no `float`
    holds. The check refuses it rather than reporting a share of `inf`.
    """

    validator = AgentSimulationValidator()

    with pytest.raises(SimulationConfigurationError) as refusal:
        validator.check_agent_accounting(currently_stored_agent_l=AgentAmount(1e300))

    assert str(refusal.value) == (
        "the unaccounted agent of 1e+300 L is too large to state as a share of the 1e-15 L "
        "of agent handled, so the accounting cannot be checked; an amount this large is far "
        "outside what any compartment can hold"
    )
