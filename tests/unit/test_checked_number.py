"""Test, in one place, the shared rule for what a checked type may be built from.

`core/checked_number.py` sets the rule for every checked type: `Fraction`,
`Percent`, `MacPercent`, the three flows, `CaseInstant`, `StepCount`,
`TimeStep`, `CompartmentVolume`, `PartitionCoefficient`, `PerfusionFraction`,
`BloodFlow`, `SquaringCount`, `SquaringAllowance`, `AgentAmount`,
`AgentChange`, `AgentCapacity`, `TimeConstant`, `TimeConstantsElapsed`,
`VapourPerLiquid`, `LiquidVolume` and `ShareOfAgentHandled`. The rule says what
a checked type may be built from, that none is built from another, and how a
zero is stored.
`BloodFlow` is built from a cardiac output and a perfusion fraction, and
`AgentCapacity` from a volume and a partition coefficient, where every other
type is built from one number. So `tests/unit/test_blood_flow.py` and
`tests/unit/test_agent_capacity.py` check what those two are built from.
Each type's own tests check that the type follows the rule. These tests check
the rule itself, so that a change to it fails here before any type's tests fail
(`PL-LLMN`, `PL-979Z`).
"""

import importlib
import itertools
import pickle
import pkgutil
import re
import struct
import sys
from decimal import Decimal
from fractions import Fraction as RationalFraction
from math import inf, nan
from typing import Any

import numpy
import pytest

import anesthesia_sim.core
from anesthesia_sim.core.agent_amount import AgentAmount, AgentChange
from anesthesia_sim.core.agent_capacity import GAS_PHASE_COEFFICIENT, AgentCapacity
from anesthesia_sim.core.agent_simulation_validation import ShareOfAgentHandled
from anesthesia_sim.core.blood_flow import BloodFlow, PerfusionFraction
from anesthesia_sim.core.checked_number import (
    CheckedQuantity,
    negative_zero_as_zero,
    require_a_number,
    require_not_another_quantity,
    shown,
)
from anesthesia_sim.core.concentration import Fraction, MacPercent, Percent
from anesthesia_sim.core.exceptions import AnesthesiaSimulationError
from anesthesia_sim.core.exponential_approach import TimeConstant, TimeConstantsElapsed
from anesthesia_sim.core.liquid_agent import LiquidVolume, VapourPerLiquid
from anesthesia_sim.core.matrix_exponential import SquaringCount
from anesthesia_sim.core.numerical_envelope import CompartmentVolume, PartitionCoefficient
from anesthesia_sim.core.rounding import SquaringAllowance
from anesthesia_sim.core.supported_ranges import (
    AlveolarVentilation,
    CardiacOutput,
    CaseInstant,
    FreshGasFlow,
    StepCount,
    TimeStep,
)


class _AFloat(float):
    """A `float` subclass with no check of its own, standing in for the checked types.

    The checked types are `float` subclasses too, and each type's own tests
    check that it passes. Building one here would make a slip in this module
    show up as that type's refusal at collection, and no test of the rule
    would run.
    """


INSIDE_EVERY_RANGE: dict[type[Any], float] = {
    FreshGasFlow: 0.05,
    AlveolarVentilation: 0.05,
    CardiacOutput: 0.05,
    CaseInstant: 1,
    Fraction: 0.05,
    Percent: 0.05,
    MacPercent: 0.05,
    StepCount: 1,
    CompartmentVolume: 0.05,
    PartitionCoefficient: 0.05,
    PerfusionFraction: 0.05,
    TimeStep: 0.05,
    SquaringCount: 1,
    SquaringAllowance: 0.0005,
    AgentAmount: 0.05,
    AgentChange: 0.05,
    TimeConstant: 0.05,
    TimeConstantsElapsed: 0.05,
    VapourPerLiquid: 0.05,
    LiquidVolume: 0.05,
    ShareOfAgentHandled: 0.05,
}
"""For each checked type, a number that every other type's range accepts, with two exceptions.

0.05 is a flow of 0.05 L/min, a fraction of 0.05, a dial at 0.05%, a volume of
0.05 L, a partition coefficient of 0.05, a perfusion fraction of 0.05, a step
of 0.05 s, an amount of agent, or a change in one, of 0.05 L, a time constant
of 0.05 s, a step of 0.05 time constants, 0.05 mL of vapor per mL of liquid,
0.05 mL of liquid and a share of 0.05 of the agent handled. A count of one
step and an instant of 1 s are each other's number, and that number is also a
flow of 1 L/min, a fraction of 1.0, a dial at 1%, a volume of 1 L, a
coefficient of 1, a perfusion fraction of 1, a step of 1 s, a time constant of
1 s, a step of one time constant, a ratio of 1, 1 mL of liquid and a share of
1. So when one of
these values, built as one type, is refused by another type, the refusal comes
from the type and not from the number. The one exception is a count or an instant
built from 0.05. Each of those two types is built from an `int` alone, so it
would refuse a bare 0.05 too, as a `float`. That refusal is also a
`TypeError`, in other words. The message that the pair test asserts is what
proves that the type the value was built as was checked first. A count of one
squaring is 1 as well. The second exception is a squaring allowance, which is
at most about 8.0e-4. No number lies inside its range and also inside the
ranges of a volume, a coefficient and a step, which start at 1e-3 or above.
So a volume, a coefficient or a step would refuse its 0.0005 by range as well,
and again the pair test's message shows that the type was checked first. The
values are built inside each test rather than here, for the reason that
`_AFloat` gives.
"""

NAMED_AS: dict[type[Any], str] = {
    FreshGasFlow: "fresh_gas_flow_l_min",
    AlveolarVentilation: "alveolar_ventilation_l_min",
    CardiacOutput: "cardiac_output_l_min",
    CaseInstant: "instant_s",
    Fraction: "fraction",
    Percent: "percent",
    MacPercent: "mac_percent",
    StepCount: "step_count",
    CompartmentVolume: "volume_l",
    PartitionCoefficient: "partition_coefficient",
    PerfusionFraction: "perfusion_fraction",
    TimeStep: "step_s",
    SquaringCount: "squarings",
    SquaringAllowance: "squaring_allowance",
    AgentAmount: "agent_amount_l",
    AgentChange: "agent_change_l",
    TimeConstant: "time_constant_s",
    TimeConstantsElapsed: "time_constants_elapsed",
    VapourPerLiquid: "vapour_per_liquid",
    LiquidVolume: "liquid_ml",
    ShareOfAgentHandled: "share_of_agent_handled",
}
"""The name that each constructor gives its value in a refusal.

The name is the constructor's parameter, with two exceptions. A concentration,
a volume, a partition coefficient, a perfusion fraction, a step, an amount of
agent or a change in one, a time constant, a count of time constants, a
vapor-to-liquid ratio, a liquid volume and a share of the agent handled use
their default `name`. A squaring allowance is
named for the field that holds it."""

BUILT_FROM_TWO_QUANTITIES: tuple[type[Any], ...] = (BloodFlow, AgentCapacity)
"""The checked types that are built from other checked quantities, not from one number.

A `BloodFlow` is a perfusion fraction of a cardiac output, and an
`AgentCapacity` is a volume times a partition coefficient.
Neither has a number of its own to build it from, so neither is a key of
`INSIDE_EVERY_RANGE`. The tests here still hand each one to every other type,
which must refuse it. `tests/unit/test_blood_flow.py` and
`tests/unit/test_agent_capacity.py` check what each is built from. It is a tuple
rather than a set, so each worker process collects the tests built from it in the
same order."""


def _built(checked: type[Any]) -> Any:
    """Return a value of `checked` whose number is the one in `INSIDE_EVERY_RANGE`.

    A `BloodFlow` is built as the whole of a cardiac output of 0.05 L/min,
    which is 0.05 L/min. An `AgentCapacity` is built as the capacity of a gas
    phase of 0.05 L, which is 0.05 L.
    """

    if checked is BloodFlow:
        return BloodFlow(CardiacOutput(INSIDE_EVERY_RANGE[CardiacOutput]), PerfusionFraction(1.0))

    if checked is AgentCapacity:
        return AgentCapacity(
            CompartmentVolume(INSIDE_EVERY_RANGE[CompartmentVolume]), GAS_PHASE_COEFFICIENT
        )

    return checked(INSIDE_EVERY_RANGE[checked])


ORDERED_PAIRS = [
    (built_as, building)
    for built_as, building in itertools.product(
        [*INSIDE_EVERY_RANGE, *BUILT_FROM_TWO_QUANTITIES], INSIDE_EVERY_RANGE
    )
    if built_as is not building and not issubclass(built_as, building)
]
"""Every ordered pair of two checked types, except a type built from its own subtype.

The type being built is one that is built from one number. The value handed
to it is built as any other checked type, a `BloodFlow` included.

`MacPercent` is a `Percent` that is above zero. So a `Percent` is rebuilt from a
`MacPercent` as from its own kind, because a MAC is a percent of one
atmosphere. The reverse is refused, because a `Percent` was not checked as a
MAC (`PL-F9TC`)."""

CONCENTRATION_FORM: dict[type[Any], str] = {
    Fraction: "Fraction",
    Percent: "Percent",
    MacPercent: "Percent",
}
"""The concentration form that a refusal names when it says to convert rather than rebuild.

A `MacPercent` is in the percent form. So the refusal of a `Fraction` handed to
a `MacPercent` says to convert from a fraction to a percent, in the words that
`Percent` uses."""


def _every_subclass(base: type) -> list[type]:
    found: list[type] = []

    for subclass in base.__subclasses__():
        found.append(subclass)
        found.extend(_every_subclass(subclass))

    return found


def test_a_refused_value_is_shown_as_itself_and_a_count_too_long_to_print_by_its_length() -> None:
    """Check what a refusal prints for the value that failed the check.

    A string keeps its quotes, so `'2.5'` cannot be mistaken for the number
    2.5. An `int` prints in digits up to the limit at which CPython prints
    digits at all. Past that limit, it prints as more than that many digits,
    with its sign. There `repr` raises `ValueError`, and a refusal built on
    `repr` escaped the simulator's own exceptions (`PL-5F76`, `PL-LLMN`).
    """

    assert shown(2.5) == "2.5"
    assert shown(-0.0) == "-0.0"
    assert shown(nan) == "nan"
    assert shown(7) == "7"
    assert shown(True) == "True"
    assert shown("2.5") == "'2.5'"
    assert shown(Decimal("2.5")) == "Decimal('2.5')"
    assert shown(numpy.float64(2.5)) == repr(numpy.float64(2.5))
    assert shown(10**400) == str(10**400)
    assert shown(10**5000) == f"<more than {sys.get_int_max_str_digits():,} digits>"
    assert shown(-(10**5000)) == f"-<more than {sys.get_int_max_str_digits():,} digits>"


@pytest.mark.parametrize(
    "value",
    [0, 1, -3, 10**5000, 0.0, -0.0, 2.5, nan, inf, numpy.float64(2.5), _AFloat(4.0)],
    ids=[
        "0",
        "1",
        "-3",
        "10**5000",
        "0.0",
        "-0.0",
        "2.5",
        "nan",
        "inf",
        "numpy.float64",
        "float-subclass",
    ],
)
def test_an_int_or_a_float_is_a_number_whatever_it_holds(value: object) -> None:
    """This check decides only the type, and each type checks its own range and finiteness.

    A `float` subclass is a `float`, so a NumPy double passes. So does a value
    already built as a checked type, as each type's own tests check. Whether
    that value is the type in hand is the question that
    `require_not_another_quantity` asks, before this one. An `int` of any
    length passes too. A count or a flow too long to print is refused by its
    own range, in its own words.
    """

    require_a_number("value", value)


@pytest.mark.parametrize(
    "value",
    [
        True,
        False,
        numpy.True_,
        numpy.int64(1),
        numpy.float32(1.0),
        Decimal("1"),
        Decimal("sNaN"),
        RationalFraction(1, 2),
        "1.0",
        None,
    ],
    ids=[
        "True",
        "False",
        "numpy.True_",
        "numpy.int64",
        "numpy.float32",
        "Decimal('1')",
        "Decimal('sNaN')",
        "fractions.Fraction",
        "str",
        "None",
    ],
)
def test_what_is_not_an_int_or_a_float_is_refused_naming_the_value_and_its_type(
    value: object,
) -> None:
    """The error is a `TypeError` outside the simulator's hierarchy, as the caller's code is wrong.

    A `bool` is an `int` to Python, and it is refused all the same. So is the
    NumPy `bool`, which is not a `bool`. The check accepts two types rather
    than refusing one. A NumPy scalar narrower than a double, a `Decimal` and
    a stdlib `Fraction` are refused rather than converted. So a value that
    was rounded, or held in another arithmetic, is never treated as the
    number it was. The message says `has type int64`, not `is a int64`,
    because the type's name is not a word, and a user would call a NumPy
    integer an int.
    """

    with pytest.raises(TypeError) as raised:
        require_a_number("cardiac_output_l_min", value)

    assert not isinstance(raised.value, AnesthesiaSimulationError)
    assert str(raised.value) == (
        f"cardiac_output_l_min of {value!r} has type {type(value).__name__}, not int or float: "
        "build it from an int or a float, which is then checked against its range "
        "(core/checked_number.py)"
    )


def test_a_value_built_as_another_quantity_is_refused_by_name_and_anything_else_passes() -> None:
    """The rule itself: the type in hand and an unbuilt value pass, another quantity does not.

    The rule decides the type and nothing about the number. So a bare
    `float`, an `int`, a `bool`, a string and a `float` subclass that nobody
    checked all pass to whatever reads the number next. A refusal names
    everything in full: the parameter, the value, the type the value was
    built as, and the type in hand. It prescribes no rebuild, because the
    rebuild is the error. A count is any whole nonnegative number, however
    long, so the value that the refusal prints goes through `shown`. Calling
    `repr` on a count longer than the digits CPython prints raised
    `ValueError` while the refusal was being written (`PL-5F76`).
    """

    for value in (CaseInstant(600), 600.0, 600, True, "600", None, _AFloat(600.0)):
        require_not_another_quantity("opening_s", value, CaseInstant)

    with pytest.raises(TypeError) as raised:
        require_not_another_quantity("opening_s", StepCount(600), CaseInstant)

    assert not isinstance(raised.value, AnesthesiaSimulationError)
    assert str(raised.value) == (
        "opening_s of 600 was built as StepCount, which is not CaseInstant: it is another "
        "quantity, so build CaseInstant from the value that opening_s should hold, not from "
        "this one (core/checked_number.py)"
    )

    with pytest.raises(TypeError) as too_long:
        CaseInstant(StepCount(10**5000))

    assert str(too_long.value).startswith(
        f"instant_s of <more than {sys.get_int_max_str_digits():,} digits> was built as StepCount"
    )


@pytest.mark.parametrize(
    ("built_as", "building"),
    ORDERED_PAIRS,
    ids=[f"{building.__name__}-from-{built_as.__name__}" for built_as, building in ORDERED_PAIRS],
)
def test_no_checked_type_is_built_from_another_checked_quantity(
    built_as: type[Any], building: type[Any]
) -> None:
    """Every ordered pair of checked types is refused, before any comparison reads the number.

    `mypy --strict` accepts each of these calls except those that build
    `StepCount` or `CaseInstant` from a float type. It accepts them because a
    checked `float` is a `float`, and an `int` is accepted where a `float` is
    annotated. So
    the constructor is the only check that a slip of this kind meets. Until
    `PL-979Z`, the constructor checked the number against its own range, and
    so it stored a count of 600 steps as an instant of 600 s. The number is
    inside the range of the type being built (`INSIDE_EVERY_RANGE` names the
    pairs where it is not). So what refuses it is the type. The refusal
    names the parameter, the value, the type the value was built as and the
    type asked for, and it prescribes no rebuild. `Fraction` and `Percent`
    keep their own refusal of each other, which says to convert, because that
    pair is a missed conversion rather than a swapped argument. The error is
    a `TypeError` outside the simulator's hierarchy, because the caller's
    code is what is wrong. A `SimulationConfigurationError` here would mean
    that the range checked the number first.
    """

    value = _built(built_as)

    with pytest.raises(TypeError) as raised:
        building(value)

    assert not isinstance(raised.value, AnesthesiaSimulationError)

    if Fraction in {built_as, building} and {built_as, building} <= set(CONCENTRATION_FORM):
        assert str(raised.value).startswith(
            f"{NAMED_AS[building]} of {value!r} is a {CONCENTRATION_FORM[built_as]}, not a "
            f"{CONCENTRATION_FORM[building]}: convert it with"
        )
    else:
        assert str(raised.value) == (
            f"{NAMED_AS[building]} of {value!r} was built as {built_as.__name__}, which is not "
            f"{building.__name__}: it is another quantity, so build {building.__name__} from "
            f"the value that {NAMED_AS[building]} should hold, not from this one "
            "(core/checked_number.py)"
        )


@pytest.mark.parametrize("checked", list(INSIDE_EVERY_RANGE), ids=lambda checked: checked.__name__)
def test_a_checked_type_is_rebuilt_from_its_own_kind(checked: type[Any]) -> None:
    """The type in hand passes, so an instant is rebuilt from an instant as before.

    The rebuilt value holds the same number that it was built from.
    """

    built = checked(INSIDE_EVERY_RANGE[checked])
    rebuilt = checked(built)

    assert type(rebuilt) is checked
    assert rebuilt == built


@pytest.mark.parametrize(
    "checked",
    [*INSIDE_EVERY_RANGE, *BUILT_FROM_TWO_QUANTITIES],
    ids=lambda checked: checked.__name__,
)
def test_the_number_comes_before_the_base_in_every_checked_type(checked: type[Any]) -> None:
    """`float` or `int` comes before `CheckedQuantity` in the bases, as `CheckedQuantity` says.

    `mypy` takes the nearest common base of two checked types as the type of
    a container holding both. With the base first, that type is
    `CheckedQuantity` rather than `float`, and `mypy` then refused a `float`
    variable in the interface (`app/dashboard_frame.py`). `mypy` catches that
    there today. This test enforces the order where it is decided, so that a
    refactor of that one variable cannot lose the guard.
    """

    mro = checked.__mro__
    number = int if issubclass(checked, int) else float

    assert mro.index(number) < mro.index(CheckedQuantity)


def test_every_checked_type_in_core_is_one_the_pairs_above_run() -> None:
    """A checked type added to `core/` joins the pairs above or fails here.

    The class hierarchy is the record of which types are checked. So this
    test reads the hierarchy, from every module under `core/`, rather than
    keeping a second list. A type that subclasses `CheckedQuantity` but has
    no number here is one that no pair above refuses, so the test that would
    have caught it never ran. Only the package's own classes count, so a
    subclass that a test defines is not treated as a checked type that the
    simulator ships.
    """

    for module in pkgutil.walk_packages(
        anesthesia_sim.core.__path__, f"{anesthesia_sim.core.__name__}."
    ):
        importlib.import_module(module.name)

    shipped = {
        subclass
        for subclass in _every_subclass(CheckedQuantity)
        if subclass.__module__.startswith("anesthesia_sim.")
    }

    assert shipped == set(INSIDE_EVERY_RANGE) | set(BUILT_FROM_TWO_QUANTITIES)


def test_negative_zero_is_held_as_zero_and_every_other_number_as_itself() -> None:
    """Only the sign of a zero changes, as only a zero can carry a sign that a comparison misses."""

    assert negative_zero_as_zero(-0.0).hex() == (0.0).hex()
    assert negative_zero_as_zero(0.0).hex() == (0.0).hex()
    assert negative_zero_as_zero(0).hex() == (0.0).hex()

    for number in (5e-324, -5e-324, 0.1, 10.0, 1, nan, inf, -inf):
        assert negative_zero_as_zero(number) is number


OUTSIDE_ITS_RANGE: dict[type[Any], float] = {
    FreshGasFlow: 1000.0,
    AlveolarVentilation: 1000.0,
    CardiacOutput: 1000.0,
    CaseInstant: -1,
    Fraction: 1.5,
    Percent: 150.0,
    MacPercent: 150.0,
    StepCount: -5,
    CompartmentVolume: 1e-5,
    PartitionCoefficient: 1e5,
    PerfusionFraction: 1.5,
    TimeStep: 1e5,
    SquaringCount: 33,
    SquaringAllowance: 1.0,
    AgentAmount: -1.0,
    AgentChange: inf,
    TimeConstant: 0.0,
    TimeConstantsElapsed: -1.0,
    VapourPerLiquid: 0.0,
    LiquidVolume: -1.0,
    ShareOfAgentHandled: inf,
}
"""For each checked type, a number that its own range refuses, written into a pickle by hand."""


def _tampered(pickled: bytes, held: float, written: float, protocol: int) -> bytes:
    """Return `pickled` with the number it holds overwritten, as a hand edit would leave it.

    Protocol 0 writes a number as text, after `F` for a `float` and `I` for an
    `int`. Later protocols write a `float` as eight big-endian bytes after `G`,
    and a small nonnegative `int` as one byte after `K`. This function replaces
    that `K` and its byte with `J` and a signed four-byte `int`.
    """

    if protocol == 0:
        opcode = b"I" if isinstance(held, int) else b"F"
        old, new = opcode + repr(held).encode() + b"\n", opcode + repr(written).encode() + b"\n"
    elif isinstance(held, int):
        old, new = b"K" + bytes([held]), b"J" + struct.pack("<i", int(written))
    else:
        old, new = b"G" + struct.pack(">d", held), b"G" + struct.pack(">d", written)

    assert pickled.count(old) == 1

    return pickled.replace(old, new)


@pytest.mark.parametrize("protocol", range(pickle.HIGHEST_PROTOCOL + 1))
@pytest.mark.parametrize("checked", list(INSIDE_EVERY_RANGE), ids=lambda checked: checked.__name__)
def test_every_checked_type_unpickled_at_any_protocol_is_rebuilt_through_its_check(
    checked: type[Any], protocol: int
) -> None:
    """`PL-5D1Z`: a pickle at protocol 0 or 1 rebuilt a checked type, bypassing its own check.

    Those protocols rebuilt a `float` or `int` subclass through `float.__new__`
    or `int.__new__`. So a hand-edited file loaded a `Fraction` of 1.5 or a
    `StepCount` of -5, as the type whose job is to guarantee its range. The
    expected refusal is the one the constructor gives when it is called
    directly with the edited number. An unedited pickle loads as the type and
    value it saved.
    """

    held = INSIDE_EVERY_RANGE[checked]
    pickled = pickle.dumps(checked(held), protocol=protocol)
    loaded = pickle.loads(pickled)

    assert type(loaded) is checked
    assert loaded == held

    written = OUTSIDE_ITS_RANGE[checked]

    with pytest.raises(AnesthesiaSimulationError) as built_directly:
        checked(written)

    with pytest.raises(
        type(built_directly.value), match=f"^{re.escape(str(built_directly.value))}$"
    ):
        pickle.loads(_tampered(pickled, held, written, protocol))


@pytest.mark.parametrize("protocol", range(pickle.HIGHEST_PROTOCOL + 1))
def test_a_blood_flow_unpickled_at_any_protocol_is_rebuilt_through_its_checks(
    protocol: int,
) -> None:
    """A saved blood flow edited to 1000 L/min is refused on load, at every protocol (`PL-GKG4`).

    A `BloodFlow` is saved as its number and restored as the whole of a
    cardiac output equal to it (`core/blood_flow.py`). So the edited number
    meets the cardiac output's check. The refusal names the saved blood flow
    first and then gives the reason that `CardiacOutput` gives when it is
    built directly from the edited number. The refusal used to name only a
    cardiac output, which the saved record still held unchanged.
    """

    held = INSIDE_EVERY_RANGE[CardiacOutput]
    pickled = pickle.dumps(_built(BloodFlow), protocol=protocol)
    loaded = pickle.loads(pickled)

    assert type(loaded) is BloodFlow
    assert loaded == held

    written = OUTSIDE_ITS_RANGE[CardiacOutput]

    with pytest.raises(AnesthesiaSimulationError) as built_directly:
        CardiacOutput(written)

    with pytest.raises(type(built_directly.value)) as refused:
        pickle.loads(_tampered(pickled, held, written, protocol))

    assert str(refused.value) == (
        "a saved blood_flow_l_min of 1000.0 cannot be restored. A blood flow is a perfusion "
        "fraction of a cardiac output, so it is restored as the whole of a cardiac output "
        f"equal to it, and that is refused: {built_directly.value}"
    )


@pytest.mark.parametrize("protocol", range(pickle.HIGHEST_PROTOCOL + 1))
def test_a_capacity_unpickled_at_any_protocol_is_rebuilt_through_its_factors_checks(
    protocol: int,
) -> None:
    """A saved capacity whose volume was edited to 1e-5 L is refused on load, at every protocol.

    An `AgentCapacity` is saved as its volume and its partition coefficient,
    and restored by building it from them (`core/agent_capacity.py`). So an
    edited volume meets the volume's own check, and the refusal is the one
    that `CompartmentVolume` gives when it is built directly from the edited
    number.
    """

    held = INSIDE_EVERY_RANGE[CompartmentVolume]
    capacity = AgentCapacity(CompartmentVolume(held), PartitionCoefficient(2.0))
    pickled = pickle.dumps(capacity, protocol=protocol)
    loaded = pickle.loads(pickled)

    assert type(loaded) is AgentCapacity
    assert loaded == held * 2.0

    written = OUTSIDE_ITS_RANGE[CompartmentVolume]

    with pytest.raises(AnesthesiaSimulationError) as built_directly:
        CompartmentVolume(written)

    with pytest.raises(
        type(built_directly.value), match=f"^{re.escape(str(built_directly.value))}$"
    ):
        pickle.loads(_tampered(pickled, held, written, protocol))
