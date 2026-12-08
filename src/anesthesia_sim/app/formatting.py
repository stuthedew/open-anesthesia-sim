"""Render modeled values as the strings the interface displays.

This module is pure formatting and imports no interface toolkit. Every function
here takes a number that the model produced and returns the text that a user
sees. Nothing in this module builds a control, reads simulation state, or
performs a physiological calculation.

Rounding for display has to be readable, citable and testable without loading
the whole dashboard, so it has a module of its own. That need follows from
`CLAUDE.md`, which treats presentation correctness as part of the safety
standard and requires a displayed value to be traceable to the transformations
that produced it. This rounding is the last of those transformations.
`tests/unit/test_formatting.py` tests it.

`docs/INTERFACE.md` § "Displayed precision" derives how many digits of a
concentration are worth showing, from what keeps every compartment legible.
This module applies the result and deliberately does not restate the
derivation's figures. They were once restated at four places in this package,
and all four went stale together when the solver changed (`PL-X9KD`). Citing
the section leaves the next re-derivation only one place to update.

The displayed resolution is a property of the display alone. Everything
upstream carries full binary64 precision: the compartment states, every
integration step, and every state of the `DrawnWindow` that the chart is drawn
from. The rounding happens exactly once, here.

Two of the decimal counts in this module do more than set the display, and
their comments say so.
`CONCENTRATION_DISPLAY_DECIMALS` and `FLOW_DISPLAY_DECIMALS` set the slider
steps, so they decide which settings can reach the model. The concentration
resolution also sets the smallest inspired fraction from which an F_A/F_I ratio
is formed. So a finer count changes the model's inputs, not only the displayed
text.

The precision of an agent amount depends on its unit as well as on the amount
(`PL-0S0V`). The same amount shown in liters of vapor and in milliliters of
liquid needs two derivations, one for each unit. So
`AGENT_AMOUNT_DISPLAY_PRECISION` holds one entry for each pair of amount and
unit, and formatting an amount in a unit with no entry is refused.

The module has two display units and one resolution. A compartment's partial
pressure is shown as a percent of one atmosphere and as a multiple of 1 MAC of
the agent in use. The MAC multiple is the unit that clinicians reason in, and
the only one that means the same thing when the agent changes. It is the percent
divided by a per-agent constant, so `MAC_DISPLAY_DECIMALS` is *derived* from
`CONCENTRATION_DISPLAY_RESOLUTION_PERCENT` rather than chosen separately. A
re-derived percent resolution therefore carries through to the MAC readout
without a second derivation. `docs/INTERFACE.md` § "MAC multiples as a display
unit" states what that division does and does not assert. A MAC multiple is a
statement about a partial pressure, never about a depth of anesthesia. The divisor is a tier-3
parameter, and the interface displays its provenance.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import ROUND_HALF_EVEN, Decimal
from enum import Enum
from math import floor, isfinite, ulp
from types import MappingProxyType
from typing import Final

from anesthesia_sim.app.currency_code import is_currency_code, minor_unit_decimals
from anesthesia_sim.app.display_units import DisplayUnit
from anesthesia_sim.app_metadata import APP_BUILD_VERSION, APP_VERSION_IS_KNOWN
from anesthesia_sim.core.concentration import (
    PERCENT_PER_UNIT_FRACTION,
    Fraction,
    MacMultiple,
    MacPercent,
    Percent,
    percent_from_fraction,
    require_mac_percent,
)
from anesthesia_sim.core.parameters import mac_awake_band_fractions
from anesthesia_sim.core.rounding import WHOLE_COUNT_TOLERANCE
from anesthesia_sim.core.supported_ranges import MAXIMUM_ELAPSED_SIMULATION_TIME_S
from anesthesia_sim.core.units import MILLILITRES_PER_LITRE, SECONDS_PER_HOUR, SECONDS_PER_MINUTE

__all__ = [
    "AGENT_AMOUNT_DISPLAY_PRECISION",
    "PRICE_PER_LIQUID_ML_SIGNIFICANT_FIGURES",
    "COMPARTMENT_SHARE_DECIMALS",
    "CHART_AXIS_TOP_MAC",
    "ChartCeiling",
    "CONCENTRATION_DISPLAY_DECIMALS",
    "CONCENTRATION_DISPLAY_RESOLUTION_PERCENT",
    "DECIMAL_BASE",
    "AgentAmount",
    "AGENT_AMOUNT_UNIT_DISPLAY",
    "AgentAmountUnit",
    "AgentAmountPrecision",
    "FLOW_DISPLAY_DECIMALS",
    "MAC_AXIS_STEP_LADDER_MAC",
    "MAC_DISPLAY_DECIMALS",
    "MAC_DISPLAY_RESOLUTION_MAC",
    "MAC_UNIT_SUFFIX",
    "MAX_MAC_AXIS_INTERVALS",
    "WASH_IN_DISPLAY_DECIMALS",
    "agent_amount_display_precision",
    "chart_axis_top_percent",
    "cost_is_exact_to_its_minor_unit",
    "format_agent_cost",
    "format_agent_residual",
    "format_agent_volume",
    "format_delivered_agent",
    "format_delivered_playback_rate",
    "format_branch_discard_warning",
    "format_case_discard_warning",
    "format_compartment_amount",
    "format_compartment_share",
    "format_chart_time_label",
    "format_delivered_label",
    "VAPORIZER_LABEL",
    "format_elapsed",
    "entered_figure",
    "format_entered_figure",
    "format_flow",
    "format_mac_awake_reference",
    "format_mac_multiple",
    "format_mac_reference",
    "format_percent",
    "reaches_concentration_display_resolution",
    "format_playback_rate",
    "format_price_per_liquid_ml",
    "reference_percent_digits",
    "format_subtitle",
    "format_time_base",
    "format_wash_in_ratio",
    "mac_awake_band_percent",
    "mac_axis_ticks",
    "mac_multiple",
    "render_mac_multiple",
]

# Every displayed resolution is a power of this base. A value shown to `n`
# decimals has a resolution of `DECIMAL_BASE**-n`. A slider that steps at that
# resolution counts its position in those steps
# (`dashboard_frame.slider_position`).
DECIMAL_BASE: Final = 10.0

# Displayed resolution for every modeled concentration and relative partial
# pressure, and for the delivered-agent setting shown beside its slider.
#
# **Legibility sets the count.** `docs/INTERFACE.md` § "Displayed precision"
# shows that the equation solver does not limit it, and that the spread of the
# partition coefficients between patients does not set it either (project
# owner, 2026-11-14, `PL-W51N`). That spread is stated there as a limitation on
# reading a value as a patient's. Two decimals is the coarsest count that keeps
# every compartment's wash-in visible: at one decimal, fat and muscle show a
# flat `0.0%` for minutes to an hour, which erases the uptake that the
# simulator exists to show. Ruling out one decimal is the project owner's
# teaching judgment (PL-040, re-affirmed 2026-09-03 under `PL-88GQ`), not a
# numerical limit.
#
# So moving this count is the owner's decision, and the documented reasoning
# changes with it. The move would need no re-derivation in `core/`, because no
# model-side bound is computed from this count. The figures behind the choice
# are in that section and are deliberately not restated here.
#
# **This count also sets two things outside the display** (`PL-0S0V`). It sets
# the delivered dial's slider step, through `ParameterControl.decimals`, so it
# decides which dial settings can reach the model. And `app/wash_in.py` derives
# `WASH_IN_DENOMINATOR_FLOOR_FRACTION` from the resolution below. That constant
# is the smallest inspired fraction from which an F_A/F_I ratio may be formed.
# One more decimal moves that floor down by a factor of ten.
CONCENTRATION_DISPLAY_DECIMALS: Final = 2
# Smallest percentage-point difference the concentration readouts resolve.
CONCENTRATION_DISPLAY_RESOLUTION_PERCENT: Final = DECIMAL_BASE**-CONCENTRATION_DISPLAY_DECIMALS

# Decimals shown on a flow readout and on the flow sliders' drag labels.
#
# **A choice, and revisable** (`PL-88GQ`). No model bound sets it. A flow is a
# setting that the user dialed, not a modeled output being rounded. One
# decimal is used because flowmeters are read at that resolution, so the number
# on screen matches what the same setting looks like on a machine. Changing it
# re-derives nothing in `core/`.
#
# **It is not display-only.** `ParameterControl.decimals` in
# `app/dashboard_frame.py` reads it to set each flow slider's step, so it also
# sets which flows a user can apply to the model (`PL-25KS`). A second decimal
# would make 0.05 L/min steps reachable inputs. `CONCENTRATION_DISPLAY_DECIMALS`
# sets the delivered dial's step the same way.
FLOW_DISPLAY_DECIMALS: Final = 1


class AgentAmount(Enum):
    """Identifies the agent amount that a displayed precision was derived for.

    A precision is derived for an amount *in a unit*, not for the amount
    alone (`PL-0S0V`). So this enum is the first half of the key of
    `AGENT_AMOUNT_DISPLAY_PRECISION`, and `AgentAmountUnit` is the second.
    The three totals are separate members because one unit can suit one
    total and not another. For example, the stored total comes out too high
    when it is converted to liquid (`docs/MODEL.md` § "Units and symbols"),
    but the delivered and exhausted agent convert exactly.

    Attributes:
        DELIVERED: The agent a run has delivered. The accounting panel and the
            agent cost View show it.
        EXHAUSTED: The agent that has left the circuit through the exhaust
            during a run. The accounting panel shows it.
        STORED: The agent a run holds in the circuit and the body. The
            accounting panel shows it.
        COMPARTMENT: One compartment's amount, which the compartment schematic
            labels. `docs/INTERFACE.md` § "Displayed precision" derives a precision
            of two significant figures for it (`PL-2881`). A count of decimals
            cannot express that precision, so this amount has no entry in the
            table of decimal counts. `format_compartment_amount` shows it in
            milliliters of vapor, the only unit for which its precision was
            derived (`PL-RNYV`).
    """

    DELIVERED = "delivered total"
    EXHAUSTED = "exhausted total"
    STORED = "stored total"
    COMPARTMENT = "compartment's amount"


class AgentAmountUnit(Enum):
    """The unit that an agent amount is shown in, used as a key of the precision table.

    A member identifies a unit but does not say how the unit is written. Its
    value is the word the preferences file stores for the unit, so it stays as
    it is when a spelling on screen changes (`AGENT_AMOUNT_UNIT_DISPLAY` gives
    the spellings).
    `docs/INTERFACE.md` § "The compartment schematic: what its heights, amounts
    and share bar assert" sets the spellings "mL vapor" and
    "mL of liquid". A spelling is added to `DisplayUnit` by the first View
    that prints it. Each member's name says whether it measures vapor or
    liquid. About 183 mL of sevoflurane vapor come from 1 mL of liquid, so a
    bare "mL" cannot say which is meant.

    Attributes:
        LITRES_OF_VAPOUR: Liters of pure agent vapor at the model's reference
            condition (`docs/MODEL.md` § "Agent amount").
        MILLILITRES_OF_LIQUID: Milliliters of the liquid agent that the vapor
            came from, converted with `AgentParameters.vapour_volume_per_liquid_volume`.
        MILLILITRES_OF_VAPOUR: Milliliters of pure agent vapor at the same
            reference condition.
    """

    LITRES_OF_VAPOUR = "litres of vapour"
    MILLILITRES_OF_LIQUID = "millilitres of liquid"
    MILLILITRES_OF_VAPOUR = "millilitres of vapour"


# How each agent amount unit is written on screen, taken from its `DisplayUnit`
# member. Every member names vapor or liquid, so no amount is printed with a
# bare "mL" or "L" beside it (`docs/INTERFACE.md` § "The compartment schematic: what
# its heights, amounts and share bar assert"). It is defined here, before the
# precision table, because a refusal of a unit with no derived precision names
# the unit by this spelling, and that refusal can fire while the module loads.
AGENT_AMOUNT_UNIT_DISPLAY: Final[Mapping[AgentAmountUnit, DisplayUnit]] = MappingProxyType(
    {
        AgentAmountUnit.LITRES_OF_VAPOUR: DisplayUnit.AGENT_VAPOUR_LITRES,
        AgentAmountUnit.MILLILITRES_OF_LIQUID: DisplayUnit.AGENT_LIQUID_MILLILITRES,
        AgentAmountUnit.MILLILITRES_OF_VAPOUR: DisplayUnit.AGENT_VAPOUR_MILLILITRES,
    }
)


# Each entry below is the finest number of decimals that `docs/INTERFACE.md`
# § "Displayed precision" derives for one agent amount in one unit. That section
# holds the figures behind each count.
#
# - A run total in liters of vapor has one decimal (`PL-TG60`). After 24 h at
#   1 MAC with the reference flows, one step is a sixth to a seventh of the
#   shift that one SD of the muscle coefficient causes, and at each agent's
#   dial maximum a twenty-first to a twenty-eighth (`PL-0P3F`). That spread
#   between patients does not set the step (project owner, 2026-11-14,
#   `PL-W51N`). All three totals use one decimal, so the accounting panel
#   shows them on one scale.
# - The delivered total in milliliters of liquid has no decimals (project
#   owner, 2026-11-04, ratified, over keeping a tenth of a milliliter and over
#   four significant figures, `PL-SP6H`). Its only uncertainty is the measured
#   density's, which grows with the total. At the largest supported total, a
#   step of 1 mL is about 0.3 SD, and 0.1 mL would be about a thirtieth.
# - The exhausted total in milliliters of liquid has no decimals. One step of
#   the liter display, 0.1 L of vapor, is about half a milliliter of liquid
#   for every shipped agent. 1 mL is the finest power of ten that is no finer
#   than that step. So the liter and milliliter displays claim the same
#   resolution for the same amount.
#
# A pair of amount and unit with no entry has no derivation behind it, so it is
# refused rather than shown at a default precision. The stored total has no
# liquid entry, because converting the stored total to liquid gives a figure
# too high by a fixed fraction (`docs/MODEL.md` § "Units and symbols"). That
# error grows with the store, and `docs/INTERFACE.md` § "Agent amounts in
# milliliters, and the cost" gives the size of store at which it passes 1 mL.
# A compartment's amount has no entry, because `PL-2881` derived a precision of
# two significant figures for it, not a count of decimals.
# `format_compartment_amount` applies that precision instead. Money has no entry
# here, because a cost is shown to its currency's minor unit, which
# `format_agent_cost` reads (`PL-7R8S`).
_RUN_TOTAL_LITRE_DECIMALS: Final = 1
_FINEST_DERIVED_DECIMALS: Final[Mapping[tuple[AgentAmount, AgentAmountUnit], int]] = (
    MappingProxyType(
        {
            **{
                (total, AgentAmountUnit.LITRES_OF_VAPOUR): _RUN_TOTAL_LITRE_DECIMALS
                for total in (AgentAmount.DELIVERED, AgentAmount.EXHAUSTED, AgentAmount.STORED)
            },
            (AgentAmount.DELIVERED, AgentAmountUnit.MILLILITRES_OF_LIQUID): 0,
            (AgentAmount.EXHAUSTED, AgentAmountUnit.MILLILITRES_OF_LIQUID): 0,
        }
    )
)


def _finest_derived_decimals(amount: AgentAmount, unit: AgentAmountUnit) -> int:
    """Return the finest count derived for an amount in a unit, or refuse the pair."""

    try:
        return _FINEST_DERIVED_DECIMALS[(amount, unit)]
    except KeyError:
        raise ValueError(
            f"No displayed precision is derived for a {amount.value} in "
            f"{AGENT_AMOUNT_UNIT_DISPLAY[unit].recorded}. "
            "Derive one in the section 'Displayed precision' of docs/INTERFACE.md and add it to "
            "app/formatting.py before showing this amount in this unit."
        ) from None


@dataclass(frozen=True)
class AgentAmountPrecision:
    """The decimal count an agent amount is shown at, checked against its derivation.

    The derived count is an upper bound only (`PL-0S0V`). Showing fewer
    decimals than the derivation admits loses detail but claims nothing false.
    Showing more claims a resolution that the model's parameters or its
    conversion factors do not support. So a finer count is refused when the
    precision is built, rather than clamped to the bound. The bound is read
    from the derivation for the amount and unit, never passed in by the
    caller. So if a user is ever allowed to set a precision, building it
    through this type will still stop it from being finer than the derivation.

    Attributes:
        amount: Which agent amount is shown.
        unit: The unit it is shown in.
        decimals: The number of decimals shown.

    Raises:
        ValueError: If no precision is derived for the amount in the unit, if
            `decimals` is not a whole number of 0 or more, or if it is finer
            than the derived count.
    """

    amount: AgentAmount
    unit: AgentAmountUnit
    decimals: int

    def __post_init__(self) -> None:
        finest = _finest_derived_decimals(self.amount, self.unit)

        if (
            isinstance(self.decimals, bool)
            or not isinstance(self.decimals, int)
            or self.decimals < 0
        ):
            raise ValueError(
                f"A displayed precision must be a whole number of decimals of 0 or more, "
                f"not {self.decimals!r}."
            )

        if self.decimals > finest:
            raise ValueError(
                f"{self.decimals} decimals is finer than the {finest} that docs/INTERFACE.md "
                f"section 'Displayed precision' derives for the {self.amount.value} in "
                f"{AGENT_AMOUNT_UNIT_DISPLAY[self.unit].recorded}. A finer count would claim a "
                "resolution the model does "
                "not support, so it is refused."
            )

    @property
    def finest_decimals(self) -> int:
        """Return the finest count derived for this amount in this unit."""

        return _finest_derived_decimals(self.amount, self.unit)

    @property
    def resolution(self) -> float:
        """Return the smallest difference that this count of decimals resolves."""

        return DECIMAL_BASE**-self.decimals


# The precision each agent amount is shown at, in each unit it has a
# derivation for. Every one is shown at the finest count derived for it.
AGENT_AMOUNT_DISPLAY_PRECISION: Final[
    Mapping[tuple[AgentAmount, AgentAmountUnit], AgentAmountPrecision]
] = MappingProxyType(
    {
        (amount, unit): AgentAmountPrecision(amount, unit, finest)
        for (amount, unit), finest in _FINEST_DERIVED_DECIMALS.items()
    }
)


def agent_amount_display_precision(
    amount: AgentAmount, unit: AgentAmountUnit
) -> AgentAmountPrecision:
    """Return the displayed precision for an agent amount in a unit.

    Args:
        amount: Which agent amount is shown.
        unit: The unit it is shown in.

    Returns:
        The precision that `docs/INTERFACE.md` § "Displayed precision" derives
        for that amount in that unit.

    Raises:
        ValueError: If no precision has been derived for that amount in that
            unit. A unit offered with no derivation behind it fails here rather
            than being shown at a default precision.
    """

    _finest_derived_decimals(amount, unit)

    return AGENT_AMOUNT_DISPLAY_PRECISION[(amount, unit)]


# The precision of the accounting panel's three amounts, which share one count.
_RUN_TOTAL_LITRES: Final = agent_amount_display_precision(
    AgentAmount.DELIVERED, AgentAmountUnit.LITRES_OF_VAPOUR
)

# Decimals shown on a MAC multiple, and the resolution that follows from them.
# This value is *derived*, not chosen. A MAC multiple is a percent divided by
# the agent's own `mac_percent`, so the percent resolution above already fixes
# how finely the quotient is known. Stating a second, independent resolution
# would mean re-deriving two numbers whenever the first is re-derived
# (`docs/INTERFACE.md` § "Displayed precision" gives the reason). The rule fits in
# one line: use the finest power of ten that is nowhere finer than the percent
# resolution converted into MAC. That conversion depends on the agent. A step
# of 0.01 percentage points is 0.0056 MAC for sevoflurane, 0.0085 for
# isoflurane and 0.0015 for desflurane, at each agent's MAC at age 40. So the
# binding agent is the one with the largest quotient, isoflurane at 0.0085 MAC,
# and 0.01 is the finest power of ten at or above it.
# `test_the_mac_resolution_is_derived_from_the_percent_resolution` in
# `tests/unit/test_formatting.py` repeats that arithmetic for every shipped
# agent. So adding an agent or changing the percent resolution makes that test
# fail, rather than letting this value silently over-claim.
MAC_DISPLAY_DECIMALS: Final = 2
#: Smallest difference in MAC multiples the readouts resolve.
MAC_DISPLAY_RESOLUTION_MAC: Final = DECIMAL_BASE**-MAC_DISPLAY_DECIMALS

# The unit written after a MAC multiple. It is read from the unit's
# `DisplayUnit` member, which explains why the multiplication sign matters.
MAC_UNIT_SUFFIX: Final = f" {DisplayUnit.MAC_MULTIPLE.label}"

# The unit written after each amount of the agent-accounting panel, read from
# its `DisplayUnit` member. The panel's caption states the unit in full.
_ACCOUNTED_LITRES: Final = DisplayUnit.ACCOUNTED_AGENT_LITRES.label

# The label written after a concentration in percent, read from its
# `DisplayUnit` member.
_PERCENT: Final = DisplayUnit.CONCENTRATION.label

# Candidate spacings for the chart's MAC axis, coarsest last. `mac_axis_ticks`
# takes the first spacing that keeps the axis within `MAX_MAC_AXIS_INTERVALS`
# intervals, so the spacing depends on the plotted range, not on the agent.
# Since PL-CC23 that range is the chart's top in MAC, the same for every agent
# at a given top (`ChartCeiling`). So the ladder selects one spacing for every
# agent at that top, by construction: 0.25 MAC at the 1.5 MAC top and 0.5 MAC
# at the 3 and 4.5 MAC tops. That lets a user carry one mental scale from
# one agent to the next. It is
# still a ladder rather than a constant, because the range is the input: a
# chart drawn over a different span picks its own spacing.
MAC_AXIS_STEP_LADDER_MAC: Final = (0.25, 0.5, 1.0, 2.0, 5.0)
#: The most intervals the MAC axis may have before the next coarser spacing is used.
MAX_MAC_AXIS_INTERVALS: Final = 10

# The compartment chart's standard top, as a multiple of the running agent's
# 1 MAC. A user can choose another top from `ChartCeiling`, and this one is
# where a chart starts.
#
# The axis is denominated in MAC, so it is the *same ruler for every agent*,
# and that is its whole purpose. Until PL-CC23 the top was the agent's
# vaporizer dial maximum: 3.00 MAC of desflurane, 4.00 of sevoflurane and 4.17
# of isoflurane. So the same case plotted under two agents was drawn at two
# scales: sevoflurane's was 1.33x desflurane's (4.00 / 3.00). A user
# comparing desflurane's wash-in with sevoflurane's was comparing shapes that
# had been silently rescaled. No label prevents that misreading.
#
# Three was chosen as desflurane's dial maximum in MAC while its stored MAC
# was 6.0% (18 % / 6 % = 3.00), so the shared ceiling was anchored to a real
# device limit. At Mapleson's MAC at age 40, 6.6%, the dial maximum is 2.73
# MAC, so desflurane's plot has an empty band from 18% to the 19.8% top. The
# ceiling stayed at three, because it is the same ruler for every agent and
# a 2.73 MAC top would put no labeled MAC value at the top of the axis
# (`PL-LBVN`). A ceiling of three also puts 1 MAC at one third of the plot height,
# comfortably inside the plot rather than on its frame. Unlike a 2 MAC
# ceiling, it also keeps on the plot the 2-3x MAC range in which overpressure
# induction works.
#
# **Fixed until the user chooses another top.** An axis that grew to fit an
# excursion would redraw a rising curve at a smaller height partway through a
# lesson. A user would then attribute that change of shape to the model
# rather than to the axis. The paragraph "The axis is fixed rather than
# fitted" in `docs/INTERFACE.md` § "F_A/F_I as a displayed ratio" settled the
# same question for the wash-in plot, and its reasoning applies here too.
# Because the axis stays where the user put it across runs, two consecutive
# runs can be compared as well.
#
# Sevoflurane and isoflurane can be dialed above this ceiling. For example,
# 8 % sevoflurane is 4.44 MAC at age 40 and is a common inhalational-induction
# setting. So a trace
# can leave the top of the plot. The interface reports that, rather than
# letting the trace look like a plateau (see
# `dashboard_frame.OFF_SCALE_NOTICE_TEMPLATE`).
CHART_AXIS_TOP_MAC: Final = 3.0


class ChartCeiling(Enum):
    """A top that a user can choose for the compartment chart, as a multiple of 1 MAC.

    `docs/INTERFACE.md` § "The chart's fixed MAC axis" says why these three
    tops were chosen and why the chart never chooses one for itself (`PL-K1VH`).
    The low top puts 1 MAC at two thirds of the plot's height, for a lesson
    held near 1 MAC. The standard top is `CHART_AXIS_TOP_MAC`. The high top is
    above every agent's vaporizer maximum at its age-40 MAC, so at that MAC no
    dial setting takes the circuit trace off the plot. A lower MAC, such as an
    older patient's, can.

    The chart rules a gridline at each label of its MAC axis
    (`mac_axis_ticks`), so the spacing of the rules follows from the top.
    """

    # The rungs are steps of half the standard top, so the low top is half of
    # it and the high top half as much again.
    LOW = CHART_AXIS_TOP_MAC / 2
    STANDARD = CHART_AXIS_TOP_MAC
    HIGH = CHART_AXIS_TOP_MAC + CHART_AXIS_TOP_MAC / 2

    @property
    def label(self) -> str:
        """The top as a MAC multiple, as the control that chooses it prints it."""

        return f"{self.value:g}{MAC_UNIT_SUFFIX}"


# Decimals shown on an F_A/F_I ratio, both on the chart's axis and in the
# reading beside it. This value is not derived from the concentration
# resolution above, and it is deliberately not presented as though it were.
# The ratio's own resolution depends on its denominator. So early in wash-in, a
# run knows the quotient far less finely than it does at equilibrium, and a
# single derived figure would over-claim at one end or waste a digit at the
# other. Instead, the value is set by what the ratio is compared against.
# Yasuda et al. report F_A/F_I at 30 minutes as 0.850, 0.733 and 0.90, with
# standard deviations of 0.018, 0.027 and 0.01
# (`docs/VERIFICATION.md` § "Published wash-in and elimination validation test").
# A third decimal would be finer than the published spread that this trace
# exists to be read beside.
WASH_IN_DISPLAY_DECIMALS: Final = 2


def format_percent(partial_pressure_fraction: Fraction) -> str:
    """Convert a partial-pressure-equivalent fraction to display percent.

    The value is rendered at `CONCENTRATION_DISPLAY_RESOLUTION_PERCENT`, the
    resolution that `docs/INTERFACE.md` § "Displayed precision" derives.

    A value that is positive but rounds to zero is rendered as below the
    resolution, not as zero. That distinction matters. Muscle and fat stay
    below 0.01% for the first minutes of a run, and fat stays there for
    thirteen minutes at 1 MAC sevoflurane. Showing `0.00%` there would
    assert that a compartment is empty when the model says it is filling.
    `<0.01%` says only what is known, and leaves `0.00%` with its proper
    meaning, that nothing has arrived yet.

    A negative fraction is never given the below-resolution form, because
    that form would absorb it into a plausible-looking reading. No
    `Fraction` can hold a negative value, and since `PL-LLMN` that includes
    minus zero. So a negative value that reaches this function came as a
    bare `float` from a caller that `mypy` does not check.
    `percent_from_fraction` refuses it before anything is rendered. Since
    `PL-1DP1` it refuses the value because it was never built as a
    `Fraction`, whatever the value is. Before that, `PL-4R3W` refused it
    because it was out of range. Until `PL-4R3W`, a negative value was
    rendered with its sign, as the anomaly it is. Refusing it is the
    stronger form of the same rule.

    Args:
        partial_pressure_fraction: Dimensionless partial-pressure-equivalent
            fraction from zero through one.

    Returns:
        Concentration as percent at the displayed resolution, or the
        below-resolution form for a positive value that rounds to zero.

    Raises:
        TypeError: The value was not built as a `Fraction`. This includes a
            bare `float`, whatever its value. `percent_from_fraction` refuses
            such a value before anything is rendered, and its error names the
            constructor to use (`core/concentration.py`, `PL-1DP1`).
    """

    percent = percent_from_fraction(partial_pressure_fraction)
    rendered = _rendered_percent(percent)

    if percent > 0.0 and float(rendered) == 0.0:
        resolution = CONCENTRATION_DISPLAY_RESOLUTION_PERCENT

        return f"<{resolution:.{CONCENTRATION_DISPLAY_DECIMALS}f}{_PERCENT}"

    return f"{rendered}{_PERCENT}"


def reaches_concentration_display_resolution(partial_pressure_fraction: Fraction) -> bool:
    """Return whether the concentration readout shows a fraction as at least one display step.

    That is `0.01%` or more at two decimals. `format_percent` shows a smaller
    positive fraction as `<0.01%`, and zero as `0.00%`, and for both this
    returns `False`. The two functions round through `_rendered_percent`, so
    they agree at every fraction, including those that round up to one step
    from below it. `app/wash_in.py` forms an F_A/F_I ratio only from an
    inspired fraction for which this returns `True` (`PL-FSXD`).

    Raises:
        TypeError: The value was not built as a `Fraction`, as for
            `format_percent`.
    """

    return float(_rendered_percent(percent_from_fraction(partial_pressure_fraction))) > 0.0


def _rendered_percent(percent: Percent) -> str:
    """Round a percent to the concentration display's decimals, without the unit.

    This is the one place where a concentration readout is rounded, so
    `format_percent` and `reaches_concentration_display_resolution` cannot
    disagree about what the readout shows.
    """

    return f"{percent:.{CONCENTRATION_DISPLAY_DECIMALS}f}"


def mac_multiple(partial_pressure_fraction: Fraction, mac_percent: MacPercent) -> MacMultiple:
    """Convert a partial-pressure-equivalent fraction to multiples of 1 MAC.

    This function holds all the arithmetic of the second display unit, in one
    place. So the transformation that `docs/INTERFACE.md` § "MAC multiples as a
    display unit" specifies can be read and tested without a formatter or a
    control around it.

    The returned number claims less than it seems to, and that section of
    the specification states its meaning in full. In short, it is this
    compartment's partial pressure expressed as a multiple of the *alveolar*
    concentration that would be 1 MAC. On the alveolar compartment, that is
    the conventional reading. On the circuit, mixed venous, vessel-rich,
    muscle and fat compartments, it is a partial-pressure ratio and nothing
    more. MAC is defined for an alveolar concentration in a nominal
    40-year-old, and this model has no age, no second agent, and no
    depth-of-anesthesia endpoint.

    Args:
        partial_pressure_fraction: Dimensionless partial-pressure-equivalent
            fraction from zero through one.
        mac_percent: The running agent's 1 MAC as a percent of one
            atmosphere, from `SimulationSnapshot.agent_mac_percent`. It is
            passed in rather than looked up. The divisor is what makes the
            number agent-specific, so it travels with the value it divides.
            It is not read from a module-level default, which could outlive
            an agent change.

    Returns:
        The concentration as a multiple of the agent's 1 MAC.

    Raises:
        TypeError: `mac_percent` was not built as a `MacPercent`. A
            `MacPercent` is checked once, when it is built, to be above zero
            and large enough that 100% divided by it is finite. So neither a
            divisor of zero nor an infinite multiple can come from this
            function (`core/concentration.py`, `PL-F9TC`, `PL-LHCL`).
        TypeError: the fraction was not built as a `Fraction`.
            `percent_from_fraction` refuses it, as `format_percent` says.
    """

    require_mac_percent("mac_percent", mac_percent)

    return MacMultiple(percent_from_fraction(partial_pressure_fraction) / mac_percent)


def format_mac_multiple(partial_pressure_fraction: Fraction, mac_percent: MacPercent) -> str:
    """Render a partial-pressure-equivalent fraction as a MAC multiple.

    It follows the same three rules as `format_percent`, for the same
    reasons, at this unit's own derived resolution. It rounds rather than
    truncates. It marks a positive value that rounds to zero as below the
    resolution, instead of showing it as `0.00`. It refuses a value that was
    never built as a `Fraction`, an impossible negative among them, rather
    than absorbing it. `mac_multiple` makes that check before anything is
    rendered.

    The below-resolution form matters more here than in percent, not less.
    0.01 MAC is 0.018 percentage points of sevoflurane and 0.066 of
    desflurane, at each agent's MAC at age 40. So a compartment's value
    reaches this unit's last digit later than it reaches the last digit of
    the percent readout beside it.
    A `0.00 ×MAC` on a fat compartment that the percent line already shows
    filling would make the two readouts contradict each other.

    Args:
        partial_pressure_fraction: Dimensionless partial-pressure-equivalent
            fraction from zero through one.
        mac_percent: The running agent's 1 MAC as a percent of one
            atmosphere.

    Returns:
        The MAC multiple at the displayed resolution with its unit, or
        the below-resolution form for a positive value that rounds to
        zero.

    Raises:
        TypeError: `mac_percent` was not built as a `MacPercent`, or the
            fraction was not built as a `Fraction`. `mac_multiple` refuses
            each of them.
    """

    return render_mac_multiple(mac_multiple(partial_pressure_fraction, mac_percent))


def render_mac_multiple(multiple: MacMultiple) -> str:
    """Render a value that is already a MAC multiple, with its unit.

    This is the rendering half of `format_mac_multiple`. It is split out for
    values that arrive as a multiple rather than as a fraction and a divisor.
    The only such value is the height of a `bookmarks.MacTarget`. It is one
    function rather than two copies of the same three rules, because a
    target listed at `0.8 ×MAC` beside a readout showing `0.80 ×MAC` would
    look like two quantities where there is one, and the user would have
    to work out whether the target had been met.

    Args:
        multiple: The value, as a multiple of the running agent's 1 MAC.

    Returns:
        The multiple at the displayed resolution with its unit, or the
        below-resolution form for a positive value that rounds to zero.
    """

    rendered = f"{multiple:.{MAC_DISPLAY_DECIMALS}f}"

    if multiple > 0.0 and float(rendered) == 0.0:
        resolution = MAC_DISPLAY_RESOLUTION_MAC

        return f"<{resolution:.{MAC_DISPLAY_DECIMALS}f}{MAC_UNIT_SUFFIX}"

    return f"{rendered}{MAC_UNIT_SUFFIX}"


def reference_percent_digits(percent: float) -> str:
    """Return the digits of a percent that is a multiple of the agent's MAC, without its unit.

    The 1 MAC line and the schematic's scale caption print a percent this
    way. The value is rounded to `CONCENTRATION_DISPLAY_DECIMALS`, the
    decimals of the percent readouts, and each trailing zero is dropped. So
    isoflurane's 4.5 ×MAC, 5.265%, prints as 5.26, the value that the
    chart's off-scale notice gives for the same top, and sevoflurane's 3
    ×MAC prints as 5.4. `format_mac_reference` says why a trailing zero is
    dropped. A multiple of the MAC carries the MAC's relative uncertainty, so
    the same reason applies to it.

    A positive percent that rounds to zero at those decimals is returned as
    `<0.01`, the form that `format_percent` gives a readout below the
    resolution (`docs/INTERFACE.md` § "Displayed precision"). The shipped
    agents never reach it: the smallest percent printed this way is
    isoflurane's 1.17% MAC. A `MacPercent` may still be far smaller, and
    until `PL-LHCL` such a MAC stopped the 1 MAC line with an error.

    Raises:
        ValueError: `percent` is not finite, or it is not above zero. A
            `MacPercent` is above zero, and so is every multiple of it that a
            caller prints, so such a value is a fault upstream.
    """

    if not (isfinite(percent) and percent > 0.0):
        raise ValueError(
            f"a percent stated as a multiple of the MAC must be finite and above 0%, "
            f"got {percent!r}"
        )

    rendered = f"{percent:.{CONCENTRATION_DISPLAY_DECIMALS}f}"

    if float(rendered) == 0.0:
        return f"<{CONCENTRATION_DISPLAY_RESOLUTION_PERCENT:.{CONCENTRATION_DISPLAY_DECIMALS}f}"

    return rendered.rstrip("0").rstrip(".")


def format_mac_reference(
    agent_display_name: str, mac_percent: MacPercent, *, age_years: int
) -> str:
    """State the divisor every MAC multiple on screen was produced with, and the age it is for.

    `CLAUDE.md` requires a clinically meaningful displayed value to be
    traceable to the exact transformation that produced it. A MAC multiple
    has exactly one free parameter, the MAC it divides by. Naming that MAC
    on the display, beside the axis it scales, makes the readouts traceable
    without opening a data file. A user who disagrees with the divisor can
    see that they disagree, and can convert back. MAC falls with age, so the
    line also names the age that the MAC is for:
    `1 MAC sevoflurane (age 40) = 1.8%`.

    The MAC is rounded by `reference_percent_digits` to
    `CONCENTRATION_DISPLAY_DECIMALS`, the decimals of the percent readouts,
    and a trailing zero is dropped. So isoflurane's
    1.17% is printed in full, and sevoflurane's 1.80% and desflurane's 6.6%
    print as 1.8% and 6.6%, as the 1 MAC gridline's axis label does. A
    trailing zero would claim a digit that the MAC's own uncertainty does
    not support: Mapleson's 95% limits are about 7% of the MAC (10% for
    desflurane), and the GUM (JCGM 100:2008, 7.2.6) rounds an estimate to be
    consistent with its uncertainty. The Joint Commission's "Do Not Use"
    list allows a trailing zero only where it shows the precision of the
    value reported. `docs/PARAMETERS.md` § "Delivery-limit and MAC
    parameters" gives each MAC's provenance.

    Args:
        agent_display_name: Running agent's display name.
        mac_percent: That agent's 1 MAC as a percent of one atmosphere, at
            `age_years`.
        age_years: The age, in years, that the MAC is for, from
            `SimulationSnapshot.agent_mac_age_years`.

    Returns:
        A one-line statement of the agent's 1 MAC in percent, with its age.

    A MAC that rounds to zero at those decimals prints as `<0.01%`, as
    `reference_percent_digits` says.

    Raises:
        TypeError: `mac_percent` was not built as a `MacPercent`, which
            refuses a zero MAC when it is built (`core/concentration.py`,
            `PL-F9TC`). A zero MAC would print `1 MAC = 0%`.
    """

    require_mac_percent("mac_percent", mac_percent)
    rounded = reference_percent_digits(mac_percent)

    return f"1 MAC {agent_display_name.lower()} (age {age_years}) = {rounded}{_PERCENT}"


def mac_awake_band_percent(
    *,
    fraction_of_mac: MacMultiple,
    standard_deviation_fraction_of_mac: MacMultiple,
    mac_percent: MacPercent,
) -> tuple[float, float]:
    """Place the MAC-awake band on the chart's percent axis, as (lower, upper).

    The stored value is a fraction of the agent's own MAC. The chart plots
    percent of one atmosphere. This function makes that one multiplication,
    in one place, so the band's height on a labeled axis can be tested
    without a chart around it. `docs/INTERFACE.md` § "MAC-awake and 1 MAC as
    chart references" states what the band asserts and which trace it is read
    against.

    The band multiplies the *fraction* by the run's `mac_percent`, rather
    than storing an absolute percent. That keeps the band's height
    consistent with the axis it is drawn on, by construction. A published
    MAC-awake percent was measured in a population that has its own MAC. For
    desflurane, that MAC is not this project's. Chortkoff's 2.60% sits
    against a MAC of 7.25%. Importing that percent onto an axis scaled by
    desflurane's MAC at age 40, 6.6%, would raise the band by 9.4%. Concentration falls during
    washout, so a trace crosses a band drawn too high sooner. That band would
    teach an earlier wake-up than the source supports.

    Every argument is keyword-only. The fraction and its standard deviation
    are two dimensionless numbers of the same magnitude. So a positional
    call is one transposition away from drawing a band ten times too wide,
    centered on the spread rather than the mean. Nothing in the type system
    would catch it.

    Args:
        fraction_of_mac: Population MAC-awake as a fraction of this
            agent's 1 MAC, from
            `SimulationSnapshot.agent_mac_awake.fraction_of_mac`.
        standard_deviation_fraction_of_mac: That population's standard
            deviation, in the same fraction-of-MAC unit. The band is one
            standard deviation either side of the mean, so it spans
            roughly the middle two thirds of the population rather than
            its full range.
        mac_percent: The running agent's 1 MAC as a percent of one
            atmosphere. It is passed in beside the fraction it scales, for
            the reason `mac_multiple` gives. The divisor is what makes the
            number agent-specific.

    Returns:
        The band's lower and upper edges, both as a percent of one
        atmosphere, lower first.

    Raises:
        TypeError: `mac_percent` was not built as a `MacPercent`. A
            `MacPercent` is checked once, when it is built, to be above zero,
            so a divisor of zero cannot reach this function
            (`core/concentration.py`, `PL-F9TC`).
        ValueError: If the band cannot be drawn as the ordered band it
            claims to be. `core.parameters.mac_awake_band_fractions` states
            the rule and raises the error. The loader's `_MacAwakePayload`
            applies the same rule to every data file it reads, so one
            arriving here means something upstream is wrong. `CLAUDE.md`
            requires an obvious failure over a plausible-looking number
            (`PL-WRVX`).
    """

    require_mac_percent("mac_percent", mac_percent)

    lower_fraction, upper_fraction = mac_awake_band_fractions(
        fraction_of_mac=fraction_of_mac,
        standard_deviation_fraction_of_mac=standard_deviation_fraction_of_mac,
    )

    return lower_fraction * mac_percent, upper_fraction * mac_percent


def format_mac_awake_reference(
    agent_display_name: str,
    *,
    fraction_of_mac: MacMultiple,
    standard_deviation_fraction_of_mac: MacMultiple,
    mac_percent: MacPercent,
) -> str:
    """State what the MAC-awake band was drawn from, in one line.

    This meets the same requirement that `format_mac_reference` meets for
    the MAC axis. A clinically meaningful mark on the display must be
    traceable to the exact values that produced it. The band has two free
    parameters rather than one: a published fraction and the divisor it is
    applied to. This line gives the fraction, the percent it lands at and the
    band's two edges in percent. The divisor, the agent's 1 MAC in percent,
    is in the text that `format_mac_reference` writes, which the 1 MAC
    line's legend entry shows beside it. So a user
    who disagrees with either can see which one they disagree with.

    The fraction is shown at the resolution of the MAC readouts. The
    percents are shown at the resolution of the concentration readouts. So
    the line claims no more precision than the rest of the interface already
    does.

    Args:
        agent_display_name: Running agent's display name.
        fraction_of_mac: Population MAC-awake as a fraction of that
            agent's 1 MAC.
        standard_deviation_fraction_of_mac: That population's standard
            deviation, in the same unit.
        mac_percent: That agent's 1 MAC as a percent of one atmosphere.

    Returns:
        A one-line statement of the band's center and its edges.

    Raises:
        TypeError, ValueError: For the inputs that `mac_awake_band_percent`
            refuses.
    """

    lower_percent, upper_percent = mac_awake_band_percent(
        fraction_of_mac=fraction_of_mac,
        standard_deviation_fraction_of_mac=standard_deviation_fraction_of_mac,
        mac_percent=mac_percent,
    )
    centre_percent = fraction_of_mac * mac_percent
    decimals = CONCENTRATION_DISPLAY_DECIMALS

    return (
        f"MAC-awake {agent_display_name.lower()} = "
        f"{fraction_of_mac:.{MAC_DISPLAY_DECIMALS}f}{MAC_UNIT_SUFFIX} "
        f"({centre_percent:.{decimals}f}{_PERCENT}), "
        f"band ±1 SD {lower_percent:.{decimals}f}–{upper_percent:.{decimals}f}{_PERCENT}"
    )


def chart_axis_top_percent(mac_percent: MacPercent, ceiling: ChartCeiling) -> float:
    """Give the compartment chart's axis top, in percent, for one agent.

    The chart plots percent, so the axis top has to be passed to it in
    percent. But the top is *chosen* in MAC, from `ChartCeiling`, which makes
    it the same ruler for every agent. The comment on `CHART_AXIS_TOP_MAC`
    explains why the standard top is three, why it is fixed, and what it
    replaced.

    Args:
        mac_percent: The running agent's 1 MAC as a percent of one
            atmosphere.
        ceiling: The top the user chose.

    Returns:
        Top of the chart's percent axis.

    Raises:
        TypeError: `mac_percent` was not built as a `MacPercent`, which
            refuses a zero MAC when it is built (`core/concentration.py`,
            `PL-F9TC`). A zero MAC would give an axis of zero height, and a
            chart drawn against one would place every trace somewhere
            meaningless rather than failing. Also raised when `ceiling` is
            not a `ChartCeiling`, because a top off the ladder is one that no
            user chose.
    """

    require_mac_percent("mac_percent", mac_percent)

    if not isinstance(ceiling, ChartCeiling):
        raise TypeError(f"ceiling must be a ChartCeiling, got {ceiling!r}")

    return ceiling.value * mac_percent


def mac_axis_ticks(max_percent: float, mac_percent: MacPercent) -> tuple[tuple[float, str], ...]:
    """Place the chart's MAC axis labels against a percent-valued axis.

    The chart plots percent, and always has. A MAC axis reads the same
    traces against a second ruler. It is not a second set of points. So
    nothing here converts a plotted value, and the two axes cannot come to
    disagree about a trace. Each tick is returned as the percent position
    it sits at and the MAC number written beside it.

    Ticks land on round MAC values rather than on round percentages, which
    is the point of the axis. A user looks for 1 MAC, not for whatever
    multiple 2% happens to be. The spacing is the finest step in
    `MAC_AXIS_STEP_LADDER_MAC` that keeps the axis within
    `MAX_MAC_AXIS_INTERVALS` intervals. So a wider plotted range gets
    coarser labels instead of crowded ones.

    Args:
        max_percent: Top of the chart's percent axis, which is what the
            MAC axis is placed against.
        mac_percent: The running agent's 1 MAC as a percent of one
            atmosphere.

    Returns:
        Ticks from zero upward, each as (percent position, MAC label).
        Empty if the plotted range is not positive, which leaves the
        axis unlabelled rather than inventing a scale for it.

    Raises:
        TypeError: `mac_percent` was not built as a `MacPercent`, as
            `chart_axis_top_percent` says.
    """

    require_mac_percent("mac_percent", mac_percent)

    if not max_percent > 0.0:
        return ()

    span_mac = max_percent / mac_percent
    step_mac = next(
        (step for step in MAC_AXIS_STEP_LADDER_MAC if span_mac / step <= MAX_MAC_AXIS_INTERVALS),
        MAC_AXIS_STEP_LADDER_MAC[-1],
    )
    # Use one decimal for a half-MAC step, two for a quarter-MAC step and none
    # for whole-MAC steps. The count is derived from the spacing rather than
    # fixed, so a label never shows a digit that the spacing cannot change.
    decimals = max(0, len(f"{step_mac:.2f}".rstrip("0").partition(".")[2]))
    # `floor()` keeps the last tick at or below the top of the axis, and the
    # `+ 1` makes the range include it. A tick above `max_percent` would be
    # drawn outside the plotted area. Rounding can leave the quotient just
    # below the whole number it equals: desflurane's top, 3 x 6.6%, is
    # 19.799999999999997, and divided by 6.6 it gives 2.9999999999999996 MAC.
    # Without the allowance the axis lost its 3.0 label (`PL-LBVN`). The
    # percent axis's ticks make the same allowance (`chart_frame`).
    count = floor(span_mac / step_mac + WHOLE_COUNT_TOLERANCE)

    return tuple(
        (index * step_mac * mac_percent, f"{index * step_mac:.{decimals}f}")
        for index in range(count + 1)
    )


def format_wash_in_ratio(wash_in_ratio: float) -> str:
    """Render an F_A/F_I ratio as the dimensionless number it is.

    The result has no unit suffix and no percent sign, because the quantity
    has neither. It is one fraction of an atmosphere divided by another.
    Writing it as a percentage would invite a user to compare it with the
    concentration axis beside it. `app/wash_in.py` states what the quotient
    asserts and where it is defined at all. This function only writes it
    down.

    Args:
        wash_in_ratio: The dimensionless quotient F_A/F_I.

    Returns:
        The ratio at `WASH_IN_DISPLAY_DECIMALS`.
    """

    return f"{wash_in_ratio:.{WASH_IN_DISPLAY_DECIMALS}f}"


def format_flow(flow_l_min: float) -> str:
    """Render a flow setting in liters per minute, at the slider's own resolution.

    There is one definition for the three flow settings rather than one per
    display site. The readout above a slider, the slider's own drag label
    and the control-input timeline are three renderings of one number. If two
    of them disagreed by half a liter a minute, that would be the same class
    of failure as a concentration shown at two resolutions. That is why
    `FLOW_DISPLAY_DECIMALS` exists, and why no other code should write
    `:.1f` beside it.
    """

    return f"{flow_l_min:.{FLOW_DISPLAY_DECIMALS}f} {DisplayUnit.FLOW.label}"


def format_elapsed(elapsed_s: float) -> str:
    """Render simulated time as the interface states it everywhere.

    It uses the compound, self-describing form, such as `45s`, `1m30s`,
    `1h23m45s` or `24h`. So the clock, every recorded control change
    stamped against it, and the chart's own axis state one quantity in one
    way.

    **This function used to render `5400.0 s` and the reasoning for it was
    wrong in a checkable way** (`PL-Q4M4`, `PL-CZFY`). It said the two forms
    could not be one function because "a compound duration form would round
    the stamp away". That is not true of the compound form that shipped.
    `_duration_components` returns the seconds as a float, and the label
    formats them with `:g`, so the tenth of a second that the simulation
    then stepped at survived, as in `1h23m45.6s`. Both forms met the stamp's
    requirement, so the only argument left for two forms was that one of
    them had been written first.

    Two forms left a user converting between them. `PL-SSBP` gave the
    chart a time base that spans a case. Finding a control mark stamped
    `5400.0 s` on an axis reading `1h30m` then meant dividing by 3600 by
    hand, on a screen that showed both at once. `PL-Y5WR` declared a
    24-hour envelope, so the clock's top reading became `86400.0 s`. That
    is seven characters, down to tenths, for a quantity a user thinks
    about in hours. `format_supported_run_length` below had already refused
    to reuse the old form for exactly that reason.

    **Raises an error rather than rendering a negative or non-finite
    time**, through `_duration_components`. The previous form would have
    printed `-1.0 s` without complaint. Simulated time cannot run
    backwards, so a negative value is a fault upstream, and `CLAUDE.md`
    prefers an obvious failure to a plausible-looking displayed number.

    `format_chart_time_label` uses the same form with one deliberate
    difference, which its docstring explains: the axis origin is a bare
    `0`.

    Args:
        elapsed_s: Simulated time since the run began, in seconds.

    Returns:
        The duration in compound form, `0s` at the run's start.

    Raises:
        ValueError: If `elapsed_s` is negative or not finite.
    """

    return _format_duration_compound(elapsed_s, zero="0s")


def format_supported_run_length() -> str:
    """State the supported run length the way a user thinks about a case.

    The length is given in hours and computed from
    `core.supported_ranges.MAXIMUM_ELAPSED_SIMULATION_TIME_S` rather than
    from a number written here. So the interface cannot state a limit that
    the model does not enforce.

    This function still does not use `format_elapsed`, but no longer for
    the reason first recorded here. That reason was false precision:
    `format_elapsed` rendered "86400.0 s", so this function had to say
    "24 hours" instead. The reason stopped applying when `PL-CZFY` moved
    the clock onto the compound form, where the same instant reads "24h".
    The remaining reason is register. This string goes into a sentence that
    a user reads ("runs are supported to 24 hours"), where the spelled-out
    unit belongs. `format_time_base` does the same when it spells out
    "15 minutes" for a selector entry whose axis tick reads "15m". The two
    forms now agree about the quantity and differ only in how they are read.
    """

    return f"{MAXIMUM_ELAPSED_SIMULATION_TIME_S / SECONDS_PER_HOUR:g} hours"


def format_playback_rate(multiplier: int) -> str:
    """Return the label for the playback rate that is set, as a multiple of real time.

    The string states the setting, not whether the clock is moving. A paused,
    reset or halted run still shows the rate it plays at, and the status word
    in the transport row says whether the run is running. `docs/INTERFACE.md`
    § "Interface boundary" defines the label this way (`PL-SQJ1`, `PL-X4X2`).

    The rate is a mode. This project's interface rules exist to prevent a mode
    that nobody can see. A clock advancing at 60x beside numbers that look like
    a live case is easy to misread at a glance. So this function renders a label
    at every rate, including real time, where it gives "1x real time" rather than
    nothing. With no label at 1x, the label's *presence* would become the signal.
    A user who has not learned that convention would take a missing label to
    mean a missing mode, not the default one.

    One function serves both places where the rate appears: the control
    that sets it, and the line under the clock that reports it. So the two
    cannot state the same mode differently. `docs/INTERFACE.md` § "Interface
    boundary" requires the rate to be shown wherever simulated time is
    shown. The interface meets that requirement by rendering this string,
    never by writing its own.

    The label says "Real time" rather than "wall clock" because a user
    compares the rate with the pace of a case they have stood through. The
    rate is a multiple of that pace. Simulated time itself is rendered by
    `format_elapsed`, in simulated seconds, and remains the only clock on
    the display. This string names the pace at which the clock advances
    while the run plays, and is never a second reading of the time.

    Args:
        multiplier: Simulated seconds advanced per second of real time, as
            `app/playback.py` defines it. It is a whole number by
            construction. `playback.PlaybackRate` refuses a multiplier that
            is not a whole number of at least 1, so no other rate is
            displayed here.

    Returns:
        The rate as the interface states it, using the multiplication sign
        the MAC readouts already use.
    """

    return f"{multiplier}\u00d7 real time"


# The delivered playback rate is shown to two significant figures. It is
# measured over a window of 50 ticks, and one lost tick moves it by 2%, so a
# third figure would claim more than the measurement holds (`PL-2NYN`).
DELIVERED_PLAYBACK_RATE_SIGNIFICANT_FIGURES: Final = 2
# Below 1% of the set rate the line states the bound, not the measurement.
# Only a stall of minutes inside the 5 s window reaches it, and a smaller
# fraction printed to two figures would need more room than the clock panel
# reserves for the line (`PL-2NYN`).
DELIVERED_PLAYBACK_RATE_FLOOR: Final = 0.01


def format_delivered_playback_rate(multiplier: int, delivered_fraction: float) -> str:
    """Return the clock line for a run that plays slower than its set rate.

    The line names the rate the run is delivering and the rate that was set,
    as `about 280× of 300×`. The set rate stays on screen, so the label still
    states the mode the user chose, and the word "about" marks the first
    number as a measurement of the computer, not a setting.
    `docs/INTERFACE.md` § "Interface boundary" says when the line takes this
    form. The delivered rate is rounded to
    `DELIVERED_PLAYBACK_RATE_SIGNIFICANT_FIGURES` significant figures, with
    halves rounded to even. A fraction below `playback.PACE_CLEARED_AT`
    never rounds up to the set rate. Below `DELIVERED_PLAYBACK_RATE_FLOOR`
    the line names that bound instead, as `below 3.0× of 300×`.

    Args:
        multiplier: The set rate, as `format_playback_rate` takes it.
        delivered_fraction: The fraction of the set rate that the run is
            delivering, as `playback.TickPace.disclosed_fraction` returns it.

    Raises:
        TypeError: If either argument is not a number, or is a `bool`, or if
            `multiplier` is not a whole number.
        ValueError: If `multiplier` is less than 1, or if
            `delivered_fraction` is not more than 0 and less than 1. A
            fraction of 1 or more is not a shortfall, and the plain label
            states it.
    """

    if isinstance(multiplier, bool) or not isinstance(multiplier, int):
        raise TypeError(f"a playback multiplier is a whole number, not {multiplier!r}")

    if isinstance(delivered_fraction, bool) or not isinstance(delivered_fraction, int | float):
        raise TypeError(f"a delivered fraction is a number, not {delivered_fraction!r}")

    if multiplier < 1:
        raise ValueError(f"a playback multiplier is at least 1, not {multiplier!r}")

    if not 0.0 < delivered_fraction < 1.0:
        raise ValueError(
            f"a delivered fraction is more than 0 and less than 1, not {delivered_fraction!r}"
        )

    below_floor = delivered_fraction < DELIVERED_PLAYBACK_RATE_FLOOR
    rounded, decimals = _round_to_figures(
        Decimal(multiplier)
        * Decimal(DELIVERED_PLAYBACK_RATE_FLOOR if below_floor else delivered_fraction),
        DELIVERED_PLAYBACK_RATE_SIGNIFICANT_FIGURES,
        None,
    )
    qualifier = "below" if below_floor else "about"

    return f"{qualifier} {rounded:.{max(decimals, 0)}f}\u00d7 of {multiplier}\u00d7"


def _duration_components(duration_s: float) -> tuple[int, int, float]:
    """Split a duration into whole hours, whole minutes and the rest.

    Args:
        duration_s: A duration in seconds.

    Returns:
        `(hours, minutes, seconds)`, the last carrying any fraction.

    Raises:
        ValueError: If the duration is negative or not finite.
    """

    if not isfinite(duration_s) or duration_s < 0.0:
        raise ValueError(f"duration must be finite and non-negative, got {duration_s!r}")

    hours = int(duration_s // SECONDS_PER_HOUR)
    minutes = int((duration_s - hours * SECONDS_PER_HOUR) // SECONDS_PER_MINUTE)

    return hours, minutes, duration_s - hours * SECONDS_PER_HOUR - minutes * SECONDS_PER_MINUTE


def _format_duration_compound(duration_s: float, *, zero: str) -> str:
    """Render a duration as `1h23m45.6s`, dropping components that are zero.

    This is the one place where the compound form is built. So the clock,
    the recorded control-change stamps and the chart's axis ticks cannot
    drift into stating one quantity in two ways (`PL-Q4M4`). Every component
    carries its own unit. The axis under a time base can span anything from
    a minute to half a day. A bare number would then mean seconds on one
    scale and hours on another, while looking identical on both.

    Seconds are formatted with `:g`, which keeps a fraction of a second where
    there is one and drops a trailing `.0` where there is not. A run's
    instants are whole seconds (`PL-SZ6G`), so a clock reading, a stamp and a
    tick are not padded with a digit that says nothing.

    Args:
        duration_s: A duration in seconds.
        zero: What to return when the duration is exactly zero. The two
            callers want different text here, and this is the only way they
            differ. That is why it is a parameter rather than a branch at
            each call site.

    Returns:
        The duration in compound form.

    Raises:
        ValueError: If the duration is negative or not finite.
    """

    hours, minutes, seconds = _duration_components(duration_s)

    if hours == 0 and minutes == 0 and seconds == 0.0:
        return zero

    parts = []

    if hours:
        parts.append(f"{hours}h")

    if minutes:
        parts.append(f"{minutes}m")

    if seconds:
        parts.append(f"{seconds:g}s")

    return "".join(parts)


def format_chart_time_label(elapsed_s: float) -> str:
    """Render one tick on the chart's simulated-time axis.

    The label is compact and self-describing: `0`, `45s`, `3m`, `1m30s`,
    `2h`, `1h30m`. Every component carries its own unit, and that is the
    purpose of the form. The axis under a time base can span anything from
    a minute to half a day. A bare number would then mean seconds on one
    scale and hours on another, while looking identical on both. That is
    the worst failure available, because a user who misses the caption
    has nothing in the label to correct them. The unit letters make the
    tick readable without the caption, and without knowing which time base
    is selected.

    The run's start is deliberately a bare `0`. A `0s` label invites
    reading the whole axis as seconds, and the origin needs no unit to be
    understood.

    The form is the same as `format_elapsed`'s, on purpose. A user looking
    for a control mark stamped `1h30m` on this axis reads the stamp and the
    tick in one register, rather than converting between two (`PL-Q4M4`).
    Neither shows a fraction of a second. The ladder in
    `app/chart_time_base.py` places every tick on a whole number of seconds,
    and a run's instants are whole seconds (`PL-SZ6G`), so a trailing `.0` on
    a label would be noise.

    Args:
        elapsed_s: Simulated time of the tick, in seconds since the run
            began.

    Returns:
        The label text.

    Raises:
        ValueError: If `elapsed_s` is negative or not finite. An axis label
            is a clinically meaningful displayed value. `CLAUDE.md`'s
            standard prefers a failure to a plausible-looking label produced
            from an impossible time.
    """

    return _format_duration_compound(elapsed_s, zero="0")


def format_time_base(span_s: float) -> str:
    """Name a chart time base's width, as prose.

    This text is what the selector's entries show, and what the axis caption
    says the chart is showing. It is spelled out, as in `15 minutes`,
    `1 hour` or `12 hours`, rather than in `format_chart_time_label`'s
    compact form. A user chooses from this text and reads it back, so it
    is not a tick competing for width. The two forms agree about the
    quantity and differ only in register. For example, the caption naming
    `15 minutes` sits above an axis whose last tick reads `15m`.

    Args:
        span_s: The width of the visible window, in seconds.

    Returns:
        The width in words.

    Raises:
        ValueError: If `span_s` is negative or not finite.
    """

    hours, minutes, seconds = _duration_components(span_s)
    parts = []

    if hours:
        parts.append(f"{hours} {_plural('hour', hours)}")

    if minutes:
        parts.append(f"{minutes} {_plural('minute', minutes)}")

    # Every rung of `TIME_BASE_LADDER` is a whole number of minutes, so the
    # selector can never produce a seconds term. The term is still spelled out
    # rather than rounded away. Folding a remainder into the minutes above it
    # would name a width that the chart is not drawing.
    if seconds or not parts:
        parts.append(f"{seconds:g} {_plural('second', seconds)}")

    return " ".join(parts)


def _plural(noun: str, count: float) -> str:
    """Return the noun, pluralized for the count that precedes it."""

    return noun if count == 1 else f"{noun}s"


#: The ending of both discard warnings: what is lost, and that the loss is final.
_DISCARD_CONSEQUENCE: Final = (
    "will be discarded along with its chart history. This cannot be undone."
)


def format_case_discard_warning(
    agent_display_name: str, elapsed_s: float, control_change_count: int
) -> str:
    """State what starting a new case is about to throw away.

    The warning names the two recorded things that a user can see on
    screen and that a new case destroys beyond recovery: the simulated time
    the run reached, and the control changes it recorded. Both are stated in
    the terms of the display they will disappear from. The time uses
    `format_elapsed`, as the clock does. The count is of the grouped
    adjustments that the "Control changes" panel lists, not of the raw
    `ControlChange` entries behind them. So a user comparing the warning
    with the panel finds the same number.

    This function lives here rather than in the view for the same reason as
    every other display string in this module. What a user is told is a
    question of presentation correctness, and this string can be read and
    tested without loading the Qt toolkit.

    Args:
        agent_display_name: The agent the current run is using.
        elapsed_s: Simulated time the current run has reached, in seconds.
        control_change_count: How many recorded control changes the run
            has, counted the way `control_timeline.group_adjustments` groups
            them and the panel beside the chart lists them.

    Returns:
        One sentence naming the run and what discarding it costs.
    """

    return (
        f"The current {agent_display_name.lower()} case — "
        f"{format_elapsed(elapsed_s)} of simulated time, "
        f"{_recorded_control_changes(control_change_count)} — {_DISCARD_CONSEQUENCE}"
    )


def format_branch_discard_warning(
    run_name: str, began_at_s: float, elapsed_s: float | None, control_change_count: int
) -> str:
    """State what a trunk's Reset is about to throw away from one branch that it ends.

    This is the branch's counterpart of `format_case_discard_warning`, in the
    same words, because discarding a branch costs the same two things and
    nothing restores either (`PL-W5WX`). A branch uses the case's clock, so
    its simulated time is stated as two instants that the clock shows, not as
    a duration: the instant at which it branched, and the instant it has run
    to. A user can check both against the branch's own clock and the label
    of the branch control.

    The second instant is left out when it would say nothing: when the
    branch has not run past its fork, or when its time could not be read
    because its snapshot refuses a value. The warning then states only what
    is known, and never a number that nothing produced.

    Args:
        run_name: What the branch is called on screen (`run_label`).
        began_at_s: The case instant the branch began at, its fork.
        elapsed_s: The case instant the branch has run to, or None where it
            could not be read.
        control_change_count: How many recorded control changes the branch
            has, counted the way the "Control changes" panel lists them.

    Returns:
        One sentence naming the branch and what discarding it costs.

    Raises:
        ValueError: If either instant is negative or not finite, through
            `format_elapsed`.
    """

    span = f"branched at {format_elapsed(began_at_s)}"

    if elapsed_s is not None and elapsed_s > began_at_s:
        span += f" and run to {format_elapsed(elapsed_s)}"

    return (
        f"{run_name} — {span}, {_recorded_control_changes(control_change_count)} — "
        f"{_DISCARD_CONSEQUENCE}"
    )


def _recorded_control_changes(count: int) -> str:
    """Return how many recorded control changes are about to be lost, in the warnings' words."""

    return "1 recorded control change" if count == 1 else f"{count} recorded control changes"


def format_subtitle(agent_display_name: str) -> str:
    """Build the header subtitle naming the current app build and agent.

    The subtitle names the build rather than the version, because every
    build between two releases carries the same version string. That made a
    merged fix indistinguishable from the code it replaced when the project
    owner went to confirm it by eye (`PL-QC38`, `PL-YKF8`).
    `app_metadata.py`'s `APP_BUILD_VERSION` adds the commit for anything
    that is not a clean checkout of the released tag, and adds nothing for a
    release.

    **When the version could not be read at all, the line says so rather
    than naming a version.** `app_metadata.py` falls back to
    `UNKNOWN_VERSION` when installed-package metadata is missing, as in a
    frozen or bundled build or a corrupted install. That fallback policy is
    right, because failing visibly is better than crashing on launch. What
    was wrong was where the visible failure appeared. Substituted into the
    sentence below, the fallback produced "Version unknown". This subtitle
    is the interface's only link between a displayed number and the model
    that produced it. So a user saw a provenance field that seemed to give
    a version when there was none (`PL-KCWD`). `CLAUDE.md` requires a
    displayed value to be traceable to the exact model and version behind
    it. A build that cannot offer that has to say so. An unidentified build
    is precisely the one whose numbers must not be quoted later as if they
    came from a known version.

    Args:
        agent_display_name: The running agent, as it is named to a user.

    Returns:
        The header subtitle.
    """

    return f"{format_build_version()} — {agent_display_name} model"


def format_build_version() -> str:
    """Name the running build, or say that it cannot be named.

    The header subtitle (`format_subtitle`) and a failure's details
    (`dashboard_frame.failure_details`) both name the build in these words.
    `format_subtitle`'s docstring says why the build is named rather than the
    version, and why an unknown version is not shown as one (`PL-KCWD`).
    """

    if not APP_VERSION_IS_KNOWN:
        return "Version unavailable (this build is not traceable)"

    return f"Version {APP_BUILD_VERSION}"


# What the interface calls the control that sets the delivered concentration,
# on the slider, in the record of control changes, on the run's line and in the
# new-case notice. One constant gives it one name everywhere, so renaming it in
# one place cannot leave another place on the old name (`PL-XZKW`).
VAPORIZER_LABEL: Final = "Vaporizer"


def format_delivered_label(agent_display_name: str) -> str:
    """Build the vaporizer slider's label, which names the agent it delivers.

    The slider, the record of control changes and the run's readout all name
    the control as the vaporizer, so a user reads one control under one name
    (`PL-XZKW`).
    """

    return f"{agent_display_name} {VAPORIZER_LABEL.lower()}"


def format_agent_volume(litres: float) -> str:
    """Render an agent amount from the accounting panel in liters of agent gas.

    The amount is rendered at the precision that
    `AGENT_AMOUNT_DISPLAY_PRECISION` holds for the run totals in liters of
    vapor. `docs/INTERFACE.md` § "Displayed precision" derives it (`PL-TG60`).
    This function follows the same three rules as `format_percent`, for the
    same reasons. First, it rounds rather than truncates. Second, it marks a
    positive value that rounds to zero as below the resolution, rather than
    showing it as `0.0 L`. In the first minute of a run the exhausted and
    stored amounts are real and small. There, `0.0 L` would assert that
    nothing has left the circuit when the model says it has. Third, it never
    hides an impossible negative amount behind a plausible reading. A
    `Fraction` refuses a negative for `format_percent`, but an amount has no
    checked type that does so. So this function leaves a negative amount
    visible, as the anomaly it is. Exactly zero is shown as zero, which is the
    amount before a run starts.

    Args:
        liters: The amount, in liters of equivalent pure agent gas.

    Returns:
        The amount at the displayed resolution with its unit, or the
        below-resolution form for a positive value that rounds to zero.
    """

    return _format_run_total(litres, _RUN_TOTAL_LITRES, _ACCOUNTED_LITRES)


def _format_run_total(amount: float, precision: AgentAmountPrecision, unit: str) -> str:
    """Render a run total at `precision`, by the three rules `format_agent_volume` states."""

    decimals = precision.decimals
    rendered = f"{amount:.{decimals}f}"

    if amount > 0.0 and float(rendered) == 0.0:
        return f"<{precision.resolution:.{decimals}f} {unit}"

    return f"{rendered} {unit}"


def format_delivered_agent(amount: float, unit: AgentAmountUnit) -> str:
    """Render the amount of agent that a run has delivered, in `unit`, followed by the unit.

    The agent cost View shows this text (`PL-B396`). The precision is the one
    that `docs/INTERFACE.md` § "Displayed precision" derives for the delivered agent
    in that unit. It is a whole milliliter of liquid, or a tenth of a liter of
    vapor as on the accounting panel. The text follows `format_agent_volume`'s
    rounding rules. A positive amount that rounds to zero is shown as less than
    the resolution, such as `<1 mL of liquid`. An amount of exactly zero is
    shown as zero. The unit always says whether it is vapor or liquid, spelled
    as `DisplayUnit` spells it.

    Args:
        amount: The delivered agent, already in `unit`.
        unit: The unit to show the amount in.

    Returns:
        The amount at its derived precision, followed by its unit.

    Raises:
        TypeError: If `amount` is not a number, or is a `bool`, or if `unit`
            is not an `AgentAmountUnit`.
        ValueError: If `amount` is negative or not finite, or if no precision
            is derived for the delivered agent in `unit`. The model's delivered
            total is never negative or non-finite.
    """

    if isinstance(amount, bool) or not isinstance(amount, int | float):
        raise TypeError(f"a delivered amount of agent is a number, not {amount!r}")

    if not isinstance(unit, AgentAmountUnit):
        raise TypeError(f"a delivered amount's unit is an AgentAmountUnit, not {unit!r}")

    if not isfinite(amount) or amount < 0.0:
        raise ValueError(
            f"a delivered amount of agent must be finite and not negative, not {amount!r}"
        )

    precision = agent_amount_display_precision(AgentAmount.DELIVERED, unit)

    return _format_run_total(amount, precision, AGENT_AMOUNT_UNIT_DISPLAY[unit].label)


# The superscript form of each character that an integer's `str` can hold.
_SUPERSCRIPT_DIGITS: Final = str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻")


def format_agent_residual(litres: float) -> str:
    """Render the accounting panel's residual as the power of ten it lies below.

    This function renders the unaccounted amount. That line exists to show how
    far below the amounts' resolution the conservation check sits. At 1e-12 L, the fixed form of
    `format_agent_volume` would show `0.0 L` and say nothing (`PL-TG60`). Each
    line instead prints the smallest power of ten that its magnitude is
    strictly less than. So `5.601e-14` is shown as `<10⁻¹³ L`, where the `<`
    means the same as it does on the amounts above. The exponent is written
    in superscript digits, as a clinician writes a power of ten, rather than
    in a programming language's e-notation (`PL-8V6L`). A positive exponent
    has no sign.

    **The decade is the only meaningful digit in the value** (`PL-3PJZ`). A
    passing residual is the rounding error left over from summing four
    amounts. Its mantissa and its sign are set by the order in which the
    arithmetic ran, not by anything modeled, and a correct last-bit change
    to the propagator changes them. `docs/INTERFACE.md` § "Displayed precision"
    has the measurement. Any finer form would print a digit that is noise.
    The signed values are still recorded when
    they mean something: a failing check halts the run, and the application's
    log records the signed unaccounted amount with six decimal places, such
    as `1.000000e+00 L`, for a developer (`PL-TWZY`).

    Exactly zero is shown as `0 L`. A value that is not finite cannot come
    out of the accounting check. If one arrives, it is printed as itself
    rather than as a bound, so the anomaly is visible instead of absorbed
    into a plausible reading.

    Args:
        liters: The residual, in liters of equivalent pure agent gas.

    Returns:
        The bound with its unit, such as `<10⁻¹³ L`, or `0 L` for exactly zero.
    """

    if not isfinite(litres):
        return f"{litres} {_ACCOUNTED_LITRES}"

    if litres == 0.0:
        return f"0 {_ACCOUNTED_LITRES}"

    # `Decimal` stores the float's exact binary value, so `adjusted()` is the
    # exact floor of its base-10 logarithm. `math.log10` rounds instead. The
    # float written `1e-16` is exactly 9.99...e-17, yet `math.log10` returns
    # -16.0 for it, which would print the decade above the one the value is in.
    exponent = Decimal(abs(litres)).adjusted() + 1

    return f"<10{str(exponent).translate(_SUPERSCRIPT_DIGITS)} {_ACCOUNTED_LITRES}"


# A compartment's amount is shown to two significant figures, and never finer
# than 0.01 mL of vapor. `docs/INTERFACE.md` § "Displayed precision" gives the
# reasons for the two figures and the floor (`PL-2881`). The amounts span from a fraction
# of a milliliter to several liters, so the precision is a count of
# significant figures rather than of decimals, and the amount has no entry in
# `AGENT_AMOUNT_DISPLAY_PRECISION`. These two constants are the only place that
# states its precision. The floor of two decimals is a legibility choice. It is
# coarser than two figures would show, which is the allowed direction.
COMPARTMENT_AMOUNT_SIGNIFICANT_FIGURES: Final = 2
COMPARTMENT_AMOUNT_FINEST_DECIMALS: Final = 2


def format_compartment_amount(litres: float) -> str:
    """Render one compartment's agent amount in milliliters of vapor, for the schematic.

    The amount is rounded to `COMPARTMENT_AMOUNT_SIGNIFICANT_FIGURES`
    significant figures, and never to more than
    `COMPARTMENT_AMOUNT_FINEST_DECIMALS` decimals. So 38.4 mL is shown as
    `38 mL vapour`, 0.183 mL as `0.18 mL vapour`, and 1234 mL as
    `1200 mL vapour`. A trailing zero is kept where it is a significant
    figure, so 0.5 mL is shown as `0.50 mL vapour`. The rounding is to the
    nearest figure, with halves rounded to even, as in `format_percent`. A
    value can round up into the next power of ten. It is then rounded again
    with that power's number of decimals, so 9.96 mL is shown as
    `10 mL vapour`. It is not shown as `10.0 mL vapour`, which would claim
    three figures.

    A positive amount that rounds to zero at the finest decimal is shown as
    `<0.01 mL vapour`, so a compartment that holds agent never looks empty.
    Exactly zero is shown as `0 mL vapour`, the amount before agent arrives.
    The unit is `DisplayUnit.AGENT_VAPOUR_MILLILITRES`, never a bare "mL",
    because a milliliter of liquid gives about 180 to 210 mL of vapor
    (`docs/INTERFACE.md` § "The compartment schematic: what its heights, amounts
    and share bar assert").

    Args:
        liters: The amount, in liters of equivalent pure agent vapor, as the
            snapshot's `compartment_agent_amounts` records it.

    Returns:
        The amount with its unit.

    Raises:
        ValueError: If `litres` is negative or not finite. The snapshot's
            record rejects both, so such a value arriving here means a defect
            upstream. It is rejected rather than printed as a plausible amount.
        TypeError: If `litres` is not a number, or is a `bool`.
    """

    if isinstance(litres, bool) or not isinstance(litres, int | float):
        raise TypeError(f"a compartment's amount is a number of liters, not {litres!r}")

    if not isfinite(litres) or litres < 0.0:
        raise ValueError(
            f"a compartment's amount must be finite and not negative, not {litres!r} L"
        )

    unit = DisplayUnit.AGENT_VAPOUR_MILLILITRES.label

    if litres == 0.0:
        return f"0 {unit}"

    rounded, decimals = _round_to_figures(
        Decimal(litres * MILLILITRES_PER_LITRE),
        COMPARTMENT_AMOUNT_SIGNIFICANT_FIGURES,
        COMPARTMENT_AMOUNT_FINEST_DECIMALS,
    )

    if rounded == 0:
        floor = Decimal(1).scaleb(-COMPARTMENT_AMOUNT_FINEST_DECIMALS)
        return f"<{floor:.{COMPARTMENT_AMOUNT_FINEST_DECIMALS}f} {unit}"

    return f"{rounded:.{max(decimals, 0)}f} {unit}"


# A compartment's share of the agent the run holds is shown in whole percent.
# `docs/INTERFACE.md` § "Displayed precision" gives the reason (`PL-2881`). A change
# of one standard deviation (SD) in a partition coefficient moves a share by up to
# 13 percentage points (the muscle coefficient). That spread between patients does
# not set the step (project owner, 2026-11-14, `PL-W51N`).
# This constant is the only place that states the share's precision.
COMPARTMENT_SHARE_DECIMALS: Final = 0


def format_compartment_share(share: float) -> str:
    """Render one compartment's share of the agent the run holds, for its schematic label.

    The share is shown in whole percent, with `COMPARTMENT_SHARE_DECIMALS`
    decimal places. It is rounded to the nearest whole percent, and halves
    round to even. The two exceptions below keep a printed share from
    claiming what the model does not (`docs/INTERFACE.md` § "Displayed
    precision"). A positive share that rounds
    to 0% is shown as `<1%`, so a compartment that holds agent never appears
    to hold none. A share that rounds to 100% but is less than the whole is
    shown as `>99%`, so no compartment appears to hold all of the agent while
    another holds some. Exactly 0 is shown as `0%`, and exactly 1 as `100%`.

    Args:
        share: The compartment's amount divided by all the agent the run
            holds, from 0 through 1.

    Returns:
        The share in percent, followed by a percent sign.

    Raises:
        TypeError: If `share` is not a number, or is a `bool`.
        ValueError: If `share` is not finite or is outside 0 through 1. A
            share outside that range means that the amounts and their total
            disagree. That is a defect upstream, so the function rejects the
            share rather than printing it as a plausible share.
    """

    if isinstance(share, bool) or not isinstance(share, int | float):
        raise TypeError(f"a compartment's share is a number from 0 through 1, not {share!r}")

    if not isfinite(share) or not 0.0 <= share <= 1.0:
        raise ValueError(f"a compartment's share must be from 0 through 1, not {share!r}")

    whole = Decimal(PERCENT_PER_UNIT_FRACTION)
    step = Decimal(1).scaleb(-COMPARTMENT_SHARE_DECIMALS)
    percent = (Decimal(share) * whole).quantize(step, rounding=ROUND_HALF_EVEN)

    if percent == 0 and share > 0.0:
        return f"<{step:.{COMPARTMENT_SHARE_DECIMALS}f}%"

    if percent == whole and share < 1.0:
        return f">{whole - step:.{COMPARTMENT_SHARE_DECIMALS}f}%"

    return f"{percent:.{COMPARTMENT_SHARE_DECIMALS}f}%"


# A price per milliliter of liquid is shown to four significant figures
# (`docs/INTERFACE.md` § "Agent amounts in milliliters, and the cost",
# `PL-1P15`). A cost's decimals come from its currency, through
# `minor_unit_decimals`, so no constant here states them (`PL-7R8S`).
PRICE_PER_LIQUID_ML_SIGNIFICANT_FIGURES: Final = 4

# A value rounded to a step is off by at most half the step. A cost is shown to
# its minor unit only while the float that holds it is no coarser than that.
_HALF_A_STEP: Final = 0.5


def _require_currency_amount(amount: float, what: str) -> None:
    """Refuse an amount of money unless it is a finite number that is not negative.

    Raises:
        TypeError: If `amount` is not a number, or is a `bool`.
        ValueError: If `amount` is negative or not finite.
    """

    if isinstance(amount, bool) or not isinstance(amount, int | float):
        raise TypeError(f"{what} is a number, not {amount!r}")

    if not isfinite(amount) or amount < 0.0:
        raise ValueError(f"{what} must be finite and not negative, not {amount!r}")


def _require_currency_code(currency: str) -> None:
    """Refuse a currency that is not a str of three capital letters.

    Raises:
        TypeError: If `currency` is not a str.
        ValueError: If it is not three capital letters, the form of an
            ISO 4217 alphabetic code.
    """

    if not isinstance(currency, str):
        raise TypeError(f"a currency is an ISO 4217 code, not {currency!r}")

    if not is_currency_code(currency):
        raise ValueError(f"a currency is three capital letters, not {currency!r}")


def cost_is_exact_to_its_minor_unit(cost: float, currency: str) -> bool:
    """Return whether `cost` is held finely enough to be shown to its currency's minor unit.

    A float holds about 16 significant digits. Above about 3.5e13 USD, two
    neighboring floats are more than half a cent apart, so the cents shown
    would come from the float's rounding, not from the price. `cost_shown`
    shows no cost for such a cost, and `format_agent_cost` refuses one.
    The caller checks that `cost` is finite first.
    """

    minor_unit = DECIMAL_BASE ** -minor_unit_decimals(currency)

    return ulp(cost) <= minor_unit * _HALF_A_STEP


def format_agent_cost(cost: float, currency: str) -> str:
    """Render the cost of the delivered agent at the user's price, as money with its code first.

    The cost is rounded to its currency's minor unit, which
    `minor_unit_decimals` reads from CLDR's currency data. So 8.0703 is shown
    as `USD 8.07`, 123.454 as `USD 123.45`, 1234.5 as `USD 1234.50` and
    1099.98 yen as `JPY 1100`. Halves are rounded to even. A positive cost
    that rounds to zero is shown as `USD <0.01`, or `JPY <1`, so a run that
    has delivered agent never appears to have cost nothing. Exactly zero is
    shown as `USD 0.00`, the cost before any agent is delivered. The digits
    are not grouped in thousands, because the separator differs between
    regions and a comma reads as a decimal point in many of them. The
    currency is printed as its ISO 4217 code, never as a sign such as "$"
    that several currencies share (`docs/INTERFACE.md` § "A cost at the
    user's price").

    Args:
        cost: The cost, in `currency`.
        currency: The price's ISO 4217 alphabetic code, such as `USD`.

    Returns:
        The currency code and the rounded cost.

    Raises:
        TypeError: If `cost` is not a number or is a `bool`, or if `currency`
            is not a str.
        ValueError: If `cost` is negative or not finite, if `currency` is not
            three capital letters, or if `cost` is too large for
            `cost_is_exact_to_its_minor_unit`. The cost readout shows no cost
            in each case, so such a value arriving here is a defect upstream.
    """

    _require_currency_amount(cost, "a cost")
    _require_currency_code(currency)

    if not cost_is_exact_to_its_minor_unit(cost, currency):
        raise ValueError(
            f"a cost of {cost!r} {currency} is too large to show to its currency's minor unit"
        )

    decimals = minor_unit_decimals(currency)
    minor_unit = Decimal(1).scaleb(-decimals)
    # Adding 0.0 turns a negative zero into zero, so it never reads `USD -0.00`.
    rounded = Decimal(cost + 0.0).quantize(minor_unit, rounding=ROUND_HALF_EVEN)

    if rounded == 0 and cost > 0.0:
        return f"{currency} <{minor_unit:.{decimals}f}"

    return f"{currency} {rounded:.{decimals}f}"


def format_price_per_liquid_ml(price_per_ml: float, currency: str) -> str:
    """Render a price per milliliter of liquid agent, with its currency code and its unit.

    The price is rounded to `PRICE_PER_LIQUID_ML_SIGNIFICANT_FIGURES`
    significant figures, with halves rounded to even, and with no limit on
    the decimals. So 0.2047 is shown as `USD 0.2047 per mL of liquid`, and
    0.961360 as `USD 0.9614 per mL of liquid`. The unit says liquid, because
    a price per milliliter of vapor would be about 180 to 210 times smaller
    (`docs/INTERFACE.md` § "A cost at the user's price").

    Args:
        price_per_ml: The price of one milliliter of liquid agent, in
            `currency`. It is positive, because the store refuses a bottle
            price or a bottle volume that is not.
        currency: The price's ISO 4217 alphabetic code.

    Returns:
        The currency code, the rounded price and its unit.

    Raises:
        TypeError: In the same cases as `format_agent_cost`.
        ValueError: If `price_per_ml` is not positive and finite, or if
            `currency` is not three capital letters.
    """

    _require_currency_amount(price_per_ml, "a price per milliliter")
    _require_currency_code(currency)

    if price_per_ml == 0.0:
        raise ValueError("a price per milliliter must be positive, not 0.0")

    rounded, decimals = _round_to_figures(
        Decimal(price_per_ml), PRICE_PER_LIQUID_ML_SIGNIFICANT_FIGURES, None
    )

    unit = DisplayUnit.AGENT_LIQUID_MILLILITRES.label

    return f"{currency} {rounded:.{max(decimals, 0)}f} per {unit}"


# regex: a figure that the user types, such as a bottle price or a setting,
# may hold only digits, with at most one decimal point. A sign, an exponent, a
# thousands separator or a decimal comma is refused rather than guessed at,
# because "1,250" could mean 1250 or 1.25 (`PL-1P15`).
_ENTERED_FIGURE_PATTERN: Final = re.compile(r"[0-9]+(\.[0-9]*)?|\.[0-9]+")


def entered_figure(text: str) -> Decimal | None:
    """Return the number in a figure the user typed, or None where it is not a plain number.

    A plain number is digits with at most one decimal point, after any
    surrounding spaces are removed, such as `20.47`, `4.` or `.5`. The number
    is returned as a `Decimal`, so its digits are the digits typed and no
    binary rounding has happened yet. `format_entered_figure` writes a figure
    back in the same form.
    """

    figure = text.strip()

    if _ENTERED_FIGURE_PATTERN.fullmatch(figure) is None:
        return None

    return Decimal(figure)


def format_entered_figure(figure: float) -> str:
    """Render a figure the user entered, such as a bottle price, as the user typed it.

    The figure is not a model output, so no displayed precision applies to
    it. It is shown as the shortest decimal that converts back to the same
    float, in plain digits with trailing zeros dropped. That gives back the
    digits the user typed: 20.47 as `20.47`, 100.0 as `100` and 0.00005 as
    `0.00005`. It is never written with an exponent, because the price form
    refuses one, and the form is filled again from this text (`PL-1P15`).

    Raises:
        TypeError: If `figure` is not a number, or is a `bool`.
        ValueError: If `figure` is negative or not finite.
    """

    _require_currency_amount(figure, "an entered figure")

    return f"{Decimal(repr(float(figure))).normalize():f}"


def _round_to_figures(
    value: Decimal, figures: int, finest_decimals: int | None
) -> tuple[Decimal, int]:
    """Round a positive `value` to `figures` significant figures.

    The result also has at most `finest_decimals` decimal places. When
    `finest_decimals` is None, the number of decimal places has no limit.
    The value is rounded to the nearest figure, with halves rounded to even.
    The rounding mode set in the caller's decimal context has no effect.
    A value can round up into the next power of ten. At two figures, the
    first rounding turns 9.96 into 10.0, which shows three figures. So the
    function always rounds the value a second time, using the number of
    decimals that suits the power of ten of the first result, and 9.96
    becomes 10. When the first result keeps the value's power of ten, or is
    zero, the second rounding gives the same result.

    Returns:
        The rounded value and the number of decimals it has. The number of
        decimals is negative when the last figure is to the left of the units
        place.
    """

    def at_decade(exponent: int) -> tuple[Decimal, int]:
        decimals = figures - 1 - exponent

        if finest_decimals is not None:
            decimals = min(finest_decimals, decimals)

        return value.quantize(Decimal(f"1e{-decimals}"), rounding=ROUND_HALF_EVEN), decimals

    first, _ = at_decade(value.adjusted())

    return at_decade(first.adjusted())
