"""Every bare `float` or `int` at a public boundary in `core/` is on one list, with its reason.

A checked type, such as `CardiacOutput`, proves that its range check ran. A
bare `float` proves nothing, so whether it was checked depends on who reads the
call chain. An earlier item (`PL-ZGYX`) swept `core/` once for bare numbers and
built no standing check. Four items found more after it closed (`PL-LHCL`).

These tests read the source of every module in `core/`. They collect each
public parameter, dataclass field and return value whose annotation names
`float` or `int`, alone or inside another type such as `tuple[float, ...]`. An
annotation also counts as bare when it names an alias such as
`Matrix = tuple[tuple[float, ...], ...]` or a `NewType` over `float`, because
neither checks anything. Each bare number the tests find must appear in
`BARE_NUMBERS` below with the reason it is bare. A name is public unless it
starts with one underscore. A method such as `__new__` is public, because it
is how a caller builds the type.

A new bare number fails the first test until it is given a checked type or
listed. The count `MOST_BARE_NUMBERS` must equal the length of the list, so
adding an entry also means raising that count, where a reviewer sees it. One
item (`PL-LHCL`) gave the listed numbers checked types, one quantity at a time,
and removed each entry and lowered the count as it did. A patient's age is the
one quantity still to get a type, when it becomes an input (`PL-8F9D`).
"""

from __future__ import annotations

import ast
from collections.abc import Iterable, Iterator
from pathlib import Path

import pytest

from anesthesia_sim import core

CORE = Path(core.__file__).resolve().parent

BARE_TYPES = frozenset({"float", "int"})

# The first fifteen reasons are permanent. A number has to be bare where it is
# checked, where a checked type hands back the plain number it stores, where a
# refusal shows it, and where an interface that the published tests call must
# stay as it was. A field of a record that checks the field whenever the record
# is built is already checked, and a schema version is a file's format number
# rather than a quantity. The next six are values derived from checked ones,
# for which a type of their own would add no check that is not already made
# where they are formed or read (`PL-LHCL` step (e), slices 4e and 5). The last
# three are a state that the linear algebra multiplies without knowing what its
# entries mean, a series that the record of stored states checked when it
# stored it, and the copy module's memo (`PL-LHCL` step (e), slice 5).
THE_CHECK = (
    "This is the check itself: a checked type's constructor, or a guard, takes the bare "
    "number and refuses it or passes it."
)
PLAIN_NUMBER = (
    "The plain number that a checked type's constructor stores, or that loading the type "
    "from a pickle or a copy passes back to that constructor."
)
SHOWN_IN_A_REFUSAL = (
    "A number that a refusal shows or carries. It may be the value refused, which no "
    "checked type would accept."
)
PRESERVED_INTERFACE = (
    "An interface that a published-data test under tests/reference/ calls with a plain "
    "number. A change to such a test's code waits on the project owner's read, and the "
    'v0.0.2 circuit tests must stay unchanged (docs/VERIFICATION.md, "Preserved circuit '
    'reference tests"), so the method builds the checked type itself.'
)
CHECKED_BY_ITS_RECORD = (
    "A field of a frozen record that checks it in __post_init__ every time the record is "
    "built, and again when the record is restored from a copy. Such a record is already "
    'the checked type for the field (.claude/rules/core-domain.md, "Where it stops").'
)
VERSION_NUMBER = (
    "A data file's schema version, a whole number that the loader compares with the "
    "versions it supports when it reads the file. The model computes nothing with it."
)
PERFUSION_SUM = (
    "The sum of the tissue groups' perfusion fractions, which a guard compares with one. "
    "Each term is a checked perfusion fraction above zero and at most one, so the sum is "
    "finite and positive, and the comparison with one, which refuses NaN, is its whole "
    "check."
)
CHECKED_WHERE_FORMED = (
    "The two edges of the MAC-awake band. The function that forms them refuses the band "
    "unless both lie above zero and below 1 MAC, with the lower edge below the upper, and "
    "it is the one statement of which bands can be drawn (PL-WRVX)."
)
WEIGHTED_SUM = (
    "The perfusion-weighted sum of the tissue groups' fractions. The weights sum to one "
    "only to within FLOW_FRACTION_TOLERANCE, so with every group full the sum can exceed "
    "one by about 1e-12, and a Fraction would refuse a state the model allows. A caller "
    "that passes it to a compartment builds the Fraction there."
)
ROUNDING_BOUND = (
    "A bound on rounding, as a share of the state's scale, computed from a checked count "
    "of squarings and of steps. The counts' ranges keep it finite and positive. The "
    "squaring allowance builds its own checked type from the same arithmetic, and no "
    "model equation reads the bound."
)
COMPARISON_KEY = (
    "A tuple of the settings' values that the propagator cache compares for equality, "
    "to tell whether its propagator is still current. Each entry is read from a "
    "compartment that holds it as a checked type, and nothing computes with the key."
)
MATRIX_ENTRY = (
    "A rate from which entries of the system matrix are formed, in liters per second or "
    "per second. It is computed from checked flows, volumes and coefficients, and a "
    "derived value is checked where it becomes a guarded parameter "
    "(.claude/rules/core-domain.md). Each rate is written, scaled by a checked positive "
    "factor, to at least one entry off the diagonal, and SystemMatrix refuses a matrix "
    "with an entry that is not finite or an entry off the diagonal below zero."
)
ARITHMETIC = (
    "The state that propagate multiplies by a checked Propagator, and the product it "
    "returns. core/matrix_exponential.py holds the linear algebra and no physiology, so "
    "it cannot tell an amount from a fraction. propagate checks the state's length and "
    "that each entry is finite. Each caller builds a StateVector from the product, or "
    "builds a checked type from each entry of it that it keeps."
)
STORED_SERIES = (
    "Each compartment's fractions at a run of seconds, read for the chart from the "
    "record's own arrays. Only the record's methods fill those arrays, and each value "
    "was checked, as part of a StateVector, when the record stored it or loaded it from "
    "a pickle."
)
CONVERTED_SERIES = (
    "One drawn trace in percent, converted from a FractionSeries by multiplying each value by "
    "100. Every value of that series is inside 0 through 1, multiplication rounds monotonically, "
    "and 1 gives exactly 100, so the argument's type proves for the whole trace what a Percent "
    "would check for each value. A checked tuple of percents would add a check that cannot "
    "refuse anything, paid for each of the 12 traces a frame converts, at about 31 us a trace "
    "(PL-1GMV)."
)
COPY_PROTOCOL = (
    "The memo that copy.deepcopy passes to __deepcopy__, a dictionary keyed by each "
    "copied object's identity. It belongs to Python's copy protocol and is not a quantity."
)

# The last reason names a quantity that is still to get a checked type. Its
# entry leaves the list when it gets one. The reason says that something checks
# the number only because that check refused a value outside its range when it
# was run on 2026-11-11.
PATIENT_AGE = (
    "A patient's age in whole years. PatientMac checks that it is an int above zero. It is "
    "to get a checked type when patient age becomes an input (PL-8F9D)."
)

LISTED: dict[str, dict[str, tuple[str, ...]]] = {
    THE_CHECK: {
        "agent_amount": ("AgentAmount.__new__(amount_l)", "AgentChange.__new__(change_l)"),
        "agent_simulation_validation": ("ShareOfAgentHandled.__new__(share)",),
        "blood_flow": ("PerfusionFraction.__new__(perfusion_fraction)",),
        "checked_number": ("negative_zero_as_zero(value)",),
        "governing_equations": ("StateVector.__new__(values)",),
        "concentration": (
            "Fraction.__new__(fraction)",
            "FractionSeries.__new__(values)",
            "MacPercent.__new__(percent)",
            "Percent.__new__(percent)",
        ),
        "exponential_approach": (
            "TimeConstant.__new__(time_constant_s)",
            "TimeConstantsElapsed.__new__(time_constants_elapsed)",
        ),
        "liquid_agent": (
            "LiquidVolume.__new__(liquid_ml)",
            "VapourPerLiquid.__new__(vapour_per_liquid)",
            "vapour_volume_per_liquid_volume(molar_mass_g_mol)",
        ),
        "matrix_exponential": (
            "Propagator.__new__(rows)",
            "SquaringCount.__new__(squarings)",
            "SystemMatrix.__new__(rows)",
        ),
        "numerical_envelope": (
            "CompartmentVolume.__new__(volume_l)",
            "PartitionCoefficient.__new__(coefficient)",
        ),
        "rounding": ("SquaringAllowance.__new__(allowance)",),
        "supported_ranges": (
            "AlveolarVentilation.__new__(alveolar_ventilation_l_min)",
            "CardiacOutput.__new__(cardiac_output_l_min)",
            "CaseInstant.__new__(instant_s)",
            "FreshGasFlow.__new__(fresh_gas_flow_l_min)",
            "StepCount.__new__(step_count)",
            "TimeStep.__new__(step_s)",
            "require_supported_alveolar_ventilation(alveolar_ventilation_l_min)",
            "require_supported_cardiac_output(cardiac_output_l_min)",
            "require_supported_case_instant(instant_s)",
            "require_supported_fresh_gas_flow(fresh_gas_flow_l_min)",
        ),
        "parameters": (
            "mac_awake_band_fractions(fraction_of_mac)",
            "mac_awake_band_fractions(standard_deviation_fraction_of_mac)",
        ),
        "validation": (
            "require_finite(value)",
            "require_nonnegative_finite(value)",
            "require_positive_finite(value)",
            "require_positive_or_infinite(value)",
        ),
    },
    PLAIN_NUMBER: {
        "blood_flow": ("BloodFlow.__reduce__ -> return",),
        "checked_number": (
            "CheckedQuantity.__reduce__ -> return",
            "negative_zero_as_zero -> return",
        ),
    },
    SHOWN_IN_A_REFUSAL: {
        "exceptions": (
            "SettingOutsideRange.__init__(highest)",
            "SettingOutsideRange.__init__(lowest)",
            "SettingOutsideRange.__init__(requested)",
        ),
        "supported_ranges": ("describe_count(count)",),
    },
    PRESERVED_INTERFACE: {
        "agent_simulation_validation": (
            "AgentSimulationValidator.record_external_agent_transfer(delivered_agent_l)",
            "AgentSimulationValidator.record_external_agent_transfer(exhausted_agent_l)",
        ),
        "circuit": (
            "BreathingCircuit.advance(simulation_step_s)",
            "BreathingCircuit.set_agent_amount(agent_amount_l)",
        ),
        "liquid_agent": ("liquid_volume_ml(vapour_volume_l)",),
        "prediction": ("predicted_states_at(opening)",),
    },
    CHECKED_BY_ITS_RECORD: {
        "circuit": (
            "DeliverableFreshGasFlowRange.maximum_l_min",
            "DeliverableFreshGasFlowRange.minimum_l_min",
        ),
        "liquid_agent": (
            "LiquidDensity.g_ml",
            "LiquidDensity.measured_at_celsius",
            "LiquidDensity.standard_deviation_g_ml",
        ),
        "parameters": (
            "AgentParameters.molar_mass_g_mol",
            "MacAwakeReference.fraction_of_mac",
            "MacAwakeReference.standard_deviation_fraction_of_mac",
            "ReferenceAdultParameters.weight_kg",
        ),
    },
    VERSION_NUMBER: {
        "parameters": (
            "AgentParameters.schema_version",
            "BreathingCircuitParameters.schema_version",
            "ReferenceAdultParameters.schema_version",
            "SupportedSchemaVersions.current",
            "SupportedSchemaVersions.minimum",
        )
    },
    PERFUSION_SUM: {
        "parameters": (
            "ReferenceAdultParameters.total_perfusion_fraction -> return",
            "require_perfusion_fractions_sum_to_one(total_perfusion_fraction)",
        ),
        "patient": ("PatientCompartments.total_perfusion_fraction -> return",),
    },
    CHECKED_WHERE_FORMED: {"parameters": ("mac_awake_band_fractions -> return",)},
    WEIGHTED_SUM: {
        "patient": ("PatientCompartments.tissue_return_partial_pressure_fraction -> return",)
    },
    ROUNDING_BOUND: {"rounding": ("propagator_rounding -> return", "run_rounding -> return")},
    COMPARISON_KEY: {"uptake_system": ("AgentUptakeSystem.settings_key -> return",)},
    MATRIX_ENTRY: {
        "governing_equations": (
            "TissueGroupEquationSettings.blood_flow_l_s -> return",
            "TissueGroupEquationSettings.washin_rate_s -> return",
            "UptakeEquationSettings.alveolar_ventilation_l_s -> return",
            "UptakeEquationSettings.cardiac_output_l_s -> return",
            "UptakeEquationSettings.fresh_gas_flow_l_s -> return",
        )
    },
    ARITHMETIC: {"matrix_exponential": ("propagate -> return", "propagate(state)")},
    STORED_SERIES: {"stored_states": ("StoredStates.fraction_series -> return",)},
    CONVERTED_SERIES: {"concentration": ("percents_from_fraction_series -> return",)},
    COPY_PROTOCOL: {"stored_states": ("StoredStates.__deepcopy__(memo)",)},
    PATIENT_AGE: {"mac": ("PatientMac.age_years",)},
}

# Each key is `module.name`, and its value is the reason it is bare.
BARE_NUMBERS: dict[str, str] = {
    f"{module}.{name}": reason
    for reason, modules in LISTED.items()
    for module, names in modules.items()
    for name in names
}

# This count equals the length of `BARE_NUMBERS`. It was 173 on 2026-11-11, when the
# list was written. Giving a quantity a checked type lowers it. A change that raises
# it shows a reviewer that the change adds a bare number. The blood flow and the
# perfusion fraction took it to 165 (`PL-GKG4`). `core/rounding.py` added seven:
# the squarings and the result of its two bounds on a propagator, and the instant,
# the interval and the result of its bound on the clock (`PL-GJ1W`). The record
# of a run's stored states added ten state vectors, which it passes, stores and
# returns (`PL-MH9J`), and the series of fractions that the chart reads
# (`PL-BLZJ`). Removing the states that a run definition computed by formula
# took out twelve, and the prediction that a preview draws added two for the
# state it starts from and the states it returns (`PL-Z6C8`). The prediction at
# chosen seconds that a preview draws past its first hour added two more.
# A refusal of a setting outside its range added three, for the value refused
# and the two ends of the limit it broke, which the banner shows (`PL-8QFW`).
# The agent balance's limit widened by the squarings added eleven: the count of
# squarings a propagator takes, the allowance it adds, the allowance each record
# carries and the limit the check reports (`PL-TLKY`). The largest allowance
# that a number of steps can carry added one more (`PL-TLKY`). The time step
# that a closed form, a compartment and the propagator take, and the instant at
# which a run definition is asked for its stretch, took out eight. The circuit's
# v0.0.2 step stays bare for good (`PL-LHCL` step (e)). The stored default flows,
# built as their checked types when a data file is read, took out three
# (`PL-LHCL` step (e)). The count of squarings and the squaring allowance became
# checked types, which took out ten and added their two constructors (`PL-LHCL`
# step (e)). The agent amounts that the compartments hold, their state records,
# the totals over them, the changes their own closed forms return and the two
# transfers a step reports became checked types. That took out eighteen and
# added the two constructors and the finiteness guard that a change is built on
# (`PL-LHCL` step (e)). The accounting's totals, its compensation terms, the
# records that hold them, the fresh gas exchange and the anchor a period opens
# at took out twenty-four (`PL-LHCL` step (e)). A compartment's capacity, built
# only from its volume and coefficient, and its partial-pressure fraction, built
# as a `Fraction`, took out fifteen with the guards that compare them (`PL-LHCL`
# step (e)). A compartment's time constant and the closed form's arguments and
# results, built as checked types, took out eleven and added the two
# constructors and the guard that admits an infinite time constant (`PL-LHCL`
# step (e)). The liquid volume, the vapor-to-liquid ratio, the accounting's
# relative error and limit, and the circuit's accepted range of flows, built as
# checked types, took out eight and added three constructors (`PL-LHCL` step
# (e)). The state vectors, the system matrix and the propagator, built as
# checked types, took out twenty-one and added their three constructors
# (`PL-LHCL` step (e)). The drawn series, built as a checked tuple, added its
# constructor and the conversion that reads it (`PL-1GMV`).
MOST_BARE_NUMBERS = 83


def _names_a_bare_number(
    annotation: ast.expr | None, bare_names: frozenset[str] = BARE_TYPES
) -> bool:
    """Return whether an annotation names `float`, `int` or an alias of one anywhere in it.

    The names to look for (`bare_names`) are `float` and `int` unless the
    caller passes more. The walk passes those two and each alias found by
    searching the modules (`_bare_type_names`). A quoted annotation is parsed
    and read the same way. One that does not parse is treated as bare, so that
    a person looks at it instead of the test passing it.
    """

    if annotation is None:
        return False

    for node in ast.walk(annotation):
        if isinstance(node, ast.Name) and node.id in bare_names:
            return True

        if isinstance(node, ast.Attribute) and node.attr in bare_names:
            return True

        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            try:
                quoted = ast.parse(node.value, mode="eval").body
            except SyntaxError:
                return True

            if _names_a_bare_number(quoted, bare_names):
                return True

    return False


def _is_a_type_expression(value: ast.expr) -> bool:
    """Return whether a module-level value is written as a type.

    A type is a name, a subscript, a union or a `NewType`. A call such as
    `float("inf")` builds a number, so it is not a type.
    """

    if isinstance(value, (ast.Name, ast.Attribute, ast.Subscript)):
        return True

    if isinstance(value, ast.BinOp) and isinstance(value.op, ast.BitOr):
        return True

    if isinstance(value, ast.Call):
        called = value.func
        name = called.attr if isinstance(called, ast.Attribute) else getattr(called, "id", "")
        return name == "NewType"

    return False


def _aliases_in(source: str, bare_names: frozenset[str]) -> set[str]:
    """Return each module-level name that one module assigns to a type naming a bare number.

    Two examples are `Matrix = tuple[tuple[float, ...], ...]` and
    `MacMultiple = NewType("MacMultiple", float)`. Neither checks anything, so
    a parameter annotated with one is as bare as a `float`. A class is not an
    alias, because a checked type is a class whose constructor runs the check.
    """

    aliases: set[str] = set()

    for statement in _statements(ast.parse(source).body):
        if isinstance(statement, ast.TypeAlias):
            name, value = statement.name.id, statement.value
        elif (
            isinstance(statement, ast.Assign)
            and len(statement.targets) == 1
            and isinstance(statement.targets[0], ast.Name)
        ):
            name, value = statement.targets[0].id, statement.value
        elif (
            isinstance(statement, ast.AnnAssign)
            and isinstance(statement.target, ast.Name)
            and statement.value is not None
        ):
            name, value = statement.target.id, statement.value
        else:
            continue

        if _is_a_type_expression(value) and _names_a_bare_number(value, bare_names):
            aliases.add(name)

    return aliases


def _bare_type_names(sources: Iterable[str]) -> frozenset[str]:
    """Return `float`, `int` and every alias of them that the given modules define.

    An alias may be written in terms of another alias, so the search repeats
    until it finds no new name. A name found in one module counts in all of
    them, because one module imports another's alias.
    """

    sources = tuple(sources)
    names = BARE_TYPES

    while True:
        wider = names.union(*(_aliases_in(source, names) for source in sources))

        if wider == names:
            return names

        names = wider


def _is_public(name: str) -> bool:
    """Return whether a name has no leading underscore, or is a method such as `__new__`."""

    return not name.startswith("_") or (name.startswith("__") and name.endswith("__"))


def _statements(body: list[ast.stmt]) -> Iterator[ast.stmt]:
    """Yield the statements of a module or class body, including those inside an `if` block.

    Each mutable record defines its `__setattr__` under `if not TYPE_CHECKING:`,
    so a walk that skipped `if` blocks would miss it.
    """

    for statement in body:
        if isinstance(statement, ast.If):
            yield from _statements(statement.body)
            yield from _statements(statement.orelse)
        else:
            yield statement


def _in_function(
    owner: str, function: ast.FunctionDef | ast.AsyncFunctionDef, bare_names: frozenset[str]
) -> Iterator[str]:
    """Yield a key for each bare parameter of a function, and one for a bare return value."""

    arguments = function.args
    parameters = [*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs]

    if arguments.vararg is not None:
        parameters.append(arguments.vararg)

    if arguments.kwarg is not None:
        parameters.append(arguments.kwarg)

    for parameter in parameters:
        if _names_a_bare_number(parameter.annotation, bare_names):
            yield f"{owner}{function.name}({parameter.arg})"

    if _names_a_bare_number(function.returns, bare_names):
        yield f"{owner}{function.name} -> return"


def bare_numbers_in(module: str, source: str, bare_names: frozenset[str] | None = None) -> set[str]:
    """Return a key for each bare number at a public boundary in one module's source.

    The keys take three forms: `module.Class.method(parameter)` for a
    parameter, `module.Class.field` for a field, and
    `module.function -> return` for a return value. The aliases that other
    modules define are passed in as `bare_names`. Without `bare_names`, the
    walk uses the aliases that this source defines.
    """

    if bare_names is None:
        bare_names = _bare_type_names([source])

    found: set[str] = set()

    for statement in _statements(ast.parse(source).body):
        if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if _is_public(statement.name):
                found.update(_in_function(f"{module}.", statement, bare_names))
        elif isinstance(statement, ast.ClassDef) and _is_public(statement.name):
            owner = f"{module}.{statement.name}."

            for member in _statements(statement.body):
                if isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if _is_public(member.name):
                        found.update(_in_function(owner, member, bare_names))
                elif (
                    isinstance(member, ast.AnnAssign)
                    and isinstance(member.target, ast.Name)
                    and _is_public(member.target.id)
                    and _names_a_bare_number(member.annotation, bare_names)
                ):
                    found.add(f"{owner}{member.target.id}")

    return found


def _bare_numbers_in_core() -> set[str]:
    sources = {path.stem: path.read_text(encoding="utf-8") for path in sorted(CORE.glob("*.py"))}
    bare_names = _bare_type_names(sources.values())
    found: set[str] = set()

    for module, source in sources.items():
        found |= bare_numbers_in(module, source, bare_names)

    return found


def test_every_bare_number_in_core_is_listed_with_its_reason() -> None:
    unlisted = sorted(_bare_numbers_in_core() - BARE_NUMBERS.keys())

    assert not unlisted, (
        "these public parameters, fields or returns in core/ are a bare float or int. Give each "
        "a checked type (.claude/rules/core-domain.md), or add it to LISTED in "
        f"tests/unit/test_bare_numbers.py with the reason it is bare: {unlisted}"
    )


def test_the_list_names_no_number_that_is_gone_or_typed() -> None:
    stale = sorted(BARE_NUMBERS.keys() - _bare_numbers_in_core())

    assert not stale, (
        "these entries of BARE_NUMBERS name nothing that is still a bare float or int in core/. "
        f"Remove them, and lower MOST_BARE_NUMBERS to the new length: {stale}"
    )


def test_the_count_is_the_length_of_the_list() -> None:
    assert len(BARE_NUMBERS) == MOST_BARE_NUMBERS, (
        f"BARE_NUMBERS has {len(BARE_NUMBERS)} entries and MOST_BARE_NUMBERS is "
        f"{MOST_BARE_NUMBERS}. After removing entries, lower MOST_BARE_NUMBERS to the new "
        "length. After adding an entry, raise it, so that a reviewer sees that the change "
        "adds a bare number."
    )


def test_every_entry_gives_a_reason() -> None:
    without = sorted(key for key, reason in BARE_NUMBERS.items() if not reason.strip())

    assert not without, f"these entries of BARE_NUMBERS give no reason: {without}"


# The signatures below are the bare numbers that past items reported, as the
# code stood when each was filed. Each is replayed through the walk, which must
# name it. One item (`PL-GKG4`) reported a blood flow checked by hand at three
# places. Another (`PL-8W1Q`) reported that a record loaded from a pickle or a
# copy skips its constructor's checks. `tests/unit/test_record_restores.py`
# will cover that load. The record it named (`Keyframe`) is here, and its
# `state` field is the bare number. A third (`PL-HSFV`) reported the settings
# record's flows, held as `float` until they were given a checked type
# (`PL-0YYV`).
PAST_ESCAPES = """
from dataclasses import dataclass


class TissueGroup:
    def blood_flow_l_min_at(self, cardiac_output_l_min: CardiacOutput) -> float: ...

    def time_constant_s(
        self, blood_flow_l_min: float, blood_gas_partition_coefficient: PartitionCoefficient
    ) -> float: ...


class VenousBloodCompartment:
    def time_constant_s(self, blood_flow_l_min: "float") -> float: ...


@dataclass(frozen=True, slots=True)
class TissueGroupEquationSettings:
    name: str
    volume_l: CompartmentVolume
    blood_flow_l_min: float
    tissue_blood_partition_coefficient: PartitionCoefficient


@dataclass(frozen=True, slots=True)
class Keyframe:
    instant_s: CaseInstant
    state: tuple[float, ...]


@dataclass(frozen=True, slots=True)
class UptakeEquationSettings:
    fresh_gas_flow_l_min: float
    cardiac_output_l_min: float | None


def _private_helper(value: float) -> float: ...


def require_cardiac_output(cardiac_output_l_min: object) -> None: ...
"""


def test_the_walk_names_each_bare_number_that_a_past_item_reported() -> None:
    assert bare_numbers_in("past", PAST_ESCAPES) == {
        "past.TissueGroup.blood_flow_l_min_at -> return",
        "past.TissueGroup.time_constant_s(blood_flow_l_min)",
        "past.TissueGroup.time_constant_s -> return",
        "past.VenousBloodCompartment.time_constant_s(blood_flow_l_min)",
        "past.VenousBloodCompartment.time_constant_s -> return",
        "past.TissueGroupEquationSettings.blood_flow_l_min",
        "past.Keyframe.state",
        "past.UptakeEquationSettings.fresh_gas_flow_l_min",
        "past.UptakeEquationSettings.cardiac_output_l_min",
    }


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("def advance(step_s: SimulationStep) -> Fraction: ...", set()),
        ("def advance(*amounts_l: float) -> None: ...", {"m.advance(amounts_l)"}),
        ("def advance(*, step_s: int = 1) -> None: ...", {"m.advance(step_s)"}),
        ("def advance(**flows: dict[str, float]) -> None: ...", {"m.advance(flows)"}),
        ("def read() -> Sequence[int] | None: ...", {"m.read -> return"}),
        ("class _Hidden:\n    amount_l: float", set()),
        ("class Shown:\n    _amount_l: float", set()),
        (
            "class Shown:\n    if not TYPE_CHECKING:\n        def __new__(cls, value: float): ...",
            {"m.Shown.__new__(value)"},
        ),
        (
            "Matrix = tuple[tuple[float, ...], ...]\ndef multiply(left: Matrix) -> None: ...",
            {"m.multiply(left)"},
        ),
        (
            'Amount = NewType("Amount", float)\nclass Shown:\n    amount_l: Amount',
            {"m.Shown.amount_l"},
        ),
        (
            "Litres = float\nAmounts = tuple[Litres, ...]\ndef total(held: Amounts) -> None: ...",
            {"m.total(held)"},
        ),
        ("type Litres = float\ndef read() -> Litres: ...", {"m.read -> return"}),
        ("Count: TypeAlias = int\ndef read() -> Count | None: ...", {"m.read -> return"}),
        ("class Litres(float): ...\ndef read() -> Litres: ...", set()),
        ('Dose = NewType("Dose", Fraction)\ndef read() -> Dose: ...', set()),
        ('CEILING = float("inf")\ndef read() -> CEILING: ...', set()),
    ],
)
def test_the_walk_reads_each_form_of_parameter_and_skips_private_names(
    source: str, expected: set[str]
) -> None:
    assert bare_numbers_in("m", source) == expected


def test_the_walk_follows_an_alias_that_another_module_defines() -> None:
    bare_names = _bare_type_names(["Litres = float", "from units import Litres"])

    assert bare_numbers_in("m", "def read() -> Litres: ...", bare_names) == {"m.read -> return"}
    assert bare_numbers_in("m", "def read() -> units.Litres: ...", bare_names) == {
        "m.read -> return"
    }
    assert bare_numbers_in("m", "def read() -> Litres: ...") == set()
