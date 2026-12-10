"""Check that a simulation run neither creates nor loses anesthetic agent.

This is mass-balance accounting. It checks the delivered, exhausted and stored
agent against the accounting identity documented on `AgentSimulationValidator`.
"""

from dataclasses import dataclass, field, fields
from math import isfinite
from typing import TYPE_CHECKING

from anesthesia_sim.core.agent_amount import (
    AgentAmount,
    AgentChange,
    require_agent_amount,
    require_agent_change,
)
from anesthesia_sim.core.checked_number import (
    CheckedQuantity,
    negative_zero_as_zero,
    require_not_another_quantity,
    shown,
)
from anesthesia_sim.core.checked_record import (
    require_state_by_name,
    restored_through_checks,
    state_by_name,
)
from anesthesia_sim.core.exceptions import (
    AgentSimulationValidationError,
    SimulationConfigurationError,
)
from anesthesia_sim.core.matrix_exponential import SquaringCount
from anesthesia_sim.core.numerical_envelope import MOST_STEP_SQUARINGS
from anesthesia_sim.core.rounding import (
    AGENT_ACCOUNTING_ABSOLUTE_TOLERANCE_L,
    AGENT_ACCOUNTING_RELATIVE_TOLERANCE,
    SquaringAllowance,
    require_squaring_allowance,
    squaring_allowance,
)
from anesthesia_sim.core.validation import require_nonnegative_finite

MINIMUM_RELATIVE_SCALE_L = 1e-15
"""The least amount of agent, in liters, that the relative error is divided by.

Before any agent is delivered to a run that opened empty, the agent handled is
zero, and this floor keeps the relative error from being 0/0. It is not an
allowance for rounding, so it is defined here and not in `core/rounding.py`.
"""


class ShareOfAgentHandled(float, CheckedQuantity):
    """A share of the agent handled, checked to be nonnegative and finite when built.

    The agent handled is the agent a run opened with plus the agent delivered
    since. The accounting divides the agent left unaccounted for by it, and
    holds that share to a limit that is a share too
    (`AgentSimulationValidator.relative_limit`). Both are reported with the
    check, and the interface shows a failing check. It compares and computes
    as the `float` it was built from, and `name` is what an error message
    calls the value, as it is for `AgentAmount`.

    Raises:
        TypeError: the share was built as another checked quantity, which is a
            swapped argument. Also raised when it is not an `int` or a
            `float`, or is a `bool` (`core/checked_number.py`).
        SimulationConfigurationError: the share is negative or not finite.
    """

    __slots__ = ()

    def __new__(cls, share: float, *, name: str = "share_of_agent_handled") -> ShareOfAgentHandled:
        require_not_another_quantity(name, share, cls)
        require_nonnegative_finite(name, share)

        return super().__new__(cls, negative_zero_as_zero(share))


def require_share_of_agent_handled(name: str, share: object) -> None:
    """Require a share that was built as a `ShareOfAgentHandled`, and so checked.

    It runs where a share is stored, in `AgentSimulationValidationResult`.

    Raises:
        TypeError: `share` is not a `ShareOfAgentHandled`. A bare `float` is
            refused too, whatever its value.
    """

    if isinstance(share, ShareOfAgentHandled):
        return

    require_not_another_quantity(name, share, ShareOfAgentHandled)

    raise TypeError(
        f"{name} of {shown(share)} was not built as ShareOfAgentHandled, it is "
        f"{type(share).__name__}: build it as ShareOfAgentHandled(...) where it is computed, "
        "which checks it once (core/agent_simulation_validation.py)"
    )


#: The three totals, which `AgentSimulationValidator.__setattr__` requires to
#: be built as an `AgentAmount`, which is nonnegative and finite.
_TOTALS = frozenset({"initial_agent_l", "delivered_agent_l", "exhausted_agent_l"})

#: The compensation terms of the two running totals. `__setattr__` requires
#: each to be built as an `AgentChange`, which is finite and may be negative.
#: With `_TOTALS` and the squaring allowance, these are all of the validator's
#: fields.
_COMPENSATION_TERMS = frozenset({"delivered_compensation_l", "exhausted_compensation_l"})


@restored_through_checks
@dataclass(frozen=True, slots=True)
class TotalsCompensation:
    """What the accounting carries about its own rounding from one step to the next.

    It holds the compensation terms of the delivered and the exhausted totals,
    in liters, and the squaring allowance of the accounting period, as a
    share of the agent handled.

    Each total is a running sum of one transfer per step, kept by compensated
    summation (`_compensated_sum`). Its term carries the rounding error of
    the additions so far into the next addition. A total continued from its
    value alone, with a term of zero, is still accurate. But its next addition
    can round differently, so two runs that add the same amounts can reach
    totals that differ in the last bit. A term is the size of a rounding error
    in its total, and it may be negative.

    The squaring allowance is how far the agent balance's limit has widened
    for the squarings of the steps checked so far
    (`AgentSimulationValidator.relative_limit`, `PL-TLKY`). A run continued
    from an allowance of zero would hold its next steps to a tighter limit than
    the run it continues, so identical steps could pass in one and halt in the
    other.

    A run stores all three beside each second's state (`core/stored_states.py`),
    and a branch continues from the stored three (`AgentUptakeSystem.resume_at`,
    `PL-FST0`).

    Raises:
        TypeError: a term was not built as an `AgentChange`
            (`core/agent_amount.py`), which checks that it is finite, or the
            squaring allowance was not built as a `SquaringAllowance`
            (`core/rounding.py`), which checks its own range.
    """

    delivered_l: AgentChange
    exhausted_l: AgentChange
    squaring_allowance: SquaringAllowance

    def __post_init__(self) -> None:
        require_agent_change("delivered_l", self.delivered_l)
        require_agent_change("exhausted_l", self.exhausted_l)
        require_squaring_allowance(self.squaring_allowance)


NO_AGENT_L = AgentAmount(0.0)
"""No agent, which each total holds before anything is added to it."""

NO_CHANGE_L = AgentChange(0.0)
"""No change, which each compensation term holds before any rounding is carried."""

UNCOMPENSATED = TotalsCompensation(
    delivered_l=NO_CHANGE_L, exhausted_l=NO_CHANGE_L, squaring_allowance=SquaringAllowance(0.0)
)
"""The rounding carried by two totals that were written whole and not summed.

Both terms are zero, and so is the squaring allowance, because no step has
been checked. A fresh run holds these, and so does a system placed at a state
that carries nothing of its own (`AgentUptakeSystem.resume_at`).
"""


def require_totals_compensation(compensation: TotalsCompensation) -> None:
    """Require a value built as a `TotalsCompensation`, which has checked its three values.

    Raises:
        TypeError: `compensation` is anything else.
    """

    if not isinstance(compensation, TotalsCompensation):
        raise TypeError(
            f"compensation has type {type(compensation).__name__}, not TotalsCompensation: "
            "the compensation terms of the running totals and the squaring allowance are "
            "built as a TotalsCompensation, which checks that each term is a finite number "
            "of liters and that the allowance is one a supported run can reach"
        )


def _compensated_sum(total: float, compensation: float, addend: float) -> tuple[float, float]:
    """Add `addend` to a running total by Kahan's compensated summation.

    `compensation` is the rounding error left by the last addition to `total`.
    It is positive when rounding made `total` larger than it should be, and
    negative when rounding made it smaller. The function subtracts it from the
    next addend, so rounding errors cannot build up one addition at a time. It
    returns the new total and the new compensation.

    For n nonnegative addends, the computed total differs from the exact sum by
    at most (2u + O(n u^2)) times the exact sum, where u = 2**-53 is the unit
    roundoff. At the step counts this model supports, the O(n u^2) term is
    negligible, so the error does not grow with the run's length (Higham,
    *Accuracy and Stability of Numerical Algorithms*, 2nd ed., SIAM, 2002,
    section 4.3, equation 4.8). The error of plain addition does grow with the
    run's length, by up to u per addition. `docs/VERIFICATION.md` § "Mass-balance
    identity" gives how far each method's totals drifted from the exact sum
    over a 24 h run at the one-second step, and each method's worst
    mass-balance residual in that run. It also gives how close plain addition
    came to the halt threshold when this summation was adopted (`PL-XST1`).

    Neumaier's variant, which CPython's `sum` uses, keeps the plain running
    sum and adds the compensation only at the end. That would leave the stored
    total as inaccurate as plain addition leaves it, and every reader of the
    total would have to add the compensation to it. Kahan's form keeps the
    stored total accurate, so each total still means what it meant before and
    its readers need no change.
    """

    corrected = addend - compensation
    summed = total + corrected
    return summed, (summed - total) - corrected


@restored_through_checks
@dataclass(frozen=True, slots=True)
class AgentSimulationValidationResult:
    """Result of checking whether all agent is accounted for.

    `relative_limit` is the limit that `relative_error` was held to: the fixed
    share `AGENT_ACCOUNTING_RELATIVE_TOLERANCE`, widened by the period's
    squaring allowance (`AgentSimulationValidator.relative_limit`).

    The interface shows a failing check's totals, so the record checks each
    amount's type when it is built, and a total can be neither NaN nor
    negative. The unaccounted agent is signed, and the absolute error is its
    size.

    Raises:
        TypeError: a total, the stored amount or the absolute error was not
            built as an `AgentAmount`, or the unaccounted agent was not built
            as an `AgentChange` (`core/agent_amount.py`). Also raised when the
            relative error or the relative limit was not built as a
            `ShareOfAgentHandled`.
    """

    initial_agent_l: AgentAmount
    delivered_agent_l: AgentAmount
    exhausted_agent_l: AgentAmount
    currently_stored_agent_l: AgentAmount
    unaccounted_agent_l: AgentChange
    absolute_error_l: AgentAmount
    relative_error: ShareOfAgentHandled
    relative_limit: ShareOfAgentHandled
    passes_validation: bool

    def __post_init__(self) -> None:
        for name in (
            "initial_agent_l",
            "delivered_agent_l",
            "exhausted_agent_l",
            "currently_stored_agent_l",
            "absolute_error_l",
        ):
            require_agent_amount(name, getattr(self, name))

        require_agent_change("unaccounted_agent_l", self.unaccounted_agent_l)
        require_share_of_agent_handled("relative_error", self.relative_error)
        require_share_of_agent_handled("relative_limit", self.relative_limit)


@restored_through_checks
@dataclass(frozen=True, slots=True)
class AgentSimulationValidatorState:
    """A validator's run state holds three totals, two compensation terms and one allowance.

    The three totals belong to one accounting period, and all three are
    captured, including `initial_agent_l`. That total is the anchor of the
    current accounting period, not a setting. `reset()` writes it, and
    `reset()` is also what clears run state everywhere else in `core/`. The
    accounting identity on `AgentSimulationValidator` only means something
    when all three totals are read at the same instant. Restoring two of them
    alongside a third that had changed would leave the validator describing a
    period that never happened.

    The compensation term of each running total is captured with it. A total
    restored without its compensation would round differently on the next
    step than the run it was captured from. Then a step retried after a
    rollback would not give the same result as the step that was undone, and
    `CLAUDE.md` requires identical inputs to give identical results. The
    squaring allowance is captured for the same reason: it is part of the
    limit that the next step is held to.

    The record checks each field's type when it is built, so
    `AgentSimulationValidator.restore_state()` is never handed a value that
    the validator's own writes would refuse.

    Raises:
        TypeError: a total was not built as an `AgentAmount`, a compensation
            term was not built as an `AgentChange` (`core/agent_amount.py`),
            or the squaring allowance was not built as a `SquaringAllowance`
            (`core/rounding.py`).
    """

    initial_agent_l: AgentAmount
    delivered_agent_l: AgentAmount
    exhausted_agent_l: AgentAmount
    delivered_compensation_l: AgentChange
    exhausted_compensation_l: AgentChange
    squaring_allowance: SquaringAllowance

    def __post_init__(self) -> None:
        for name in sorted(_TOTALS):
            require_agent_amount(name, getattr(self, name))

        for name in sorted(_COMPENSATION_TERMS):
            require_agent_change(name, getattr(self, name))

        require_squaring_allowance(self.squaring_allowance)


@dataclass(slots=True)
class AgentSimulationValidator:
    """Validate that the simulation neither creates nor loses agent.

    The accounting identity is:

        initial agent + delivered agent
        =
        exhausted agent + currently stored agent

    The delivered and exhausted totals are running sums of one transfer per
    step, so a run of many steps adds many small amounts to a large total.
    Each total is kept by compensated summation, with its compensation term
    in a field of its own (`_compensated_sum`, `PL-XST1`). With plain addition,
    rounding error built up at every step. Over a 24 h run at the 1 ms step
    floor, that error brought the residual of a correct run close to
    `AGENT_ACCOUNTING_RELATIVE_TOLERANCE`. The residual is the gap between the
    two sides of the identity, and at that tolerance the run would have been
    halted. `docs/VERIFICATION.md` § "Mass-balance identity" records the measurement.

    **The relative limit widens by what the squarings of the period's steps
    add** (`relative_limit`, `PL-TLKY`). Each step's propagator is formed by
    squaring a scaled one, and each squaring doubles the rounding the
    propagator carries (`core/rounding.py`). `record_step_squarings` adds
    `squaring_allowance` for each step to the `squaring_allowance` field, and
    the limit is `AGENT_ACCOUNTING_RELATIVE_TOLERANCE` plus that field. A step
    that needs no squaring adds nothing.

    The compensation terms and the squaring allowance are not constructor
    arguments, so `dataclasses.replace()` starts its copy with all three at
    zero. That copy is still accurate, because each total already holds the
    accurate sum. But its next step can round differently from the validator it
    was copied from, and it is held to the fixed share alone.
    `copy.copy()`, `pickle` and `capture_state()` carry all three. A rollback
    uses `restore_state()`, not `dataclasses.replace()`.
    """

    initial_agent_l: AgentAmount = NO_AGENT_L
    delivered_agent_l: AgentAmount = NO_AGENT_L
    exhausted_agent_l: AgentAmount = NO_AGENT_L
    delivered_compensation_l: AgentChange = field(default=NO_CHANGE_L, init=False)
    exhausted_compensation_l: AgentChange = field(default=NO_CHANGE_L, init=False)
    squaring_allowance: SquaringAllowance = field(default=SquaringAllowance(0.0), init=False)

    def __getstate__(self) -> dict[str, object]:
        """Return every field by name, for a pickle or a copy (`PL-HXNL`)."""

        return state_by_name(self)

    def __setstate__(self, state: object) -> None:
        """Restore every field through `__setattr__`'s checks.

        The constructor does not take the compensation terms or the squaring
        allowance, so each field is written by name instead. Every write
        passes through `__setattr__`, which makes the same check as for any
        other write. No field is checked against another, so the order of the
        writes does not matter.

        Raises:
            TypeError: `state` is not a dict holding exactly this validator's
                field names (`require_state_by_name`), or a value was not
                built as its field's type.
        """

        by_name = require_state_by_name(self, state, [item.name for item in fields(self)])

        for name, value in by_name.items():
            setattr(self, name, value)

    if not TYPE_CHECKING:  # pragma: no branch - TYPE_CHECKING is False at run time
        # The `__setattr__` below is hidden from `mypy` on purpose, as
        # `AlveolarCompartment.__setattr__` is. For a class that defines
        # `__setattr__`, `mypy` allows assignment to any attribute name, typed
        # by the method's `value` parameter. With the method visible, a
        # misspelt field name written in `src/` would pass `--strict` and then
        # fail at run time against the slots. With the method hidden, `mypy`
        # checks the dataclass's fields and their types as before. The method
        # is the run-time check for the callers that `mypy` does not check.
        # Its lines are checked by their tests rather than by `mypy`
        # (`PL-LBQY`, found at review).

        def __setattr__(self, name: str, value: object) -> None:
            """Write a total, a compensation term or the allowance, refusing an impossible value.

            Each total is stored in one place, its slot, and every write to a slot
            passes through this method. So the one check made here covers the
            constructor, `record_external_agent_transfer`, `reset`, `restore_state`,
            and a direct assignment that bypasses all of them, as
            `BreathingCircuit.__setattr__` explains (`PL-LBQY`, `PL-19Y0`).
            Nothing is written when a value is refused. The constructor makes no
            check of its own. No total is checked against another, so the order of
            the writes does not matter. Each total must be built as an
            `AgentAmount`, which is nonnegative and finite, so a sum that
            overflows to an infinity is refused where it is built, rather than
            carried into the accounting identity. Each compensation term must
            be built as an `AgentChange`, which may be negative but is finite.
            Otherwise the next sum that it corrects would not be finite
            either. The squaring allowance must be a `SquaringAllowance`,
            which is built only up to what a run of the supported length can
            reach (`core/rounding.py`).

            Raises:
                TypeError: a total was not built as an `AgentAmount`, a
                    compensation term was not built as an `AgentChange`, or the
                    squaring allowance was not built as a `SquaringAllowance`.
                    A bare `float` is refused whatever its value.
            """

            if name in _TOTALS:
                require_agent_amount(name, value)
            elif name == "squaring_allowance":
                require_squaring_allowance(value)
            elif name in _COMPENSATION_TERMS:
                require_agent_change(name, value)

            super().__setattr__(name, value)

    def record_external_agent_transfer(
        self, delivered_agent_l: float, exhausted_agent_l: float
    ) -> None:
        """Record agent entering and leaving the modeled system.

        Each transfer is added to its running total by `_compensated_sum`.
        The new totals and terms are all built before any is written, so a
        total refused here leaves the validator as it was.

        The two transfers are plain numbers, because published-data tests
        under `tests/reference/` call this method with a plain number. So the
        method builds each as an `AgentAmount` itself, as
        `BreathingCircuit.set_agent_amount` does.

        Raises:
            TypeError: a transfer is not an `int` or a `float`, or was built as
                another checked quantity, such as a `Fraction`.
            SimulationConfigurationError: a transfer, or the total it would
                make, is negative or not finite.
        """

        delivered_l = AgentAmount(delivered_agent_l, name="delivered_agent_l")
        exhausted_l = AgentAmount(exhausted_agent_l, name="exhausted_agent_l")

        delivered_total_l, delivered_compensation_l = _compensated_sum(
            self.delivered_agent_l, self.delivered_compensation_l, delivered_l
        )
        exhausted_total_l, exhausted_compensation_l = _compensated_sum(
            self.exhausted_agent_l, self.exhausted_compensation_l, exhausted_l
        )
        delivered_total = AgentAmount(delivered_total_l, name="delivered_agent_l")
        exhausted_total = AgentAmount(exhausted_total_l, name="exhausted_agent_l")
        delivered_compensation = AgentChange(delivered_compensation_l)
        exhausted_compensation = AgentChange(exhausted_compensation_l)

        self.delivered_agent_l = delivered_total
        self.exhausted_agent_l = exhausted_total
        self.delivered_compensation_l = delivered_compensation
        self.exhausted_compensation_l = exhausted_compensation

    def record_step_squarings(self, squarings: SquaringCount) -> None:
        """Widen the relative limit by what one step's squarings add to its rounding bound.

        A step calls this once, with the number of squarings its propagator
        took (`squarings_for` in `core/matrix_exponential.py`), before the
        step's accounting is checked. It adds `squaring_allowance(squarings)`
        to the `squaring_allowance` field, which `reset()` clears.

        A step of more than `MOST_STEP_SQUARINGS` squarings is outside what
        `MAXIMUM_SQUARING_ALLOWANCE` was derived for, so it is refused.

        Raises:
            TypeError: `squarings` was not built as a `SquaringCount`.
            SimulationConfigurationError: `squarings` is above
                `MOST_STEP_SQUARINGS` (`core/numerical_envelope.py`).
        """

        widening = squaring_allowance(squarings)

        if squarings > MOST_STEP_SQUARINGS:
            raise SimulationConfigurationError(
                f"a step's squarings must be at most {MOST_STEP_SQUARINGS}, the most that "
                f"the one-second step needs inside the numerical envelope, and {squarings} "
                'is not (docs/VERIFICATION.md, "The numerical envelope")'
            )

        self.squaring_allowance = SquaringAllowance(self.squaring_allowance + widening)

    @property
    def relative_limit(self) -> ShareOfAgentHandled:
        """The largest share of the agent handled that a step may leave unaccounted for and pass.

        It is `AGENT_ACCOUNTING_RELATIVE_TOLERANCE` plus the period's squaring
        allowance. `AGENT_ACCOUNTING_RELATIVE_TOLERANCE` gives the figures and
        the reason (`PL-TLKY`).
        """

        return ShareOfAgentHandled(
            AGENT_ACCOUNTING_RELATIVE_TOLERANCE + self.squaring_allowance, name="relative_limit"
        )

    def check_agent_accounting(
        self, currently_stored_agent_l: AgentAmount
    ) -> AgentSimulationValidationResult:
        """Calculate whether all delivered agent is accounted for.

        A step passes where the unaccounted agent is within
        `AGENT_ACCOUNTING_ABSOLUTE_TOLERANCE_L`, or its share of the agent
        handled is within `relative_limit`.

        Raises:
            TypeError: `currently_stored_agent_l` was not built as an
                `AgentAmount` (`core/agent_amount.py`), which checks that it
                is nonnegative and finite.
            SimulationConfigurationError: the two sides of the identity are so
                far apart that their difference, or its share of the agent
                handled, is not finite. Each total is a finite `AgentAmount`,
                so this needs an amount above 1e290 L, which no case holds.
        """

        require_agent_amount("currently_stored_agent_l", currently_stored_agent_l)

        unaccounted_agent_l = AgentChange(
            self.initial_agent_l
            + self.delivered_agent_l
            - self.exhausted_agent_l
            - currently_stored_agent_l,
            name="unaccounted_agent_l",
        )
        absolute_error_l = AgentAmount(abs(unaccounted_agent_l))

        accounting_scale_l = max(
            self.initial_agent_l + self.delivered_agent_l, MINIMUM_RELATIVE_SCALE_L
        )
        error_share = absolute_error_l / accounting_scale_l

        if not isfinite(error_share):
            raise SimulationConfigurationError(
                f"the unaccounted agent of {shown(absolute_error_l)} L is too large to state as "
                f"a share of the {shown(accounting_scale_l)} L of agent handled, so the "
                "accounting cannot be checked; an amount this large is far outside what any "
                "compartment can hold"
            )

        # Building the share cannot refuse it. The error is a checked amount, the
        # scale is at least MINIMUM_RELATIVE_SCALE_L, and a share that is not
        # finite was refused above. So no name is given, which no message could show.
        relative_error = ShareOfAgentHandled(error_share)
        relative_limit = self.relative_limit

        passes_validation = (
            absolute_error_l <= AGENT_ACCOUNTING_ABSOLUTE_TOLERANCE_L
            or relative_error <= relative_limit
        )

        return AgentSimulationValidationResult(
            initial_agent_l=self.initial_agent_l,
            delivered_agent_l=self.delivered_agent_l,
            exhausted_agent_l=self.exhausted_agent_l,
            currently_stored_agent_l=currently_stored_agent_l,
            unaccounted_agent_l=unaccounted_agent_l,
            absolute_error_l=absolute_error_l,
            relative_error=relative_error,
            relative_limit=relative_limit,
            passes_validation=passes_validation,
        )

    def require_valid_agent_accounting(
        self, currently_stored_agent_l: AgentAmount
    ) -> AgentSimulationValidationResult:
        """Halt the run if this validator's own accounting no longer balances.

        Raises `AgentSimulationValidationError` when the accounting identity
        is off by more than both limits: `AGENT_ACCOUNTING_ABSOLUTE_TOLERANCE_L`
        and `relative_limit`. Raises `TypeError` when
        `currently_stored_agent_l` was not built as an `AgentAmount`, and
        `SimulationConfigurationError` when the identity's difference is not
        finite (`check_agent_accounting`). Otherwise returns the passing check, which
        `AgentUptakeSystem.advance()` reports in `UptakeStepResult`.
        `check_agent_accounting()` does the same arithmetic without the halt,
        for a reader such as the accounting panel.

        The method takes the currently stored amount rather than a completed
        `AgentSimulationValidationResult`. That way, the period it judges is
        always this validator's own. The earlier signature accepted another
        validator's result and silently let it pass. It would also have named
        that other period's totals in the halt message (`PL-X204`).

        The one caller, `AgentUptakeSystem.advance()`, rolls the step back on
        this error. So the error message presents the failing totals as the
        rejected step's totals, and the error carries the failing check as
        `check`. The run's own accounting no longer holds those totals after
        the rollback, so the interface reads them from the error (`PL-HF4B`).
        """

        check = self.check_agent_accounting(currently_stored_agent_l)

        if check.passes_validation:
            return check

        raise AgentSimulationValidationError(
            "Agent accounting validation failed, so the step was rejected and rolled back. "
            "The rejected step's totals: "
            f"unaccounted={check.unaccounted_agent_l:.6e} L, "
            f"absolute_error={check.absolute_error_l:.6e} L, "
            f"relative_error={check.relative_error:.6e} "
            f"against a relative limit of {check.relative_limit:.6e}, "
            f"initial={check.initial_agent_l:.6e} L, "
            f"delivered={check.delivered_agent_l:.6e} L, "
            f"exhausted={check.exhausted_agent_l:.6e} L, "
            "currently_stored="
            f"{check.currently_stored_agent_l:.6e} L",
            check=check,
        )

    @property
    def compensation(self) -> TotalsCompensation:
        """The two totals' compensation terms and the squaring allowance, as they now are."""

        return TotalsCompensation(
            delivered_l=self.delivered_compensation_l,
            exhausted_l=self.exhausted_compensation_l,
            squaring_allowance=self.squaring_allowance,
        )

    def capture_state(self) -> AgentSimulationValidatorState:
        """Record run state so a failed step can be rolled back."""

        return AgentSimulationValidatorState(
            initial_agent_l=self.initial_agent_l,
            delivered_agent_l=self.delivered_agent_l,
            exhausted_agent_l=self.exhausted_agent_l,
            delivered_compensation_l=self.delivered_compensation_l,
            exhausted_compensation_l=self.exhausted_compensation_l,
            squaring_allowance=self.squaring_allowance,
        )

    def restore_state(self, state: AgentSimulationValidatorState) -> None:
        """Restore run state previously captured by `capture_state()`.

        The fields are assigned through `__setattr__`, which cannot refuse a
        state that `capture_state()` produced. Each total passed the same check
        when it was written, and no total is checked against anything else that
        could have changed since. So rolling back cannot itself raise an error.
        See `BreathingCircuit.restore_state()`.
        """

        self.initial_agent_l = state.initial_agent_l
        self.delivered_agent_l = state.delivered_agent_l
        self.exhausted_agent_l = state.exhausted_agent_l
        self.delivered_compensation_l = state.delivered_compensation_l
        self.exhausted_compensation_l = state.exhausted_compensation_l
        self.squaring_allowance = state.squaring_allowance

    def reset(self, initial_agent_l: AgentAmount = NO_AGENT_L) -> None:
        """Begin a new accounting period, anchored at the agent the system holds.

        Raises:
            TypeError: `initial_agent_l` was not built as an `AgentAmount`
                (`core/agent_amount.py`). The write checks it in
                `__setattr__` before either other total is cleared, so
                nothing changes when the value is refused.
        """

        self.initial_agent_l = initial_agent_l
        self.delivered_agent_l = NO_AGENT_L
        self.exhausted_agent_l = NO_AGENT_L
        self.delivered_compensation_l = NO_CHANGE_L
        self.exhausted_compensation_l = NO_CHANGE_L
        self.squaring_allowance = SquaringAllowance(0.0)


def rejected_check(error: AgentSimulationValidationError) -> AgentSimulationValidationResult | None:
    """Return the failing check that an accounting error carries, or None where it carries none.

    `AgentSimulationValidationError` holds its check as `object`, because
    `core/exceptions.py` imports nothing from the core. This function gives the
    check back its type, for the interface that shows it (`PL-HF4B`).

    Args:
        error: The error that `require_valid_agent_accounting` raised.

    Returns:
        The rejected step's check, or None.

    Raises:
        TypeError: If the error carries something other than a check, which
            no code in this package does.
    """

    check = error.check

    if check is None or isinstance(check, AgentSimulationValidationResult):
        return check

    raise TypeError(
        f"an AgentSimulationValidationError carries {type(check).__name__}, but its check "
        "must be an AgentSimulationValidationResult or None"
    )
