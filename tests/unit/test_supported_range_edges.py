"""Each checked type admits only values that the functions which take it can compute with.

A checked type, a subclass of `CheckedQuantity`, is built only through its
own check, and every function past that point takes the type
(`core/checked_number.py`). The defect that such a check exists to stop was
found one function at a time (`PL-YZ17`, `PL-5F76`, `PL-BPRK`). A check
accepted a value that a function could not compute with, or refused a value
by raising a Python error rather than the simulator's own error. Each defect
was found by somebody trying the value after the function had shipped,
because each check's tests covered only the edges that its author thought
of (`PL-V10T`).

So this module draws the values instead, for every checked type, and checks
one property. Every value that a type refuses, it refuses with the
simulator's own error. Every function that takes the type can compute with
every value that the type admits, giving either a finite result or the
simulator's own error. The test fails if an `OverflowError`, a `ValueError`,
a `ZeroDivisionError` or a non-finite number escapes.

**Found by type rather than listed.** The types are every subclass of
`CheckedQuantity` that the package defines, so a type added later is drawn
without editing this file. Until `PL-LHCL` step (d), this module found a
quantity through its `require_supported_*` guard instead, and so reached
five of the twelve types. A type that is built from other checked types, as
a `BloodFlow` is built from a `CardiacOutput` and a `PerfusionFraction`
(`core/blood_flow.py`), is drawn from the values those types admit. A
function takes a type wherever a parameter is annotated with it, under any
name and on any class. So `RunDefinition`'s `opened_at_s` is drawn as a
`CaseInstant`. A record is drawn through its constructor. So
`UptakeEquationSettings`'s three flows are drawn at their edges, in the
record that a run is built from. That record is how flows outside the
supported ranges reached a run in `PL-HSFV` (`PL-51B7`). A constructor
counts where it checks or computes. That includes a constructor written by
hand, and a dataclass's constructor when the dataclass has a `__post_init__`
or a `__setattr__` of its own, which checks each field as the constructor
writes it (`PL-19Y0`). A constructor does not count where it only stores,
as `app/controller.py`'s `ResumePoint` does. An instant at which a run is
only *read*, as in `state_at` and `segment_at`, is a `CaseInstant` too, so
it is drawn at the same edges as any other.
A function that is handed a collection of values whole is handed the one in
`TYPICAL`.

**The values a type admits at its edges.** A type's pool is every value it
admits among the edges of what it is built from. A function is handed the
drawn value where it first takes the type. Where it takes the type again,
it is handed values from the pool: each pair of those places gets every
pair of values, and every other place keeps the drawn value. For example, a
step's span is two instants, and a crossing inside the span is computed
only where the two differ.

**A run steps by one second and no other step** (`core/simulation_step.py`,
`PL-SZ6G`). So no step is drawn. Whatever is built or set is stepped by its
own `advance()`, which takes no argument.

**What is kept by hand is how to build what is found, and each part fails by
name rather than going untested.** `RECEIVERS` builds each class that a
method is found on. It also builds the record that a constructor is built
from, with only its drawn fields replaced. `TYPICAL` holds a value for a
parameter that no type draws, where a function takes one without a default.
`TIED` builds a record whose own check ties a drawn field to other fields, as
`UptakeEquationSettings` ties cardiac output to the tissue flows that sum to
it. `TIED_PLACES` names a record whose own check ties two places of one
type, as a dial may not exceed the vaporizer's maximum. `NARROWED` names a
record that holds a field to a narrower range than the field's type, with
the guard that states the narrower range, as a run's state holds no more
steps than the supported run length allows. A constructor is held to a
stricter rule than the rest. It must build at every drawing whose values its
types admit outside `NARROWED`'s range, and a record that refuses one is
named. It must also refuse every value that `NARROWED` refuses. A record in
`TIED_PLACES` may refuse a drawing, but not every drawing of a value. That
rule stops a tie that the tables do not list from silently drawing nothing
at all.

**One infinity is the domain's own.** A time constant is infinite where
nothing flows. `core/__init__.py` has each compartment return infinity there
rather than divide by zero. Where so little flows that the quotient
overflows, `inf` is the same answer over any span that a run can reach.
`INFINITE_WHERE_NOTHING_FLOWS` names the properties that may compute this infinity.
Nothing else may compute `inf`, and nothing at all may compute `-inf` or
`nan`.

**Drawn, and the edges every time.** Hypothesis draws each value across and
beyond every bound that a module defining a checked type declares, as a
`MINIMUM_` or `MAXIMUM_` constant. Every ordinary run draws the
same values, so a failing run reproduces exactly, and a weekly run draws new
ones (`tests/hypothesis_profiles.py`). Some
edges are checked on every run, whatever Hypothesis draws. For a `float` they
are the IEEE 754 edges (the infinities, NaN, signed zero, the subnormals and
the largest float), and each bound and its two neighbors. For a count or an
instant they are each whole-number bound and the whole numbers beside it, and
an integer one digit longer than CPython will print
(`sys.get_int_max_str_digits`).
"""

from __future__ import annotations

import dataclasses
import importlib
import inspect
import itertools
import math
import pkgutil
import sys
import types
import typing
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from functools import cache
from itertools import product

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from test_numerical_envelope_sweep import EDGES as SWEPT
from test_numerical_envelope_sweep import WHOLE_EDGES as SWEPT_WHOLE

import anesthesia_sim
from anesthesia_sim.app.agent_cost import WITHHELD_DELIVERED, DeliveredShown
from anesthesia_sim.app.bookmarks import BookmarkCrossing, BookmarkSet, TimeBookmark
from anesthesia_sim.app.chart_frame import ChartFrame, RunInput, assemble_chart_frame
from anesthesia_sim.app.chart_time_base import SELECTABLE_TIME_BASES
from anesthesia_sim.app.control_record import ControlChange, ControlInput
from anesthesia_sim.app.control_timeline import ControlAdjustment
from anesthesia_sim.app.controller import (
    BranchedCase,
    RunRecord,
    RunSettings,
    SimulationController,
    SimulationSnapshot,
)
from anesthesia_sim.app.formatting import ChartCeiling, chart_axis_top_percent
from anesthesia_sim.app.run_series import COMPARTMENT_QUANTITIES
from anesthesia_sim.core.agent_amount import AgentAmount
from anesthesia_sim.core.agent_capacity import (
    GAS_PHASE_COEFFICIENT,
    AgentCapacity,
    require_within_the_capacity,
)
from anesthesia_sim.core.agent_simulation_validation import (
    UNCOMPENSATED,
    AgentSimulationValidationResult,
    AgentSimulationValidator,
    AgentSimulationValidatorState,
    TotalsCompensation,
)
from anesthesia_sim.core.alveolar import AlveolarCompartment
from anesthesia_sim.core.blood import VenousBloodCompartment
from anesthesia_sim.core.blood_flow import BloodFlow
from anesthesia_sim.core.checked_number import CheckedQuantity
from anesthesia_sim.core.circuit import BreathingCircuit, BreathingCircuitState, FreshGasExchange
from anesthesia_sim.core.concentration import Fraction, MacPercent, Percent
from anesthesia_sim.core.exceptions import AnesthesiaSimulationError
from anesthesia_sim.core.exponential_approach import TimeConstant, TimeConstantsElapsed
from anesthesia_sim.core.governing_equations import (
    TissueGroupEquationSettings,
    UptakeEquationSettings,
    build_system_matrix,
)
from anesthesia_sim.core.matrix_exponential import SquaringCount
from anesthesia_sim.core.numerical_envelope import PartitionCoefficient
from anesthesia_sim.core.parameters import (
    AgentParameters,
    BreathingCircuitParameters,
    ReferenceAdultParameters,
    load_reference_adult_parameters,
    load_reference_circle_system_parameters,
    load_sevoflurane_parameters,
    require_one_mac_deliverable,
)
from anesthesia_sim.core.patient import PatientCompartments
from anesthesia_sim.core.run_definition import RunDefinition
from anesthesia_sim.core.simulation import SimulationState
from anesthesia_sim.core.stored_states import Keyframe, StoredStates
from anesthesia_sim.core.supported_ranges import (
    MAXIMUM_ELAPSED_SIMULATION_TIME_S,
    MAXIMUM_STEP_COUNT,
    AlveolarVentilation,
    CardiacOutput,
    CaseInstant,
    FreshGasFlow,
    StepCount,
    TimeStep,
    describe_count,
    require_supported_step_count,
    require_within_input_ceiling,
)
from anesthesia_sim.core.tissue import TissueGroup
from anesthesia_sim.core.uptake_system import AgentUptakeSystem, UptakeStepResult
from anesthesia_sim.core.validation import require_positive_finite, require_within_vaporizer_maximum

Function = Callable[..., object]

SEVOFLURANE = load_sevoflurane_parameters()


def _run_definition() -> RunDefinition:
    system = AgentUptakeSystem.default()

    return RunDefinition(system.equation_settings(), opened_at_s=CaseInstant(0))


def _equation_settings_at(cardiac_output_l_min: CardiacOutput) -> UptakeEquationSettings:
    """Return the settings that a run is built from at this cardiac output.

    Each tissue's flow is its share of the output, as the patient's own flows
    are (`PatientCompartments`).
    """

    system = AgentUptakeSystem.default()
    system.set_cardiac_output(cardiac_output_l_min)

    return system.equation_settings()


def _agent_with_vaporizer_maximum(percent: Percent) -> AgentParameters:
    """Return sevoflurane's parameters with this vaporizer maximum, and its MAC no higher.

    An agent's MAC must be deliverable by its own vaporizer
    (`require_one_mac_deliverable`), so a maximum below sevoflurane's MAC
    lowers the MAC to the maximum.
    """

    mac_percent = min(float(SEVOFLURANE.mac_at_age_40_percent), float(percent))

    return dataclasses.replace(
        SEVOFLURANE,
        max_delivered_concentration_percent=percent,
        mac_at_age_40_percent=MacPercent(mac_percent),
    )


def _require_room_for_a_mac(percent: Percent) -> None:
    """Refuse a vaporizer maximum below the smallest MAC that `MacPercent` builds.

    An agent's MAC must be deliverable by its own vaporizer
    (`require_one_mac_deliverable`). So below that smallest MAC, no MAC fits
    under the maximum, and the agent's record cannot be built at all.
    """

    require_positive_finite("max_delivered_concentration_percent", percent)
    MacPercent(float(percent), name="max_delivered_concentration_percent")


# A time bookmark has no default. So the bookmark that the bookmark classes are
# built with marks the middle of the span, where a step can reach it from
# either side.
MARK = TimeBookmark(CaseInstant(MAXIMUM_ELAPSED_SIMULATION_TIME_S // 2))


def _chart_runs() -> tuple[RunInput, ...]:
    """One run that has not started, as a frame of the charts reads it."""

    controller = SimulationController()

    return (RunInput("Run 1", controller, controller.snapshot(), ()),)


def _chart_frame() -> ChartFrame:
    """The frame one tick draws for a run that has not started, at the narrowest width.

    A frame records the instant its window was held at and the run's newest
    instant (`PL-Z7LY`), so its constructor is drawn at both.
    """

    return assemble_chart_frame(
        _chart_runs(),
        SELECTABLE_TIME_BASES[0],
        COMPARTMENT_QUANTITIES,
        plot_width_px=CHART_PLOT_WIDTH_PX,
        held_start_s=None,
        ceiling=ChartCeiling.STANDARD,
    )


# The width of a chart's plot, in logical pixels, for a frame drawn here. Any
# positive width gives the frame a column for each pixel.
CHART_PLOT_WIDTH_PX = 600.0


# The validation result that the default run opens with. The result is
# frozen, so this one record serves every drawing. The result's constructor
# takes five agent amounts, and each combination of their values is drawn, so
# building a run for each drawing took this test past its five-minute limit.
OPENING_VALIDATION = AgentUptakeSystem.default().agent_simulation_validation


# How to build each class that a checked type is found on, and the record
# that a constructor is built from, with only its drawn fields replaced. Each
# is built at its defaults where it has them. The bookmark set holds the one
# mark, and the crossing names it, because a crossing names at least one mark.
# This map is kept by hand, and checked: a method found on a class missing
# here fails the test by name.
RECEIVERS: Mapping[type, Callable[[], object]] = {
    AgentParameters: lambda: SEVOFLURANE,
    AgentSimulationValidationResult: lambda: OPENING_VALIDATION,
    AgentSimulationValidator: AgentSimulationValidator,
    AgentSimulationValidatorState: lambda: AgentSimulationValidator().capture_state(),
    AgentUptakeSystem: AgentUptakeSystem.default,
    ChartFrame: _chart_frame,
    AlveolarCompartment: lambda: AgentUptakeSystem.default().alveoli,
    BookmarkCrossing: lambda: BookmarkCrossing(MARK.instant_s, time_bookmarks=(MARK,)),
    BookmarkSet: lambda: BookmarkSet(time_bookmarks=(MARK,)),
    BranchedCase: lambda: BranchedCase(SimulationController()),
    BreathingCircuit: lambda: AgentUptakeSystem.default().circuit,
    BreathingCircuitParameters: load_reference_circle_system_parameters,
    BreathingCircuitState: lambda: AgentUptakeSystem.default().circuit.capture_state(),
    ControlAdjustment: lambda: ControlAdjustment(
        ControlInput.FRESH_GAS_FLOW, CaseInstant(0), CaseInstant(0), 6.0, 2.0, 1
    ),
    DeliveredShown: lambda: WITHHELD_DELIVERED,
    ControlChange: lambda: ControlChange(
        CaseInstant(0), 1, ControlInput.FRESH_GAS_FLOW, 6.0, 2.0, "L/min"
    ),
    FreshGasExchange: lambda: AgentUptakeSystem.default().advance().fresh_gas_exchange,
    Keyframe: lambda: Keyframe(CaseInstant(0), AgentUptakeSystem.default().case_state()),
    PatientCompartments: lambda: AgentUptakeSystem.default().patient,
    ReferenceAdultParameters: load_reference_adult_parameters,
    RunDefinition: _run_definition,
    # A run's settings, record and snapshot check that a failure's reason and its
    # kind are recorded together (`PL-XWCH`), so their constructors are drawn.
    RunRecord: lambda: SimulationController().record(),
    RunSettings: lambda: SimulationController().settings(),
    SimulationController: SimulationController,
    SimulationSnapshot: lambda: SimulationController().snapshot(),
    SimulationState: SimulationState,
    StoredStates: lambda: StoredStates(
        AgentUptakeSystem.default().case_state(), CaseInstant(0), UNCOMPENSATED
    ),
    TimeBookmark: lambda: MARK,
    TotalsCompensation: lambda: UNCOMPENSATED,
    TissueGroup: lambda: AgentUptakeSystem.default().patient.fat,
    TissueGroupEquationSettings: lambda: AgentUptakeSystem.default().equation_settings().tissues[0],
    UptakeEquationSettings: lambda: AgentUptakeSystem.default().equation_settings(),
    UptakeStepResult: lambda: AgentUptakeSystem.default().advance(),
    VenousBloodCompartment: lambda: AgentUptakeSystem.default().patient.venous_blood,
}

# How to build a record at a drawn value where the record's own check ties
# that field to other fields. Replacing that field alone would be refused at
# every value except the one it already holds. Here, the tissue flows must sum
# to cardiac output.
TIED: Mapping[tuple[type, type], Callable[[typing.Any], object]] = {
    (AgentParameters, Percent): _agent_with_vaporizer_maximum,
    (UptakeEquationSettings, CardiacOutput): _equation_settings_at,
}

# A record that holds one of its fields to a narrower range than the field's
# type, and the guard that states the narrower range. A run's state holds no
# more steps than the supported run length allows, though a step count is any
# whole number from zero up. An agent's MAC and its dial are held to what its
# vaporizer delivers, and the vaporizer's maximum must leave room for a MAC.
# A chart frame holds its top as a percent of one atmosphere, so it refuses a
# MAC whose multiple at the chart's top is past 100%. The equations' settings
# hold the dial at or below the coupled model's input ceiling of 99%. The
# guard is applied to the drawn value, which goes where the record first takes
# its type: for the equations' settings, that is the dial. A patient's two
# default flows and a machine's stated opening flow are held above zero, as the
# loader holds them, though each flow's supported range starts at zero
# (`PL-LHCL`). A compartment holds no more agent than its capacity, though an
# amount is any nonnegative finite number of liters (`core/agent_amount.py`).
# The record must refuse every value that the guard refuses, with the
# simulator's own error, and build at every other.
NARROWED: Mapping[tuple[type, type], Callable[[typing.Any], object]] = {
    (AgentParameters, MacPercent): lambda mac: require_one_mac_deliverable(
        mac, SEVOFLURANE.max_delivered_concentration_percent
    ),
    (ChartFrame, MacPercent): lambda mac: Percent(
        chart_axis_top_percent(mac, ChartCeiling.STANDARD), name="axis_top_percent"
    ),
    (AgentParameters, Percent): _require_room_for_a_mac,
    (SimulationController, Percent): lambda percent: require_within_vaporizer_maximum(
        "delivered_concentration_percent", percent, SEVOFLURANE.max_delivered_concentration_percent
    ),
    (SimulationState, StepCount): require_supported_step_count,
    (UptakeEquationSettings, Percent): lambda percent: require_within_input_ceiling(
        "delivered_concentration_percent", percent
    ),
    (ReferenceAdultParameters, AlveolarVentilation): lambda flow: require_positive_finite(
        "default_alveolar_ventilation_l_min", flow
    ),
    (ReferenceAdultParameters, CardiacOutput): lambda flow: require_positive_finite(
        "default_cardiac_output_l_min", flow
    ),
    (BreathingCircuitParameters, FreshGasFlow): lambda flow: require_positive_finite(
        "default_fresh_gas_flow_l_min", flow
    ),
    (AlveolarCompartment, AgentAmount): lambda amount: require_within_the_capacity(
        "agent_amount_l",
        amount,
        AgentCapacity(RECEIVERS[AlveolarCompartment]().gas_volume_l, GAS_PHASE_COEFFICIENT),
        "alveoli",
    ),
    (TissueGroup, AgentAmount): lambda amount: require_within_the_capacity(
        "agent_amount_l", amount, RECEIVERS[TissueGroup]().capacity_l, "fat"
    ),
    (VenousBloodCompartment, AgentAmount): lambda amount: require_within_the_capacity(
        "agent_amount_l", amount, RECEIVERS[VenousBloodCompartment]().capacity_l, "venous blood"
    ),
}

# A record whose own check ties two places that take the same type. A drawing
# that moves one of those places against the other may be refused, but each
# value of the type must still build with some value at the other places. A
# dial may not exceed the vaporizer's maximum. Each tissue:blood coefficient,
# a tissue:gas coefficient divided by the blood:gas one, must lie in the
# numerical envelope. Every other record that takes a type at several places
# must build at every drawing, as a record that takes it once must.
TIED_PLACES: frozenset[tuple[type, type]] = frozenset(
    {
        (AgentParameters, PartitionCoefficient),
        (BreathingCircuit, Percent),
        (UptakeEquationSettings, Percent),
    }
)

# A value for each parameter that the type being drawn does not bound, where
# a function that takes the type takes one without a default. The values are the
# count of a run that has not stepped and the state it opens at, and the
# narrowest width that the chart's selector offers. A chart frame is assembled
# for one run that has not started, with every compartment shown, and a
# window is stepped from one that starts at zero. A compartment stepped on its
# own takes a one-second step, and the venous pool steps towards a tissue
# return of zero. The first-order approach is taken from 0.01 towards 0.02,
# which is an amount in liters or a fraction. An amount approaches over a
# one-second step with a time constant of a minute, and a fraction over one
# time constant. A propagator is formed from the default system's matrix.
# The other values give a bookmark set's view of a run that has reached no
# mark, has crossed no height and is neither at its cap nor failed. The squarings
# are those of a shipped agent's step, which needs none, and a bound on a run's
# rounding is taken over the longest run. A compensation of the running totals
# is built with nothing yet compensated. A prediction at chosen
# seconds is given none, so it predicts nothing past its opening. The F_A/F_I
# reading is taken at an alveolar fraction half the inspired one, a state on the
# wash-in curve, so the drawn ventilation alone decides the reading's domain.
# Where a value belongs to an agent, such as the name on the 1 MAC line or the
# MAC-awake band's fraction and spread, it is sevoflurane's at age 40, from its
# data file. A guard on a compartment's capacity is given the default fat
# group's volume, its tissue:gas coefficient and the capacity that they make.
# A system is resumed at the state that the default system opens at. A liquid
# volume is converted from 1 L of vapor.
FAT = AgentUptakeSystem.default().patient.fat

TYPICAL: Mapping[str, object] = {
    "adjustment_count": 0,
    "after": {},
    "age_years": 40,
    "agent_amount_l": AgentAmount(1.0),
    "agent_display_name": SEVOFLURANE.display_name,
    "alveolar_partial_pressure_fraction": 0.01,
    "before": {},
    "arterial_partial_pressure_fraction": Fraction(0.01),
    "blood_flow_l_min": AgentUptakeSystem.default().patient.fat.blood_flow_l_min_at(
        CardiacOutput(5.0)
    ),
    "blood_gas_partition_coefficient": SEVOFLURANE.blood_gas_partition_coefficient,
    "capacity_l": FAT.capacity_l,
    "cardiac_output_l_min": CardiacOutput(5.0),
    "ceiling": ChartCeiling.STANDARD,
    "compartment": "fat tissue",
    "compensation": UNCOMPENSATED,
    "equilibrium": 0.02,
    "fraction_of_mac": SEVOFLURANE.mac_awake.fraction_of_mac,
    "held_l": AgentAmount(1.0),
    "initial": 0.01,
    "initial_state": AgentUptakeSystem.default().state_vector(),
    "inspired_partial_pressure_fraction": 0.02,
    "mac_percent": MacPercent(float(SEVOFLURANE.mac_at_age_40_percent)),
    "matrix": build_system_matrix(AgentUptakeSystem.default().equation_settings()),
    "name": "Branch 1",
    "opening": AgentUptakeSystem.default().case_state(),
    "partial_pressure_fraction": Fraction(0.01),
    "coefficient": FAT.tissue_gas_partition_coefficient,
    "plot_width_px": CHART_PLOT_WIDTH_PX,
    "reached_crossings": frozenset(),
    "run_failed": False,
    "runs": _chart_runs(),
    "seconds": (),
    "shown": COMPARTMENT_QUANTITIES,
    "squarings": SquaringCount(0),
    "standard_deviation_fraction_of_mac": SEVOFLURANE.mac_awake.standard_deviation_fraction_of_mac,
    "start_s": 0.0,
    "state": AgentUptakeSystem.default().case_state(),
    "simulation_step_s": TimeStep(1.0),
    "snapshot": None,
    "step_count": StepCount(0),
    "step_s": TimeStep(1.0),
    "steps": StepCount(MAXIMUM_STEP_COUNT),
    "stopped_at_cap": False,
    "time_base": SELECTABLE_TIME_BASES[0],
    "time_constant_s": TimeConstant(60.0),
    "time_constants_elapsed": TimeConstantsElapsed(1.0),
    "tissue_return_partial_pressure_fraction": Fraction(0.0),
    "value": FAT.volume_l,
    "vapour_volume_l": AgentAmount(1.0),
    "volume_l": FAT.volume_l,
}

# A value that a function takes beside the drawn one, and that every caller
# derives from the drawn one, so a fixed value would describe no call. The
# chart's top is always a multiple of the running agent's MAC, so the MAC axis
# is placed against the standard top for the drawn MAC. Given a top unrelated
# to its MAC, `mac_axis_ticks` would build one tick per step up to that top.
ALONGSIDE: Mapping[str, Callable[[Mapping[str, object]], object]] = {
    "max_percent": lambda drawing: chart_axis_top_percent(
        typing.cast(MacPercent, drawing["mac_percent"]), ChartCeiling.STANDARD
    )
}

# These are the properties and methods that may compute `inf`. Each is a time
# constant that is `inf` where nothing flows, or where so little flows that the
# quotient overflows. The venous pool's time constant takes the cardiac output,
# and a tissue's takes its `BloodFlow`, so both are drawn (`PL-GKG4`).
INFINITE_WHERE_NOTHING_FLOWS: frozenset[object] = frozenset(
    {
        BreathingCircuit.time_constant_s,
        TissueGroup.time_constant_s,
        VenousBloodCompartment.time_constant_s,
    }
)


def _without_none(annotation: object) -> object:
    """Return `X` for `X | None`, such as a chart frame's optional branch point."""

    members = [member for member in typing.get_args(annotation) if member is not type(None)]
    is_union = (
        isinstance(annotation, types.UnionType) or typing.get_origin(annotation) is typing.Union
    )

    return members[0] if is_union and len(members) == 1 else annotation


@cache
def _parameters(function: Function) -> dict[str, object]:
    """Return each annotated parameter's type, in signature order, excluding `self`.

    A method of a generic class, such as `class _RunWidgets[W: QWidget]`, names
    the class's type parameters in its annotations. Those parameters are not
    module globals, so they are passed in from the class the method is on.
    """

    owner: object = sys.modules[function.__module__]

    for part in function.__qualname__.split(".")[:-1]:
        owner = getattr(owner, part, None)

    type_parameters = getattr(owner, "__type_params__", ())
    hints = typing.get_type_hints(
        function, localns={parameter.__name__: parameter for parameter in type_parameters}
    )

    return {
        name: _without_none(hints[name])
        for name in inspect.signature(function).parameters
        if name in hints
    }


def _modules() -> Iterator[types.ModuleType]:
    for found in pkgutil.walk_packages(anesthesia_sim.__path__, f"{anesthesia_sim.__name__}."):
        yield importlib.import_module(found.name)


def _checks_or_computes(owner: type, name: str) -> bool:
    if name != "__init__":
        return not name.startswith("_")

    return (
        not dataclasses.is_dataclass(owner)
        or hasattr(owner, "__post_init__")
        or _checks_every_write(owner)
    )


def _checks_every_write(owner: type) -> bool:
    """Return whether a dataclass's constructor checks through a `__setattr__` of its own.

    `PL-19Y0` moved five records' checks out of `__post_init__` and into the
    write, which the constructor makes like any other write. While this test
    looked only for a `__post_init__`, those constructors dropped out of the
    draw and nothing failed. Among the checks lost were `BreathingCircuit`'s
    fresh gas flow and `AlveolarCompartment`'s ventilation. The `__setattr__`
    that a frozen dataclass is given refuses every write after construction
    and checks nothing, so it does not count. A frozen dataclass cannot define
    its own.
    """

    return (
        "__setattr__" in vars(owner)
        and not typing.cast(typing.Any, owner).__dataclass_params__.frozen
    )


def _callables() -> Iterator[tuple[type | None, Function]]:
    """Yield the public callables in the package, each with the class it is on.

    They are every public function, every public method, and every
    constructor that checks or computes.
    """

    for module in _modules():
        for name, value in vars(module).items():
            if getattr(value, "__module__", None) != module.__name__:
                continue

            if inspect.isfunction(value) and not name.startswith("_"):
                yield None, value
            elif inspect.isclass(value):
                for member_name, member in vars(value).items():
                    if inspect.isfunction(member) and _checks_or_computes(value, member_name):
                        yield value, member


CALLABLES = tuple(_callables())


def _checked_types() -> tuple[type, ...]:
    """Return every checked type that the package defines, in the order of their names.

    A checked type is a subclass of `CheckedQuantity`, which can be built only
    through its own check (`core/checked_number.py`). So a type added later is
    drawn without editing this file.
    """

    found = {
        value
        for module in _modules()
        for value in vars(module).values()
        if inspect.isclass(value)
        and issubclass(value, CheckedQuantity)
        and value is not CheckedQuantity
        and value.__module__ == module.__name__
    }

    return tuple(sorted(found, key=lambda checked: checked.__qualname__))


CHECKED_TYPES = _checked_types()

BOUND_MODULES = tuple(
    sorted(
        {sys.modules[checked.__module__] for checked in CHECKED_TYPES},
        key=lambda module: module.__name__,
    )
)
"""The modules that define a checked type. Their bounds are the edges every type is drawn at."""


def _behind(checked: type) -> tuple[tuple[type | None, Function], ...]:
    """Return every function that takes `checked`, under any parameter name and on any class."""

    return tuple(
        (owner, function)
        for owner, function in CALLABLES
        if checked in _parameters(function).values()
    )


BOUNDS = sorted(
    {
        value
        for module in BOUND_MODULES
        for name, value in vars(module).items()
        if name.startswith(("MINIMUM_", "MAXIMUM_")) and type(value) is float
    }
)

# The bounds declared as whole numbers: the supported run length in seconds,
# and the count of one-second steps that reaches it.
WHOLE_BOUNDS = sorted(
    {
        value
        for module in BOUND_MODULES
        for name, value in vars(module).items()
        if name.startswith(("MINIMUM_", "MAXIMUM_")) and type(value) is int
    }
)

TOO_LONG_TO_PRINT = 10 ** sys.get_int_max_str_digits()


def _neighbours(value: float) -> tuple[float, float, float]:
    return math.nextafter(value, -math.inf), value, math.nextafter(value, math.inf)


FLOAT_EDGES = tuple(
    {
        repr(value): value
        for value in (
            math.inf,
            -math.inf,
            math.nan,
            0.0,
            -0.0,
            5e-324,
            -5e-324,
            math.nextafter(sys.float_info.min, 0.0),
            sys.float_info.min,
            -sys.float_info.min,
            sys.float_info.max,
            -sys.float_info.max,
            *(edge for bound in BOUNDS for edge in _neighbours(bound)),
        )
    }.values()
)

FLOATS = st.one_of(
    st.floats(),
    *(
        st.floats(min_value=bound - max(1.0, abs(bound)), max_value=bound + max(1.0, abs(bound)))
        for bound in BOUNDS
    ),
)

# The whole numbers at a count's or an instant's edges: zero and the numbers
# beside it, each whole-number bound and the numbers beside it, the first
# integers that a `float` cannot hold exactly, and an integer too long to print.
WHOLE_EDGES = tuple(
    sorted(
        {
            0,
            1,
            -1,
            2**53,
            2**53 + 1,
            2**63,
            TOO_LONG_TO_PRINT,
            -TOO_LONG_TO_PRINT,
            *(bound + offset for bound in WHOLE_BOUNDS for offset in (-1, 0, 1)),
        }
    )
)

WHOLE_NUMBERS = st.one_of(
    st.integers(),
    st.sampled_from(WHOLE_EDGES),
    *(st.integers(min_value=-bound, max_value=2 * bound + 1) for bound in WHOLE_BOUNDS),
)


def _constructor_parts(checked: type) -> dict[str, object]:
    """Return what a checked type is built from: each parameter without a default, with its type.

    Most types are built from one `float` or one `int`. A `BloodFlow` is built
    from a `CardiacOutput` and a `PerfusionFraction` (`core/blood_flow.py`). A
    parameter with a default, such as the name that a `Fraction` gives in a
    refusal, is left at its default.
    """

    annotations = _parameters(checked.__new__)

    return {
        name: annotations[name]
        for name, parameter in inspect.signature(checked.__new__).parameters.items()
        if name != "cls" and parameter.default is inspect.Parameter.empty
    }


def _built(checked: type, arguments: Mapping[str, object]) -> object | None:
    """Build `checked` from `arguments`, or return None where the type refuses them.

    A refusal must be the simulator's own error. Any other error escapes and
    fails the test.
    """

    with _naming(checked.__name__, arguments):
        try:
            built: object = checked(**arguments)
        except AnesthesiaSimulationError:
            return None

    return built


def _edges(annotation: object) -> tuple[object, ...]:
    """Return the edge values of one part that a checked type is built from."""

    if annotation is float:
        return FLOAT_EDGES

    if annotation is int:
        return WHOLE_EDGES

    if annotation in CHECKED_TYPES:
        return _pool(annotation)

    pytest.fail(f"no edges for a part of a checked type of type {annotation!r}")


def _drawn(annotation: object) -> st.SearchStrategy[object]:
    """Return the drawn values of one part that a checked type is built from."""

    if annotation is float:
        return FLOATS

    if annotation is int:
        return WHOLE_NUMBERS

    if annotation in CHECKED_TYPES:
        return st.sampled_from(_pool(annotation))

    pytest.fail(f"no strategy for a part of a checked type of type {annotation!r}")


@cache
def _pool(checked: type) -> tuple[object, ...]:
    """Return every value that `checked` accepts at the edges of what it is built from.

    Each edge is built as the type. A place that takes the type again is
    handed these values.
    """

    parts = _constructor_parts(checked)
    built = (
        _built(checked, dict(zip(parts, values, strict=True)))
        for values in product(*(_edges(annotation) for annotation in parts.values()))
    )

    return tuple(value for value in built if value is not None)


def _require_finite(value: object, function: Function) -> None:
    if isinstance(value, float):
        assert math.isfinite(value), f"{function.__qualname__} computed {value}"
    elif isinstance(value, (tuple, list)):
        for item in value:
            _require_finite(item, function)
    elif dataclasses.is_dataclass(value) and not isinstance(value, type):
        for field in dataclasses.fields(value):
            _require_finite(getattr(value, field.name), function)


def _drawings(
    function: Function, values: Mapping[type, object], pools: Mapping[type, tuple[object, ...]]
) -> Iterator[dict[str, object]]:
    """Yield each way to hand `function` what was drawn.

    The drawn value goes where the function first takes the value's type.
    Where the function takes the type again, it gets values from the type's
    pool, so that each pair of those places gets every pair of values.
    Every combination at more places would grow as a power of the pool's
    size: a run's snapshot takes six fractions. `_covering_rows` gives every
    pair in about as many calls as one pair of places takes alone.
    """

    first: dict[str, object] = {}
    again: dict[str, tuple[object, ...]] = {}

    annotations = _parameters(function)

    for name, annotation in annotations.items():
        if annotation in values:
            if any(annotations[taken] is annotation for taken in first):
                again[name] = pools[typing.cast(type, annotation)]
            else:
                first[name] = values[typing.cast(type, annotation)]

    if not again:
        yield first
        return

    places = list(again)
    levels = max(len(pool) for pool in again.values())

    for row in _covering_rows(len(places), levels):
        yield {
            **first,
            **{
                name: again[name][index % len(again[name])]
                for name, index in zip(places, row, strict=True)
            },
        }


def _covering_rows(columns: int, levels: int) -> Iterator[tuple[int, ...]]:
    """Yield rows of indices in which each pair of columns takes every pair below `levels`.

    With one column, the rows are each index once. Otherwise, let p be the
    smallest prime that is at least `levels` and at least `columns`. Row
    (a, b), for a and b from 0 to p - 1, holds (a + j*b) mod p in column j.
    For two columns i and j, the map from (a, b) to the row's two entries is
    one to one, because j - i is not a multiple of p. So the p*p rows hold
    every pair of entries in those two columns exactly once. The caller
    reduces an entry at or above a pool's size by that size, which still
    leaves every pair of the pool's values in the rows.
    """

    if columns == 1:
        yield from ((index,) for index in range(levels))
        return

    prime = next(
        candidate
        for candidate in itertools.count(max(levels, columns))
        if all(candidate % divisor for divisor in range(2, math.isqrt(candidate) + 1))
    )

    for a, b in product(range(prime), repeat=2):
        yield tuple((a + column * b) % prime for column in range(columns))


def _arguments(function: Function, drawing: Mapping[str, object]) -> dict[str, object]:
    """Return the arguments to call `function` with.

    Each argument is what was drawn for it. Otherwise it is what `ALONGSIDE`
    derives from what was drawn, the parameter's default, the shipped value
    that `TYPICAL` holds, or the class that `RECEIVERS` builds.
    """

    annotations = _parameters(function)
    arguments: dict[str, object] = {}

    for name, parameter in inspect.signature(function).parameters.items():
        if name == "self":
            continue

        if name in drawing:
            arguments[name] = drawing[name]
        elif name in ALONGSIDE:
            arguments[name] = ALONGSIDE[name](drawing)
        elif parameter.default is not inspect.Parameter.empty:
            continue
        elif name in TYPICAL:
            arguments[name] = TYPICAL[name]
        elif annotations.get(name) in RECEIVERS:
            arguments[name] = RECEIVERS[typing.cast(type, annotations[name])]()
        else:
            pytest.fail(
                f"{function.__qualname__} takes {name}, which this type does not draw and "
                f"TYPICAL holds no value for"
            )

    return arguments


def _is_frozen(owner: type) -> bool:
    """Return whether `owner` is a dataclass whose fields cannot be set once it is built."""

    built: typing.Any = owner

    return bool(built.__dataclass_params__.frozen)


@cache
def _opening_record(owner: type) -> object:
    """Return the record that `RECEIVERS` builds for a frozen `owner`, built once.

    A drawing replaces fields in a copy of the record, and nothing here can
    change the record itself, so one record serves every drawing. A run's
    snapshot takes six fractions and is drawn about 47,000 times. Opening a
    run for each of those drawings took most of this module's time (`PL-RBMY`).
    """

    return RECEIVERS[owner]()


def _build(
    owner: type, function: Function, values: Mapping[type, object], drawing: Mapping[str, object]
) -> object:
    """Build `owner` with what was drawn for its constructor.

    The record is built through `TIED` where its check ties the drawn field
    to other fields. Otherwise it is built from the record that `RECEIVERS`
    holds, with only the drawn fields replaced, or from the constructor's
    defaults.
    """

    for drawn, value in values.items():
        if (owner, drawn) in TIED:
            return TIED[owner, drawn](value)

    if dataclasses.is_dataclass(owner) and owner in RECEIVERS:
        record: typing.Any = _opening_record(owner) if _is_frozen(owner) else RECEIVERS[owner]()

        return dataclasses.replace(record, **drawing)

    return owner(**_arguments(function, drawing))


def _takes_only_self(function: Function) -> bool:
    return list(inspect.signature(function).parameters) == ["self"]


def _step(built: object) -> None:
    """Take a step on whatever was just built or set, and read what it reports.

    Stepping and reading the reports is where a value that was set, rather
    than computed, is used in a computation. A run is stepped by its own
    `advance()`, which takes no argument, because a run moves only by the
    one-second step. A compartment's own `advance` takes a step and its
    inputs, and it is not called here.
    """

    for owner, function in CALLABLES:
        if owner is type(built) and function.__name__ == "advance" and _takes_only_self(function):
            _require_finite(getattr(built, function.__name__)(), function)

    for name, member in vars(type(built)).items():
        if isinstance(member, property) and not name.startswith("_") and member.fget is not None:
            returned = typing.get_type_hints(member.fget).get("return")

            if (
                isinstance(returned, type)
                and issubclass(returned, (float, int))
                and returned is not bool
            ):
                value = getattr(built, name)

                if not (member in INFINITE_WHERE_NOTHING_FLOWS and value == math.inf):
                    _require_finite(value, member.fget)


@contextmanager
def _naming(called: str, values: Mapping[str, object]) -> Iterator[None]:
    try:
        yield
    except BaseException as failure:
        shown = ", ".join(
            f"{name}={describe_count(value) if isinstance(value, int) else repr(value)}"
            for name, value in values.items()
        )
        failure.add_note(f"{called}({shown})")
        raise


def _computes_with(
    owner: type | None,
    function: Function,
    values: Mapping[type, object],
    pools: Mapping[type, tuple[object, ...]],
) -> None:
    """Call one function that takes a checked type with values the type admits.

    The function must return a finite result or raise the simulator's own
    refusal. A constructor must build, except where `NARROWED` refuses the
    value, and there it must refuse. A record in `TIED_PLACES` may refuse a
    drawing, but must build at one drawing at least.
    """

    constructor = owner is not None and function.__name__ == "__init__"
    tied = any((owner, checked) in TIED_PLACES for checked in values)
    built_once = False

    for drawing in _drawings(function, values, pools):
        with _naming(function.__qualname__, drawing):
            if constructor:
                assert owner is not None

                try:
                    built: object | None = _build(owner, function, values, drawing)
                except AnesthesiaSimulationError as refusal:
                    if tied or _narrowed_refuses(owner, values):
                        continue

                    pytest.fail(
                        f"{owner.__qualname__} refused what its type admits: {refusal}. A "
                        "record whose own check ties the drawn field to other fields is built "
                        "through TIED, one that ties two places of one type is named in "
                        "TIED_PLACES, and one that holds the field to a narrower range is "
                        "named in NARROWED"
                    )

                if _narrowed_refuses(owner, values):
                    pytest.fail(
                        f"{owner.__qualname__} built at a value that NARROWED says it refuses"
                    )

                built_once = True
                result: object = None
            else:
                built = RECEIVERS[owner]() if owner is not None else None
                call = function if built is None else getattr(built, function.__name__)

                try:
                    result = call(**_arguments(function, drawing))
                except AnesthesiaSimulationError:
                    continue

            if not (function in INFINITE_WHERE_NOTHING_FLOWS and result == math.inf):
                _require_finite(result, function)

            if built is not None:
                try:
                    _step(built)
                except AnesthesiaSimulationError:
                    continue

    if constructor and tied and not built_once:
        assert owner is not None

        if not _narrowed_refuses(owner, values):
            pytest.fail(f"{function.__qualname__} refused every drawing at {dict(values)}")


def _narrowed_refuses(owner: type, values: Mapping[type, object]) -> bool:
    """Return whether `NARROWED` says that `owner` refuses one of the drawn values."""

    for checked, value in values.items():
        guard = NARROWED.get((owner, checked))

        if guard is not None:
            try:
                guard(value)
            except AnesthesiaSimulationError:
                return True

    return False


def _check(checked: type, value: object) -> None:
    """Check that every function that takes `checked` computes with `value`, a value of it."""

    for owner, function in _behind(checked):
        _computes_with(owner, function, {checked: value}, {checked: _pool(checked)})


@pytest.mark.parametrize("checked", CHECKED_TYPES, ids=lambda checked: checked.__name__)
def test_each_checked_type_admits_only_what_its_functions_compute(checked: type) -> None:
    behind = _behind(checked)
    uncallable = [
        function.__qualname__
        for owner, function in behind
        if owner is not None and function.__name__ != "__init__" and owner not in RECEIVERS
    ]

    assert behind, f"{checked.__name__} has no function that takes it that this test can find"
    assert not uncallable, f"no way to build the class behind {uncallable}: add it to RECEIVERS"

    for value in _pool(checked):
        _check(checked, value)

    parts = _constructor_parts(checked)

    @settings(max_examples=50)
    @given(st.data())
    def drawn(data: st.DataObject) -> None:
        arguments = {
            name: data.draw(_drawn(annotation), label=name) for name, annotation in parts.items()
        }
        value = _built(checked, arguments)

        if value is not None:
            _check(checked, value)

    drawn()


def test_every_checked_type_is_swept_at_its_own_interval() -> None:
    """Each checked type has a row in the sweep, which builds it at its edges and one value past.

    The sweep's bounds are written out, so that a bound that moves fails
    there (`test_numerical_envelope_sweep.py`). Only the list of types is read
    from the code, so a type added later fails here until it has a row. A row
    covers a type when the row's name starts with the type's name. A type
    built only from other checked types, as a `BloodFlow` is built from a
    `CardiacOutput` and a `PerfusionFraction` and an `AgentCapacity` from a
    `CompartmentVolume` and a `PartitionCoefficient`, has no interval of its
    own, and is swept through theirs. Before `PL-LHCL` step (d), `MacPercent` had no
    row.
    """

    swept = {edge.name.split()[0] for edge in SWEPT + SWEPT_WHOLE}
    derived = {
        checked
        for checked in CHECKED_TYPES
        if all(part in CHECKED_TYPES for part in _constructor_parts(checked).values())
    }

    unswept = [
        checked.__name__
        for checked in CHECKED_TYPES
        if checked not in derived and checked.__name__ not in swept
    ]

    assert derived == {BloodFlow, AgentCapacity}
    assert unswept == [], f"add a row to EDGES in test_numerical_envelope_sweep.py for {unswept}"


@pytest.mark.parametrize(("columns", "levels"), [(1, 4), (2, 4), (5, 19), (4, 16), (6, 3)])
def test_the_covering_rows_hold_every_pair_of_values_at_every_pair_of_places(
    columns: int, levels: int
) -> None:
    """A place that takes a type again is drawn only as well as these rows cover its pairs.

    A snapshot takes six fractions from a pool of 19, and a patient's record
    five volumes from a pool of 16, so those sizes are among the cases.
    """

    rows = list(_covering_rows(columns, levels))
    pairs = itertools.combinations(range(columns), 2) if columns > 1 else [(0, 0)]

    for left, right in pairs:
        held = {(row[left] % levels, row[right] % levels) for row in rows}
        wanted = (
            {(index, index) for index in range(levels)}
            if columns == 1
            else set(product(range(levels), repeat=2))
        )

        assert held == wanted


def test_the_records_that_check_every_write_are_drawn() -> None:
    """A constructor that checks through its record's `__setattr__` is drawn like a `__post_init__`.

    While the draw looked only for a `__post_init__`, it lost the five
    constructors whose checks `PL-19Y0` moved into the write, and every edge
    test still passed. So only this test shows that `_checks_every_write` is
    doing its work (found by `PL-19Y0`'s mutation review). `SimulationState`
    has checked in its `__setattr__` since `PL-8W1W`.
    """

    drawn = {owner for owner, function in CALLABLES if function.__name__ == "__init__"}

    assert {
        AgentSimulationValidator,
        AlveolarCompartment,
        BreathingCircuit,
        SimulationState,
        TissueGroup,
        VenousBloodCompartment,
    } <= drawn
