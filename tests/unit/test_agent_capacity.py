"""Test a compartment's capacity for agent, and the guards that hold an amount within it.

A capacity is the amount of agent a compartment holds at a partial pressure of
one atmosphere (`docs/MODEL.md` § "How much agent each compartment holds"). It
is built only from the compartment's volume and, for the venous pool and a
tissue group, a partition coefficient (`core/agent_capacity.py`). These tests
check what it is built from, that a copy or a pickle rebuilds it from its
factors, and that each compartment's fraction is built as a checked
`Fraction` from its amount and its capacity.
"""

import copy
import pickle
from math import inf, nextafter

import pytest

from anesthesia_sim.core.agent_amount import AgentAmount
from anesthesia_sim.core.agent_capacity import (
    GAS_PHASE_COEFFICIENT,
    AgentCapacity,
    require_held_within_input_ceiling,
)
from anesthesia_sim.core.concentration import Fraction
from anesthesia_sim.core.exceptions import SimulationConfigurationError
from anesthesia_sim.core.numerical_envelope import (
    MAXIMUM_PARTITION_COEFFICIENT,
    MAXIMUM_VOLUME_L,
    MINIMUM_PARTITION_COEFFICIENT,
    MINIMUM_VOLUME_L,
    CompartmentVolume,
    PartitionCoefficient,
)
from anesthesia_sim.core.supported_ranges import MAXIMUM_INPUT_FRACTION
from anesthesia_sim.core.uptake_system import AgentUptakeSystem


def test_a_gas_phase_holds_its_volume_and_blood_or_tissue_its_volume_times_its_coefficient() -> (
    None
):
    """The two forms of `docs/MODEL.md` § "How much agent each compartment holds".

    Each factor is exact in binary, so each product is exact. Arithmetic on a
    capacity gives a plain `float`, which does not show that any check ran.
    """

    gas = AgentCapacity(CompartmentVolume(2.5), GAS_PHASE_COEFFICIENT)
    tissue = AgentCapacity(CompartmentVolume(6.0), PartitionCoefficient(0.25))

    assert type(gas) is AgentCapacity
    assert gas == 2.5
    assert tissue == 1.5
    assert type(tissue * 0.5) is float


@pytest.mark.parametrize(
    ("volume_l", "coefficient"),
    [
        (MINIMUM_VOLUME_L, MINIMUM_PARTITION_COEFFICIENT),
        (MINIMUM_VOLUME_L, 1.0),
        (MAXIMUM_VOLUME_L, 1.0),
        (MAXIMUM_VOLUME_L, MAXIMUM_PARTITION_COEFFICIENT),
    ],
    ids=["smallest", "smallest-gas", "largest-gas", "largest"],
)
def test_a_capacity_at_each_end_of_its_range_is_rebuilt_exactly_by_a_copy_and_a_pickle(
    volume_l: float, coefficient: float
) -> None:
    """A capacity from 1e-5 L to 1e8 L comes back as the same type and number, at every protocol.

    The ends are the products of the numerical envelope's own ends. A capacity
    below 1e-2 L or above 1e4 L is outside the volume's range, so it could not
    be rebuilt as a gas phase from its number. It is rebuilt from the factors
    it keeps.
    """

    capacity = AgentCapacity(CompartmentVolume(volume_l), PartitionCoefficient(coefficient))
    rebuilt = [copy.copy(capacity), copy.deepcopy(capacity)] + [
        pickle.loads(pickle.dumps(capacity, protocol=protocol))
        for protocol in range(pickle.HIGHEST_PROTOCOL + 1)
    ]

    for each in rebuilt:
        assert type(each) is AgentCapacity
        assert each == capacity
        assert each.__reduce__() == capacity.__reduce__()


@pytest.mark.parametrize(
    ("volume_l", "coefficient", "refused"),
    [
        (
            2.0,
            GAS_PHASE_COEFFICIENT,
            "volume_l of 2.0 was not built as CompartmentVolume, it is float: build it as "
            "CompartmentVolume(...) where it is set, which checks it against the numerical "
            'envelope once (docs/VERIFICATION.md, "The numerical envelope")',
        ),
        (
            CompartmentVolume(2.0),
            3.0,
            "coefficient of 3.0 was not built as PartitionCoefficient, it is float: "
            "build it as PartitionCoefficient(...) where it is set, which checks it against the "
            'numerical envelope once (docs/VERIFICATION.md, "The numerical envelope")',
        ),
        (
            PartitionCoefficient(2.0),
            CompartmentVolume(3.0),
            "volume_l of 2.0 was built as PartitionCoefficient, which is not CompartmentVolume: "
            "it is another quantity, so build CompartmentVolume from the value that volume_l "
            "should hold, not from this one (core/checked_number.py)",
        ),
        (
            CompartmentVolume(2.0),
            CompartmentVolume(3.0),
            "coefficient of 3.0 was built as CompartmentVolume, which is not "
            "PartitionCoefficient: it is another quantity, so build PartitionCoefficient from "
            "the value that coefficient should hold, not from this one "
            "(core/checked_number.py)",
        ),
    ],
    ids=["bare-volume", "bare-coefficient", "swapped", "two-volumes"],
)
def test_a_capacity_is_built_from_a_volume_and_a_coefficient_and_nothing_else(
    volume_l: object, coefficient: object, refused: str
) -> None:
    """A bare number, a swapped pair and two volumes are each refused, naming the factor.

    No call builds a capacity from one bare number, so every capacity is the
    product of factors that the numerical envelope checked.
    """

    with pytest.raises(TypeError) as raised:
        AgentCapacity(volume_l, coefficient)  # type: ignore[arg-type]

    assert str(raised.value) == refused


def test_each_compartment_s_capacity_and_fraction_are_checked_types() -> None:
    """The venous pool and each tissue group return a capacity, and every part a `Fraction`.

    Each fraction is the amount held divided by the capacity, and it carries
    the compartment's name, so a refusal names the part that failed.
    """

    system = AgentUptakeSystem.default()

    for _ in range(30):
        system.advance()

    patient = system.patient
    holders = [patient.venous_blood, *patient.tissues]

    for holder in holders:
        assert type(holder.capacity_l) is AgentCapacity
        assert type(holder.partial_pressure_fraction) is Fraction
        assert holder.partial_pressure_fraction == holder.agent_amount_l / holder.capacity_l

    for tissue in patient.tissues:
        assert type(tissue.venous_outflow_partial_pressure_fraction) is Fraction

    assert type(system.alveoli.partial_pressure_fraction) is Fraction
    assert type(patient.mixed_venous_partial_pressure_fraction) is Fraction


def test_a_compartment_full_to_its_capacity_reads_a_fraction_of_exactly_one() -> None:
    """An amount at the capacity is a partial pressure of one atmosphere, which a `Fraction` takes.

    An amount is refused above the capacity, and a quotient of two floats
    with the first no larger than the second is at most 1. So no amount a
    compartment holds gives a fraction that `Fraction` refuses. The amount is
    built from the capacity's number, because a capacity is another quantity.
    """

    tissue = AgentUptakeSystem.default().patient.tissues[0]
    tissue.agent_amount_l = AgentAmount(float(tissue.capacity_l))

    assert tissue.partial_pressure_fraction == 1.0


@pytest.mark.parametrize("volume_l", [0.01, 0.2, 3.7, 6.0, 1e4])
def test_an_amount_set_at_the_input_ceiling_is_accepted_and_one_more_is_not(
    volume_l: float,
) -> None:
    """The opening check compares amounts, so a fraction set at the ceiling passes (`PL-9B1M`).

    A compartment stores an amount and divides it by its capacity to report a
    fraction. So a fraction set to 0.99 can read back one unit in the last place
    higher. The check compares the amount with the capacity times the ceiling,
    which is the same product that the setter stores. The next float above that
    amount is refused. The error message quotes the fraction that the
    compartment holds, and gives the limit as 0.99 of the ambient pressure.
    """

    capacity_l = AgentCapacity(CompartmentVolume(volume_l), GAS_PHASE_COEFFICIENT)
    at_the_ceiling = capacity_l * MAXIMUM_INPUT_FRACTION
    require_held_within_input_ceiling("venous pool", AgentAmount(at_the_ceiling), capacity_l)

    with pytest.raises(SimulationConfigurationError) as raised:
        require_held_within_input_ceiling(
            "venous pool", AgentAmount(nextafter(at_the_ceiling, inf)), capacity_l
        )

    message = str(raised.value)
    assert message.startswith("venous pool of 0.99"), message
    assert "is above 0.99 of the ambient pressure" in message, message
