"""A compartment's capacity for agent, and the limits it puts on the amount the compartment holds.

A compartment's capacity is the amount of agent it would hold at a partial
pressure of one atmosphere, in liters of vapor (`docs/MODEL.md` § "How much
agent each compartment holds"). A gas phase, the breathing circuit or the
alveolar gas, holds its own volume. The venous pool holds its volume times the
blood:gas partition coefficient, and a tissue group its volume times its
tissue:gas coefficient. A compartment's partial-pressure fraction is the amount
it holds divided by its capacity.

A capacity is an `AgentCapacity`, which is built only from the compartment's
volume and its coefficient. A gas phase's coefficient is `GAS_PHASE_COEFFICIENT`,
which is 1. The amount a compartment holds must not be more than its capacity.
That limit relates two of the compartment's fields, so each compartment checks
it whenever either field is written, through the guards in this module, and
neither type checks it alone (`.claude/rules/core-domain.md` § "Where it
stops").

The input ceiling's guard on the amount held,
`require_held_within_input_ceiling`, is here rather than in
`core/supported_ranges.py` with the other input checks, because it takes a
capacity. `core/matrix_exponential.py` imports `core/supported_ranges.py`, and
`core/numerical_envelope.py`, which this module imports, imports
`core/matrix_exponential.py`. So `core/supported_ranges.py` cannot import this
module.
"""

from __future__ import annotations

from collections.abc import Callable

from anesthesia_sim.core.agent_amount import AgentAmount
from anesthesia_sim.core.checked_number import CheckedQuantity, shown
from anesthesia_sim.core.exceptions import SimulationConfigurationError
from anesthesia_sim.core.numerical_envelope import (
    CompartmentVolume,
    PartitionCoefficient,
    require_coefficient,
    require_compartment_volume,
)
from anesthesia_sim.core.supported_ranges import MAXIMUM_INPUT_FRACTION, above_the_input_ceiling

GAS_PHASE_COEFFICIENT = PartitionCoefficient(1.0, name="gas_phase_partition_coefficient")
"""The partition coefficient of a gas phase, the breathing circuit or the alveolar gas.

A gas phase holds the agent as gas, so the ratio of its concentration to the
gas's is 1 and its capacity is its volume (`docs/MODEL.md` § "How much agent
each compartment holds"). A volume times 1 is that volume exactly, so the
capacity holds the same number as the volume.
"""


class AgentCapacity(float, CheckedQuantity):
    """A compartment's capacity for agent, in liters, built only from its volume and coefficient.

    The capacity is the amount of agent vapor that the compartment holds at a
    partial pressure of one atmosphere: its volume times its partition
    coefficient. Both factors are checked types, built only inside the
    numerical envelope (`core/numerical_envelope.py`). So the capacity lies
    between 1e-5 L and 1e8 L, and it has no check of its own. It compares and
    computes as a `float`, and a product or quotient of it is a plain `float`.

    The capacity keeps the two factors it was built from, and a pickle or a
    copy rebuilds it from them through this constructor, which checks them
    again. It cannot be rebuilt from its number alone. A capacity below 1e-2 L
    or above 1e4 L lies outside the volume's own range, so it cannot be
    rebuilt as a gas phase, and its number has no split into a volume and a
    coefficient whose product is that number exactly. The factors are private,
    and only this constructor writes them.

    Raises:
        TypeError: `volume_l` was not built as a `CompartmentVolume`, or
            `coefficient` as a `PartitionCoefficient`. A bare `float`
            is refused for either, whatever its value.
    """

    __slots__ = ("_volume_l", "_coefficient")

    _volume_l: CompartmentVolume
    _coefficient: PartitionCoefficient

    def __new__(
        cls, volume_l: CompartmentVolume, coefficient: PartitionCoefficient
    ) -> AgentCapacity:
        require_compartment_volume("volume_l", volume_l)
        require_coefficient("coefficient", coefficient)

        capacity = super().__new__(cls, volume_l * coefficient)
        capacity._volume_l = volume_l
        capacity._coefficient = coefficient

        return capacity

    def __reduce__(
        self,
    ) -> tuple[
        Callable[[CompartmentVolume, PartitionCoefficient], AgentCapacity],
        tuple[CompartmentVolume, PartitionCoefficient],
    ]:
        """Rebuild the capacity from its two factors, through this constructor."""

        return (AgentCapacity, (self._volume_l, self._coefficient))


CAPACITY_SECTION = "How much agent each compartment holds"
"""The section of `docs/MODEL.md` that defines each compartment's capacity.

Every refusal below of an agent amount that does not fit its compartment's
capacity cites this section, whichever compartment refused it.
"""


def require_room_for_the_agent_held(
    name: str,
    value: CompartmentVolume | PartitionCoefficient,
    capacity_l: AgentCapacity,
    agent_amount_l: AgentAmount,
    compartment: str,
) -> None:
    """Refuse a volume or partition coefficient too small for the agent its compartment holds.

    A compartment's partial pressure is the amount of agent it holds divided by
    its capacity. With the amount fixed, shrinking the volume or the
    coefficient shrinks the capacity and raises the partial pressure. Once the
    capacity is less than the amount held, the partial pressure is above one
    atmosphere. Each compartment refuses an amount written above its capacity.
    Until `PL-19Y0`, nothing refused the converse. An alveolar volume of
    1e-6 L, written while the compartment held 0.098 L of sevoflurane, was
    accepted. The next step began from an alveolar partial pressure near
    98,000 atmospheres. It ended with every fraction plausible and wrong, and
    with the accounting passing: inspired read 6.71% where an ordinary step
    reads 5.81% (`PL-544D`, found at review; measured 2026-10-17). So the
    alveolar compartment, the venous pool and each tissue group call this
    function whenever either factor is written. They pass the capacity that
    writing `value` would leave, which only the caller knows how to build. The
    breathing circuit calls it when `BreathingCircuit.set_circuit_volume`
    changes the volume (`PL-84G1`).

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
    name: str, agent_amount_l: AgentAmount, capacity_l: AgentCapacity, compartment: str
) -> None:
    """Refuse an agent amount larger than the capacity of the compartment it is written to.

    This guard is the converse of `require_room_for_the_agent_held`, seen from
    the amount's side. That guard refuses a volume or a partition coefficient
    that is written too small for the amount already held. This guard refuses
    an amount that is written too large for the capacity. Either way the
    partial pressure would be above one atmosphere. Both guards name the
    value, the capacity and the same `docs/MODEL.md` section, so the single
    relation is refused in the same terms from either side (`PL-XVCV`). The
    amount was built as an `AgentAmount`, which checked that it is nonnegative
    and finite (`core/agent_amount.py`).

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
    value: CompartmentVolume | PartitionCoefficient,
    volume_l: CompartmentVolume,
    coefficient: PartitionCoefficient,
    agent_amount_l: AgentAmount | None,
    compartment: str,
) -> None:
    """Refuse a volume or partition coefficient that leaves a blood or tissue capacity too small.

    The venous pool and each tissue group call this function whenever their
    volume or their coefficient is written, so the capacity is built and
    checked in one place (`PL-VWXL`). `value` is the factor being written, and
    `name` is its name. `volume_l` and `coefficient` are the two
    factors the capacity would have once `value` is written.

    `agent_amount_l` is `None` while the compartment holds no amount yet. The
    constructor, a copy and a pickle all write the amount last. So the first
    writes of the volume and the coefficient have no agent to make room for.

    Raises:
        TypeError: `volume_l` was not built as a `CompartmentVolume`, or
            `coefficient` as a `PartitionCoefficient`
            (`AgentCapacity`).
        SimulationConfigurationError: the capacity is less than
            `agent_amount_l` (`require_room_for_the_agent_held`).
    """

    if agent_amount_l is not None:
        require_room_for_the_agent_held(
            name, value, AgentCapacity(volume_l, coefficient), agent_amount_l, compartment
        )


def require_held_within_input_ceiling(
    name: str, held_l: AgentAmount, capacity_l: AgentCapacity
) -> None:
    """Refuse a compartment that holds more agent than it would at the input ceiling.

    A compartment that stores an amount of agent derives its fraction by
    dividing that amount by its capacity. The fraction it was set to is not
    stored, and the division does not always return it. A venous pool set to
    0.99 read back as 0.9900000000000001 in the envelope sweep (`PL-9B1M`). So
    the amount is compared with the amount at the ceiling, computed as the
    setter computes an amount, capacity times fraction. A fraction set at or
    below the ceiling then always passes, because a product of floats does not
    decrease when one factor grows. The ceiling and the refusal's wording are
    `require_within_input_ceiling`'s, in `core/supported_ranges.py`.

    Raises:
        SimulationConfigurationError: `held_l` is more than `capacity_l` times
            `MAXIMUM_INPUT_FRACTION`. The message quotes the fraction held.
    """

    if held_l > capacity_l * MAXIMUM_INPUT_FRACTION:
        raise above_the_input_ceiling(
            name, shown(held_l / capacity_l), f"{MAXIMUM_INPUT_FRACTION:g}"
        )
