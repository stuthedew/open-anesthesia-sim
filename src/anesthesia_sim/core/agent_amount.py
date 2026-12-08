"""An amount of agent, a change in one, and the limit a compartment's capacity puts on it.

The model counts agent as a volume of vapor, in liters at 20 °C and one
standard atmosphere (`docs/MODEL.md` § "Units and symbols"). An amount held in
a compartment or summed over several is an `AgentAmount`, which cannot be
negative and cannot be a NaN or an infinity. That is all that an amount is on
its own. How much one compartment can hold is its capacity, the amount it would
hold at a partial pressure of one atmosphere. That limit is a relation between
two of the compartment's fields, so each compartment checks it whenever either
field is written, through the guards at the end of this module, and the type
does not (`.claude/rules/core-domain.md` § "Where it stops"). The guards were in
`core/validation.py` until the amount became a type. They moved here because
the type is built on that module's sign-and-finiteness guards, so that module
cannot import the type.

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
from anesthesia_sim.core.exceptions import SimulationConfigurationError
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


CAPACITY_SECTION = "How much agent each compartment holds"
"""The section of `docs/MODEL.md` that defines each compartment's capacity.

Every refusal below of an agent amount that does not fit its compartment's
capacity cites this section, whichever compartment refused it.
"""


def require_room_for_the_agent_held(
    name: str, value: float, capacity_l: float, agent_amount_l: AgentAmount, compartment: str
) -> None:
    """Refuse a volume or partition coefficient too small for the agent its compartment holds.

    A compartment's partial pressure is the amount of agent it holds divided by
    its capacity. Its capacity is the amount of agent it would hold at a
    partial pressure of one atmosphere. The capacity is the compartment's
    volume, multiplied by its partition coefficient when the compartment is
    blood or tissue (`docs/MODEL.md` § "How much agent each compartment holds" gives the
    tissue's). With the amount fixed, shrinking either factor raises the
    partial pressure. Once the capacity is less than the amount held, the
    partial pressure is above one atmosphere. Each compartment rejects an
    amount written above its capacity. Until `PL-19Y0`, nothing rejected the
    converse. An alveolar volume of 1e-6 L, written while the compartment held
    0.098 L of sevoflurane, was accepted. The next step began from an alveolar
    partial pressure near 98,000 atmospheres. It ended with every fraction
    plausible and wrong, and with the accounting passing: inspired read 6.71%
    where an ordinary step reads 5.81% (`PL-544D`, found at review; measured
    2026-10-17). So the alveolar compartment, the venous pool and each tissue
    group call this function whenever either factor is written. They pass the
    capacity that writing `value` would leave, which only the caller knows how
    to compute. The breathing circuit calls it when
    `BreathingCircuit.set_circuit_volume` changes the volume (`PL-84G1`).

    Raises:
        SimulationConfigurationError: `agent_amount_l` is above `capacity_l`.
            The message names the value written, the agent held, and the room
            the value would leave for it.
    """

    if agent_amount_l > capacity_l:
        raise SimulationConfigurationError(
            f"{name} of {shown(value)} is too small for the {agent_amount_l!r} L of agent "
            f"the {compartment} holds: it would leave room for {capacity_l!r} L at a "
            f'partial pressure of one atmosphere (docs/MODEL.md, "{CAPACITY_SECTION}")'
        )


def require_within_the_capacity(
    name: str, agent_amount_l: AgentAmount, capacity_l: float, compartment: str
) -> None:
    """Refuse an agent amount larger than the capacity of the compartment it is written to.

    This guard is the converse of `require_room_for_the_agent_held`, seen from the
    amount's side. That guard refuses a volume or a partition coefficient that is
    written too small for the amount already held. This guard refuses an amount that
    is written too large for the capacity. Either way the partial pressure would be
    above one atmosphere. Both guards name the value, the capacity and the
    same `docs/MODEL.md` section, so the single relation is refused in the same terms from
    either side (`PL-XVCV`).
    The amount was built as an `AgentAmount`, which checked that it is
    nonnegative and finite (`core/agent_amount.py`).

    Raises:
        SimulationConfigurationError: `agent_amount_l` is above `capacity_l`.
    """

    if agent_amount_l > capacity_l:
        raise SimulationConfigurationError(
            f"{name} of {shown(agent_amount_l)} L is more than the {capacity_l!r} L the "
            f"{compartment} holds at a partial pressure of one atmosphere "
            f'(docs/MODEL.md, "{CAPACITY_SECTION}")'
        )


def require_a_capacity_with_room_for_the_agent(
    name: str,
    value: float,
    volume_l: float,
    capacity_per_litre: float,
    agent_amount_l: AgentAmount | None,
    compartment: str,
) -> None:
    """Refuse a volume or partition coefficient that leaves a blood or tissue capacity too small.

    A blood or tissue compartment's capacity is its volume times its partition
    coefficient. The venous pool and each tissue group call this function
    whenever either factor is written, so the product and the check are coded
    in one place (`PL-VWXL`). `value` is the factor being written, and `name`
    is its name. Until `PL-QX2G` this function also refused a capacity that was
    zero or not finite. Both factors are now built only inside the numerical
    envelope (`core/numerical_envelope.py`), so the product is always positive
    and finite.

    `agent_amount_l` is `None` while the compartment holds no amount yet. The
    constructor, a copy and a pickle all write the amount last. So the first
    writes of the volume and the coefficient have no agent to make room for.

    Raises:
        SimulationConfigurationError: the capacity is less than
            `agent_amount_l` (`require_room_for_the_agent_held`).
    """

    if agent_amount_l is not None:
        require_room_for_the_agent_held(
            name, value, volume_l * capacity_per_litre, agent_amount_l, compartment
        )
