"""This module defines the names and units of a run's settings, and one recorded change.

It is the record half of a run's controls. It defines which settings exist
(`ControlInput`) and the unit each one is in (`CONTROL_INPUT_DISPLAY_UNITS`, with
its recorded spelling in `CONTROL_INPUT_UNITS`). It says which field of a
settings record holds each control's value (`control_value`). It also defines
`ControlChange`, one change that the running model actually saw. Nothing here
reads simulation state, holds a setting, or formats a value. This module imports no GUI toolkit.

`app/control_timeline.py` is the display half. It turns a recorded timeline into
the acts a user sees, and it names each control in the interface's own words.
That module imports these definitions from this one, and never the other way
round. So what a run records does not depend on the words chosen to show it.

**Why it is a module of its own rather than part of either.**
`app/controller.py` writes the record and `app/control_timeline.py` reads it. If
the definitions sat in either module, one import would point the wrong way. When
they were in the controller, every reader of a recorded change had to import the
UI-to-core boundary, which `PL-RD3B` separated. In the timeline, they would make
the controller import a module whose job is to format strings for display. A
leaf module that both of them import is the only place that keeps every import
pointing one way.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Final, Protocol

from anesthesia_sim.app.display_units import DisplayUnit
from anesthesia_sim.core.supported_ranges import CaseInstant, require_case_instant

__all__ = [
    "CONTROL_INPUT_DISPLAY_UNITS",
    "CONTROL_INPUT_UNITS",
    "ControlChange",
    "ControlInput",
    "ControlSettings",
    "control_value",
]


class ControlInput(StrEnum):
    """A setting the user can change during a run, under a stable identifier.

    The *value* of each member is what a recorded run stores, so it is chosen
    from the domain, not from whatever the accessor happens to be called in
    this release. That separation has already paid off. `PL-3TLK` and
    `PL-9SH6` renamed both of the forwarding setters these members stand for.
    `set_delivered_concentration` became
    `set_delivered_partial_pressure_fraction`, and the circuit fraction
    became `inspired_partial_pressure_fraction`. `PL-NJPB` then renamed the
    first setter again, to `set_delivered_concentration_percent`. A timeline
    that had stored accessor names would now carry three retired names in the
    history of every run recorded before the renames. The member names
    followed the code, but the stored strings did not change.

    `DELIVERED` is the vaporizer dial. It is the concentration delivered into
    the circuit, which is not the same quantity as the inspired concentration
    that the circuit reaches. Naming it for the dial would have tied it to one
    machine's control rather than to the quantity the model applies. Its
    recorded value is the percent the dial was set to, which is the value the
    circuit stores (`PL-NJPB`). So every control's value is recorded in the
    unit it was set in.

    There are four live controls, and there is no fifth. A `CIRCUIT_VOLUME`
    member was defined here until `PL-GYH2` established the circuit volume as
    a fixed model parameter rather than a control. The member was written
    only by `SimulationController.set_circuit_volume`, an app-layer setter
    that no interface control ever called. Retiring the setter left an
    identifier for a change that a run can no longer undergo. Removing the
    member costs no recorded history. A timeline is kept in memory and cleared
    with the run that recorded it. It is never persisted, so no stored run
    carries the string.
    """

    FRESH_GAS_FLOW = "fresh_gas_flow"
    DELIVERED = "delivered"
    ALVEOLAR_VENTILATION = "alveolar_ventilation"
    CARDIAC_OUTPUT = "cardiac_output"


# The unit of each control's recorded values. It is declared once, here, and carried
# onto every entry that records a value. Two properties are wanted at the same time,
# and neither is enough alone. A single table can be audited at a glance, and it
# cannot drift between the recorder and the reader. That is why
# `chart_frame.COMPARTMENT_TRACES` is one table rather than six call sites. A unit
# carried *on* each entry makes each recorded change describe itself, so a stored run
# needs no table to be read. A displayed line takes its unit from this table, through
# `control_timeline.format_control_value`. `CLAUDE.md`'s safety-critical standard
# asks for explicit units and for each displayed value to be traceable to its unit.
# The table and the unit on each entry together meet both requirements.
#
# The values are the model's own units, not the interface's. The delivered
# concentration is stored as the percent the core is set with, which is the percent
# that was dialed (`PL-NJPB`). So re-applying a recorded timeline is a sequence of
# setter calls with the numbers already in them. That reconstruction property is what
# the record exists for. The percent a user sees is rendered by the same formatter
# that every other concentration goes through.
#
# Each control's unit is one `DisplayUnit` member, and the panel's slider label reads
# that member too (`dashboard_frame.ParameterControl.unit`). So the label beside a
# slider and the unit on its recorded changes are two spellings of one member. They
# cannot name different units (`PL-Q3G9`).
CONTROL_INPUT_DISPLAY_UNITS: Final[Mapping[ControlInput, DisplayUnit]] = {
    ControlInput.FRESH_GAS_FLOW: DisplayUnit.FLOW,
    ControlInput.DELIVERED: DisplayUnit.CONCENTRATION,
    ControlInput.ALVEOLAR_VENTILATION: DisplayUnit.FLOW,
    ControlInput.CARDIAC_OUTPUT: DisplayUnit.FLOW,
}
CONTROL_INPUT_UNITS: Final[Mapping[ControlInput, str]] = {
    control: unit.recorded for control, unit in CONTROL_INPUT_DISPLAY_UNITS.items()
}


class ControlSettings(Protocol):
    """A record that holds the value of each of the four controls, in the unit it was set in.

    Two record types match this protocol. `UptakeEquationSettings` holds the settings
    that the model computes a stretch of the run under. `RunSettings` holds the values
    that the setting controls show. Both store each value under the same field name
    and in the unit given in `CONTROL_INPUT_DISPLAY_UNITS`.
    """

    @property
    def fresh_gas_flow_l_min(self) -> float: ...

    @property
    def delivered_concentration_percent(self) -> float: ...

    @property
    def alveolar_ventilation_l_min(self) -> float: ...

    @property
    def cardiac_output_l_min(self) -> float: ...


# The name of the settings field that holds each control's value. A refusal from the
# core names the field it refused by this name (`SettingOutsideRange.quantity`), so
# the interface rewords a refusal for a control only when the refusal is about that
# control's own field (`PL-8QFW`). `control_value` reads each field by this name.
CONTROL_INPUT_FIELDS: Final[Mapping[ControlInput, str]] = {
    ControlInput.FRESH_GAS_FLOW: "fresh_gas_flow_l_min",
    ControlInput.DELIVERED: "delivered_concentration_percent",
    ControlInput.ALVEOLAR_VENTILATION: "alveolar_ventilation_l_min",
    ControlInput.CARDIAC_OUTPUT: "cardiac_output_l_min",
}


def control_value(settings: ControlSettings, control: ControlInput) -> float:
    """Return the value that `settings` holds for `control`, in the unit the control was set in.

    `CONTROL_INPUT_FIELDS` is the one place that says which settings field
    holds each control's value, and this function reads that field. The
    controller calls it to work out which changes a branch starts with.
    `dashboard_frame.setting_readouts` calls it to get the value shown beside
    each slider. So a control's recorded change and its readout come from the
    same field (`PL-000W`).

    The function returns the value as it was set, not a converted value. So the
    result compares exactly equal to the value that a setter recorded. For
    example, the delivered concentration is returned as the percent that was
    dialed (`PL-NJPB`).

    Every field in `CONTROL_INPUT_FIELDS` is a property of the
    `ControlSettings` protocol, so the attribute named exists on each record
    that matches it. A fifth control has no entry until the table names its
    field, and reading its value raises `KeyError` until then.
    """

    value: float = getattr(settings, CONTROL_INPUT_FIELDS[control])

    return value


@dataclass(frozen=True, slots=True)
class ControlChange:
    """One setting change the running model actually saw.

    A change is recorded per change rather than per user gesture, because the
    model integrates whatever value is in place at each step. A dial stepped
    by eight arrow-key presses at eight simulated instants gives eight
    different settings that the run was computed under. A record that
    kept only the endpoint would not reproduce the run it claims to describe.
    A drag applies once, on release, so it records one change (`PL-5B1N`).

    `adjustment` makes that faithful record readable. It groups the changes
    that the interface reports as one act, so a user can see one adjustment
    where the model saw several settings. It is assigned from the input
    boundary that the interface reports, not guessed from the timing of the
    entries. So two separate drags of the same dial are two adjustments,
    however close together they fall. Key presses, wheel notches and clicks
    on the track report no boundary, so today they join the open adjustment
    on the same control (`PL-0T2H`).

    Raises:
        TypeError: If `elapsed_s` was not built as a `CaseInstant`, because
            then nothing has checked it against the supported run length
            (`core/supported_ranges.py`, `PL-RCYZ`).
    """

    elapsed_s: CaseInstant
    """The simulated time at which the change took effect, in seconds.

    It is the instant that the running state had reached. So it is a
    `CaseInstant`, like every other value that records such an instant.
    """
    adjustment: int
    """Which user adjustment this change belongs to. See the class docstring."""
    control: ControlInput
    previous_value: float
    new_value: float
    unit: str
    """The unit both values are in, from `CONTROL_INPUT_UNITS`."""

    def __post_init__(self) -> None:
        require_case_instant("elapsed_s", self.elapsed_s)
