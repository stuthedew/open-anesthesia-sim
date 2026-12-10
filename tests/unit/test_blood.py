import copy
import pickle
import re
from dataclasses import astuple, replace
from math import exp, inf, nan, nextafter
from typing import Final

import pytest

from anesthesia_sim.core.agent_amount import AgentAmount
from anesthesia_sim.core.blood import VenousBloodCompartment
from anesthesia_sim.core.concentration import Fraction
from anesthesia_sim.core.exceptions import SimulationConfigurationError
from anesthesia_sim.core.numerical_envelope import CompartmentVolume, PartitionCoefficient
from anesthesia_sim.core.parameters import load_reference_adult_parameters
from anesthesia_sim.core.supported_ranges import (
    MAXIMUM_ELAPSED_SIMULATION_TIME_S,
    CardiacOutput,
    TimeStep,
)
from anesthesia_sim.core.uptake_system import AgentUptakeSystem

CARDIAC_OUTPUT_L_MIN = CardiacOutput(5.0)
"""The cardiac output, in L/min, at which these tests mix the pool, unless a test says otherwise.

The pool's blood flow is the whole cardiac output. The pool stores no flow
(`PL-HQF5`), so each closed form takes the cardiac output as an argument
(`PL-GKG4`).
"""


def _build_venous_blood() -> VenousBloodCompartment:
    return VenousBloodCompartment(
        volume_l=CompartmentVolume(1.0), blood_gas_partition_coefficient=PartitionCoefficient(0.65)
    )


def test_rejects_agent_amount_above_venous_blood_capacity() -> None:
    with pytest.raises(
        SimulationConfigurationError,
        match=(
            r"^venous agent_amount_l of 0.66 L is more than the 0.65 L the venous blood holds "
            r"at a partial pressure of one atmosphere \(docs/MODEL.md, "
            r'"How much agent each compartment holds"\)$'
        ),
    ):
        VenousBloodCompartment(
            volume_l=CompartmentVolume(1.0),
            blood_gas_partition_coefficient=PartitionCoefficient(0.65),
            agent_amount_l=AgentAmount(0.66),
        )


NOT_BUILT_AS_AN_AMOUNT = (
    r"^venous agent_amount_l of {value} was not built as AgentAmount, it is float: build it as "
    r"AgentAmount\(\.\.\.\) where it is computed, which checks it once \(core/agent_amount\.py\)$"
)
"""The refusal of a bare number written as the amount, whatever its value.

An amount is built as an `AgentAmount`, which refuses a negative or
non-finite amount itself (`tests/unit/test_agent_amount.py`).
"""

TOO_SMALL_FOR_THE_AGENT_HELD = (
    r"^venous {field} of {value} is too small for the 0.325 L of agent the venous blood holds: it "
    r"would leave room for {room} L at a partial pressure of one atmosphere "
    r'\(docs/MODEL.md, "How much agent each compartment holds"\)$'
)


@pytest.mark.parametrize(
    ("field", "value", "error", "message"),
    [
        pytest.param(
            "volume_l",
            0.0,
            TypeError,
            "^venous volume_l of 0.0 was not built as CompartmentVolume, it is float",
            id="zero-volume",
        ),
        pytest.param(
            "volume_l",
            nan,
            TypeError,
            "^venous volume_l of nan was not built as CompartmentVolume, it is float",
            id="nan-volume",
        ),
        pytest.param(
            "volume_l",
            "1",
            TypeError,
            "^venous volume_l of '1' was not built as CompartmentVolume, it is str",
            id="str-volume",
        ),
        pytest.param(
            "volume_l",
            CompartmentVolume(0.4),
            SimulationConfigurationError,
            TOO_SMALL_FOR_THE_AGENT_HELD.format(field="volume_l", value="0.4", room="0.26"),
            id="volume-under-the-agent-held",
        ),
        pytest.param(
            "blood_gas_partition_coefficient",
            -0.65,
            TypeError,
            "^venous blood_gas_partition_coefficient of -0.65 was not built as "
            "PartitionCoefficient, it is float",
            id="negative-blood-gas-coefficient",
        ),
        pytest.param(
            "blood_gas_partition_coefficient",
            PartitionCoefficient(0.65),
            SimulationConfigurationError,
            r"^the venous pool's blood:gas partition coefficient of 0.65 cannot be written "
            r"again, as 0.65, once the pool is built",
            id="blood-gas-coefficient-rewritten",
        ),
        pytest.param(
            "blood_flow_l_min",
            5.0,
            AttributeError,
            "^'VenousBloodCompartment' object has no attribute 'blood_flow_l_min'",
            id="blood-flow-is-no-field",
        ),
        pytest.param(
            "agent_amount_l",
            AgentAmount(0.65 * 1.0000001),
            SimulationConfigurationError,
            rf"^venous agent_amount_l of {re.escape(repr(0.65 * 1.0000001))} L is more than the "
            r"0.65 L the venous blood holds at a partial pressure of one atmosphere "
            r'\(docs/MODEL.md, "How much agent each compartment holds"\)$',
            id="amount-past-capacity",
        ),
        pytest.param(
            "agent_amount_l",
            -0.1,
            TypeError,
            NOT_BUILT_AS_AN_AMOUNT.format(value=r"\-0\.1"),
            id="negative-amount",
        ),
        pytest.param(
            "agent_amount_l",
            nan,
            TypeError,
            NOT_BUILT_AS_AN_AMOUNT.format(value="nan"),
            id="nan-amount",
        ),
        pytest.param(
            "volume",
            1.0,
            AttributeError,
            "^'VenousBloodCompartment' object has no attribute 'volume'",
            id="misspelt-field",
        ),
    ],
)
def test_a_direct_write_is_held_to_the_constructors_checks(
    field: str, value: object, error: type[Exception], message: str
) -> None:
    """A direct assignment is refused as the constructor and the setters would refuse it.

    Until `PL-19Y0`, the venous pool checked nothing after its constructor. So
    an amount greater than its capacity, written onto a built pool, was stored
    and read back as a partial pressure fraction of 1.0000001. The capacity is
    the volume times the blood:gas coefficient. A write of the volume, the
    coefficient or the amount is refused if it would leave the capacity less
    than the agent the pool holds. A bare number written as the amount is
    refused whatever its value, because an amount must be built as an
    `AgentAmount`. A name that is not a field passes through the guard to the slots,
    which refuse it. So a misspelt write cannot leave its intended field
    unchanged while appearing to succeed. Nothing is written when a value is
    refused.
    """

    venous = _build_venous_blood()
    venous.set_partial_pressure_fraction(Fraction(0.5))
    held = astuple(venous)

    with pytest.raises(error, match=message):
        setattr(venous, field, value)

    assert astuple(venous) == held


def test_an_amount_at_capacity_is_written_and_a_copy_is_held_to_it_too() -> None:
    """The capacity bound is closed, and `replace`, a copy and a pickle meet the same checks.

    An amount equal to the capacity is a partial pressure of exactly one
    atmosphere, and it is written. `dataclasses.replace` builds a new pool
    through its constructor's writes. A copy and a pickle run the same
    constructor (`core/checked_record.py`). So an amount planted by bypassing the
    guard is refused when the copy or the pickle is made, rather than carried
    into the new pool (`PL-19Y0`).
    """

    venous = _build_venous_blood()
    past_capacity = AgentAmount(venous.capacity_l * 1.0000001)
    refused = (
        rf"^venous agent_amount_l of {re.escape(repr(past_capacity))} L is more than the "
        r"0.65 L the venous blood holds at a partial pressure of one atmosphere "
        r'\(docs/MODEL.md, "How much agent each compartment holds"\)$'
    )

    with pytest.raises(SimulationConfigurationError, match=refused):
        replace(venous, agent_amount_l=past_capacity)

    smuggled = copy.copy(venous)
    object.__setattr__(smuggled, "agent_amount_l", past_capacity)

    with pytest.raises(SimulationConfigurationError, match=refused):
        copy.copy(smuggled)

    with pytest.raises(SimulationConfigurationError, match=refused):
        pickle.loads(pickle.dumps(smuggled))

    venous.agent_amount_l = AgentAmount(float(venous.capacity_l))

    assert venous.partial_pressure_fraction == 1.0


def test_the_blood_gas_coefficient_is_written_once_and_a_copy_keeps_it() -> None:
    """The pool holds the patient's one blood:gas coefficient, so a later write is refused.

    Every tissue group's tissue:blood coefficient is formed from this one. The
    patient checks those quotients only when the patient is built or a
    compartment is replaced (`PL-DQL9`). A write of 0.4 would also have left
    room for the agent held, so only the write-once rule refuses it. A copy and
    a pickle write the coefficient onto a new pool, so both keep it. A deletion
    would let a later write pass the write-once rule, so it is refused too.
    """

    venous = VenousBloodCompartment(
        volume_l=CompartmentVolume(2.0), blood_gas_partition_coefficient=PartitionCoefficient(0.65)
    )
    venous.set_partial_pressure_fraction(Fraction(0.5))

    with pytest.raises(SimulationConfigurationError, match="cannot be written again, as 0.4"):
        venous.blood_gas_partition_coefficient = PartitionCoefficient(0.4)

    with pytest.raises(SimulationConfigurationError, match="cannot be deleted"):
        del venous.blood_gas_partition_coefficient

    assert venous.blood_gas_partition_coefficient == 0.65
    assert copy.deepcopy(venous) == venous
    assert pickle.loads(pickle.dumps(venous)) == venous


@pytest.mark.parametrize("cardiac_output_l_min", [-1.0, inf, nan, 5.0])
def test_a_refused_blood_flow_leaves_the_flow_as_it_was(cardiac_output_l_min: float) -> None:
    """A flow that was not built as a `CardiacOutput` is refused, and nothing changes.

    The flow was once a stored field, and a write to that field refused a flow
    that was negative or not finite (`PL-19Y0`, `PL-HQF5`). The pool's flow is
    the cardiac output, which is now an argument of `time_constant_s` and
    `advance`. Both refuse any bare number, 5.0 L/min included, before anything
    changes (`PL-GKG4`).
    """

    venous = _build_venous_blood()
    venous.set_partial_pressure_fraction(Fraction(0.4))
    held = astuple(venous)

    refused = (
        f"^cardiac_output_l_min of {cardiac_output_l_min} was not built as CardiacOutput, "
        "it is float"
    )

    with pytest.raises(TypeError, match=refused):
        venous.time_constant_s(cardiac_output_l_min)  # type: ignore[arg-type]

    with pytest.raises(TypeError, match=refused):
        venous.advance(
            tissue_return_partial_pressure_fraction=Fraction(1.0),
            simulation_step_s=TimeStep(1.0),
            cardiac_output_l_min=cardiac_output_l_min,  # type: ignore[arg-type]
        )

    assert astuple(venous) == held


def test_a_rollback_restores_the_captured_amount_past_the_capacity_guard() -> None:
    """`restore_state` writes what the pool held, whatever the capacity has become.

    This is the venous counterpart of the test of the same name in
    `tests/unit/test_alveolar.py`. A rollback that could raise would replace
    the step's own error, so the captured amount is written without passing
    the capacity guard (`PL-544D`, `PL-19Y0`). The test writes the volume by
    bypassing its own guard, which would refuse it, because the rollback is
    what is under test. The restored state is the one the step began from. It
    is over capacity, so reading its fraction refuses it.
    """

    venous = _build_venous_blood()
    venous.set_partial_pressure_fraction(Fraction(0.4))
    captured = venous.capture_state()
    venous.set_partial_pressure_fraction(Fraction(0.5))
    object.__setattr__(venous, "volume_l", CompartmentVolume(venous.volume_l / 4))

    venous.restore_state(captured)

    assert venous.agent_amount_l == captured.agent_amount_l

    with pytest.raises(
        SimulationConfigurationError,
        match=r"^venous partial_pressure_fraction of 1\.6\d* is outside 0 to 1",
    ):
        venous.partial_pressure_fraction  # noqa: B018


def test_capacity_uses_volume_and_partition_coefficient() -> None:
    venous = _build_venous_blood()

    assert venous.capacity_l == 0.65


def test_one_time_constant_reaches_expected_fraction() -> None:
    venous = _build_venous_blood()

    venous.advance(
        tissue_return_partial_pressure_fraction=Fraction(1.0),
        simulation_step_s=TimeStep(float(venous.time_constant_s(CARDIAC_OUTPUT_L_MIN))),
        cardiac_output_l_min=CARDIAC_OUTPUT_L_MIN,
    )

    assert venous.partial_pressure_fraction == pytest.approx(1.0 - exp(-1.0))


def test_zero_blood_flow_preserves_venous_state() -> None:
    venous = _build_venous_blood()
    venous.set_partial_pressure_fraction(Fraction(0.25))

    amount_before = venous.agent_amount_l
    amount_change = venous.advance(
        tissue_return_partial_pressure_fraction=Fraction(1.0),
        simulation_step_s=TimeStep(60.0),
        cardiac_output_l_min=CardiacOutput(0.0),
    )

    assert venous.time_constant_s(CardiacOutput(0.0)) == inf
    assert amount_change == 0.0
    assert venous.agent_amount_l == amount_before


def test_washout_returns_negative_amount_change() -> None:
    venous = _build_venous_blood()
    venous.set_partial_pressure_fraction(Fraction(0.5))

    amount_change = venous.advance(
        tissue_return_partial_pressure_fraction=Fraction(0.0),
        simulation_step_s=TimeStep(10.0),
        cardiac_output_l_min=CARDIAC_OUTPUT_L_MIN,
    )

    assert amount_change < 0.0
    assert 0.0 < venous.partial_pressure_fraction < 0.5


def test_reset_clears_agent_and_preserves_parameters() -> None:
    venous = _build_venous_blood()
    venous.set_partial_pressure_fraction(Fraction(0.25))

    venous.reset()

    assert venous.agent_amount_l == 0.0
    assert venous.volume_l == 1.0


def test_the_time_constant_is_formed_from_the_flow_it_is_given() -> None:
    """`time_constant_s` is $`60 V_v/Q`$ at the flow passed in (`PL-HQF5`).

    The expected values are worked out by hand for a 2.0 L pool:
    60 x 2.0 / 4.0 = 30 s at 4.0 L/min and 60 x 2.0 / 6.0 = 20 s at 6.0 L/min.
    Neither flow is 5 L/min, so a time constant computed at the reference
    patient's output fails. The volume is not 1 L, so dividing by it instead
    of multiplying fails too.
    """

    venous = VenousBloodCompartment(
        volume_l=CompartmentVolume(2.0), blood_gas_partition_coefficient=PartitionCoefficient(0.65)
    )

    assert venous.time_constant_s(CardiacOutput(4.0)) == pytest.approx(30.0, rel=1e-15, abs=0)
    assert venous.time_constant_s(CardiacOutput(6.0)) == pytest.approx(20.0, rel=1e-15, abs=0)


@pytest.mark.parametrize("factor", [1e200, 1e-200])
def test_a_capacity_that_overflows_is_refused_at_build(factor: float) -> None:
    """A volume and a coefficient that multiply out of range are refused (`PL-FNH3`, `PL-8LQZ`).

    A volume and a blood:gas coefficient of 1e200 once built a pool whose capacity was `inf`,
    and a pair of 1e-200 built one whose capacity was 0.0. The numerical envelope now refuses
    each factor when it is built, so neither pair can reach the venous pool (`PL-QX2G`).
    """

    shown = re.escape(repr(factor))

    with pytest.raises(
        SimulationConfigurationError,
        match=(
            rf"^venous volume_l of {shown} is outside the numerical envelope of "
            r"0\.01 to 10000 L,"
        ),
    ):
        CompartmentVolume(factor, name="venous volume_l")

    with pytest.raises(
        SimulationConfigurationError,
        match=(
            rf"^venous blood_gas_partition_coefficient of {shown} is outside the numerical "
            r"envelope of 0\.001 to 10000,"
        ),
    ):
        PartitionCoefficient(factor, name="venous blood_gas_partition_coefficient")


@pytest.mark.parametrize("simulation_step_s", [nextafter(1e-3, 0.0), 1e-6, 1e-14, 5e-324])
def test_the_pool_cannot_be_stepped_alone_by_a_step_below_the_floor(
    simulation_step_s: float,
) -> None:
    """`PL-WP52`: the venous pool stepped on its own cannot take a step shorter than 1 ms.

    In the pool stepped alone, as in a run, rounding error grows as the step
    shrinks. This pool was held at a fraction of 0.01 and stepped toward 0.02 at
    5 L/min. Over 10 000 steps of 1e-14 s, its change was 4% wrong. Such a step
    cannot be built as a `TimeStep`. The pool refuses the same value passed as a
    bare `float`, and the amount it holds does not change. A step equal to the
    smallest supported step is accepted, and so is a step of 1 s. The expected
    smallest step, 0.001 s, is written out here rather than read from
    `MINIMUM_TIME_STEP_S`.
    """

    venous = _build_venous_blood()
    held_l = venous.agent_amount_l

    with pytest.raises(
        SimulationConfigurationError,
        match=(
            rf"^simulation_step_s of {re.escape(str(simulation_step_s))} s is shorter "
            r"than the smallest supported step of 0\.001 s, below which rounding is a "
            r'growing share of what each step changes \(docs/VERIFICATION.md, "Supported '
            r'simulation step"\)$'
        ),
    ):
        TimeStep(simulation_step_s, name="simulation_step_s")

    with pytest.raises(
        TypeError,
        match=(
            rf"^venous simulation_step_s of {re.escape(repr(simulation_step_s))} was not "
            r"built as TimeStep, it is float: "
        ),
    ):
        venous.advance(Fraction(0.02), simulation_step_s, CARDIAC_OUTPUT_L_MIN)  # type: ignore[arg-type]

    assert venous.agent_amount_l == held_l

    venous.advance(Fraction(0.02), TimeStep(0.001), CARDIAC_OUTPUT_L_MIN)
    venous.advance(Fraction(0.02), TimeStep(1.0), CARDIAC_OUTPUT_L_MIN)

    assert venous.agent_amount_l > held_l


@pytest.mark.parametrize(
    "simulation_step_s",
    [nextafter(MAXIMUM_ELAPSED_SIMULATION_TIME_S, inf), 1e6, 1.7976931348623157e308],
)
def test_the_pool_cannot_be_stepped_alone_by_a_step_past_the_run_length(
    simulation_step_s: float,
) -> None:
    """The venous pool stepped on its own cannot take a step longer than 24 h (`PL-YT3T`).

    Every compartment stepped on its own has the same ceiling, which is the supported run
    length, because each takes its step as a `TimeStep`. Such a step cannot be built. The
    pool refuses the same value passed as a bare `float`, and the amount it holds does not
    change. The pool accepts a step of exactly 86 400 s, which brings it to its equilibrium
    amount, 0.02 of its capacity. The test builds the step just past the ceiling from
    `MAXIMUM_ELAPSED_SIMULATION_TIME_S`. It writes out the expected ceiling and the refusal
    message as literal expected values, so a change to the run length fails this test on
    purpose (`PL-DPDG`).
    """

    venous = _build_venous_blood()
    held_l = venous.agent_amount_l

    with pytest.raises(
        SimulationConfigurationError,
        match=(
            rf"^simulation_step_s of {re.escape(str(simulation_step_s))} s is longer "
            r"than the supported run length of 86400 s \(24 h\), the most simulated time "
            r"this model is claimed to represent a patient over, so no single step may be "
            r'longer \(docs/VERIFICATION.md, "Supported simulation step"\)$'
        ),
    ):
        TimeStep(simulation_step_s, name="simulation_step_s")

    with pytest.raises(
        TypeError,
        match=(
            rf"^venous simulation_step_s of {re.escape(repr(simulation_step_s))} was not "
            r"built as TimeStep, it is float: "
        ),
    ):
        venous.advance(Fraction(0.02), simulation_step_s, CARDIAC_OUTPUT_L_MIN)  # type: ignore[arg-type]

    assert venous.agent_amount_l == held_l

    venous.advance(Fraction(0.02), TimeStep(86_400.0), CARDIAC_OUTPUT_L_MIN)

    # A numerical limit: the closed form and the expected product each round a few
    # times, and 1e-15 is about 4.5 machine epsilons of the compared amount.
    assert venous.agent_amount_l == pytest.approx(0.02 * venous.capacity_l, rel=1e-15, abs=0.0)


@pytest.mark.parametrize("invalid_value", [0.0, -1.0, inf, nan])
def test_rejects_invalid_venous_volume(invalid_value: float) -> None:
    """A zero, negative or non-finite venous volume is refused at construction (`PL-X8F6`).

    Since `PL-QX2G`, the value is refused when its `CompartmentVolume` is built, before the
    pool exists. The pool itself refuses the value as a bare `float`, because a bare `float`
    was never checked against the envelope.
    """

    with pytest.raises(
        SimulationConfigurationError,
        match=r"^venous volume_l of .* is outside the numerical envelope of 0\.01 to 10000 L",
    ):
        VenousBloodCompartment(
            volume_l=CompartmentVolume(invalid_value, name="venous volume_l"),
            blood_gas_partition_coefficient=PartitionCoefficient(0.65),
        )

    with pytest.raises(
        TypeError, match=r"^venous volume_l of .* was not built as CompartmentVolume"
    ):
        VenousBloodCompartment(
            volume_l=invalid_value,  # type: ignore[arg-type]
            blood_gas_partition_coefficient=PartitionCoefficient(0.65),
        )


# The shortfalls of the mixed-venous value below the blood leaving the
# tissues that `docs/MODEL.md` § "Venous blood" states, by cardiac output in
# L/min and then by second, with the rounding each stated figure carries.
_STATED_POOL_SHORTFALL_PERCENT: Final = {
    5.0: {30: (60.0, 10.0), 60: (40.0, 10.0), 120: (20.0, 10.0), 300: (5.0, 2.5)},
    2.0: {300: (15.0, 5.0), 600: (5.0, 2.5)},
}


@pytest.mark.parametrize("cardiac_output_l_min", sorted(_STATED_POOL_SHORTFALL_PERCENT))
@pytest.mark.parametrize("agent_id", ["sevoflurane", "isoflurane", "desflurane"])
def test_the_venous_pool_lag_in_the_first_minutes_is_small_beside_tissue_uptake(
    agent_id: str, cardiac_output_l_min: float
) -> None:
    """Hold the figures that `docs/MODEL.md` § "Venous blood" gives for the pool's lag.

    The run is the reference adult at its opening settings and a 1 MAC dial,
    in one-second steps, at the cardiac output given. The pool's own time
    constant, 60 V/Q, is worked out here from the stored volume, so it does
    not come from the code under test.

    The section states two things for each agent at each output. The
    mixed-venous value is a stated percentage below the blood leaving the
    tissues at stated times. Over the first 5 minutes, that lag makes up at
    most about 7% of the gap between the alveolar and the mixed-venous values
    (measured at most 7.45%, for desflurane at 2.0 L/min). Each limit below is
    the rounding of the figure the section states, not a numerical or
    published limit: the shortfalls to the nearest 20, 10 or 5 points as
    written, and "about 7%" to less than 7.5% (`PL-024`, measured
    2026-11-22).
    """

    patient = load_reference_adult_parameters()
    stated_time_constant_s = {5.0: 14.7, 2.0: 36.7}[cardiac_output_l_min]
    assert 60.0 * patient.venous_pool_volume_l / cardiac_output_l_min == (
        pytest.approx(stated_time_constant_s, abs=0.05)
    )

    system = AgentUptakeSystem.for_agent(agent_id)
    system.set_cardiac_output(CardiacOutput(cardiac_output_l_min))
    stated = _STATED_POOL_SHORTFALL_PERCENT[cardiac_output_l_min]
    for second in range(1, max(stated) + 1):
        system.advance()
        mixed_venous = system.patient.mixed_venous_partial_pressure_fraction
        tissue_return = system.patient.tissue_return_partial_pressure_fraction
        if second <= 300:
            alveolar = system.alveoli.partial_pressure_fraction
            share_of_gap = (tissue_return - mixed_venous) / (alveolar - mixed_venous)
            assert 0.0 < share_of_gap < 0.075
        if second in stated:
            shortfall = 100.0 * (1.0 - mixed_venous / tissue_return)
            figure, rounding = stated[second]
            assert shortfall == pytest.approx(figure, abs=rounding)
