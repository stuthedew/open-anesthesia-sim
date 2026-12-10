"""Check the system matrix entry by entry against the equations it transcribes.

`build_system_matrix` is the whole model, so its main risk is a mistyped
index or sign. A matrix that is wrong in one entry still produces a smooth,
plausible trajectory. The reference gates would catch the error only as a
number that disagrees with the oracle, without saying where the error is.

So every expected value below is written out from `docs/MODEL.md`
§ "Equations", independently of the module under test. The settings
are chosen so that no two rates share a value, and so a transposed index
cannot pass. The propagator depends on three structural properties: the
matrix is Metzler, the unit state is constant, and the compartments conserve
agent. These are asserted separately, because they are true for every
parameter set and not only for these numbers.
"""

import copy
import io
import pickle
import re
from dataclasses import fields
from itertools import product
from math import exp, inf, nan, nextafter
from pathlib import Path
from types import SimpleNamespace
from typing import NamedTuple

import numpy
import pytest
from test_checked_number import _tampered

from anesthesia_sim.core.agent_amount import AgentAmount, AgentChange
from anesthesia_sim.core.blood_flow import BloodFlow, PerfusionFraction
from anesthesia_sim.core.concentration import Fraction, Percent, fraction_from_percent
from anesthesia_sim.core.exceptions import SimulationConfigurationError
from anesthesia_sim.core.governing_equations import (
    ALVEOLAR_FRACTION,
    DELIVERED_AGENT_L,
    EXHAUSTED_AGENT_L,
    FIRST_TISSUE_FRACTION,
    INSPIRED_FRACTION,
    MAXIMUM_CUMULATIVE_AGENT_L,
    STATE_SIZE,
    TISSUE_GROUP_COUNT,
    UNIT_STATE,
    VENOUS_FRACTION,
    StateVector,
    TissueGroupEquationSettings,
    UptakeEquationSettings,
    build_system_matrix,
    require_state_vector,
)
from anesthesia_sim.core.matrix_exponential import matrix_exponential
from anesthesia_sim.core.numerical_envelope import CompartmentVolume, PartitionCoefficient
from anesthesia_sim.core.parameters import (
    AGENT_DATA_FILENAMES,
    MACHINE_DATA_FILENAMES,
    require_perfusion_fractions_sum_to_one,
)
from anesthesia_sim.core.rounding import FLOW_FRACTION_TOLERANCE
from anesthesia_sim.core.simulation_step import SIMULATION_STEP_S
from anesthesia_sim.core.supported_ranges import (
    MAXIMUM_ALVEOLAR_VENTILATION_L_MIN,
    MAXIMUM_CARDIAC_OUTPUT_L_MIN,
    MAXIMUM_FRESH_GAS_FLOW_L_MIN,
    MINIMUM_ALVEOLAR_VENTILATION_L_MIN,
    MINIMUM_CARDIAC_OUTPUT_L_MIN,
    MINIMUM_FRESH_GAS_FLOW_L_MIN,
    AlveolarVentilation,
    CardiacOutput,
    FreshGasFlow,
    TimeStep,
)
from anesthesia_sim.core.units import SECONDS_PER_MINUTE
from anesthesia_sim.core.uptake_system import AgentUptakeSystem

# These values are deliberately unlike each other and unlike the reference
# adult's. Every volume, flow and coefficient below is distinct, so an entry
# written into the wrong row or column lands on a value that nothing else has.
CIRCUIT_VOLUME_L = CompartmentVolume(6.0)
ALVEOLAR_VOLUME_L = CompartmentVolume(2.5)
VENOUS_VOLUME_L = CompartmentVolume(3.5)
FRESH_GAS_FLOW_L_MIN = FreshGasFlow(4.2)
ALVEOLAR_VENTILATION_L_MIN = AlveolarVentilation(6.6)
CARDIAC_OUTPUT_L_MIN = CardiacOutput(7.8)
FRESH_GAS_FLOW_L_S = FRESH_GAS_FLOW_L_MIN / SECONDS_PER_MINUTE
ALVEOLAR_VENTILATION_L_S = ALVEOLAR_VENTILATION_L_MIN / SECONDS_PER_MINUTE
CARDIAC_OUTPUT_L_S = CARDIAC_OUTPUT_L_MIN / SECONDS_PER_MINUTE
BLOOD_GAS = PartitionCoefficient(0.65)
DELIVERED_PERCENT = Percent(2.0)
DELIVERED_FRACTION = fraction_from_percent(DELIVERED_PERCENT)
MAX_DELIVERED_PERCENT = Percent(8.0)
"""Sevoflurane's vaporizer maximum, which the `PL-BBMG` reproduction exceeded."""


def _blood_flow(l_min: float) -> BloodFlow:
    """Return a blood flow of exactly `l_min`, as the whole of a cardiac output of that size.

    A `BloodFlow` is built only from a cardiac output and a perfusion fraction
    (`PL-GKG4`). A fraction of 1 multiplies the cardiac output by 1.0, which
    changes no `float`, so each test keeps the flow it states.
    """

    return BloodFlow(CardiacOutput(l_min), PerfusionFraction(1.0))


TISSUES = (
    ("vessel_rich", CompartmentVolume(6.0), _blood_flow(5.85), PartitionCoefficient(1.7)),
    ("muscle", CompartmentVolume(33.0), _blood_flow(1.482), PartitionCoefficient(2.9)),
    ("fat", CompartmentVolume(14.5), _blood_flow(0.468), PartitionCoefficient(51.0)),
)
"""(name, volume_l, blood_flow_l_min, tissue:blood coefficient) for each group.

The three flows sum to `CARDIAC_OUTPUT_L_MIN`, as the venous balance requires
and `UptakeEquationSettings` now checks. They are otherwise unlike each other
and unlike every other constant here, so a transposed index cannot pass.
"""


# The end of a shared guard's refusal message, which names the refused value
# and the reason (`PL-T137`). The guard's own tests pin each reason. The tests
# here pin the field name.
REFUSAL_REASON = r", and [^ ]+ is (?:not finite|not greater than zero|negative)$"


def _settings(**overrides: object) -> UptakeEquationSettings:
    fields: dict[str, object] = {
        "circuit_volume_l": CIRCUIT_VOLUME_L,
        "alveolar_volume_l": ALVEOLAR_VOLUME_L,
        "venous_volume_l": VENOUS_VOLUME_L,
        "fresh_gas_flow_l_min": FRESH_GAS_FLOW_L_MIN,
        "alveolar_ventilation_l_min": ALVEOLAR_VENTILATION_L_MIN,
        "cardiac_output_l_min": CARDIAC_OUTPUT_L_MIN,
        "blood_gas_partition_coefficient": BLOOD_GAS,
        "delivered_concentration_percent": DELIVERED_PERCENT,
        "max_delivered_concentration_percent": MAX_DELIVERED_PERCENT,
        "tissues": tuple(
            TissueGroupEquationSettings(
                name=name,
                volume_l=volume_l,
                blood_flow_l_min=blood_flow_l_min,
                tissue_blood_partition_coefficient=tissue_blood,
            )
            for name, volume_l, blood_flow_l_min, tissue_blood in TISSUES
        ),
    }
    fields.update(overrides)

    return UptakeEquationSettings(**fields)  # type: ignore[arg-type]


class Flow(NamedTuple):
    """One flow field, with its checked type, its supported range and a reproduced bad value.

    The range is the closed interval that the type admits. The bad value is
    the one that `PL-HSFV` found a record holding on 2026-10-04.
    """

    field: str
    flow_type: type[float]
    minimum: float
    maximum: float
    reproduced_l_min: float


SUPPORTED_FLOWS = (
    Flow(
        "fresh_gas_flow_l_min",
        FreshGasFlow,
        MINIMUM_FRESH_GAS_FLOW_L_MIN,
        MAXIMUM_FRESH_GAS_FLOW_L_MIN,
        500.0,
    ),
    Flow(
        "alveolar_ventilation_l_min",
        AlveolarVentilation,
        MINIMUM_ALVEOLAR_VENTILATION_L_MIN,
        MAXIMUM_ALVEOLAR_VENTILATION_L_MIN,
        200.0,
    ),
    Flow(
        "cardiac_output_l_min",
        CardiacOutput,
        MINIMUM_CARDIAC_OUTPUT_L_MIN,
        MAXIMUM_CARDIAC_OUTPUT_L_MIN,
        1000.0,
    ),
)

FLOW_IDS = [flow.field for flow in SUPPORTED_FLOWS]


def _settings_with_flow(field: str, value: float) -> UptakeEquationSettings:
    """Return `_settings` with one flow changed, scaling the tissue flows with cardiac output.

    The venous balance requires the tissue flows to sum to cardiac output. So
    changing cardiac output alone would be refused for the mismatch rather
    than for the range. Instead, each tissue keeps its share of the output.
    """

    if field != "cardiac_output_l_min":
        return _settings(**{field: value})

    return _settings(
        cardiac_output_l_min=value,
        tissues=tuple(
            TissueGroupEquationSettings(
                name=name,
                volume_l=volume_l,
                blood_flow_l_min=_blood_flow(blood_flow_l_min / CARDIAC_OUTPUT_L_MIN * value),
                tissue_blood_partition_coefficient=tissue_blood,
            )
            for name, volume_l, blood_flow_l_min, tissue_blood in TISSUES
        ),
    )


@pytest.mark.parametrize("flow", SUPPORTED_FLOWS, ids=FLOW_IDS)
def test_accepts_each_flow_at_both_ends_of_its_supported_range(flow: Flow) -> None:
    """The intervals are closed, and a record may store either end (`PL-HSFV`).

    Both ends occur in measured cases. One reference trajectory keeps cardiac
    output at zero through its loading phase. The envelope corner that every
    reference gate drives sits on all three maxima at once.
    """

    for value in (flow.minimum, flow.maximum):
        settings = _settings_with_flow(flow.field, flow.flow_type(value))

        assert getattr(settings, flow.field) == value
        assert isinstance(getattr(settings, flow.field), flow.flow_type)


@pytest.mark.parametrize("flow", SUPPORTED_FLOWS, ids=FLOW_IDS)
def test_rejects_a_flow_outside_its_supported_range(flow: Flow) -> None:
    """A flow outside its range is refused before any record can store it (`PL-HSFV`).

    On 2026-10-04, `RunDefinition` propagated a record rebuilt with a cardiac
    output of 1000 L/min, a hundred times the supported maximum. The record
    checked only that the tissue flows summed to cardiac output, and the range
    guards ran only in the compartments. Each flow field now takes a type that
    only its guard builds (`PL-0YYV`). So the guard refuses the value, in its
    own words, at the first float past the maximum just as at a hundred times
    the maximum. The record is never built, and `_settings_with_flow` is never
    entered. In the test below, a value does get as far as the record.
    """

    past_each_end = (nextafter(flow.maximum, inf), nextafter(flow.minimum, -inf))

    for value in (*past_each_end, flow.reproduced_l_min, nan, inf):
        with pytest.raises(SimulationConfigurationError, match="supported input range"):
            _settings_with_flow(flow.field, flow.flow_type(value))


@pytest.mark.parametrize("flow", SUPPORTED_FLOWS, ids=FLOW_IDS)
def test_rejects_a_flow_handed_in_as_a_bare_float(flow: Flow) -> None:
    """A flow never built as its type is refused by the record, in range or not (`PL-0YYV`).

    The record is where a flow is stored, so it performs the runtime half of
    the type check. A caller that forgot the type, such as a notebook, a test
    or a deserializer, is told which type to build and where. Its float is not
    range-checked again here. The value is the record's own and inside the
    range, so what is refused is the missing check and not the number.
    """

    held = getattr(_settings(), flow.field)

    with pytest.raises(TypeError, match=f"not built as {flow.flow_type.__name__}"):
        _settings(**{flow.field: float(held)})


# --- The dial against the vaporizer maximum (PL-BBMG) ------------------------
#
# This is the one bound in the record that is a relation rather than a range.
# A dial setting can be delivered only up to the maximum of the vaporizer in
# use. So the record carries the maximum beside the dial setting, and it
# refuses a dial above the maximum through the guard that the circuit calls.


def test_rejects_a_dial_above_the_vaporizer_maximum() -> None:
    """`PL-BBMG`, reproduced 2026-10-04: 20% sevoflurane against an 8% maximum built a record.

    The record stored the dial setting alone and bounded it only at 100, the
    limit every percent obeys. So the record that a run is built from accepted
    a dial setting that the circuit refuses. The record now refuses it, in the
    circuit's own sentence. It also refuses the first float above the maximum.
    """

    with pytest.raises(
        SimulationConfigurationError,
        match=r"delivered_concentration_percent exceeds the vaporizer maximum "
        r"\(20% requested, 8% maximum\)",
    ):
        _settings(delivered_concentration_percent=Percent(20.0))

    with pytest.raises(SimulationConfigurationError, match="exceeds the vaporizer maximum"):
        _settings(delivered_concentration_percent=Percent(nextafter(MAX_DELIVERED_PERCENT, inf)))


def test_accepts_a_dial_at_the_vaporizer_maximum_and_the_vaporizer_off() -> None:
    """The maximum is a dial position the machine has, and zero is washout."""

    for dialled in (MAX_DELIVERED_PERCENT, Percent(0.0)):
        settings = _settings(delivered_concentration_percent=dialled)

        assert settings.delivered_concentration_percent == dialled
        assert settings.max_delivered_concentration_percent == MAX_DELIVERED_PERCENT


@pytest.mark.parametrize("maximum", [0.0, -0.0], ids=repr)
def test_rejects_a_vaporizer_maximum_no_vaporizer_has(maximum: float) -> None:
    """The maximum is checked as `BreathingCircuit` checks its own: a positive percent.

    The record itself refuses zero of either sign. A value outside 0 to 100
    cannot be built as the `Percent` that the record takes.
    `tests/unit/test_concentration.py` pins that refusal on the constructor
    (`PL-4R3W`).
    """

    with pytest.raises(
        SimulationConfigurationError,
        match="^max_delivered_concentration_percent must be positive and finite" + REFUSAL_REASON,
    ):
        _settings(
            delivered_concentration_percent=Percent(0.0),
            max_delivered_concentration_percent=Percent(maximum),
        )


def test_a_record_cannot_be_built_without_a_vaporizer_maximum() -> None:
    """The field has no default, so a record that states no maximum is refused outright.

    `BreathingCircuit` defaults its maximum to 100% for a circuit built without
    an agent. A record that defaulted the same way would leave open the gap
    that `PL-BBMG` closes by adding this field.
    """

    held = _settings()
    without_a_maximum = {
        field.name: getattr(held, field.name)
        for field in fields(UptakeEquationSettings)
        if field.name != "max_delivered_concentration_percent"
    }

    with pytest.raises(TypeError, match="max_delivered_concentration_percent"):
        UptakeEquationSettings(**without_a_maximum)


PICKLE_PROTOCOLS = range(pickle.HIGHEST_PROTOCOL + 1)


class _ForgingPickler(pickle.Pickler):
    """Write one record as pickle writes it, with one saved field value replaced.

    The record is written in the exact form that the chosen pickle protocol
    uses, so loading it takes the same path that a saved file would take. Only
    the saved state differs, in the way that a hand edit of a saved run would
    change it.
    """

    def __init__(
        self, buffer: io.BytesIO, protocol: int, target: object, field: str, value: object
    ) -> None:
        super().__init__(buffer, protocol=protocol)
        self._protocol = protocol
        self._target = target
        self._field = field
        self._value = value

    def reducer_override(self, obj: object) -> object:
        if obj is not self._target:
            return NotImplemented

        constructor, arguments, state = obj.__reduce_ex__(self._protocol)[:3]
        forged = {**state, self._field: self._value}

        return constructor, arguments, forged


def _forged_pickle(
    record: object, protocol: int, field: str, value: object, outer: object = None
) -> bytes:
    """Return `outer` (or `record` itself) pickled with `record`'s `field` saved as `value`."""

    buffer = io.BytesIO()
    _ForgingPickler(buffer, protocol, record, field, value).dump(record if outer is None else outer)

    return buffer.getvalue()


@pytest.mark.parametrize("protocol", PICKLE_PROTOCOLS)
def test_a_settings_record_survives_pickling_and_copying_unchanged(protocol: int) -> None:
    """A record restored through its checks still equals the record that was saved."""

    held = _settings()

    assert pickle.loads(pickle.dumps(held, protocol=protocol)) == held
    assert (
        pickle.loads(_forged_pickle(held, protocol, "cardiac_output_l_min", CARDIAC_OUTPUT_L_MIN))
        == held
    )
    assert copy.copy(held) == held
    assert copy.deepcopy(held) == held


FORGED_RECORDS = (
    pytest.param("cardiac_output_l_min", 1000.0, TypeError, "cardiac_output_l_min", id="bare-1000"),
    pytest.param("fresh_gas_flow_l_min", nan, TypeError, "fresh_gas_flow_l_min", id="nan-fgf"),
    pytest.param(
        "max_delivered_concentration_percent",
        Percent(1.0),
        SimulationConfigurationError,
        "delivered_concentration_percent",
        id="dial-above-maximum",
    ),
)


@pytest.mark.parametrize("protocol", PICKLE_PROTOCOLS)
@pytest.mark.parametrize(("field", "value", "error", "match"), FORGED_RECORDS)
def test_an_unpickled_settings_record_is_rebuilt_through_its_checks(
    protocol: int, field: str, value: object, error: type[Exception], match: str
) -> None:
    """Unpickling used to restore a record through `__setstate__` without any check (`PL-S11T`).

    Before the fix, a saved record loaded even though its state held cardiac
    output as a bare 1000.0. Its tissue flows still summed to the cardiac
    output that the record had been built with. A `RunDefinition` opened under
    that record advanced. A saved fresh gas flow of NaN loaded too. Each forged
    value is now rejected on load with the constructor's own exception, at
    every pickle protocol.
    """

    with pytest.raises(error, match=match):
        pickle.loads(_forged_pickle(_settings(), protocol, field, value))


@pytest.mark.parametrize("protocol", PICKLE_PROTOCOLS)
def test_an_unpickled_tissue_group_record_is_rebuilt_through_its_checks(protocol: int) -> None:
    """A tissue group's saved blood flow of NaN is refused on load, inside its settings record."""

    held = _settings()

    with pytest.raises(
        TypeError, match="^vessel_rich blood_flow_l_min of nan was not built as BloodFlow"
    ):
        pickle.loads(_forged_pickle(held.tissues[0], protocol, "blood_flow_l_min", nan, held))


@pytest.mark.parametrize("protocol", PICKLE_PROTOCOLS)
def test_an_unpickled_settings_record_refuses_tissue_rows_of_another_type(protocol: int) -> None:
    """A saved row that only looks like a tissue group is refused, so its checks cannot be skipped.

    The review of `PL-S11T` found this gap. Three namespaces loaded as a
    record's tissue rows. They carried the right flows, a volume of 1e-300 L
    and a coefficient of 1e-30. `build_system_matrix` then returned a matrix
    that was not finite.
    """

    held = _settings()
    lookalikes = tuple(
        SimpleNamespace(
            name=tissue.name,
            volume_l=1e-300,
            blood_flow_l_min=tissue.blood_flow_l_min,
            blood_flow_l_s=tissue.blood_flow_l_s,
            tissue_blood_partition_coefficient=1e-30,
            washin_rate_s=inf,
        )
        for tissue in held.tissues
    )

    with pytest.raises(TypeError, match="not a SimpleNamespace"):
        pickle.loads(_forged_pickle(held, protocol, "tissues", lookalikes))


def test_a_settings_record_is_not_restored_from_a_state_of_another_shape() -> None:
    """A state that does not name exactly the record's fields is refused, by name (`PL-HXNL`)."""

    restored = object.__new__(UptakeEquationSettings)

    with pytest.raises(
        TypeError,
        match="^UptakeEquationSettings is restored from its field values by name, and the saved "
        "state lacks .*fresh_gas_flow_l_min.* and holds unknown nothing$",
    ):
        restored.__setstate__({"cardiac_output_l_min": CARDIAC_OUTPUT_L_MIN})


def test_the_matrix_is_square_and_the_right_size() -> None:
    matrix = build_system_matrix(_settings())

    assert len(matrix) == STATE_SIZE
    assert all(len(row) == STATE_SIZE for row in matrix)


def test_the_inspired_row_is_the_circuit_balance() -> None:
    """dF_I/dt = (V_F/V_C)(F_D - F_I) - (V_A/V_C)(F_I - F_A)."""

    row = build_system_matrix(_settings())[INSPIRED_FRACTION]

    assert row[INSPIRED_FRACTION] == pytest.approx(
        -(FRESH_GAS_FLOW_L_S + ALVEOLAR_VENTILATION_L_S) / CIRCUIT_VOLUME_L
    )
    assert row[ALVEOLAR_FRACTION] == pytest.approx(ALVEOLAR_VENTILATION_L_S / CIRCUIT_VOLUME_L)
    assert row[UNIT_STATE] == pytest.approx(
        FRESH_GAS_FLOW_L_S * DELIVERED_FRACTION / CIRCUIT_VOLUME_L
    )
    assert row[VENOUS_FRACTION] == 0.0
    assert all(row[FIRST_TISSUE_FRACTION + offset] == 0.0 for offset in range(TISSUE_GROUP_COUNT))


def test_the_alveolar_row_is_the_alveolar_balance() -> None:
    """dF_A/dt = [ V_A(F_I - F_A) - Q*lambda_bg(F_A - F_v) ] / V_A."""

    row = build_system_matrix(_settings())[ALVEOLAR_FRACTION]
    pulmonary_blood_flow_l_s = CARDIAC_OUTPUT_L_S * BLOOD_GAS

    assert row[INSPIRED_FRACTION] == pytest.approx(ALVEOLAR_VENTILATION_L_S / ALVEOLAR_VOLUME_L)
    assert row[ALVEOLAR_FRACTION] == pytest.approx(
        -(ALVEOLAR_VENTILATION_L_S + pulmonary_blood_flow_l_s) / ALVEOLAR_VOLUME_L
    )
    assert row[VENOUS_FRACTION] == pytest.approx(pulmonary_blood_flow_l_s / ALVEOLAR_VOLUME_L)
    assert row[UNIT_STATE] == 0.0


def test_the_pulmonary_uptake_rate_is_formed() -> None:
    """The matrix forms the pulmonary uptake rate, which the operator split never formed.

    `docs/MODEL.md` § "Alveolar gas" gives that rate as Q*lambda_bg(F_A - F_v)
    (`PL-Y5BV`). The alveolar row's own entries are that expression divided by
    the alveolar volume. Asserting the identity here turns "it is in there
    somewhere" into a check.
    """

    row = build_system_matrix(_settings())[ALVEOLAR_FRACTION]
    alveolar_fraction, venous_fraction = 0.031, 0.019

    uptake_contribution = (
        -(row[ALVEOLAR_FRACTION] * alveolar_fraction + row[VENOUS_FRACTION] * venous_fraction)
        - (ALVEOLAR_VENTILATION_L_S / ALVEOLAR_VOLUME_L) * alveolar_fraction
    )

    assert uptake_contribution * ALVEOLAR_VOLUME_L == pytest.approx(
        CARDIAC_OUTPUT_L_S * BLOOD_GAS * (alveolar_fraction - venous_fraction)
    )


def test_the_venous_row_is_the_venous_balance() -> None:
    """dF_v/dt = ( sum_i Q_i F_i - Q F_v ) / V_v."""

    row = build_system_matrix(_settings())[VENOUS_FRACTION]

    assert row[VENOUS_FRACTION] == pytest.approx(-CARDIAC_OUTPUT_L_S / VENOUS_VOLUME_L)

    for offset, (_, _, blood_flow_l_min, _) in enumerate(TISSUES):
        assert row[FIRST_TISSUE_FRACTION + offset] == pytest.approx(
            blood_flow_l_min / SECONDS_PER_MINUTE / VENOUS_VOLUME_L
        )

    assert row[INSPIRED_FRACTION] == 0.0
    assert row[ALVEOLAR_FRACTION] == 0.0
    assert row[UNIT_STATE] == 0.0


def test_each_tissue_row_is_that_group_s_balance() -> None:
    """dF_i/dt = Q_i / (V_i lambda_ib) * (F_A - F_i), driven by alveolar gas."""

    matrix = build_system_matrix(_settings())

    for offset, (_, volume_l, blood_flow_l_min, tissue_blood) in enumerate(TISSUES):
        state = FIRST_TISSUE_FRACTION + offset
        row = matrix[state]
        washin_rate_s = blood_flow_l_min / SECONDS_PER_MINUTE / (volume_l * tissue_blood)

        assert row[ALVEOLAR_FRACTION] == pytest.approx(washin_rate_s)
        assert row[state] == pytest.approx(-washin_rate_s)

        # The model defines arterial blood as carrying the alveolar fraction:
        # it assumes no shunt, one alveolar compartment and perfusion-limited
        # exchange (docs/MODEL.md § "What the model represents"). A tissue is therefore
        # driven by that fraction and by nothing else: not by the circuit, by
        # mixed venous blood or by another tissue group.
        assert row[INSPIRED_FRACTION] == 0.0
        assert row[VENOUS_FRACTION] == 0.0
        assert row[UNIT_STATE] == 0.0

        for other in range(TISSUE_GROUP_COUNT):
            if FIRST_TISSUE_FRACTION + other != state:
                assert row[FIRST_TISSUE_FRACTION + other] == 0.0


def test_the_delivery_and_exhaust_rows_are_the_conservation_equations() -> None:
    """dM_delivered/dt = V_F F_D, and dM_exhausted/dt = V_F F_I."""

    matrix = build_system_matrix(_settings())

    assert matrix[DELIVERED_AGENT_L][UNIT_STATE] == pytest.approx(
        FRESH_GAS_FLOW_L_S * DELIVERED_FRACTION
    )
    assert matrix[EXHAUSTED_AGENT_L][INSPIRED_FRACTION] == pytest.approx(FRESH_GAS_FLOW_L_S)

    # Neither accumulator feeds anything back: their columns are empty, so
    # they are outputs of the trajectory rather than part of it.
    for row in matrix:
        assert row[DELIVERED_AGENT_L] == 0.0
        assert row[EXHAUSTED_AGENT_L] == 0.0


def test_the_unit_state_never_changes() -> None:
    """The unit state's row is empty, so a step cannot perturb the forcing term."""

    assert build_system_matrix(_settings())[UNIT_STATE] == (0.0,) * STATE_SIZE


def test_the_matrix_is_metzler() -> None:
    """Every off-diagonal entry is a transfer rate, and every diagonal entry is a total loss.

    This is the precondition `matrix_exponential` requires in order to
    guarantee an entrywise nonnegative propagator, which keeps a compartment
    from being driven below zero. The test asserts it here, rather than
    leaving it to that module's own guard, so that a failure names the
    equation that broke it.
    """

    matrix = build_system_matrix(_settings())

    for row_index, row in enumerate(matrix):
        for column_index, value in enumerate(row):
            if row_index == column_index:
                assert value <= 0.0, f"diagonal {row_index} is {value}"
            else:
                assert value >= 0.0, f"off-diagonal ({row_index}, {column_index}) is {value}"


def test_the_compartments_neither_create_nor_lose_agent() -> None:
    """The mass-balance identity, in the derivative form the matrix states it.

    Summing each compartment's balance weighted by its capacity must leave
    exactly the two external terms: agent in at V_F*F_D and out at V_F*F_I.
    Every internal transfer has to cancel against its equal and opposite
    partner, so a rate written into one row and not into the other shows up
    here as a leak, whatever its value.
    """

    matrix = build_system_matrix(_settings())
    capacities = [
        CIRCUIT_VOLUME_L,
        ALVEOLAR_VOLUME_L,
        VENOUS_VOLUME_L * BLOOD_GAS,
        *(volume_l * tissue_blood * BLOOD_GAS for _, volume_l, _, tissue_blood in TISSUES),
    ]

    for column in range(STATE_SIZE):
        stored_rate = sum(
            capacity * matrix[state][column] for state, capacity in enumerate(capacities)
        )
        external_rate = matrix[DELIVERED_AGENT_L][column] - matrix[EXHAUSTED_AGENT_L][column]

        assert stored_rate == pytest.approx(external_rate, abs=1e-15), (
            f"agent is created or lost through state {column}"
        )


@pytest.mark.parametrize("flow", SUPPORTED_FLOWS, ids=FLOW_IDS)
def test_a_zero_flow_is_a_zero_rate_and_needs_no_branch(flow: Flow) -> None:
    """The zero-flow cases of `docs/MODEL.md` § "The four controls", expressed as arithmetic.

    Each case says that a transfer stops. Under the operator split, each case
    needed an early return, because its closed form divided by the flow. Here
    the flow is a factor of the matrix entry, and zero is simply zero.

    Every tissue flow is cardiac output times that group's perfusion fraction,
    so a stopped heart stops all three tissue flows. `_settings_with_flow`
    scales them, because zeroing cardiac output without the tissue flows is
    the inconsistency that the settings refuse.
    """

    zeroed = flow.field
    matrix = build_system_matrix(_settings_with_flow(zeroed, flow.flow_type(0.0)))

    assert all(all(value == value for value in row) for row in matrix)

    if zeroed == "alveolar_ventilation_l_min":
        assert matrix[INSPIRED_FRACTION][ALVEOLAR_FRACTION] == 0.0
        assert matrix[ALVEOLAR_FRACTION][INSPIRED_FRACTION] == 0.0
        # With no ventilation, docs/MODEL.md § "Breathing circuit" reduces the
        # circuit equation to fresh-gas wash-in alone.
        assert matrix[INSPIRED_FRACTION][INSPIRED_FRACTION] == pytest.approx(
            -FRESH_GAS_FLOW_L_S / CIRCUIT_VOLUME_L
        )

    if zeroed == "cardiac_output_l_min":
        assert matrix[ALVEOLAR_FRACTION][VENOUS_FRACTION] == 0.0
        assert matrix[VENOUS_FRACTION][VENOUS_FRACTION] == 0.0

    if zeroed == "fresh_gas_flow_l_min":
        # The circuit's own inflow, not only the counter that totals it, must
        # stop, or vapor would still enter while the delivered total read zero.
        assert matrix[INSPIRED_FRACTION][UNIT_STATE] == 0.0
        assert matrix[DELIVERED_AGENT_L][UNIT_STATE] == 0.0
        assert matrix[EXHAUSTED_AGENT_L][INSPIRED_FRACTION] == 0.0


def test_a_zero_tissue_flow_leaves_that_group_alone() -> None:
    """`Q_i = 0` implies `dM_i/dt = 0`, and does not divide by anything."""

    unperfused_fat = tuple(
        TissueGroupEquationSettings(
            name=name,
            volume_l=volume_l,
            blood_flow_l_min=_blood_flow(0.0) if name == "fat" else blood_flow_l_min,
            tissue_blood_partition_coefficient=tissue_blood,
        )
        for name, volume_l, blood_flow_l_min, tissue_blood in TISSUES
    )
    # Cardiac output falls with the flow that stopped, because the venous
    # balance returns exactly what the tissues receive.
    matrix = build_system_matrix(
        _settings(
            tissues=unperfused_fat,
            cardiac_output_l_min=CardiacOutput(
                sum(tissue.blood_flow_l_min for tissue in unperfused_fat)
            ),
        )
    )
    fat = FIRST_TISSUE_FRACTION + 2

    assert matrix[fat] == (0.0,) * STATE_SIZE
    assert matrix[VENOUS_FRACTION][fat] == 0.0
    assert matrix[FIRST_TISSUE_FRACTION][ALVEOLAR_FRACTION] > 0.0


@pytest.mark.parametrize(
    ("field", "value", "checked_type", "message"),
    [
        (
            "circuit_volume_l",
            0.0,
            CompartmentVolume,
            "^circuit_volume_l of 0.0 is outside the numerical envelope of 0.01 to 10000 L,",
        ),
        (
            "alveolar_volume_l",
            -1.0,
            CompartmentVolume,
            "^alveolar_volume_l of -1.0 is outside the numerical envelope of 0.01 to 10000 L,",
        ),
        (
            "venous_volume_l",
            float("inf"),
            CompartmentVolume,
            "^venous_volume_l of inf is outside the numerical envelope of 0.01 to 10000 L,",
        ),
        (
            "blood_gas_partition_coefficient",
            0.0,
            PartitionCoefficient,
            "^blood_gas_partition_coefficient of 0.0 is outside the numerical envelope of "
            "0.001 to 10000,",
        ),
        # A case with a dial past 100% was here until `PL-4R3W`. Such a dial
        # can no longer be built as the `Percent` that the record takes, so it
        # never reaches the record. `test_concentration.py` pins that refusal
        # on the constructor.
    ],
)
def test_rejects_a_parameter_set_that_could_not_describe_a_patient(
    field: str,
    value: float,
    checked_type: type[CompartmentVolume] | type[PartitionCoefficient],
    message: str,
) -> None:
    """A volume or coefficient outside the envelope is refused, and so is a bare float.

    Since `PL-QX2G` the record takes checked types, so the value is refused when its type is
    built. The record refuses the same value handed in as a bare float, naming the type.
    """

    with pytest.raises(SimulationConfigurationError, match=message):
        _settings(**{field: checked_type(value, name=field)})

    with pytest.raises(
        TypeError,
        match=f"^{field} of {value!r} was not built as {checked_type.__name__}, it is float",
    ):
        _settings(**{field: value})


def test_rejects_tissue_flows_that_do_not_sum_to_cardiac_output() -> None:
    """The venous pool returns exactly what the tissues receive.

    A mismatch would fill that pool at one rate and drain it at another. So
    the model would create or destroy agent at a steady rate for as long as
    the mismatch lasted. It would do so silently, because every fraction would
    stay smooth and in range. `patient.py` states the same requirement as
    perfusion fractions that sum to one. This test checks that the equations
    enforce it on the object they are actually built from.

    The mismatched output is inside the supported range, so the mismatch is
    the only thing refused. An output of 1.5 times the reference output is
    past the range, so it would now be refused for that reason first
    (`PL-HSFV`).
    """

    with pytest.raises(
        SimulationConfigurationError, match="the venous balance returns what the tissues receive"
    ):
        _settings(cardiac_output_l_min=CardiacOutput(CARDIAC_OUTPUT_L_MIN * 1.2))


@pytest.mark.parametrize("side", (-1.0, 1.0))
@pytest.mark.parametrize(
    "cardiac_output_l_min", (MAXIMUM_CARDIAC_OUTPUT_L_MIN, CARDIAC_OUTPUT_L_MIN, 0.37)
)
def test_flows_from_fractions_at_the_edge_of_the_perfusion_allowance_are_accepted(
    side: float, cardiac_output_l_min: float
) -> None:
    """A patient whose fractions the loader just accepts can still have a run built from it.

    The fat fraction is moved by 99% of the perfusion allowance, so the three
    fractions sum to 1 within it, from above or from below. The loader's own
    check accepts them. Each tissue flow is then its fraction times the
    cardiac output, as `BloodFlow` forms it. The settings must accept those
    flows, at the highest supported cardiac output, at this module's
    reference output and at an output that is not a round number.
    """

    fractions = (0.76, 0.18, 0.06 + side * 0.99 * FLOW_FRACTION_TOLERANCE)
    require_perfusion_fractions_sum_to_one(fractions[0] + fractions[1] + fractions[2])
    cardiac_output = CardiacOutput(cardiac_output_l_min)

    settings = _settings(
        cardiac_output_l_min=cardiac_output,
        tissues=tuple(
            TissueGroupEquationSettings(
                name=name,
                volume_l=volume_l,
                blood_flow_l_min=BloodFlow(cardiac_output, PerfusionFraction(fraction)),
                tissue_blood_partition_coefficient=tissue_blood,
            )
            for (name, volume_l, _, tissue_blood), fraction in zip(TISSUES, fractions, strict=True)
        ),
    )

    assert settings.cardiac_output_l_min == cardiac_output_l_min


def test_a_tissue_flow_mismatch_is_stated_in_litres_per_minute() -> None:
    """The refusal names both flows in the unit every dial and readout shows, as they were set.

    The comparison is made in liters per second, the unit the balances are
    written in. The message used to name the flows in that unit too, 0.13 L/s
    against 0.156 L/s here, while every setting, readout and other refusal
    names a flow in L/min. The message reaches a user through the
    stopped-run banner, because the record is refused at the next step and at
    Reset (`PL-M4M0`). So the message named values that the screen never
    shows. The expected figures are literal rather than summed the way the
    code sums them. A sum of the stored flows carries the float's noise in its
    last digits, 0.7000000000000001 for the three flows below, and a banner
    must not claim a precision that no dial set.
    """

    with pytest.raises(SimulationConfigurationError) as raised:
        _settings(cardiac_output_l_min=CardiacOutput(CARDIAC_OUTPUT_L_MIN * 1.2))

    message = str(raised.value)

    assert "perfused at 7.8 L/min in total but cardiac output is 9.36 L/min" in message
    assert "L/s" not in message

    with pytest.raises(SimulationConfigurationError) as raised:
        _settings(
            cardiac_output_l_min=CardiacOutput(1.0),
            tissues=tuple(
                TissueGroupEquationSettings(
                    name=name,
                    volume_l=volume_l,
                    blood_flow_l_min=_blood_flow(blood_flow_l_min),
                    tissue_blood_partition_coefficient=tissue_blood,
                )
                for (name, volume_l, _, tissue_blood), blood_flow_l_min in zip(
                    TISSUES, (0.1, 0.2, 0.4), strict=True
                )
            ),
        )

    assert "perfused at 0.7 L/min in total but cardiac output is 1.0 L/min" in str(raised.value)


def test_rejects_a_tissue_group_count_the_model_does_not_have() -> None:
    """The venous balance sums over exactly these groups, so the count is fixed.

    A fourth group added to the data files without the equations knowing
    about it would be perfused by the venous row and return to nothing.
    """

    one_group = (
        TissueGroupEquationSettings(
            name="vessel_rich",
            volume_l=CompartmentVolume(6.0),
            blood_flow_l_min=_blood_flow(CARDIAC_OUTPUT_L_MIN),
            tissue_blood_partition_coefficient=PartitionCoefficient(1.7),
        ),
    )

    with pytest.raises(
        SimulationConfigurationError,
        match=f"^the model has {TISSUE_GROUP_COUNT} tissue groups but 1 were given$",
    ):
        _settings(tissues=one_group)


@pytest.mark.parametrize(
    ("field", "value", "error", "message"),
    [
        (
            "volume_l",
            0.0,
            TypeError,
            "^muscle volume_l of 0.0 was not built as CompartmentVolume, it is float",
        ),
        (
            "blood_flow_l_min",
            -0.1,
            TypeError,
            "^muscle blood_flow_l_min of -0.1 was not built as BloodFlow, it is float",
        ),
        (
            "tissue_blood_partition_coefficient",
            0.0,
            TypeError,
            "^muscle tissue_blood_partition_coefficient of 0.0 was not built as "
            "PartitionCoefficient, it is float",
        ),
    ],
)
def test_rejects_a_tissue_group_that_could_not_describe_a_tissue(
    field: str, value: float, error: type[Exception], message: str
) -> None:
    """A tissue group refuses a value that could not describe a tissue.

    The volume, the coefficient and the blood flow are checked types (`PL-QX2G`, `PL-GKG4`), so
    the record refuses each of them passed as a bare float. `CompartmentVolume(0.0)` and
    `PartitionCoefficient(0.0)` are refused when they are built, which the test below checks.
    """

    fields: dict[str, object] = {
        "name": "muscle",
        "volume_l": CompartmentVolume(33.0),
        "blood_flow_l_min": _blood_flow(0.023),
        "tissue_blood_partition_coefficient": PartitionCoefficient(2.9),
    }
    fields[field] = value

    with pytest.raises(error, match=message):
        TissueGroupEquationSettings(**fields)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("checked_type", "name", "message"),
    [
        (
            CompartmentVolume,
            "muscle volume_l",
            "^muscle volume_l of 0.0 is outside the numerical envelope of 0.01 to 10000 L,",
        ),
        (
            PartitionCoefficient,
            "muscle tissue_blood_partition_coefficient",
            "^muscle tissue_blood_partition_coefficient of 0.0 is outside the numerical "
            "envelope of 0.001 to 10000,",
        ),
    ],
)
def test_a_tissue_volume_or_coefficient_of_zero_cannot_be_built(
    checked_type: type[CompartmentVolume] | type[PartitionCoefficient], name: str, message: str
) -> None:
    """A zero volume or coefficient never reaches a tissue group's record (`PL-QX2G`)."""

    with pytest.raises(SimulationConfigurationError, match=message):
        checked_type(0.0, name=name)


def test_equal_settings_compare_equal_so_the_propagator_cache_is_keyed_by_value() -> None:
    """`AgentUptakeSystem` reuses a propagator only while this stays true.

    The cache checks whether the settings it was built for are the settings
    now in force. If two structurally identical settings compared unequal, the
    propagator would be rebuilt every step, which is slow but safe. If two
    *different* settings compared equal, the run would keep propagating with
    the wrong matrix, which is not safe. The test asserts both directions.
    """

    assert _settings() == _settings()
    assert _settings() != _settings(delivered_concentration_percent=Percent(3.0))

    fatter = tuple(
        TissueGroupEquationSettings(
            name=name,
            volume_l=CompartmentVolume(volume_l * (2.0 if name == "fat" else 1.0)),
            blood_flow_l_min=blood_flow_l_min,
            tissue_blood_partition_coefficient=tissue_blood,
        )
        for name, volume_l, blood_flow_l_min, tissue_blood in TISSUES
    )

    assert _settings() != _settings(tissues=fatter)


def test_the_system_matrix_does_not_depend_on_a_tissue_group_s_name() -> None:
    """This lets the propagator cache key leave out a tissue group's name (`PL-R460`).

    The key that `AgentUptakeSystem` compares at each step carries one float
    per settings field. `TissueGroupEquationSettings.name` is the one field
    with no entry, because a group's rows are placed by its position in the
    tuple, not by its name. If the matrix ever depended on the name, two runs
    that differ only in a group's name would share a propagator, and one of
    them would be wrong.
    """

    renamed = tuple(
        TissueGroupEquationSettings(
            name=f"renamed-{index}",
            volume_l=tissue.volume_l,
            blood_flow_l_min=tissue.blood_flow_l_min,
            tissue_blood_partition_coefficient=tissue.tissue_blood_partition_coefficient,
        )
        for index, tissue in enumerate(_settings().tissues)
    )

    assert build_system_matrix(_settings(tissues=renamed)) == build_system_matrix(_settings())


def test_equal_settings_form_the_same_propagator_bit_for_bit_whatever_built_them() -> None:
    """A record stores one type per field and a tuple, so equal records make one cache key.

    Both propagator caches key on the record by value (`PL-5BD7`). A
    `numpy.float64` volume compares and hashes equal to the plain `float`. But
    CPython's `sum` adds values of exact type `float` with compensation, and
    adds a subclass without it. So while a record could store a field as either
    type, the propagator built from a subclass differed in 39 of 81 entries at
    7 s. A list of tissue groups was accepted, and it could not be hashed. The
    expected propagator here is the one built from the record that
    `AgentUptakeSystem.equation_settings` builds. A volume, a coefficient or a
    blood flow reaches the record only as its checked type (`PL-QX2G`,
    `PL-GKG4`). So a `numpy.float64` is built into that type first.
    """

    plain = _settings()
    built_otherwise = _settings(
        circuit_volume_l=CompartmentVolume(numpy.float64(CIRCUIT_VOLUME_L)),
        alveolar_volume_l=CompartmentVolume(numpy.float64(ALVEOLAR_VOLUME_L)),
        venous_volume_l=CompartmentVolume(numpy.float64(VENOUS_VOLUME_L)),
        blood_gas_partition_coefficient=PartitionCoefficient(numpy.float64(BLOOD_GAS)),
        tissues=[
            TissueGroupEquationSettings(
                name=tissue.name,
                volume_l=CompartmentVolume(numpy.float64(tissue.volume_l)),
                blood_flow_l_min=BloodFlow(
                    CardiacOutput(numpy.float64(tissue.blood_flow_l_min)),
                    PerfusionFraction(numpy.float64(1.0)),
                ),
                tissue_blood_partition_coefficient=PartitionCoefficient(
                    numpy.float64(tissue.tissue_blood_partition_coefficient)
                ),
            )
            for tissue in plain.tissues
        ],
    )

    assert type(built_otherwise.tissues) is tuple
    assert type(built_otherwise.circuit_volume_l) is CompartmentVolume
    assert all(type(tissue.volume_l) is CompartmentVolume for tissue in built_otherwise.tissues)
    assert all(type(tissue.blood_flow_l_min) is BloodFlow for tissue in built_otherwise.tissues)
    assert hash(built_otherwise) == hash(plain)

    for interval_s in (TimeStep(0.84), TimeStep(7.0), TimeStep(600.0)):
        assert matrix_exponential(build_system_matrix(built_otherwise), interval_s) == (
            matrix_exponential(build_system_matrix(plain), interval_s)
        )


def _empty_state_with(position: int, value: float) -> tuple[float, ...]:
    """An empty canonical state with `value` at `position`."""

    state = [0.0] * STATE_SIZE
    state[UNIT_STATE] = 1.0
    state[position] = value

    return tuple(state)


@pytest.mark.parametrize(
    "position",
    [
        INSPIRED_FRACTION,
        ALVEOLAR_FRACTION,
        VENOUS_FRACTION,
        *(FIRST_TISSUE_FRACTION + offset for offset in range(TISSUE_GROUP_COUNT)),
    ],
)
@pytest.mark.parametrize("value", [-0.3, nextafter(0.0, -1.0), nextafter(1.0, 2.0), 1.7])
def test_a_state_vector_refuses_a_fraction_outside_zero_to_one(position: int, value: float) -> None:
    """A value outside 0 to 1 is refused at each of the six fraction positions (`PL-0WFJ`).

    The live system's compartments refuse these values, so a `RunDefinition` that opened from
    one would draw a state that the system can never hold. The values include the nearest
    floats outside each bound.
    """

    with pytest.raises(SimulationConfigurationError) as raised:
        StateVector(_empty_state_with(position, value))

    assert str(raised.value).startswith(f"state[{position}] (")
    assert "is outside 0 to 1" in str(raised.value)


@pytest.mark.parametrize("position", [DELIVERED_AGENT_L, EXHAUSTED_AGENT_L])
@pytest.mark.parametrize("value", [-1e-12, nextafter(0.0, -1.0)])
def test_a_state_vector_refuses_a_negative_amount_of_agent(position: int, value: float) -> None:
    """A cumulative amount of agent below zero describes a run that never happened.

    The values include the nearest float below zero, as `docs/VERIFICATION.md` § "The numerical
    envelope" says. A check that refused -1e-12 and accepted a smaller negative amount would
    pass a test that tried -1e-12 alone (`PL-076B`).
    """

    with pytest.raises(SimulationConfigurationError) as raised:
        StateVector(_empty_state_with(position, value))

    assert str(raised.value).startswith(f"state[{position}] (")
    assert "must be nonnegative" in str(raised.value)


def test_a_state_vector_accepts_each_fraction_at_both_bounds() -> None:
    """Zero and one are physical fractions, so the range check must not refuse them."""

    for position in range(FIRST_TISSUE_FRACTION + TISSUE_GROUP_COUNT):
        assert StateVector(_empty_state_with(position, 0.0))[position] == 0.0
        assert StateVector(_empty_state_with(position, 1.0))[position] == 1.0


@pytest.mark.parametrize("position", [DELIVERED_AGENT_L, EXHAUSTED_AGENT_L])
def test_a_state_vector_refuses_more_agent_than_a_case_can_move(position: int) -> None:
    """A total above what a whole case can move at the fastest fresh gas flow is refused.

    This was found at review. Set to the largest float, each total once passed the check, and
    `state_at(600.0)` returned `inf` for each. The bound itself is accepted, and the next float
    above it is not.
    """

    assert MAXIMUM_CUMULATIVE_AGENT_L == 14_400.0

    assert StateVector(_empty_state_with(position, MAXIMUM_CUMULATIVE_AGENT_L))[position] == (
        MAXIMUM_CUMULATIVE_AGENT_L
    )

    with pytest.raises(SimulationConfigurationError) as raised:
        StateVector(_empty_state_with(position, nextafter(MAXIMUM_CUMULATIVE_AGENT_L, inf)))

    role = {DELIVERED_AGENT_L: "delivered", EXHAUSTED_AGENT_L: "exhausted"}[position]
    assert str(raised.value) == (
        f"state[{position}] ({role} agent in L) of 14400.000000000002 L is more than the "
        "14400.0 L that a case can deliver or exhaust at the fastest supported fresh gas "
        "flow over the supported run length"
    )


@pytest.mark.parametrize(
    ("state", "message"),
    [
        ((0.0,) * 8, "a state has 8 entries but the equations carry 9"),
        ((*(0.0,) * 8, 1.0, 1.0), "a state has 10 entries but the equations carry 9"),
        ((0.0, nan, *(0.0,) * 6, 1.0), "state[1] is nan, which is not finite"),
        ((*(0.0,) * 7, inf, 1.0), "state[7] is inf, which is not finite"),
        (
            (0.0, 0.0, 1.5, *(0.0,) * 5, 1.0),
            "state[2] (mixed venous fraction F_v) of 1.5 is outside 0 to 1, the range a "
            'fraction of one atmosphere takes (docs/VERIFICATION.md, "Concentrations")',
        ),
        (
            (*(0.0,) * 6, -2.0, 0.0, 1.0),
            "state[6] (delivered agent in L) must be nonnegative and finite, and -2.0 is negative",
        ),
        (
            (*(0.0,) * 8, 0.5),
            "state[8] is the constant one the forcing terms are read against, not 0.5",
        ),
    ],
)
def test_a_state_vector_refusal_names_the_entry_and_its_value(
    state: tuple[float, ...], message: str
) -> None:
    """Each refusal gives the whole message: the entry, the value and the range it left."""

    with pytest.raises(SimulationConfigurationError) as raised:
        StateVector(state)

    assert str(raised.value) == message


def test_a_state_vector_refuses_a_fraction_built_as_another_quantity() -> None:
    """A percent or an amount at a fraction's position is a swapped value, refused by type.

    The comparison that a plain `float` or a `Fraction` gets would pass 0.5 of either, so
    these entries are built as a `Fraction`, which refuses them.
    """

    with pytest.raises(TypeError, match=r"^state\[0\] \(inspired fraction F_I\)"):
        StateVector(_empty_state_with(INSPIRED_FRACTION, Percent(0.5)))

    with pytest.raises(TypeError, match=r"^state\[1\] \(alveolar fraction F_A\)"):
        StateVector(_empty_state_with(ALVEOLAR_FRACTION, AgentAmount(0.5)))

    with pytest.raises(TypeError, match=r"^state\[3\]"):
        StateVector(_empty_state_with(FIRST_TISSUE_FRACTION, True))


@pytest.mark.parametrize(
    ("position", "role", "swapped"),
    [
        (DELIVERED_AGENT_L, "delivered agent in L", Percent(0.5)),
        (DELIVERED_AGENT_L, "delivered agent in L", Fraction(0.5)),
        (EXHAUSTED_AGENT_L, "exhausted agent in L", AgentChange(5.0)),
    ],
    ids=["percent", "fraction", "change"],
)
def test_a_state_vector_refuses_an_amount_built_as_another_quantity(
    position: int, role: str, swapped: float
) -> None:
    """A percent, a fraction or a change at an amount's position is a swapped value.

    Each lies inside the amount's range, so only its type shows that it is not an amount
    of agent. These entries are built as an `AgentAmount`, which refuses it, as a
    fraction's entries are built as a `Fraction`.
    """

    name = f"state[{position}] ({role})"

    with pytest.raises(TypeError) as refused:
        StateVector(_empty_state_with(position, swapped))

    assert str(refused.value) == (
        f"{name} of {float(swapped)!r} was built as {type(swapped).__name__}, which is not "
        f"AgentAmount: it is another quantity, so build AgentAmount from the value that "
        f"{name} should hold, not from this one (core/checked_number.py)"
    )


def test_a_state_vector_refuses_an_amount_that_is_not_a_number() -> None:
    """A `bool` is not an amount of agent, though it compares as a number."""

    with pytest.raises(TypeError, match=r"^state\[7\] \(exhausted agent in L\)"):
        StateVector(_empty_state_with(EXHAUSTED_AGENT_L, True))


def test_a_state_vector_stores_each_entry_as_a_plain_float() -> None:
    """Checked types and whole numbers come out as the plain `float`s they compare equal to.

    A state's entries reach `sum` in `propagate`, which compensates for rounding only where
    every term is exactly a `float` (`PL-5BD7`).
    """

    given = (Fraction(0.25), 0.5, 0, 1, Fraction(0.0), 0.75, AgentAmount(2.0), 3, 1)
    state = StateVector(given)

    assert state == (0.25, 0.5, 0.0, 1.0, 0.0, 0.75, 2.0, 3.0, 1.0)
    assert {type(entry) for entry in state} == {float}


def test_only_a_state_vector_passes_the_type_check() -> None:
    """A tuple of the same numbers is refused, because nothing checked it."""

    state = StateVector(_empty_state_with(ALVEOLAR_FRACTION, 0.5))
    require_state_vector("opening", state)

    with pytest.raises(TypeError) as raised:
        require_state_vector("opening", tuple(state))

    assert str(raised.value) == (
        "opening is a tuple, not a StateVector: a run returns its states from its stored "
        "states (StoredStates.state_at), and StateVector(...) builds one, which checks it "
        "once (core/governing_equations.py)"
    )


@pytest.mark.parametrize("protocol", PICKLE_PROTOCOLS)
def test_a_state_vector_restored_from_a_pickle_or_a_copy_is_checked_again(protocol: int) -> None:
    """A copy and a pickle rebuild the state through its constructor, so a bad one is refused.

    The edited pickle below holds an alveolar fraction of 1.5 where the saved
    state held 0.5, at every protocol. Before `CheckedTuple.__reduce__`,
    protocols 0 and 1 loaded such a state without its checks (`PL-LHCL` step
    (e)).
    """

    state = StateVector(_empty_state_with(ALVEOLAR_FRACTION, 0.5))
    saved = pickle.dumps(state, protocol=protocol)

    for restored in (copy.copy(state), copy.deepcopy(state), pickle.loads(saved)):
        assert type(restored) is StateVector
        assert restored == state

    with pytest.raises(SimulationConfigurationError, match=r"^state\[1\] \(alveolar"):
        pickle.loads(_tampered(saved, 0.5, 1.5, protocol))


def _fastest_time_constant_s(
    system: AgentUptakeSystem,
    fresh_gas_l_min: float,
    ventilation_l_min: float,
    cardiac_output_l_min: float,
) -> float:
    """Return the shortest time constant of the six concentrations at one setting, in seconds.

    `docs/VERIFICATION.md` § "The alveolar gas equation in the code" defines it: each
    eigenvalue of the 6×6 block of the system matrix has the time constant -1 / Re(lambda).
    At a setting where every flow is zero, nothing changes, and the result is `inf`.
    """

    system.set_fresh_gas_flow(FreshGasFlow(fresh_gas_l_min))
    system.set_alveolar_ventilation(AlveolarVentilation(ventilation_l_min))
    system.set_cardiac_output(CardiacOutput(cardiac_output_l_min))
    fractions = FIRST_TISSUE_FRACTION + TISSUE_GROUP_COUNT
    block = numpy.array(build_system_matrix(system.equation_settings()))[:fractions, :fractions]
    decaying = [-1.0 / value.real for value in numpy.linalg.eigvals(block) if value.real < 0.0]
    return min(decaying, default=inf)


def test_the_fastest_time_constant_is_the_one_the_model_document_prints() -> None:
    """The fastest process at any supported setting is isoflurane's 5.83 s, as printed.

    `docs/MODEL.md` § "Time constants" says that the shortest time constant of any supported
    setting is isoflurane's 5.83 s, at 10 L/min of fresh gas, 12 L/min of ventilation and
    about 9.3 L/min of cardiac output. `docs/VERIFICATION.md` § "Control timing at the
    one-second step" compares the step with it. The expected values are those printed
    figures, read from the section (`PL-KHZM`). The search follows `docs/VERIFICATION.md` §
    "The alveolar gas equation in the code": a grid of 11 fresh gas flows, 13 ventilations
    and 21 cardiac outputs across the supported ranges for each agent on each listed machine,
    then a golden-section search along cardiac output within one grid spacing of the grid's
    fastest point. A machine with a smaller circuit can have a faster process. So a second
    machine profile that changes the fastest process fails this test until both documents
    restate it. The figures are compared at the precision the document prints them, so no
    tolerance is chosen.

    `docs/VERIFICATION.md` restates the time constant in two places. Its control-timing
    section derives from it the fraction of the remaining gap that the fastest process
    closes in one step, as a decimal, as a percentage and as "about a sixth". Its section
    on the alveolar gas equation names the figure that the search gives. Each of these is
    read too, so a change to the model cannot leave either document behind.
    """

    found = []
    for agent_id, machine_id in product(AGENT_DATA_FILENAMES, MACHINE_DATA_FILENAMES):
        system = AgentUptakeSystem.for_agent(agent_id, machine_id)
        found.extend(
            (
                _fastest_time_constant_s(system, fresh_gas, ventilation, cardiac_output),
                agent_id,
                machine_id,
                fresh_gas,
                ventilation,
                cardiac_output,
            )
            for fresh_gas in numpy.linspace(
                MINIMUM_FRESH_GAS_FLOW_L_MIN, MAXIMUM_FRESH_GAS_FLOW_L_MIN, 11
            ).tolist()
            for ventilation in numpy.linspace(
                MINIMUM_ALVEOLAR_VENTILATION_L_MIN, MAXIMUM_ALVEOLAR_VENTILATION_L_MIN, 13
            ).tolist()
            for cardiac_output in numpy.linspace(
                MINIMUM_CARDIAC_OUTPUT_L_MIN, MAXIMUM_CARDIAC_OUTPUT_L_MIN, 21
            ).tolist()
        )
    _, agent_id, machine_id, fresh_gas, ventilation, grid_cardiac_output = min(found)

    system = AgentUptakeSystem.for_agent(agent_id, machine_id)
    spacing = (MAXIMUM_CARDIAC_OUTPUT_L_MIN - MINIMUM_CARDIAC_OUTPUT_L_MIN) / 20
    low = max(MINIMUM_CARDIAC_OUTPUT_L_MIN, grid_cardiac_output - spacing)
    high = min(MAXIMUM_CARDIAC_OUTPUT_L_MIN, grid_cardiac_output + spacing)
    ratio = (5**0.5 - 1) / 2
    for _ in range(60):
        left = high - ratio * (high - low)
        right = low + ratio * (high - low)
        if _fastest_time_constant_s(system, fresh_gas, ventilation, left) < (
            _fastest_time_constant_s(system, fresh_gas, ventilation, right)
        ):
            high = right
        else:
            low = left
    cardiac_output = (low + high) / 2
    fastest_s = _fastest_time_constant_s(system, fresh_gas, ventilation, cardiac_output)

    # The one sentence of the model document that states the fastest setting.
    printed_agent, printed_s, printed_fresh_gas, printed_ventilation, printed_output = (
        _printed_once(
            "MODEL.md",
            r"The fastest at any supported setting is (\w+)'s (\d+\.\d+) s, at (\d+) L/min of "
            r"fresh gas, (\d+) L/min of ventilation and about (\d+\.\d) L/min of cardiac output",
        )
    )

    assert (agent_id, fresh_gas, ventilation) == (
        printed_agent,
        float(printed_fresh_gas),
        float(printed_ventilation),
    )
    assert round(cardiac_output, 1) == float(printed_output)
    assert round(fastest_s, 2) == float(printed_s)

    # The sentences of the verification document that restate the figure and derive from it.
    step_fraction = 1.0 - exp(-SIMULATION_STEP_S / fastest_s)
    fraction_word, timing_s, percent = _printed_once(
        "VERIFICATION.md",
        r"The step is about a (\w+) of the fastest process in the model\.\*\* That process has "
        r"a time constant of (\d+\.\d+) s, .* In one step, the fastest process closes about "
        r"(\d+)% of its remaining gap",
    )
    formula_percent, formula_s, formula_fraction = _printed_once(
        "VERIFICATION.md", r"The (\d+)% per step is \$`1 - e\^\{-1/(\d+\.\d+)\} = (0\.\d+)`\$"
    )
    (search_s,) = _printed_once("VERIFICATION.md", r"The (\d+\.\d+) s figure comes from a search")
    assert {timing_s, formula_s, search_s} == {printed_s}
    assert fraction_word == ORDINALS[round(fastest_s / SIMULATION_STEP_S)]
    assert percent == formula_percent == str(round(100 * step_fraction))
    assert float(formula_fraction) == round(step_fraction, 3)


#: How `docs/VERIFICATION.md` names a fraction of one over a whole number in words.
ORDINALS = {4: "quarter", 5: "fifth", 6: "sixth", 7: "seventh", 8: "eighth"}


def _printed_once(document: str, pattern: str) -> tuple[str, ...]:
    """Return the figures of the one passage in `docs/<document>` that `pattern` matches.

    Line breaks in the document are read as single spaces, so a sentence matches however
    it is wrapped. A passage that is missing, or printed twice, fails the test.
    """

    text = " ".join(
        (Path(__file__).resolve().parents[2] / "docs" / document)
        .read_text(encoding="utf-8")
        .split()
    )
    # regex: each pattern finds one sentence in free prose, which has no structure to parse.
    found = re.findall(pattern, text)
    assert len(found) == 1, f"expected one passage in docs/{document} to match, found {found}"
    return found[0] if isinstance(found[0], tuple) else (found[0],)
