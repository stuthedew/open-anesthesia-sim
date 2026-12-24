"""The dimensionless forms in which one concentration is written, and the
conversions between them.

This module implements `docs/VERIFICATION.md` § "Concentrations". Its scope comes from
that section rather than from the word in the module's name. The section
defines three forms of one quantity: the model's fraction, the percent of an
atmosphere in which the same quantity is quoted, and the multiple of 1 MAC to
which the interface rescales it. All three live here for that reason
(`PL-6KNM`, `PL-BQ46`).

§ "Concentrations" states that every model concentration is a dimensionless
partial-pressure-equivalent fraction from 0 through 1. Two other quantities do
not use that convention and cannot use it. A vaporizer dial and a MAC are
quoted in percent of an atmosphere. The agent data files store them that way,
and the interface shows them that way. So one quantity arrives in two forms
that differ by a factor of 100. Every conversion between the two forms is a
place where a correct number can take on the wrong meaning.

**What the types guarantee, and what they do not.** `Fraction` and `Percent`
are `float` subclasses. Each is checked against its range when it is built: 0
through 1 for a fraction, and 0 through 100 for a percent. `MacMultiple` is a
`NewType` over `float`. `mypy` rejects any one of the three where another is
expected, and rejects a bare `float` for any of them. A value built as a
`Fraction` or a `Percent` is proof that its range was checked, so no code that
receives one checks its range again. `core/checked_number.py` decides two
things once for every checked type (`PL-LLMN`). The first is what a value may
be built from: an `int` or a `float`, and nothing else. The second is how a
zero is stored: without a sign. This is the pattern that
`.claude/rules/core-domain.md` § "A quantity with a check of its own is a type,
checked once" describes, and `PL-4R3W` applied it here. Before `PL-4R3W`, both
were `NewType`s, which the interpreter erases, and their ranges were checked by
hand at each of the twelve places where a value entered. Four limits are worth
stating, because each is a way in which the types could be taken to promise
more than they do:

- **Arithmetic erases them.** `Fraction(0.5) * 2.0` and `f + f` are both plain
  `float`, both at run time and under `mypy`. A computed value carries no
  proof, so it is checked again where it is built into the type. That is why
  `AgentUptakeSystem._write_state_vector` builds each fraction that a step
  computes as a `Fraction`, under the name of the compartment that will store
  it. It is also why the governing equations are not annotated with these
  types, and could not usefully be.
- **`mypy` checks `src/` and not `tests/`, and accepts a value typed `Any`.**
  So each place that stores one of these values first calls
  `require_fraction` or `require_percent`. Those functions reject with
  `TypeError` anything not built as the type, a bare `float` included. The
  places are a compartment's setter, the driving fraction that a compartment's
  own closed form takes, `BreathingCircuit` when it is built or set, the
  `BreathingCircuitState` from which a rollback restores it,
  `UptakeEquationSettings`, and the `AgentParameters` into which an agent's
  data file is parsed. Since `PL-1DP1`, each of the two conversions below
  makes the same call. Code that only passes a value onward checks nothing.
- **They cannot catch a wrong magnitude.** `Percent(0.02)` and `Percent(2.0)`
  are 0.02% and 2%, and both are valid percents. What the types catch is a
  *missing conversion*. `mypy` rejects a `Fraction` passed where a `Percent`
  is expected. Since `PL-4R3W`, `require_percent` also rejects it at run
  time, with a message that says to convert it rather than rebuild it.
  Rebuilding it is rejected as well. `mypy` accepts `Percent(fraction)`,
  because a `Fraction` is a `float`. So each constructor rejects a value of
  the other type with `TypeError` and the same advice. Each constructor also
  rejects a value built as any other checked quantity, such as a step, a
  flow, an instant or a count. Its message calls that value a swapped
  argument, not a missed conversion. To recognize such a value, every
  constructor reads the one record of the checked types
  (`core/checked_number.py`, `PL-979Z`). `require_fraction` and
  `require_percent` also reject such a value where a concentration is
  stored (`PL-CX2C`).

  Nothing catches a percent built from a fraction's *value*, that is, from a
  bare `float` that held a fraction. Every fraction is also a valid percent,
  in the band below 1%. That band is below every agent's vaporizer maximum,
  so `require_within_vaporizer_maximum` accepts the value. That is why the
  dial has few writers, and why each of them passes a value that is already
  in percent. `PL-WVSK` measured the band of values that pass as either
  form, when the dial was still stored as a fraction, before `PL-NJPB`.

  The run-time check applies where a concentration is stored or built. Since
  `PL-SWD1`, it also applies at the two conversions below, which the
  formatters are built on. Each conversion rejects a value that is already in
  the form it returns, before its arithmetic runs. Converted again, that
  value would be a hundred times off, yet it would carry the type that is
  meant to prove it was checked. Each conversion also rejects a value built
  as any other checked quantity, as the constructors do. Until `PL-1DP1`, the
  conversions accepted a bare `float` as given. Nobody had built that number
  as either type, so it carried no form that a conversion could reject. For
  the same reason, neither conversion could tell which form the number was
  in. `percent_from_fraction(0.5)` was a `Percent` of 50.0 whether the 0.5
  was a fraction or a 0.5% dial, and `format_percent(0.5)` printed `50.00%`
  for both. So each conversion now checks its argument through
  `require_percent` or `require_fraction`, as every place above does. A bare
  `float` is rejected, and the message names the constructor that should
  build it (project owner, 2026-10-12, ratified, over keeping the number as
  given, which `PL-4R3W` chose). The number that the arithmetic produces is
  checked against its range where the result is built.
- **The type's range is the physical range, so the coupled model's inputs
  stop below its top.** A fraction is checked from 0 through 1, and that
  includes every fraction the model computes. The coupled propagator's
  rounding can carry a computed fraction a little above the largest fraction
  it started from. So a step from a state at 1, or under a 100% dial, could
  round a computed fraction past 1, and the type then refused it. `PL-4R3W`
  measured 1.000000000099652 after 24 h from a 100% dial on 2026-10-04, and
  `PL-9B1M` measured a stepped fraction of 1.0000000000349965 and a drawn one
  of 1.000033 from a full state on 2026-10-26. The type was not widened to
  absorb that excess. Instead, the delivered concentration and the state that
  the stepped system opens from must be at or below `MAXIMUM_INPUT_FRACTION`
  in `core/supported_ranges.py`, 0.99 of the ambient pressure (project owner,
  2026-10-31, ratified, over a fraction check that accepts a value slightly
  above 1). The largest computed excess over that ceiling, measured over
  86 400 one-second steps at every envelope corner, was 1.0e-4 on
  2026-11-21, so no computed fraction from a supported opening comes near 1.
  No shipped vaporizer comes near the ceiling either: the highest maximum is
  desflurane's 18%. The interface checks each plotted trace as a
  `FractionSeries` when the frame is assembled (`app/chart_frame.py`).

**Why one module rather than a convention.** Before `PL-WVSK`, the factor 100
was written out twelve times across six modules. Six of the twelve were on the
path to a displayed clinical value: the readouts, the MAC multiples, the
plotted points, and the delivered-concentration slider in both directions. Two
more quoted a refused dial setting back to the user. `CLAUDE.md` treats the
correct number with the wrong units as a safety failure in its own right, so
twelve hand-written conversions were twelve chances of such a failure.
"""

from __future__ import annotations

import math
import sys
from collections.abc import Iterable
from typing import Final, NewType, Self

from anesthesia_sim.core.checked_number import (
    CheckedQuantity,
    CheckedTuple,
    negative_zero_as_zero,
    require_a_number,
    require_not_another_quantity,
    shown,
)
from anesthesia_sim.core.exceptions import (
    SettingLimit,
    SettingOutsideRange,
    SimulationConfigurationError,
)

PERCENT_PER_UNIT_FRACTION: Final = 100.0
"""The factor between a fraction and a percent, written once.

A percent *is* a fraction of one atmosphere multiplied by a hundred. So this
factor is a definition rather than a measured constant, and it carries no
provenance note.
"""

MAXIMUM_FRACTION: Final = 1.0
"""The highest fraction of one atmosphere that a `Fraction` holds, 1.

A partial pressure cannot exceed the ambient pressure, so a fraction of it is
at most 1. Naming the top of the range as a bound lets `FractionSeries` screen
a whole drawn trace against the same bound that `Fraction` checks one value
against, and lets a test find it with the module's other bounds (`PL-LHCL`).
"""

MAXIMUM_PERCENT: Final = PERCENT_PER_UNIT_FRACTION
"""The highest percent of one atmosphere that a `Percent` holds, 100%.

A fraction of one atmosphere is at most 1, so its percent is at most this
factor. Naming the top of the range as a bound lets a test find it with the
module's other bounds (`PL-LHCL`).
"""

MINIMUM_MAC_PERCENT: Final = PERCENT_PER_UNIT_FRACTION / sys.float_info.max
"""The smallest MAC that 100% can be divided by without overflowing, about 5.6e-307%.

Division rounds monotonically. So 100% divided by a MAC at or above this one
is at most the largest `float`, and 100% divided by the `float` just below it
is infinite. `MacPercent` refuses a MAC below it, because every MAC multiple
shown would then be infinite (`PL-LHCL`). It is a limit of the arithmetic,
far below any real agent's MAC, and not a clinical limit.
"""


class Fraction(float, CheckedQuantity):
    """A dimensionless partial-pressure-equivalent fraction from 0 through 1,
    checked against that range when built.

    This is the model's own convention, and the only form that the governing
    equations in `core/` use. `docs/VERIFICATION.md` § "Concentrations" defines it. It
    compares and computes as the `float` it was built from, and arithmetic on
    it returns a plain `float`, as the module docstring says.

    `name` is the label that an error message gives the value. It is all that a
    user who reads the halted-run notice learns about which value was rejected. Five
    compartments and the circuit each store a fraction. So where more than one
    of them could be the rejected value, the caller supplies the name, such as
    `"alveolar partial_pressure_fraction"`.
    `AgentUptakeSystem._write_state_vector` does this for each compartment it
    writes (`PL-SPN6`). The default name is the type's own word.

    A fraction built from minus zero stores zero, which is the concentration it
    represents, so `format_percent` never prints a fraction with a sign. A
    value that is not an `int` or a `float` is rejected before the range is
    checked (`core/checked_number.py`, `PL-LLMN`). The closed-range test
    rejects NaN without a separate check, because a NaN compares false against
    either bound. The test also compares an `int` beyond the float range
    exactly. When such an `int` is too long to print, the message gives its
    length instead (`shown`).

    Raises:
        TypeError: the value is a `Percent`. That is a missed conversion
            rather than a rejected value, so the message says to convert it,
            as `require_fraction` does. Also raised when the value was built
            as any other checked quantity, such as a step, a flow, an instant
            or a count, which is a swapped argument (`core/checked_number.py`,
            `PL-979Z`). Also raised when the value is not an `int` or a
            `float`, or is a `bool`. Each of these is a programming error in
            the caller.
        SimulationConfigurationError: the value is not finite, or is outside
            0 to 1. The message gives the value under `name`.
    """

    __slots__ = ()

    def __new__(cls, fraction: float, *, name: str = "fraction") -> Fraction:
        if isinstance(fraction, Percent):
            raise _percent_where_a_fraction_belongs(name, fraction)

        require_not_another_quantity(name, fraction, cls)
        require_a_number(name, fraction)

        if not 0.0 <= fraction <= MAXIMUM_FRACTION:
            raise SimulationConfigurationError(
                f"{name} of {shown(fraction)} is outside 0 to 1, the range a fraction of one "
                'atmosphere takes (docs/VERIFICATION.md, "Concentrations")'
            )

        return super().__new__(cls, negative_zero_as_zero(fraction))


FRACTION_TYPES: Final = frozenset({float, Fraction})
"""The types of a fraction that a holder checks by comparing it with the range.

For a plain `float` or a `Fraction` from 0 to 1, building a `Fraction` would
pass and change nothing. So `StateVector` (`core/governing_equations.py`) and
`FractionSeries` compare such a value with the bounds instead. A value of any
other type is handed to `Fraction`, which refuses it with that type's own
message, or accepts an `int` inside the range after comparing it exactly.
"""


def _every_value_compares_inside_the_range(series: tuple[float, ...]) -> bool:
    """Return whether three passes over the whole series prove that every value is checked.

    Each pass runs in C over the whole series, and the three together cost
    about 34 ns a value against the 465 ns of building a `Fraction` for each
    one (measured 2026-12-24 over a trace of 834 points, `PL-1GMV`). The first
    pass compares the values' types with `FRACTION_TYPES`. The second adds the
    values up: a sum that is not a number proves that some value is not finite,
    because one NaN makes the sum NaN, and so do an infinity and its opposite.
    The third pass compares the lowest and the highest value with the range,
    which is reliable only once no NaN is left, because `min` and `max` order a
    NaN by where it falls among the values rather than by its value. An
    infinity that the sum does not catch is outside the range, so the third
    pass refuses it.

    The bounds here are the bounds `Fraction` checks one value against, read
    from `MAXIMUM_FRACTION` and from the zero that a partial pressure cannot
    fall below. A series that fails any pass is handed to `Fraction` value by
    value, so this decides only whether to ask that type, never what the answer
    is.

    Where this returns False, the series holds at least one value that
    `Fraction` checks one by one: a value of a refused type, a value outside
    the range, or an `int`, which `Fraction` compares exactly however large it
    is.
    """

    return (
        set(map(type, series)) <= FRACTION_TYPES
        and not math.isnan(sum(series))
        and (not series or (0.0 <= min(series) and max(series) <= MAXIMUM_FRACTION))
    )


def _refuse_the_first_value(series: tuple[float, ...], name: str) -> None:
    """Build each value as a `Fraction`, so the first refused one raises that type's message.

    A pass over the whole series says that some value failed, not which one.
    This finds it, and it runs only where a pass failed. The name it gives each
    value says which drawn point it is, so a user who reads the halted-run
    notice learns where on the trace the rejected value sits. It returns
    without raising where the only values a pass refused were `int`s inside the
    range, which `Fraction` accepts.
    """

    for index, value in enumerate(series):
        Fraction(value, name=f"{name} at drawn point {index}")


class FractionSeries(tuple[float, ...], CheckedTuple):
    """Every value of one drawn trace, checked once for the whole series.

    Holding one proves that every value in it is finite and inside 0 through
    1, which is what `Fraction` proves for one value. The chart draws one point
    for each column of its plot, so a frame of two compared 24-hour runs draws
    about 800 points in each of seven traces for each run, and it built 27,330
    checked values where it now builds 114 (measured 2026-12-24, `PL-1GMV`).

    The series is checked by `_every_value_compares_inside`, and a series that
    does not pass those passes is refused by `Fraction` itself, value by value.
    So the range, the types it accepts and the wording of each refusal come
    from that one type, and a value refused at a step and the same value
    refused in a frame read the same but for the position.

    A value of minus zero is stored as zero, as `negative_zero_as_zero`
    stores it for every checked quantity, so a formatter cannot print a drawn
    value as `-0.00%`. That runs after the passes above, not before them: it
    returns zero for anything that compares equal to zero, so normalizing
    first would turn a `False`, a `Percent(0.0)` or a `Decimal(0)` into a
    plain zero and accept a series that `Fraction` refuses. A one-hour run
    holds eight zeros in its drawn window and no signed zero, and storing them
    costs 37 us for a trace of 902 points against 2 us for copying it
    (measured 2026-12-24, `PL-1GMV`). Every other value is stored exactly as
    the window gave it.

    A pickle or a copy rebuilds the series through this constructor
    (`CheckedTuple`), so the checks run again on what it loads. The rebuilt
    series takes the default name, because a tuple carries only its values.

    **What it does not promise.** It says nothing about which quantity the
    series is, which run it belongs to or which instants it was read at. The
    frame holds those beside it (`app/chart_frame.py`'s `RunFrame`). An empty
    series is a window that draws nothing, and is allowed.

    Args:
        values: The series, in the order the chart draws it.
        name: What the series is called in an error message, in the form
            `require_a_number` takes, such as
            `"alveolar partial_pressure_fraction"`.

    Raises:
        TypeError: A value is not an `int` or a `float`, is a `bool`, or was
            built as a checked quantity other than a `Fraction`, each of which
            is a programming error in the caller (`core/checked_number.py`).
        SimulationConfigurationError: A value is not finite, or is outside 0
            through 1, the range a fraction of one atmosphere takes. The
            message names the series, the value that failed and its position.
    """

    __slots__ = ()

    def __new__(cls, values: Iterable[float], *, name: str = "fraction series") -> Self:
        given = tuple(values)

        if not _every_value_compares_inside_the_range(given):
            _refuse_the_first_value(given, name)

        return super().__new__(cls, map(negative_zero_as_zero, given))


class Percent(float, CheckedQuantity):
    """A `Percent` stores `Fraction`'s quantity as a percent of one atmosphere,
    from 0 through 100, and is checked against that range when built.

    A vaporizer dial reads in this form, and the agent data files store values
    in it, a MAC among them. No governing equation takes a percent. A MAC is
    stored as a percent because every shipped agent has a MAC below 100%. That
    is a fact about these agents, not a rule. Nitrous oxide's MAC was measured
    at 1.04 atm (Hornbein TF et al., Anesth Analg 1982;61(7):553-556;
    retrieved from PubMed, PMID 7201254, and verified against the abstract
    2026-10-05). `ROADMAP.md` plans that agent with support for more than one
    substance at once, which no release includes yet. Nitrous oxide's MAC is
    already rejected at load (`core/parameters.py`'s `PositivePercent`). The
    chart builds the top of its axis, three MACs, as a `Percent`
    (`app/chart_frame.py`'s `assemble_chart_frame`), so it rejects any agent
    whose MAC is above 33.3%. A dial's real limit is the vaporizer maximum of
    the agent in use. That limit is not this type's range but a relation
    between two percents, and it is checked where both are stored
    (`core/validation.py`'s `require_within_vaporizer_maximum`). A percent
    compares and computes as the `float` it was built from, and arithmetic on
    it returns a plain `float`.

    `name` labels the value in an error message, as it does for `Fraction`. A
    percent also stores minus zero as zero, and rejects a value that is not a
    number, as `Fraction` does.

    Raises:
        TypeError: the value is a `Fraction`, for the reason that `Fraction`
            gives about a `Percent`. Also raised when the value was built as
            any other checked quantity, which is a swapped argument, as
            `Fraction` says. Also raised when the value is not an `int` or a
            `float`, or is a `bool`.
        SimulationConfigurationError: the value is not finite, or is outside
            0 to 100. The message gives the value under `name`.
    """

    __slots__ = ()

    def __new__(cls, percent: float, *, name: str = "percent") -> Self:
        if isinstance(percent, Fraction):
            raise _fraction_where_a_percent_belongs(name, percent)

        require_not_another_quantity(name, percent, cls)
        require_a_number(name, percent)

        if not 0.0 <= percent <= MAXIMUM_PERCENT:
            raise SettingOutsideRange(
                f"{name} of {shown(percent)} is outside 0 to 100, the range a percent of one "
                'atmosphere takes (docs/VERIFICATION.md, "Concentrations")',
                quantity=name,
                requested=percent,
                lowest=0.0,
                highest=MAXIMUM_PERCENT,
                limit=SettingLimit.PERCENT,
            )

        return super().__new__(cls, negative_zero_as_zero(percent))


class MacPercent(Percent):
    """An agent's 1 MAC as a percent of one atmosphere, held as a `Percent` that is above zero.

    Every MAC multiple the interface shows is divided by the MAC. The MAC is
    also the number in the `1 MAC = x%` reference beside the chart. A MAC of
    zero would leave every multiple undefined. So the check that a MAC is
    above zero is made once, when one of these is built. A MAC so small that
    100%, the largest percent a fraction converts to, divided by it is
    larger than any `float` is refused too (`MINIMUM_MAC_PERCENT`), because
    every multiple shown would then be infinite. The check sets no other
    lower bound. A MAC far
    smaller than any real agent's, such as 0.001%, still prints as
    `= <0.01%` in the reference line. The shipped MACs at
    age 40 are 1.17% to 6.6%. `AgentParameters` holds the agent's MAC at
    age 40 as a `MacPercent`, `core/mac.py`'s `PatientMac` holds the MAC a
    run divides by as one, and each
    formatter in `app/formatting.py` that divides by a MAC takes one
    (`PL-F9TC`). Before that, `AgentParameters` refused a zero MAC through
    `require_positive_finite`, and `app/formatting.py` tested
    `mac_percent > 0` again in five functions.

    It is built from a number, as `Percent` is. It refuses a value already
    built as a `Percent`, as every checked type refuses a value built as
    another type. A dial setting and a MAC are both percents, and neither
    should pass for the other unnoticed. The upper end of the range is
    `Percent`'s 100%, which `Percent` says is an instance rather than a rule.

    Raises:
        TypeError: for the reasons `Percent` gives, or the value was built as
            a `Percent`.
        SimulationConfigurationError: for the reasons `Percent` gives, or the
            value is zero, or it is so small that 100% divided by it is not
            finite. The message gives the value under `name`.
    """

    __slots__ = ()

    def __new__(cls, percent: float, *, name: str = "mac_percent") -> Self:
        built = super().__new__(cls, percent, name=name)

        if built == 0.0:
            raise SimulationConfigurationError(
                f"{name} of {shown(built)} is not a MAC: a MAC is above 0%, because every "
                "MAC multiple shown divides by it"
            )

        if built < MINIMUM_MAC_PERCENT:
            raise SimulationConfigurationError(
                f"{name} of {shown(built)} is too small to be a MAC: 100% divided by it is "
                "larger than any number the simulator holds, so every MAC multiple shown "
                "would be infinite. Check the MAC in the agent's data file, which is stated in "
                "percent of one atmosphere"
            )

        return built


MacMultiple = NewType("MacMultiple", float)
"""The same quantity measured against the running agent's 1 MAC instead of an atmosphere.

`docs/MODEL.md` § "MAC multiples" defines it as $`100F/\\mathrm{MAC}_\\%`$, and
`docs/INTERFACE.md` § "MAC multiples as a display unit" states what the quotient
does and does not
assert. It is dimensionless like `Fraction`, but it is **not** a `Fraction`. A
`Fraction` is a share of an atmosphere, and a `MacMultiple` is a multiple of a
per-agent divisor. The two are small numbers of the same magnitude, so neither
looks wrong in place of the other. Sevoflurane at 1 MAC is `Fraction(0.02)`,
while its MAC-awake is `MacMultiple(0.34)`. A MAC-awake band drawn at 0.02 of
MAC instead of 0.34 is a clinical reference in the wrong place, with nothing on
screen to say so (`PL-BQ46`).

It has no upper bound, deliberately, because a compartment may sit above 1 MAC.
The one value that is bounded is `MacAwakeReference.fraction_of_mac`, which
must stay below 1 MAC. `MacAwakeReference` enforces that bound whenever a
record is built, and so does the loader when it reads a data file. This type
checks nothing. That is why `MacMultiple` stays a
`NewType` while `Fraction` and `Percent` became checked types (`PL-4R3W`). A
type built through a range check needs a range. This one has only a lower
bound, which no computation that produces it can cross. There is one type
rather than two because a ratio to MAC and a multiple of MAC are the same kind
of quantity, differing only in range. A second `NewType` for a range would be
the duplication that this one exists to remove.

Nothing in `core/` computes one. `app/formatting.py`'s `mac_multiple()` does
all of the arithmetic. The type lives here because `core/parameters.py`
*stores* one, and because this module declares the forms of one concentration.
"""


def _percent_where_a_fraction_belongs(name: str, percent: Percent) -> TypeError:
    """Return the error for a `Percent` passed where a `Fraction` belongs.

    It is written once for the two places that raise it: `require_fraction`,
    when it is passed a percent, and `Fraction`, when it is asked to rebuild
    one.
    """

    return TypeError(
        f"{name} of {percent!r} is a Percent, not a Fraction: convert it with "
        "fraction_from_percent, since a Fraction built from a percent's value holds a "
        "concentration a hundred times too large"
    )


def _fraction_where_a_percent_belongs(name: str, fraction: Fraction) -> TypeError:
    """Return the error for a `Fraction` passed where a `Percent` belongs.

    It mirrors `_percent_where_a_fraction_belongs`, for `require_percent` and `Percent`.
    """

    return TypeError(
        f"{name} of {fraction!r} is a Fraction, not a Percent: convert it with "
        "percent_from_fraction, since a Percent built from a fraction's value holds a "
        "concentration a hundred times too small"
    )


def require_fraction_series(name: str, series: object) -> None:
    """Require a drawn trace that was built as a `FractionSeries`, and so checked.

    This is the runtime half of the type, for the callers that `mypy` does not
    check, as `require_state_vector` explains
    (`core/governing_equations.py`). The chart's frame runs it on each trace it
    holds, so a frame built from plain tuples is refused where it is built
    rather than where a trace is drawn (`app/chart_frame.py`, `PL-7DJK`).

    Raises:
        TypeError: `series` is not a `FractionSeries`, a tuple of the same
            numbers included.
    """

    if isinstance(series, FractionSeries):
        return

    raise TypeError(
        f"{name} is a {type(series).__name__}, not a FractionSeries: a frame reads each trace "
        "from the drawn window, and FractionSeries(...) builds one, which checks the whole "
        "trace once (core/concentration.py)"
    )


def require_fraction(name: str, fraction: object) -> None:
    """Require a value that was built as a `Fraction`, and so checked.

    This is the run-time half of the type, for callers that `mypy` does not
    check: a test, a notebook, or a value typed `Any`. It checks the type and
    not the range, because the constructor has already checked the range. It
    runs wherever a fraction is stored: in each compartment's setter, on the
    driving fraction that a compartment's own closed form takes, in
    `BreathingCircuit` when it is built or set, and in the
    `BreathingCircuitState` from which a rollback restores it. Since `PL-1DP1`
    it also runs in `percent_from_fraction`, where the display reads a
    fraction. So a bare `float` is rejected once, before anything changes.
    Until `PL-4R3W`, a range check with the same name in `core/validation.py`
    ran at each of those places, so the same range was checked again at every
    one. This type check replaced it.

    The error message names a `Percent` as one, and says to convert it rather
    than rebuild it. A `Fraction` built from a percent's value would hold a
    concentration a hundred times too large. That is the missing conversion
    that this module's types exist to reject, and `Fraction` rejects the
    rebuild with the same message. `require_not_another_quantity`, which
    `Fraction` also calls, names a value built as any other checked quantity,
    such as a step, a flow, an instant or a count, and gives no advice
    (`core/checked_number.py`). Until `PL-CX2C`, a step of 0.05 s,
    then a checked type of its own, was told to build `Fraction(...)` from
    itself when passed in as a fraction. That rebuild would have stored a
    step's value as a concentration. The value is
    printed through `shown`, so a bare `int` too long for `repr` is named by
    its length instead of escaping as a `ValueError`.

    Args:
        name: What the value is at the place where it is passed in, for the
            message. Whether a fraction is the alveolar or the venous one
            depends on where it is stored, not on its type, so the caller
            supplies the name.
        fraction: The value that was passed in.

    Raises:
        TypeError: `fraction` is not a `Fraction`. That includes a bare
            `float`, whatever its value. This is a programming error in the
            caller rather than a rejected setting, so it is not an
            `AnesthesiaSimulationError` (`core/exceptions.py`).
    """

    if isinstance(fraction, Fraction):
        return

    if isinstance(fraction, Percent):
        raise _percent_where_a_fraction_belongs(name, fraction)

    require_not_another_quantity(name, fraction, Fraction)

    raise TypeError(
        f"{name} of {shown(fraction)} was not built as Fraction, it is "
        f"{type(fraction).__name__}: build it as Fraction(...) where it is computed, which "
        'checks it against 0 to 1 once (docs/VERIFICATION.md, "Concentrations")'
    )


def require_percent(name: str, percent: object) -> None:
    """Require a value that was built as a `Percent`, and so checked.

    This is the run-time half of the type, as `require_fraction` is for a
    fraction. It runs wherever a percent is stored: in `BreathingCircuit` when
    it is built or set, in `UptakeEquationSettings`, and in the
    `AgentParameters` that store an agent's MAC and vaporizer maximum. Since
    `PL-1DP1` it also runs in `fraction_from_percent`, where the governing
    equations read the dial. It is the one check that rejects a fraction
    reaching the dial at run time, and not only under `mypy`.

    The error message names a `Fraction` as one, and says to convert it rather
    than rebuild it. A `Percent` built from a fraction's value would hold a
    concentration a hundred times too small. It would also be below every
    agent's vaporizer maximum, so no later check would reject it. `Percent`
    rejects the rebuild with the same message. Since `PL-CX2C`, any other
    checked quantity is named as a swapped argument, as `require_fraction`
    describes. Before then, a `FreshGasFlow(2.0)` passed in as the dial was
    told to build `Percent(...)` from it.

    Args:
        name: What the value is at the place where it is passed in, such as
            the dial or its maximum, for the message.
        percent: The value that was passed in.

    Raises:
        TypeError: `percent` is not a `Percent`, for the reason that
            `require_fraction` gives. That includes a bare `float`, whatever
            its value.
    """

    if isinstance(percent, Percent):
        return

    if isinstance(percent, Fraction):
        raise _fraction_where_a_percent_belongs(name, percent)

    require_not_another_quantity(name, percent, Percent)

    raise TypeError(
        f"{name} of {shown(percent)} was not built as Percent, it is "
        f"{type(percent).__name__}: build it as Percent(...) where it is set, which checks "
        'it against 0 to 100 once (docs/VERIFICATION.md, "Concentrations")'
    )


def require_mac_percent(name: str, mac_percent: object) -> None:
    """Require a value that was built as a `MacPercent`, and so checked.

    This is the runtime half of the type, as `require_percent` is for a
    percent. It runs where a MAC is held, in `AgentParameters`. It also runs
    where a MAC is used as a divisor, in the formatters of
    `app/formatting.py` (`PL-F9TC`).

    Args:
        name: What the value is where it is handed in, for the message.
        mac_percent: What was handed in.

    Raises:
        TypeError: `mac_percent` is not a `MacPercent`. That includes a bare
            `float` and a `Percent`, whatever its value, because neither was
            checked as a MAC.
    """

    if isinstance(mac_percent, MacPercent):
        return

    if isinstance(mac_percent, Fraction):
        raise _fraction_where_a_percent_belongs(name, mac_percent)

    if not isinstance(mac_percent, Percent):
        require_not_another_quantity(name, mac_percent, MacPercent)

    raise TypeError(
        f"{name} of {shown(mac_percent)} was not built as MacPercent, it is "
        f"{type(mac_percent).__name__}: build it as MacPercent(...) where the agent's MAC "
        "is read, which checks once that it is above 0% and at most 100%"
    )


def fraction_from_percent(percent: Percent) -> Fraction:
    """Convert a percent of one atmosphere to the model's fraction.

    It does not check the range. The percent's range was checked when the
    percent was built. The quotient is built as a `Fraction`, which cannot
    reject it. Division rounds monotonically and 100 divided by the factor
    gives exactly 1, so a percent from 0 through 100 gives a fraction from 0
    through 1 (`PL-4R3W` measured a million of them). The argument is checked
    before the arithmetic runs, because after the division `Fraction` sees only
    the plain `float` that the division produced, and accepts it. A `Fraction`
    is rejected first, with its own advice. It is already the form that this
    function returns, so dividing it would store a concentration a hundred
    times too small, under the type that is meant to prove it was checked.
    `fraction_from_percent(Fraction(0.5))` was a `Fraction` of 0.005
    (`PL-SWD1`). Here converting is itself the error, so the remedy that
    `require_percent` gives, to convert, does not apply. Every other check is `require_percent`'s,
    made here as it is wherever a percent is stored (`PL-1DP1`). A value built
    as any other checked quantity is named as a swapped argument
    (`core/checked_number.py`, `PL-979Z`). A value never built as a `Percent`,
    such as a bare `float`, a `bool` or a `str`, is told to build one where its
    form is known. That is where it is checked as a number and against its
    range. Until `PL-1DP1`, a bare `float` was accepted as given, as the module
    docstring records. Until `PL-LLMN`, `True` divided by a hundred was a
    fraction of 0.01.

    Raises:
        TypeError: `percent` is a `Fraction`, and the message says to use it
            as the fraction it is. Also raised when `percent` is anything else
            not built as a `Percent`, which is rejected as `require_percent`
            rejects it. That includes a bare `float`, whatever its value.
    """

    if isinstance(percent, Fraction):
        raise TypeError(
            f"percent of {percent!r} is already a Fraction, not a Percent to convert: dividing "
            "it by a hundred would hold a concentration a hundred times too small, so use it as "
            "the Fraction it is (core/concentration.py)"
        )

    require_percent("percent", percent)

    return Fraction(percent / PERCENT_PER_UNIT_FRACTION)


def percents_from_fraction_series(series: FractionSeries) -> tuple[float, ...]:
    """Convert a whole drawn series to percents of one atmosphere, by one factor.

    This is the series form of `percent_from_fraction`, and it reads the same
    factor. The result cannot hold a value outside a percent's range, and no
    check here says so: every value of a `FractionSeries` is inside 0 through
    1, multiplication rounds monotonically, and 1 gives exactly 100, so the
    argument's type proves for the whole trace what a `Percent` would check for
    each value. A checked tuple of percents would therefore add a check that
    cannot refuse anything, and the chart converts 12 traces of about 810
    points for each frame, so it would be paid 12 times a frame at about 31 us
    a trace (measured 2026-12-24, `PL-1GMV`).

    Args:
        series: The values to convert, checked when the series was built.

    Returns:
        One percent for each value, in the same order.

    Raises:
        TypeError: `series` was not built as a `FractionSeries`, so nothing has
            proved that its values are fractions of one atmosphere. Without
            that check a trace of percents would be returned from whatever was
            passed, a hundredfold out and outside the range a percent takes.
    """

    require_fraction_series("series", series)

    return tuple(value * PERCENT_PER_UNIT_FRACTION for value in series)


def percent_from_fraction(fraction: Fraction) -> Percent:
    """Convert the model's fraction to a percent of one atmosphere.

    This is the display direction. The pair is not one function with a flag,
    because a reader has to be able to see which way a call converts.

    The product is built as a `Percent`. For a `Fraction` argument, that
    constructor cannot reject the product, because multiplication rounds
    monotonically and 1 gives exactly 100. The argument is checked before the arithmetic runs, in
    the order that `fraction_from_percent` uses. First, a `Percent` is
    rejected. It is already the form that this function returns, so
    multiplying it would store a concentration a hundred times too large.
    `percent_from_fraction(Percent(0.5))` was a `Percent` of 50.0, which showed
    a 0.5% dial as 50% (`PL-SWD1`). Then come `require_fraction`'s checks, as at
    every place where a fraction is stored (`PL-1DP1`). They reject a value
    built as any other checked quantity (`PL-979Z`). They also reject a value
    never built as a `Fraction`, a bare `float` included, and tell the caller
    to build one where the value is computed. Until `PL-1DP1`, a bare `float`
    was accepted as given. So `percent_from_fraction(0.5)` was a `Percent` of
    50.0 whether the 0.5 was a fraction or a 0.5% dial. Only an impossible
    value, a negative one from a caller that `mypy` does not check, was
    rejected, by the range check where the product was built (`PL-4R3W`).
    Until `PL-LLMN`, `True` times a hundred was a percent of 100, inside the
    range, and `format_percent(True)` printed `100.00%`. A number of unknown
    form is now rejected in the same way, before anything is built on it. No
    `Fraction` holds an impossible value, and a number that was never built as
    one proves nothing about what it is.

    Raises:
        TypeError: `fraction` is a `Percent`, and the message says to use it
            as the percent it is. Also raised when `fraction` is anything else
            not built as a `Fraction`, which is rejected as `require_fraction`
            rejects it. That includes a bare `float`, whatever its value.
    """

    if isinstance(fraction, Percent):
        raise TypeError(
            f"fraction of {fraction!r} is already a Percent, not a Fraction to convert: "
            "multiplying it by a hundred would hold a concentration a hundred times too large, "
            "so use it as the Percent it is (core/concentration.py)"
        )

    require_fraction("fraction", fraction)

    return Percent(fraction * PERCENT_PER_UNIT_FRACTION)
