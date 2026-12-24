"""Tests of the two checked forms of a concentration, and of the conversion between them.

`core/concentration.py` states the rules that these tests check. Below, a "crossing" means
one of the two functions that convert between the forms. `Fraction` and `Percent` check
their ranges when they are built. So the tests below check the edges of each range once,
on the constructor, rather than at each place that stores a value (`PL-4R3W`).

Several tests below pass a value of the wrong type to a parameter, in a call that `mypy`
would reject. The mypy gate does not check the `# type: ignore` on such a call, because
`tests/` is outside `[tool.mypy] files`. Instead, `tools/type_ignore_check.py` checks it.
That tool runs mypy over this tree with `warn_unused_ignores` on, and reports any directive
that is no longer needed. So if a directive below stops having an effect, `make check`
fails. That failure is what shows that `mypy` still rejects the call. The test's own
assertion covers what the call does at run time. Each of these calls is also rejected at
run time, and has been since `PL-4R3W` (`PL-WVSK`).
"""

import copy
import math
import pickle
import re
import struct
import sys
from collections.abc import Callable
from dataclasses import replace
from decimal import Decimal
from math import inf, nan, nextafter
from typing import Any

import numpy
import pytest

from anesthesia_sim.app.formatting import format_percent
from anesthesia_sim.core.circuit import BreathingCircuit, BreathingCircuitState
from anesthesia_sim.core.concentration import (
    MAXIMUM_FRACTION,
    PERCENT_PER_UNIT_FRACTION,
    Fraction,
    FractionSeries,
    MacPercent,
    Percent,
    fraction_from_percent,
    percent_from_fraction,
    percents_from_fraction_series,
    require_fraction,
    require_fraction_series,
    require_mac_percent,
    require_percent,
)
from anesthesia_sim.core.exceptions import SimulationConfigurationError
from anesthesia_sim.core.numerical_envelope import CompartmentVolume
from anesthesia_sim.core.parameters import load_sevoflurane_parameters
from anesthesia_sim.core.supported_ranges import (
    AlveolarVentilation,
    CardiacOutput,
    CaseInstant,
    FreshGasFlow,
    StepCount,
    TimeStep,
)
from anesthesia_sim.core.uptake_system import AgentUptakeSystem

# This is sevoflurane's vaporizer maximum, in the percent that its dial reads.
# Since `PL-NJPB` the dial is set in percent, so a missing conversion now goes
# the other way. A fraction mistaken for a percent is a hundred times too small
# and lands between 0% and 1%. That is less than this maximum and less than
# every shipped agent's maximum, so `BreathingCircuit._require_deliverable`
# refuses none of these mistaken values.
SEVOFLURANE_MAXIMUM_PERCENT = Percent(8.0)


@pytest.mark.parametrize(
    ("percent", "fraction"), [(0.0, 0.0), (2.0, 0.02), (8.0, 0.08), (18.0, 0.18), (100.0, 1.0)]
)
def test_the_two_forms_convert_both_ways(percent: float, fraction: float) -> None:
    """The cases are the dial readings the three shipped agents use, and both ends of the range."""

    assert fraction_from_percent(Percent(percent)) == pytest.approx(fraction)
    assert percent_from_fraction(Fraction(fraction)) == pytest.approx(percent)


def test_the_factor_is_a_hundred_and_is_written_once() -> None:
    assert PERCENT_PER_UNIT_FRACTION == 100.0
    assert fraction_from_percent(Percent(PERCENT_PER_UNIT_FRACTION)) == 1.0


#: The positions of a 0 to 8% dial in 0.01% steps, as whole hundredths of a
#: percent. The dashboard forms a slider's value the same way, by dividing the
#: position by a hundred.
DIAL_POSITIONS_IN_HUNDREDTHS = range(801)


def test_a_round_trip_through_a_fraction_misses_the_dialled_percent_at_126_of_801_positions() -> (
    None
):
    """Converting a dial percent to a fraction and back misses it at 126 of 801 positions.

    `docs/VERIFICATION.md` § "Concentrations" gives these figures as the reason
    the vaporizer setting is stored as the percent dialed. A fraction times a
    hundred is not always the percent the fraction came from. The expected
    count, the first position that misses and the value 0.9% comes back as
    are the floating-point results of dividing by a hundred and multiplying
    back, which the document states.
    """

    dialled = [Percent(position / 100) for position in DIAL_POSITIONS_IN_HUNDREDTHS]
    missed = [
        percent
        for percent in dialled
        if percent_from_fraction(fraction_from_percent(percent)) != percent
    ]

    assert len(missed) == 126
    assert missed[0] == 0.23
    assert percent_from_fraction(fraction_from_percent(Percent(0.9))) == 0.9000000000000001


@pytest.mark.parametrize("value", [0.0, 5e-324, 0.02, nextafter(1.0, 0.0), 1.0])
def test_a_fraction_from_0_through_1_is_the_number_it_was_built_from(value: float) -> None:
    """Both ends are fractions, as is the nearest float inside each end, and none is rounded."""

    fraction = Fraction(value)

    assert isinstance(fraction, float)
    assert float(fraction).hex() == value.hex()


@pytest.mark.parametrize(
    "value", [nextafter(0.0, -1.0), -0.001, nextafter(1.0, inf), 1.001, inf, -inf, nan]
)
def test_a_fraction_outside_0_to_1_cannot_be_built(value: float) -> None:
    """The constructor is the one place that checks a fraction's range, at each edge and beyond.

    The two `nextafter` values are the first floats outside the range. Before
    `PL-4R3W` this check was `require_fraction` in `core/validation.py`, which
    was called at each of the twelve places where a value entered.
    """

    with pytest.raises(SimulationConfigurationError, match=r"is outside 0 to 1"):
        Fraction(value)


@pytest.mark.parametrize(
    ("concentration", "name"), [(Fraction, "fraction"), (Percent, "percent")], ids=repr
)
def test_a_concentration_refuses_what_is_not_a_number_and_holds_negative_zero_as_zero(
    concentration: type[float], name: str
) -> None:
    """A concentration is built only from an int or a float, with no sign at zero (`PL-LLMN`).

    The concentrations had the same gaps as the flows. They are kept
    consistent with the flows on purpose, so that one rule covers all of them.
    `Fraction(True)` was a fraction of 1.0, and `Percent(Decimal('2.5'))` was
    accepted, although a slip like that gives a plausible concentration. A
    string was refused in `math.isfinite`'s words, and a signaling NaN escaped
    as that function's `ValueError`. `Fraction(-0.0)` stored minus zero, which
    `format_percent` printed as `-0.00%`. Each of these is now a `TypeError`
    that names the value under the name it was built with, before any
    comparison uses it. Minus zero is stored as the zero it is. An `int`
    beyond the float range is compared exactly and refused against the range,
    and one too long to print is named by how long it is. Before, `math.isfinite`
    raised `OverflowError` for such an `int`, and building the message itself
    raised `ValueError`.
    """

    for value in (True, numpy.True_, Decimal("2.5"), Decimal("sNaN"), "0.5"):
        with pytest.raises(TypeError) as raised:
            concentration(value, name="alveolar " + name)  # type: ignore[call-arg]

        assert str(raised.value).startswith(
            f"alveolar {name} of {value!r} has type {type(value).__name__}, not int or float"
        )

    from_negative_zero = concentration(-0.0)

    assert type(from_negative_zero) is concentration
    assert from_negative_zero.hex() == (0.0).hex()

    for number in (1, 1.0, numpy.float64(1.0)):
        assert concentration(number).hex() == (1.0).hex()

    assert format_percent(Fraction(-0.0)) == "0.00%"

    with pytest.raises(
        SimulationConfigurationError, match=f"^{name} of 1" + "0" * 400 + " is outside"
    ):
        concentration(10**400)

    with pytest.raises(SimulationConfigurationError) as refused:
        concentration(-(10**5000))

    assert str(refused.value).startswith(
        f"{name} of -<more than {sys.get_int_max_str_digits():,} digits> is outside"
    )


@pytest.mark.parametrize(
    ("crossing", "name", "form"),
    [(fraction_from_percent, "percent", Percent), (percent_from_fraction, "fraction", Fraction)],
    ids=["fraction_from_percent", "percent_from_fraction"],
)
def test_a_crossing_refuses_what_is_not_a_number_before_converting_it(
    crossing: Callable[[Any], float], name: str, form: type[float]
) -> None:
    """`True` times a hundred is 100.0, which is a percent inside the range (`PL-LLMN`).

    Each crossing does its arithmetic before a constructor sees the result. So
    a `bool` came through as a stored value, and `format_percent(True)` printed
    `100.00%`. A `str` or a `Decimal` was refused only as an unsupported
    operand, in Python's words. `PL-LLMN` put the constructors' own number rule
    ahead of the arithmetic. Since `PL-1DP1`, each crossing asks the wider
    question that every place storing a concentration asks: was the value
    built as that form at all? So each of these values is refused in the words
    of `require_percent` or `require_fraction`, before any arithmetic. The
    constructor that the message names would refuse it again, as not a number.
    """

    for value in (True, numpy.True_, Decimal("50"), "50"):
        with pytest.raises(TypeError) as raised:
            crossing(value)

        assert str(raised.value).startswith(
            f"{name} of {value!r} was not built as {form.__name__}, it is {type(value).__name__}"
        )

    with pytest.raises(TypeError, match="^fraction of True was not built as Fraction, it is bool"):
        format_percent(True)  # type: ignore[arg-type]


def test_a_refused_fraction_is_named_as_it_was_built() -> None:
    """A fraction one rounding step above 1 is refused under the name it was given.

    This is the regression test for moving the refusal out of each
    compartment's setter and into the constructor (`PL-4R3W`). A setter used to
    name the compartment in the refusal (`PL-SPN6`). The constructor now runs
    first. So unless the caller names the fraction it builds, the notice for a
    halted run cannot say which of the five compartments or the circuit refused
    it. `1.0000000000000002` is `nextafter(1.0, inf)`, the value that a 100%
    dial's exact path rounds towards.
    """

    with pytest.raises(
        SimulationConfigurationError,
        match=r"^alveolar partial_pressure_fraction of 1\.0000000000000002 is outside 0 to 1, ",
    ):
        Fraction(1.0000000000000002, name="alveolar partial_pressure_fraction")


@pytest.mark.parametrize("value", [0.0, 5e-324, 8.0, nextafter(100.0, 0.0), 100.0])
def test_a_percent_from_0_through_100_is_the_number_it_was_built_from(value: float) -> None:
    percent = Percent(value)

    assert isinstance(percent, float)
    assert float(percent).hex() == value.hex()


@pytest.mark.parametrize(
    "value", [nextafter(0.0, -1.0), -0.001, nextafter(100.0, inf), 150.0, inf, -inf, nan]
)
def test_a_percent_outside_0_to_100_cannot_be_built(value: float) -> None:
    with pytest.raises(SimulationConfigurationError, match=r"is outside 0 to 100"):
        Percent(value)


def test_a_refused_percent_is_named_as_it_was_built() -> None:
    """A percent is refused under the name its caller gives it, as a fraction is.

    The dial's handler names the percent it builds (`app/run_view.py`), so a
    setting refused here says which control it came from rather than
    "percent".
    """

    with pytest.raises(
        SimulationConfigurationError,
        match=r"^delivered_concentration_percent of 150\.0 is outside 0 to 100, ",
    ):
        Percent(150.0, name="delivered_concentration_percent")


def test_a_refused_dial_setting_is_pinned_whole() -> None:
    """Pin the whole sentence a developer reads for a dial above 100%.

    The "Setting refused" banner names the dial by its label instead, and logs
    this sentence (`PL-8QFW`, `tests/unit/test_setting_refusal_wording.py`).

    The test above anchors only the start of the message, so the range and the
    cited section could change without any test noticing (`PL-79PK`).
    """

    with pytest.raises(SimulationConfigurationError) as refusal:
        Percent(150.0, name="delivered_concentration_percent")

    assert str(refusal.value) == (
        "delivered_concentration_percent of 150.0 is outside 0 to 100, the range a percent "
        'of one atmosphere takes (docs/VERIFICATION.md, "Concentrations")'
    )


def test_a_refused_compartment_fraction_is_pinned_whole() -> None:
    """Pin the whole sentence that a halt shows when a compartment's fraction leaves 0 to 1.

    A step, a snapshot and a chart frame each build a compartment's fraction
    under the compartment's name, and the "Simulation stopped" banner prints
    the refusal message word for word. The tests of those paths anchor only the
    start of the message (`PL-79PK`).
    """

    with pytest.raises(SimulationConfigurationError) as refusal:
        Fraction(1.0000001, name="alveolar partial_pressure_fraction")

    assert str(refusal.value) == (
        "alveolar partial_pressure_fraction of 1.0000001 is outside 0 to 1, the range a "
        'fraction of one atmosphere takes (docs/VERIFICATION.md, "Concentrations")'
    )


def test_neither_type_can_be_built_from_the_other() -> None:
    """Rebuilding a concentration as the other type is a missed conversion.

    `mypy` accepts both calls, because each type is a `float` and the other
    type's constructor takes a `float`. So the constructor is what refuses
    them. It gives the same advice that `require_fraction` and
    `require_percent` give, which is to convert. A rebuild keeps the number but
    changes its meaning a hundredfold.
    """

    with pytest.raises(
        TypeError,
        match=r"^delivered_concentration_percent of 0\.08 is a Fraction, not a Percent: "
        r"convert it with percent_from_fraction, ",
    ):
        Percent(Fraction(0.08), name="delivered_concentration_percent")

    with pytest.raises(
        TypeError,
        match=r"^fraction of 0\.5 is a Percent, not a Fraction: convert it with "
        r"fraction_from_percent, ",
    ):
        Fraction(Percent(0.5))


def test_neither_conversion_takes_the_form_it_converts_to() -> None:
    """A value already in the form a crossing returns is refused before the arithmetic runs.

    `fraction_from_percent(Fraction(0.5))` used to return a `Fraction` of
    0.005. `percent_from_fraction(Percent(0.5))` returned a `Percent` of 50.0,
    so a 0.5% dial was shown as 50%. Each crossing did its arithmetic first,
    and the constructor then saw a plain `float` inside its range (`PL-SWD1`).
    The directives record that `mypy` rejects both calls. The `TypeError` is
    the run-time refusal. Its message says to use the value as it is rather
    than to convert it, because converting, the remedy that the constructors
    suggest, is the mistake here. A value in each crossing's own input form
    converts as before. The display formatter, which is built on the display
    crossing, refuses the same value that crossing refuses.
    """

    with pytest.raises(TypeError) as to_the_model_form:
        fraction_from_percent(Fraction(0.5))  # type: ignore[arg-type]

    assert str(to_the_model_form.value) == (
        "percent of 0.5 is already a Fraction, not a Percent to convert: dividing it by a "
        "hundred would hold a concentration a hundred times too small, so use it as the "
        "Fraction it is (core/concentration.py)"
    )

    with pytest.raises(TypeError) as to_the_display_form:
        percent_from_fraction(Percent(0.5))  # type: ignore[arg-type]

    assert str(to_the_display_form.value) == (
        "fraction of 0.5 is already a Percent, not a Fraction to convert: multiplying it by a "
        "hundred would hold a concentration a hundred times too large, so use it as the "
        "Percent it is (core/concentration.py)"
    )

    with pytest.raises(TypeError, match="^fraction of 0.5 is already a Percent, not a Fraction"):
        format_percent(Percent(0.5))  # type: ignore[arg-type]

    assert fraction_from_percent(Percent(0.5)) == Fraction(0.005)
    assert percent_from_fraction(Fraction(0.5)) == Percent(50.0)


@pytest.mark.parametrize(
    "other",
    [StepCount(1), CaseInstant(1), FreshGasFlow(2.0), AlveolarVentilation(4.0), CardiacOutput(5.0)],
    ids=lambda other: type(other).__name__,
)
def test_another_quantity_handed_in_as_a_concentration_is_refused_as_a_swapped_argument(
    other: object,
) -> None:
    """The refusal names the quantity the value was built as, with no advice to rebuild or convert.

    A `StepCount(1)` arriving where a fraction belongs, or a
    `FreshGasFlow(2.0)` arriving where the dial setting belongs, is a swapped
    argument. It is not the missed conversion that each concentration type
    refuses in the other. Until `PL-CX2C`, `require_fraction` and
    `require_percent` knew only about each other. So each told the caller to
    build its type from the value: a concentration of 1.0 from a count, or a
    dial at 2% from a flow. Every later check accepts such a value. All checked
    quantities are now handled by one module (`core/checked_number.py`). So the
    refusal names the type that the value was built as, and prescribes nothing.
    It does so wherever a concentration is stored: at the constructor and,
    since `PL-SWD1`, at the two crossings as well. Before that,
    `fraction_from_percent(FreshGasFlow(2.0))` returned a `Fraction` of 0.02,
    and `percent_from_fraction` of an instant of 0.5 s, which an instant could
    then be, returned a `Percent` of 50.0.
    The arithmetic had run on the number before the constructor saw a plain
    `float`.
    """

    with pytest.raises(TypeError) as as_a_fraction:
        require_fraction("alveolar partial_pressure_fraction", other)

    with pytest.raises(TypeError) as as_a_percent:
        require_percent("delivered_concentration_percent", other)

    with pytest.raises(TypeError) as to_the_model_form:
        fraction_from_percent(other)  # type: ignore[arg-type]

    with pytest.raises(TypeError) as to_the_display_form:
        percent_from_fraction(other)  # type: ignore[arg-type]

    assert str(as_a_fraction.value) == (
        f"alveolar partial_pressure_fraction of {other!r} was built as "
        f"{type(other).__name__}, which is not Fraction: it is another quantity, so build "
        "Fraction from the value that alveolar partial_pressure_fraction should hold, not "
        "from this one (core/checked_number.py)"
    )
    assert str(as_a_percent.value) == (
        f"delivered_concentration_percent of {other!r} was built as {type(other).__name__}, "
        "which is not Percent: it is another quantity, so build Percent from the value that "
        "delivered_concentration_percent should hold, not from this one "
        "(core/checked_number.py)"
    )
    assert str(to_the_model_form.value) == (
        f"percent of {other!r} was built as {type(other).__name__}, which is not Percent: it is "
        "another quantity, so build Percent from the value that percent should hold, not from "
        "this one (core/checked_number.py)"
    )
    assert str(to_the_display_form.value) == (
        f"fraction of {other!r} was built as {type(other).__name__}, which is not Fraction: it "
        "is another quantity, so build Fraction from the value that fraction should hold, not "
        "from this one (core/checked_number.py)"
    )


def test_a_count_too_long_to_print_is_named_where_a_concentration_is_held() -> None:
    """`require_fraction` and `require_percent` format a value with `shown`, as constructors do.

    Until `PL-CX2C` each formatted the value with `repr`. So a bare `int` with
    more digits than CPython will print raised `ValueError` while the
    `TypeError` message was being built. `PL-5F76` had closed the same escape
    for the count.
    """

    named = f"<more than {sys.get_int_max_str_digits():,} digits>"

    with pytest.raises(TypeError) as as_a_fraction:
        require_fraction("fraction", 10**5000)

    with pytest.raises(TypeError) as as_a_percent:
        require_percent("percent", 10**5000)

    assert str(as_a_fraction.value).startswith(f"fraction of {named} was not built as Fraction")
    assert str(as_a_percent.value).startswith(f"percent of {named} was not built as Percent")


def test_neither_conversion_can_refuse_a_value_of_its_own_type() -> None:
    """Each crossing builds the checked type, and no valid value of the other type is refused.

    Division and multiplication round monotonically, and 100 maps exactly to 1.
    So a percent from 0 through 100 gives a fraction from 0 through 1, and the
    fraction converts back to a valid percent. The test pins this over every
    0.001% step of the range and the nearest float inside each end, because the
    claim is about rounding, and only a sweep tests rounding.
    """

    percents = [step / 1000 for step in range(100_001)]
    percents += [5e-324, nextafter(100.0, 0.0)]

    for value in percents:
        fraction = fraction_from_percent(Percent(value))
        assert type(fraction) is Fraction
        assert type(percent_from_fraction(fraction)) is Percent

    for value in (5e-324, nextafter(1.0, 0.0), 1.0):
        assert type(percent_from_fraction(Fraction(value))) is Percent


def test_arithmetic_on_a_concentration_is_a_plain_float() -> None:
    """A computed value carries no proof of its range, so it must be built into the type again.

    That is the first limit that the concentration module's docstring states.
    It is also why `AgentUptakeSystem` builds each fraction that a step
    computes as a `Fraction` before any compartment stores it.
    """

    fraction = Fraction(0.5)
    percent = Percent(2.0)

    assert type(fraction * 2.0) is float
    assert type(fraction + fraction) is float
    assert type(percent / 100.0) is float
    assert type(percent - percent) is float


def test_a_copied_or_pickled_concentration_is_still_checked() -> None:
    """A `Fraction` or `Percent` copied for a branch, or saved, is still of its own type.

    A copy, a deep copy and a pickle each rebuild the value through the
    constructor rather than bypassing it. The next test checks that a pickle
    edited outside the range is refused when it is loaded.
    `tests/unit/test_checked_number.py` checks the same behavior for every
    checked type at every pickle protocol (`PL-5D1Z`).
    """

    for value in (Fraction(0.02), Percent(8.0)):
        for copied in (copy.copy(value), copy.deepcopy(value), pickle.loads(pickle.dumps(value))):
            assert type(copied) is type(value)
            assert copied == value


@pytest.mark.parametrize(
    ("saved", "tampered_value", "refusal"),
    [
        (Fraction(0.5), 1.5, "^fraction of 1.5 is outside 0 to 1"),
        (Percent(8.0), 150.0, "^percent of 150.0 is outside 0 to 100"),
    ],
)
def test_a_pickle_edited_past_the_range_is_refused_when_it_is_loaded(
    saved: float, tampered_value: float, refusal: str
) -> None:
    """Loading a pickle at the default protocol runs the constructor's check.

    The test overwrites the saved value in the pickled bytes, as a hand edit of
    a file would. A load that bypassed the constructor would then return the
    type holding a value outside its range.
    """

    pickled = pickle.dumps(saved)
    tampered = pickled.replace(struct.pack(">d", saved), struct.pack(">d", tampered_value))

    assert tampered != pickled

    with pytest.raises(SimulationConfigurationError, match=refusal):
        pickle.loads(tampered)


def test_a_fraction_reaching_a_percent_parameter_is_refused() -> None:
    """The missing conversion that the types exist to catch is refused by `mypy` and at run time.

    `0.08` is sevoflurane's full dial setting, 8%, written as a fraction.
    Passed as a percent, it would be 0.08%. That is a hundredfold error, with
    the vaporizer almost off rather than at its maximum. Nothing after this
    point would refuse it, because it is less than the vaporizer maximum. The
    directive records that `mypy` rejects the call. The `TypeError` is the
    run-time refusal that `PL-4R3W` added, and its message says to convert.
    """

    circuit = BreathingCircuit(
        circuit_volume_l=CompartmentVolume(6.0),
        max_delivered_concentration_percent=SEVOFLURANE_MAXIMUM_PERCENT,
    )

    with pytest.raises(
        TypeError,
        match="^delivered_concentration_percent of 0.08 is a Fraction, not a Percent: convert it",
    ):
        circuit.set_delivered_concentration_percent(Fraction(0.08))  # type: ignore[arg-type]

    assert circuit.delivered_concentration_percent == 0.0


def test_a_percent_reaching_a_fraction_parameter_is_refused() -> None:
    """The same missing conversion the other way round makes a value a hundred times too large."""

    circuit = BreathingCircuit(
        circuit_volume_l=CompartmentVolume(6.0), max_delivered_concentration_percent=Percent(100.0)
    )

    with pytest.raises(
        TypeError,
        match="^inspired_partial_pressure_fraction of 0.5 is a Percent, not a Fraction: convert it",
    ):
        circuit.set_inspired_partial_pressure_fraction(Percent(0.5))  # type: ignore[arg-type]

    assert circuit.inspired_partial_pressure_fraction == 0.0


def test_a_mac_handed_in_as_a_fraction_is_refused() -> None:
    """A MAC given as a fraction shrinks the divisor of every displayed MAC multiple a hundredfold.

    Sevoflurane's MAC at age 40 is 1.8%, which is 0.018 as a fraction. Stored
    as the percent, 0.018 would show 1 MAC as "100.00 ×MAC". The agent's parameters
    refuse it when they are built, and `dataclasses.replace` builds them. So a
    MAC edited in a test or a notebook meets the same check as a MAC in a file.
    """

    sevoflurane = load_sevoflurane_parameters()

    with pytest.raises(
        TypeError, match="^mac_at_age_40_percent of 0.018 is a Fraction, not a Percent: convert it"
    ):
        replace(sevoflurane, mac_at_age_40_percent=Fraction(0.018))  # type: ignore[arg-type]


@pytest.mark.parametrize("value", [100.0 / sys.float_info.max, 1.2, 2.0, 6.0, 100.0])
def test_a_mac_above_zero_is_the_number_it_was_built_from(value: float) -> None:
    """A `MacPercent` is a `Percent` above zero, and stores the number as given.

    The smallest value is the smallest MAC that 100% can be divided by without
    the quotient overflowing.
    """

    built = MacPercent(value)

    assert type(built) is MacPercent
    assert isinstance(built, Percent)
    assert built == value


def test_a_mac_of_zero_is_refused_where_it_is_built_and_pinned_whole() -> None:
    """Every displayed MAC multiple divides by the MAC, so a zero MAC is refused once, when built.

    `PL-F9TC` moved this refusal here from the five formatters that divided
    by a MAC and from `AgentParameters`. The message names the value as the
    type stores it, so an `int` zero and minus zero both appear as 0.0.
    """

    for zero in (0.0, -0.0, 0):
        with pytest.raises(SimulationConfigurationError) as refused:
            MacPercent(zero)

        assert str(refused.value) == (
            "mac_percent of 0.0 is not a MAC: a MAC is above 0%, because every MAC multiple "
            "shown divides by it"
        )

    with pytest.raises(SimulationConfigurationError, match="^desflurane_mac of 0.0 is not a MAC"):
        MacPercent(0.0, name="desflurane_mac")

    with pytest.raises(SimulationConfigurationError, match="^mac_percent of 150.0 is outside 0"):
        MacPercent(150.0)


def test_a_mac_too_small_to_divide_100_percent_by_is_refused() -> None:
    """A MAC that 100% divided by overflows would make every MAC multiple shown infinite.

    The test finds the edge by its own calculation. 100% divided by the
    largest `float` is a MAC that builds, and 100% divided by it is finite.
    The next `float` below it is refused, and so is the smallest `float`
    above zero. Before `PL-LHCL`, `MacPercent(5e-324)` was built, and
    `mac_multiple` returned `inf` for every fraction above zero.
    """

    smallest = 100.0 / sys.float_info.max

    assert 100.0 / MacPercent(smallest) <= sys.float_info.max

    for too_small in (nextafter(smallest, 0.0), nextafter(0.0, 1.0)):
        with pytest.raises(SimulationConfigurationError) as refused:
            MacPercent(too_small)

        assert str(refused.value) == (
            f"mac_percent of {too_small!r} is too small to be a MAC: 100% divided by it is "
            "larger than any number the simulator holds, so every MAC multiple shown would "
            "be infinite. Check the MAC in the agent's data file, which is stated in percent "
            "of one atmosphere"
        )


def test_only_a_mac_built_as_one_passes_where_a_mac_is_required() -> None:
    """A dial setting is a `Percent` too, so it is refused where a MAC is required.

    A `MacPercent` passes wherever a `Percent` is required, since it is one.
    """

    require_mac_percent("mac_percent", MacPercent(2.0))
    require_percent("mac_percent", MacPercent(2.0))

    for unchecked in (2.0, Percent(2.0)):
        with pytest.raises(TypeError, match="^mac_percent of 2.0 was not built as MacPercent"):
            require_mac_percent("mac_percent", unchecked)

    with pytest.raises(TypeError, match="^mac_percent of 2.0 was built as Percent"):
        MacPercent(Percent(2.0))

    with pytest.raises(TypeError, match="is a Fraction, not a Percent: convert it"):
        require_mac_percent("mac_percent", Fraction(0.02))


def test_a_percent_built_from_a_fractions_value_is_not_caught() -> None:
    """Pin the concentration module's third limit, so no one takes the types to cover more.

    A percent built from a fraction's *value* is a valid percent, so the type
    cannot refuse it, and the vaporizer maximum accepts it. The only
    protection is that every code path that writes the dial passes a value
    already in percent.
    """

    circuit = BreathingCircuit(
        circuit_volume_l=CompartmentVolume(6.0),
        max_delivered_concentration_percent=SEVOFLURANE_MAXIMUM_PERCENT,
    )

    circuit.set_delivered_concentration_percent(Percent(0.08))

    assert circuit.delivered_partial_pressure_fraction == pytest.approx(0.0008)


def test_a_bare_float_is_refused_wherever_a_concentration_is_held() -> None:
    """A value not built as a checked type is refused at every entry point, before anything changes.

    `mypy` rejects a bare `float` at each of these entry points in `src/`. But
    it does not check `tests/`, and it accepts a value typed `Any`. This test
    covers the run-time half. The refusal is a `TypeError`, because passing the
    wrong type is a programming error rather than a setting the simulator
    rejected (`core/exceptions.py`). Every value is inside its range, so only
    the type is refused. Each refusal names the value and the parameter that it
    was passed as.
    """

    system = AgentUptakeSystem.default()
    settings = system.equation_settings()
    agent = load_sevoflurane_parameters()
    venous = system.patient.venous_blood
    fat = system.patient.fat
    vector_before = system.state_vector()
    step = TimeStep(0.1)

    with pytest.raises(TypeError) as as_a_fraction:
        system.circuit.set_inspired_partial_pressure_fraction(0.0)  # type: ignore[arg-type]

    assert str(as_a_fraction.value) == (
        "inspired_partial_pressure_fraction of 0.0 was not built as Fraction, it is float: "
        "build it as Fraction(...) where it is computed, which checks it against 0 to 1 once "
        '(docs/VERIFICATION.md, "Concentrations")'
    )

    with pytest.raises(TypeError) as as_a_percent:
        system.circuit.set_delivered_concentration_percent(2.0)  # type: ignore[arg-type]

    assert str(as_a_percent.value) == (
        "delivered_concentration_percent of 2.0 was not built as Percent, it is float: build "
        "it as Percent(...) where it is set, which checks it against 0 to 100 once "
        '(docs/VERIFICATION.md, "Concentrations")'
    )

    with pytest.raises(TypeError, match="^alveolar partial_pressure_fraction of 0.0 was not built"):
        system.alveoli.set_partial_pressure_fraction(0.0)  # type: ignore[arg-type]

    with pytest.raises(TypeError, match="^venous partial_pressure_fraction of 0.0 was not built"):
        venous.set_partial_pressure_fraction(0.0)  # type: ignore[arg-type]

    with pytest.raises(TypeError, match="^fat partial_pressure_fraction of 0.0 was not built"):
        fat.set_partial_pressure_fraction(0.0)  # type: ignore[arg-type]

    with pytest.raises(TypeError, match="^venous tissue_return_partial_pressure_fraction of 0.0"):
        venous.advance(0.0, step, 5.0)  # type: ignore[arg-type]

    with pytest.raises(TypeError, match="^fat arterial_partial_pressure_fraction of 0.0 was"):
        fat.advance(0.0, step, 0.3, system.patient.blood_gas_partition_coefficient)  # type: ignore[arg-type]

    assert system.state_vector() == vector_before

    with pytest.raises(TypeError, match="^delivered_concentration_percent of 2.0 was not built"):
        BreathingCircuit(
            circuit_volume_l=CompartmentVolume(6.0),
            max_delivered_concentration_percent=Percent(100.0),
            delivered_concentration_percent=2.0,  # type: ignore[arg-type]
        )

    with pytest.raises(TypeError, match="^max_delivered_concentration_percent of 8.0 was not"):
        BreathingCircuit(
            circuit_volume_l=CompartmentVolume(6.0),
            max_delivered_concentration_percent=8.0,  # type: ignore[arg-type]
        )

    with pytest.raises(TypeError, match="^inspired_partial_pressure_fraction of 0.0 was not built"):
        BreathingCircuit(
            circuit_volume_l=CompartmentVolume(6.0),
            max_delivered_concentration_percent=Percent(100.0),
            inspired_partial_pressure_fraction=0.0,  # type: ignore[arg-type]
        )

    with pytest.raises(TypeError, match="^inspired_partial_pressure_fraction of 0.0 was not built"):
        BreathingCircuitState(
            inspired_partial_pressure_fraction=0.0,  # type: ignore[arg-type]
            circuit_volume_l=CompartmentVolume(6.0),
        )

    with pytest.raises(
        TypeError, match="^circuit_volume_l of 6.0 was not built as CompartmentVolume"
    ):
        BreathingCircuitState(
            inspired_partial_pressure_fraction=Fraction(0.0),
            circuit_volume_l=6.0,  # type: ignore[arg-type]
        )

    with pytest.raises(TypeError, match="^delivered_concentration_percent of 2.0 was not built"):
        replace(settings, delivered_concentration_percent=2.0)  # type: ignore[arg-type]

    with pytest.raises(TypeError, match="^max_delivered_concentration_percent of 8.0 was not"):
        replace(settings, max_delivered_concentration_percent=8.0)  # type: ignore[arg-type]

    with pytest.raises(TypeError, match="^max_delivered_concentration_percent of 8.0 was not"):
        replace(agent, max_delivered_concentration_percent=8.0)  # type: ignore[arg-type]

    with pytest.raises(TypeError, match="^mac_at_age_40_percent of 1.8 was not built"):
        replace(agent, mac_at_age_40_percent=1.8)  # type: ignore[arg-type]


def test_fraction_from_percent_refuses_a_bare_float() -> None:
    """A bare number carries no form, so the crossing cannot convert it (`PL-1DP1`).

    `fraction_from_percent(50.0)` used to return a `Fraction` of 0.5. Every
    place that stores a percent had refused the same 50.0 since `PL-4R3W`, so
    the crossing was the one place where a number of unknown form could still
    enter. The refusal now comes from `require_percent`, in its words. It names
    the constructor to call where the form is known, and nothing is converted.
    `mypy` rejects the call in `src/`, which the directive asserts. The
    `TypeError` is the run-time half, for a caller that `mypy` does not check.
    A value built as that form converts as before.
    """

    with pytest.raises(TypeError) as refused:
        fraction_from_percent(50.0)  # type: ignore[arg-type]

    assert str(refused.value) == (
        "percent of 50.0 was not built as Percent, it is float: build it as Percent(...) "
        "where it is set, which checks it against 0 to 100 once "
        '(docs/VERIFICATION.md, "Concentrations")'
    )

    with pytest.raises(TypeError, match="^percent of 50 was not built as Percent, it is int"):
        fraction_from_percent(50)  # type: ignore[arg-type]

    narrower = numpy.float64(50.0)

    with pytest.raises(TypeError) as not_the_type:
        fraction_from_percent(narrower)  # type: ignore[arg-type]

    assert str(not_the_type.value).startswith(
        f"percent of {narrower!r} was not built as Percent, it is float64"
    )

    assert fraction_from_percent(Percent(50.0)) == Fraction(0.5)


def test_percent_from_fraction_refuses_a_bare_float() -> None:
    """In the display direction, a bare 0.5 could be a fraction or a 0.5% dial (`PL-1DP1`).

    `percent_from_fraction(0.5)` used to return a `Percent` of 50.0, and
    `format_percent(0.5)` printed `50.00%`, whichever the 0.5 was. The number
    carries no form that tells the two apart. `PL-4R3W` had chosen to take that
    as a reason to accept the number as given, but it is the reason the number
    cannot be converted. The crossing now refuses it as `require_fraction`
    refuses a bare float wherever a fraction is stored. The formatter built on
    the crossing refuses it too, so nothing is printed.
    """

    with pytest.raises(TypeError) as refused:
        percent_from_fraction(0.5)  # type: ignore[arg-type]

    assert str(refused.value) == (
        "fraction of 0.5 was not built as Fraction, it is float: build it as Fraction(...) "
        "where it is computed, which checks it against 0 to 1 once "
        '(docs/VERIFICATION.md, "Concentrations")'
    )

    with pytest.raises(TypeError, match="^fraction of 0.5 was not built as Fraction, it is float"):
        format_percent(0.5)  # type: ignore[arg-type]

    with pytest.raises(TypeError, match="^fraction of 1 was not built as Fraction, it is int"):
        percent_from_fraction(1)  # type: ignore[arg-type]

    assert percent_from_fraction(Fraction(0.5)) == Percent(50.0)
    assert format_percent(Fraction(0.005)) == "0.50%"


def test_a_percent_past_100_is_refused_where_it_is_built_and_the_maximum_where_it_is_set() -> None:
    """A dial setting meets two refusals, each in its own place.

    The constructor checks a percent's range, so `Percent(150.0)` never
    reaches the circuit. The vaporizer maximum is a relation that the circuit
    enforces, so the circuit is what refuses 50% against a maximum of 8%
    (`PL-BBMG`). Neither refusal moves the dial.
    """

    circuit = BreathingCircuit(
        circuit_volume_l=CompartmentVolume(6.0),
        max_delivered_concentration_percent=SEVOFLURANE_MAXIMUM_PERCENT,
    )

    with pytest.raises(SimulationConfigurationError, match="percent of 150.0 is outside 0 to 100"):
        circuit.set_delivered_concentration_percent(Percent(150.0))

    with pytest.raises(SimulationConfigurationError, match="exceeds the vaporizer maximum"):
        circuit.set_delivered_concentration_percent(Percent(50.0))

    assert circuit.delivered_concentration_percent == 0.0


# Mapleson 1996 (PMID 8777094), Abstract: MAC at age 40 of 1.80% sevoflurane,
# 1.17% isoflurane and 6.6% desflurane.
@pytest.mark.parametrize(
    ("agent", "mac_percent"), [("sevoflurane", 1.8), ("isoflurane", 1.17), ("desflurane", 6.6)]
)
def test_a_run_opens_with_its_dial_built_as_a_setting_not_as_the_mac(
    agent: str, mac_percent: float
) -> None:
    """The opening dial is at 1 MAC, but it is a dial setting and not the agent's MAC.

    When the opening setting was built from the agent's `MacPercent` itself,
    it passed a MAC check until the user first moved the dial. So a dial
    setting passed to a formatter in place of the MAC showed a correct-looking
    1.00 ×MAC when the run opened, and failed only later, mid-run (`PL-F9TC`,
    blind review). The expected MACs are Mapleson 1996's MACs at age 40,
    typed out here by hand, because the reference adult is 40.
    """
    dial = AgentUptakeSystem.for_agent(agent).circuit.delivered_concentration_percent

    assert type(dial) is Percent
    assert dial == mac_percent
    with pytest.raises(TypeError, match="was not built as MacPercent"):
        require_mac_percent("mac_percent", dial)


# ------------------------------------------------- a whole series of fractions


def test_a_series_of_fractions_is_the_tuple_of_its_values() -> None:
    """A drawn trace is checked once for the whole series, and read as the tuple it is."""

    series = FractionSeries((0.0, 0.5, 1.0), name="alveolar partial_pressure_fraction")

    assert isinstance(series, tuple)
    assert series == (0.0, 0.5, 1.0)
    assert len(series) == 3
    assert series[1] == 0.5
    assert series[-1] == 1.0
    assert max(series) == 1.0


def test_a_series_takes_the_values_in_any_order_the_window_gives_them() -> None:
    """A window hands its values over as an iterator, which the series reads once."""

    series = FractionSeries(iter([0.1, 0.2]), name="fat partial_pressure_fraction")

    assert series == (0.1, 0.2)


def test_a_series_stores_a_drawn_minus_zero_as_zero() -> None:
    """A formatter prints the sign, so a drawn `-0.0` would read as `-0.00%`.

    `Fraction` stores either zero as zero, and the chart built each drawn
    value as one before `PL-1GMV`, so the series keeps that behavior for the
    values it stores and for the percents they convert to.
    """

    series = FractionSeries([-0.0, 0.0, 0.5], name="fat partial_pressure_fraction")

    assert [math.copysign(1.0, value) for value in series] == [1.0, 1.0, 1.0]
    assert [math.copysign(1.0, value) for value in percents_from_fraction_series(series)] == [
        1.0,
        1.0,
        1.0,
    ]


def test_an_empty_series_is_a_window_that_draws_nothing() -> None:
    """A run and an axis that do not overlap give an empty window (`drawn_window`)."""

    series = FractionSeries((), name="muscle partial_pressure_fraction")

    assert len(series) == 0
    assert percents_from_fraction_series(series) == ()


@pytest.mark.parametrize(
    ("values", "refused"),
    [
        ((0.5, float("nan")), "at drawn point 1 of nan"),
        ((0.5, float("inf")), "at drawn point 1 of inf"),
        ((float("-inf"), 0.5), "at drawn point 0 of -inf"),
        ((float("inf"), float("-inf")), "at drawn point 0 of inf"),
        ((1e308, 1e308), "at drawn point 0 of 1e+308"),
    ],
    ids=["a NaN", "an infinity", "a negative infinity", "two infinities", "a sum that overflows"],
)
def test_a_series_holding_a_value_that_is_not_finite_is_refused(
    values: tuple[float, ...], refused: str
) -> None:
    """Two infinities of opposite sign sum to a NaN, so the one pass catches that pair too.

    Two values just under the largest `float` sum to an infinity although each
    of them is finite. The series is refused for the reason that is true of it,
    that the values are outside the range, and it names the first one.
    """

    with pytest.raises(
        SimulationConfigurationError,
        match=rf"^fat partial_pressure_fraction {re.escape(refused)} is outside 0 to 1, ",
    ):
        FractionSeries(values, name="fat partial_pressure_fraction")


@pytest.mark.parametrize(
    ("values", "refused"),
    [((0.5, 1.5), "at drawn point 1 of 1.5"), ((-0.1, 0.5), "at drawn point 0 of -0.1")],
    ids=["above one atmosphere", "below zero"],
)
def test_a_series_holding_a_value_outside_the_range_is_refused(
    values: tuple[float, ...], refused: str
) -> None:
    """The series makes `Fraction`'s guarantee for every value in it, in that type's own words."""

    with pytest.raises(
        SimulationConfigurationError,
        match=rf"^venous partial_pressure_fraction {re.escape(refused)} is outside 0 to 1, ",
    ):
        FractionSeries(values, name="venous partial_pressure_fraction")


@pytest.mark.parametrize(
    ("values", "refused"),
    [
        ((0.5, True), "at drawn point 1 of True has type bool, not int or float"),
        ((0.5, Percent(50.0)), "at drawn point 1 of 50.0 is a Percent, not a Fraction"),
        ((0.5, CaseInstant(2)), "at drawn point 1 of 2 was built as CaseInstant"),
        ((0.5, False), "at drawn point 1 of False has type bool, not int or float"),
        ((0.5, Percent(0.0)), "at drawn point 1 of 0.0 is a Percent, not a Fraction"),
        ((0.5, CaseInstant(0)), "at drawn point 1 of 0 was built as CaseInstant"),
    ],
    ids=[
        "a bool",
        "a percent",
        "another quantity",
        "a bool of zero",
        "a percent of zero",
        "another quantity of zero",
    ],
)
def test_a_series_holding_a_value_of_the_wrong_kind_is_refused(
    values: tuple[float, ...], refused: str
) -> None:
    """A series refuses what `Fraction` refuses for one value, and for the same reason.

    A `bool` is not a setting, a percent is a missed conversion, and a value
    built as another checked quantity is a swapped argument
    (`core/checked_number.py`). The zero of each kind is here because the
    series stores minus zero as zero, and the rule that does it returns zero
    for anything that compares equal to zero, so screening the values as the
    caller gave them is what keeps these refusals (`PL-1GMV`).
    """

    with pytest.raises(
        TypeError, match=rf"^circuit partial_pressure_fraction {re.escape(refused)}"
    ):
        FractionSeries(values, name="circuit partial_pressure_fraction")


def test_a_series_of_whole_numbers_is_checked_value_by_value_and_accepted() -> None:
    """An `int` is not compared with the range by the fast pass, and `Fraction` accepts it.

    The pass over the types holds for a `float` and a `Fraction` alone, because
    those are the values a window gives. A whole number inside the range is
    still a fraction that the model can draw, so the loop that checks the
    values one by one accepts it, as `Fraction` does.
    """

    assert FractionSeries((0, 1), name="alveolar partial_pressure_fraction") == (0, 1)


def test_a_series_holding_a_whole_number_too_large_for_a_float_is_refused() -> None:
    """A huge `int` is compared exactly rather than converted, so no overflow escapes the check."""

    with pytest.raises(
        SimulationConfigurationError,
        match=r"^alveolar partial_pressure_fraction at drawn point 1 of 1000",
    ):
        FractionSeries((0.5, 10**400), name="alveolar partial_pressure_fraction")


def test_a_series_converts_to_percents_by_the_one_factor() -> None:
    """The series conversion and the one-value conversion read the same factor."""

    series = FractionSeries((0.0, 0.018, 1.0), name="alveolar partial_pressure_fraction")

    assert percents_from_fraction_series(series) == (
        0.0,
        0.018 * PERCENT_PER_UNIT_FRACTION,
        PERCENT_PER_UNIT_FRACTION,
    )
    assert percents_from_fraction_series(series) == tuple(
        percent_from_fraction(Fraction(value)) for value in series
    )


def test_the_series_screens_against_the_bound_the_one_value_check_reads() -> None:
    """One home for the top of the range: the series and `Fraction` read `MAXIMUM_FRACTION`."""

    assert MAXIMUM_FRACTION == 1.0
    assert Fraction(MAXIMUM_FRACTION) == MAXIMUM_FRACTION
    assert FractionSeries((MAXIMUM_FRACTION,)) == (MAXIMUM_FRACTION,)

    with pytest.raises(SimulationConfigurationError, match="is outside 0 to 1"):
        FractionSeries((math.nextafter(MAXIMUM_FRACTION, math.inf),))


def test_the_conversion_refuses_a_trace_that_was_not_checked() -> None:
    """Its result is proved by its argument's type, so it requires that type.

    A plain tuple of numbers would be converted a hundredfold out and outside
    the range a percent takes, which is what the single-value conversion's own
    check refuses.
    """

    with pytest.raises(TypeError, match=r"^series is a tuple, not a FractionSeries"):
        percents_from_fraction_series((0.5, 5.0, -3.0))  # type: ignore[arg-type]


def test_a_checked_series_is_required_where_a_frame_stores_one() -> None:
    """The runtime half of the type, for the callers `mypy` does not reach."""

    require_fraction_series("alveolar partial_pressure_fraction", FractionSeries((0.5,)))

    with pytest.raises(
        TypeError, match=r"^alveolar partial_pressure_fraction is a tuple, not a FractionSeries"
    ):
        require_fraction_series("alveolar partial_pressure_fraction", (0.5,))
