import copy
import pickle
import re
from dataclasses import astuple, replace
from math import exp, inf, nan, nextafter

import pytest

from anesthesia_sim.core.agent_amount import AgentAmount
from anesthesia_sim.core.blood_flow import BloodFlow, PerfusionFraction
from anesthesia_sim.core.concentration import Fraction
from anesthesia_sim.core.exceptions import SimulationConfigurationError
from anesthesia_sim.core.numerical_envelope import CompartmentVolume, PartitionCoefficient
from anesthesia_sim.core.supported_ranges import (
    MAXIMUM_ELAPSED_SIMULATION_TIME_S,
    CardiacOutput,
    TimeStep,
)
from anesthesia_sim.core.tissue import TissueGroup


def _blood_flow(l_min: float) -> BloodFlow:
    """Return a blood flow of exactly `l_min`, as the whole of a cardiac output of that size.

    A `BloodFlow` is built only from a cardiac output and a perfusion fraction
    (`PL-GKG4`). A fraction of 1 multiplies the cardiac output by 1.0, which
    changes no `float`.
    """

    return BloodFlow(CardiacOutput(l_min), PerfusionFraction(1.0))


BLOOD_FLOW_L_MIN = _blood_flow(1.0)
"""The flow at which these tests perfuse a tissue, in L/min, unless a test says otherwise.

Since `PL-HQF5` a tissue group stores no flow, so each closed form takes the flow as an argument.
"""


BLOOD_GAS = PartitionCoefficient(0.5)
"""The blood:gas coefficient that these tests pass to a tissue group's methods.

Since `PL-DQL9` a tissue group stores none. The patient's venous pool holds the one copy.
"""


def _build_tissue() -> TissueGroup:
    return TissueGroup(
        name="test",
        volume_l=CompartmentVolume(2.0),
        perfusion_fraction=PerfusionFraction(0.2),
        tissue_gas_partition_coefficient=PartitionCoefficient(2.0),
    )


def test_rejects_empty_tissue_name() -> None:
    with pytest.raises(SimulationConfigurationError, match="^name must be a nonempty string$"):
        TissueGroup(
            name=" ",
            volume_l=CompartmentVolume(2.0),
            perfusion_fraction=PerfusionFraction(0.2),
            tissue_gas_partition_coefficient=PartitionCoefficient(2.0),
        )


@pytest.mark.parametrize("perfusion_fraction", [0.2, 1.1])
def test_rejects_a_perfusion_fraction_given_as_a_bare_number(perfusion_fraction: float) -> None:
    """A group is built only with a `PerfusionFraction`, which checks the range once (`PL-GKG4`).

    A bare 0.2 is refused as a bare 1.1 is, because the group checks the type
    and not the number. `tests/unit/test_blood_flow.py` checks the range that
    the type enforces.
    """

    with pytest.raises(
        TypeError,
        match=(
            f"^test perfusion_fraction of {perfusion_fraction} was not built as "
            "PerfusionFraction, it is float"
        ),
    ):
        TissueGroup(
            name="test",
            volume_l=CompartmentVolume(2.0),
            perfusion_fraction=perfusion_fraction,  # type: ignore[arg-type]
            tissue_gas_partition_coefficient=PartitionCoefficient(2.0),
        )


def test_rejects_agent_amount_above_tissue_capacity() -> None:
    with pytest.raises(
        SimulationConfigurationError,
        match=(
            r"^test agent_amount_l of 4.1 L is more than the 4.0 L the test tissue holds at a "
            r"partial pressure of one atmosphere \(docs/MODEL.md, "
            r'"How much agent each compartment holds"\)$'
        ),
    ):
        TissueGroup(
            name="test",
            volume_l=CompartmentVolume(2.0),
            perfusion_fraction=PerfusionFraction(0.2),
            tissue_gas_partition_coefficient=PartitionCoefficient(2.0),
            agent_amount_l=AgentAmount(4.1),
        )


def test_an_agent_amount_past_capacity_is_refused_at_the_write() -> None:
    """An assignment straight onto the amount meets the constructor's refusal, and writes nothing.

    This is the tissue's counterpart of the test of the same name in
    `tests/unit/test_alveolar.py`. Until `PL-544D`, `TissueGroup` guarded no write at all.
    So an amount past `capacity_l` was stored, and its quotient was refused only when the
    snapshot built the `Fraction`. The write is now refused in the constructor's own words,
    and the field keeps the value it had. `dataclasses.replace` and a copy write through the
    same `__setattr__`. An amount equal to the capacity itself is written. A bare number
    is refused whatever its value, because an amount must be built as an `AgentAmount`,
    which refuses a negative or non-finite amount itself.
    """

    tissue = _build_tissue()
    tissue.set_partial_pressure_fraction(Fraction(0.4))
    held = tissue.agent_amount_l
    past_capacity = AgentAmount(tissue.capacity_l * 1.0000001)
    refused = (
        rf"^test agent_amount_l of {re.escape(repr(past_capacity))} L is more than the 4.0 L "
        r"the test tissue holds at a partial pressure of one atmosphere \(docs/MODEL.md, "
        r'"How much agent each compartment holds"\)$'
    )

    with pytest.raises(SimulationConfigurationError, match=refused):
        tissue.agent_amount_l = past_capacity

    assert tissue.agent_amount_l == held

    for not_an_amount in (-0.1, float("inf"), float("nan")):
        with pytest.raises(
            TypeError, match="^test agent_amount_l of [^ ]+ was not built as AgentAmount, it is"
        ):
            tissue.agent_amount_l = not_an_amount

        assert tissue.agent_amount_l == held

    with pytest.raises(SimulationConfigurationError, match=refused):
        replace(tissue, agent_amount_l=past_capacity)

    smuggled = copy.copy(tissue)
    object.__setattr__(smuggled, "agent_amount_l", past_capacity)

    with pytest.raises(SimulationConfigurationError, match=refused):
        copy.copy(smuggled)

    tissue.agent_amount_l = AgentAmount(float(tissue.capacity_l))

    assert tissue.partial_pressure_fraction == 1.0


TOO_SMALL_FOR_THE_AGENT_HELD = (
    r"^test {field} of 0.5 is too small for the 2.0 L of agent the test tissue holds: it would "
    r"leave room for 1.0 L at a partial pressure of one atmosphere \(docs/MODEL.md, "
    r'"How much agent each compartment holds"\)$'
)


@pytest.mark.parametrize(
    ("field", "value", "error", "message"),
    [
        pytest.param(
            "name",
            "",
            SimulationConfigurationError,
            "^name must be a nonempty string$",
            id="empty-name",
        ),
        pytest.param(
            "name",
            "  ",
            SimulationConfigurationError,
            "^name must be a nonempty string$",
            id="blank-name",
        ),
        pytest.param("name", 5, TypeError, "^name of 5 has type int, not str$", id="int-name"),
        pytest.param(
            "volume_l",
            0.0,
            TypeError,
            "^test volume_l of 0.0 was not built as CompartmentVolume, it is float",
            id="zero-volume",
        ),
        pytest.param(
            "volume_l",
            -1.0,
            TypeError,
            "^test volume_l of -1.0 was not built as CompartmentVolume, it is float",
            id="negative-volume",
        ),
        pytest.param(
            "volume_l",
            nan,
            TypeError,
            "^test volume_l of nan was not built as CompartmentVolume, it is float",
            id="nan-volume",
        ),
        pytest.param(
            "volume_l",
            "2",
            TypeError,
            "^test volume_l of '2' was not built as CompartmentVolume, it is str",
            id="str-volume",
        ),
        pytest.param(
            "volume_l",
            CompartmentVolume(0.5),
            SimulationConfigurationError,
            TOO_SMALL_FOR_THE_AGENT_HELD.format(field="volume_l"),
            id="volume-under-the-agent-held",
        ),
        pytest.param(
            "perfusion_fraction",
            0.0,
            TypeError,
            "^test perfusion_fraction of 0.0 was not built as PerfusionFraction, it is float",
            id="zero-perfusion-fraction",
        ),
        pytest.param(
            "perfusion_fraction",
            7.0,
            TypeError,
            "^test perfusion_fraction of 7.0 was not built as PerfusionFraction, it is float",
            id="perfusion-fraction-above-one",
        ),
        pytest.param(
            "perfusion_fraction",
            nan,
            TypeError,
            "^test perfusion_fraction of nan was not built as PerfusionFraction, it is float",
            id="nan-perfusion-fraction",
        ),
        pytest.param(
            "blood_gas_partition_coefficient",
            PartitionCoefficient(0.5),
            AttributeError,
            "^'TissueGroup' object has no attribute 'blood_gas_partition_coefficient'",
            id="blood-gas-coefficient-is-no-field",
        ),
        pytest.param(
            "tissue_gas_partition_coefficient",
            0.0,
            TypeError,
            "^test tissue_gas_partition_coefficient of 0.0 was not built as PartitionCoefficient, "
            "it is float",
            id="zero-tissue-gas-coefficient",
        ),
        pytest.param(
            "tissue_gas_partition_coefficient",
            PartitionCoefficient(0.5),
            SimulationConfigurationError,
            TOO_SMALL_FOR_THE_AGENT_HELD.format(field="tissue_gas_partition_coefficient"),
            id="tissue-gas-coefficient-under-the-agent-held",
        ),
        pytest.param(
            "perfusion_fraction",
            PerfusionFraction(0.3),
            SimulationConfigurationError,
            "^the test tissue group's perfusion fraction of 0.2 cannot be written again, "
            "as 0.3, once the group is built",
            id="perfusion-fraction-rewritten",
        ),
        pytest.param(
            "tissue_gas_partition_coefficient",
            PartitionCoefficient(3.0),
            SimulationConfigurationError,
            "^the test tissue group's tissue:gas partition coefficient of 2.0 cannot be written "
            "again, as 3.0, once the group is built",
            id="tissue-gas-coefficient-rewritten",
        ),
        pytest.param(
            "blood_flow_l_min",
            1.0,
            AttributeError,
            "^'TissueGroup' object has no attribute 'blood_flow_l_min'",
            id="blood-flow-is-no-field",
        ),
        pytest.param(
            "volume",
            1.0,
            AttributeError,
            "^'TissueGroup' object has no attribute 'volume'",
            id="misspelt-field",
        ),
    ],
)
def test_a_direct_write_is_held_to_the_constructors_checks(
    field: str, value: object, error: type[Exception], message: str
) -> None:
    """An assignment that bypasses the constructor and the setters is refused as they refuse it.

    Only the agent amount used to be checked at the write (`PL-544D`, `PL-19Y0`). So
    `perfusion_fraction = 7.0` and `volume_l = -1.0` were each accepted on a built tissue. A
    bare number is now refused as a perfusion fraction whatever its value (`PL-GKG4`). A
    valid `PerfusionFraction` is refused too, because the fraction is written once
    (`PL-Z0HN`). A blood flow is not a field that can be written (`PL-HQF5`). A volume or
    a tissue:gas coefficient is also checked against the agent that the tissue holds.
    Lowering either one shrinks the capacity, and the partial pressure is the amount held
    divided by that capacity. A value of 0.5 for either one, with 2.0 L of agent held, would
    put this tissue at two atmospheres. A name that is not a field passes through the guard,
    and the slots refuse it. So a misspelt write cannot leave the intended field unchanged
    while appearing to succeed. Nothing is written when a value is refused.
    """

    tissue = _build_tissue()
    tissue.set_partial_pressure_fraction(Fraction(0.5))
    held = astuple(tissue)

    with pytest.raises(error, match=message):
        setattr(tissue, field, value)

    assert astuple(tissue) == held


def test_a_capacity_at_the_agent_held_is_written_and_a_copy_is_held_to_it_too() -> None:
    """A capacity may equal the agent held, and `replace`, a copy and a pickle get the same checks.

    A volume or a tissue:gas coefficient that gives a capacity equal to the agent held means
    a partial pressure of exactly one atmosphere, and that value is written. The
    coefficient's capacity is formed with the volume. The group stores no blood:gas
    coefficient, so none enters the capacity (`PL-DQL9`). The tissue:gas coefficient is
    written once, so its case is a new tissue built with `replace`.
    `dataclasses.replace` builds a new tissue through its constructor's writes. A copy and a
    pickle run the same constructor (`core/checked_record.py`). So a perfusion fraction
    planted by bypassing the guard is refused when a copy or a pickle is made, rather than
    carried into the new tissue (`PL-19Y0`).
    """

    tissue = _build_tissue()
    tissue.set_partial_pressure_fraction(Fraction(0.5))
    refused = "^test perfusion_fraction of 7.0 was not built as PerfusionFraction, it is float"

    with pytest.raises(TypeError, match=refused):
        replace(tissue, perfusion_fraction=7.0)  # type: ignore[arg-type]

    smuggled = copy.copy(tissue)
    object.__setattr__(smuggled, "perfusion_fraction", 7.0)

    with pytest.raises(TypeError, match=refused):
        copy.copy(smuggled)

    with pytest.raises(TypeError, match=refused):
        pickle.loads(pickle.dumps(smuggled))

    tissue.volume_l = CompartmentVolume(1.0)

    assert tissue.partial_pressure_fraction == 1.0

    tissue = replace(tissue, volume_l=CompartmentVolume(2.0))
    tissue = replace(tissue, tissue_gas_partition_coefficient=PartitionCoefficient(1.0))

    assert tissue.partial_pressure_fraction == 1.0


@pytest.mark.parametrize("blood_flow_l_min", [-1.0, inf, nan, 1.0])
def test_a_refused_blood_flow_leaves_the_flow_as_it_was(blood_flow_l_min: float) -> None:
    """A flow that was not built as a `BloodFlow` is refused, and nothing changes.

    The flow was once a stored field, and writing that field refused a flow that was
    negative or not finite (`PL-19Y0`, `PL-HQF5`). The flow is now the argument of
    `time_constant_s` and `advance`. Both refuse any bare number, a flow of 1.0 L/min
    included, before anything changes (`PL-GKG4`). A `BloodFlow` cannot be negative or
    not finite, because it is a perfusion fraction of a cardiac output.
    """

    tissue = _build_tissue()
    tissue.set_partial_pressure_fraction(Fraction(0.4))
    held = astuple(tissue)

    refused = (
        f"^test blood_flow_l_min of {blood_flow_l_min} was not built as BloodFlow, it is float"
    )

    with pytest.raises(TypeError, match=refused):
        tissue.time_constant_s(blood_flow_l_min, BLOOD_GAS)  # type: ignore[arg-type]

    with pytest.raises(TypeError, match=refused):
        tissue.advance(
            arterial_partial_pressure_fraction=Fraction(1.0),
            simulation_step_s=TimeStep(1.0),
            blood_flow_l_min=blood_flow_l_min,  # type: ignore[arg-type]
            blood_gas_partition_coefficient=BLOOD_GAS,
        )

    assert astuple(tissue) == held


def test_a_tissue_is_perfused_at_its_fraction_of_the_cardiac_output() -> None:
    """At a cardiac output of 6.5 L/min, a fraction of 0.2 gives 1.3 L/min, computed when read.

    The expected flow, $`Q_i = f_iQ`$, is worked by hand. A bare `float` is
    refused, because only a `CardiacOutput` carries the supported range
    (`PL-HQF5`). The flow returned is a `BloodFlow`, the type that the group's
    own closed form takes (`PL-GKG4`).
    """

    tissue = _build_tissue()

    assert tissue.blood_flow_l_min_at(CardiacOutput(6.5)) == pytest.approx(1.3, rel=1e-15, abs=0)
    assert type(tissue.blood_flow_l_min_at(CardiacOutput(6.5))) is BloodFlow

    with pytest.raises(TypeError, match="CardiacOutput"):
        tissue.blood_flow_l_min_at(6.5)  # type: ignore[arg-type]


def test_capacity_uses_volume_and_tissue_gas_coefficient() -> None:
    tissue = _build_tissue()

    assert tissue.capacity_l == 4.0


def test_derives_tissue_blood_partition_coefficient() -> None:
    tissue = _build_tissue()

    assert tissue.tissue_blood_partition_coefficient_for(BLOOD_GAS) == 4.0


def test_one_time_constant_reaches_expected_fraction() -> None:
    tissue = _build_tissue()

    tissue.advance(
        arterial_partial_pressure_fraction=Fraction(1.0),
        simulation_step_s=TimeStep(float(tissue.time_constant_s(BLOOD_FLOW_L_MIN, BLOOD_GAS))),
        blood_flow_l_min=BLOOD_FLOW_L_MIN,
        blood_gas_partition_coefficient=BLOOD_GAS,
    )

    assert tissue.partial_pressure_fraction == pytest.approx(1.0 - exp(-1.0))


def test_a_larger_or_more_soluble_tissue_has_a_longer_time_constant() -> None:
    """`docs/VERIFICATION.md` § "Directional tissue-capacity test".

    Increasing either $V_i$ or $\\lambda_{i:b}$, with flow held constant, must
    lengthen the tissue time constant.

    Three groups that are otherwise identical, at one blood flow, isolate the two factors.
    The second raises the volume alone. The third raises the tissue:gas coefficient alone,
    which raises $\\lambda_{i:b}$ because the blood:gas coefficient is held fixed. The
    intermediate assertions state that each variant moved only its own factor. The one flow
    is passed to all three, so a change to the fixture cannot leave the directional claims
    below passing for the wrong reason.
    """

    baseline = _build_tissue()
    larger = TissueGroup(
        name="larger",
        volume_l=CompartmentVolume(3.0),
        perfusion_fraction=PerfusionFraction(0.2),
        tissue_gas_partition_coefficient=PartitionCoefficient(2.0),
    )
    more_soluble = TissueGroup(
        name="more soluble",
        volume_l=CompartmentVolume(2.0),
        perfusion_fraction=PerfusionFraction(0.2),
        tissue_gas_partition_coefficient=PartitionCoefficient(3.0),
    )

    assert larger.volume_l > baseline.volume_l
    assert larger.tissue_blood_partition_coefficient_for(BLOOD_GAS) == (
        baseline.tissue_blood_partition_coefficient_for(BLOOD_GAS)
    )

    assert more_soluble.volume_l == baseline.volume_l
    assert more_soluble.tissue_blood_partition_coefficient_for(BLOOD_GAS) > (
        baseline.tissue_blood_partition_coefficient_for(BLOOD_GAS)
    )

    assert larger.time_constant_s(BLOOD_FLOW_L_MIN, BLOOD_GAS) > baseline.time_constant_s(
        BLOOD_FLOW_L_MIN, BLOOD_GAS
    )
    assert more_soluble.time_constant_s(BLOOD_FLOW_L_MIN, BLOOD_GAS) > baseline.time_constant_s(
        BLOOD_FLOW_L_MIN, BLOOD_GAS
    )


def test_zero_flow_preserves_tissue_state() -> None:
    tissue = _build_tissue()
    tissue.set_partial_pressure_fraction(Fraction(0.25))

    amount_before = tissue.agent_amount_l
    amount_change = tissue.advance(
        arterial_partial_pressure_fraction=Fraction(1.0),
        simulation_step_s=TimeStep(60.0),
        blood_flow_l_min=_blood_flow(0.0),
        blood_gas_partition_coefficient=BLOOD_GAS,
    )

    assert tissue.time_constant_s(_blood_flow(0.0), BLOOD_GAS) == inf
    assert amount_change == 0.0
    assert tissue.agent_amount_l == amount_before
    assert tissue.partial_pressure_fraction == 0.25


def test_washout_returns_agent_to_blood() -> None:
    tissue = _build_tissue()
    tissue.set_partial_pressure_fraction(Fraction(0.8))

    amount_change = tissue.advance(
        arterial_partial_pressure_fraction=Fraction(0.0),
        simulation_step_s=TimeStep(10.0),
        blood_flow_l_min=BLOOD_FLOW_L_MIN,
        blood_gas_partition_coefficient=BLOOD_GAS,
    )

    assert amount_change < 0.0
    assert 0.0 < tissue.partial_pressure_fraction < 0.8


def test_exact_update_is_independent_of_step_size() -> None:
    one_step = _build_tissue()
    many_steps = _build_tissue()

    one_step.advance(
        arterial_partial_pressure_fraction=Fraction(0.08),
        simulation_step_s=TimeStep(60.0),
        blood_flow_l_min=BLOOD_FLOW_L_MIN,
        blood_gas_partition_coefficient=BLOOD_GAS,
    )

    for _ in range(600):
        many_steps.advance(
            arterial_partial_pressure_fraction=Fraction(0.08),
            simulation_step_s=TimeStep(0.1),
            blood_flow_l_min=BLOOD_FLOW_L_MIN,
            blood_gas_partition_coefficient=BLOOD_GAS,
        )

    assert many_steps.agent_amount_l == pytest.approx(one_step.agent_amount_l, rel=1e-12, abs=0)


def test_reset_clears_agent_and_preserves_parameters() -> None:
    tissue = _build_tissue()
    tissue.set_partial_pressure_fraction(Fraction(0.4))

    tissue.reset()

    assert tissue.agent_amount_l == 0.0
    assert tissue.partial_pressure_fraction == 0.0
    assert tissue.volume_l == 2.0


@pytest.mark.parametrize("invalid_value", [0.0, -1.0, float("inf"), float("nan")])
def test_rejects_invalid_tissue_volume(invalid_value: float) -> None:
    with pytest.raises(
        SimulationConfigurationError,
        match="^volume_l of .* is outside the numerical envelope of 0.01 to 10000 L",
    ):
        TissueGroup(
            name="test",
            volume_l=CompartmentVolume(invalid_value, name="volume_l"),
            perfusion_fraction=PerfusionFraction(0.2),
            tissue_gas_partition_coefficient=PartitionCoefficient(2.0),
        )


@pytest.mark.parametrize(
    ("factor", "checked_type"),
    [
        ("volume_l", "CompartmentVolume"),
        ("tissue_gas_partition_coefficient", "PartitionCoefficient"),
    ],
)
def test_a_capacity_factor_that_is_not_a_number_is_refused_under_its_own_name(
    factor: str, checked_type: str
) -> None:
    """Each factor of the capacity refuses a non-number by its own name, at its own write.

    This is the tissue's counterpart of the test of the same shape in
    `tests/unit/test_alveolar.py`. `capacity_l` multiplies the volume by the coefficient.
    While the amount's write read both factors before `__post_init__` had checked them, a
    `str` in either one came back as the multiplication's own `TypeError`, which named
    neither factor. Only a `require_a_number` call on each factor prevented that
    (`PL-544D`, found at review). Since `PL-19Y0`, each factor's own write checks it first.
    """

    fields: dict[str, object] = dict(
        name="test",
        volume_l=CompartmentVolume(2.0),
        perfusion_fraction=PerfusionFraction(0.2),
        tissue_gas_partition_coefficient=PartitionCoefficient(2.0),
    )
    fields[factor] = "2"

    with pytest.raises(
        TypeError, match=f"^test {factor} of '2' was not built as {checked_type}, it is str"
    ):
        TissueGroup(**fields)  # type: ignore[arg-type]


def test_a_rollback_restores_the_captured_amount_past_the_capacity_guard() -> None:
    """`restore_state` writes what the tissue held, whatever the capacity has become.

    This is the tissue's counterpart of the test of the same name in
    `tests/unit/test_alveolar.py` (`PL-544D`, found at review). The volume is written
    directly, bypassing its own guard, which since `PL-19Y0` would refuse it. The rollback
    then writes the captured amount, bypassing the capacity guard. The restored state is the
    one that the step began from, over capacity, and reading its fraction refuses it.
    """

    tissue = _build_tissue()
    tissue.set_partial_pressure_fraction(Fraction(0.4))
    captured = tissue.capture_state()
    tissue.set_partial_pressure_fraction(Fraction(0.5))
    object.__setattr__(tissue, "volume_l", CompartmentVolume(tissue.volume_l / 4))

    tissue.restore_state(captured)

    assert tissue.agent_amount_l == captured.agent_amount_l

    with pytest.raises(
        SimulationConfigurationError,
        match=r"^test partial_pressure_fraction of 1\.6\d* is outside 0 to 1",
    ):
        tissue.partial_pressure_fraction  # noqa: B018


def test_the_time_constant_is_formed_from_the_flow_it_is_given() -> None:
    """`time_constant_s` is $`60 V_i\\lambda_{i:b}/Q_i`$ at the flow passed in (`PL-HQF5`).

    The expected values are worked out by hand from the test tissue's
    parameters: a 2.0 L group with a tissue:blood coefficient of
    2.0 / 0.5 = 4.0. So 60 x 2.0 x 4.0 / 2.0 = 240 s at 2.0 L/min, and 96 s
    at 5.0 L/min. The test uses two flows, so a time constant formed at any single fixed flow fails.
    """

    tissue = _build_tissue()

    assert tissue.time_constant_s(_blood_flow(2.0), BLOOD_GAS) == pytest.approx(
        240.0, rel=1e-15, abs=0
    )
    assert tissue.time_constant_s(_blood_flow(5.0), BLOOD_GAS) == pytest.approx(
        96.0, rel=1e-15, abs=0
    )


@pytest.mark.parametrize("factor", [1e200, 1e-200])
def test_a_capacity_that_overflows_is_refused_at_build(factor: float) -> None:
    """A volume and a coefficient that multiply out of range are refused (`PL-FNH3`, `PL-8LQZ`).

    A volume and a tissue:gas coefficient of 1e200 once built a group whose capacity was `inf`,
    and a pair of 1e-200 built one whose capacity was 0.0. The numerical envelope now refuses
    each factor when it is built, so neither pair can reach a tissue group (`PL-QX2G`).
    """

    shown = re.escape(repr(factor))

    with pytest.raises(
        SimulationConfigurationError,
        match=rf"^test volume_l of {shown} is outside the numerical envelope of 0\.01 to 10000 L,",
    ):
        CompartmentVolume(factor, name="test volume_l")

    with pytest.raises(
        SimulationConfigurationError,
        match=(
            rf"^test tissue_gas_partition_coefficient of {shown} is outside the numerical "
            r"envelope of 0\.001 to 10000,"
        ),
    ):
        PartitionCoefficient(factor, name="test tissue_gas_partition_coefficient")


@pytest.mark.parametrize("simulation_step_s", [nextafter(1e-3, 0.0), 1e-6, 1e-14, 5e-324])
def test_a_tissue_cannot_be_stepped_alone_by_a_step_below_the_floor(
    simulation_step_s: float,
) -> None:
    """`PL-WP52`: a tissue group stepped on its own cannot take a step shorter than 1 ms.

    Rounding grows as the step shrinks in a tissue stepped alone, as it does in a run. A
    tissue built like this one, held at a fraction of 0.01 and stepped toward 0.02 at
    1 L/min, did not change at all over 10 000 steps of 1e-14 s, although the exact change
    is not zero. Such a step cannot be built as a `TimeStep`. The tissue refuses the same
    value passed as a bare `float`, and the amount it holds does not change. The lower bound
    itself is accepted, and so is a step of 1 s. The expected lower bound, 0.001 s, is
    written out here rather than read from `MINIMUM_TIME_STEP_S`.
    """

    tissue = _build_tissue()
    held_l = tissue.agent_amount_l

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
            rf"^test simulation_step_s of {re.escape(repr(simulation_step_s))} was not built "
            r"as TimeStep, it is float: "
        ),
    ):
        tissue.advance(Fraction(0.02), simulation_step_s, BLOOD_FLOW_L_MIN, BLOOD_GAS)  # type: ignore[arg-type]

    assert tissue.agent_amount_l == held_l

    tissue.advance(Fraction(0.02), TimeStep(0.001), BLOOD_FLOW_L_MIN, BLOOD_GAS)
    tissue.advance(Fraction(0.02), TimeStep(1.0), BLOOD_FLOW_L_MIN, BLOOD_GAS)

    assert tissue.agent_amount_l > held_l


@pytest.mark.parametrize(
    "simulation_step_s",
    [nextafter(MAXIMUM_ELAPSED_SIMULATION_TIME_S, inf), 1e6, 1.7976931348623157e308],
)
def test_a_tissue_cannot_be_stepped_alone_by_a_step_past_the_run_length(
    simulation_step_s: float,
) -> None:
    """A tissue group stepped on its own cannot take a step longer than 24 h (`PL-YT3T`).

    Every compartment stepped on its own has the same ceiling, which is the supported run
    length, because each takes its step as a `TimeStep`. Such a step cannot be built. The
    tissue group refuses the same value passed as a bare `float`, and the amount it holds
    does not change. The group accepts a step of exactly 86 400 s, which brings it to its
    equilibrium amount, 0.02 of its capacity. The test builds the step just past the ceiling
    from `MAXIMUM_ELAPSED_SIMULATION_TIME_S`. It writes out the expected ceiling and the
    refusal message as literal expected values, so a change to the run length fails this
    test on purpose (`PL-DPDG`).
    """

    tissue = _build_tissue()
    held_l = tissue.agent_amount_l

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
            rf"^test simulation_step_s of {re.escape(repr(simulation_step_s))} was not built "
            r"as TimeStep, it is float: "
        ),
    ):
        tissue.advance(Fraction(0.02), simulation_step_s, BLOOD_FLOW_L_MIN, BLOOD_GAS)  # type: ignore[arg-type]

    assert tissue.agent_amount_l == held_l

    tissue.advance(Fraction(0.02), TimeStep(86_400.0), BLOOD_FLOW_L_MIN, BLOOD_GAS)

    # A numerical limit: the closed form and the expected product each round a few
    # times, and 1e-15 is about 4.5 machine epsilons of the compared amount.
    assert tissue.agent_amount_l == pytest.approx(0.02 * tissue.capacity_l, rel=1e-15, abs=0.0)
