"""An amount of agent, and a change in one.

The model counts agent as a volume of vapor, in liters at 20 °C and one
standard atmosphere (`docs/MODEL.md` § "Units and symbols"). An amount held in
a compartment or summed over several is an `AgentAmount`, which cannot be
negative and cannot be a NaN or an infinity. That is all that an amount is on
its own. How much one compartment can hold is its capacity, the amount it would
hold at a partial pressure of one atmosphere. That limit is a relation between
two of the compartment's fields, so each compartment checks it whenever either
field is written, through the guards in `core/agent_capacity.py`, and the type
does not (`.claude/rules/core-domain.md` § "Where it stops").

A change in an amount, such as what a tissue group's own `advance` takes up
or gives back, is an `AgentChange`. It may be negative, so it is checked only
for being finite.

Before `PL-LHCL` step (e), each compartment checked a bare amount's sign and
finiteness by hand when the amount was written, and the records that capture
a compartment's state checked nothing. A `TissueGroupState` could be built
holding NaN or a negative amount. Each state record now takes an
`AgentAmount`, so a value that reaches one has been checked.
"""

from __future__ import annotations

from anesthesia_sim.core.checked_number import (
    CheckedQuantity,
    negative_zero_as_zero,
    require_not_another_quantity,
    shown,
)
from anesthesia_sim.core.validation import require_finite, require_nonnegative_finite


class AgentAmount(float, CheckedQuantity):
    """An amount of agent vapor, in liters, checked to be nonnegative and finite when built.

    It compares and computes as the `float` it was built from. A sum or a
    difference of amounts is a plain `float`, which carries no proof, so a
    total is built as an `AgentAmount` again where it is returned. `name` is
    what an error message calls the value, as it is for `CompartmentVolume`
    (`core/numerical_envelope.py`).

    Raises:
        TypeError: the amount was built as another checked quantity, such as a
            `Fraction` or a volume, which is a swapped argument. Also raised
            when it is not an `int` or a `float`, or is a `bool`
            (`core/checked_number.py`).
        SimulationConfigurationError: the amount is negative or not finite.
    """

    __slots__ = ()

    def __new__(cls, amount_l: float, *, name: str = "agent_amount_l") -> AgentAmount:
        require_not_another_quantity(name, amount_l, cls)
        require_nonnegative_finite(name, amount_l)

        return super().__new__(cls, negative_zero_as_zero(amount_l))


class AgentChange(float, CheckedQuantity):
    """A change in an amount of agent, in liters, checked to be finite when built.

    A positive change is agent gained and a negative one agent lost. It
    compares and computes as a `float`, and `name` works as it does for
    `AgentAmount`.

    Raises:
        TypeError: the change was built as another checked quantity, including
            an `AgentAmount`, or is not an `int` or a `float`, or is a `bool`.
        SimulationConfigurationError: the change is not finite.
    """

    __slots__ = ()

    def __new__(cls, change_l: float, *, name: str = "agent_change_l") -> AgentChange:
        require_not_another_quantity(name, change_l, cls)
        require_finite(name, change_l)

        return super().__new__(cls, negative_zero_as_zero(change_l))


def _require_built(name: str, value: object, amount_type: type[CheckedQuantity]) -> None:
    """Refuse a value that was not built as `amount_type`, naming what to do instead.

    It does what `_require_built` in `core/numerical_envelope.py` does, for the
    types in this module.
    """

    if isinstance(value, amount_type):
        return

    require_not_another_quantity(name, value, amount_type)

    raise TypeError(
        f"{name} of {shown(value)} was not built as {amount_type.__name__}, it is "
        f"{type(value).__name__}: build it as {amount_type.__name__}(...) where it is "
        "computed, which checks it once (core/agent_amount.py)"
    )


def require_agent_amount(name: str, amount_l: object) -> None:
    """Require an amount that was built as an `AgentAmount`, and so checked.

    It is the run-time check of the type, for the callers that `mypy` does not
    check, as `require_compartment_volume` is for a volume. It runs wherever
    an amount is stored: each compartment's `__setattr__`, each state record
    that holds an amount, the accounting's totals and the records that report
    them (`core/agent_simulation_validation.py`), and the fresh gas exchange
    (`core/circuit.py`).

    Raises:
        TypeError: `amount_l` is not an `AgentAmount`. A bare `float` is
            refused too, whatever its value.
    """

    _require_built(name, amount_l, AgentAmount)


def require_agent_change(name: str, change_l: object) -> None:
    """Require a change that was built as an `AgentChange`, and so checked.

    It runs wherever a change is stored: `UptakeStepResult` in
    `core/uptake_system.py`, and the compensation terms of the accounting's
    running totals and the unaccounted agent of its check
    (`core/agent_simulation_validation.py`).

    Raises:
        TypeError: `change_l` is not an `AgentChange`. A bare `float` is
            refused too, whatever its value.
    """

    _require_built(name, change_l, AgentChange)
