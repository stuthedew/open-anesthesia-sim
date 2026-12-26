"""Check what `capture_state()` covers, against the compartments themselves.

PL-026 made `AgentUptakeSystem.advance()` transactional by capturing every
dynamic value before the step and restoring it on failure. `docs/
WORKING_NOTES.md` records the one real risk in that design: a snapshot that
silently stops covering everything. Suppose a field is added to a compartment
later, with no matching line in its `capture_state()`. A restore would then be
partial but look complete. Unlike the failure that the restore exists to
prevent, this failure is invisible, because the values it leaves behind are
the ones the failed step wrote.

Nothing about the model can decide whether a new field is trajectory or a
setting. A person has to decide. So these tests make the decision
*unavoidable* rather than trying to make it automatically. Every field of
every compartment is classified in the table below, and three things are
checked against it:

1. the classification covers the compartment exactly, so a new field of any
   kind fails here until it is classified;
2. `restore_state()` restores exactly the fields classified as run state;
   and
3. `reset()` clears exactly those same fields, which is the cross-check. A
   new dynamic field that is wired into `reset()`, as it must be for Reset to
   work, but not into `capture_state()` fails this check.

The perturbation below writes fields directly rather than through their
setters. That is deliberate: what is being measured is which fields a method
writes, and most fields have no setter. The write itself refuses whatever the
field's constructor would refuse (`PL-LBQY`, `PL-19Y0`). So each value written
must be one that the field accepts. A value of a checked type is built as that
type again: a flow is raised by one liter a minute, and a percent or a
fraction is halved. An amount of agent is halved too, and each compartment
below is built holding little enough agent to leave room for that.
"""

import sys
from collections.abc import Callable
from dataclasses import dataclass, fields
from types import FrameType
from typing import TYPE_CHECKING, Any

import pytest

from anesthesia_sim.core.agent_amount import AgentAmount, AgentChange
from anesthesia_sim.core.agent_simulation_validation import AgentSimulationValidator
from anesthesia_sim.core.alveolar import AlveolarCompartment
from anesthesia_sim.core.blood import VenousBloodCompartment
from anesthesia_sim.core.blood_flow import PerfusionFraction
from anesthesia_sim.core.circuit import BreathingCircuit, DeliverableFreshGasFlowRange
from anesthesia_sim.core.concentration import Fraction, Percent
from anesthesia_sim.core.exceptions import SimulationConfigurationError
from anesthesia_sim.core.governing_equations import (
    TISSUE_GROUP_COUNT,
    TissueGroupEquationSettings,
    UptakeEquationSettings,
)
from anesthesia_sim.core.matrix_exponential import SquaringCount
from anesthesia_sim.core.numerical_envelope import CompartmentVolume, PartitionCoefficient
from anesthesia_sim.core.patient import PatientCompartmentsState
from anesthesia_sim.core.rounding import SquaringAllowance
from anesthesia_sim.core.supported_ranges import AlveolarVentilation, CardiacOutput, FreshGasFlow
from anesthesia_sim.core.tissue import TissueGroup
from anesthesia_sim.core.uptake_system import AgentUptakeSystem, AgentUptakeSystemState

if TYPE_CHECKING:
    from _typeshed import TraceFunction


@dataclass(frozen=True)
class _Compartment:
    """One compartment and the classification of every field it declares."""

    label: str
    build: Callable[[], Any]
    run_state_fields: frozenset[str]
    setting_fields: frozenset[str]
    rescaled_by_restore: frozenset[str] = frozenset()
    """Run-state fields that a restore rescales, rather than copies, once a setting has moved.

    The circuit stores its agent as a fraction of its volume. Once the volume has moved, a
    restore puts back the captured amount, so the fraction it writes differs from the one
    captured (`PL-QG52`). `test_a_restore_after_a_circuit_volume_change_conserves_agent`
    checks that amount.
    """


# Every compartment below is built mid-run rather than empty, and no two run
# state values are the same number. An empty compartment would let a
# `capture_state()` that returned a hardcoded default pass as a correct one,
# because the default and the captured value would agree.


def _breathing_circuit() -> BreathingCircuit:
    """Build a circuit with a machine range declared, unlike every shipped profile.

    `data/machines/reference_circle_system.json` records `None` for the range.
    A `None` here would make the perturbation below untestable, because there
    is no second value of `NoneType` to write. Declaring a range costs nothing
    and measures more. The field is a setting, so a rollback that restored it
    would swap the machine under a run in progress (`PL-8PS6`).
    """

    return BreathingCircuit(
        circuit_volume_l=CompartmentVolume(6.0),
        max_delivered_concentration_percent=Percent(100.0),
        inspired_partial_pressure_fraction=Fraction(0.013),
        deliverable_fresh_gas_flow_range=DeliverableFreshGasFlowRange(
            minimum_l_min=0.5, maximum_l_min=8.0
        ),
    )


def _alveolar_compartment() -> AlveolarCompartment:
    return AlveolarCompartment(
        gas_volume_l=CompartmentVolume(2.5),
        alveolar_ventilation_l_min=AlveolarVentilation(4.0),
        agent_amount_l=AgentAmount(0.029),
    )


def _tissue_group() -> TissueGroup:
    return TissueGroup(
        name="vessel_rich",
        volume_l=CompartmentVolume(6.0),
        perfusion_fraction=PerfusionFraction(1.0),
        tissue_gas_partition_coefficient=PartitionCoefficient(1.14),
        agent_amount_l=AgentAmount(0.41),
    )


def _venous_blood() -> VenousBloodCompartment:
    return VenousBloodCompartment(
        volume_l=CompartmentVolume(5.0),
        blood_gas_partition_coefficient=PartitionCoefficient(0.65),
        agent_amount_l=AgentAmount(0.23),
    )


def _agent_simulation_validator() -> AgentSimulationValidator:
    validator = AgentSimulationValidator(
        initial_agent_l=AgentAmount(0.31),
        delivered_agent_l=AgentAmount(0.79),
        exhausted_agent_l=AgentAmount(0.17),
    )
    # A squaring allowance is halved when it is perturbed, and zero halved is
    # still zero. One step of 22 squarings gives it a value that halving
    # changes and keeps inside its limit (`PL-TLKY`).
    validator.record_step_squarings(SquaringCount(22))

    return validator


COMPARTMENTS = (
    _Compartment(
        label="BreathingCircuit",
        build=_breathing_circuit,
        run_state_fields=frozenset({"inspired_partial_pressure_fraction"}),
        rescaled_by_restore=frozenset({"inspired_partial_pressure_fraction"}),
        setting_fields=frozenset(
            {
                "circuit_volume_l",
                "fresh_gas_flow_l_min",
                "delivered_concentration_percent",
                "max_delivered_concentration_percent",
                "deliverable_fresh_gas_flow_range",
            }
        ),
    ),
    _Compartment(
        label="AlveolarCompartment",
        build=_alveolar_compartment,
        run_state_fields=frozenset({"agent_amount_l"}),
        setting_fields=frozenset({"gas_volume_l", "alveolar_ventilation_l_min"}),
    ),
    _Compartment(
        label="TissueGroup",
        build=_tissue_group,
        run_state_fields=frozenset({"agent_amount_l"}),
        setting_fields=frozenset(
            {"name", "volume_l", "perfusion_fraction", "tissue_gas_partition_coefficient"}
        ),
    ),
    _Compartment(
        label="VenousBloodCompartment",
        build=_venous_blood,
        run_state_fields=frozenset({"agent_amount_l"}),
        setting_fields=frozenset({"volume_l", "blood_gas_partition_coefficient"}),
    ),
    _Compartment(
        label="AgentSimulationValidator",
        build=_agent_simulation_validator,
        # `initial_agent_l` is run state rather than a setting. It anchors the
        # current accounting period, and `reset()` writes it. Everywhere else
        # in `core/`, `reset()` is what clears run state. The two compensation
        # terms are run state too, because a running total is not complete
        # without its own compensation term (`PL-XST1`). The squaring allowance
        # is run state as well: it is part of the limit the next step is held
        # to, and reset() clears it with the period (`PL-TLKY`).
        run_state_fields=frozenset(
            {
                "initial_agent_l",
                "delivered_agent_l",
                "exhausted_agent_l",
                "delivered_compensation_l",
                "exhausted_compensation_l",
                "squaring_allowance",
            }
        ),
        setting_fields=frozenset(),
    ),
)


def _perturb(value: object) -> object:
    """Return a value that its field accepts and that is sure to differ from the one given."""

    if isinstance(value, str):
        return f"{value} (perturbed)"

    if isinstance(value, (FreshGasFlow, AlveolarVentilation, CardiacOutput)):
        # Arithmetic on a flow gives a plain float, which the field refuses at
        # the write. So the perturbed flow is built as its type again.
        return type(value)(value + 1.0)

    if isinstance(value, (CompartmentVolume, PartitionCoefficient)):
        # A volume or a coefficient is halved, as it was while it was a plain float. Arithmetic
        # on it gives a plain float, so the halved value is built as its type again.
        return type(value)(value / 2.0)

    if isinstance(value, (Percent, Fraction)):
        # The value is halved rather than raised. A fraction has no room above
        # 1, and a vaporizer maximum of 100% has no room above 100. A dial of
        # zero moves to 1%, which is less than the halved maximum written
        # after it.
        return type(value)(value / 2.0 if value else 1.0)

    if isinstance(value, PerfusionFraction):
        # A perfusion fraction is halved, because it has no room above 1, and the halved
        # value is built as its type again.
        return PerfusionFraction(value / 2.0)

    if isinstance(value, SquaringAllowance):
        # An allowance is halved, because one above the most a run can carry is
        # refused. Arithmetic on it gives a plain float, so the halved value is
        # built as its type again.
        return SquaringAllowance(value / 2.0)

    if isinstance(value, AgentAmount):
        # An amount is halved, because a compartment refuses an amount above its capacity.
        # An amount of zero moves to 1 L. Arithmetic on it gives a plain float, so the new
        # amount is built as its type again.
        return AgentAmount(value / 2.0 if value else 1.0)

    if isinstance(value, AgentChange):
        # A change is the validator's compensation term, which may take any finite value.
        # A term of zero moves to 1 L. Arithmetic on it gives a plain float, so the new
        # term is built as its type again.
        return AgentChange(value / 2.0 if value else 1.0)

    if isinstance(value, DeliverableFreshGasFlowRange):
        return DeliverableFreshGasFlowRange(
            minimum_l_min=value.minimum_l_min + 1.0, maximum_l_min=value.maximum_l_min + 1.0
        )

    raise AssertionError(f"no perturbation defined for {type(value).__name__}")


def _perturb_every_field(compartment: Any) -> dict[str, object]:
    """Write a different value into every field, and return the values written."""

    perturbed: dict[str, object] = {}

    for compartment_field in fields(compartment):
        original = getattr(compartment, compartment_field.name)
        replacement = _perturb(original)

        assert replacement != original, compartment_field.name

        if compartment_field.name in (
            "perfusion_fraction",
            "tissue_gas_partition_coefficient",
            "blood_gas_partition_coefficient",
        ):
            # A tissue's perfusion fraction and tissue:gas coefficient, and the
            # venous pool's blood:gas coefficient, can each be written only once,
            # when the compartment is built (`PL-Z0HN`, `PL-DQL9`). So the changed
            # value is written in a way that bypasses that guard.
            object.__setattr__(compartment, compartment_field.name, replacement)
        else:
            setattr(compartment, compartment_field.name, replacement)
        perturbed[compartment_field.name] = replacement

    return perturbed


def _fields_restored_to_their_original_value(compartment: Any) -> frozenset[str]:
    """Return the fields a capture-then-restore round trip brings back.

    Each field is compared with the value the compartment started with, not
    with "was written at all". So a `capture_state()` that records a constant
    instead of reading the field fails here.
    """

    state = compartment.capture_state()
    original = {
        compartment_field.name: getattr(compartment, compartment_field.name)
        for compartment_field in fields(compartment)
    }

    _perturb_every_field(compartment)
    compartment.restore_state(state)

    return frozenset(
        name for name, value in original.items() if getattr(compartment, name) == value
    )


def _fields_written_back_by(compartment: Any, recover: Callable[[], None]) -> frozenset[str]:
    """Perturb every field, then return the fields that `recover()` overwrites."""

    perturbed = _perturb_every_field(compartment)
    recover()

    return frozenset(
        name for name, value in perturbed.items() if getattr(compartment, name) != value
    )


@pytest.mark.parametrize("compartment", COMPARTMENTS, ids=lambda case: case.label)
def test_every_compartment_field_is_classified(compartment: _Compartment) -> None:
    """A field that is neither run state nor a setting fails here first.

    This is the test that gives the other two their meaning. They compare
    behavior against the table, and this one checks the table against the code.
    """

    declared = {compartment_field.name for compartment_field in fields(compartment.build())}

    assert not (compartment.run_state_fields & compartment.setting_fields)
    assert compartment.run_state_fields | compartment.setting_fields == declared


@pytest.mark.parametrize("compartment", COMPARTMENTS, ids=lambda case: case.label)
def test_capture_and_restore_cover_exactly_the_run_state(compartment: _Compartment) -> None:
    """Every dynamic field comes back, and no setting is undone with it."""

    built = compartment.build()

    restored = _fields_restored_to_their_original_value(built)

    assert restored == compartment.run_state_fields - compartment.rescaled_by_restore


@pytest.mark.parametrize("compartment", COMPARTMENTS, ids=lambda case: case.label)
def test_reset_clears_exactly_what_capture_state_captures(compartment: _Compartment) -> None:
    """Cross-check the two lists that have to agree.

    `reset()` and `capture_state()` are written independently, and they answer
    the same question: which values carry the run rather than describe the
    model. So each one audits the other. This test catches a dynamic field that
    was added to one and not the other.
    """

    built = compartment.build()

    cleared = _fields_written_back_by(built, built.reset)

    assert cleared == compartment.run_state_fields


def _capturable_field_names(composite: Any) -> frozenset[str]:
    """Return the names of a composite's fields that are themselves capturable."""

    return frozenset(
        composite_field.name
        for composite_field in fields(composite)
        if hasattr(getattr(composite, composite_field.name), "capture_state")
    )


def test_the_patient_state_covers_every_patient_compartment() -> None:
    """A fourth tissue group could not be added without also being captured."""

    patient = AgentUptakeSystem.for_agent("sevoflurane").patient

    assert {f.name for f in fields(patient)} == {
        "cardiac_output_l_min",
        "vessel_rich",
        "muscle",
        "fat",
        "venous_blood",
    }
    assert {f.name for f in fields(PatientCompartmentsState)} == _capturable_field_names(patient)

    # Cardiac output is the one field left out, deliberately. It is a setting
    # that the user owns, and every tissue blood flow is derived from it. So
    # restoring it would undo a change that the run had accepted.
    assert "cardiac_output_l_min" not in {f.name for f in fields(PatientCompartmentsState)}


DERIVED_SYSTEM_FIELDS = frozenset({"_cached_propagator"})
"""The system's fields that carry no trajectory and are deliberately not captured.

The cached propagator is a function of the settings
alone. A step never writes the settings, and a rollback never restores them,
so the cache is still correct for whatever state a rollback leaves. The field
is named here rather than filtered out by a rule, so that adding a field is
still a test failure that someone has to resolve. The guard below only means
something if a genuinely dynamic field cannot join this set by accident.
"""


def test_the_system_state_covers_every_part_of_the_system() -> None:
    """Apply the same guard one level up, where a sixth compartment would be added."""

    system = AgentUptakeSystem.for_agent("sevoflurane")
    field_names = {f.name for f in fields(system)}

    assert {f.name for f in fields(AgentUptakeSystemState)} == _capturable_field_names(system)
    assert field_names - DERIVED_SYSTEM_FIELDS == _capturable_field_names(system)
    assert DERIVED_SYSTEM_FIELDS <= field_names, (
        "a field named here as derived no longer exists; remove it from "
        "DERIVED_SYSTEM_FIELDS rather than leaving the exemption standing"
    )


def test_a_rollback_across_a_setting_change_rebuilds_the_propagator() -> None:
    """A step after a rollback uses the propagator for the settings in force now.

    The exemption above is safe only if this is true. A rollback restores the
    trajectory and leaves the settings as they are, so the propagator cached
    before the rollback may belong to settings that have since moved. Here the
    cache holds the matrix for the first cardiac output when the setting
    changes and the state is restored. The next step must match a system that
    has never stepped, so has no cached propagator, given the new setting and
    the same state. A cache that is never rebuilt fails the comparison.

    The second half checks the other direction. With no setting changed, the
    restore leaves the cached propagator in place, because nothing has made it
    wrong.
    """

    rolled_back = AgentUptakeSystem.for_agent("sevoflurane")
    rolled_back.advance()
    captured = rolled_back.capture_state()
    rolled_back.advance()
    rolled_back.set_cardiac_output(CardiacOutput(10.0))
    rolled_back.restore_state(captured)
    rolled_back.advance()

    never_stepped = AgentUptakeSystem.for_agent("sevoflurane")
    never_stepped.set_cardiac_output(CardiacOutput(10.0))
    never_stepped.restore_state(captured)
    never_stepped.advance()

    assert rolled_back.state_vector() == never_stepped.state_vector()
    assert rolled_back.total_stored_agent_l == never_stepped.total_stored_agent_l

    unchanged = AgentUptakeSystem.for_agent("sevoflurane")
    unchanged.advance()
    captured = unchanged.capture_state()
    unchanged.advance()
    cached = unchanged._cached_propagator
    unchanged.restore_state(captured)

    assert cached is not None
    assert unchanged._cached_propagator is cached


def test_steps_at_the_same_settings_share_one_propagator() -> None:
    """The matrix exponential is formed once for each stretch of constant settings.

    A record stored under a key that never matches would give the right values
    and form the exponential again at every step.
    """

    system = AgentUptakeSystem.for_agent("sevoflurane")
    system.advance()
    stored = system._cached_propagator
    system.advance()

    assert stored is not None
    assert stored.key == system.settings_key()
    assert system._cached_propagator is stored


def test_restoring_the_system_cannot_raise_on_a_state_a_run_produced() -> None:
    """Rollback runs while a failure is already being handled.

    For that reason it restores by direct field assignment. The behavior worth
    pinning is the consequence. A state captured from a real run restores onto
    a system whose settings have since moved, without consulting a guard that
    could reject it.
    """

    system = AgentUptakeSystem.for_agent("sevoflurane")

    system.advance()

    state = system.capture_state()

    system.set_cardiac_output(CardiacOutput(10.0))
    system.set_fresh_gas_flow(FreshGasFlow(0.5))
    system.set_alveolar_ventilation(AlveolarVentilation(1.0))
    system.circuit.set_circuit_volume(CompartmentVolume(0.5))

    system.restore_state(state)

    restored = system.capture_state()
    assert restored.alveoli == state.alveoli
    assert restored.patient == state.patient
    assert restored.agent_simulation_validator == state.agent_simulation_validator
    assert system.circuit.agent_amount_l == pytest.approx(
        state.circuit.agent_amount_l, rel=1e-15, abs=0
    )

    # The settings the rollback must not have touched.
    assert system.patient.cardiac_output_l_min == 10.0
    assert system.circuit.fresh_gas_flow_l_min == 0.5
    assert system.alveoli.alveolar_ventilation_l_min == 1.0
    assert system.circuit.circuit_volume_l == 0.5


def test_a_restore_after_a_circuit_volume_change_conserves_agent() -> None:
    """A restore puts back the agent captured, whatever the circuit volume is now (`PL-QG52`).

    The circuit once captured only its fraction. After a change from 6 L to 0.5 L, a restore
    left 1.1e-4 L of the 1.3e-3 L stored, and the next `advance()` raised
    `AgentSimulationValidationError` with 1.2e-3 L unaccounted. The test restores after the
    same change, checks that the agent stored equals the agent captured, and advances once.
    """

    system = AgentUptakeSystem.for_agent("sevoflurane")

    system.advance()

    state = system.capture_state()
    stored_before_l = system.total_stored_agent_l
    circuit_before_l = system.circuit.agent_amount_l

    system.circuit.set_circuit_volume(CompartmentVolume(0.5))
    system.restore_state(state)

    assert system.circuit.circuit_volume_l == 0.5
    assert system.circuit.agent_amount_l == pytest.approx(circuit_before_l, rel=1e-15, abs=0)
    assert system.total_stored_agent_l == pytest.approx(stored_before_l, rel=1e-15, abs=0)

    system.advance()


def test_a_restore_with_the_volume_unchanged_puts_the_captured_fraction_back_exactly() -> None:
    """A rollback inside one call restores the fraction bit for bit, not through the amount."""

    system = AgentUptakeSystem.for_agent("sevoflurane")

    system.advance()

    state = system.capture_state()
    system.advance()
    system.restore_state(state)

    assert system.capture_state() == state


def test_a_restore_into_a_circuit_too_small_for_the_captured_agent_is_refused() -> None:
    """The amount captured cannot fit, so the restore refuses before it writes anything."""

    system = AgentUptakeSystem.for_agent("sevoflurane")
    system.circuit.set_agent_amount(0.5)
    state = system.capture_state()
    system.circuit.set_agent_amount(0.0)
    system.circuit.set_circuit_volume(CompartmentVolume(0.25))
    before = system.capture_state()

    with pytest.raises(SimulationConfigurationError, match="^circuit agent_amount_l of 0.5 L"):
        system.restore_state(state)

    assert system.capture_state() == before


# `PL-R460`: the propagator cache is keyed on a raw tuple of floats rather than
# on `UptakeEquationSettings`. Building the settings object cost 7.2 us of a
# 33 us step, to answer a question whose answer is "no" on all but a few steps
# of a run. The key is safe only while it stays a bijection of the settings. If
# it stops being one, the failure is the kind this file exists for: silent, and
# invisible in the values it leaves behind. A setting with no entry in the key
# could change without the key moving, and the run would keep propagating with
# the matrix for the old setting.


def test_the_propagator_cache_key_covers_every_equation_setting() -> None:
    """One key entry per settings field, counted rather than trusted.

    `tissues` expands to its groups instead of contributing one entry.
    `TissueGroupEquationSettings.name` contributes none, because
    `build_system_matrix()` never reads it. Hence the `- 1` in each count.
    Adding a field to either settings class without an entry in
    `settings_key()` fails here. The step is no part of the key, because a run
    takes only the one step (`PL-SZ6G`).
    """

    system = AgentUptakeSystem.for_agent("sevoflurane")

    scalar_settings = len(fields(UptakeEquationSettings)) - 1
    per_tissue = len(fields(TissueGroupEquationSettings)) - 1
    expected = scalar_settings + TISSUE_GROUP_COUNT * per_tissue

    assert len(system.settings_key()) == expected
    assert len(system.equation_settings().tissues) == TISSUE_GROUP_COUNT


@pytest.mark.parametrize(
    ("move", "description"),
    [
        (lambda s: s.circuit.set_circuit_volume(CompartmentVolume(7.0)), "circuit volume"),
        (lambda s: setattr(s.alveoli, "gas_volume_l", CompartmentVolume(3.0)), "alveolar volume"),
        (
            lambda s: setattr(s.patient.venous_blood, "volume_l", CompartmentVolume(6.0)),
            "venous volume",
        ),
        (lambda s: s.set_fresh_gas_flow(FreshGasFlow(3.0)), "fresh gas flow"),
        (lambda s: s.set_alveolar_ventilation(AlveolarVentilation(5.0)), "alveolar ventilation"),
        (lambda s: s.set_cardiac_output(CardiacOutput(6.0)), "cardiac output"),
        (
            # The pool refuses a second write of its coefficient (`PL-DQL9`), so the
            # move bypasses that guard to show that the key still reads the field.
            lambda s: object.__setattr__(
                s.patient.venous_blood, "blood_gas_partition_coefficient", PartitionCoefficient(0.9)
            ),
            "blood:gas partition coefficient",
        ),
        (
            lambda s: s.set_delivered_concentration_percent(Percent(3.0)),
            "delivered concentration percent",
        ),
        (
            lambda s: setattr(s.circuit, "max_delivered_concentration_percent", Percent(10.0)),
            "the vaporizer maximum, which no equation reads and the record carries (PL-BBMG)",
        ),
        (
            lambda s: setattr(s.patient.tissues[0], "volume_l", CompartmentVolume(9.0)),
            "a tissue volume",
        ),
        (
            lambda s: object.__setattr__(
                s.patient.tissues[1], "perfusion_fraction", PerfusionFraction(0.2)
            ),
            "a tissue blood flow, moved through a perfusion fraction written past its guard",
        ),
        (
            lambda s: object.__setattr__(
                s.patient.tissues[2], "tissue_gas_partition_coefficient", PartitionCoefficient(90.0)
            ),
            "a tissue partition coefficient, moved through a tissue:gas coefficient written "
            "past its guard",
        ),
    ],
)
def test_moving_any_setting_moves_the_propagator_cache_key(
    move: Callable[[AgentUptakeSystem], None], description: str
) -> None:
    """Check the property that the counting test above cannot establish.

    Where no setter exists, the case writes straight onto the compartment. That
    path has no guard of its own, and it is the one the key exists to catch.
    `_step_propagator()` compares values rather than trusting a setter to
    invalidate the cache. So a setting changed around the control surface must
    move the key just the same.
    """

    system = AgentUptakeSystem.for_agent("sevoflurane")
    before = system.settings_key()

    move(system)

    assert system.settings_key() != before, f"{description} left the key unchanged"


def test_a_step_after_a_setting_moved_propagates_with_the_new_matrix() -> None:
    """Check end to end that the key change affects the propagator, not just the tuple.

    Both systems take one step, have their ventilation changed, and take a
    second step. They differ only in that `rebuilt` has its propagator cache
    cleared before the second step, so it must build the matrix afresh. The
    two must agree. If the cache in `changed` returned the stale propagator,
    they would not.
    """

    changed = AgentUptakeSystem.for_agent("sevoflurane")
    changed.advance()
    changed.set_alveolar_ventilation(AlveolarVentilation(8.0))
    changed.advance()

    rebuilt = AgentUptakeSystem.for_agent("sevoflurane")
    rebuilt.advance()
    rebuilt.set_alveolar_ventilation(AlveolarVentilation(8.0))
    rebuilt._cached_propagator = None
    rebuilt.advance()

    assert changed.state_vector() == rebuilt.state_vector()


class _Interrupted(BaseException):
    """What `_step_interrupted_at_line` raises, and no code under test catches."""


def _step_interrupted_at_line(system: AgentUptakeSystem, number: int) -> bool:
    """Take one step, and raise an exception just before one line of `_step_propagator`.

    An exception can arrive between any two lines, as `KeyboardInterrupt` and
    `MemoryError` do. So making only the calls fail would miss a fault between
    two assignments.

    Args:
        system: The system to step.
        number: Which line to interrupt, counted from zero as they run.

    Returns:
        Whether the step was interrupted. False means that fewer lines ran, so
        the step completed.
    """

    lines_seen = 0

    def trace_line(_frame: FrameType, event: str, _argument: object) -> TraceFunction:
        nonlocal lines_seen

        if event == "line":
            if lines_seen == number:
                raise _Interrupted

            lines_seen += 1

        return trace_line

    def trace_call(frame: FrameType, _event: str, _argument: object) -> TraceFunction | None:
        # The name is searched for rather than compared, because the mutation
        # check runs a renamed copy of the function.
        return trace_line if "_step_propagator" in frame.f_code.co_name else None

    previous = sys.gettrace()
    sys.settrace(trace_call)

    try:
        system.advance()
    except _Interrupted:
        return True
    finally:
        sys.settrace(previous)

    return False


def test_a_step_interrupted_while_it_builds_a_propagator_leaves_no_wrong_one_behind() -> None:
    """Wherever the rebuild is interrupted, later steps use the matrix of the setting in force.

    The dial is raised, and the step that would build the raised dial's matrix
    is interrupted. The matrix was once stored one line before the settings it
    belonged to. An interruption between the two, with the dial then put back,
    left the raised dial's matrix under the old dial's settings, and every
    later step used it (`PL-TFLW`). So the dial is put back in one system here,
    and the steps must give what a system whose dial was never touched gives.
    In another the dial stays raised, and the steps must give what a system
    that was never interrupted gives. That fails if the new settings are
    stored before their matrix.
    """

    untouched = AgentUptakeSystem.for_agent("sevoflurane")
    untouched.advance()
    untouched.advance()
    raised = AgentUptakeSystem.for_agent("sevoflurane")
    raised.advance()
    raised.set_delivered_concentration_percent(Percent(8.0))
    raised.advance()
    lines_interrupted = 0

    while True:
        system = AgentUptakeSystem.for_agent("sevoflurane")
        dial = system.circuit.delivered_concentration_percent
        system.advance()
        system.set_delivered_concentration_percent(Percent(8.0))

        if not _step_interrupted_at_line(system, lines_interrupted):
            break

        system.set_delivered_concentration_percent(dial)
        system.advance()
        interrupted_at = f"interrupted before line {lines_interrupted} of the rebuild"
        assert system.state_vector() == untouched.state_vector(), interrupted_at
        assert system._cached_propagator == untouched._cached_propagator, interrupted_at

        still_raised = AgentUptakeSystem.for_agent("sevoflurane")
        still_raised.advance()
        still_raised.set_delivered_concentration_percent(Percent(8.0))
        assert _step_interrupted_at_line(still_raised, lines_interrupted)
        still_raised.advance()
        assert still_raised.state_vector() == raised.state_vector(), interrupted_at
        assert still_raised._cached_propagator == raised._cached_propagator, interrupted_at
        lines_interrupted += 1

    # The key, the test of it, and at least one line that builds the record.
    assert lines_interrupted >= 3
