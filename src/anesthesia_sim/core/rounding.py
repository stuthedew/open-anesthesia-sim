"""How far a computed value can be from the exact one, stated once.

Every number this package computes is rounded to a 64-bit float, so it differs
from the exact value of its formula. A comparison on a computed value must
allow for that difference. This module is the one place that says how large
the difference can be, and every comparison in `core/` and `app/` that allows
for rounding in a simulated value reads its allowance from here (`PL-GJ1W`). Before this module,
each comparison chose its own number beside its own use. A comparison where
nobody had thought of rounding had no allowance, which mislabelled a steady
state as elimination (`PL-N559`) and put a chart's last column past the instant
asked for (`PL-9SL5`).

The module has two parts.

**Bounds that follow from the arithmetic.** `propagator_rounding` bounds the
rounding of one propagator, the matrix exponential that advances the state over
one interval. A step applies one propagator, so it is also the bound for one
step. `run_rounding` bounds a run of n steps, and `RUNNING_TOTAL_ROUNDING`
bounds a compensated running total. Each is relative: a share of the value's own size, or of the
scale that its docstring names.

**Fixed allowances.** Each constant in the second part is the allowance of one
kind of comparison. Its docstring says what it is measured against, what the
rounding was measured to be, and which test measures it again. A fixed
allowance is not a bound. It is a chosen number, far above the measured
rounding and far below anything a user could read.

**The bound for n steps is the sum of the steps' bounds** (project owner,
2026-11-11, ratified, over a bound that grows as the square root of n). The
square-root rule holds where the rounding errors are independent and average
zero. A run repeats one propagator n times, so its errors are neither. A state
held at equilibrium in a 10 000 L tissue drifted by 1.6e-12 over 4 308 steps,
which is 38 times the square-root rule's figure. The five worst single steps
found on 2026-11-11 were each repeated 2 000 times, and the error after n steps
stayed at n times the error of one (`PROPAGATOR_ROUNDING_UNITS` records the runs).
`docs/VERIFICATION.md` § "How far a computed value can be from the exact one" gives the
sources.

**The agent balance does not use the summed bound.** Its limit is one part in
10**9, widened only by what the squarings of the steps taken add to their
bound (`squaring_allowance`, project owner, 2026-11-22, ratified, `PL-TLKY`).
A step that needs no squaring adds nothing, so the limit stays one part in
10**9 wherever no step was squared. The summed bound would also count the
rounding that a step carries without any squaring, and over a long run that
part alone would loosen the limit by more than a real accounting error needs.
`AGENT_ACCOUNTING_RELATIVE_TOLERANCE` gives the figures.

Two tolerances in `layout/` stay there: `BORDER_ALIGNMENT_TOLERANCE` and
`LAYOUT_SIZE_SUM_TOLERANCE`. They allow for rounding in the shares of a window
that its areas take, and no computed clinical value depends on them.
"""

from __future__ import annotations

import sys
from typing import Final

from anesthesia_sim.core.checked_number import (
    CheckedQuantity,
    negative_zero_as_zero,
    require_not_another_quantity,
    shown,
)
from anesthesia_sim.core.exceptions import SimulationConfigurationError
from anesthesia_sim.core.matrix_exponential import SquaringCount, require_squaring_count
from anesthesia_sim.core.numerical_envelope import MOST_STEP_SQUARINGS
from anesthesia_sim.core.supported_ranges import (
    MAXIMUM_STEP_COUNT,
    StepCount,
    require_step_count,
    require_supported_step_count,
)
from anesthesia_sim.core.validation import require_nonnegative_finite

MACHINE_EPSILON: Final = sys.float_info.epsilon
"""The spacing of 64-bit floats just above 1, which is 2**-52, about 2.2e-16.

One rounded operation moves its result by at most half of this, as a share of
the result. The bounds below count rounding in this unit.
"""

SMALLEST_FULL_PRECISION_MAGNITUDE: Final = sys.float_info.min / MACHINE_EPSILON
"""The smallest magnitude that a relative rounding bound is measured against, about 1e-292.

Below the smallest normal float, 2.2e-308, a value is stored with fewer than 53
bits, so its rounding is no longer a fixed share of its size. A run that opens
at a fraction of 2e-311 would otherwise be held to a share of 2e-311, which is
finer than the spacing of the floats there. Measuring against this magnitude
instead allows a difference of about 1e-307 for each step. That is some 300
orders of magnitude below any displayed digit.
"""

PROPAGATOR_ROUNDING_UNITS: Final = 10.0
"""How far one step with s squarings can move a fraction, in units of 2**s `MACHINE_EPSILON`.

The number is derived from the arithmetic and is not a measurement. The
derivation gives at most 9.13 for every s up to `MAXIMUM_SQUARINGS`, and this
constant is that figure rounded up. The difference is measured against the
larger of the largest fraction in the state before the step and the delivered
fraction F_D. That scale is the largest fraction in the run.

Each rounded operation on 64-bit floats returns the exact result times
(1 + d), with |d| at most u = 2**-53, which is half of `MACHINE_EPSILON`
(Higham NJ, Mary T. A new approach to probabilistic rounding error analysis.
MIMS EPrint 2018.33, eq. 1.2, p. 3). A product of m such factors lies within
m u / (1 - m u) of 1 (their Lemma 2.2, p. 4). The shift in
`core/matrix_exponential.py` makes every number that the propagator is built
from nonnegative. No subtraction cancels, so a relative bound on each number
carries through sums and products of them. Counting the roundings in each
stage gives these amounts, in units of u:

1. The series: 13.15. Twelve plain additions build the sum, and the identity
   term passes through all of them, which gives 12. The later terms add 1.15,
   because the rows of the k-th sum to at most 0.065**k / k!, and it
   carries at most 4k + 13 roundings. Truncation after twelve terms adds 5e-10.
2. The decay factor: 3.07. Multiplying the shift by the interval rounds once,
   the C library's `exp` is within one unit in the last place (2 u), and
   multiplying the series by the factor rounds once more.
3. Each squaring doubles the error that it receives and adds 2: one rounding
   in each product, and u in each compensated sum.
4. Applying the propagator to the state adds 2 more.

So the step's error is (16.2 + 2) 2**s u, which is 9.11 times 2**s times
`MACHINE_EPSILON`. The second-order terms and the third condition below add
less than 0.02.

The derivation rests on three conditions, and each holds here:

1. Python's `sum` of floats is Neumaier's compensated sum (CPython 3.12 and
   later, `cs_add` in `Python/bltinmodule.c`). For n nonnegative terms its
   result lies within u + (n-1)**2 u**2 / (1 - (n-1) u)**2 of the exact sum,
   as a share of the sum. Ogita, Rump and Oishi prove that bound for their
   Sum2 (Accurate sum and dot product. SIAM J Sci Comput 2005;26(6):1955-1988,
   Proposition 4.5, eq. 4.8, p. 12 of the authors' copy). Sum2 makes the
   same roundings, because Dekker's correction gives the exact error of each
   addition when the larger operand comes first, as `cs_add` arranges (their
   eq. 1.1, p. 2).
2. The C library's `exp` is within one unit in the last place. glibc states
   0.509 units, or 0.511 without fused multiply-add
   (`sysdeps/ieee754/dbl-64/e_exp_data.c`).
3. The fraction rows of the system matrix create agent at a rate r that keeps
   r times the interval at most 2**-9. With F_D read as a fraction, each row
   of the equations sums to zero, so r comes only from rounding of the
   entries and from tissue flows that exceed the cardiac output. The
   settings refuse an excess above 1e-12 L/s plus 1e-9 of the cardiac
   output. At 10 L/min into a 0.01 L venous pool over 24 h that gives
   1.5e-3, and 2**-9 is 2.0e-3.

Underflow below the smallest normal float adds at most 2**-1074 at each
operation, which `SMALLEST_FULL_PRECISION_MAGNITUDE` covers.

The measurement checks that the bound is not vacuous. On 2026-11-11, 240 000
single steps were drawn across the numerical envelope and compared with a
50-digit evaluation. The largest error in a fraction's row of the propagator
was 3.5 units. One corner, stepped from 400 opening states, reached 3.9 units
in the state after one step, about 40% of the bound. A second draw of 240 000
steps on 2026-11-14, each applied to four drawn states and measured against
the scale above, found at most 3.6 units in the propagator and 3.5 in the
state. The same error repeats on every step: the five steps
with the largest propagator errors were each repeated 2 000 times, and the
state stayed 2.6 to 3.5 units per step from the 50-digit solution.

`tests/unit/test_rounding.py` derives the bound again from `SERIES_TERMS`,
`MAXIMUM_SERIES_ARGUMENT_NORM` and the size of the state, and requires this
constant to be that bound rounded up. It also holds steps drawn across the
envelope to the bound, and requires the worst steps found to pass 3 units.
`tests/unit/test_generated_runs.py` holds generated runs to `run_rounding`.
`PL-GJ1W` gives the derivation in full. The constant was a measured margin of
3 until 2026-11-11 and of 8 until 2026-11-14.
"""

RUNNING_TOTAL_ROUNDING: Final = 2.0 * MACHINE_EPSILON
"""How far a compensated running total may lie from the exact sum of its terms, as a share of it.

The delivered and exhausted totals are kept by Kahan's compensated summation
(`_compensated_sum` in `core/agent_simulation_validation.py`). That function's
docstring gives the bound: for nonnegative terms, the total lies within one
`MACHINE_EPSILON` of the exact sum, as a share of that sum, and the bound does
not grow with the number of terms at any run length this model supports.
Goldberg states the same bound as each term perturbed by at most twice his
machine epsilon, which is 2**-53 for a 64-bit float (Goldberg D. What every
computer scientist should know about floating-point arithmetic. ACM Comput
Surv 1991;23(1):5-48, doi:10.1145/103162.103163, Theorem 8). This allowance
is twice that. The second `MACHINE_EPSILON` covers the rounding of
the reference that the total is compared with. A plain running sum leaves this
allowance within 51 steps (`PL-XST1`, replayed 2026-11-11).
"""


def propagator_rounding(squarings: SquaringCount) -> float:
    """Return the bound on one propagator's rounding, as a share of the state's scale.

    The bound is `PROPAGATOR_ROUNDING_UNITS` times 2**squarings times
    `MACHINE_EPSILON`. A step applies one propagator, so this is also the bound
    for one step. With no squarings it is 2.2e-15, and at the cap of 32
    squarings it is 9.5e-6.

    Args:
        squarings: How many times the scaled propagator was squared. The
            matrix exponential module chooses that number from the fastest
            rate in the system and the interval. A `SquaringCount` is built
            only from 0 to `MAXIMUM_SQUARINGS`, the counts for which a bound
            is stated (`core/matrix_exponential.py`).

    Raises:
        TypeError: `squarings` was not built as a `SquaringCount`.
    """

    require_squaring_count(squarings)

    return PROPAGATOR_ROUNDING_UNITS * 2.0**squarings * MACHINE_EPSILON


def squaring_allowance(squarings: SquaringCount) -> SquaringAllowance:
    """Return what one step's squarings add to its rounding bound, as a share of the state's scale.

    It is `propagator_rounding(squarings)` less `propagator_rounding(0)`, which
    is `PROPAGATOR_ROUNDING_UNITS` times (2**squarings - 1) times
    `MACHINE_EPSILON`. It is exactly zero for a step that needs no squaring.
    The agent balance's limit widens by this much for every step it has
    checked (`AGENT_ACCOUNTING_RELATIVE_TOLERANCE`). A shipped agent's step
    needs at most 3 squarings, which adds 1.6e-14 a step, and the hardest
    corner of the numerical envelope needs 22, which adds 9.3e-9.

    Raises:
        TypeError: `squarings` was not built as a `SquaringCount`.
    """

    require_squaring_count(squarings)

    return SquaringAllowance(_step_allowance(squarings))


def _step_allowance(squarings: int) -> float:
    """Return the number that `squaring_allowance` returns as a `SquaringAllowance`.

    The arithmetic is kept here so that `MAXIMUM_SQUARING_ALLOWANCE` can be
    computed from it before `SquaringAllowance`, which checks against that
    constant, exists.
    """

    return PROPAGATOR_ROUNDING_UNITS * (2.0**squarings - 1.0) * MACHINE_EPSILON


def run_rounding(squarings: SquaringCount, steps: StepCount) -> float:
    """Return the bound on the rounding of `steps` steps in a row, as a share of the state's scale.

    The bound is `steps` times `propagator_rounding(squarings)`: each step's
    bound, summed. The module docstring says why it is the sum.

    Args:
        squarings: How many squarings each step's propagator takes.
        steps: How many steps the value has behind it.

    Raises:
        TypeError: `steps` was not built as a `StepCount`, or `squarings` as
            a `SquaringCount`.
        SimulationConfigurationError: `steps` is more than
            `MAXIMUM_STEP_COUNT`. The bound is derived only for the steps of
            a run of the supported length, and a count far past it is too
            large for a `float`.
    """

    require_step_count(steps)
    require_supported_step_count(steps)

    return propagator_rounding(squarings) * steps


def largest_squaring_allowance(steps: StepCount) -> SquaringAllowance:
    """Return the largest squaring allowance that `steps` steps can carry.

    Like the allowance, it is a share of the agent handled. The allowance is
    the sum of `squaring_allowance` over the steps checked in an accounting
    period. The agent balance refuses a step of more than `MOST_STEP_SQUARINGS`
    squarings, the most that the one-second step needs inside the numerical
    envelope. So the exact sum over `steps` steps is at most `steps` times
    `squaring_allowance(MOST_STEP_SQUARINGS)`.

    The validator adds one step's share at a time, and each addition rounds
    once. All the shares are nonnegative, so the computed sum of n of them is
    at most the exact sum times (1 + g), where g = (n - 1) u / (1 - (n - 1) u)
    and u = 2**-53 (Higham and Mary, Lemma 2.2, cited under
    `PROPAGATOR_ROUNDING_UNITS`). The factor returned here, 1 + n
    `MACHINE_EPSILON`, is larger than 1 + g for every n up to
    `MAXIMUM_STEP_COUNT`.

    A run takes one step a second, and its accounting period starts no earlier
    than the case's second 0. So the allowance stored for second t has at most
    t steps behind it, and `StoredStates` refuses one above this bound for t
    (`PL-TLKY`).

    Raises:
        TypeError: `steps` was not built as a `StepCount`.
        SimulationConfigurationError: `steps` is more than
            `MAXIMUM_STEP_COUNT`, past which the factor above is not shown to
            bound the rounding, and a count far past it is too large for a
            `float`.
    """

    require_step_count(steps)
    require_supported_step_count(steps)

    return SquaringAllowance(_largest_allowance(steps))


def _largest_allowance(steps: int) -> float:
    """Return the number that `largest_squaring_allowance` returns as a `SquaringAllowance`.

    It is kept apart for the reason that `_step_allowance` gives.
    """

    return steps * _step_allowance(MOST_STEP_SQUARINGS) * (1.0 + steps * MACHINE_EPSILON)


MAXIMUM_SQUARING_ALLOWANCE: Final = _largest_allowance(MAXIMUM_STEP_COUNT)
"""The largest squaring allowance that the agent balance can carry, about 8.0e-4.

It is `largest_squaring_allowance` for `MAXIMUM_STEP_COUNT` steps, because a
run takes no step past the supported run length. A `SquaringAllowance` is
built only up to this value. So an allowance that no supported run could
reach cannot widen the limit until a real loss of agent passes (`PL-TLKY`).
"""


class SquaringAllowance(float, CheckedQuantity):
    """How far the agent balance's limit widens for squarings, as a share of the agent handled.

    One step's allowance is what its squarings add to its rounding bound
    (`squaring_allowance`). An accounting period's allowance is the sum over
    the steps checked in it, which the validator carries
    (`AgentSimulationValidator.squaring_allowance`). Both are built only from
    zero to `MAXIMUM_SQUARING_ALLOWANCE`, the most that a run of the supported
    length can carry. A larger allowance would let a loss or a gain of agent
    pass that rounding does not explain (`PL-TLKY`). Until `PL-LHCL` step
    (e), each record that held an allowance checked it by hand.

    It compares and computes as the `float` it was built from, except that
    minus zero is stored as zero (`core/checked_number.py`). A sum of two
    allowances is a plain `float`, so the validator builds the period's new
    allowance again where it stores it.

    Raises:
        TypeError: `allowance` was built as another checked quantity, is not
            an `int` or a `float`, or is a `bool` (`core/checked_number.py`).
        SimulationConfigurationError: `allowance` is negative, not finite, or
            above `MAXIMUM_SQUARING_ALLOWANCE`.
    """

    __slots__ = ()

    def __new__(cls, allowance: float) -> SquaringAllowance:
        require_not_another_quantity("squaring_allowance", allowance, cls)
        require_nonnegative_finite("squaring_allowance", allowance)

        if allowance > MAXIMUM_SQUARING_ALLOWANCE:
            raise SimulationConfigurationError(
                f"squaring_allowance must be at most {shown(MAXIMUM_SQUARING_ALLOWANCE)}, what "
                f"{MAXIMUM_STEP_COUNT} steps of {MOST_STEP_SQUARINGS} squarings add, and "
                f"{shown(allowance)} is not; no run of the supported length reaches it "
                "(MAXIMUM_SQUARING_ALLOWANCE in core/rounding.py)"
            )

        return super().__new__(cls, negative_zero_as_zero(allowance))


def require_squaring_allowance(allowance: object) -> None:
    """Require an allowance that was built as a `SquaringAllowance`, and so checked.

    This is the runtime half of the type, for the callers that `mypy` does
    not check, as `require_step_count` explains (`core/supported_ranges.py`).
    It runs wherever an allowance is stored: in `TotalsCompensation` as it is
    built, and at every write to the validator's field
    (`core/agent_simulation_validation.py`).

    Raises:
        TypeError: `allowance` is not a `SquaringAllowance`, a bare `float`
            included, whatever its value. A value built as another checked
            quantity is named as that quantity (`require_not_another_quantity`).
    """

    if isinstance(allowance, SquaringAllowance):
        return

    require_not_another_quantity("squaring_allowance", allowance, SquaringAllowance)

    raise TypeError(
        f"squaring_allowance of {shown(allowance)} was not built as SquaringAllowance, it is "
        f"{type(allowance).__name__}: build it as SquaringAllowance(...) where it is summed, "
        "which checks once that a run of the supported length could carry it"
    )


# The fixed allowances. Each belongs to one kind of comparison.

AGENT_ACCOUNTING_RELATIVE_TOLERANCE: Final = 1e-9
"""The least share of the agent handled that may be unaccounted for while a step still passes.

The agent handled is the amount at the start of the accounting period plus the
amount delivered since. In exact arithmetic the balance closes, so everything
the limit admits is rounding (`docs/VERIFICATION.md` § "Mass-balance identity").

The limit is this share plus `squaring_allowance` for each step checked in the
accounting period (`AgentSimulationValidator.relative_limit`). That is option C
of `PL-D88N`, chosen by the project owner on 2026-11-22 (ratified, over
keeping 1e-9 for every run, `PL-TLKY`). A tolerance for a computed quantity
should come from a rounding error analysis of the computation, and the
widening is the part of the derived bound (`propagator_rounding`) that the
squarings add. A step that needs no squaring widens nothing.

For a shipped agent's longest run, 86 400 steps of 3 squarings, the limit is
at most 1e-9 + 86 400 times 1.55e-14, which is 2.34e-9. A measurement checks
it: a correct 24-hour run of a shipped agent left a residual of at most
9.8e-12 (2026-11-21, `PL-SZ6G`). At the hardest corner of the numerical
envelope a step needs 22 squarings, and the limit grows by 9.3e-9 a step.
One propagator's bound is then 9.3e-9, above the fixed share alone, which
halted such a run on its first step although nothing was wrong with its
accounting (`PL-D88N`). An imbalance larger than the widened limit still
halts the run. The widening is never more than `MAXIMUM_SQUARING_ALLOWANCE`, about
8.0e-4, the most that a day of the stiffest steps adds.

The widening leaves out the rounding that a step carries without squarings,
which `run_rounding` counts. Until `PL-SZ6G` a run could step by 1 ms, and
`run_rounding` for 24 hours of those steps was 1.9e-7, about 190 times this
share. A limit that wide would let a real accounting error pass, which is why
the summed bound was not adopted (`PL-D88N`).
"""

AGENT_ACCOUNTING_ABSOLUTE_TOLERANCE_L: Final = 1e-12
"""A step also passes the agent balance when the unaccounted agent is within 1 picolitre of gas.

A step passes on either limit. This limit equals
`AGENT_ACCOUNTING_RELATIVE_TOLERANCE` applied to 1 mL of agent gas, so it is the
wider of the two only while a run has handled less than 1 mL. Once a run has
handled more, the relative limit decides.

This is a fixed allowance, not a derived bound. The value dates from v0.1.0
(commit `875ba0850`), and no record says why it is 1e-12 and not another number
(`PL-FV44`). No run on record needs it: the rounding in the balance grows with
the agent handled, so the relative limit admits it at every scale. On
2026-11-22 the largest relative residual in the first 300 s of each shipped
agent's default run was 4.0e-14, and each run had handled 1 mL by its second
step. So the limit only widens what passes while less than 1 mL has been
handled.

In the 3600 s runs of 2026-11-21, the largest unaccounted amount was 1.1e-12 L,
for isoflurane, and that step passed on the relative limit (`docs/VERIFICATION.md`
§ "Selected method (as implemented)"). `tests/unit/test_agent_simulation_validation.py`
checks that, with 1 µL handled, a balance short by 0.9 pL passes and one short by
1.1 pL halts the run.
"""

FLOW_FRACTION_TOLERANCE: Final = 1e-12
"""How far the tissue perfusion fractions may sum from 1.

The fractions are decimal numbers such as 0.76, 0.18 and 0.06. None is exact
in binary, and their sum takes two rounded additions, so a correct set can sum
to 1 with an error of a few times `MACHINE_EPSILON`. The allowance must stay
above that.

It must also stay below `CARDIAC_OUTPUT_RELATIVE_TOLERANCE`, less a few
roundings. Each tissue flow is its fraction times the cardiac output, so the
flows sum to cardiac output within this allowance and a few roundings, as a
share of cardiac output. `UptakeEquationSettings` accepts flows within
`CARDIAC_OUTPUT_RELATIVE_TOLERANCE` of cardiac output, as a share of it. So
below that edge, every set of fractions that the loader accepts gives flows
that the settings accept, at every cardiac output. That edge is far below a
transcription error: the fractions that De Wolf et al. print sum to
0.998, and the loader refuses them (`docs/MODEL.md` § "Blood flow to the
tissue groups").

Any value between the two edges accepts every correct set and refuses every
set that the settings would refuse. 1e-12 is about 4 500 times
`MACHINE_EPSILON` and a thousandth of `CARDIAC_OUTPUT_RELATIVE_TOLERANCE`. It
dates from v0.1.0 (commit `875ba085`), which gives no reason for that number
within the edges. `tests/unit/test_rounding.py` holds it between them.
"""

CARDIAC_OUTPUT_TOLERANCE_L_S: Final = 1e-12
"""How far the tissue blood flows may sum from cardiac output, in L/s, whatever the cardiac output.

`UptakeEquationSettings` accepts a difference of up to this amount plus
`CARDIAC_OUTPUT_RELATIVE_TOLERANCE` times the cardiac output. This part lets a
cardiac output of zero pass, which `docs/INTERFACE.md` § "Supported input ranges"
requires.
"""

CARDIAC_OUTPUT_RELATIVE_TOLERANCE: Final = 1e-9
"""How far the tissue blood flows may sum from cardiac output, as a share of cardiac output.

`CARDIAC_OUTPUT_TOLERANCE_L_S` is added to it. Each tissue flow is a
perfusion fraction times cardiac output, and the fractions sum to 1 within
`FLOW_FRACTION_TOLERANCE`. So a correct set of flows sums to cardiac output
within that allowance and a few roundings, about 1e-12 of it. This allowance
must stay above that, so that it admits every correct set of flows at every
cardiac output on its own. `CARDIAC_OUTPUT_TOLERANCE_L_S` is there for a
cardiac output of zero. Within the supported range it would also admit a
correct set alone, because 1e-12 of 10 L/min is less than 2e-13 L/s.

It must also stay small enough for the third condition that
`PROPAGATOR_ROUNDING_UNITS` rests on. Tissue flows that exceed cardiac output
create agent in the venous pool, and over one propagator's interval the
agent created must stay below 2**-9 of the state. The worst case is the
highest supported cardiac output, 10 L/min, returning to the smallest volume
that the numerical envelope allows, 0.01 L, over the longest interval, the
24 h of the longest run. With `CARDIAC_OUTPUT_TOLERANCE_L_S` added, this
allowance must then be at most 1.35e-9 of cardiac output.

1e-9 is a thousand times the first edge and three quarters of the second, and
any value between them serves. It dates from the change to the matrix
exponential on 2026-09-05 (commit `d8deea50`), which gives no reason for that
number within the edges. `tests/unit/test_rounding.py` holds it between them.
"""

WASH_IN_ROUNDING_ALLOWANCE: Final = 1e-6
"""How far rounding may put the ratio F_A/F_I above 1 while the run still counts as wash-in.

With cardiac output at zero there is no uptake, so the exact solution has F_A
rise to F_I and stop there. The stepped run settles on a state that differs
from that point by rounding, and in some runs it has F_A above F_I. On
2026-10-26, nine combinations of agent and fresh gas flow were stepped at 0.1 s
for 24 h, and the largest ratio was 1 + 2.2e-14. Twenty-one runs evaluated in
one propagator from their start to 24 h reached at most 1 + 9.6e-14
(`PL-N559`). At the one-second step, isoflurane at a fresh gas flow of 6 L/min
settles at 1 + 4.7e-15 (2026-11-21, `PL-SZ6G`).

The value is set from a clinical requirement, and not from the rounding alone
(project owner, 2026-10-26, ratified, over 1e-9 sized from rounding and over
deriving the value in code). A run of the longest supported length that sat at
the edge of the allowance throughout must lose less than 1% of the agent in the
alveolar gas, the venous blood and the vessel-rich group. At 1e-6 the worst
case, desflurane at an alveolar ventilation of 12 L/min, loses about 0.3%.
`app/wash_in.py` applies the allowance, and `tests/unit/test_wash_in.py` checks
both sides of it: the clinical requirement for every shipped agent, and that
the allowance is at least 1 000 times the rounding at each agent's settled
state.
"""

HEIGHT_BAND: Final = 1e-5
"""A reading within this share of a MAC target's height counts as at the height.

A steady reading moves by one unit in the last place from step to step.
Compared with the exact height, such a reading made a run with a target at
1.00 ×MAC halt 965 times in ten minutes (`PL-QVBR`, measured 2026-11-01, at
the 0.1 s step that a run took then). `MacTarget` in `app/bookmarks.py` says
how a crossing is decided with the band.

The value was set as ten times an allowance for two readings of one instant
that agreed only to rounding (`PL-QVBR`). A step now has one reading at each
end, taken from the run's stored states, and that allowance is removed
(`PL-Z6C8`). The band keeps its value. It is far wider than one unit in the
last place of a reading, which is 2.2e-16 of the reading. It is also far
finer than anything displayed. A percentage shown to two decimals resolves
0.01 percentage points, which is 0.56% of sevoflurane's 1 MAC at age 40,
about 560 times this band.
"""

WHOLE_COUNT_TOLERANCE: Final = 1e-9
"""How far a quotient may lie from a whole number and still be read as that whole number.

A quotient of two decimal quantities can come out just below the whole number
that it equals exactly: 0.7 / 0.1 is 6.999999999999999. The
rounding is a few times `MACHINE_EPSILON` of the quotient. A truly fractional
quotient is far from every whole number: two and a half tick intervals, for an
axis whose top is not a multiple of its interval. This allowance lies between
the two. Three comparisons read it: the ticks on the chart's percent axis
(`app/chart_frame.py`), the ticks on its MAC axis (`app/formatting.py`'s
`mac_axis_ticks`, `PL-LBVN`), and the highest height that the marks editor
offers (`app/dashboard_frame.py`'s `height_entry_maximum_mac`). Until
`PL-SZ6G` the steps in one playback tick (`app/playback.py`) and the grid
units in a chart spacing (`app/chart_time_base.py`) read it too. Playback now counts whole
milliseconds, and a chart spacing is a whole number of seconds, so neither
needs an allowance.
"""
