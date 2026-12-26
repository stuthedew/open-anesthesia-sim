"""The simulation controller, which is the boundary between the user interface and the core.

`SimulationController` owns the run, pause and reset state. It applies the settings a user
chooses to the scientific core, and it exposes read-only `SimulationSnapshot`s for the view
to render. It performs no physiological calculations of its own and holds no default values
of its own. Every setting the user has not specified comes from the core, which builds it
from the versioned data files.

The vocabularies used to *address* a run are not defined here. This module imports them like
any other dependency. `app/control_record.py` defines what a run can be set to and what a
setting change records. `app/run_series.py` defines what a trace names and what one drawn
frame reads (`PL-RD3B`). Neither module imports this one, so code that reads either of them
does not also depend on the controller.
"""

import logging
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, fields, replace
from itertools import pairwise
from math import ceil, floor, isfinite
from types import MappingProxyType
from typing import Final

import numpy as np
import numpy.typing as npt

from anesthesia_sim.app.bookmarks import (
    BookmarkCrossing,
    BookmarkSet,
    BookmarkStandings,
    MacTarget,
    MarkStanding,
    TimeBookmark,
)
from anesthesia_sim.app.branch_controls import FORK_POINT_LABEL, HERE_FORK_NAME, TAKE_FORK_LABEL
from anesthesia_sim.app.chart_time_base import (
    drawn_seconds,
    extreme_seconds,
    grid_spacing_s,
    wash_in_crossing_seconds,
)
from anesthesia_sim.app.control_record import (
    CONTROL_INPUT_UNITS,
    ControlChange,
    ControlInput,
    control_value,
)
from anesthesia_sim.app.control_timeline import CONTROL_INPUT_LABELS
from anesthesia_sim.app.failures import FailureKind

# This module imports `mac_multiple` rather than writing an inverse transform here,
# and the import matters. `mac_multiple` contains the whole arithmetic of the second
# display unit in one place. So a target held in multiples of MAC is compared with a
# compartment through the same divisor through which the readout beside it is drawn. Converting
# the *target* down into a partial-pressure fraction here would make a second copy of
# that arithmetic. `CLAUDE.md` treats a correct number reached through the wrong
# divisor as a safety failure, not a rounding error. This module uses nothing else
# from `app/formatting.py`, because it builds no strings.
from anesthesia_sim.app.formatting import format_elapsed, mac_multiple
from anesthesia_sim.app.run_series import (
    COMPARTMENT_FRACTION_NAMES,
    COMPARTMENT_QUANTITIES,
    COMPARTMENT_STATE_INDEX,
    DrawnWindow,
    RecordedQuantity,
)
from anesthesia_sim.app.wash_in import (
    is_ventilated,
    is_wash_in,
    wash_in_quotient,
    wash_in_quotients,
)
from anesthesia_sim.core.agent_amount import AgentAmount
from anesthesia_sim.core.agent_simulation_validation import AgentSimulationValidationResult
from anesthesia_sim.core.concentration import (
    Fraction,
    MacMultiple,
    MacPercent,
    Percent,
    fraction_from_percent,
)
from anesthesia_sim.core.exceptions import (
    SimulationConfigurationError,
    SimulationDomainLimitError,
    SimulationExecutionError,
)
from anesthesia_sim.core.governing_equations import (
    FRACTION_STATE_NAMES,
    StateVector,
    TissueGroupEquationSettings,
    UptakeEquationSettings,
)
from anesthesia_sim.core.liquid_agent import VapourPerLiquid
from anesthesia_sim.core.mac import PatientMac, mac_for_patient
from anesthesia_sim.core.numerical_envelope import CompartmentVolume
from anesthesia_sim.core.parameters import MacAwakeReference
from anesthesia_sim.core.prediction import predicted_states, predicted_states_at
from anesthesia_sim.core.run_definition import RunDefinition, RunSegment
from anesthesia_sim.core.simulation import SimulationState
from anesthesia_sim.core.simulation_step import SIMULATION_STEP_S
from anesthesia_sim.core.stored_states import Keyframe, StoredStates
from anesthesia_sim.core.supported_ranges import (
    MAXIMUM_ELAPSED_SIMULATION_TIME_S,
    AlveolarVentilation,
    CardiacOutput,
    CaseInstant,
    FreshGasFlow,
    StepCount,
    require_supported_run_length,
)
from anesthesia_sim.core.units import SECONDS_PER_HOUR
from anesthesia_sim.core.uptake_system import AgentUptakeSystem, load_uptake_system_parameters
from anesthesia_sim.core.validation import require_nonnegative_finite

_PredictionKey = tuple[str, UptakeEquationSettings, int, StateVector, int, int]
"""Every input a preview's drawn window is computed from (`SimulationController.preview_window`)."""

PREVIEW_EXACT_S = int(SECONDS_PER_HOUR)
"""How many seconds past the reach a preview predicts one second at a time, then per column.

Within this span the preview takes a one-second step for each second, so it
draws the second of each peak and trough between two chart columns. Past it,
it predicts only the chart's columns and its right edge. The project owner
chose this on 2026-11-21 (`PL-Z6C8`, over one value per column for the whole
preview and over one-second steps to the right edge). A 43 200-second
one-second prediction took 0.26 s and stalled a held drag on long time bases.
A preview drawn one value per column falls short of a peak by up to 0.17
percentage points in the first hour after a setting change, and by at most
1.9e-6 after it. That was measured for each shipped agent under eight setting
changes, with columns from 43 s to 579 s apart, the widest a chart draws
(`PL-Z6C8`, 2026-11-21).
"""


_LOG: Final = logging.getLogger(__name__)

# The way out that a refused branch names when an earlier point is still
# open to it. It names the controls by their words on screen, because a
# user reads the refusal in the Branch View beside them (`PL-3JTH`).
_BRANCH_AT_AN_EARLIER_POINT: Final = (
    f'an earlier setting change or mark can still be chosen under "{FORK_POINT_LABEL}" and '
    f'branched at with "{TAKE_FORK_LABEL}"'
)


@dataclass(frozen=True, slots=True)
class RemovedMark:
    """A mark that one run removed, with what that run needs to put it back as it was.

    `SimulationController.remove_time_bookmark` and `remove_mac_target`
    return one, and `SimulationController.restore_mark` takes it back
    (`PL-5GX4`). Removing a mark also drops what the run did with it
    (`_forget_unmarked`). A mark added back without that record would show a
    target the run reached as not yet reached. So the record keeps whether
    the run had reached the mark, and which of the controller's runs had.

    Attributes:
        mark: The mark as the run held it.
        position: Its row in its list, counted from 0.
        reached: Whether the run had passed the instant, or had crossed the
            height, when the mark was removed. `restore_mark` puts back only
            a height's record, because the run's clock decides an instant's
            standing again.
        run_number: Which run on the controller removed it
            (`SimulationController.runs_discarded`). A reset or an agent
            change begins a new run, whose standings owe nothing to the old
            one.
    """

    mark: TimeBookmark | MacTarget
    position: int
    reached: bool
    run_number: int


@dataclass(frozen=True, slots=True)
class RunStatus:
    """Whether the run is advancing and, if not, why: the three facts that describe a halt.

    `SimulationController.status()` builds one from the controller's own
    run-state fields and the run-length guard. It builds no compartment
    value, so a caller can read a `RunStatus` for a run whose `snapshot()`
    raises. `run_presentation.halted_run` needs that, because the
    snapshot's own `Fraction`s are among the values that can cause a halt
    (`PL-7DJK`). `RunSettings` extends this class, and `SimulationSnapshot`
    extends `RunSettings`. So `dashboard_frame.status_word`, `transport` and
    `notice` accept any of the three, and a frame that drew reads the three
    facts from the snapshot it drew from.
    """

    is_running: bool
    """Whether the run is advancing. `False` for a pause and for both halts."""
    supported_limit_reason: str | None
    """Why the run is stopped at a declared limit of the model's domain, or
    `None` if it is not.

    A non-`None` value means the run is at the supported run length, where
    the core would reject the next step. The run has stepped there. A fork
    there is rejected, so no branch opens on the limit (`PL-5291`,
    `PL-VHQX`).
    `is_running` is `False`, but this state is neither a pause nor a
    failure. Nothing was miscalculated and no step was rolled back. Every
    value in the snapshot comes from a completed step, at a simulated time
    inside the supported span. What has ended is the claim that a further
    step would represent a patient.

    This field is separate from `failure_reason` because the interface must
    not present the two states alike. If the simulator stopped exactly where
    `docs/INTERFACE.md` § "What happens when a run reaches the limit" says it should,
    telling a user that it broke would misrepresent a correct model as a
    defective one. The reverse mistake would be worse. Both fields are `None`
    for a run that is merely paused.
    """
    failure_reason: str | None
    """Why the run stopped abnormally, or `None` if it did not.

    A non-`None` value means that a step, a setting, or a value the
    interface built raised an error, and the session is halted.
    `is_running` is `False`, but this state is not the same as a user
    pause, and the interface must not present it as one.

    Every other field in the snapshot still comes from a completed step.
    `AgentUptakeSystem.advance()` rolls a failed step back, and elapsed
    time advances only after that call returns. So a halted session reports
    the last step that finished, at the simulation time it finished at,
    rather than a step abandoned partway through.
    """
    rejected_accounting: AgentSimulationValidationResult | None = field(kw_only=True)
    """The failing accounting check of the step that halted the run, or `None`.

    It is set only when a step's agent accounting failed its check. That step
    is rolled back, so the run's own accounting describes the last completed
    step again, and that step passed. This field keeps the rejected step's
    verdict and totals, which `dashboard_frame.accounting` shows in place of
    the restored ones. Without this field, the panel read "Valid" under a
    banner saying that the accounting had failed (`PL-HF4B`). The field has no
    default, so a constructor call that leaves it out fails instead of
    reporting no failure.
    """
    failure_kind: FailureKind | None = field(kw_only=True)
    """The kind of failure that halted the run, or `None` if it did not fail.

    The banner tells the user what kind of fault it was in plain words,
    from this field, and `failure_reason` keeps the exception's own message
    for the details under the banner (`PL-XWCH`). The kind is recorded with
    the reason when the run halts, so it is never read back out of the
    reason's text. It has no default, for the same reason as
    `rejected_accounting`.
    """

    def __post_init__(self) -> None:
        """Refuse a failure reason without its kind, or a kind without its reason.

        Raises:
            ValueError: One of `failure_reason` and `failure_kind` is None and
                the other is not.
        """

        if (self.failure_reason is None) != (self.failure_kind is None):
            raise ValueError(
                "a run's failure needs both its reason and its kind, but it has "
                f"failure_reason={self.failure_reason!r} and failure_kind={self.failure_kind!r}"
            )


@dataclass(frozen=True, slots=True)
class RunSettings(RunStatus):
    """The agent and the four settings in force on the run, which the setting controls show.

    `SimulationController.settings()` builds one from the agent the run was
    given and the settings its compartments hold. Each value is a checked
    type, a string the controller holds, or one of the accepted range's two
    floats. It builds no compartment value, so like `RunStatus` it can be
    read for a run whose `snapshot()` raises. `dashboard_frame.setting_readouts`
    accepts it, and that lets `run_presentation.halted_run` build every dial from
    the values the run holds. Without it, a dial dragged into a halt kept
    the value from before the drag printed above it, because no frame
    followed to rewrite it (`PL-85LJ`). `RunRecord` extends this class, and
    `SimulationSnapshot` extends `RunRecord`, so a frame that drew reads the
    settings from the snapshot it drew from.
    """

    agent_id: str
    agent_display_name: str
    max_delivered_concentration_percent: Percent
    agent_mac_percent: MacPercent
    """The running agent's 1 MAC for this run's patient, as a percent of one atmosphere.

    Exposed because the interface displays every compartment in multiples
    of it as well as in percent, so it is the divisor of a clinically
    meaningful displayed value rather than only the starting position of
    the vaporizer dial. It travels in the snapshot, beside the
    concentrations it scales and the agent it belongs to, so a readout
    cannot be produced from one agent's concentration and another agent's
    MAC — which would be the correct number under the wrong label that
    `CLAUDE.md` treats as a safety failure.

    `core/mac.py`'s `mac_for_patient` builds it, with `agent_mac_age_years`
    below. `docs/INTERFACE.md` § "MAC multiples as a display unit" states what
    the quotient asserts, and `docs/PARAMETERS.md` § "Delivery-limit and
    MAC parameters" holds the value's provenance.
    """
    agent_mac_age_years: int
    """The age, in years, that `agent_mac_percent` is the MAC for.

    MAC falls with age, so a MAC printed without its age leaves a user
    unable to tell which patient the divisor describes. The `1 MAC` reference
    beside the chart prints it (`formatting.format_mac_reference`). It is 40
    on every run, because the reference adult records no age and the simulator
    uses the MAC at age 40 for it. Both fields come from one `PatientMac`, so they
    cannot describe two different patients.
    """
    fresh_gas_flow_l_min: FreshGasFlow
    accepted_fresh_gas_flow_range_l_min: tuple[float, float]
    """The lowest and highest fresh gas flow this run's circuit accepts, in L/min.

    The value is `BreathingCircuit.accepted_fresh_gas_flow_range_l_min`, read
    from the circuit in force. It is the model's envelope narrowed to the
    declared range of the mounted machine. It travels beside the flow for the
    same reason that `max_delivered_concentration_percent` travels beside the
    dial. The control that offers the setting reads its bounds from here, so
    it offers no flow that this machine rejects (`PL-7CRY`).
    """
    delivered_concentration_percent: Percent
    alveolar_ventilation_l_min: AlveolarVentilation
    cardiac_output_l_min: CardiacOutput

    @property
    def delivered_partial_pressure_fraction(self) -> Fraction:
        """The delivered fraction of an atmosphere, derived from the percent dialed.

        The snapshot carries the dial as the circuit holds it, which is the
        percent it was set to. So the dial is drawn from the value that was
        dialed, not from a fraction multiplied back to a percent (`PL-NJPB`).
        """

        return fraction_from_percent(self.delivered_concentration_percent)


@dataclass(frozen=True, slots=True)
class RunRecord(RunSettings):
    """The run's settings and every change made to them.

    Like `status()` and `settings()`, `SimulationController.record()` builds
    one without computing any compartment value. So it can be read for any
    run on every render tick, which is its purpose. `SimulationView.render_tick`
    draws a frame whenever a displayed run's record differs from the one its
    view last wrote. A run can change without anything asking for a frame,
    for example when it halts on a mark or reaches the supported run length
    inside `RunView.step_tick`. Such a run is redrawn on the next tick, and
    that code path does not have to remember to ask (`PL-X7D5`, `PL-T995`).
    `SimulationSnapshot` extends this class, so a frame that drew states the
    record it drew from.
    """

    control_timeline: tuple[ControlChange, ...]
    """Every setting change this run has seen, oldest first.

    It is empty for a trunk that nobody has touched. `reset()` clears it with
    the rest of the run, and so does a change of agent. A setting that the
    core refused is not in the timeline, because that setting never took
    effect and so is not part of the run.

    **A branch's timeline starts with the entries it opened with**
    (`PL-ZR49`). They are copies of the parent's own changes at the fork
    (`RunRecord.opened_with`). For a fork after the case's opening, each copy
    records a setting that the parent changed while it stood at the fork.
    For a fork at the case's opening, each copy records a setting that the
    parent changed before Start, as a change from the value that the
    parent's timeline starts from. A reset of the branch keeps these
    entries. After them, the timeline records each setting that the user
    has changed away from the value that the branch opened under.
    """

    opened_with: tuple[ControlChange, ...]
    """The entries that the control timeline held when this run first opened.

    It is empty on a trunk. A trunk has no parent, so it opens under its own
    settings and records nothing at its opening. A branch opens with a copy
    of each change that its parent recorded at the fork, numbered as the
    branch's own first adjustments (`PL-ZR49`). Those entries are part of
    where the branch began, not something done to it since.
    `changes_since_opening` is the timeline without them.

    No later change merges into one of these entries or removes it. A change
    that the user makes at the fork is recorded as an entry of its own
    after them (`_record_in_timeline`), and a reset of the branch keeps them.
    So the branch's "Control changes" panel always states the setting that
    the branch opened under. A user who sets a dial back to the parent's
    earlier value has made a change of their own, and it counts as work on
    the branch.
    """

    @property
    def changes_since_opening(self) -> tuple[ControlChange, ...]:
        """Return the timeline's entries that this run did not open with, oldest first.

        `SimulationSnapshot.has_recorded_run` reads this to decide whether a
        run holds anything that a reset would destroy (`PL-ZR49`). The trunk's
        Reset asks the user a question before it discards a branch. That
        question counts every entry in the branch's timeline, not only the
        entries returned here, because the branch's "Control changes" panel
        lists every entry.

        Nothing changes an opened entry once it is recorded
        (`RunRecord.opened_with`). So the opened entries are found by plain
        equality. Every other entry is a change that the user made on this
        run and has kept. A change set back to the value it started from is
        removed (`_record_in_timeline`). So the sequences "change, reset,
        change back" and "change, change back, reset" leave the same timeline
        and return the same result.
        """

        return tuple(change for change in self.control_timeline if change not in self.opened_with)

    def run_record(self) -> RunRecord:
        """Return this record as a plain `RunRecord`, without any field a subclass adds.

        Dataclass equality compares only instances of the same class, so a
        snapshot never equals the record it extends. A view stores the result
        to compare with `SimulationController.record()` later.
        """

        return RunRecord(**{field.name: getattr(self, field.name) for field in fields(RunRecord)})


@dataclass(frozen=True, slots=True)
class CompartmentAgentAmounts:
    """The agent that each of the six compartments holds, in liters of vapor.

    Each amount is $`M_x`$ of `docs/MODEL.md` § "Agent amount". It is the
    volume that the compartment's agent would take up as pure vapor at
    20 °C and 760 mmHg, dry. It describes the amount that the model stores,
    not a volume of gas in the body, because the agent in blood and tissue
    is dissolved. `SimulationController.snapshot()` reads each amount from
    that compartment's `agent_amount_l` in `core/`, so nothing here computes
    an amount (`PL-KFTM`).

    **Keyed by compartment, not ordered.** A container on the compartment
    schematic (`app/compartment_schematic.py`, `PL-RNYV`) looks up its amount
    by the compartment it draws. If the lookup were by position, an edit to
    either the record or the schematic could shift a container onto its
    neighbor's amount. A correct amount under the wrong compartment's label
    is a safety failure. The key protects only the lookup, not the pairing
    behind it. `SimulationController.snapshot()` pairs each key with its
    `core/` compartment by hand, and
    `tests/reference/test_compartment_amounts_against_oracles.py` is the test
    that catches a wrong pairing. The keys are
    `run_series.COMPARTMENT_QUANTITIES`, in that order, so a View that lists
    every compartment lists them in the same order as the chart. When the
    model holds more than one substance, the same record will be keyed by
    substance as well, instead of gaining new fields.

    The record holds the six amounts and not their total. The total is the
    snapshot's `stored_agent_l`, which `core/` sums once
    (`AgentUptakeSystem.total_stored_agent_l`). A unit test checks that the
    six amounts sum exactly to that total. So the six shares on the
    schematic are fractions of the same total that the accounting panel
    shows.

    Attributes:
        amounts_l: Each compartment's amount, in liters of vapor, keyed by
            the compartment's `RecordedQuantity`.
    """

    amounts_l: Mapping[RecordedQuantity, float]

    def __post_init__(self) -> None:
        """Reject a record unless it holds exactly the six compartments, each with a valid amount.

        The record is read-only once built. It keeps a copy of the mapping
        behind a `MappingProxyType`, so if the caller later edits the mapping
        it passed in, no amount on a snapshot changes.

        Raises:
            SimulationConfigurationError: If the keys are not
                `COMPARTMENT_QUANTITIES` in that order, or if an amount is
                negative or not finite. A missing compartment would leave a
                container with nothing to show, and a negative amount is no
                quantity of agent at all.
            TypeError: If an amount is not a number.
        """

        if tuple(self.amounts_l) != COMPARTMENT_QUANTITIES:
            expected = ", ".join(quantity.value for quantity in COMPARTMENT_QUANTITIES)
            given = ", ".join(str(quantity) for quantity in self.amounts_l)
            raise SimulationConfigurationError(
                f"a record of compartment amounts must hold {expected}, in that order, "
                f"and this one holds {given or 'none'}"
            )

        for quantity, amount_l in self.amounts_l.items():
            require_nonnegative_finite(f"{quantity.value} agent amount in liters", amount_l)

        object.__setattr__(self, "amounts_l", MappingProxyType(dict(self.amounts_l)))

    def of(self, compartment: RecordedQuantity) -> float:
        """Return the agent that `compartment` holds, in liters of vapor.

        Raises:
            SimulationConfigurationError: If `compartment` is not one of the
                six compartments, such as `RecordedQuantity.WASH_IN_RATIO`.
                That member is a quotient of two compartments and holds no
                agent, so no amount can be returned for it.
        """

        if compartment not in self.amounts_l:
            raise SimulationConfigurationError(
                f"{compartment.value} is not a compartment and holds no agent amount"
            )

        return self.amounts_l[compartment]


@dataclass(frozen=True, slots=True)
class SimulationSnapshot(RunRecord):
    """Read-only simulation data exposed to the user interface.

    A `RunRecord` with everything else the interface draws. The inherited
    fields come first: the run state, the settings and the setting changes.
    The rest follow. Only `SimulationController.snapshot()` builds one in
    `src/`, and it passes every field by keyword, so no caller relies on the
    field order.
    """

    elapsed_s: CaseInstant
    began_at_s: CaseInstant
    """The case instant at which this run began: zero on a trunk, the fork on a branch.

    It is on the case's own time axis, like `elapsed_s`, and it is the value
    that `SimulationController.began_at_s` returns. It travels beside the
    elapsed time it bounds because `has_recorded_run` reads the two together.
    A branch is built already standing at its fork, so an elapsed time above
    zero says nothing about whether anyone has touched it (`PL-7TBQ`).
    """
    agent_mac_awake: MacAwakeReference
    """The running agent's population MAC-awake, as a fraction of its MAC.

    It travels as one object rather than as two loose floats. It travels
    beside `agent_mac_percent` for the reason that field gives. The chart's
    reference band is `fraction_of_mac` times that divisor, so pairing one
    agent's MAC-awake with another agent's MAC would draw a correct number
    at the wrong height on a labeled axis.

    The interface reads this value, and `core/` does not. No governing
    equation uses MAC-awake, just as none uses `mac_percent`.
    `docs/INTERFACE.md` § "MAC-awake and 1 MAC as chart references" states what
    the band asserts, which trace it is read against, and why it is not a time
    to wake-up.
    """
    circuit_volume_l: CompartmentVolume
    # The six compartment values below all belong to the agent that `agent_id`
    # names. They are flat, named floats. The recorded run took a different
    # shape at `PL-W3DD`: a mapping keyed by substance. The difference is
    # deliberate, not unfinished (`PL-TCD1`, decided 2026-09-13).
    #
    # `ROADMAP.md` § "Designed for forking" already decided this case. It lists
    # this structure among the things not designed for in advance: "What is
    # deliberately *not* designed for in advance: per-compartment agent amounts
    # in the snapshot ... The distinction is whether retrofitting invalidates
    # recorded runs or merely adds a field." A snapshot is one instant's
    # transient state, so reshaping it when a second substance arrives
    # invalidates nothing. The recorded run's row was the opposite case, so it
    # was rightly reshaped first.
    #
    # The real problem was that one frame described the run in two
    # vocabularies. The chart named the substance it drew, and the numbers
    # beside it did not. The fix is to name the substance in both places.
    # These values travel with `agent_id` and `agent_display_name` above, for
    # the same reason that `agent_mac_percent` does.
    # `dashboard_frame.substance_heading` labels the readout row with the
    # substance, and `run_view` places that label, so a user does not have to
    # remember the substance from the agent selector.
    #
    # When the model holds N substances present at the same time (`ROADMAP.md`
    # Phase 1, ahead of planned item 6), a mapping is the right shape, and it
    # replaces this block.
    #
    # The compartment schematic is the consumer that the quoted roadmap line
    # was waiting for, so each compartment's agent amount now travels too
    # (`compartment_agent_amounts`, `PL-KFTM`). It travels as one keyed record
    # rather than as six more flat floats, because the record can later be
    # keyed by substance without new fields. The six fractions stay flat until
    # the second substance arrives.
    inspired_partial_pressure_fraction: Fraction
    alveolar_partial_pressure_fraction: Fraction
    mixed_venous_partial_pressure_fraction: Fraction
    vessel_rich_partial_pressure_fraction: Fraction
    muscle_partial_pressure_fraction: Fraction
    fat_partial_pressure_fraction: Fraction
    reaching_alveolar_ventilation_l_min: AlveolarVentilation
    """The alveolar ventilation of the step that reached `elapsed_s`, in L/min.

    The six fractions above are the state that step stored, so this is the
    ventilation they were produced under. It differs from
    `alveolar_ventilation_l_min`, the ventilation from now on, only at the
    second a change to it was made. The wash-in caption reads it, as each
    column of the wash-in plot reads the same value for its own state, so the
    caption and the trace's end agree about whether the ratio is a wash-in
    fraction (rule 3 of `app/wash_in.py`, `PL-49D5`). At the second the run
    opened, no step has reached the state, and this is the first stretch's
    setting, which a change made before the first step replaces
    (`RunDefinition.reaching_segment_at`). A run opens at 0 s with no agent in
    the circuit, so rule 1 decides the caption there before this value is
    read.
    """
    delivered_agent_l: float
    agent_vapour_per_liquid: VapourPerLiquid
    """The milliliters of the running agent's vapor that one milliliter of its liquid gives.

    The value is `AgentParameters.vapour_volume_per_liquid_volume`, at the
    model's reference condition of 20 °C and one standard atmosphere
    (`core/liquid_agent.py`). The agent cost View divides `delivered_agent_l`
    by it to show the delivered agent as liquid (`PL-B396`). It travels in the
    snapshot beside the agent and the amount it converts, so that all three
    always belong to the same agent. `agent_mac_percent` is carried for the
    same reason. Sevoflurane vapor converted with desflurane's ratio would
    come out about 13 % too low, under a correct-looking label.
    """
    exhausted_agent_l: float
    compartment_agent_amounts: CompartmentAgentAmounts
    """The agent that each compartment holds, in liters of vapor.

    The compartment schematic labels each container with its compartment's
    amount (`app/compartment_schematic.py`, `PL-RNYV`). The schematic
    divides each amount by `stored_agent_l` for that compartment's share
    (`PL-S79P`, `PL-8PL4`). The amounts sum to `stored_agent_l` exactly.
    """
    stored_agent_l: float
    """All the agent that the circuit and the patient hold, in liters of vapor.

    It is the same value that the accounting check uses: the one sum of the
    six compartments' amounts, computed in `core/`. It is read here rather
    than summed again from `compartment_agent_amounts`, so the accounting
    panel's stored total and its unaccounted residual come from one sum
    (`PL-KFTM`).
    """
    unaccounted_agent_l: float
    agent_accounting_passes_validation: bool
    bookmarks: BookmarkSet
    """The instants and the heights this run is marked at, in two collections.

    This field is the opposite kind of thing to `control_timeline`, which
    `RunRecord` carries. The timeline records what was done to the run. This
    field is the set of questions still being asked of the run. Nothing here
    has happened yet, and nothing here changes a run.

    The bookmarks survive events that clear the timeline. `reset()` and
    `set_agent` both keep them, for the same reason they keep the settings,
    and a branch opens with a copy of its trunk's bookmarks. `app/bookmarks.py`
    gives the argument for each case. Whether a run has *reached* a mark is
    the subject of `PL-CTD7`, and this field does not report it.
    """
    bookmark_halt: BookmarkCrossing | None
    """The marks the run is halted on, or `None` if it is not halted on any.

    It is set on the step that crossed the marks and cleared by the run's
    next step, so a user sees it exactly while the run stands on the
    crossing. `is_running` is `False` alongside it, and the state is an
    ordinary pause. Start resumes the run, and resuming does not count the
    crossing it halted on again (`MacTarget.crossed_between`).

    `instant_s` is the completed step's own instant. So it is the whole
    second on which the marks were crossed, and not the later second on which
    a tick of several steps ends. That precision is the whole of what
    `PL-CTD7` provides, and
    `docs/INTERFACE.md` § "Halting on a marked crossing" states it.
    """
    bookmark_standings: BookmarkStandings
    """Where the run stands on each mark in `bookmarks`, keyed by the mark.

    This is the other half of the question that `bookmarks` asks. That field
    holds what the user marked, and this one holds where the run stands
    on each mark. There are six possible results rather than two. "Not
    reached", "not reached yet" and "already behind the clock" are different
    claims, and a row that merged them would tell a user to wait for
    something that cannot arrive. `bookmarks.MarkStanding` gives the argument
    for each result. It also explains why a marked instant and a marked height
    are described in different words.
    """

    @property
    def stopped_on_mark(self) -> bool:
        """Return whether a step of this run halted it on a mark, so that it stands on the crossing.

        `bookmark_halt` alone does not decide this. A branch opens standing on
        the step that reached its fork, and that step's crossing is the
        branch's halt record (`PL-3K9B`). But the step was the parent's, so a
        branch at its fork has not been stopped by anything. Its status word
        must still say that it is paused (`PL-QBQX`). A branch at its fork
        stands at `began_at_s`, and every step of its own moves it past that
        instant. The comparison is exact for the reason `has_recorded_run`
        gives. A trunk's halt record is set only by a halting step, because
        no step ends at 0 s.
        """

        return self.bookmark_halt is not None and self.elapsed_s != self.began_at_s

    @property
    def has_recorded_run(self) -> bool:
        """Return whether this run holds anything that starting over would destroy.

        It is true once the run has advanced past its own beginning, or once
        it has recorded a setting change since it opened. It is false for a run
        that has been built and not yet touched, such as a fresh session or a
        fresh branch. It is also false for a run after `reset()`, except for a
        branch that keeps a setting the user changed, as the last paragraph
        says.

        The interface uses it to tell a destructive act from a harmless one.
        `set_agent` always begins a new run. If there is a run to lose, that
        loss cannot be undone. If there is none, starting over changes nothing.
        A confirmation shown in both cases would state something untrue in the
        second case. And by the time the first case came, users would have
        learned to answer it without reading.

        The check reads elapsed time and the timeline together, because either
        alone misses a case. A run paused at its opening instant with the
        vaporizer already turned has a recorded input and no elapsed time. A
        run advanced with nothing touched has elapsed time and no recorded
        input.

        **Elapsed time counts from `began_at_s`, not from zero** (`PL-7TBQ`).
        A branch uses the case's clock, so it opens at its fork with
        `elapsed_s` already past zero. An earlier version of the check compared
        elapsed time with zero. With that version, every branch held a run to
        lose from the moment it was made, and again after every reset. The
        comparison with `began_at_s` is exact at the fork, because the branch's
        clock is its step count times its step length. Every way of creating a
        fork rejects an instant that is not a whole number of steps. So the
        clock equals the fork instant exactly.

        **Only the changes made since the run opened count** (`PL-ZR49`). The
        reason is the same: a new branch must not count as a run to lose. A
        branch taken where the trunk changed a setting opens with that change
        in its timeline. That entry is the trunk's decision, not work done on
        the branch. On a branch, the only reader of this property is the
        question that the trunk's Reset asks before it discards the branch.
        That Reset discards the trunk's change anyway. A setting that the
        user kept through a reset of the branch is their work, so it still
        counts. So does a change that sets a dial back to the value the trunk
        held before its change, because the branch opened at what the dial
        said. `RunRecord.changes_since_opening` returns the entries that count.
        """

        return self.elapsed_s > self.began_at_s or bool(self.changes_since_opening)


@dataclass(frozen=True, slots=True)
class _RunAgent:
    """The agent that a run simulates, with the facts about it that are shown and never simulated.

    A run holds these facts as one record, and an agent change replaces the
    record in one assignment. So one agent's name can never stand beside
    another agent's MAC. The vaporizer's maximum is not here, because the
    circuit holds it.

    Attributes:
        agent_id: The id that the agent's data file declares.
        display_name: The agent's name as the interface shows it.
        mac: The agent's 1 MAC for the patient, which every MAC multiple on
            screen divides by.
        mac_awake: The agent's MAC-awake, as its data file gives it.
        vapour_per_liquid: The volume of vapor that one volume of the liquid
            agent becomes. The agent cost View converts with it.
    """

    agent_id: str
    display_name: str
    mac: PatientMac
    mac_awake: MacAwakeReference
    vapour_per_liquid: VapourPerLiquid


@dataclass(frozen=True, slots=True)
class ResumePoint:
    """Everything a branch needs in order to open at the instant where it was taken.

    These values mean something only together. So they travel as one
    object, not as separate attributes that a later edit could set one at a
    time. `RunSegment` makes the same argument about its own two halves. A
    branch rebuilt from all but one of these values and a stale one would
    open at a state its settings never produced, or on an accounting period
    that never happened.

    The parent's stored states up to the fork are not held here. A branch is
    given them when it opens (`SimulationController._open_at`) and keeps them
    in its own record, so this object stays a small value that two branches
    can share and compare.

    `SimulationController.reset()` also reads this object. Reset returns a
    run to its own beginning. A branch begins at the fork, the instant where
    it was taken, not at the case's induction. The branch does not hold the
    case's induction state and cannot recover it.

    **`segment` is the stretch that applied during the step that ends at the
    fork** (`PL-ZR49`). A stretch is a period of constant settings. When a
    run is paused or stopped at an instant, the step that brought it there
    ran under one stretch, which is called the reaching stretch
    (`RunDefinition.reaching_segment_at`). A change made while the run is
    paused there starts a new stretch at that instant. The stretch in force
    is the one that applies from that instant onward
    (`RunDefinition.segment_at`). Where nothing changed at the instant, the
    two are the same stretch.

    At any instant after the case's opening, the reaching stretch began
    before that instant. `RunDefinition.record_change` replaces only a
    stretch that begins at the run's current instant, so it cannot replace
    the reaching stretch. So `segment` stays one of the parent's stretches,
    whatever the parent later does at the fork. At the case's opening, no
    step has run yet. The opening stretch is then both the reaching stretch
    and the stretch in force, and a later change at the opening still
    replaces it.

    Every way of branching names the reaching stretch as its provenance.
    Each branch runs under the stretch in force, so its settings are what
    the dial shows at the fork. The branch's own timeline opens with the
    changes that the parent made at the fork (`RunRecord.opened_with`). So
    that timeline states the settings that the branch opened under. It does
    so for a fork at the case's opening too.

    **`fork` and `segment.opened_at_s` are two instants, not one**
    (`PL-B8MK`). After the case's opening, `segment` begins at a keyframe
    before the fork, even when the fork is itself a keyframe. Taking a branch
    records nothing on the trunk, so the trunk holds no keyframe at a
    bookmark or a pause. So a branch opens its run definition at the keyframe
    where `segment` begins, while the branch itself starts at the fork. Both are instants on the
    case's own time axis, which has been the only time axis since `PL-ZMRT`.
    They are equal only for a fork at the case's opening.

    Attributes:
        segment: The parent's stretch that applied during the step that ends
            at the fork. It carries its settings and the second at which
            it opened. The branch's own run definition opens at that second,
            which lies before the fork. For a fork at the case's opening, it
            is the fork.
        fork: The instant at which the branch was taken, and the state that
            the parent stored for that second
            (`SimulationState.stored_states`). The branch's own stored states
            end with that state when it opens. The branch began at this
            instant.
            The branch's clock and its live system start here, and a reset
            returns the branch here. `drawn_window` draws nothing to the left
            of this instant.
        step_count: How many steps the case had completed at the fork, so
            that the branch's clock continues the case's clock rather than
            restarting. The supported run length in `docs/INTERFACE.md`
            § "Supported run length" is measured against this count.
        accounting_anchor_l: The amount of agent present when the *case's*
            accounting period started. It is carried rather than derived
            again. `AgentUptakeSystem.resume_at` explains why deriving it is
            unsafe.

    **The branch opens at the end of the step that ends at the fork**
    (`PL-1ZQ4`). Each time the branch's mark standings (`MarkStanding`) are
    read, the branch tests that step against the marks as they are at that
    moment. So a mark added after the fork is treated as it would have been
    if it had existed before the fork. The halt record that a branch opens
    with is computed from the same step (`SimulationSnapshot.bookmark_halt`).
    The branch reads both ends of that step from its own stored states, which
    hold its parent's states up to the fork (`PL-FST0`). This object stores
    no mark crossing, because a stored crossing would name the marks as they
    were at the fork. If a mark were then removed and added back, the stored
    crossing would still name the old mark (`PL-XV0D`).
    """

    segment: RunSegment
    fork: Keyframe
    step_count: StepCount
    accounting_anchor_l: AgentAmount


@dataclass(frozen=True, slots=True)
class MarkForkPoint:
    """A marked instant that a run has passed, and the instant where a branch taken there opens.

    These two instants are in general not equal, which is why this record
    carries both (`PL-W4XQ`). `bookmark.instant_s` is where the user placed
    the mark, and `fork_s` is the end of the step that reaches it, where a
    branch opens. With a step of one second the two are equal, because a mark
    is a whole number of seconds (`PL-SZ6G`). Code that labels the offer to
    branch reads `fork_s`, the instant that the branch will use. Code that
    takes the offer passes back `bookmark`, the mark itself.

    Attributes:
        bookmark: The mark, as the run holds it.
        fork_s: Where a branch taken at the mark opens. This is the end of
            the step that reaches the mark, `TimeBookmark.steps_to_reach`
            steps into the case.
    """

    bookmark: TimeBookmark
    fork_s: CaseInstant


@dataclass(frozen=True, slots=True)
class HereForkPoint:
    """Where a paused run stands, as a place to branch, and whether a mark stopped it there.

    `SimulationController.here_fork_point` returns this (`PL-Y2SL`). The
    instant is the clock's, and the clock stands on whole steps. So the
    instant shown to a user and the instant at which `resumed_here` forks
    are the same number. Nothing here is a typed value that a caller could
    get wrong.

    Attributes:
        fork_s: The instant where the run stands, which is where a branch
            taken here opens.
        stopped_on_mark: Whether the run halted here on a marked crossing
            (`SimulationSnapshot.bookmark_halt`) rather than being paused
            here, so that a label can say which.
    """

    fork_s: CaseInstant
    stopped_on_mark: bool


@dataclass(frozen=True, slots=True)
class SettingPreview:
    """A setting a user is trying on one control, while the run keeps its current setting.

    A pointer drag on a slider creates one, and releasing the drag ends it
    (`PL-5B1N`). It asks a question and changes nothing. Nothing records it,
    and nothing applies it. `SimulationController.preview_window` reads it to
    draw the trajectory that the run would take if the setting were applied
    where the run stands now. The run itself keeps its current setting until
    the drag is released.

    Attributes:
        control: The control being dragged.
        value: The slider's current value, in the control's own unit: liters
            per minute for a flow, and percent of one atmosphere for the dial.
            `SimulationController.preview_settings` builds the checked type
            from it, so a value the core refuses is refused there.
    """

    control: ControlInput
    value: float


class PreviewOfAnotherCase(SimulationConfigurationError):
    """A preview refused because the trial run it was rebuilt as differs from this run.

    The trial run reads the agent, the patient and the circuit from the data
    files again, so a file edited after this run began gives the trial values
    that this run does not hold. Its future would then belong to another case.
    The message is written for the user who holds the dial, and a note on the
    exception names each value that differs, for a developer. `RunView` puts
    this refusal in the banner while the dial is held. It reports no other
    refusal of a preview there, because the release reports those
    (`PL-412F`).
    """


def _unrecorded_setting_error() -> SimulationExecutionError:
    """Return the error for a setting written to the core without the controller recording it."""

    return SimulationExecutionError(
        "A setting was changed on the simulation core without "
        "SimulationController recording it, so the run's record of its "
        "settings would no longer match the settings the run steps under. "
        "The list of control changes, the chart's preview and a branch are "
        "built from that record. Change settings through "
        "SimulationController. Reset starts a new run from the settings "
        "the core now holds."
    )


class SimulationController:
    """Own the run controls and the read-only history for one app session."""

    def __init__(
        self,
        agent_id: str = "sevoflurane",
        circuit_volume_l: CompartmentVolume | None = None,
        fresh_gas_flow_l_min: FreshGasFlow | None = None,
        delivered_concentration_percent: Percent | None = None,
        alveolar_ventilation_l_min: AlveolarVentilation | None = None,
        cardiac_output_l_min: CardiacOutput | None = None,
    ) -> None:
        """Build a session, taking every unspecified setting from the core.

        Each argument is an explicit override. `None` means "use the value
        the core built from the versioned data files" — the reference
        patient's cited alveolar ventilation and cardiac output, the
        circuit's own volume and fresh gas flow, and the agent's own 1 MAC.
        The controller holds no copy of those defaults, so correcting a
        cited value in a data file changes what the app actually runs.
        """

        self._runs_discarded = 0

        self._is_running = False
        self._failure_reason: str | None = None
        self._failure_kind: FailureKind | None = None  # pragma: no mutate
        self._rejected_accounting: AgentSimulationValidationResult | None = None
        self._failed_frame_reason: str | None = None
        self._recorded_supported_limit_reason: str | None = None
        # Two caches serve a preview. Each changes only how long a preview
        # takes, not what it shows. So a test can see one switched off only by
        # counting the calls it saves.
        #
        # The last preview's settings, cached so that a drag held while the run
        # plays builds them once rather than on every frame. The cache key
        # contains every input the settings depend on (`preview_settings`).
        self._preview_memo: (
            tuple[tuple[str, UptakeEquationSettings, SettingPreview], UptakeEquationSettings] | None
        ) = None
        # The last preview's drawn window, kept so that a frame drawn again
        # with nothing changed does not predict again (`preview_window`). The
        # key holds every input the window is computed from.
        self._prediction_memo: tuple[_PredictionKey, DrawnWindow] | None = None
        # The fields below record what this run has done with the marks, as
        # opposed to what is marked. They are what the run produced, not what
        # the user asked about. So they are cleared wherever a new run
        # begins: in `_build_state`, which `set_agent` also calls, and in
        # `reset()`. `_bookmarks` below is kept through all of these.
        # `_open_at` sets `_stands_where_it_stopped` rather than clearing it,
        # but it carries nothing over from an earlier run. A branch opens *standing on* the
        # step that reached its fork. That step is where the branch is, not
        # something an earlier run did.
        #
        # `_stands_where_it_stopped` records only *that* the run stands where it
        # stopped, on a halt or on a branch's fork. `_halt_crossing` tests that
        # step again against the current marks, from the states stored for both
        # of its ends, as the mark standings do (`PL-XV0D`). A halt is decided
        # from those same two states (`PL-QVBR`). So the test finds every mark
        # the halt crossed, and the halt needs no record of its own. An earlier
        # version stored the mark objects themselves in the crossing. A mark
        # that was removed and added back then left the stored crossing naming
        # the old object.
        self._stands_where_it_stopped = False
        self._reached_crossings: frozenset[tuple[RecordedQuantity, float]] = frozenset()
        # `_bookmarks` is set here and not in `_build_state`, deliberately.
        # `set_agent` also calls `_build_state`. A mark is the user's question rather
        # than the run's product, so it outlives the run, as a setting does. A
        # MAC target is held as a multiple of whichever agent is running. So it
        # means the same thing after an agent change as before it, and that is
        # the comparison a user who changes agent is making.
        self._bookmarks = BookmarkSet()
        self._build_state(
            agent_id=agent_id,
            circuit_volume_l=circuit_volume_l,
            fresh_gas_flow_l_min=fresh_gas_flow_l_min,
            delivered_concentration_percent=delivered_concentration_percent,
            alveolar_ventilation_l_min=alveolar_ventilation_l_min,
            cardiac_output_l_min=cardiac_output_l_min,
        )

    def _forget_reached_marks(self) -> None:
        """Clear what *this run* did with the marks, keeping the marks themselves.

        Called wherever a new run begins. A mark is the user's question,
        and it survives. Whether a run halted on a mark is that run's product,
        and it does not survive. A mark's standing, carried across a reset,
        would report a crossing that the run now on screen never made.

        A branch's reset clears these fields here, and then `_open_at` puts
        the branch back on its fork. A fork runs the same sequence. The step
        a branch opens on is where the branch stands, not something an
        earlier run did. So the halt record comes back with the state it
        belongs to.
        """

        self._leave_where_it_stopped()
        self._reached_crossings = frozenset()

    def _leave_where_it_stopped(self) -> None:
        """Clear the halt record's facts, because the run no longer stands where it stopped."""

        self._stands_where_it_stopped = False

    def _build_state(
        self,
        agent_id: str,
        circuit_volume_l: CompartmentVolume | None,
        fresh_gas_flow_l_min: FreshGasFlow | None,
        delivered_concentration_percent: Percent | None,
        alveolar_ventilation_l_min: AlveolarVentilation | None,
        cardiac_output_l_min: CardiacOutput | None,
    ) -> None:
        """(Re)build dynamic state from scratch for a chosen agent.

        Every argument is an override applied on top of the state that
        `AgentUptakeSystem.from_parameters()` already built from the data files.
        A `None` leaves that data-file value in place, including the
        agent's own 1 MAC delivered concentration. A requested delivered
        concentration above the agent's real vaporizer maximum is rejected
        by the core rather than clamped here.

        **The new run is built whole before any of it replaces the old one.**
        Reading a data file, building a compartment and carrying a setting
        over can each raise an exception. All of them happen first, on values
        that this controller does not hold yet. The statements that write to
        the controller come last and only assign values that are already
        built, so none of them can be refused. An agent change that raises
        therefore leaves the run exactly as it was.
        """

        # The files are read once. So the agent facts shown on screen and the
        # system that is simulated come from the same read.
        parameters = load_uptake_system_parameters(agent_id)
        uptake_system = AgentUptakeSystem.from_parameters(parameters)

        if circuit_volume_l is not None:
            uptake_system.circuit.set_circuit_volume(circuit_volume_l)

        if fresh_gas_flow_l_min is not None:
            uptake_system.set_fresh_gas_flow(fresh_gas_flow_l_min)

        if delivered_concentration_percent is not None:
            uptake_system.set_delivered_concentration_percent(delivered_concentration_percent)

        if alveolar_ventilation_l_min is not None:
            uptake_system.set_alveolar_ventilation(alveolar_ventilation_l_min)

        if cardiac_output_l_min is not None:
            uptake_system.set_cardiac_output(cardiac_output_l_min)

        agent = _RunAgent(
            agent_id=agent_id,
            display_name=parameters.agent.display_name,
            mac=mac_for_patient(parameters.agent, parameters.patient),
            mac_awake=parameters.agent.mac_awake,
            vapour_per_liquid=parameters.agent.vapour_volume_per_liquid_volume,
        )
        state = SimulationState(uptake_system=uptake_system)
        run_definition = RunDefinition(
            uptake_system.equation_settings(), opened_at_s=CaseInstant(0)
        )
        recorded_settings_key = uptake_system.settings_key()

        # Nothing above has written to this controller, so an exception there
        # leaves the run as it was. From here on the run is replaced, and every
        # statement assigns a value that is already built or an empty one. Put
        # anything that can raise an exception above this line.
        self._runs_discarded += 1
        # The old run's play state and the marks it reached go with it. A
        # refused change never gets here, so it leaves a playing run playing.
        self._is_running = False
        self._agent = agent
        self._state = state
        self._run_definition = run_definition
        self._recorded_settings_key = recorded_settings_key
        self._forget_reached_marks()
        # A run built here is a trunk, so it opens at the case's own zero.
        # `resumed_at()` sets this field, and a branch built there opens its
        # run definition at the fork instead. Both are on the same time axis,
        # so nothing here converts between them.
        self._opened_from: ResumePoint | None = None
        self._clear_control_timeline()

        # Every compartment above is newly constructed, so no state survives
        # from a run that failed: a stale failure reason would halt a
        # session that has nothing wrong with it. A stale limit reason would
        # do the same to a run that has taken no steps at all.
        self._failure_reason = None
        self._failure_kind = None
        self._rejected_accounting = None
        self._failed_frame_reason = None
        self._recorded_supported_limit_reason = None

    def _clear_control_timeline(self) -> None:
        """Drop the recorded timeline, for a run that is starting over."""

        self._control_timeline: tuple[ControlChange, ...] = ()
        self._opened_with: tuple[ControlChange, ...] = ()
        self._adjustment_count = 0
        self._open_adjustment_control: ControlInput | None = None
        self._open_adjustment = 0

    @property
    def is_running(self) -> bool:
        return self._is_running

    @property
    def has_failed(self) -> bool:
        """Whether the session is halted by a failure rather than paused."""

        return self._failure_reason is not None

    @property
    def runs_discarded(self) -> int:
        """How many times this controller has begun to replace its run's state.

        The count goes up once when the controller is built, and again at each
        Reset or agent change, as the first write that clears or replaces the
        state. So it has gone up if `reset` raises after it began to clear the
        run.
        `RunView` compares the count before and after either call. A change
        means that the values on screen may describe a run that is gone, so
        they must be withheld until a frame draws, even when the call raised
        (`PL-MVCF`). An exception raised before the first write leaves the
        count unchanged, because the run is exactly as it was. An agent change
        reads every file and builds the whole new run before that write.
        """

        return self._runs_discarded

    @property
    def agent_id(self) -> str:
        """The agent of this run, read from the run's settings and not from any compartment.

        The snapshot carries the same id. This property is for a caller that
        cannot get the snapshot, such as a test of a run whose snapshot raises.
        `RunView` puts its selector back from the run's record instead
        (`PL-V2HC`, `PL-HJKN`).
        """

        return self._agent.agent_id

    def fail(
        self,
        reason: str,
        *,
        kind: FailureKind,
        rejected_accounting: AgentSimulationValidationResult | None = None,
    ) -> None:
        """Halt the session because something raised an exception, and record why.

        This differs from `pause()`, which is a user decision that the run
        resumes from. A failure means that a step or a setting raised an
        exception. The core rolls a failed step back, so the state left behind
        is the last completed step rather than a partial one. Resuming is still
        not offered. The run reached a state from which the model could not
        step, so a resumed run would fail again on its first tick. Offering
        Start would present a control that cannot work as one that does. Only
        a fresh run clears the failure, through `reset()` or `set_agent()`.

        Args:
            reason: What raised, as `dashboard_frame.halt_disposition` words it.
            kind: The kind of failure, as `failures.failure_kind` names it.
            rejected_accounting: The failing check that an
                `AgentSimulationValidationError` carried, or `None` for any
                other failure. The rollback leaves the run's accounting
                passing again, so the rejected step's check is kept here
                (`RunStatus.rejected_accounting`, `PL-HF4B`).
        """

        self._is_running = False

        # The first failure explains the ones after it, so a later exception must
        # not overwrite it. The render loop, for example, can raise again as it
        # reacts to the same broken state. The rejected check belongs to the
        # first failure, so it is kept with that failure.
        if self._failure_reason is None:
            self._failure_reason = reason
            self._failure_kind = kind
            self._rejected_accounting = rejected_accounting

    def record_failed_frame(self, reason: str) -> None:
        """Stop the run because the dashboard that draws it raised an exception, and record why.

        Every run on the dashboard is drawn in one shared frame, and the
        dashboard's own slots act on the whole case. So an exception raised in
        the frame or in one of those slots belongs to no single run
        (`SimulationView._halt_every_run`). This method records that the
        dashboard failed. It says nothing about whether the model failed, so
        the interface also calls `fail()` or `halt_at_supported_limit()`,
        whichever fits the exception.

        A run with this record offers no branch at all (`PL-T2Q2`). A branch
        opened from it would be drawn by the same dashboard, beside this run,
        and could fail the same way. When this method is called more than once,
        the first reason is kept, just as `fail()` keeps its first reason. Only
        a fresh run clears the record, through `reset()` or `set_agent()`.

        Args:
            reason: What the dashboard raised, in the words that
                `dashboard_frame.halt_disposition` gives it.
        """

        self._is_running = False

        if self._failed_frame_reason is None:
            self._failed_frame_reason = reason

    @property
    def fork_refusal(self) -> str | None:
        """Why no branch at all may be taken from this run, or None when one may.

        Two reasons rule out every way of taking a branch. Either this run is
        itself a branch, or the dashboard that draws it has failed
        (`record_failed_frame`). Each method that takes a branch raises when
        this check gives a reason. `BranchedCase` uses the same check and
        offers no fork point while a reason is set, so the offer and the
        methods cannot disagree. A method may still reject a particular fork
        for a reason of its own. `here_fork_point` and the methods' docstrings
        name those reasons.
        """

        refusal_as_a_branch = self._refusal_as_a_branch()

        if refusal_as_a_branch is not None:
            return refusal_as_a_branch

        if self._failed_frame_reason is not None:
            return (
                f"the dashboard this run is drawn in failed ({self._failed_frame_reason}), and "
                "a branch would be drawn by the same dashboard and could fail the same way; "
                "reset the run first"
            )

        return None

    @property
    def has_reached_supported_limit(self) -> bool:
        """Whether the run stands at a declared limit of the model's domain."""

        return self.supported_limit_reason is not None

    @property
    def supported_limit_reason(self) -> str | None:
        """Why the run stands at the supported run length, or `None` if it does not.

        The reason is read from the run itself, never from a flag alone
        (`PL-5291`). A run stands at the limit when the core would reject its
        next step. This property asks the state exactly that, so the reason
        here is the one the rejected step would give, word for word. Three
        routes used to put a run there: stepping onto the last supported step,
        a fork taken on that step, and a branch reset to such a fork. Only the
        first route ever rejected a step. So a flag set only by the rejection
        left the other two routes looking like an ordinary pause. Start was
        offered, no limit notice appeared, and the marks panel said that an
        unreached mark was still ahead of a run that could not step. Since
        `PL-VHQX`, a fork on the limit is rejected, so stepping there is the
        one route left.

        A reason that `halt_at_supported_limit` recorded takes precedence over
        the derived one, for two reasons. It came first, and the domain limit
        it carries may have been raised on a path that the state cannot be
        asked about.
        """

        if self._recorded_supported_limit_reason is not None:
            return self._recorded_supported_limit_reason

        return self._reason_the_next_step_would_be_refused()

    def _reason_the_next_step_would_be_refused(self) -> str | None:
        """Return the reason `SimulationState.advance` would give for rejecting the next step.

        The result is `None` when the next step would not be rejected.
        """

        return self._reason_a_step_would_be_refused_after(self._state.step_count)

    def _reason_a_step_would_be_refused_after(self, step_count: StepCount) -> str | None:
        """Return the reason the core would give for rejecting a step taken after `step_count`.

        The result is `None` when that step would not be rejected. The run's
        own limit and every fork use this one method (`_resume_point`,
        `mark_fork_points`, `PL-VHQX`). It calls the core's own guard rather
        than restating its rule. So the controller and the stepper cannot
        disagree about which count is the last supported one. The message is
        the guard's own.
        """

        try:
            require_supported_run_length(step_count)
        except SimulationDomainLimitError as refusal:
            return str(refusal)

        return None

    def halt_at_supported_limit(self, reason: str) -> None:
        """Stop the run because a raise reached the end of the supported domain.

        This differs from `fail()`, which records that something went wrong,
        and from `pause()`, which the run resumes from. Here nothing went
        wrong, and there is nothing to resume *to*. The core rejected a step
        before taking it. So the run stands on a completed step, at a
        simulated time at which the model is claimed to represent a patient,
        and the next step would be rejected in the same way.

        Resuming is therefore not offered, for the reason `fail()` gives: a
        Start button that does nothing is a control presenting itself as
        working. `reset()` or `set_agent()` starts a new run. The only
        difference from a failure is what the interface says about it, and
        that difference is required, not cosmetic. See
        `SimulationSnapshot.supported_limit_reason`.

        A run that steps onto the limit never needs this method. `advance`
        halts it on the step that arrives there, and `supported_limit_reason`
        reads the limit from the state (`PL-5291`). This method records a
        `SimulationDomainLimitError` that the interface caught on some other
        path, such as a setting change through `run_view.halt`, which the
        state cannot be asked about. The first reason is kept, as in
        `fail()`, so a later raise at the same boundary cannot overwrite the
        one that explains it. For the same reason, it takes precedence over
        the derived reason.
        """

        self._is_running = False

        if self._recorded_supported_limit_reason is None:
            self._recorded_supported_limit_reason = reason

    def set_agent(self, agent_id: str) -> None:
        """Start fresh with a different agent at that agent's own 1 MAC.

        The delivered concentration is reset to the new agent's 1 MAC for
        the reference adult rather than carrying over the old agent's raw
        percentage, since the same percent number corresponds to a different
        clinical depth for each agent (e.g. 1.8% is 1 MAC of sevoflurane at
        age 40 but only about a quarter of a MAC of desflurane). Circuit, flow, ventilation, and
        cardiac output settings are preserved.

        The bookmarks are preserved with them, and the way a MAC target is
        stored makes that safe. A target is held as a multiple of whichever
        agent is running. So 0.8 ×MAC stays 0.8 ×MAC of the new agent, rather
        than becoming the old agent's absolute concentration under a new
        divisor. A user who changes agent wants to see the same multiple
        reached at a different time. So a target that survives the change is
        the comparison, not a leftover.

        Switching agent mid-run, with accounting for the residual washout, is
        a separate and harder feature (see ROADMAP.md's anesthesia-machine
        milestone). This method never attempts it and always begins a new run.
        Because it begins a new run, it also clears a failed session, the
        same way `reset()` does.

        Because it begins a new run, it also *destroys* the current one, and
        that cannot be undone. The recorded history, the control-input
        timeline and the simulated time the run reached are all lost, and
        nothing here or anywhere else keeps a copy. So a caller must not call
        this method in response to a gesture that looks like choosing a view.
        `docs/INTERFACE.md` § "Discarding a run, and the questions that guard
        it" states what the interface owes a user before this call.
        `SimulationSnapshot.has_recorded_run` tells the interface whether this
        call would lose anything.

        **A branch rejects this call** (`PL-TFX5`). A branch inherits its
        parent's agent rather than choosing it again. Changing agent is already
        an explicit new case, and a branch that could change agent would be a
        second case disguised as a comparison. Without the rejection, the
        branch would be converted silently and completely. `_build_state`
        clears `opened_from`, so the run would stop being a branch. `reset()`
        would stop returning it to its fork. `resumed_at` would start accepting
        it as a trunk, which would make a branch of a branch by an indirect
        route. A `BranchedCase` would go on listing it among the branches of a
        case it is no longer part of. Each of those is a mode change with
        nothing on screen to say so. A user who wants a different agent
        starts a new case, which is what `PL-R3KB` made that gesture mean.

        Raises:
            SimulationConfigurationError: This run is a branch. Or the
                snapshot that the settings are carried over from rejects a
                value (`snapshot`, `PL-V2HC`). Or a data file cannot be read
                or fails its checks, or the new agent's system refuses a
                setting that is carried over. The run is then exactly as it
                was, and it is still playing if it was (`_build_state`).
        """

        if self._opened_from is not None:
            raise SimulationConfigurationError(
                "this run is a branch opened at "
                f"{format_elapsed(self._opened_from.fork.instant_s)}, and a branch carries the "
                "agent of the case it continues; changing agent begins a new case, so change it "
                "on the run this branch came from or start a new one"
            )

        current = self.snapshot()
        self._build_state(
            agent_id=agent_id,
            circuit_volume_l=current.circuit_volume_l,
            fresh_gas_flow_l_min=current.fresh_gas_flow_l_min,
            delivered_concentration_percent=None,
            alveolar_ventilation_l_min=current.alveolar_ventilation_l_min,
            cardiac_output_l_min=current.cardiac_output_l_min,
        )

    def status(self) -> RunStatus:
        """Return whether this run is advancing and, if not, why, building no compartment value.

        The run's view presents a halt from the run's record, which carries this status
        (`RunView.presentation`, `record()`). Taking a snapshot (`snapshot()`) builds every
        compartment's fraction, and the rejection of any of them is one of the halts to
        present. A halt presented from a fresh snapshot was not presented at all when the
        snapshot itself raised (`PL-7DJK`). The three fields of this status come from the
        controller's own run state and from the run-length guard. The guard reads the step
        count and the step length, both checked types that the state holds, and builds no
        `Fraction`.
        """

        return RunStatus(
            is_running=self._is_running,
            supported_limit_reason=self.supported_limit_reason,
            failure_reason=self._failure_reason,
            failure_kind=self._failure_kind,
            rejected_accounting=self._rejected_accounting,
        )

    def settings(self) -> RunSettings:
        """Return the agent and the four settings in force, building no compartment value.

        The method that returns the run's record (`record()`) calls this. On a run where taking
        a snapshot raises (`snapshot()`), the run's view writes the setting controls from that
        record (`RunView.presentation`). The run holds the setting that a drag applied, so the
        control is written from this value, not left on the value from before the drag
        (`PL-85LJ`). The controller holds the agent and its MAC itself. The vaporizer maximum
        comes from the circuit, and it is the value the core enforces (`PL-1MGB`). The four
        settings come from the compartments. Each one is a checked type, built when it was set.
        """

        system = self._state.uptake_system
        circuit = system.circuit

        return RunSettings(
            is_running=self._is_running,
            supported_limit_reason=self.supported_limit_reason,
            failure_reason=self._failure_reason,
            failure_kind=self._failure_kind,
            rejected_accounting=self._rejected_accounting,
            agent_id=self._agent.agent_id,
            agent_display_name=self._agent.display_name,
            max_delivered_concentration_percent=circuit.max_delivered_concentration_percent,
            agent_mac_percent=self._agent.mac.percent,
            agent_mac_age_years=self._agent.mac.age_years,
            fresh_gas_flow_l_min=circuit.fresh_gas_flow_l_min,
            accepted_fresh_gas_flow_range_l_min=circuit.accepted_fresh_gas_flow_range_l_min,
            delivered_concentration_percent=circuit.delivered_concentration_percent,
            alveolar_ventilation_l_min=system.alveoli.alveolar_ventilation_l_min,
            cardiac_output_l_min=system.patient.cardiac_output_l_min,
        )

    def record(self) -> RunRecord:
        """The settings in force and every change made to them, built without any compartment value.

        This method runs on every render tick of every displayed run.
        `SimulationView` compares its result with the record that the run's view last
        wrote, and draws a frame where the two differ (`PL-X7D5`). So it builds
        nothing beyond what `settings()` builds, and it reads the timeline the
        controller holds. That means it cannot raise for a value that a frame
        would reject.
        """

        settings = self.settings()

        return RunRecord(
            **{field.name: getattr(settings, field.name) for field in fields(RunSettings)},
            control_timeline=self._control_timeline,
            opened_with=self._opened_with,
        )

    def snapshot(self) -> SimulationSnapshot:
        """Build a fresh, read-only view of current simulation state.

        Each compartment's fraction is the one in the state that the run
        stored for the second it stands at (`_stored_fractions`). The amounts
        of agent are read from the compartments, which hold exactly what that
        state's fractions wrote to them.
        """

        system = self._state.uptake_system
        circuit = system.circuit
        alveoli = system.alveoli
        patient = system.patient
        accounting = system.agent_simulation_validation
        # Each compartment's fraction is read from the state that the run
        # stored for the second it stands at. The chart's last point and the
        # marks read that same state, so the three cannot show different
        # values for one second (`PL-MH9J`).
        fractions = self._stored_fractions(self._state.elapsed_s)

        return SimulationSnapshot(
            is_running=self._is_running,
            elapsed_s=self._state.elapsed_s,
            began_at_s=self.began_at_s,
            opened_with=self._opened_with,
            agent_id=self._agent.agent_id,
            agent_display_name=self._agent.display_name,
            max_delivered_concentration_percent=circuit.max_delivered_concentration_percent,
            agent_mac_percent=self._agent.mac.percent,
            agent_mac_age_years=self._agent.mac.age_years,
            agent_mac_awake=self._agent.mac_awake,
            circuit_volume_l=circuit.circuit_volume_l,
            fresh_gas_flow_l_min=circuit.fresh_gas_flow_l_min,
            accepted_fresh_gas_flow_range_l_min=circuit.accepted_fresh_gas_flow_range_l_min,
            delivered_concentration_percent=circuit.delivered_concentration_percent,
            alveolar_ventilation_l_min=alveoli.alveolar_ventilation_l_min,
            cardiac_output_l_min=patient.cardiac_output_l_min,
            inspired_partial_pressure_fraction=fractions[RecordedQuantity.CIRCUIT],
            alveolar_partial_pressure_fraction=fractions[RecordedQuantity.ALVEOLAR],
            mixed_venous_partial_pressure_fraction=fractions[RecordedQuantity.MIXED_VENOUS],
            vessel_rich_partial_pressure_fraction=fractions[RecordedQuantity.VESSEL_RICH],
            muscle_partial_pressure_fraction=fractions[RecordedQuantity.MUSCLE],
            fat_partial_pressure_fraction=fractions[RecordedQuantity.FAT],
            reaching_alveolar_ventilation_l_min=self._reaching_alveolar_ventilation_l_min(
                self._state.elapsed_s
            ),
            delivered_agent_l=accounting.delivered_agent_l,
            agent_vapour_per_liquid=self._agent.vapour_per_liquid,
            exhausted_agent_l=accounting.exhausted_agent_l,
            # This pairs each compartment's key with the `core/` object that its
            # amount is read from. It is a second pairing beside
            # `run_series.COMPARTMENT_STATE_INDEX`, which pairs the same keys
            # with state-vector positions for the traces. Amounts are not in
            # the state vector, so they cannot be read through that table.
            # If two pairs are swapped, the reference test against the coupled
            # oracle fails (`PL-KFTM`).
            compartment_agent_amounts=CompartmentAgentAmounts(
                {
                    RecordedQuantity.CIRCUIT: circuit.agent_amount_l,
                    RecordedQuantity.ALVEOLAR: alveoli.agent_amount_l,
                    RecordedQuantity.MIXED_VENOUS: patient.venous_blood.agent_amount_l,
                    RecordedQuantity.VESSEL_RICH: patient.vessel_rich.agent_amount_l,
                    RecordedQuantity.MUSCLE: patient.muscle.agent_amount_l,
                    RecordedQuantity.FAT: patient.fat.agent_amount_l,
                }
            ),
            stored_agent_l=accounting.currently_stored_agent_l,
            unaccounted_agent_l=accounting.unaccounted_agent_l,
            agent_accounting_passes_validation=accounting.passes_validation,
            control_timeline=self._control_timeline,
            bookmarks=self._bookmarks,
            bookmark_halt=self._halt_crossing(),
            bookmark_standings=self.bookmark_standings(),
            supported_limit_reason=self.supported_limit_reason,
            failure_reason=self._failure_reason,
            failure_kind=self._failure_kind,
            rejected_accounting=self._rejected_accounting,
        )

    # ------------------------------------------------------------- bookmarks
    #
    # There are four methods and no `marks` setter, so the collections can
    # change only through the operations that `BookmarkSet` validates. A
    # setter would let a caller pass in a set built anywhere. The invariant
    # that matters is that each instant and each crossing is marked only once.
    # With a setter, that invariant would be enforced only by whichever caller
    # happened to remember it.
    #
    # Each rejection comes out of `app/bookmarks.py` unchanged rather than
    # being reworded here. The message names the value that failed, and a
    # second sentence wrapped around it would put two accounts of one
    # rejection on screen.

    @property
    def bookmarks(self) -> BookmarkSet:
        """Return the instants and the heights at which this run is marked.

        No part of this set is built from a compartment value. It is the same set that
        `snapshot()` carries as `SimulationSnapshot.bookmarks`. A halt reads it here,
        because a halt cannot rely on a snapshot (`bookmark_standings`, `PL-YHR3`).
        """

        return self._bookmarks

    def add_time_bookmark(self, bookmark: TimeBookmark) -> None:
        """Mark an instant of the case.

        Raises:
            SimulationConfigurationError: If the instant is already marked.
        """

        self._bookmarks = self._bookmarks.with_time_bookmark(bookmark)

    def remove_time_bookmark(self, bookmark: TimeBookmark) -> RemovedMark:
        """Remove the mark at the instant of `bookmark`.

        Returns:
            The mark as this run held it, for `restore_mark`.

        Raises:
            SimulationConfigurationError: If no bookmark is at that instant.
        """

        held = self._bookmarks.held_time_bookmark(bookmark)
        removed = RemovedMark(
            held,
            self._bookmarks.time_bookmarks.index(held),
            held in self._passed_time_bookmarks(),
            self._runs_discarded,
        )
        self._bookmarks = self._bookmarks.without_time_bookmark(bookmark)
        self._forget_unmarked()

        return removed

    def add_mac_target(self, target: MacTarget) -> None:
        """Mark a height on one compartment.

        Raises:
            SimulationConfigurationError: If that height on that compartment
                is already marked.
        """

        self._bookmarks = self._bookmarks.with_mac_target(target)

    def remove_mac_target(self, target: MacTarget) -> RemovedMark:
        """Remove the mark on the crossing that `target` names.

        Returns:
            The target as this run held it, for `restore_mark`.

        Raises:
            SimulationConfigurationError: If no target names it.
        """

        held_targets = self._bookmarks.mac_targets
        # Read before the removal, because a step the run stands on is tested
        # against the marks it holds at the time (`_crossings_stood_on`).
        reached_heights = self._heights_reached_now()
        self._bookmarks = self._bookmarks.without_mac_target(target)
        # The removal above refused a target that no held target matches, so
        # exactly one held target names this crossing.
        position = next(
            position
            for position, held in enumerate(held_targets)
            if held.crossing_key == target.crossing_key
        )
        held = held_targets[position]
        removed = RemovedMark(
            held, position, held.crossing_key in reached_heights, self._runs_discarded
        )
        self._forget_unmarked()

        return removed

    def restore_mark(self, removed: RemovedMark) -> None:
        """Put back a mark that this controller removed, where it was and as the run had it.

        The mark returns to its row (`BookmarkSet.with_time_bookmark_at`). A
        time bookmark needs nothing more, because the run's clock decides its
        standing. If the run had crossed a target's height, and no new run has
        begun since the removal, the run's record of that is put back too, so
        the target's standing is what it was. A run that crossed a height
        while the target was removed did not record the crossing, so the
        restored target then shows as not yet reached, as any newly added
        target would.

        Raises:
            ValueError: If the removed position is negative
                (`BookmarkSet.with_time_bookmark_at`).
            SimulationConfigurationError: If the mark is already held again,
                as `add_time_bookmark` and `add_mac_target` raise it.
        """

        same_run = removed.reached and removed.run_number == self._runs_discarded
        mark = removed.mark

        if isinstance(mark, TimeBookmark):
            self._bookmarks = self._bookmarks.with_time_bookmark_at(removed.position, mark)
        else:
            self._bookmarks = self._bookmarks.with_mac_target_at(removed.position, mark)

            if same_run:
                self._reached_crossings |= {mark.crossing_key}

    def _forget_unmarked(self) -> None:
        """Drop what the run did with targets that the user has since removed.

        A target's standing is what the run did with it. A removed target has
        no row in the bookmark panel, so there is nowhere to show its standing.
        Leaving its standing behind would name a target that is no longer
        listed. That is the kind of stale state that
        `.claude/rules/expert-review.md` asks to be designed out rather than
        warned about. A time bookmark leaves nothing behind, because the run's
        clock decides its standing.

        A target that is added back is then a new target to the standings. The
        standings and the halt record (`_halt_crossing`) both test the new
        target against the step the run stands on, from the same two stored
        states. So the halt record and the target's row cannot disagree about
        whether the run stopped on it.
        """

        crossings = frozenset(target.crossing_key for target in self._bookmarks.mac_targets)

        self._reached_crossings &= crossings

    @property
    def run_segments(self) -> tuple[RunSegment, ...]:
        """The stretches of constant settings this run has had, oldest first.

        This is the run's own record, as opposed to `snapshot().control_timeline`,
        which records what a *user* is shown. This record carries the
        settings the equations were assembled from. The timeline carries the
        actions a user took, in the units the interface displays. The two agree
        about when the run changed and, deliberately, about nothing else.

        The property returns the frozen segments rather than the run definition
        itself, so a caller can read the run without being able to advance it.
        A run definition that advanced independently of the run would return
        results for instants the run never reached. Saving, replay and forking
        read this property, and `ROADMAP.md` items 9 to 12 describe them.

        **These instants are on the case's time axis**, as is everything else
        this class exposes: `snapshot().elapsed_s`, the control timeline's
        stamps, and `drawn_window`'s instants. A branch's run definition opens
        at a keyframe of the case rather than at a zero of its own. So a
        keyframe read here needs no conversion to be placed on the case's axis,
        and a caller has no offset to add. `PL-ZMRT` decided this. Before it,
        this property was the one reader that returned instants in a second
        frame of reference.

        **The first of these segments does not in general begin where the
        branch began** (`PL-B8MK`). A branch opens its run definition where
        one of its parent's stretches opens (`ResumePoint.segment`). That
        stretch is the one that the step reaching the fork ran under. Its
        opening is a keyframe before the fork, unless the fork is at the
        case's opening (`PL-ZR49`). A caller that wants the run's own beginning
        reads `began_at_s`. This tuple describes what the *definition* holds.
        """

        return self._run_definition.segments

    @property
    def opened_from(self) -> ResumePoint | None:
        """Where this run was opened from, or `None` for a trunk.

        This object holds a branch's whole provenance. So the source of a
        displayed value stays traceable to the run that the branch continues.
        `CLAUDE.md`'s safety-critical standard requires that of any clinically
        meaningful output.
        """

        return self._opened_from

    @property
    def began_at_s(self) -> CaseInstant:
        """The case instant at which this run began: induction, or the run's fork.

        It is zero on a trunk and the fork instant on a branch. Like everything
        else this class returns, it is on the case's own time axis. It bounds
        a run on the left. `drawn_window` clips there, `app/bookmarks.py`
        reads it to decide that a mark is unreachable, and
        `SimulationSnapshot.has_recorded_run` counts a run's own progress from
        it. That last use is why the snapshot carries it too.

        **It is not `run_segments[0].opened_at_s`. This property exists to
        stop callers inferring it from there** (`PL-B8MK`). A branch opens
        its run definition where one of its parent's stretches opens. That
        stretch is the one that the step reaching the fork ran under. Its
        opening is a keyframe *before* the fork, unless the fork is at the
        case's opening (`PL-ZR49`). A caller that took the first segment's
        opening as the run's beginning would place the branch earlier than it
        exists. It would draw the branch across an interval that the branch
        never lived.
        """

        return CaseInstant(0) if self._opened_from is None else self._opened_from.fork.instant_s

    def resumed_at(self, instant_s: CaseInstant) -> SimulationController:
        """Open a second live run from the state that this run stored for `instant_s`.

        This method makes a branch something a user can *manage*, not just
        a second curve (`PL-J2TD`). Managing a branch means advancing it. The
        method returns an ordinary paused `SimulationController`. It starts at
        the state that this run passed through at `instant_s`, and it advances
        through the same code as every other run. `advance()` is not
        overridden, and no second way to move a run forward is introduced.

        **The branch opens at any whole second that this run has reached**
        (`PL-FST0`). The run stores a state for every such second, so
        `instant_s` needs no keyframe, mark or pause. Until `PL-FST0` this
        method opened only at the run's start or at a recorded setting
        change. `resumed_at_mark` branches at a marked instant, and
        `resumed_here` branches at the instant where a paused run has
        stopped. All three open the branch the same way (`_open_at`). The
        interface offers the control events, the passed marks and the place
        where a paused run stands, so a user who wants another second
        marks it or pauses there.

        **The branch holds this run's stored states up to the fork, and steps
        on from the last of them** (`PL-MH9J`, `PL-FST0`). Its uptake system
        is placed at the state that this run stored for the fork, with the
        compensation terms of the two running totals that were stored beside
        it. While no setting differs, each state that the branch then stores
        equals the state that this run stored for the same second, in all
        nine numbers.

        **The branch's clock continues the case's clock**, because a branch is
        the same patient's case managed a second way, not a second patient.
        Three things follow, and each is a correctness property rather than a
        convenience. First, the guard on the 24 h supported run length checks
        the step count. A branch that restarted the count would get a fresh
        24 h allowance. A fork at 23 h could then be advanced to 47 h of case
        time with every guard passing. The model is not claimed to represent a
        patient over a case that long, and `core/supported_ranges.py` gives
        the reason. The model omits metabolism, and its fat flow is uncertain.
        So the slow part of the trace can drift further from a real patient
        the longer a run goes on.

        Second, the clock, every control-change timestamp and the chart's axis
        all read `snapshot().elapsed_s`. The docstring of `format_elapsed` says
        that these three "state one quantity in one way". A branch counting
        from zero would place the patient at the wrong point on the uptake
        curve in all three places at once.

        Third, elapsed time stays one multiplication: `(k + n)` steps times the
        step length. Here `k` is the number of steps up to the fork, and `n` is
        the number of steps the branch has taken since. Elapsed time is not the
        fork instant plus the branch's own elapsed time. `docs/VERIFICATION.md`
        § "Simulated time is a count of steps, not a running total" states the
        rule against that sum.

        **The branch's run definition opens on the case's own time axis rather
        than at a zero of its own** (`PL-ZMRT`). So the branch's clock and the
        instants in its run definition are one quantity, and nothing converts
        between them. The branch's run definition opens at the
        keyframe that starts the stretch before `instant_s`, as every branch's
        does. `_open_at` does this. `docs/INTERFACE.md` § "What this requires
        of a branch" states the rule: a branch records as its provenance the
        stretch that ran up to its fork. For a fork after the case's opening,
        nothing the trunk later does at the fork can replace that stretch.

        **The branch runs under the change made at `instant_s`, and records
        that change in its own timeline** (`PL-ZR49`). A keyframe is a setting
        change, and the point of branching at one is to run under the new
        setting. Every way of branching runs under what the dial says at its
        fork (`_branch_from`). The branch's provenance, `opened_from.segment`,
        is still the stretch that the step ending at `instant_s` ran under.
        The change is recorded on the branch as a change at the fork
        (`RunRecord.opened_with`). So the branch's own record states the
        setting that the branch runs under. That record stays true whatever
        the trunk later does at `instant_s`. The trunk may even set the dial
        back, which removes the trunk's keyframe there (`PL-TNYP`). For a fork
        after the case's opening, the stretch named as the branch's provenance
        is also one that the trunk can no longer replace (`PL-NRR6`). The other
        two ways of branching, `resumed_at_mark` and `resumed_here`, take the
        same provenance at the same instant. They also run under the same
        settings and record the same change.

        **The settings are read from the run definition, and then checked.**
        A branch is built through the ordinary constructor, so the circuit
        volume is applied before any state is. That order matters because
        `set_circuit_volume` conserves agent by rewriting the inspired
        fraction. A volume set afterwards would silently move the branch off
        the state it opened from. The four live controls come from the settings
        of the stretch still open at `instant_s`. Those settings store each
        value as it was set (`UptakeEquationSettings`, `PL-SM5V`). The rebuilt
        branch is then checked against those settings rather than trusted.
        The check matters because a branch that assembled a system matrix
        that its parent never used would diverge from its first step. That
        divergence would be smaller than the tolerance that is used to judge
        whether the two records agree. The agent's displayed references are
        checked as well. A rejection names each value that differs, not a
        cause, because the rebuild reads the data files again
        (`_disagreements_with`).

        Args:
            instant_s: The case instant to open at, in seconds. It must be a
                second that this run has reached.

        Returns:
            A paused `SimulationController` at that state. It carries this
            run's agent, patient and circuit, and a copy of this run's
            bookmarks. Its control timeline opens with each setting that this
            run changed at `instant_s`.

        Raises:
            TypeError: `instant_s` is not a `CaseInstant`, so nothing has
                checked it against the supported run length
                (`core/supported_ranges.py`).
            SimulationConfigurationError: At least one of the following is true:
                - `instant_s` is past the second this run has reached, so
                  the run stores no state there.
                - `instant_s` is the supported run length, where a branch
                  would have no step to take.
                - This run is itself a branch. A branch of a branch is rejected
                  rather than silently flattened (`PL-TFX5`).
                - The frame this run is drawn in has failed (`fork_refusal`).
                - The fork instant is not a whole number of this run's steps.
                - The rebuilt branch has an equation setting or agent reference
                  that this run did not have at the fork. The error names each
                  differing setting or reference with both of its values.
        """

        return self._branch_from(self._resume_point_at(instant_s))

    def resumed_here(self) -> SimulationController:
        """Open a second live run where this paused run stands, whether or not a mark stopped it.

        This method serves the decision point a user is looking at
        (`PL-Y2SL`). A user who has paused to think can try something else
        from that instant in one action, without marking it first (project
        owner, 2026-10-12). It is also the way to branch at a bookmark halt,
        which is a pause that a mark caused. So it provides what `ROADMAP.md`'s
        v0.5.0 Definition of done asks for when it says "a branch taken at any
        recorded control event **or bookmark**" (`PL-B8MK`). The docstring of
        `resumed_at` describes what a branch is. A branch is a paused
        controller that carries this run's agent, patient and circuit, and
        that advances by the same path as every run. The only difference here
        is where the branch may be taken.

        **It takes no instant, so a caller has no instant to get wrong.** The
        clock names the fork, which is the step that the run is standing on.
        The clock supplies only that instant. The state at the fork is the one
        that this run stored for that second, as for every branching method
        (`_stored_keyframe`). It is not read back from the uptake system. If
        this method took an instant instead, a caller could ask for a branch
        at an instant the run has not reached, or at one where the run does
        not stand. This method is also the only way to branch at a MAC
        target, which has no instant to name.

        **It rejects a run that is advancing, a failed run, a run at its own
        opening, and a run at the supported run length**, each for its own
        reason. The position of an advancing run moves with every step, so an
        instant read from it is stale before it can be used. A failure is not
        a pause (`RunStatus.failure_reason`). A branch that opened where a
        failed run stands would resume what `fail` says must not be resumed. A
        run standing at its opening has recorded nothing to branch from, and
        `resumed_at` already opens there. A run at the supported run length is
        stopped rather than paused (`RunStatus.supported_limit_reason`). No
        step is left to take, so a branch opened there could never be run. On
        a dashboard that shows one comparison at a time, only the trunk's
        Reset, which discards the case, would take that branch off the chart.
        Every other fork on the limit is rejected for the same reason
        (`_resume_point`, `PL-VHQX`). A dial moved after the run had stopped
        used to make a keyframe on the limit. A stopped run now refuses that
        change (`PL-3B34`).

        **The trunk is not changed.** No keyframe is recorded where the run
        stands. The branch's run definition opens at the keyframe where the
        parent's own stretch opens, while the branch's clock and its live
        system stand at the fork. `_open_at` does this. `docs/INTERFACE.md`
        § "What this requires of a branch" states this rule. It also says why
        the branch still equals its parent in every digit while no setting
        differs: the branch copies its parent's stored states up to the fork
        and steps on from the state stored there.

        **The branch opens with the dials as they stand** (`PL-HSP8`,
        `PL-ZR49`). A setting changed while the run stands here is on the
        branch, and the branch records it at the fork in its own timeline. The
        branch's provenance is still the stretch under which the run took the
        step that reached this instant. A change made here cannot alter that
        stretch.
        So a branch taken here after such a change is the same branch that
        `resumed_at_mark` and `resumed_at` give at this instant. A branch
        taken here before the user makes the change runs under the earlier
        settings (project owner, 2026-10-26).

        **The branch's halt record is computed from the step it opens on**
        (`_halt_crossing`), as a halted trunk's record is. It is not copied
        from the trunk. The record used to be stored, and it named the marks
        that existed when the run stopped. So a mark added inside the halting
        step, while the run stood on it, was missing from the record, and the
        same mark reached through `resumed_at_mark` was treated as passed
        (`PL-2N43`). A mark removed and added back was named as the old one
        (`PL-XV0D`).

        Returns:
            A paused `SimulationController` standing where this run stands.
            It carries this run's agent, patient and circuit, and a copy of
            this run's bookmarks. Its control timeline opens with each setting
            that this run changed while it stood here.

        Raises:
            SimulationConfigurationError: If any of the following is true. This run is
                advancing, has failed, or stands at its opening or at the
                supported run length. This run is itself a branch, because a
                branch of a branch is rejected rather than silently flattened.
                Or the rebuilt branch holds an equation setting or agent
                reference that this run did not hold at the fork. The error's
                message is for the user, and its note names each differing
                setting or reference with both of its values.
        """

        return self._branch_from(self._resume_point_here())

    @property
    def here_fork_point(self) -> HereForkPoint | None:
        """Where `resumed_here` would open a branch, or None where it would reject the call.

        The result comes from the same check that `resumed_here` raises from
        (`_refusal_here`). So an offer drawn from this property and the method
        that takes it cannot disagree about whether there is a place to branch.
        The property works on a branch as on a trunk, and returns None on a
        branch, for the reason every branching method rejects a branch.
        `BranchedCase.here_fork_point` reads the trunk's value.
        """

        if self._refusal_here() is not None:
            return None

        return HereForkPoint(self._state.elapsed_s, self._halt_crossing() is not None)

    def resumed_at_mark(self, bookmark: TimeBookmark) -> SimulationController:
        """Open a second live run at the step that reached `bookmark`, stopped there or not.

        This is the third way to branch (`PL-W4XQ`), and it is the action that
        time bookmarks were requested for. A user paused at 3 h marks 1 h
        and goes back to it to try something else there. The mark may have
        been set before the run passed it, so that it stopped the run. Or it
        may have been set after the clock was already past it, so that no step
        ever crossed it. This method treats both cases alike, because the run
        stored a state for every second it reached. The run does not need to
        have stopped on that second to hold its state.

        **It is the halt fork, taken later.** The fork is the end of the step
        that reaches the mark (`TimeBookmark.steps_to_reach`), which is the
        instant where a halt stops the run. The state is the one that this
        run stored for that second. The branch runs under the
        settings the trunk left the fork under (`PL-HSP8`, `PL-ZR49`). Those
        settings include a change the trunk made while it stood at the fork,
        and no change it made later. So for a mark the run is halted on, this
        method forks at the same place, from the same state and under the same
        settings as `resumed_here` taken at that moment. For a mark set behind
        the clock, it forks where a halt would have stopped the run if the
        mark had been set in time. Nothing is recorded on this run, so it stays
        the case it would have been without the mark (`docs/INTERFACE.md` § "What
        this requires of a branch").

        **The branch's halt record is computed from that step**, because a step
        that halted nothing kept no record of what it crossed
        (`_halt_crossing`). The record is the result of
        `BookmarkSet.crossings_between` for that one step. It uses the marks as
        they are now and reads each compartment from the states stored for the
        two ends of the step. So the rule that halts a running case is the same
        rule that names this crossing. The branch opens at the end of that
        step. A mark that lies inside the step is still treated as passed, not
        as lying before the branch (`PL-3K9B`, case B).

        **It takes the mark, not an instant.** The offer to branch lists the
        marks this run has passed (`mark_fork_points`), and a caller passes
        back the mark it chose. A mark at the case's opening is the one
        mark that no step reaches. The run stands on it from the start, so this
        method forks at the opening keyframe with no crossing, as `resumed_at`
        would there.

        Args:
            bookmark: The mark to branch at. It is matched on its instant, in
                the same way `BookmarkSet.without_time_bookmark` matches, so a
                caller that holds the mark without its label still names it.

        Returns:
            A paused `SimulationController` standing at the step that reached
            the mark. It carries this run's agent, patient and circuit, and a
            copy of this run's bookmarks. Its control timeline opens with each
            setting that this run changed at that instant.

        Raises:
            SimulationConfigurationError: If any of the following is true. This run holds
                no time bookmark at that instant. This run has not passed the
                mark, so the case holds no state there yet. A mark ahead of the
                clock stops a running case when it is reached, and
                `resumed_here` then takes the fork. This run is itself a
                branch, because a branch of a branch is rejected rather than
                silently flattened. Or the rebuilt branch holds an equation
                setting or agent reference that this run did not hold at the
                fork. The error's message is for the user, and its note
                names each differing setting or reference with both of its
                values.
        """

        return self._branch_from(self._resume_point_at_mark(bookmark))

    @property
    def mark_fork_points(self) -> tuple[MarkForkPoint, ...]:
        """The time bookmarks this run has passed, and where a branch taken at each one opens.

        These are the marks whose standing is `MarkStanding.PASSED`. They are
        read from the standings rather than decided again, so this list and
        the bookmark panel's rows cannot disagree about which marks are behind
        the clock. They are listed earliest first, the order that
        `BranchedCase.fork_points_s` keeps.

        Like `run_segments`, this property works on a branch as on a trunk.
        On a branch, `resumed_at_mark` rejects the fork, as every branching
        method does when this run is itself a branch. `BranchedCase.mark_fork_points`
        reads the trunk's value.

        A mark on the supported run length is left out, because `_resume_point`
        rejects a fork that leaves no step to take (`PL-VHQX`). Offering it
        would put an entry in the branch control that fails when chosen.
        """

        return tuple(
            MarkForkPoint(bookmark, self._instant_after(steps))
            for bookmark in sorted(
                self._passed_time_bookmarks(), key=lambda bookmark: bookmark.instant_s
            )
            if self._reason_a_step_would_be_refused_after(steps := self._steps_to_reach(bookmark))
            is None
        )

    def _branch_from(self, resume_point: ResumePoint) -> SimulationController:
        """Build the branch `resume_point` describes, leaving this run untouched.

        Every branching method uses this: `resumed_at`, `resumed_at_mark` and
        `resumed_here`. The only thing that separates them is where a branch
        may be taken. What a branch *is* is defined once, here.

        **The branch runs under the settings in force as this run leaves the
        fork** (`PL-ZR49`). Those are the settings of the stretch still open
        at the fork (`RunDefinition.segment_at`). They include a change this
        run made at the fork, and no change it made later. The branch's
        provenance is still the stretch that the step reaching the fork ran
        under (`ResumePoint.segment`). The branch's timeline opens with copies
        of this run's changes at the fork (`_changes_opened_at`). For a fork
        after the case's opening, the copies are the settings that differ
        between the two stretches. For a fork at the case's opening, both
        stretches are the opening stretch, and the copies state what this run
        changed there before Start. The project owner chose this as the more
        intuitive rule: a branch opens at what the dial says and does not go
        back to the previous setting (project owner, 2026-10-26).

        Args:
            resume_point: The branch's provenance, including the stretch the
                step reaching the fork ran under.

        Raises:
            SimulationConfigurationError: The branch was rebuilt with a value
                that this run did not hold at the fork (`_disagreements_with`).
                The message is written for a user. Each value that differs
                is in the exception's note and in the failure log (`PL-72X2`).
        """

        fork_at_s = resume_point.fork.instant_s
        settings = self._run_definition.segment_at(fork_at_s).settings

        # Each value is read from the settings record, which holds it exactly
        # as it was set and already as its checked type (`PL-SM5V`, `PL-0YYV`).
        branch = SimulationController(
            agent_id=self._agent.agent_id,
            circuit_volume_l=settings.circuit_volume_l,
            fresh_gas_flow_l_min=settings.fresh_gas_flow_l_min,
            delivered_concentration_percent=settings.delivered_concentration_percent,
            alveolar_ventilation_l_min=settings.alveolar_ventilation_l_min,
            cardiac_output_l_min=settings.cardiac_output_l_min,
        )

        disagreements = self._disagreements_with(branch, settings, "on the branch")

        if disagreements:
            # The user reads the first text in the branch panel. A developer
            # needs each value that differs, written exactly, and reads it in
            # the failure log and in the exception's note (`PL-72X2`).
            detail = (
                f"a branch at {fork_at_s!r} s was rebuilt with values this run did not hold "
                f"there: {'; '.join(disagreements)} "
                '(docs/ARCHITECTURE.md, "What a branch is, and what it shares with its parent")'
            )
            refusal = SimulationConfigurationError(
                f"a branch at {format_elapsed(fork_at_s)} would not open on the values this run "
                "held there, so it would be a different case rather than another way of "
                "managing this one. The simulator's data may have changed since this run "
                "began, or the simulator may have a fault. Reopen the simulator and run the "
                "case again to branch it. If this notice comes back at the same point, the "
                "cause is a fault in the simulator"
            )
            refusal.add_note(detail)
            _LOG.error("Branch refused: %s", detail)

            raise refusal

        # The branch inherits the marks but not the timeline. The two are
        # treated in opposite ways for the same reason. The timeline is this
        # run's record of what was done to *it*. Reproducing it on a branch
        # would claim actions the user never took on the branch. A mark is a
        # question about what is still to come. A comparison shows two ways of
        # managing the case answering that one question. If the user had to
        # enter the marks again, they might type 0.85 on one branch where the
        # other has 0.8. The two branches would then appear to be compared at
        # one height but would actually be compared at two, and nothing on
        # screen would say so. A branch's timeline opens only with this run's
        # own changes at the fork. Those entries state the settings that the
        # branch opened under. They are where the branch began rather than
        # something done to it (`RunRecord.opened_with`).
        #
        # A mark that lies before the fork is copied with the rest. It cannot
        # be reached from here on, but it is not dropped. Dropping it would make
        # the trunk's list and the branch's list disagree about where the case
        # is marked, and that disagreement is harder for a comparison to
        # explain. The list does not yet show that such a mark is unreachable.
        # That is left to `PL-CTD7`, along with the other reached and
        # not-reached outcomes.
        branch._bookmarks = self._bookmarks

        branch._open_at(
            resume_point,
            branch._state.uptake_system.equation_settings(),
            self._changes_opened_at(fork_at_s),
            self._state.stored_states.through(fork_at_s),
        )

        return branch

    def _changes_opened_at(self, fork_at_s: CaseInstant) -> tuple[ControlChange, ...]:
        """Return this run's changes at `fork_at_s`, as a branch taken there opens with them.

        Each copy is numbered from 1, in the order that this run recorded the
        changes. An adjustment number groups changes made within one run. So
        the branch counts its adjustments from its own opening, and the
        user's first change on the branch is numbered after every copy.
        """

        at_fork = (change for change in self._control_timeline if change.elapsed_s == fork_at_s)

        return tuple(
            replace(change, adjustment=number) for number, change in enumerate(at_fork, start=1)
        )

    def _disagreements_with(
        self, rebuilt: SimulationController, settings_at_start: UptakeEquationSettings, where: str
    ) -> tuple[str, ...]:
        """Return each value that `rebuilt` was built with but this run did not hold at its start.

        A branch and a preview are each rebuilt from this run rather than copied. Their live
        controls are read from `settings_at_start`, the settings of the stretch they start
        under, and their agent, patient and circuit are read again from the data files. So
        this method names every value that came out different, with both of its values, and
        does not name a cause. A data file edited between the
        two builds fails the check even though the settings were read correctly. A message
        that blamed the settings would send its user into the one part that worked
        (`PL-NC62`).

        Two groups are compared. The first is the equation settings: every field of them and
        of each tissue group. The comparison covers every field that the two classes' equality
        compares, so a setting added to either class is compared here with no edit to this
        method. The second is the agent's four displayed references, which no equation reads:
        its name, its MAC, its MAC-awake and its vapor-to-liquid ratio. They are the fields
        of `_RunAgent`, with its id, which both runs were built from. MAC-awake is compared
        field by field, so a refusal names the part that differs. The MAC is the
        divisor of every MAC multiple on screen. A branch rebuilt under another MAC would show
        one concentration as two different multiples beside its parent. The ratio converts
        the delivered agent to liquid on the agent cost View, so the same holds for it
        (`PL-B396`). The vaporizer maximum is not compared as a displayed reference. The
        equation settings already carry it, and it is read from the circuit (`PL-1MGB`).

        Each value is written by its `repr`. For a float, that is the shortest text that
        parses back to the same float. For a string, it is the string in quotes. So two
        values that differ never print alike, even when they differ only in the last bit.
        Any rounding would print two such values identically. `where` names the rebuilt run
        in each entry, "on the branch" or "in the preview", so that a refusal names the run
        that was refused (`PL-VYN4`).
        """

        replayed = rebuilt._state.uptake_system.equation_settings()
        compared: list[tuple[str, object, object]] = [
            *(
                (field.name, getattr(settings_at_start, field.name), getattr(replayed, field.name))
                for field in fields(UptakeEquationSettings)
                if field.name != "tissues"
            ),
            *(
                (
                    f"{group_in_run.name} {field.name}",
                    getattr(group_in_run, field.name),
                    getattr(group_rebuilt, field.name),
                )
                for group_in_run, group_rebuilt in zip(
                    settings_at_start.tissues, replayed.tissues, strict=True
                )
                for field in fields(TissueGroupEquationSettings)
            ),
            *(
                (
                    f"agent_{field.name}",
                    getattr(self._agent, field.name),
                    getattr(rebuilt._agent, field.name),
                )
                for field in fields(_RunAgent)
                if field.name != "mac_awake"
            ),
            *(
                (
                    f"agent_mac_awake {field.name}",
                    getattr(self._agent.mac_awake, field.name),
                    getattr(rebuilt._agent.mac_awake, field.name),
                )
                for field in fields(MacAwakeReference)
            ),
        ]

        return tuple(
            f"{name} is {in_run!r} in this run and {other!r} {where}"
            for name, in_run, other in compared
            if in_run != other
        )

    def _open_at(
        self,
        resume_point: ResumePoint,
        settings: UptakeEquationSettings,
        opened_with: tuple[ControlChange, ...],
        stored_through_fork: StoredStates,
    ) -> None:
        """Put this run at `resume_point`'s state, on its clock and its accounting.

        This is a separate method because `reset()` needs exactly the same
        step. Returning a branch to its own beginning means returning it to
        the fork. The branch cannot rebuild the fork state from the case's
        induction, because the branch does not hold the case's induction state.

        This method writes the run's state and never changes its live
        settings. A reset preserves settings by contract, so `reset()` can use
        this method. A branch that is reset after its user has dialed
        something new therefore returns to the fork state but keeps the new
        settings. A reset trunk does the same with its own initial state.
        `_branch_from` checks the rebuilt settings against the ones it read,
        and this method does not. That check is about the *rebuild*, and
        there is no rebuild here. The caller passes in the settings in force,
        and this method does not read them itself. Reading them is the only
        step at which a reset can be rejected, so `reset()` reads them before
        it clears anything (`PL-M4M0`). `_branch_from` reads them from the
        branch that it has just built, which only that branch's constructor
        has written to.

        **The run definition always opens at the parent's stretch, under the
        parent's settings** (`PL-B8MK`). That stretch is the one that the step
        reaching the fork ran under (`ResumePoint.segment`). The settings in
        force are then recorded as a change at the fork. Where they match the
        stretch, `RunDefinition.record_change` records nothing. So the
        branch's definition opens with the stretch that its parent holds.

        **The run opens with its parent's stored states up to the fork, and
        the uptake system is placed at the last of them** (`PL-MH9J`,
        `PL-FST0`). `stored_through_fork` holds those states. On a first
        opening it is the parent's record up to the fork, and on a reset it
        is this branch's own record up to the fork, which holds the same
        states. The system is placed at the state stored for the fork, with
        the compensation terms of the two running totals that were stored
        beside it. The branch then advances by the ordinary step. So while no
        setting differs, each state that the branch stores equals the state
        that its parent stored for the same second, in all nine numbers.

        **The control timeline opens with `opened_with`, kept as it was
        recorded** (`PL-ZR49`, `PL-K5BS`). On the first opening, these are the
        parent's changes at the fork (`_changes_opened_at`). On a reset, they
        are the same entries again. After them, the timeline records each
        setting in force that differs from the value the branch opened under.
        That value is the new value of the control's last opened entry. Where
        no opened entry names the control, it is the stretch's value. Nothing
        follows the opened entries on a first opening, because the branch is
        built under the settings it opened under. After a reset, what follows
        is each setting that the user changed and kept.

        **Choosing where the run definition opens by looking at the settings
        would make the result depend on the order of two reversible actions.**
        That is why it is not done that way. "Dial, dial back, reset" and
        "dial, reset, dial back" leave the same branch, with the same settings,
        the same live state, the same run definition and the same control
        timeline. If the opening were chosen at reset time, the second sequence
        would open its run definition at the fork rather than at the keyframe,
        so the two branches would hold different stretches. Recording the
        change instead lets the collapse rules of
        `record_change` and `_record_in_timeline` detect the dial-back. The
        fork segment returns to the settings that the branch opened under, or
        is removed where those match the stretch before it. The user's
        timeline entry is removed too. The two sequences then leave the same
        branch in every record, including `opened_with`.
        """

        segment = resume_point.segment
        system = self._state.uptake_system

        # The state is the one that the parent stored for the fork, never one
        # read back from the seeded system. A compartment stores an amount and
        # derives its fraction from its own capacity, so the round trip is not
        # exact. Over the range a case covers, 11.7% of alveolar fractions
        # come back one unit in the last place away. Writing the stored state
        # gives each compartment the amount that the parent's step gave it.
        # The branch's record ends with that same state, so the two runs
        # show one value for the fork (`PL-MH9J`).
        fork_s = resume_point.fork.instant_s
        system.resume_at(
            stored_through_fork.state_at(fork_s),
            initial_agent_l=resume_point.accounting_anchor_l,
            compensation=stored_through_fork.compensation_at(fork_s),
        )

        self._state = SimulationState(
            uptake_system=system,
            step_count=resume_point.step_count,
            opening_record=stored_through_fork,
        )
        # The run definition opens on the parent's own stretch, with its
        # settings, at the second that stretch opened on the case's time
        # axis. That keeps the clock and the definition's reach one quantity.
        self._run_definition = RunDefinition(segment.settings, opened_at_s=segment.opened_at_s)
        # The branch has reached the fork, because it is standing there. Where
        # the run definition opened earlier, the stretch in between belongs to
        # the *parent*, and the branch never lived it. So `drawn_window` clips
        # it away. The reach is the second the branch stands at, not where it
        # may be drawn from.
        self._run_definition.advance_to(resume_point.fork.instant_s)
        self._opened_from = resume_point
        # Then record the settings in force at the fork. The run definition
        # receives the whole settings record in one call. The timeline opens
        # with the opened entries. It then gets one entry for each control
        # whose setting differs from the one the branch opened under. The
        # adjustment counter starts after the opened entries' numbers, so no
        # later entry can equal an opened entry.
        self._clear_control_timeline()
        self._run_definition.record_change(settings)
        self._note_recorded_settings()
        self._opened_with = opened_with
        self._control_timeline = opened_with
        self._adjustment_count = max((change.adjustment for change in opened_with), default=0)

        for control in ControlInput:
            opened_value = _opened_value(segment.settings, opened_with, control)
            new_value = control_value(settings, control)

            if new_value != opened_value:
                self._record_in_timeline(control, opened_value, new_value)

        # The user's first change after this starts an adjustment of its
        # own, rather than joining the last control recorded here.
        self.begin_control_adjustment()
        # A branch opens *standing on* the step that reached its fork. That
        # step is where the branch is, not something its parent did. A run
        # that opens on a crossing and reports that it stopped on nothing
        # describes a different run (`PL-3K9B`). So the step's crossing is the
        # branch's halt record, as a halting step's is on a trunk. The record
        # is recomputed from the current marks each time it is read
        # (`_halt_crossing`).
        self._stands_where_it_stopped = True

    def _resume_point_at(self, instant_s: CaseInstant) -> ResumePoint:
        """Return everything a branch opening at `instant_s` needs, or reject it and say why.

        Raises:
            TypeError: `instant_s` is not a `CaseInstant`.
            SimulationConfigurationError: If any of the following is true. This run is a
                branch, or its frame has failed (`fork_refusal`). This run
                stores no state for `instant_s`, because it has not reached
                that second. Or `instant_s` is the supported run length, where
                no step is left to take.
        """

        self._require_forkable()

        # The stored state is read first, because a second the run has not
        # reached is the reason a user can act on. The stored record owns
        # the test of which seconds it holds (`StoredStates.state_at`). Its
        # refusal is worded here again in the branch panel's terms: the
        # instants as the panel writes them, and the controls by their labels
        # (`PL-CCVP`).
        try:
            fork = self._stored_keyframe(instant_s)
        except SimulationConfigurationError as unstored:
            reached_s = self._state.stored_states.reached_s

            raise SimulationConfigurationError(
                f"this run has reached {format_elapsed(reached_s)}, so it holds no state at "
                f"{format_elapsed(instant_s)} to branch from; choose an instant it has "
                f'passed under "{FORK_POINT_LABEL}" and press "{TAKE_FORK_LABEL}"'
            ) from unstored

        # The provenance is the stretch that the step reaching the fork ran
        # under, as for every other branching method. Where the fork is a
        # keyframe, it is not the stretch that the keyframe opens. A change
        # made while the trunk stands at `instant_s` can still replace or
        # remove the stretch that opens there. A branch whose provenance named
        # that stretch would then name a stretch that the trunk no longer
        # holds (`PL-NRR6`). Instead, the branch records the keyframe's own
        # change (`_open_at`).
        return self._resume_point(self._run_definition.reaching_segment_at(instant_s), fork)

    def _resume_point_here(self) -> ResumePoint:
        """Return everything a branch opening where this run stands needs, or reject it and say why.

        The fork is the clock, `SimulationState.elapsed_s`, because the clock
        is where the run is. The clock equals `_instant_after` of the step
        count, bit for bit. On a halt, the clock is also the crossing's own
        instant, because `BookmarkSet.crossings_between` stamps a crossing
        with the instant at which its step ended. Taking the fork from the
        clock means this method does not rely on that agreement.

        Raises:
            SimulationConfigurationError: `_refusal_here` names a reason. Or
                the fork instant is not a whole number of this run's steps,
                which cannot happen for an instant read from the clock.
        """

        refusal = self._refusal_here()

        if refusal is not None:
            raise SimulationConfigurationError(refusal)

        fork_s = self._state.elapsed_s

        return self._resume_point(
            self._run_definition.reaching_segment_at(fork_s), self._stored_keyframe(fork_s)
        )

    def _refusal_here(self) -> str | None:
        """Why a branch where this run stands is rejected, or None where it is not.

        `here_fork_point` and `resumed_here` both read this one check, so the
        offer and the method cannot disagree. The docstring of `resumed_here`
        gives the reason for each rejection, and the messages say what to do
        instead.
        """

        refusal_to_fork = self.fork_refusal

        if refusal_to_fork is not None:
            return refusal_to_fork

        if self._is_running:
            return (
                "this run is still going, so where it stands moves on with every step; pause it, "
                f'then press "{HERE_FORK_NAME}" to branch where it stops'
            )

        if self._failure_reason is not None:
            return (
                f"this run stopped at {format_elapsed(self._state.elapsed_s)} on a failure, not "
                f"a pause ({self._failure_reason}), so where it stands is not a place to branch; "
                f"{_BRANCH_AT_AN_EARLIER_POINT}"
            )

        if self.has_reached_supported_limit:
            return (
                f"this run stands at {format_elapsed(self._state.elapsed_s)}, the supported run "
                "length, where no step is left to take, so a branch opened where it stands could "
                f"not be run; {_BRANCH_AT_AN_EARLIER_POINT}"
            )

        if self._state.step_count == 0:
            return (
                "this run stands at its opening and has recorded nothing to branch from; to "
                f'branch at the opening, choose it under "{FORK_POINT_LABEL}" and press '
                f'"{TAKE_FORK_LABEL}"'
            )

        return None

    def _keyframe_before(self, step_count: StepCount) -> Keyframe | None:
        """Where the step ending after `step_count` steps began, or None where no step ends there.

        The result is the instant one step earlier and the state stored for
        it. So both ends of the step are read from stored states, as a fork's
        state is. On a branch, the step that reached the fork began in the
        parent's run. The branch holds its parent's stored states up to the
        fork, so it reads that state from its own record (`PL-FST0`). No step
        reaches the case's opening.

        Args:
            step_count: How many steps the case had completed at the step's
                end.
        """

        if step_count == 0:
            return None

        return self._stored_keyframe(self._instant_after(StepCount(step_count - 1)))

    def _stored_keyframe(self, instant_s: CaseInstant) -> Keyframe:
        """Return `instant_s` with the state this run stored for it.

        Every state that this controller tests a mark against or opens a
        branch from is read here, from the one record that the run's steps
        wrote (`SimulationState.stored_states`, `PL-MH9J`). `_stored_fractions`
        reads a snapshot's fractions from the same record.

        Raises:
            SimulationConfigurationError: This run stores no state at
                `instant_s`, because the instant is before the run opened or
                after the second it has reached.
        """

        return Keyframe(instant_s, self._state.stored_states.state_at(instant_s))

    def _stored_fractions(self, instant_s: CaseInstant) -> Mapping[RecordedQuantity, Fraction]:
        """Return each compartment's fraction of 1 atm in the state stored for `instant_s`.

        `COMPARTMENT_STATE_INDEX` pairs each compartment with its position in
        the state, as it does for a chart trace. Each fraction is built as a
        `Fraction` under the compartment's name. The run checked each one when
        it stored the state, so none is refused here.

        Raises:
            SimulationConfigurationError: This run stores no state at
                `instant_s`.
        """

        state = self._state.stored_states.state_at(instant_s)

        return {
            quantity: Fraction(state[index], name=COMPARTMENT_FRACTION_NAMES[quantity])
            for quantity, index in COMPARTMENT_STATE_INDEX.items()
        }

    def _crossing_of_step(
        self, stepped_from: Keyframe | None, stepped_to: Keyframe
    ) -> BookmarkCrossing | None:
        """The marks that the step from `stepped_from` to `stepped_to` crossed, using current marks.

        The result is computed again from the rule that `advance` halts by, for
        that one step, with each compartment read from the two states passed
        in. Each caller passes the states stored for the two ends of the step.
        The result is not read from any record of crossings. A step that halted
        nothing kept no record. A halt's record names only what was marked when
        the run stopped, so a mark added inside the halting step afterwards
        would be missing from it (`PL-2N43`). Every branching method asks about
        the step ending at its fork through this method. The standings also use
        it, for the step a run opened on or stands on (`PL-1ZQ4`). The reading
        at the end of the step is the state a branch opens from. So the
        branch's first step begins where this step ends, and the branch does
        not cross again a height that this step arrived at.

        Args:
            stepped_from: Where the step began, or None where no step ends at
                `stepped_to`, so nothing was crossed.
            stepped_to: Where the step ended.
        """

        if stepped_from is None or self._bookmarks.is_empty:
            return None

        return self._bookmarks.crossings_between(
            before_s=stepped_from.instant_s,
            after_s=stepped_to.instant_s,
            before=self._compartment_mac_multiples(stepped_from.state),
            after=self._compartment_mac_multiples(stepped_to.state),
        )

    def _resume_point_at_mark(self, bookmark: TimeBookmark) -> ResumePoint:
        """Return everything a branch opening at the step that reached `bookmark` needs.

        Raises:
            SimulationConfigurationError: If any of the following is true. This run is a
                branch, or its frame has failed (`fork_refusal`). It holds no
                time bookmark at that instant. It has not passed the mark. Or
                the fork instant is not a whole number of this run's steps,
                which cannot happen for an instant built from a step count.
        """

        self._require_forkable()
        held = self._bookmarks.held_time_bookmark(bookmark)

        if held not in self._passed_time_bookmarks():
            raise SimulationConfigurationError(
                f"this run's clock stands at {format_elapsed(self._state.elapsed_s)}, short of "
                f"the mark at {format_elapsed(held.instant_s)}, so the case holds no state there "
                "to branch from; a mark can be branched at once the run has passed it, or with "
                f'"{HERE_FORK_NAME}" while the run is stopped on the step that crosses it'
            )

        step_count = self._steps_to_reach(held)
        fork_s = self._instant_after(step_count)

        return self._resume_point(
            self._run_definition.reaching_segment_at(fork_s), self._stored_keyframe(fork_s)
        )

    def _passed_time_bookmarks(self) -> tuple[TimeBookmark, ...]:
        """Return the time bookmarks that this run's standings show as passed.

        These are the marks that the run's clock is at or past. The method reads
        `bookmark_standings` instead of comparing times here. So a mark is offered for a
        fork exactly when its row shows it as passed.
        """

        standings = self.bookmark_standings()

        return tuple(
            bookmark
            for bookmark in self._bookmarks.time_bookmarks
            if standings.of_time_bookmark(bookmark) is MarkStanding.PASSED
        )

    def _steps_to_reach(self, passed: TimeBookmark) -> StepCount:
        """How many of this run's steps reach `passed`, a mark that the run is at or past."""

        return passed.steps_to_reach()

    def _instant_after(self, step_count: StepCount) -> CaseInstant:
        """The case instant where this run stands once `step_count` steps are complete.

        It forms the same product as `SimulationState.elapsed_s`, a whole
        number of seconds. So an instant derived here is the one the clock
        reads after that many steps.
        """

        return CaseInstant(step_count * SIMULATION_STEP_S)

    def _require_forkable(self) -> None:
        """Refuse a fork from a run that is a branch, or whose frame has failed.

        Raises:
            SimulationConfigurationError: This run is a branch, or the frame
                it is drawn in has failed (`fork_refusal`). A branch of a
                branch is excluded on purpose, not merely unimplemented
                (`PL-TFX5`). Refusing it here also covers a caller that holds
                a branch directly, which `BranchedCase` cannot control.
        """

        refusal = self.fork_refusal

        if refusal is not None:
            raise SimulationConfigurationError(refusal)

    def _refusal_as_a_branch(self) -> str | None:
        """Why a fork from this run is refused because the run is a branch, or None for a trunk.

        This is the first of `fork_refusal`'s two reasons. It is kept separate
        because its message is about the run's place in the case rather than
        about its frame.
        """

        if self._opened_from is None:
            return None

        return (
            "this run is itself a branch opened at "
            f"{format_elapsed(self._opened_from.fork.instant_s)}, and a branch of a branch "
            "is refused rather than silently flattened; branch from the trunk instead"
        )

    def _resume_point(self, segment: RunSegment, fork: Keyframe) -> ResumePoint:
        """Return a branch's whole provenance: the stretch it opens inside and where it stands.

        **The step ending at the fork is named here, once, for every branching
        method** (`PL-1ZQ4`). Whichever method named the fork, the branch then
        tests that step against the marks as they are at that moment
        (`_crossings_stood_on`, `_halt_crossing`). So a branch taken at a
        control event, at a mark, or where the run stands opens on the same
        step, tested the same way. Before this, each method passed in its own
        crossing, and `resumed_at` passed none. A branch opened at a keyframe
        where the trunk was halted then treated the halt's marks as lying
        before the branch.

        **A fork that leaves no step to take is rejected here, for every
        branching method** (`PL-VHQX`). A branch opened on the supported run
        length could never be run. Its banner sent the user to Reset. A
        branch's Reset returns it to its fork, so the only way out on screen
        led back to the same stop. `resumed_here` already refused to branch
        where a run stands at the limit. A mark on the limit was the one route
        left, and `mark_fork_points` no longer offers it.

        Args:
            segment: The stretch of this run under which the step that reaches
                `fork` ran (`RunDefinition.reaching_segment_at`). It opened at
                the second where the branch's own run definition opens.
            fork: The instant at which the branch is taken, and the state that
                this run stored for it.

        Raises:
            SimulationConfigurationError: The fork instant is not a whole
                number of this run's steps, so a branch could not continue the
                case's step count exactly. Or the fork lies on the supported
                run length, so the branch would have no step to take.
        """

        step_count = StepCount(int(fork.instant_s) // SIMULATION_STEP_S)

        # A fork's instant is a whole second and a step is 1 s, so no fork fails
        # this check today. It stays in case the step is changed from 1 s. A
        # fork between two steps is then refused, rather than opening a branch
        # whose step count disagrees with its clock.
        if step_count * SIMULATION_STEP_S != fork.instant_s:
            raise SimulationConfigurationError(
                f"{fork.instant_s} s is not a whole number of this run's "
                f"{SIMULATION_STEP_S} s steps, so a branch could not continue the case's "
                "step count exactly"
            )

        if self._reason_a_step_would_be_refused_after(step_count) is not None:
            raise SimulationConfigurationError(
                f"a branch at {format_elapsed(fork.instant_s)} would open on the supported run "
                "length, where no step is left to take, so it could never be run; "
                f"{_BRANCH_AT_AN_EARLIER_POINT}"
            )

        return ResumePoint(
            segment=segment,
            fork=fork,
            step_count=step_count,
            accounting_anchor_l=(
                self._state.uptake_system.agent_simulation_validator.initial_agent_l
            ),
        )

    def drawn_window(self, start_s: float, stop_s: float, columns: int) -> DrawnWindow:
        """Return the states to plot across an axis, each read from this run's stored states.

        The chart reads its states here. Each one is the state that the run
        stored for a whole second (`SimulationState.stored_states`). So a
        point on a trace is the value that the readout showed at that second
        (`PL-MH9J`).

        **The axis is a viewport, and the run fills it.** Both bounds come from
        the axis that the caller has just set, and that axis may legitimately
        extend past the run. `chart_time_base.following_window` keeps
        `live_headroom_s` of empty axis to the right of the newest instant.
        `fitted_window` returns the full width of the chosen rung, however short
        the run is. Both do this deliberately. The axis width at which a trace is
        drawn then stays fixed, so the trace's slope means the same thing at every
        moment of every run. The drawn range is therefore clipped to the part of
        the axis that the run covers. That clipping is not the coercion that
        `CLAUDE.md` forbids. Nothing is substituted or defaulted, and
        `DrawnWindow.times_s` lists exactly which instants were returned. So a
        caller can see where the run ends, rather than being given a value for an
        instant the run never reached. The run's record of stored states
        refuses a request for such an instant (`StoredStates.state_at`).

        **The column spacing comes from the axis, not from the clipped
        range.** That keeps the grid anchored. The axis span is a property of
        the selected time base, so it is constant. The drawn seconds
        therefore stay in place as the window follows the run, and only the
        newest column is new. Deriving the spacing from the clipped range
        instead would move every column on every frame early in a run.
        `chart_time_base.drawn_seconds` chooses the seconds, and says how the
        grid is anchored.

        **A peak or a trough between two columns is drawn too.** Where the
        columns are more than a second apart, a compartment can turn between
        two of them, as the alveolar fraction does a few seconds after the
        vaporizer is turned down. `chart_time_base.extreme_seconds` finds the
        second at which each compartment is highest and lowest between two
        drawn seconds, and that second is drawn where its value lies outside
        both. So each compartment's highest and lowest stored values between
        two columns are on its trace (`PL-BLZJ`).

        Args:
            start_s: Left edge of the axis, in simulated seconds.
            stop_s: Right edge of the axis, in simulated seconds. It must not
                be before `start_s`.
            columns: The number of grid columns the axis is divided into, at
                least two. The spacing this gives is rounded down to a whole
                number of seconds, and a spacing of less than one second is
                raised to one second (`chart_time_base.grid_spacing_s`). So
                the grid can have more columns than this, though fewer than
                twice as many. It has fewer columns than this where the axis
                spans fewer seconds than it has columns. The
                points actually drawn are these columns, the control events
                inside the window, the two ends of the drawn range, and the
                second of each peak or trough between two of those. So this
                value sets the grid, not the number of points.

        Returns:
            The states at the drawn instants, bound to this run's agent.

        Raises:
            SimulationConfigurationError: If `columns` is fewer than two, either
                bound is not finite, or `stop_s` precedes `start_s`.
        """

        spacing_s = _axis_spacing_s(start_s, stop_s, columns)
        # The axis and the run use one clock, so nothing is converted here.
        # The range is only clipped to the span the run actually holds. The
        # lower clip is where this run *began*, not zero. A branch begins at
        # its fork, and the axis may legitimately extend to the left of the
        # fork. The run stores no state from before it began, and its record
        # refuses such a second rather than returning the nearest state.
        # The drawn range also starts and ends on whole seconds, because the
        # run holds no instant between them. So an axis edge that lies inside
        # a second is moved inward to the nearest whole second.
        first_s = max(ceil(start_s), self.began_at_s)
        last_s = min(floor(stop_s), self._run_definition.reached_s)

        if last_s < first_s:
            # The axis and the run do not overlap. Two ordinary states cause
            # this, and neither is an error. One is an axis entirely ahead of
            # a run at the very start of the run. The other is an axis entirely
            # to the left of a branch's fork, which a user sees before the
            # branch point scrolls into view. An empty window draws nothing,
            # which is not the same as drawing a zero.
            return DrawnWindow(
                substance_id=self._agent.agent_id,
                times_s=(),
                states=(),
                alveolar_ventilations_l_min=(),
            )

        times_s = drawn_seconds(
            first_s,
            last_s,
            spacing_s,
            events_s=tuple(segment.opened_at_s for segment in self._run_definition.segments),
        )
        stored_states = self._state.stored_states

        # A window whose every second is a column has no second between two
        # columns, so its fractions are not read a second time.
        if len(times_s) < last_s - first_s + 1:
            times_s = _with_extremes(
                first_s,
                last_s,
                times_s,
                stored_states.fraction_series(CaseInstant(first_s), CaseInstant(last_s)),
                self._ventilated_seconds(CaseInstant(first_s), CaseInstant(last_s)),
            )

        return DrawnWindow(
            substance_id=self._agent.agent_id,
            times_s=times_s,
            states=tuple(stored_states.state_at(instant_s) for instant_s in times_s),
            alveolar_ventilations_l_min=tuple(
                self._reaching_alveolar_ventilation_l_min(instant_s) for instant_s in times_s
            ),
        )

    def _reaching_alveolar_ventilation_l_min(self, instant_s: CaseInstant) -> AlveolarVentilation:
        """Return the alveolar ventilation of the step that reached `instant_s`, in L/min.

        It is read from the stretch that `RunDefinition.reaching_segment_at`
        returns, the settings the stored state at that second was stepped
        under. The wash-in plot draws nothing at a state that a step at zero
        ventilation reached (rule 3 of `app/wash_in.py`). At the second a
        change was made, the state was reached under the earlier setting, so
        a trace ends on the second that ventilation stopped. At the run's
        opening no step has reached the state, and the result is the first
        stretch's setting, as `SimulationSnapshot.reaching_alveolar_ventilation_l_min`
        says.

        Raises:
            SimulationConfigurationError: As `reaching_segment_at`, for a
                second before the run opened or past the one it has reached.
        """

        return self._run_definition.reaching_segment_at(
            instant_s
        ).settings.alveolar_ventilation_l_min

    def _ventilated_seconds(
        self, first_s: CaseInstant, last_s: CaseInstant
    ) -> npt.NDArray[np.bool_]:
        """Return whether a ventilated step reached each second from `first_s` to `last_s`.

        Each entry applies `wash_in.is_ventilated` (rule 3) to the alveolar
        ventilation of the stretch that reached that second. That is the
        stretch `_reaching_alveolar_ventilation_l_min` reads, and
        `RunDefinition.reaching_stretches` returns the stretches of the whole
        range in one pass.

        Raises:
            SimulationConfigurationError: As `RunDefinition.reaching_stretches`.
        """

        stretches = self._run_definition.reaching_stretches(first_s, last_s)

        return np.repeat(
            [
                is_ventilated(stretch.settings.alveolar_ventilation_l_min)
                for stretch, _, _ in stretches
            ],
            [last_s - first_s + 1 for _, first_s, last_s in stretches],
        )

    def start(self) -> None:
        """Start or resume the run, refusing a session that cannot continue.

        Raising an error rather than quietly declining is deliberate. If a
        start were silently ignored, the interface would show a stopped run
        with no sign that starting it did nothing. That is the hidden mode
        `CLAUDE.md` forbids.

        Two states are refused, for the same reason but with different
        meanings. A failed session would raise again on its first tick. A
        session standing at the supported run length would have its first
        step refused by the core. Neither can be resumed. Each error says
        which state it is, so a caller reporting the refusal does not have to
        guess.
        """

        if self._failure_reason is not None:
            raise SimulationExecutionError(
                f"cannot resume a failed simulation ({self._failure_reason}); reset it first"
            )

        supported_limit_reason = self.supported_limit_reason

        if supported_limit_reason is not None:
            raise SimulationDomainLimitError(
                f"this run has reached the supported run length "
                f"({supported_limit_reason}); reset it to start a new run"
            )

        if not self._is_running:
            self._keep_crossings_stood_on()

        self._is_running = True

    def pause(self) -> None:
        self._is_running = False

    def reset(self) -> None:
        """Stop the run, clear any failure or limit, and clear dynamic state.

        Settings are preserved. So are the bookmarks, which record what the
        user asked about rather than what the run produced. A reset is for
        running the same case again, and the bookmarks ask about that same
        case. This method and `set_agent` are the ways out of a failed
        session, and out of a session that has reached the supported run
        length. Every compartment goes back to its initial state and the step
        count goes back to zero. So nothing carries over from the run that
        could not continue.

        **A branch goes back to its fork rather than to zero**, because that
        is where the branch began. A branch does not hold the case's induction
        state. Clearing the branch to an empty system would put the patient at
        zero agent, at a case time when the model says the patient already
        holds agent. That is a plausible state that never happened.
        `CLAUDE.md`'s safety-critical standard prefers an obvious failure to
        that outcome. The branch's clock goes back to the fork instant too. So
        the case's supported run length is counted from where the branch
        actually starts. No branch opens on the limit itself, because
        `_resume_point` rejects a fork with no step left (`PL-VHQX`). So a
        branch's Reset never returns it to a stop it cannot leave.

        **A reset branch keeps its settings and the entries it opened with**
        (`PL-K5BS`, `PL-ZR49`). A trunk reopens under its current settings,
        because nothing comes before its opening. A branch reopens on its
        parent's stretch (`opened_from.segment`), which is the parent's record
        and not the branch's to change. So the settings in force are recorded
        at the fork in the run definition, as `_open_at` does for every
        branch. The control timeline
        opens with the entries that the branch first opened with
        (`RunRecord.opened_with`). After them it records each setting that
        differs from the one the branch opened under. A reset branch whose
        user kept no change records nothing after them. A setting that the
        user changed and kept still counts as their work. So the trunk's
        Reset asks before it discards that work
        (`RunRecord.changes_since_opening`).

        Raises:
            SimulationConfigurationError: If the settings record that the run
                definition opens on cannot be built from the values that the
                compartments hold. That happens when the tissue flows no
                longer sum to the cardiac output. Since `PL-HQF5` and
                `PL-Z0HN`, only a perfusion fraction written in a way that
                bypasses its guard can make them disagree. The error is raised
                before anything is cleared, so the run is exactly as it was.
                It is still running if it was. Its state, run definition,
                timeline and any recorded failure are unchanged. The interface
                halts the run on this error (`RunView._handle_reset`), because
                the next step would be refused on the same record
                (`PL-M4M0`).
        """

        # Read the settings record before anything is cleared, because building it
        # is the one step here that the core can refuse (see above). The
        # record holds no dynamic value, so the record read here is the one the
        # cleared system would give afterwards (`PL-M4M0`).
        settings = self._state.uptake_system.equation_settings()

        self._runs_discarded += 1
        self.pause()
        self._failure_reason = None
        self._failure_kind = None
        self._rejected_accounting = None
        self._failed_frame_reason = None
        self._recorded_supported_limit_reason = None
        self._forget_reached_marks()

        if self._opened_from is not None:
            # A branch's beginning is the fork, so it keeps the states stored
            # up to the fork and discards the ones its own steps stored.
            # Resetting to a cleared system would put the patient at zero
            # agent at a case time when the model says the patient is loaded.
            # That is a plausible state that never happened, not the start of
            # anything.
            stored_through_fork = self._state.stored_states.through(
                self._opened_from.fork.instant_s
            )
            self._state.reset()
            self._open_at(self._opened_from, settings, self._opened_with, stored_through_fork)
            return

        self._state.reset()
        self._run_definition = RunDefinition(settings, opened_at_s=CaseInstant(0))
        self._note_recorded_settings()
        self._clear_control_timeline()

    # There is deliberately no `set_circuit_volume` here (`PL-GYH2`). The
    # circuit volume is a fixed model parameter, not a control. It is set once,
    # when this controller builds the system, and no interface control changes
    # it after that. The setter that used to be here was public and unbounded.
    # So it gave every caller of the app layer a way to set a circuit volume
    # outside the verified domain, for a control that no teaching case has
    # asked for. `BreathingCircuit.set_circuit_volume` stays, because
    # it is the only way `_build_state()` can pass the parameter to the circuit.
    # What was removed is the app-level passthrough, not the core primitive.
    # `docs/INTERFACE.md` § "The circuit and alveolar gas volumes have no
    # supported range" gives the argument.

    def set_fresh_gas_flow(self, fresh_gas_flow_l_min: FreshGasFlow) -> None:
        self._change_setting(
            ControlInput.FRESH_GAS_FLOW,
            fresh_gas_flow_l_min,
            held=lambda system: system.circuit.fresh_gas_flow_l_min,
            apply=AgentUptakeSystem.set_fresh_gas_flow,
        )

    def set_delivered_concentration_percent(self, delivered_concentration_percent: Percent) -> None:
        self._change_setting(
            ControlInput.DELIVERED,
            delivered_concentration_percent,
            held=lambda system: system.circuit.delivered_concentration_percent,
            apply=AgentUptakeSystem.set_delivered_concentration_percent,
        )

    def set_alveolar_ventilation(self, alveolar_ventilation_l_min: AlveolarVentilation) -> None:
        self._change_setting(
            ControlInput.ALVEOLAR_VENTILATION,
            alveolar_ventilation_l_min,
            held=lambda system: system.alveoli.alveolar_ventilation_l_min,
            apply=AgentUptakeSystem.set_alveolar_ventilation,
        )

    def set_cardiac_output(self, cardiac_output_l_min: CardiacOutput) -> None:
        self._change_setting(
            ControlInput.CARDIAC_OUTPUT,
            cardiac_output_l_min,
            held=lambda system: system.patient.cardiac_output_l_min,
            apply=AgentUptakeSystem.set_cardiac_output,
        )

    def _change_setting[Setting: float](
        self,
        control: ControlInput,
        value: Setting,
        *,
        held: Callable[[AgentUptakeSystem], Setting],
        apply: Callable[[AgentUptakeSystem, Setting], None],
    ) -> None:
        """Apply one setting through the core and record the change, for each of the four setters.

        Every setter takes the same five steps, in this order. A stopped run
        refuses the setting before anything is applied
        (`_refuse_a_setting_on_a_stopped_run`), and so does a run whose core
        holds a setting this controller did not record
        (`_refuse_a_setting_after_an_unrecorded_one`). The value in force is read. The
        new value goes through the core's own setter, which refuses a value
        outside its supported range. `_record_control_change` then records the
        change, with a way to write the old value back if the settings record
        refuses it. Each public setter keeps the checked type that only its
        range check builds. Only the steps are shared, so a fifth control gets
        the refusal, the record and the write-back by calling this method
        (`PL-M7K2`).

        Args:
            control: The control the setting belongs to.
            value: The new setting, already of its checked type.
            held: Reads the setting in force from the uptake system.
            apply: The uptake system's setter for this control.

        Raises:
            SimulationConfigurationError: If the run has stopped, if the core
                refuses the value, or if the settings record refuses it. In
                each case the run is left as it was.
            SimulationExecutionError: If the core holds a setting this
                controller did not record. Nothing is applied.
        """

        self._refuse_a_setting_on_a_stopped_run(control)
        self._refuse_a_setting_after_an_unrecorded_one()
        system = self._state.uptake_system
        previous_value = held(system)
        apply(system, value)
        self._record_control_change(
            control, previous_value, held(system), restore=lambda: apply(system, previous_value)
        )

    def _refuse_a_setting_on_a_stopped_run(self, control: ControlInput) -> None:
        """Refuse a setting on a run that has stopped, before anything is applied.

        `_change_setting` calls this first. A run stops on a failure or
        at the supported run length, and no step runs after either. If a
        setting were applied here, the dial would show a setting that no step
        will ever run under, beside values it did not produce. The control
        record would also claim a change at the stop instant that never acted
        on the patient (`PL-3B34`). The refusal states only one reason, that
        no step will run under the new setting. It does not claim that the
        values on screen were computed under the setting in force. A run can
        fail on the first step after a setting was accepted, and then no value
        it holds was computed under that setting either (adversarial review of
        `PL-J5GC`).

        So the setting is refused, and nothing is applied or recorded.
        `RunView._apply_setting` treats the error as a refused setting. The
        dial is written again from the run and springs back, and the banner
        names the stopped run's way out (`dashboard_frame.notice`). Reset
        keeps every setting, so the user sets the dial on the new run. At
        the supported run length a branch opened at an earlier instant also
        takes a new setting, and each of its dials starts at what it was set
        to at that instant (`_branch_from`). `set_agent` is not refused,
        because it starts a new case and is a way out of a stopped run.

        Args:
            control: The setting that was asked for, named in the refusal.

        Raises:
            SimulationConfigurationError: If the run has failed or stands at
                the supported run length.
        """

        if not self.refuses_settings:
            return

        raise SimulationConfigurationError(
            f"the {CONTROL_INPUT_LABELS[control].lower()} setting cannot be changed on a "
            "stopped run, because no step will run under a new one"
        )

    @property
    def reached_s(self) -> CaseInstant:
        """The instant this run has reached, read from its definition.

        A preview starts here (`preview_window`), and the chart's preview
        region starts here too, so the two are read from one place.
        """

        return self._run_definition.reached_s

    @property
    def refuses_settings(self) -> bool:
        """Whether this run refuses every setting, because it has stopped.

        A run stops on a failure or at the supported run length, and no step
        runs after either (`_refuse_a_setting_on_a_stopped_run`). The chart
        reads this too. A preview of a setting that the run would refuse
        describes a future the run cannot have, so a stopped run draws none
        (`PL-5B1N`).
        """

        return self._failure_reason is not None or self.has_reached_supported_limit

    def preview_settings(self, preview: SettingPreview) -> UptakeEquationSettings:
        """Return the settings this run would continue under if `preview` were applied now.

        The settings are built the way a branch builds its own (`_branch_from`).
        A trial run is built from the settings in force. It is then checked to
        have every value this run has (`_disagreements_with`). Then the
        previewed value goes through the trial's own setter. So the value is
        checked by the same core setter that would apply it. A change of cardiac
        output also changes every tissue blood flow, exactly as applying it
        would. This run is not touched. The trial is a separate object, and it
        is discarded.

        The result for the last preview is cached, because a drag asks for the
        same settings on every frame while the run plays. The cache is keyed on
        the agent, the settings in force and the preview, so it cannot be
        returned for anything else.

        Args:
            preview: The control and the value the user is trying.

        Returns:
            The settings record the run would continue under.

        Raises:
            PreviewOfAnotherCase: If the trial run was rebuilt with a value
                this run does not have. Its message names the dial, and its
                note names each value that differs.
            SimulationConfigurationError: If this run has stopped, or if the
                core refuses the value.
            SimulationExecutionError: If the core holds a setting this
                controller did not record, so applying the value would be
                refused too (`_refuse_a_setting_after_an_unrecorded_one`).
        """

        self._refuse_a_setting_on_a_stopped_run(preview.control)
        self._refuse_a_setting_after_an_unrecorded_one()
        in_force = self._run_definition.segments[-1].settings
        key = (self._agent.agent_id, in_force, preview)

        if self._preview_memo is not None and self._preview_memo[0] == key:
            return self._preview_memo[1]

        trial = SimulationController(
            agent_id=self._agent.agent_id,
            circuit_volume_l=in_force.circuit_volume_l,
            fresh_gas_flow_l_min=in_force.fresh_gas_flow_l_min,
            delivered_concentration_percent=in_force.delivered_concentration_percent,
            alveolar_ventilation_l_min=in_force.alveolar_ventilation_l_min,
            cardiac_output_l_min=in_force.cardiac_output_l_min,
        )
        disagreements = self._disagreements_with(trial, in_force, "in the preview")

        if disagreements:
            # The user reads the first text in the banner, as for a refused
            # branch (`_branch_from`). A developer reads each value that
            # differs in the note. The note is not logged here, because a drag
            # asks for a preview on every frame (`RunView.request_preview`).
            refusal = PreviewOfAnotherCase(
                f"the {CONTROL_INPUT_LABELS[preview.control].lower()} preview would not start "
                "from the values this run holds, so it would predict a different case. The "
                "simulator's data may have changed since this run began, or the simulator may "
                "have a fault. Reopen the simulator and run the case again to preview a "
                "setting. If this notice comes back, the cause is a fault in the simulator"
            )
            refusal.add_note(
                "a preview would be drawn from values this run does not hold, so it would "
                f"predict a different case: {'; '.join(disagreements)}"
            )

            raise refusal

        match preview.control:
            case ControlInput.FRESH_GAS_FLOW:
                trial.set_fresh_gas_flow(FreshGasFlow(preview.value))
            case ControlInput.DELIVERED:
                trial.set_delivered_concentration_percent(
                    Percent(preview.value, name="delivered_concentration_percent")
                )
            case ControlInput.ALVEOLAR_VENTILATION:
                trial.set_alveolar_ventilation(AlveolarVentilation(preview.value))
            case ControlInput.CARDIAC_OUTPUT:
                trial.set_cardiac_output(CardiacOutput(preview.value))

        settings = trial._run_definition.segments[-1].settings
        self._preview_memo = (key, settings)

        return settings

    def preview_window(
        self, preview: SettingPreview, start_s: float, stop_s: float, columns: int
    ) -> DrawnWindow:
        """Return the states this run would pass through under `preview`, from its reach onward.

        **This is a prediction, and it is computed as one.** The run stores
        no state past the second it has reached, so there is nothing there to
        read. `core.prediction.predicted_states` computes the states. It
        starts from the state that the run stored for the second it has
        reached, and continues under `preview_settings(preview)`. It uses the
        same governing equations and the same model version, and it is
        deterministic. Nothing in this run is written.

        This is the one reader whose states no step wrote. They are drawn and
        used for nothing else. A predicted state can differ in its last bits
        from the state that the run stores when it reaches that second
        (`core/prediction.py`).

        **For its first hour the prediction takes one step for each second,
        as the run does, and is drawn by the rule that `drawn_window` draws
        the run by**: at the grid seconds, at its two ends, and at the second
        of each peak or trough between two of those (`_with_extremes`). A
        trace can peak after the reach. With the vaporizer turned down, the
        alveolar concentration keeps rising for some seconds, and the venous
        and vessel-rich concentrations for a minute or more. **Past
        `PREVIEW_EXACT_S`, it predicts only the grid seconds and the right
        edge** (`predicted_states_at`), because no compartment turns between
        two columns there, and its constant gives the measurement. The
        F_A/F_I ratio can still cross equilibrium between two of those
        columns, so the seconds of such a pair are predicted one by one and
        the crossing second is drawn too (`_with_later_crossings`). The
        prediction ends at the axis's right edge, or at the end of the
        supported run length if that comes first, because the model is not
        claimed to represent a patient past it.

        **The last window is kept, and a frame with the same inputs draws it
        again.** The key holds the agent, the preview's settings, the reach,
        the state stored there, the right edge and the grid spacing, which are
        every input the window is computed from. So a kept window is the
        window that computing it again would give.

        Args:
            preview: The control and the value the user is trying.
            start_s: Left edge of the axis, in simulated seconds.
            stop_s: Right edge of the axis, in simulated seconds.
            columns: The number of grid columns the axis is divided into, as
                for `drawn_window`.

        Returns:
            The predicted states, starting at the run's reach. The first state
            is the run's own state there, so the prediction meets the run. It
            is empty where the axis ends at or before the reach.

        Raises:
            SimulationConfigurationError: As `drawn_window` raises it for the
                axis, and as `preview_settings` raises it for the preview.
        """

        spacing_s = _axis_spacing_s(start_s, stop_s, columns)
        settings = self.preview_settings(preview)
        reached_s = self._run_definition.reached_s
        horizon_s = min(floor(stop_s), MAXIMUM_ELAPSED_SIMULATION_TIME_S)

        if horizon_s <= reached_s:
            return DrawnWindow(
                substance_id=self._agent.agent_id,
                times_s=(),
                states=(),
                alveolar_ventilations_l_min=(),
            )

        reached_state = self._state.stored_states.state_at(reached_s)
        key: _PredictionKey = (
            self._agent.agent_id,
            settings,
            int(reached_s),
            reached_state,
            horizon_s,
            spacing_s,
        )

        if self._prediction_memo is not None and self._prediction_memo[0] == key:
            return self._prediction_memo[1]

        exact_s = min(horizon_s, reached_s + PREVIEW_EXACT_S)
        predicted = predicted_states(settings, reached_state, reached_s, CaseInstant(exact_s))
        fractions = tuple(zip(*predicted, strict=True))
        # The first second is the run's own state at its reach, which the
        # run's own step reached. Every later second is a predicted state,
        # which a step under the previewed settings reached.
        reach_ventilation_l_min = self._reaching_alveolar_ventilation_l_min(reached_s)
        exact_times_s = _with_extremes(
            reached_s,
            exact_s,
            drawn_seconds(reached_s, exact_s, spacing_s, events_s=()),
            tuple(fractions[index] for index, _ in FRACTION_STATE_NAMES),
            (
                is_ventilated(reach_ventilation_l_min),
                *(is_ventilated(settings.alveolar_ventilation_l_min),) * (exact_s - reached_s),
            ),
        )
        later_times_s = tuple(
            second
            for second in drawn_seconds(exact_s, horizon_s, spacing_s, events_s=())
            if second > exact_s
        )
        # One name for the state at the end of the exact hour, so that the
        # later columns and the search for a crossing start from the same one.
        exact_state = predicted[-1]
        later_states = predicted_states_at(
            settings, exact_state, CaseInstant(exact_s), later_times_s
        )
        later_times_s, later_states = _with_later_crossings(
            settings, CaseInstant(exact_s), exact_state, later_times_s, later_states
        )

        times_s = exact_times_s + later_times_s
        window = DrawnWindow(
            substance_id=self._agent.agent_id,
            times_s=times_s,
            # The predicted states go into the one record that only the
            # chart reads. They are drawn and used for nothing else.
            states=tuple(predicted[instant_s - reached_s] for instant_s in exact_times_s)
            + later_states,
            alveolar_ventilations_l_min=tuple(
                reach_ventilation_l_min
                if instant_s == reached_s
                else settings.alveolar_ventilation_l_min
                for instant_s in times_s
            ),
        )
        self._prediction_memo = (key, window)

        return window

    def begin_control_adjustment(self) -> None:
        """Declare that the changes that follow are a new user adjustment.

        The interface calls this at the start of each input on a slider: a
        press on it, a key press that is not a held key's repeat, and a wheel
        notch (`_SettingSlider` in `app/qt_widgets.py`). Without it, the steps
        of one dial would be indistinguishable from one another. All arrive as
        a series of changes to the same control, and only the input device
        knows where one input ended and the next began. Inferring the boundary
        from the timing of the entries would need a threshold. No threshold
        survives the playback multiplier, because the same input spans more
        simulated time the faster the run is played.

        This method records nothing on its own and changes no simulation
        state. It only closes whichever adjustment is open, so the next change
        starts a new one. A held key's repeats call nothing here, so they join
        the adjustment that the key's first press opened, and the record shows
        the hold as one adjustment over an interval (`PL-PXTT`). A change that
        arrives with no adjustment open, such as a programmatic call or a test,
        becomes an adjustment of its own.
        """

        self._open_adjustment_control = None

    def _note_recorded_settings(self) -> None:
        """Remember the core's settings as the run definition now records them.

        Called after every write to `_run_definition` that can change its
        settings: where a branch opens, at Reset and at a recorded control
        change. `_build_state` stores the same key itself, because it must read
        the key before it replaces the old run. `_require_core_settings_recorded`
        compares against what is stored.
        """

        self._recorded_settings_key = self._state.uptake_system.settings_key()

    def _require_core_settings_recorded(self) -> None:
        """Refuse a step once the core's settings differ from the run's record.

        The readouts and the chart come from the steps, which run at whatever
        the core holds. A branch and a preview take their settings from the
        run definition, and the chart takes from it the seconds at which a
        setting changed. The definition holds only the settings this
        controller recorded. So a setting written to the core without going
        through this controller, such as
        `AgentUptakeSystem.set_cardiac_output` or a compartment's own setter,
        would leave the definition describing settings that the run did not
        step under. This check stops the run before the first step at the
        unrecorded setting instead (`PL-XRN8`). Nothing in `app/` writes to
        the core that way. The check is there so that a future caller fails
        here, visibly, rather than opening a branch or drawing a preview
        under settings that the run did not have.

        Where the settings now on the core are inconsistent, building the
        settings record refuses them first, with the more specific message
        that names the values that disagree.

        Reset starts a new run from the settings the core holds, so it clears
        the refusal.

        A setting changed through this controller is checked before it is
        applied, by `_refuse_a_setting_after_an_unrecorded_one`, because
        `_record_control_change` records the whole settings record and would
        otherwise adopt an unrecorded setting with it.

        Raises:
            SimulationConfigurationError: If the settings on the core fail the
                settings record's own checks.
            SimulationExecutionError: If they pass those checks but differ
                from the settings the run definition records.
        """

        system = self._state.uptake_system

        if system.settings_key() == self._recorded_settings_key:
            return

        system.equation_settings()

        raise _unrecorded_setting_error()

    def _refuse_a_setting_after_an_unrecorded_one(self) -> None:
        """Refuse a control change while the core holds a setting this controller did not record.

        `_record_control_change` records the whole settings record that the
        core holds. Without this check, a setting written to the core without
        going through this controller, such as a circuit volume, would be
        recorded with the next control change as if the user had made it,
        and the run would go on under it (`PL-S8FM`). The circuit and
        alveolar gas volumes cannot be changed during a run (`docs/INTERFACE.md`
        § "The circuit and alveolar gas volumes have no supported range"), and
        no control records a change to either. So the change is refused before
        anything is applied, with the error that a step gives in the same case.

        Where the settings record refuses the core's settings as they stand,
        such as after a perfusion fraction written in a way that bypasses its
        guard, this check lets the change go ahead. The record then refuses it
        after the write, with the values that disagree, and the change is
        written back (`PL-VCP4`).

        Raises:
            SimulationExecutionError: If the settings on the core pass the
                settings record's own checks and differ from the settings the
                run definition records.
        """

        system = self._state.uptake_system

        if system.settings_key() == self._recorded_settings_key:
            return

        try:
            system.equation_settings()
        except SimulationConfigurationError:
            return

        raise _unrecorded_setting_error()

    def _record_control_change(
        self,
        control: ControlInput,
        previous_value: float,
        new_value: float,
        *,
        restore: Callable[[], None],
    ) -> None:
        """Record one setting change, after the core has accepted it.

        This is called *after* the forwarding setter returns, so a refused
        setting records nothing. The core raises before this line is reached,
        and the exception reaches the interface. The core left the run
        unchanged, and the run keeps a timeline that says so.

        **The settings record can refuse a value that its compartment
        accepted** (`PL-VCP4`). A compartment checks only its own field, but
        the record checks the fields against each other. Building the record
        can then fail after the setter has already written the new value. So
        `restore` writes the previous value back through the same setter
        before the error is raised. The compartment, the run's definition
        and the timeline then all hold the previous setting, and the
        interface is right to say that the simulation is unchanged.
        `restore` cannot fail, because it writes a value that was in force.

        No write that its own guard checks can now lead the record to refuse.
        The record's one cross-field check is that the tissue flows sum to the
        cardiac output. Every flow is formed from the output when it is read
        (`PL-HQF5`), and a tissue's perfusion fraction cannot change once its
        patient has checked that the fractions sum to 1 (`PL-Z0HN`). Before
        those two items, a flow set directly on a tissue, or a changed
        fraction, led the record to refuse every later setting change. The
        write-back stays, because a fraction written in a way that bypasses
        its guard still leads to a refusal, and the tests produce one that way.

        Both values are read from the compartment that holds them, not taken
        from the caller's argument. The core rejects an out-of-range setting
        rather than clamping it, so the two are equal today. But if that ever
        stopped being true, a record of what was *asked for* would silently
        become a record of something the run never used. This timeline's whole
        claim is that applying it again reproduces the run.

        Two kinds of change are deliberately not recorded. In both, the model
        saw nothing:

        - a value equal to the one already in place, which a slider emits
          freely as a drag returns to a position; and
        - a change replaced by another within the same simulation step. Only
          the value in place when `advance()` runs is integrated. So a dial
          moved from 2% to 3% to 4% between two steps is, for the run, one
          change from 2% to 4%. Collapsing such changes makes the timeline a
          record of the run rather than of the mouse. If the collapse ends on
          the value the step began with, the entry is removed entirely,
          because nothing about the run differs.
        """

        if new_value == previous_value:
            return

        # Build the record before recording anything, because building it is
        # the only step here that the core can refuse (see the docstring).
        try:
            settings = self._state.uptake_system.equation_settings()
        except SimulationConfigurationError:
            restore()
            raise

        # Update the run definition first, because it records the settings
        # that the run steps under. The timeline
        # records the actions a user sees, and every conditional in
        # `_record_in_timeline` is about how those actions are grouped and
        # displayed. Both records are updated here rather than in the four
        # setters, because this is the one place that means "the core accepted
        # a setting change".
        self._run_definition.record_change(settings)
        self._note_recorded_settings()
        self._record_in_timeline(control, previous_value, new_value)

    def _record_in_timeline(
        self, control: ControlInput, previous_value: float, new_value: float
    ) -> None:
        """Add one accepted setting change to the control timeline, at the run's clock.

        `_record_control_change` calls this for a user's change. `_open_at`
        calls it for each setting in force that differs from the one a branch
        opened under. Both have already recorded the settings in the run
        definition. The rules below for grouping and collapsing entries are
        therefore kept in this one method. A change is merged into an earlier
        change to the same control at the same instant. The exception is an
        entry that the run opened with, which stays as it was recorded
        (`RunRecord.opened_with`).
        """

        # A change joins the open adjustment when it is to the same control
        # and the interface has declared no new input since the last change.
        # The interface declares each press on a slider, each key press that
        # is not a held key's repeat and each wheel notch, so each of those is
        # an adjustment of its own, and a held key is one (`docs/INTERFACE.md`
        # § "The control-input timeline", `PL-0T2H`, `PL-PXTT`).
        if control is not self._open_adjustment_control:
            self._adjustment_count += 1
            self._open_adjustment_control = control
            self._open_adjustment = self._adjustment_count

        # Two changes to one control inside a single step are one action. The
        # model integrated only the last value, so recording both would
        # describe settings the run was never computed under. Changes are
        # compared by their instant. Now that there is no sample index to stand
        # in for a step, the instant is what identifies a step (`PL-2FM6`).
        #
        # **The loop searches back across this instant rather than reading
        # only the newest entry** (`PL-TFX5`). Looking only at `[-1]` collapses
        # a control moved twice in a row. It misses the same control moved
        # twice with another control's move between them. So when two dials
        # were nudged and both put back, interleaved, four entries remained at
        # an instant at which the run did not change. Meanwhile
        # `RunDefinition.record_change` correctly recorded nothing, because it
        # compares whole settings with the previous stretch and so does not
        # depend on order. The two records then disagreed about when the run
        # changed, which is the one thing they are supposed to agree about.
        # This case can happen while the run is paused,
        # when `advance()` does nothing and every control a user touches
        # carries the same instant.
        for index in reversed(range(len(self._control_timeline))):
            entry = self._control_timeline[index]

            if entry.elapsed_s != self._state.elapsed_s:
                break

            if entry.control is not control:
                continue

            # An entry that the run opened with states where a branch began,
            # so a change at the fork is added after it rather than merged
            # into it (`PL-ZR49`). A dial set back to the parent's earlier
            # value then stays on the record as the user's change. If the
            # change were merged, it would delete the opened entry. The trunk's
            # Reset would then discard, without asking, a branch that the
            # user had changed.
            if entry in self._opened_with:
                break

            if entry.previous_value == new_value:
                self._control_timeline = (
                    *self._control_timeline[:index],
                    *self._control_timeline[index + 1 :],
                )
                return

            self._control_timeline = (
                *self._control_timeline[:index],
                replace(entry, new_value=new_value),
                *self._control_timeline[index + 1 :],
            )
            return

        self._control_timeline = (
            *self._control_timeline,
            ControlChange(
                elapsed_s=self._state.elapsed_s,
                adjustment=self._open_adjustment,
                control=control,
                previous_value=previous_value,
                new_value=new_value,
                unit=CONTROL_INPUT_UNITS[control],
            ),
        )

    def _compartment_mac_multiples(
        self, state: tuple[float, ...]
    ) -> Mapping[RecordedQuantity, MacMultiple]:
        """Every compartment a target could name, read from `state`, in the unit a target uses.

        Each compartment is converted once, through `formatting.mac_multiple`
        and this run's own `agent_mac_percent`. That is the same divisor
        through which the readout for that compartment is drawn. So a target and the number the
        user is looking at cannot come to mean different things.

        `COMPARTMENT_STATE_INDEX` pairs each quantity with its position, so no
        second list is written here. It is already the one place where a trace
        could come to carry another compartment's values. A crossing tested
        against the wrong compartment is the same defect as a trace drawn from
        the wrong one. Each entry is built as a `Fraction` under the
        compartment's name (`PL-7DJK`). A run checks each fraction when it
        stores a state, so no stored state is refused here.

        Args:
            state: A state vector in `governing_equations`' order.
                `_crossing_of_step` passes the state that a run stored for
                one end of a step.

        Raises:
            SimulationConfigurationError: If a fraction in `state` is outside
                0 to 1, naming the compartment.
        """

        return {
            quantity: mac_multiple(
                Fraction(state[index], name=COMPARTMENT_FRACTION_NAMES[quantity]),
                self._agent.mac.percent,
            )
            for quantity, index in COMPARTMENT_STATE_INDEX.items()
        }

    def bookmark_standings(self) -> BookmarkStandings:
        """Return the standing of each of this run's marks, without using a compartment value.

        The snapshot carries these standings. A halt also reads them directly, from this
        method (`SimulationView._restate_bookmark_panel`). When a halt comes from a failed
        frame, `snapshot()` may refuse as well, so the halt cannot read the standings
        from a snapshot. Every input below comes from the run's own record: the
        heights it reached, its opening instant, its clock, the run-length
        guard and the failure. None of these inputs builds a `Fraction`. So this method
        cannot raise for a value that a frame would refuse (`PL-YHR3`).

        **Both reasons for which `start` refuses to resume are passed on, because
        each one means the run can go no further** (`PL-N3N5`). A standing says
        whether a mark can still be reached, and only this controller knows that.
        The controller keeps the two reasons as `supported_limit_reason` and
        `_failure_reason`. `start` checks exactly these two to decide that the run
        cannot be resumed at all. When only the run-length cap was passed on and
        the failure was not, every mark on a failed run was shown as one the run
        had not reached *yet*, although its next step would raise as its last one
        did.

        **The heights the run crossed include those crossed by two particular
        steps, checked against the targets as they are now** (`PL-1ZQ4`,
        project owner 2026-10-17, ratified). The two steps are the step a
        branch opened on and, while the run is stopped, the step it stopped
        on. A target that either step crossed counts as reached. The targets
        are the ones that exist at this call, not the ones that existed when
        the step was taken. So a target added after the step has the same
        standing on the trunk and on every branch, whichever came first, the
        target or the branch. A time bookmark's standing is read from the
        run's clock alone (`PL-Z4MP`).
        """

        return self._bookmarks.standings(
            reached_crossings=self._heights_reached_now(),
            opened_at_s=self.began_at_s,
            elapsed_s=self._state.elapsed_s,
            stopped_at_cap=self.has_reached_supported_limit,
            run_failed=self._failure_reason is not None,
        )

    def _heights_reached_now(self) -> frozenset[tuple[RecordedQuantity, float]]:
        """Return the heights this run has reached, as its targets' standings read them.

        They are what the run recorded as it went, and what the steps in
        `_crossings_stood_on` cross. `bookmark_standings` shows these, and a
        removed target's record keeps whether its target was among them
        (`RemovedMark.reached`). So a target shown as reached when it was
        removed is reached again when an Undo puts it back, even after the run
        has left the step that crossed it (blind review of `PL-5GX4`).
        """

        return self._reached_crossings.union(
            *(_reached_heights(crossing) for crossing in self._crossings_stood_on())
        )

    def _crossings_stood_on(self) -> tuple[BookmarkCrossing, ...]:
        """What the step this run opened on and the step it stands on crossed, using current marks.

        There are two steps, and the second applies only while the run is
        stopped:

        - **The step a branch opened on.** It is checked at every read,
          however far the branch has run since. The branch opens standing on
          it (`ResumePoint`), as a fork at a halt always has.
        - **The step at whose end a stopped run's clock stands.** This applies
          whether the run is paused or halted, at its cap or not, and on a
          trunk or a branch. A run that is advancing stands on no step,
          because its position moves with every step. A failed run is left out
          too, because a failure is not a pause (`RunStatus.failure_reason`)
          and `resumed_here` refuses to branch there. `start` keeps what this
          step crossed when the run leaves it (`_keep_crossings_stood_on`). So
          a mark shown as reached while the run stood on its step is still
          shown as reached once the run moves on.

        A trunk treats a mark the same way as a branch opened on the same step,
        because both ask about the same step through `_crossing_of_step`, from
        the same stored states at both ends.
        """

        if self._bookmarks.is_empty:
            return ()

        steps: list[tuple[Keyframe | None, Keyframe]] = []
        standing_on_fork = False

        if self._opened_from is not None:
            steps.append(
                (self._keyframe_before(self._opened_from.step_count), self._opened_from.fork)
            )
            standing_on_fork = self._state.step_count == self._opened_from.step_count

        if not self._is_running and self._failure_reason is None and not standing_on_fork:
            steps.append(self._step_ending_here())

        return tuple(
            crossing
            for stepped_from, stepped_to in steps
            if (crossing := self._crossing_of_step(stepped_from, stepped_to)) is not None
        )

    def _step_ending_here(self) -> tuple[Keyframe | None, Keyframe]:
        """The step at whose end this run's clock stands, as the states stored for its two ends.

        The first keyframe is None at the case's opening, where no step ends.
        On a branch standing on its fork this is the step that reached the
        fork. Its end is the state that the branch opened from, which the
        parent stored for the fork. Its beginning is the state that the
        parent stored one second earlier. The branch's record holds both.
        """

        return (
            self._keyframe_before(self._state.step_count),
            self._stored_keyframe(self._state.elapsed_s),
        )

    def _halt_crossing(self) -> BookmarkCrossing | None:
        """Return the halt record, the current marks crossed by the step this run stopped on.

        The halt record is None unless the run stands where it stopped. A trunk
        stops on the step that halted it (`_halt_on`). A branch opens standing
        on the step that reached its fork, whichever way the branch was taken
        (`_open_at`). The run's next step clears the halt record. A run that
        is only paused did not stop on a mark. So its halt record is None even
        when the step it stands on crossed one.

        **The halt record names the current marks, which it reads at every
        call** (`PL-XV0D`). So it names a mark added after the halt that the step crosses. It does
        not name a removed mark. A mark that was removed and added back is named
        as it is now. The record is what the step crosses when it is tested
        again against the current marks, from the stored states at both ends.
        Every branch uses that test (`_crossings_stood_on`), and `advance`
        decides a halt from the same stored states (`PL-QVBR`). So the record
        for the step that halted a trunk includes every mark the trunk halted on,
        and a branch opened on that step names the same marks. When all of a
        halt's marks have been removed, this returns None.
        """

        if not self._stands_where_it_stopped:
            return None

        return self._crossing_of_step(*self._step_ending_here())

    def _keep_crossings_stood_on(self) -> None:
        """Record what the step this run stands on crossed, as the run leaves it.

        `start` calls this method. While the run is stopped,
        `_crossings_stood_on` reports the step it stands on. Once the run is
        advancing, that step is behind it. So what the step crossed is added
        to what the run has done, as `_halt_on` does with a halt's crossing.
        Without this, a target added while the run stood on its step would be
        shown as reached until Start and as not reached after it, although
        nothing about the target or the step had changed.
        """

        for crossing in self._crossings_stood_on():
            self._reached_crossings |= _reached_heights(crossing)

    def advance(self) -> None:
        """Advance the state, record history and halt on a crossing, unless the run is paused.

        The run definition's reach, the time up to which it describes the run,
        is moved after the step rather than before it. So a step that the core
        refuses, for a domain limit or a numerical failure, leaves the run
        definition describing a run that stopped where the state did. The run
        definition's `advance_to` records no state. `SimulationState.advance`
        stores the step's state, in the run's record of stored states.

        **The crossing test is here because this is where each single step is
        taken** (`PL-CTD7`). At a fast playback rate the interface takes
        several steps on one tick, which is 30 at 300x
        (`app/playback.py`). A test applied once per tick would place the halt
        up to 30 simulated seconds past the value the user marked at 300x,
        and on the marked step at 1x. The same bookmark would then silently
        stop the run at a different concentration depending on the playback
        speed. That is the
        presentation-correctness failure that `CLAUDE.md` treats as
        safety-critical. It would also put two branches that were nominally
        taken "at 0.8 xMAC" at two different states. Because the test runs on
        every step, the halt lands on the crossing step itself. That is finer
        than any instant at which a live control change can take effect
        (`app/playback.py`, `PL-NBWP`).

        **A crossing pauses the run**, and that makes the halt genuinely useful
        rather than a courtesy. No step is taken while paused, and the setters
        accept a change while the run is paused. So "halt at 0.8 xMAC, then
        turn the vaporizer off" takes effect at the instant the user was
        looking at. Without
        the pause, it would take effect at the next tick boundary, up to 30
        simulated seconds later. The pause is an ordinary one, and `start()`
        resumes the run. Resuming does not count the halt's crossing again,
        because the next step's `before` reading is the halting step's own
        reading (`MacTarget.crossed_between`). Nothing is armed or disarmed, so
        there is no per-target state for a user to get wrong.

        The remaining steps of the tick that halted do nothing, because of the
        guard at the top of this method. So the burst of steps stops on the
        crossing step rather than running on to the frame boundary.

        **Whether a step crosses a mark is decided from the two states that
        the run stored for the step's ends** (`PL-MH9J`). Every branch opens
        from a stored state, and every later test of the step reads the same
        two states (`_crossing_of_step`). So a trunk cannot halt on a target
        that a branch opened on the same step shows as still running, and
        every halt is one that the halt record names. A target's height is
        still treated as a narrow band (`HEIGHT_BAND` in `core/rounding.py`),
        for the reason that `MacTarget.crossed_between` gives.

        The step is tested only when something is marked, so an unmarked run
        costs nothing extra. On each step, a marked run reads the two stored
        states and converts each compartment's fraction in both to a multiple
        of MAC.

        **The run halts on the step that brings it to the supported run
        length, not on the rejected step after it** (`PL-5291`). The core
        refuses the step *from* the last supported step count. Suppose only
        that refusal stopped the run. The run would then stand on that count,
        between the arriving step and the refused one, and be shown as running.
        If Pause landed there, the run would be shown as paused with Start
        offered, yet no step is left to take. Halting on arrival, as `_halt_on`
        does on a crossing, keeps `is_running` false whenever
        `supported_limit_reason` is set. That is the contract that
        `SimulationSnapshot.supported_limit_reason` states. The values the run
        stops on come from the same completed step either way. What changes is
        when the stop is reported.
        """

        if not self._is_running:
            return

        self._require_core_settings_recorded()

        # Taking a step means the run no longer stands on the step it last
        # stopped on, whether or not this step then completes.
        self._leave_where_it_stopped()

        self._state.advance()
        # The clock and the run definition's reach are one quantity on one
        # time axis, on a branch as well as on a trunk. So the reach is the
        # clock, and no offset appears here or anywhere else.
        self._run_definition.advance_to(self._state.elapsed_s)

        if not self._bookmarks.is_empty:
            # The step is tested from the two states the run stored for its
            # ends. `_halt_crossing`, the standings and every branch read
            # those same two states. So the run never halts on a crossing
            # that its own halt record cannot name.
            crossing = self._crossing_of_step(*self._step_ending_here())

            if crossing is not None:
                self._halt_on(crossing)

        self._halt_on_arrival_at_supported_limit()

    def _halt_on_arrival_at_supported_limit(self) -> None:
        """Pause the run where the step just taken was the last supported one.

        Nothing is recorded. `supported_limit_reason` reads the limit from the
        state, and the run stands at the limit from this step on. Only
        `_is_running` changes. It is the one fact that the state does not
        carry and that the snapshot's contract needs. A limit reason shown
        beside a live Pause button would be a stopped run presenting itself as
        running.
        """

        if self._reason_the_next_step_would_be_refused() is not None:
            self._is_running = False

    def _halt_on(self, crossing: BookmarkCrossing) -> None:
        """Pause the run on the step that crossed these marks, and record that it stopped there.

        This method keeps no record of which marks halted the run.
        `_halt_crossing` tests the step again against the current marks at
        every call (`PL-XV0D`). The run does keep a record of the heights it
        has reached, because a height has no clock time from which to read
        its standing. A time bookmark's standing is read from the run's clock
        (`PL-Z4MP`).

        Args:
            crossing: What the step just taken passed through.
        """

        self._is_running = False
        self._stands_where_it_stopped = True
        self._reached_crossings |= _reached_heights(crossing)


def _reached_heights(crossing: BookmarkCrossing) -> frozenset[tuple[RecordedQuantity, float]]:
    """The marked heights that `crossing` reached, each given by its `MacTarget.crossing_key`."""

    return frozenset(target.crossing_key for target in crossing.mac_targets)


def _opened_value(
    stretch: UptakeEquationSettings, opened_with: tuple[ControlChange, ...], control: ControlInput
) -> float:
    """Return the value that `control` had when a branch opened, in the control's own unit.

    It is the new value of the last opened entry for `control`. Where no
    opened entry names the control, it is the value of `stretch`, the
    parent's stretch that the branch opens on (`_open_at`).
    """

    for change in reversed(opened_with):
        if change.control is control:
            return change.new_value

    return control_value(stretch, control)


def _axis_spacing_s(start_s: float, stop_s: float, columns: int) -> int:
    """Return the spacing of an axis's grid columns, in simulated seconds, after checking the axis.

    `drawn_window` and `preview_window` both draw on this grid, so a
    prediction is drawn at the run's own resolution. The spacing is rounded
    down onto whole seconds, and is never less than one second, because a run
    stands only on whole seconds (`chart_time_base.grid_spacing_s`). An axis
    of zero width is given the spacing of one step, so neither caller sets a
    minimum of its own (`PL-WZDM`). The chart never asks for such an axis,
    but `drawn_window` and `preview_window` accept one from any caller.

    Raises:
        SimulationConfigurationError: If `columns` is fewer than two, either
            bound is not finite, or `stop_s` precedes `start_s`.
    """

    if columns < 2:
        raise SimulationConfigurationError(
            f"an axis is divided into at least two columns, not {columns}"
        )

    if not isfinite(start_s) or not isfinite(stop_s):
        raise SimulationConfigurationError(
            f"an axis runs between finite instants, not ({start_s}, {stop_s})"
        )

    if stop_s < start_s:
        raise SimulationConfigurationError(
            f"an axis from {start_s} s to {stop_s} s ends before it begins"
        )

    span_s = stop_s - start_s

    if span_s == 0.0:
        # `grid_spacing_s` refuses a spacing of zero, and an axis of zero width
        # is one instant, so no column can fall between its two bounds.
        return SIMULATION_STEP_S

    return grid_spacing_s(span_s / (columns - 1))


#: Where the inspired and the alveolar fraction stand among the series that
#: `_with_extremes` is given, which follow `FRACTION_STATE_NAMES`.
_INSPIRED_SERIES = [index for index, _ in FRACTION_STATE_NAMES].index(
    COMPARTMENT_STATE_INDEX[RecordedQuantity.CIRCUIT]
)
_ALVEOLAR_SERIES = [index for index, _ in FRACTION_STATE_NAMES].index(
    COMPARTMENT_STATE_INDEX[RecordedQuantity.ALVEOLAR]
)
#: Where the inspired and the alveolar fraction stand in a whole state.
_INSPIRED_INDEX = COMPARTMENT_STATE_INDEX[RecordedQuantity.CIRCUIT]
_ALVEOLAR_INDEX = COMPARTMENT_STATE_INDEX[RecordedQuantity.ALVEOLAR]


def _with_extremes(
    first_s: int,
    last_s: int,
    drawn_s: tuple[CaseInstant, ...],
    fractions: Sequence[npt.ArrayLike],
    ventilated: npt.ArrayLike,
) -> tuple[CaseInstant, ...]:
    """Return `drawn_s` with the second of each peak and trough between two of them.

    Where the columns are more than a second apart, a compartment can peak
    between two of them. The second of each such peak or trough is drawn too,
    so no trace is drawn below a peak or above a trough (`PL-BLZJ`,
    `chart_time_base.extreme_seconds`). `drawn_window` and `preview_window`
    both draw through this function, so a prediction and the run that
    follows it are drawn by one rule.

    The F_A/F_I ratio is searched the same way, as a seventh series
    (`PL-DN13`). It can turn at a second where neither of its two fractions
    does. After the dial is raised, the inspired fraction rises faster than
    the alveolar one, so the ratio falls for some seconds and then recovers.
    The ratio is formed at every second by `wash_in.wash_in_quotients`,
    which gives the quotient that `DrawnWindow.wash_in_quotients` forms at a
    column. It has no value at a
    second whose inspired fraction is too small to divide by, or that a step
    at zero alveolar ventilation reached (rule 3 of `app/wash_in.py`), and
    such a second is left out of the search
    (`chart_time_base.extreme_seconds`). So after ventilation is
    restored, the first ventilated second is drawn where its ratio is the
    trace's lowest or highest before the next column. Searched with the
    apnoea's seconds in, the trace started again at that column instead,
    which could be 0.04 to 0.09 higher (`PL-49D5`).

    The second at which the ratio crosses equilibrium between two of the
    chosen seconds is drawn as well, so a wash-in stretch ends on the line
    however far apart the columns are (`PL-CJJ1`,
    `chart_time_base.wash_in_crossing_seconds`).

    Args:
        first_s: The window's first second.
        last_s: The window's last second.
        drawn_s: The seconds already chosen, ascending, with both ends.
        fractions: One series for each compartment, in the order of
            `FRACTION_STATE_NAMES`, each holding that compartment's fraction
            at every second from `first_s` to `last_s`.
        ventilated: Whether a ventilated step reached each second from
            `first_s` to `last_s` (`wash_in.is_ventilated`).

    Returns:
        The seconds to draw, ascending, each once.

    Raises:
        ValueError: A compartment's series or the ventilation does not hold
            one value for each second from `first_s` to `last_s`.
    """

    if len(drawn_s) == last_s - first_s + 1:
        return drawn_s

    traces = [np.asarray(series) for series in fractions]
    seconds = last_s - first_s + 1

    if any(trace.shape != (seconds,) for trace in traces):
        raise ValueError(
            f"each compartment's fractions must be one value for each of the {seconds} "
            f"seconds from {first_s} s to {last_s} s, not {[trace.shape for trace in traces]}"
        )

    ratios = wash_in_quotients(traces[_ALVEOLAR_SERIES], traces[_INSPIRED_SERIES], ventilated)
    extremes_s = extreme_seconds(first_s, np.vstack((*traces, ratios)), drawn_s)
    chosen_s = sorted(extremes_s.union(drawn_s))
    crossings_s = wash_in_crossing_seconds(first_s, ratios, chosen_s)

    return tuple(CaseInstant(second) for second in sorted(crossings_s.union(chosen_s)))


def _with_later_crossings(
    settings: UptakeEquationSettings,
    exact_s: CaseInstant,
    exact_state: StateVector,
    later_s: tuple[CaseInstant, ...],
    later_states: tuple[StateVector, ...],
) -> tuple[tuple[CaseInstant, ...], tuple[StateVector, ...]]:
    """Return a prediction's later columns with the second at which F_A/F_I crosses equilibrium.

    Past its first hour, a preview predicts only the grid seconds
    (`SimulationController.preview_window`). Where the ratio is inside the
    wash-in domain at one of two neighboring columns and outside it at the
    other, the seconds between them are predicted one by one, and the second
    that `chart_time_base.wash_in_crossing_seconds` chooses is added. So a
    predicted wash-in stretch ends or starts on the line at every time base,
    as a drawn one does (`PL-CJJ1`). The pair that joins the exact first hour
    to the first later column is searched too.

    Args:
        settings: The settings the prediction runs under.
        exact_s: The last second of the exact first hour.
        exact_state: The predicted state at `exact_s`.
        later_s: The later columns, ascending, each after `exact_s`.
        later_states: The predicted state at each of `later_s`.

    Returns:
        The later columns and their states, with each crossing second and its
        state added in order.
    """

    # Every state here was predicted by a step under `settings`, so one
    # ventilation reached them all. At zero, no state has a ratio to draw,
    # and so no crossing is searched for (rule 3 of `app/wash_in.py`).
    ventilated = is_ventilated(settings.alveolar_ventilation_l_min)

    def ratio(state: tuple[float, ...]) -> float | None:
        return wash_in_quotient(
            state[_ALVEOLAR_INDEX], state[_INSPIRED_INDEX], ventilated=ventilated
        )

    def outside(state: tuple[float, ...]) -> bool:
        value = ratio(state)

        return value is None or not is_wash_in(value)

    by_second = dict(zip(later_s, later_states, strict=True))
    columns = ((exact_s, exact_state), *by_second.items())

    for (left_s, left_state), (right_s, right_state) in pairwise(columns):
        # The seconds between two columns are predicted only where the ratio
        # is inside the domain at one column and outside it at the other.
        if outside(left_state) == outside(right_state):
            continue

        between_s = tuple(CaseInstant(second) for second in range(left_s + 1, right_s))
        between_states = predicted_states_at(settings, left_state, left_s, between_s)
        states = (left_state, *between_states, right_state)
        ratios = wash_in_quotients(
            [state[_ALVEOLAR_INDEX] for state in states],
            [state[_INSPIRED_INDEX] for state in states],
            [ventilated] * len(states),
        )
        crossings_s = wash_in_crossing_seconds(left_s, ratios, (left_s, right_s))
        by_second.update((CaseInstant(second), states[second - left_s]) for second in crossings_s)

    ordered_s = tuple(sorted(by_second))

    return ordered_s, tuple(by_second[second] for second in ordered_s)


class BranchedCase:
    """One case, held as the run that happened and the branches taken from it.

    `SimulationController.resumed_at` makes a branch, and this class groups the
    runs that result into a *case*. The case records the relationship that
    v0.5.0 exists to assert: two curves on one axis are one patient under two
    managements, not two patients. Without an object that holds the
    relationship, the controllers returned by two `resumed_at` calls are
    indistinguishable from two unrelated sessions. Each knows the instant it
    opened at (`opened_from`), but none knows that the others opened from the
    same run.

    **A case is flat by construction** (`PL-TFX5`, project owner, 2026-08-25).
    It has one trunk with N branches. Branches of a branch are excluded
    deliberately, because they multiply without bound and offer little over
    branching again from the trunk. Every branch is taken from the trunk, so
    this class cannot express a branch of a branch at all, and has nothing to
    refuse. `resumed_at` still refuses to fork a branch, because a caller that
    holds a branch can call `resumed_at` on it directly and bypass this class.
    That refusal says that *this run* cannot be forked, while this class says
    that there is no second generation to fork from. Of the two guards, an
    interface in which the error cannot be expressed is the stronger.

    **Two branches may be taken at the same instant, deliberately.** That is
    the comparison the milestone is named for, one decision point and two
    managements, so nothing here makes a fork point unique.

    **A case computes nothing and advances nothing.** Running, pausing,
    settings and stepping stay on the controllers, one per run. This class
    holds which runs there are and how they are related, so a view can loop
    over them and a user can attribute a curve to one of them. It does not
    depend on Qt, for the same reason that the rest of `app/` outside the view
    does not.
    """

    def __init__(self, trunk: SimulationController) -> None:
        """Hold `trunk` as the run every branch of this case is taken from.

        Raises:
            SimulationConfigurationError: `trunk` is itself a branch. A case
                built on a branch would be a second generation disguised as a
                trunk. Its forks would be sub-forks, which this project
                excluded on purpose rather than leaving unimplemented. The
                refusal rests on that reason alone. It once also rested on
                such a case offering instants measured from another case's
                fork. `PL-ZMRT` retired that reason, because every run's
                instants are now on the case's axis. A later reader would
                remove a guard defended by an argument that has stopped being
                true.
        """

        if trunk.opened_from is not None:
            raise SimulationConfigurationError(
                f"a case is rooted in a trunk, and this run is a branch opened at "
                f"{trunk.opened_from.fork.instant_s} s; branches of branches are excluded "
                "rather than unimplemented, so build the case on the run the branch came from"
            )

        self._trunk = trunk
        self._branches: tuple[SimulationController, ...] = ()

    @property
    def trunk(self) -> SimulationController:
        """The run the case actually took, and the only one a fork is taken from."""

        return self._trunk

    @property
    def branches(self) -> tuple[SimulationController, ...]:
        """The branches taken from the trunk, in the order they were taken.

        They are listed oldest first, in the order of the actions rather than
        of the fork instants. A user may fork late, then go back and fork
        early. A list sorted again by instant would renumber the branch the
        user was looking at. Two branches taken at one instant keep the
        order they were made in.
        """

        return self._branches

    @property
    def runs(self) -> tuple[SimulationController, ...]:
        """Every run of this case: the trunk first, then `branches`.

        A view loops over this tuple. The trunk comes first because it is the
        run that happened, and every branch departs from it. So a user who
        goes through the list in order meets the case before its alternatives.
        """

        return (self._trunk, *self._branches)

    @property
    def fork_points_s(self) -> tuple[CaseInstant, ...]:
        """The case instants at which a fork may be taken, earliest first.

        These are the trunk's keyframes: its opening at induction, and the
        instant of every setting change that `RunDefinition.record_change`
        keeps. A change is listed from the moment it is made, before any step
        runs under it. That is what
        `PL-TFX5` means by "any recorded control-input-timeline event".

        This list is the set of instants that the interface offers to
        `fork_at`. `fork_at` itself accepts any whole second that the trunk has
        reached (`PL-FST0`), so this list does not limit what it accepts. The other
        instants the interface offers go through their own methods. A marked
        instant goes through `fork_at_mark`, from `mark_fork_points`. The place
        where the paused trunk stands goes through `fork_here`, from
        `here_fork_point`.

        Induction is included rather than filtered out. A fork at zero is a
        second management of the whole case, which is a comparison a user
        may legitimately want. It is a strange one to offer under a control
        labeled "branch here", but that is for the interface to judge, not
        for this list to decide in advance.

        A **bookmark** is not one of these instants and does not become one
        (`PL-B8MK`). Making it one would mean recording a keyframe where the
        run halted, and a keyframe is the run's opening or a setting change.
        Marking a run records nothing on it. A fork at a mark is taken through
        `fork_here` or `fork_at_mark` instead. Neither needs a keyframe, so
        neither adds an instant to this list.

        **The tuple is empty while the trunk refuses every fork** (`PL-T2Q2`).
        On a trunk, that means its frame has failed
        (`SimulationController.fork_refusal`). A trunk that failed on its own
        step keeps its keyframes here. The run stored a state for each of
        those seconds before the failure, and a branch from one is drawn
        normally.
        """

        if self._trunk.fork_refusal is not None:
            return ()

        return tuple(segment.opened_at_s for segment in self._trunk.run_segments)

    @property
    def mark_fork_points(self) -> tuple[MarkForkPoint, ...]:
        """The marked instants at which a fork may be taken: each time bookmark the trunk passed.

        This is the list for `fork_at_mark`, as `fork_points_s` is the list for
        `fork_at`. It is ordered earliest first, and each entry carries the
        instant where a branch taken there opens (`PL-W4XQ`). It changes as
        the case does. A mark joins it when the trunk's clock reaches the
        mark, or when the mark is set behind the clock. A mark leaves it only
        when the user removes the mark or the trunk starts over. That is
        the same lifetime as the keyframes beside it. It is not the lifetime
        of `here_fork_point`, which ends when the trunk starts again. A mark
        on the supported run length is never listed, because a fork there has
        no step to take (`SimulationController.mark_fork_points`, `PL-VHQX`).

        Like `fork_points_s`, it is empty while the trunk refuses every fork.
        """

        if self._trunk.fork_refusal is not None:
            return ()

        return self._trunk.mark_fork_points

    @property
    def here_fork_point(self) -> HereForkPoint | None:
        """Where the paused trunk stands, as `fork_here`'s place to branch, or None.

        This is the trunk's `SimulationController.here_fork_point`. It is None
        while the trunk is advancing, has failed, or stands at its opening or
        at the supported run length (`PL-Y2SL`). It ends when the trunk starts
        again, whereas the entries in `fork_points_s` and `mark_fork_points`
        stay until the case changes.
        """

        return self._trunk.here_fork_point

    def fork_at(self, instant_s: CaseInstant) -> SimulationController:
        """Take a branch from the trunk at `instant_s`, and keep it.

        The trunk is left exactly as it was, because `resumed_at` reads it and
        writes nothing. So the case gains a run rather than trading one run
        for another, which makes this a comparison instead of an undo.

        Args:
            instant_s: The case instant to branch at, in seconds. The
                interface passes one of `fork_points_s`. Any second that the
                trunk has reached is accepted (`PL-FST0`).

        Returns:
            The new branch, paused at the trunk's state at that instant,
            carrying the trunk's agent and patient. It is also appended to
            `branches`, so a caller that discards the return value has not
            lost it.

        Raises:
            TypeError: `instant_s` is not a `CaseInstant`.
            SimulationConfigurationError: The trunk's frame has failed. Or
                the trunk has not reached `instant_s`, or `instant_s` is the
                supported run length. Or the branch rebuilt there would not
                hold what the trunk held. `resumed_at` raises these errors
                and names which case applies.
        """

        return self._kept(self._trunk.resumed_at(instant_s))

    def fork_here(self) -> SimulationController:
        """Take a branch from the trunk where it is paused, stopped on a mark or not, and keep it.

        This branches at the decision point where a user paused, in one
        action (`PL-Y2SL`). On a bookmark halt, it is also the second half of
        `ROADMAP.md`'s v0.5.0 Definition of done, "a branch taken at any
        recorded control event **or bookmark**", where `fork_at` is the first
        half. It takes no instant, because the fork is the step the trunk is
        standing on. `SimulationController.resumed_here` explains why that is
        the interface, rather than a wider `fork_at`.

        Returns:
            The new branch, paused at the trunk's state where the trunk
            stands, carrying the trunk's agent and patient. It is also
            appended to `branches`, so a caller that discards the return value
            has not lost it. The trunk is left standing where it was.

        Raises:
            SimulationConfigurationError: The trunk is advancing, has failed,
                or stands at its opening or at the supported run length. Or
                the branch rebuilt there would not hold what the trunk held.
                `resumed_here` raises these errors and names which case
                applies.
        """

        return self._kept(self._trunk.resumed_here())

    def fork_at_mark(self, bookmark: TimeBookmark) -> SimulationController:
        """Take a branch from the trunk at a time bookmark it has passed, and keep it.

        This is the return to a mark that the owner described (`PL-W4XQ`). A
        user paused at 3 h marks 1 h and goes back to try something else
        there. It takes the mark from `mark_fork_points` rather than an
        instant. `SimulationController.resumed_at_mark` explains why. It also
        explains why the branch is the one that the halt would have given.

        Args:
            bookmark: The mark to branch at, from `mark_fork_points`.

        Returns:
            The new branch, paused at the step that reached the mark, carrying
            the trunk's agent and patient. It is also appended to `branches`,
            so a caller that discards the return value has not lost it. The
            trunk is left exactly as it was.

        Raises:
            SimulationConfigurationError: The trunk's frame has failed. Or the
                trunk holds no time bookmark at that instant, or has not passed
                it. Or the branch rebuilt there would not hold what the trunk
                held. `resumed_at_mark` raises these errors and names which
                case applies.
        """

        return self._kept(self._trunk.resumed_at_mark(bookmark))

    def _kept(self, branch: SimulationController) -> SimulationController:
        """Add `branch` to this case and return it."""

        self._branches = (*self._branches, branch)

        return branch
