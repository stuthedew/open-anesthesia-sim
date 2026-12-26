"""One run on the dashboard, with its controller, controls and readouts, in PySide6.

The dashboard has a part that all runs share and a part for each run
(`PL-B9PY`). `RunView` is the part for each run. It holds what two displayed
runs cannot share: a controller, seven readouts, the transport (the run's
playback controls), the agent identity, the notices and the control-change
panel. `SimulationView` holds what the runs do share. `RunView` can be
instantiated twice, and nothing in one instance refers to another run.

**A run's panel is the run's part of the unconditional region, the part of the
page that is always on screen.** The run's setting controls, accounting panel,
compartment schematic and agent cost panel sit in Areas instead. The Views in
`app/views.py` build and write them, from the same `RunPresentation` that this
class writes its own widgets from (`PL-RF2S`). This class builds none of them
and holds none of them. A View asks for a change to a run's setting through
the dashboard, which calls `start_adjustment`, `request_setting`,
`request_preview` or `end_preview` on the run that the View named.

`app/dashboard_frame.py` decides every claim that this class displays, and
does so without a GUI toolkit. `app/run_presentation.py` calls that module's
functions once per tick and gathers the results into one value.
`show_presentation` writes that value into widgets that decide nothing
(`PL-25KS`, decision D2). No number is formatted here and no color is
declared here. Colors come from `app/theme.py`, and they reach a widget
through the functions in `app/stylesheets.py` that compose stylesheets
(decision D10, `PL-Y4YX`).

**Agent color has one writer.** `_apply_agent_color_scheme` is the only
method under `app/` that writes the ISO 5360 identity pair. It writes the pair
on every tick to exactly six controls, whether or not each is on screen. So
the chip that replaces the selector when a run starts already has the right
color on the frame where it appears (`PL-61WW`).
`tools/agent_identity_check.py` reads the source of that method to learn which
controls carry the identity. It enforces one rule on each of them: nothing that
carries agent color is drawn disabled. So the selector's `setDisabled(locked)`
call sits beside a `setHidden(locked)` call with the same argument, and the
selector is hidden whenever it cannot be used.

**A rejected setting shows a notice, and any other exception halts the run.**
Every setting forwarded to the run passes through `_apply_setting`.
`SimulationConfigurationError` means that the core rejected the value and
changed nothing, so the run goes on under a "Setting refused" banner. Any
other exception stops the run. Every slot of this view, and `_apply_setting`
itself, is wrapped in `halt_gate` from `app/halt_gate.py`. So an exception
raised in any of them halts the run through `_halt_run`. It does not escape to
the toolkit and leave the run still showing "Paused" (`PL-HJKN`).
`dashboard_frame.halt_disposition` decides how the stop is reported. A
`SimulationDomainLimitError` is reported as reaching the supported run length,
and anything else as a failure (`PL-V6M0`, `PL-Y5WR`, `PL-YK2V`).

**A halt is shown from the controller's record, before any attempt to draw a
frame.** `show_halt` writes the presentation that `presentation` builds when
it is given no snapshot. That presentation is built from the controller's
record, and reading that record builds no compartment value. The halt comes
before any attempt to draw a frame because the frame is drawn by a render
path that all runs share, and that path may be what raised. A halt reported
only through the frame would then leave every status word showing "Paused"
for a failed controller (`PL-25KS`). The halt comes from the record because
building a fresh snapshot builds compartment values. When building one of
those values was what raised, a halt reported from the snapshot was never
shown at all (`PL-7DJK`).

**Every widget of a run's panel is written by one method, from one value.**
`show_presentation` writes all of this class's widgets from one
`RunPresentation` (`app/run_presentation.py`). The run-state widgets show what
the run holds: the status word, the transport, the agent identity, the
delivered line, the control-change panel and the banner. The value widgets
show compartment values: the readouts and their clock. A drawn frame and a
halt each build a presentation, and `show_presentation` writes the same
widgets for both. On a halt the compartment values are the last frame's, or
are withheld together when the run has started over since that frame. An
earlier version of the halt code wrote to a list of widgets chosen by hand.
Each widget that the list missed went on showing the run as it was at the last
frame (`PL-X7D5`, `PL-RF2S`).

**Timers move the run and nothing else** (decision D7). Each run has one
`QTimer`, which drives `step_tick`. `step_tick` advances the controller by the
number of steps that the playback rate sets, and it never draws. The
dashboard's own render timer does the drawing. Simulation time is a count of
the steps taken. Each tick reads a monotonic clock, but only to measure the
rate the ticks deliver, which the clock line names when the computer falls
behind (`PL-2NYN`). The reading never decides how many steps a tick takes. A
tick takes no step while a question is open in the window, because the
question blocks the Pause button (`hold_while`).
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from time import monotonic
from typing import Final

from PySide6.QtCore import QSignalBlocker, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFontMetrics, QGuiApplication
from PySide6.QtWidgets import (
    QBoxLayout,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from anesthesia_sim.app.agent_cost import WITHHELD_DELIVERED
from anesthesia_sim.app.chart_frame import PreviewRequest
from anesthesia_sim.app.compartment_schematic import WITHHELD_SCHEMATIC
from anesthesia_sim.app.control_record import ControlInput
from anesthesia_sim.app.control_timeline import (
    AdjustmentGrouping,
    ControlAdjustment,
    longest_unbroken_parts,
    wrapping_between_parts,
)
from anesthesia_sim.app.controller import (
    PreviewOfAnotherCase,
    RunRecord,
    RunStatus,
    SettingPreview,
    SimulationController,
    SimulationSnapshot,
)
from anesthesia_sim.app.dashboard_frame import (
    ACCOUNTING_INITIAL_DETAIL_TEXT,
    AGENT_COLOR_NOTE_NAME,
    AGENT_SELECTOR_LABEL,
    BRANCH_AGENT_LOCK_TEXT,
    COMPARING_AGENT_LOCK_TEXT,
    CONTROL_TIMELINE_CAPTION,
    CONTROL_TIMELINE_HEADING,
    INTERPRETATION_DISCLAIMER_TEXT,
    PAUSE_LABEL,
    PLAYBACK_LABEL,
    READOUT_PANELS,
    READOUT_RESERVATIONS,
    RESET_LABEL,
    RUNNING_AGENT_LOCK_TEXT,
    SIMULATION_TICK_INTERVAL_MS,
    START_LABEL,
    HaltDisposition,
    NewCaseQuestion,
    Transport,
    accounting,
    compared_panel_heading,
    control_name,
    halt_disposition,
    new_case_question,
    preview_label,
    readouts,
    refused_preview_notice,
    refused_reset_exit,
    refused_setting_notice,
    run_label,
    setting_refusal_for_a_user,
    status_word,
    substance_heading,
    timeline_panel,
    transport,
)
from anesthesia_sim.app.failures import failure_kind
from anesthesia_sim.app.formatting import ChartCeiling, format_playback_rate, format_subtitle
from anesthesia_sim.app.halt_gate import halt_gate
from anesthesia_sim.app.playback import (
    DEFAULT_PLAYBACK_RATE,
    SUPPORTED_PLAYBACK_RATES,
    OwedSimulatedTime,
    PlaybackRate,
    TickPace,
    playback_rate_for,
)
from anesthesia_sim.app.qt_widgets import (
    AfterMouseRelease,
    DialInput,
    FailureDetails,
    FittedScroll,
    FocusRing,
    LinesHeldLabel,
    NewCaseDialog,
    NoteButton,
    NoticeLabel,
    OneLineWhereRoomLabel,
    ReadoutRow,
    SelectorComboBox,
    label_control,
    name_control,
    style_label,
    styled_label,
)
from anesthesia_sim.app.run_presentation import (
    KeptValues,
    NotBuilt,
    RunPanelState,
    RunPresentation,
    RunValues,
    ValuesStanding,
    drawn_run,
    halted_run,
)
from anesthesia_sim.app.run_surfaces import emphasis_color, emphasised, panel_frame
from anesthesia_sim.app.stylesheets import (
    agent_selector_stylesheet,
    agent_surface_stylesheet,
    agent_text_stylesheet,
    selector_stylesheet,
    transport_button_stylesheet,
)
from anesthesia_sim.app.theme import (
    AGENT_COLOR_SCHEMES,
    AGENT_SELECTOR_WIDTH,
    CONTROL_BORDER_WIDTH,
    CONTROL_ROW_SPACING,
    CONTROL_TIMELINE_ROW_SPACING,
    INK,
    METRIC_QUALIFIER_SIZE,
    MUTED,
    NOTE_LINE_SPACING,
    PANEL_PADDING,
    PANEL_RADIUS,
    PLAYBACK_RATE_SELECTOR_WIDTH,
    READOUT_HEADING_SPACING,
    READOUT_SECTION_SPACING,
    RECORD_ENTRIES_LEAST_HEIGHT,
    RUNNING_AGENT_DISPLAY_PADDING,
)
from anesthesia_sim.app.unconditional_set import UnconditionalValue, compartment_value
from anesthesia_sim.app_metadata import APP_ISSUES_URL
from anesthesia_sim.core.agent_simulation_validation import rejected_check
from anesthesia_sim.core.concentration import Percent
from anesthesia_sim.core.exceptions import (
    AgentSimulationValidationError,
    SimulationConfigurationError,
    SimulationExecutionError,
)
from anesthesia_sim.core.parameters import AGENT_DATA_FILENAMES, load_agent_parameters
from anesthesia_sim.core.supported_ranges import AlveolarVentilation, CardiacOutput, FreshGasFlow
from anesthesia_sim.layout.run_identity import RunId

# Adding a built-in agent without a verified identification color would make
# the selector silently lose a safety cue (ISO 5360 Table 2, footnote b). So
# the module fails at import instead. This check concerns presentation
# metadata only. The agent's scientific parameters stay in their validated
# data files.
if set(AGENT_COLOR_SCHEMES) != set(AGENT_DATA_FILENAMES):
    raise RuntimeError("AGENT_COLOR_SCHEMES must define exactly the built-in volatile agents")

#: The log that a halt writes the full exception to. The banner words a failure
#: for the user, and a developer reads the exception's own message here.
_LOG: Final = logging.getLogger(__name__)


def log_failure(stopped: str, error: BaseException) -> None:
    """Log a failure that stopped `stopped`, with its message and traceback, for a developer.

    The banner words a failure for the user and leaves out the exception's
    own message (`dashboard_frame.shown_failure_reason`). The details under the
    banner show the message, and the traceback is logged here (`PL-TWZY`,
    `PL-XWCH`). A run that reached its supported run length did not fail, so
    nothing is logged for it. `failures.open_failure_log` keeps the log in a
    file.

    Args:
        stopped: What the failure stopped, such as a run's name, as the log
            line names it.
        error: The exception that stopped it.
    """

    disposition, reason = halt_disposition(error)

    if disposition is HaltDisposition.FAILURE:
        _LOG.error("%s stopped on a failure: %s", stopped, reason, exc_info=error)


#: The (agent_id, display_name) pair for every built-in agent, in
#: `AGENT_DATA_FILENAMES` order. The pairs are read once from the data files,
#: so no display name is restated here.
AVAILABLE_AGENTS: Final[tuple[tuple[str, str], ...]] = tuple(
    (agent_id, load_agent_parameters(agent_id).display_name) for agent_id in AGENT_DATA_FILENAMES
)

#: The same names keyed by id. They serve the one lookup that has an agent id
#: and no snapshot to read the name from. That lookup is for the agent that a
#: user has just selected, which the controller does not report until the
#: user confirms it.
AGENT_DISPLAY_NAMES: Final[Mapping[str, str]] = dict(AVAILABLE_AGENTS)

#: The clock panel's index in the readout row. It is found from the table that
#: the row is built from, not written as a literal position.
_CLOCK_PANEL_INDEX: Final = next(
    index for index, panel in enumerate(READOUT_PANELS) if panel.is_clock
)

#: The header badge's inset. It is narrower than the chip's inset, because the
#: chip carries two lines and sits among controls. This bare spacing literal
#: is an interim measure under decision D9.
_HEADER_BADGE_PADDING: Final = 6

#: Every caption that the agent chip can carry under the agent's name. This
#: is `dashboard_frame.transport`'s set of lock reasons. While two runs are
#: compared, the chip is as wide as the widest caption on one line. So both
#: runs' chips have one width, and the controls after them line up.
_LOCK_CAPTIONS: Final = (RUNNING_AGENT_LOCK_TEXT, BRANCH_AGENT_LOCK_TEXT, COMPARING_AGENT_LOCK_TEXT)

#: The gap between the agent's name and the lock caption, when the chip puts
#: them on one line while two runs are compared. This bare spacing literal is
#: an interim measure under decision D9.
_CHIP_CAPTION_GAP: Final = 8

#: The inset above and below the badge's text, and the chip's text while two
#: runs are compared. With this inset, neither the chip nor the badge is
#: taller than the selector beside the chip, so each compared run's line is
#: one control high and the heading line one text line high. This bare
#: spacing literal is an interim measure under decision D9.
_FOLDED_VERTICAL_PADDING: Final = 2

#: The object names through which the agent-colored surfaces are styled.
#: They make a surface's stylesheet apply to that frame and not to the labels
#: inside it.
_HEADER_BADGE_NAME: Final = "agentHeaderBadge"
_RUNNING_AGENT_DISPLAY_NAME: Final = "runningAgentDisplay"


@dataclass(frozen=True, slots=True)
class _RefusedPreview:
    """A preview that the run refused, for the banner to state while the thumb is held.

    Attributes:
        notice: The banner's words (`dashboard_frame.refused_preview_notice`).
    """

    notice: str


class RunView(QWidget):
    """One run's widgets, controller, handlers, refresh and halt.

    A new `RunView` draws nothing. The dashboard presents every run once its
    charts exist. So the first frame is drawn from one window and one
    snapshot per run, not from whatever state each run was built from. The
    build methods return widgets for `SimulationView` to place, because the
    dashboard decides where one run's parts sit relative to another run's.

    Every part built here belongs to the unconditional region, which is
    always on screen, and there is one of each per run. The build methods
    return the same widgets on every call, laid out once when the run was
    built. Adding a widget to a Qt layout removes it from wherever it sat
    before. So a build method that made a new container on each call would
    take the run's live widgets off the screen, and then delete them when
    the container was dropped (`PL-N67T`, `PL-KZR1`).

    `dashboard_frame` decides what is rejected on each tick. Which setting
    values the core rejects, and how a raise is reported, are read from the
    exception and never guessed (`PL-V6M0`, `PL-Y5WR`, `PL-YK2V`; see the
    module docstring).

    Attributes:
        controller: The run.
        run_id: The run's identity, which the run's name displays
            (`PL-7Z84`). It lasts as long as this view. It survives the run's
            own Reset and a change of agent, which each begin a new run
            definition in the same place. It ends when the dashboard drops
            the run.
        presentation_requested: Emitted with the coalesce flag when an action
            on this run means the dashboard must draw a frame. `True`, as for
            a released thumb's value, leaves the frame to the next render
            tick. `False` asks for a frame now. `SimulationView.present`
            handles the signal (`PL-R2YM`).
        input_presentation_requested: Emitted when a dial input set a
            value, or moved a held thumb's preview, and so needs a frame. The
            dashboard draws one at once unless it drew one for an input less
            than `INPUT_FRAME_INTERVAL_MS` ago (`SimulationView.present_input`,
            `PL-2WVC`, `PL-NKFD`).
        failure_details_toggled: Emitted when the user shows or hides the
            failure details under this run's banner, which change the height
            the Areas have (`failure_details_shown`).
        case_restarted: Emitted when this run has started over from
            induction, after a Reset or an accepted change of agent. On a
            trunk run, that starts a new case, so no branch taken from the old
            run can be compared with anything any more. The dashboard acts on
            the signal, because this view does not know which other runs are
            on screen.
    """

    presentation_requested = Signal(bool)
    input_presentation_requested = Signal()
    failure_details_toggled = Signal(bool)
    case_restarted = Signal()

    def __init__(
        self,
        controller: SimulationController,
        parent: QWidget | None = None,
        *,
        run_id: RunId,
        branch_control: Callable[[], bool],
        name: Callable[[RunId], str | None],
        charts_withheld: Callable[[], bool],
        chart_ceiling: Callable[[], ChartCeiling],
    ) -> None:
        """Build one run's controls and readouts from its first snapshot.

        Args:
            controller: The run this view drives and displays.
            parent: The Qt parent.
            run_id: The run's identity, minted by the dashboard that places it.
            branch_control: Returns whether the dashboard that places this
                run has a branch control on screen now. A dashboard with no
                case never has one, and a dashboard with a case has one only
                while an Area shows it. The banner names a branch only then
                (`presentation`).
            name: Returns what the run with the given identity is called
                now, or None while it is the only run displayed. The dashboard decides it, because
                how many runs are displayed is the dashboard's fact. It is
                read each time a presentation is built, so the name travels
                in the presentation with the run's values (`PL-RF2S`). A run
                is named exactly when another run is displayed, so the name
                also says whether runs are being compared.
            charts_withheld: Returns whether the dashboard's charts withhold
                their frame on a tick that draws none. A halt's banner then
                says so, rather than saying that the charts show the last
                frame (`run_presentation.RunPanelState.charts_withheld`).
            chart_ceiling: Returns the top that the user chose for every
                concentration chart and schematic, which the dashboard holds
                in the user's preferences. It is read each time a
                presentation is built from a snapshot, so this run's
                schematic is filled against the top the charts draw at
                (`PL-7LZ7`).

        Raises:
            TypeError: If `run_id` is not a `RunId`.
        """

        if not isinstance(run_id, RunId):
            raise TypeError(f"a run's identity is a RunId, not {type(run_id).__name__}")

        super().__init__(parent)
        self.controller = controller
        self.run_id = run_id
        self._branch_control = branch_control
        self._charts_withheld = charts_withheld
        self._chart_ceiling = chart_ceiling
        snapshot = controller.snapshot()

        # The reason the last setting change did not take effect, or None if
        # it did. It is held here rather than in the controller, because a
        # refused setting changes nothing about the simulation. So there is no
        # core state for it to belong to.
        self._rejected_setting_notice: str | None = None
        # A typed value refused at the press of a click, which the banner shows
        # once the click's release has been handled (`refuse_typed_setting`).
        self._typed_refusal: str | None = None
        self._after_release = AfterMouseRelease(self, self._show_typed_refusal)
        # The way out that the banner names when the core refused Reset
        # itself, or None while Reset is the way out. It is held beside the
        # refused setting for the same reason. The refusal changed nothing in
        # the simulation, so there is no core state for it to belong to
        # (`PL-M4M0`).
        self._refused_reset_notice: str | None = None
        # The refused Reset's own message, for the failure's details
        # (`dashboard_frame.failure_details`). It is set and cleared with the
        # notice above.
        self._refused_reset_reason: str | None = None
        # Each setting that a user is choosing on this run and has not
        # applied, by its control: where a held thumb stands, or a step typed
        # in a box (`PL-5B1N`). A value is a refusal while that preview is
        # refused because the run it was rebuilt as differs from this run
        # (`request_preview`, `PL-412F`). The newest is last, and it is the
        # one shown (`_shown_preview`). They are held here rather than in the
        # controller for the same reason: nothing about the simulation changes
        # until the setting is applied.
        self._previews: dict[ControlInput, PreviewRequest | _RefusedPreview] = {}
        # The run's name when the previews were asked for. A preview's label
        # names the run, so the previews end once the run's name changes
        # (`_end_previews_under_another_name`, `PL-1WFW`).
        self._preview_name: str | None = None
        self._playback_rate: PlaybackRate = DEFAULT_PLAYBACK_RATE
        self._owed_time = OwedSimulatedTime()
        self._pace = TickPace(SIMULATION_TICK_INTERVAL_MS)
        self._adjustment_grouping = AdjustmentGrouping()
        # The agent that a user has asked for and not yet confirmed, and the
        # dialog that asks them. Together they are the state "a destructive
        # confirmation is open". `_resolve_new_case` clears the agent before
        # acting, and that makes answering the dialog idempotent.
        self._pending_agent_id: str | None = None
        self._new_case_dialog: NewCaseDialog | None = None
        # What this run's Reset must ask before it discards work in another
        # run, and the dialog that asks it while the dialog is open. The
        # dashboard sets the question on the trunk (`ask_before_reset`).
        # `_resolve_reset` clears the dialog before acting, so the answer is
        # acted on once.
        self._reset_question: Callable[[], NewCaseQuestion | None] | None = None
        self._reset_dialog: NewCaseDialog | None = None
        # Whether this run must take no step. Until the dashboard says
        # otherwise (`hold_while`), the run holds while one of its own
        # questions is open.
        self._held: Callable[[], bool] = lambda: self.asks_a_question
        # Whether a frame has drawn this run yet. A coalesced slider change
        # rewrites this run's own labels at once, but only after the first
        # frame has written everything.
        self._presented = False
        # The run's record as this view last wrote it, through `show_presentation`. It is
        # `None` until the first write. The dashboard draws a frame whenever
        # the controller's record differs from it (`owes_a_frame`).
        self._written_record: RunRecord | None = None
        # What this run is called now, read from the dashboard each time a
        # presentation is built.
        self._name = name
        # Whether the agent chip is folded onto one line, which it is while
        # runs are compared. `show_presentation` folds or unfolds it when a
        # presentation's name says the run set changed
        # (`_fold_heading_into_transport`). Folding moves no value between
        # rows (`PL-M4WT`).
        self._folded = False
        # The run whose readout heading also states this run's substance and
        # 1 MAC. It is set while this run's readouts are drawn in that run's
        # panels (`show_readings_of`). Both runs use one agent, so the one
        # heading is true of both (`PL-QLZ5`).
        self._heading_shown_by: RunView | None = None

        # What this run is called, matching what the chart's legend calls it.
        # The name has its own label rather than a word inside the agent
        # badge. The badge carries the ISO 5360 identity pair, and
        # `_apply_agent_color_scheme` is the only writer of that pair
        # (`.claude/rules/ui-color.md`). A run's name is not agent identity
        # and must not take an agent's color. The label is hidden while one
        # run is displayed. Then nothing is ambiguous, and a name would be
        # permanent text repeating what the single panel already says.
        # `show_presentation` writes it from the presentation's name, in the
        # same call as the run's values (`PL-RF2S`).
        self._run_name_text = styled_label("", color=INK, bold=True)
        self._run_name_text.setHidden(True)
        self._status_text = styled_label("", color=MUTED, bold=True)
        emphasised(
            self._status_text, status_word(snapshot, stopped_on_mark=snapshot.stopped_on_mark)
        )
        self._notice_text = NoticeLabel(self)
        self._failure_details = FailureDetails(self)
        self._failure_details.toggle.toggled.connect(self._failure_details_toggled)
        # The banner and the details under it are placed as one, so the
        # details always sit beneath the banner they belong to (`PL-XWCH`).
        self._halt_banner = QWidget(self)
        halt_banner = QVBoxLayout(self._halt_banner)
        halt_banner.setContentsMargins(0, 0, 0, 0)
        halt_banner.addWidget(self._notice_text)
        halt_banner.addWidget(self._failure_details)
        # A banner with nothing to say takes no room (`PL-T91K`), so the pair
        # is hidden while both of its parts are.
        self._halt_banner.setHidden(True)

        # The badge's text wraps between words rather than holding the
        # heading line at its full length. A development build's version
        # string, or the longer text of a build without package metadata,
        # would otherwise set how narrow the run rows can get. The record
        # column would then lose that width at a narrow window (`PL-92XM`).
        # The label asks for its one-line width, so the text keeps one line
        # wherever the row has room for it. It is set in regular weight and
        # says "model" rather than "patient model", so that it fits on the
        # heading line beside the substance, the disclaimer and the 1 MAC line
        # in a 1366 px window. In bold it needed 48 px more than the line has
        # in DejaVu Sans, the font the checks run in (`PL-M4WT`).
        self._subtitle_text = OneLineWhereRoomLabel(format_subtitle(snapshot.agent_display_name))
        style_label(self._subtitle_text, color=INK, bold=False, wrap=True)
        self._agent_header_badge = QFrame()
        self._agent_header_badge.setObjectName(_HEADER_BADGE_NAME)
        badge = QHBoxLayout(self._agent_header_badge)
        # The badge sits on the readout heading line, so it keeps the slim
        # inset above and below that keeps that line one text line high.
        badge.setContentsMargins(
            _HEADER_BADGE_PADDING,
            _FOLDED_VERTICAL_PADDING,
            _HEADER_BADGE_PADDING,
            _FOLDED_VERTICAL_PADDING,
        )
        badge.addWidget(self._subtitle_text)

        # Every widget whose visibility is written here is built with this
        # view as its parent. A widget shown without a parent is a top-level
        # window of its own, even for the instant before a layout adopts it.
        self._agent_dropdown = SelectorComboBox(self)
        self._agent_dropdown.setFixedWidth(AGENT_SELECTOR_WIDTH)

        for index, (agent_id, display_name) in enumerate(AVAILABLE_AGENTS):
            scheme = AGENT_COLOR_SCHEMES[agent_id]
            self._agent_dropdown.addItem(display_name, userData=agent_id)
            self._agent_dropdown.setItemData(
                index, QColor(scheme.fill), Qt.ItemDataRole.BackgroundRole
            )
            self._agent_dropdown.setItemData(
                index, QColor(scheme.foreground), Qt.ItemDataRole.ForegroundRole
            )

        self._agent_dropdown.setCurrentIndex(self._agent_dropdown.findData(snapshot.agent_id))
        self._agent_dropdown.currentIndexChanged.connect(self._handle_agent_change)

        # The running agent's identity. A control that is never disabled
        # carries it, so the theme never recolours it. The control takes the
        # selector's place, at the selector's width, so the transport controls
        # beside it do not move when a run starts (`PL-61WW`).
        self._running_agent_text = styled_label(snapshot.agent_display_name, color=INK, bold=True)
        # Blank until something locks the selector. `_write_transport` is the
        # only writer of this line. It writes the reason in the same call that
        # reveals the chip. So the caption a user sees is always the lock
        # actually in force, not whichever lock came first.
        self._running_agent_lock_text = styled_label("", color=INK, size_px=METRIC_QUALIFIER_SIZE)
        self._running_agent_display = QFrame(self)
        self._running_agent_display.setObjectName(_RUNNING_AGENT_DISPLAY_NAME)
        self._running_agent_display.setFixedWidth(AGENT_SELECTOR_WIDTH)
        chip = QVBoxLayout(self._running_agent_display)
        self._chip_layout: QBoxLayout = chip
        chip.setContentsMargins(
            RUNNING_AGENT_DISPLAY_PADDING,
            RUNNING_AGENT_DISPLAY_PADDING,
            RUNNING_AGENT_DISPLAY_PADDING,
            RUNNING_AGENT_DISPLAY_PADDING,
        )
        chip.setSpacing(0)
        chip.addWidget(self._running_agent_text)
        chip.addWidget(self._running_agent_lock_text)
        # The round "i" button after the selector, or after the chip in the
        # selector's place, shows a line that names the agent's ISO 5360
        # color and its source (`PL-029`). One button serves both, because
        # the chip takes the selector's place. It carries no agent color, so
        # `_apply_agent_color_scheme` does not write it.
        self._agent_color_note = NoteButton(self)

        self._start_button = QPushButton(START_LABEL)
        self._pause_button = QPushButton(PAUSE_LABEL)
        self._reset_button = QPushButton(RESET_LABEL)

        # The transport's colors are the interface's own, not the host
        # appearance's (`PL-DHBX`). `transport_button_stylesheet` explains why,
        # and why each button also carries a focus ring (`PL-CXYV`).
        for button in (self._start_button, self._pause_button, self._reset_button):
            button.setStyleSheet(transport_button_stylesheet())
            FocusRing(button, radius=PANEL_RADIUS, inset=CONTROL_BORDER_WIDTH)

        self._write_transport(self._transport_lock(snapshot))
        self._start_button.clicked.connect(self._handle_start)
        self._pause_button.clicked.connect(self._handle_pause)
        self._reset_button.clicked.connect(self._handle_reset)

        # How fast the run is played. This view control decides how many
        # steps a tick takes, and never how large a step is. It is never
        # disabled, and Reset leaves it alone, as it does every other setting.
        self._playback_rate_dropdown = SelectorComboBox()
        self._playback_caption = styled_label(PLAYBACK_LABEL, color=MUTED)
        self._agent_caption = styled_label(AGENT_SELECTOR_LABEL, color=MUTED)
        self._playback_rate_dropdown.setFixedWidth(PLAYBACK_RATE_SELECTOR_WIDTH)
        self._playback_rate_dropdown.setStyleSheet(selector_stylesheet())

        for rate in SUPPORTED_PLAYBACK_RATES:
            self._playback_rate_dropdown.addItem(
                format_playback_rate(rate.multiplier), userData=rate.multiplier
            )

        self._playback_rate_dropdown.setCurrentIndex(
            self._playback_rate_dropdown.findData(self._playback_rate.multiplier)
        )
        self._playback_rate_dropdown.currentIndexChanged.connect(self._handle_playback_rate_change)

        self._compartment_substance_text = styled_label(
            substance_heading(snapshot), color=INK, bold=True
        )
        self._interpretation_text = styled_label(
            INTERPRETATION_DISCLAIMER_TEXT, color=MUTED, size_px=METRIC_QUALIFIER_SIZE, italic=True
        )
        # One label shows the delivered dial's setting in both units, on the
        # transport row with the run's controls. The other shows, on the heading
        # line above the row, the 1 MAC value that divides every ×MAC number in
        # the row. Both values are in the
        # per-substance tier of `docs/INTERFACE.md` § "The unconditional
        # values". The dial and the chart's caption
        # cannot carry them, because each is now a View that a user can close
        # (`PL-NWTM`). `show_presentation` writes both from one record on every
        # path, so the two cannot disagree.
        self._delivered_text = styled_label("", color=INK)
        self._one_mac_text = styled_label("", color=MUTED)
        self._readout_row = ReadoutRow(
            readouts(snapshot, self._playback_rate), reservations=READOUT_RESERVATIONS
        )
        # How many times the run has started over, by a Reset or an agent
        # change, and the compartment values of the last frame that drew, with
        # the count at that frame. Only a frame computes those values. When the
        # two counts differ, the kept values describe the run that was
        # discarded, and a halt withholds them (`run_presentation.halted_run`,
        # `PL-6RJ0`, adversarial review of `PL-J5GC`). Before any frame, the
        # kept readouts are the ones the readout row is built with. The
        # schematic and the delivered agent start withheld, because nothing
        # has been drawn yet (`PL-RNYV`, `PL-B396`).
        self._case = 0
        self._kept = KeptValues(
            self._case,
            RunValues(
                readouts=readouts(snapshot, self._playback_rate),
                schematic=WITHHELD_SCHEMATIC,
                delivered=WITHHELD_DELIVERED,
                accounting=replace(accounting(snapshot), detail=ACCOUNTING_INITIAL_DETAIL_TEXT),
            ),
        )

        # The control-change panel's heading. It is an instance label rather
        # than a widget built inside `_lay_out_control_record`, because it has
        # to gain and lose this run's name as the dashboard's set of runs
        # changes. `show_presentation` writes the name from the presentation
        # (`PL-C3GS`, `PL-RF2S`).
        self._control_timeline_heading_text = styled_label(
            CONTROL_TIMELINE_HEADING, color=INK, bold=True
        )

        # The text wraps, because the record column is narrower than its
        # longest lines. It wraps only between the parts of a line
        # (`wrapping_between_parts`).
        self._control_timeline_text = styled_label(
            wrapping_between_parts(timeline_panel(()).entries),
            color=MUTED,
            size_px=METRIC_QUALIFIER_SIZE,
            wrap=True,
        )
        # The record column narrows with the window, and a part of a line
        # cannot break. So the label claims the width of the widest part any
        # line can have, and the region holds the column at least that wide
        # (`PL-6XPZ`, `PL-92XM`).
        self._control_timeline_text.setMinimumWidth(
            _widest_rendering_px(self._control_timeline_text, longest_unbroken_parts())
        )
        # The count of changes sits under the heading, outside the list that
        # scrolls. So a user whose list shows only its newest entries still
        # sees how many there are, and how many earlier ones are not listed
        # (`PL-HF1B`).
        self._control_timeline_summary_text = LinesHeldLabel("")
        style_label(
            self._control_timeline_summary_text,
            color=MUTED,
            size_px=METRIC_QUALIFIER_SIZE,
            wrap=True,
        )
        self._control_timeline_summary_text.setHidden(True)

        # These sections are laid out once, here, so that the build methods
        # return the containers these widgets are already in (`PL-N67T`,
        # `PL-KZR1`).
        self._transport_row = self._lay_out_transport_row()
        self._readout_section = self._lay_out_readout_section()
        self._control_record_panel = self._lay_out_control_record()

        self._apply_agent_color_scheme(snapshot.agent_id)

        self._step_timer = QTimer(self)
        self._step_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._step_timer.setInterval(SIMULATION_TICK_INTERVAL_MS)
        self._step_timer.timeout.connect(self.step_tick)

    # ------------------------------------------------------------ reading

    def snapshot(self) -> SimulationSnapshot:
        """Return this run's state at this instant.

        The dashboard reads it once per frame and hands it back to `presentation`.
        So the readouts and the traces of a frame show one instant of one run.
        """

        return self.controller.snapshot()

    @property
    def is_running(self) -> bool:
        """Whether this run is advancing."""

        return self.controller.is_running

    @halt_gate
    def _failure_details_toggled(self, shown: bool) -> None:
        """Tell the dashboard that the user showed or hid this run's failure details."""

        self.failure_details_toggled.emit(shown)

    def failure_details_shown(self) -> bool:
        """Whether the failure details under this run's banner are open (`FailureDetails.shown`)."""

        return self._failure_details.shown()

    @property
    def asks_a_question(self) -> bool:
        """Whether this run's Reset question or new-case question is open."""

        return self._reset_dialog is not None or self._new_case_dialog is not None

    def hold_while(self, held: Callable[[], bool]) -> None:
        """Take no step on any tick at which `held` returns True.

        A question that this run or the dashboard opens is window-modal, so
        while it is open the user cannot press Pause on any run. The run
        therefore holds, and it carries on as it was once the question closes:
        a running run runs again, a paused run stays paused, and the playback
        rate is unchanged. The hold changes nothing in the controller. It only
        skips ticks, so the run's trajectory is the same as if the user had
        answered at once (`PL-TPBH`, decided by the project owner on
        2026-10-31). Before this, a user who read the question for ten
        seconds at 300× came back to a case 50 simulated minutes on.

        Args:
            held: Returns True while a question is open anywhere in the
                window. The dashboard passes one predicate to every run, so
                a question about one run holds all of them.
        """

        self._held = held

    @property
    def owes_a_frame(self) -> bool:
        """Whether the run holds a record that this view has not yet written.

        This is true for a run that nothing has written yet. It is also true
        for a run that changed while nothing asked for a frame: one that
        halted on a mark, or reached the supported run length inside
        `step_tick` (`PL-T995`). Either change alters `is_running` and nothing that asks
        for a frame. The dashboard's render tick draws while any run owes a
        frame. So the screen follows the run, and no path that changes the run
        has to ask for a frame (`PL-X7D5`). Reading this property builds no
        compartment value (`SimulationController.record`).
        """

        return self.controller.record() != self._written_record

    @property
    def preview(self) -> PreviewRequest | None:
        """The setting a user is choosing on this run, for the chart to preview, or `None`.

        Where the user holds one control's thumb and has typed a value for
        another, this is the one they moved or typed last.
        """

        self._end_previews_under_another_name()
        shown = self._shown_preview

        return shown if isinstance(shown, PreviewRequest) else None

    @property
    def _shown_preview(self) -> PreviewRequest | _RefusedPreview | None:
        """The newest preview or refusal of one, which is the one that is shown, or `None`."""

        return next(reversed(self._previews.values()), None)

    def _end_previews_under_another_name(self) -> None:
        """End each preview asked for before the run's name changed (`PL-1WFW`).

        A preview's label names the run by the name it had then. Ending one
        draws nothing. The frame that the change to the run set requires draws
        the run without it.
        """

        name = self._name(self.run_id)

        if name != self._preview_name:
            self._preview_name = name
            self._previews = {
                control: refusal
                for control, refusal in self._previews.items()
                if isinstance(refusal, _RefusedPreview)
            }

    def adjustments(self, record: RunRecord) -> tuple[ControlAdjustment, ...]:
        """The run's control changes grouped into acts, regrouped only when the record changed.

        Args:
            record: The snapshot read for this frame, or the controller's
                record where no frame draws.

        Returns:
            What `control_timeline.group_adjustments` returns for its
            timeline, from this run's own `AdjustmentGrouping` (`PL-1PSX`).
        """

        return self._adjustment_grouping.of(record.control_timeline)

    @property
    def _elapsed_time_text(self) -> QLabel:
        """The clock panel's value line."""

        return self._readout_row.panels[_CLOCK_PANEL_INDEX].value_label

    @property
    def _playback_rate_text(self) -> QLabel:
        """The clock panel's second line, which carries the playback rate."""

        return self._readout_row.panels[_CLOCK_PANEL_INDEX].secondary_label

    # ---------------------------------------------------------- refreshing

    def presentation(self, drawn: SimulationSnapshot | None = None) -> RunPresentation:
        """Build everything this run's panel shows now, for `show_presentation` to write.

        With a snapshot, the values are computed from it, and the banner is
        the one `dashboard_frame.notice` gives for a frame that drew. With
        none, the presentation is built from `SimulationController.record()`
        alone, which builds no compartment value. A snapshot builds every
        compartment's fraction, and one of the halts shown this way is the
        refusal of one of those fractions (`PL-7DJK`). The values are then
        the last frame's, or withheld if the run has started over since
        that frame (`run_presentation.halted_run`).

        Args:
            drawn: The snapshot that this tick's frames were drawn from, read
                once by the caller. None when no frame is drawn: on a halt,
                and when the dashboard hands the Views the runs at once
                after a dial is dragged. After a drag, this run has not
                stopped, and the Views write only its name, agent, dials and
                values.

        Returns:
            The presentation. Building it writes nothing.

        Raises:
            TypeError: As `run_presentation.drawn_run` raises it.
            ValueError: As `run_presentation.drawn_run` raises it. Neither
                is raised when `drawn` is None.
        """

        name = self._name(self.run_id)
        comparing = name is not None

        if drawn is not None:
            self._recheck_shown_preview()

        shown_preview = self._shown_preview
        state = RunPanelState(
            run_id=self.run_id,
            name=name,
            case=self._case,
            playback_rate=self._playback_rate,
            is_branch=self._is_branch,
            comparing=comparing,
            # A branch can be offered in the stopped run's banner only while
            # an Area shows the branch control, so that the banner never sends
            # a user to a control that the screen does not show. None can
            # be taken while two runs are compared, because `fork_offer` locks
            # the branch control then, and none from a run whose
            # `fork_refusal` gives a reason: a branch, or a trunk whose
            # dashboard failed.
            branch_offered=self._branch_control()
            and not comparing
            and self.controller.fork_refusal is None,
            rejected_setting_notice=self._rejected_setting_notice,
            refused_preview_notice=(
                shown_preview.notice if isinstance(shown_preview, _RefusedPreview) else None
            ),
            refused_reset_notice=self._refused_reset_notice,
            refused_reset_reason=self._refused_reset_reason,
            pending_agent_name=(
                None
                if self._new_case_dialog is None or self._pending_agent_id is None
                else AGENT_DISPLAY_NAMES[self._pending_agent_id]
            ),
            reset_question=(
                None
                if self._reset_dialog is None or self._reset_question is None
                else self._reset_question()
            ),
            charts_withheld=self._charts_withheld(),
            chart_ceiling=self._chart_ceiling(),
            # Only a run that is playing delivers a rate. A paused, held or
            # stopped run draws its frame before the next tick restarts the
            # measurement, so the fraction is withheld here.
            delivered_fraction=(
                self._pace.disclosed_fraction
                if self.controller.is_running and not self._held()
                else None
            ),
        )

        if drawn is None:
            record = self.controller.record()

            return halted_run(record, self.adjustments(record), state, self._kept)

        return drawn_run(drawn, self.adjustments(drawn), state)

    @property
    def case(self) -> int:
        """How many times the run has started over, by a Reset or an agent change.

        The dashboard compares it with the cases its kept frames were drawn
        from (`run_presentation.kept_frames_match`).
        """

        return self._case

    def show_presentation(self, presentation: RunPresentation) -> None:
        """Write every widget of this run from one presentation, as their only writer.

        A drawn frame and a halt both come here, each with a
        `RunPresentation`, and this method writes the same widgets for both
        (`PL-X7D5`, `PL-RF2S`). A halt can follow a change that no frame has
        shown: a dial dragged into the halt (`PL-85LJ`), an agent changed
        just before it (`PL-1YDD`), or a drag that took a change off the
        record (`PL-DTJQ`). So a halt is written as fully as a frame is. A
        widget added here is written on both paths.

        The writes keep one order. The run-state widgets come first: the
        agent color, which is written before anything that shows it, then
        the status word, the transport, the 1 MAC line, the delivered line
        and the banner. The readouts follow. So a halt is shown before any
        write that can fail. A frame whose readouts cannot be written halts
        the run, and that halt is then on screen even if the same write
        fails again (`PL-25KS`, `PL-7DJK`, `PL-85LJ`).

        Of the four compartment values, this panel writes only the readouts.
        The Views write the schematic, the delivered agent and the
        accounting panel from the same presentation (`app/views.py`). All
        four values of a drawn frame are kept for a later halt once the
        readouts have been written. So a halt rewrites the last frame that
        the panel showed.

        A 1 MAC line that could not be built (`NotBuilt`) is cleared, so
        that it cannot state another agent's MAC above this run's values
        (`PL-6RJ0`). Where the dials could not be built, the delivered line
        withholds its values (`PL-SV2Q`), and the setting controls View
        shows no dial for this run.

        Before writing anything, the method stores the presentation's record
        as the one this view last wrote. The render tick draws whenever a
        run's record differs from the stored one (`owes_a_frame`). So when a
        frame fails for a cause that is still there, the render tick does
        not retry it on every tick.

        Each chart writes the lines that depend on its window, such as which
        traces are above the axis, from its own frame (`PL-L59K`).

        Args:
            presentation: What `presentation` built for this run.

        Raises:
            ValueError: If the presentation was built for another run. Then
                nothing is written. Also if the presentation's dials could
                not be built (`NotBuilt`), for a control with no step of
                its resolution inside the range the run accepts (`PL-7CRY`).
                Every widget has been written by then.
            Exception: Whatever else building the 1 MAC line or the dials
                raised, such as a `TypeError` for a record whose MAC was not
                built as `MacPercent`. Every widget has been written by
                then.
        """

        if presentation.run_id != self.run_id:
            raise ValueError(
                f"a presentation built for {run_label(presentation.run_id)} was given to the "
                f"panel of {run_label(self.run_id)}: build it with that panel's `presentation`"
            )

        self._written_record = presentation.record
        drawn = presentation.standing is ValuesStanding.DRAWN

        if drawn:
            self._presented = True

        statement = presentation.statement
        self._apply_agent_color_scheme(statement.agent_id)
        self._write_agent_color_note(statement.agent_color_note, presentation.name)
        self._show_name(presentation.name)
        self._write_transport(statement.transport)

        with QSignalBlocker(self._agent_dropdown):
            self._agent_dropdown.setCurrentIndex(self._agent_dropdown.findData(statement.agent_id))

        self._running_agent_text.setText(statement.agent_name)
        emphasised(self._status_text, statement.status)
        self._subtitle_text.setText(statement.subtitle)
        self._compartment_substance_text.setText(statement.substance_heading)
        self._control_timeline_text.setText(wrapping_between_parts(statement.timeline.entries))
        self._control_timeline_summary_text.setText(statement.timeline.summary)
        self._control_timeline_summary_text.setHidden(not statement.timeline.summary)
        # The 1 MAC line states the divisor of the delivered line and of the
        # cards' ×MAC numbers. Both lines are written before the cards. So a refusal
        # raised for the cards cannot leave another agent's 1 MAC on screen, or
        # another run's delivered setting (`PL-6RJ0`, `PL-SV2Q`).
        one_mac = presentation.one_mac
        self._one_mac_text.setText("" if isinstance(one_mac, NotBuilt) else one_mac)
        self._delivered_text.setText(presentation.delivered_line)
        banner = presentation.notice

        if banner is None:
            self._notice_text.set_notice(None)
        else:
            self._notice_text.set_notice(
                banner.text, emphasis_color(banner.emphasis), topic=banner.topic
            )

        self._failure_details.set_details(
            presentation.failure_details, APP_ISSUES_URL, run_name=presentation.name
        )
        self._halt_banner.setHidden(banner is None and presentation.failure_details is None)

        values = presentation.values
        self._readout_row.set_readouts(values.readouts)

        if drawn:
            self._kept = KeptValues(presentation.case, values)

        if presentation.new_case is not None and self._new_case_dialog is not None:
            self._new_case_dialog.show_question(presentation.new_case)

        if presentation.reset_question is not None and self._reset_dialog is not None:
            self._reset_dialog.show_question(presentation.reset_question)

        for part in (one_mac, presentation.dials):
            if isinstance(part, NotBuilt):
                raise part.error

    def _show_name(self, name: str | None) -> None:
        """Write this run's name on its own panel, from the presentation that holds its values.

        The run is named in its transport row, on its readouts and in its
        control-change heading, and its agent chip folds onto one line while
        runs are compared. The name is written by the
        same call as the run's values, from the same presentation, so this
        panel cannot name the run beside another run's values (`PL-RF2S`).
        The dashboard draws a frame, or halts, after every change to its run
        set. So the name changes on the frame on which a branch appears or
        is dropped (`PL-C3GS`, `PL-TSZM`).

        Args:
            name: What the run is called, or None while it is the only run
                displayed.
        """

        folded = name is not None

        if folded != self._folded:
            self._fold_heading_into_transport(folded)
            self._folded = folded

        self._run_name_text.setText(name or "")
        self._run_name_text.setHidden(name is None)
        self._readout_row.set_run_name(name)
        # Each run's selectors and run controls show the same labels, so a
        # screen reader hears which run each one is for while two are drawn
        # (`control_name`, `PL-YSFX`).
        label_control(
            self._agent_caption, self._agent_dropdown, control_name(AGENT_SELECTOR_LABEL, name)
        )
        label_control(
            self._playback_caption, self._playback_rate_dropdown, control_name(PLAYBACK_LABEL, name)
        )

        for button, label in (
            (self._start_button, START_LABEL),
            (self._pause_button, PAUSE_LABEL),
            (self._reset_button, RESET_LABEL),
        ):
            if button.accessibleName() != control_name(label, name):
                button.setAccessibleName(control_name(label, name))

        timeline_heading = compared_panel_heading(CONTROL_TIMELINE_HEADING, name)
        self._control_timeline_heading_text.setText(timeline_heading)
        # The box of entries is named by the heading above it, so a screen
        # reader tells two runs' boxes apart as a user does (`PL-RK9Z`).
        self._control_timeline_entries.setAccessibleName(timeline_heading)

    def show_halt(self) -> None:
        """Write this run from its controller's record, when no frame can be drawn.

        Before the presentation is built, the record is stored as the one this
        view last wrote. So a halt that cannot be built is not tried again on
        every render tick, with its exception printed each time
        (`owes_a_frame`).

        Raises:
            Exception: As `show_presentation` raises it.
        """

        self._written_record = self.controller.record().run_record()
        self.show_presentation(self.presentation())

    def _refresh_against_last_frame(self, snapshot: SimulationSnapshot) -> None:
        """Rewrite this run's own widgets now, from `snapshot`, while the charts wait.

        After a dial input, what is shown beside the dial must be updated at
        once, because the frame for the input may wait for the render tick
        (`DialInput`). It has to agree with the snapshot from the moment
        the setting is applied (`PL-018`). The frame itself waits for the
        render tick (`PL-R2YM`). The values written here are kept, and the
        dashboard hands them to every View when this run then asks for a
        coalesced frame. Before the first presentation this method rewrites
        nothing, because the first presentation writes everything.

        Args:
            snapshot: This run's state, read by `_apply_setting` after the change.
        """

        if self._presented:
            self.show_presentation(self.presentation(snapshot))

    def _transport_lock(self, status: RunStatus) -> Transport:
        """Return this run's transport enablement, adding two facts `dashboard_frame` cannot read.

        The two facts are whether this run is a branch and whether runs are
        being compared. The method reads `opened_from` from the controller
        each time rather than caching it at construction. Whether a run is a
        branch is the controller's fact to state, and nothing here would
        learn of a change to it. Runs are compared exactly while this run is
        named (`name` in the constructor).

        Args:
            status: The run's status, which is the controller's bare status
                when no frame is involved.

        Returns:
            What `dashboard_frame.transport` returns for this run.
        """

        return transport(
            status, is_branch=self._is_branch, comparing=self._name(self.run_id) is not None
        )

    @property
    def _is_branch(self) -> bool:
        """Whether this run was opened from another, read live from the controller."""

        return self.controller.opened_from is not None

    def _fold_heading_into_transport(self, folded: bool) -> None:
        """Give each compared run one line, or give a lone run its two lines back.

        Without folding, each compared run's transport row sits above its
        readout heading line. The two runs' four lines then take the height
        that the concentration chart needs on a 1366 by 700 laptop screen
        (`PL-JG82`). When folded, the agent chip puts its caption beside the
        agent's name rather than under it, at one width for every run, and
        loses most of its inset above and below. Each run's vaporizer setting
        is on its transport row whether folded or not, and the version-and-model
        badge on the heading line (`PL-M4WT`). The values that the runs share
        stay on the first run's heading line, above the paired readouts. They
        are the substance, the interpretation line, the agent's 1 MAC and the
        version-and-model badge. `add_run` refuses a run
        on another agent, and a branch's MAC is checked against its trunk's
        MAC when the branch is opened. So one statement of each shared value
        is true of both runs (`PL-QLZ5`).

        Args:
            folded: Whether to fold, which is whether more than one run is displayed.
        """

        if folded:
            self._chip_layout.setDirection(QBoxLayout.Direction.LeftToRight)
            self._chip_layout.setSpacing(_CHIP_CAPTION_GAP)
            self._running_agent_display.setFixedWidth(self._one_line_chip_width())
            chip_vertical = _FOLDED_VERTICAL_PADDING
        else:
            self._chip_layout.setDirection(QBoxLayout.Direction.TopToBottom)
            self._chip_layout.setSpacing(0)
            self._running_agent_display.setFixedWidth(AGENT_SELECTOR_WIDTH)
            chip_vertical = RUNNING_AGENT_DISPLAY_PADDING

        self._chip_layout.setContentsMargins(
            RUNNING_AGENT_DISPLAY_PADDING,
            chip_vertical,
            RUNNING_AGENT_DISPLAY_PADDING,
            chip_vertical,
        )

    def _one_line_chip_width(self) -> int:
        """Return the chip's width with the widest agent name and widest caption on one line.

        The width is measured from the two labels' own fonts. So every
        compared run's chip has one width, whichever agent it runs and
        whichever caption it carries.
        """

        name = QFontMetrics(self._running_agent_text.font())
        caption = QFontMetrics(self._running_agent_lock_text.font())
        widest_name = max(
            name.size(0, display_name).width() for _, display_name in AVAILABLE_AGENTS
        )
        widest_caption = max(caption.size(0, text).width() for text in _LOCK_CAPTIONS)

        return 2 * RUNNING_AGENT_DISPLAY_PADDING + widest_name + _CHIP_CAPTION_GAP + widest_caption

    def _write_transport(self, lock: Transport) -> None:
        """Write the transport's enablement, and show either the selector or the chip.

        The selector's `setDisabled` call sits beside a `setHidden` call with
        the same operand, so the selector draws nothing while it cannot be
        used. `tools/agent_identity_check.py` requires that pairing of every
        control in the identity set.

        Args:
            lock: `dashboard_frame.transport`'s result for this snapshot.
        """

        self._agent_dropdown.setDisabled(lock.selector_locked)
        self._agent_dropdown.setHidden(lock.selector_locked)
        self._running_agent_display.setVisible(lock.selector_locked)
        self._running_agent_lock_text.setText(lock.selector_lock_reason)
        self._start_button.setEnabled(lock.start_enabled)
        self._pause_button.setEnabled(lock.pause_enabled)
        self._reset_button.setEnabled(lock.reset_enabled)

    def _apply_agent_color_scheme(self, agent_id: str) -> None:
        """Write the agent's ISO 5360 pair to the six controls that carry it, and to nothing else.

        This method is the single writer of agent color. It writes on every
        tick, whether or not each control is on screen. So the chip that the
        next state change reveals already has the running agent's color. It
        makes one `setStyleSheet` call per control, so that
        `tools/agent_identity_check.py` can read the identity set from this
        method.

        Args:
            agent_id: The running agent, from this tick's snapshot.
        """

        scheme = AGENT_COLOR_SCHEMES[agent_id]
        self._agent_header_badge.setStyleSheet(agent_surface_stylesheet(_HEADER_BADGE_NAME, scheme))
        self._subtitle_text.setStyleSheet(agent_text_stylesheet(scheme))
        self._running_agent_display.setStyleSheet(
            agent_surface_stylesheet(_RUNNING_AGENT_DISPLAY_NAME, scheme)
        )
        self._running_agent_text.setStyleSheet(agent_text_stylesheet(scheme))
        self._running_agent_lock_text.setStyleSheet(agent_text_stylesheet(scheme))
        self._agent_dropdown.setStyleSheet(agent_selector_stylesheet(scheme))

    def _write_agent_color_note(self, note: str, name: str | None) -> None:
        """Write the line that names the agent's ISO 5360 color into the "i" button by the selector.

        The line is written in the same call as the agent's color, from the
        same snapshot, so it never names an agent other than the one whose
        color the selector shows. A screen reader on Windows or Linux reads
        the line after the button's name, as its description (`name_control`).

        Args:
            note: `dashboard_frame.agent_color_note`'s result for this snapshot.
            name: What the run is called while runs are compared, or None.
                The button's name then says which run it is for, because each
                run's row has one (`control_name`, `PL-YSFX`).
        """

        self._agent_color_note.set_note(note)
        name_control(self._agent_color_note, control_name(AGENT_COLOR_NOTE_NAME, name), note)

    # ------------------------------------------------------------ settings

    @halt_gate
    def _apply_setting(
        self,
        apply: Callable[[], None],
        *,
        dial_input: DialInput | None = None,
        control: ControlInput | None = None,
    ) -> None:
        """Forward one setting to the run, and report how it was received.

        A `SimulationConfigurationError` is a refusal. It means that the core rejected
        the value and changed nothing, so the run goes on and the banner says which
        setting was refused. Any other exception halts the run, because this method
        is wrapped in the halt gate (`PL-HJKN`). That includes an exception from
        outside the project's own exception classes, because the run still cannot
        continue (`PL-YK2V`). On a stopped run the refusal is stated inside the
        stopped run's banner, and the dial springs back to the setting the run holds.

        An accepted setting clears a refusal that is in effect. It also clears the way
        out that a refused Reset left on the banner (`PL-M4M0`). A refused Reset leaves
        the run failed, and a failed run refuses every dial (`PL-3B34`), so the setting
        that clears that way out is an agent switch, which starts a new case.

        A setting that no dial input set, such as Start, draws its frame at once. So
        does a setting that is refused, or that clears a refusal, because the dial on
        screen and the simulation then disagree, and the frame for either must not
        wait for a tick (`PL-R2YM`). Otherwise the dial input decides. A value set by
        a key, the wheel or a click on the track asks the dashboard for a frame, which
        it draws at once unless it drew one for an input less than
        `INPUT_FRAME_INTERVAL_MS` ago (`SimulationView.present_input`, `PL-2WVC`).
        A released thumb's value leaves the frame to the end of the preview, which
        follows at once.

        A dial input still rewrites this run's own labels at once, from a
        snapshot read after the change. The dashboard then shows every View the runs
        at once, with no frame, so the dials and the other panels of the run move with
        its readouts (`SimulationView.present`). If reading that snapshot raises, the
        gate halts the run and shows the halt (`PL-V2HC`). After the halt, the
        dashboard draws a frame or halts every run, and either one hands every View
        the runs. So the halted run's dials show the settings it holds (`PL-85LJ`).

        The rewrite of the labels can raise too, as it does for a control that can
        offer no setting, whose dials cannot be built. The gate halts the run for that
        as well, so the status word, the transport controls and the banner show the
        halt first. Showing the halt then raises the same refusal again, and the
        exception escapes (`PL-M3M2`).

        A refusal of a dial's setting names the dial by its label on screen
        (`setting_refusal_for_a_user`, `PL-8QFW`). The core's message for a
        developer is logged at error level, so it reaches the failure log. The
        dials offer only the values that the run accepts, so a refusal for a
        value outside a limit means the dial and the limit disagree.

        Args:
            apply: The controller call that applies the setting.
            dial_input: The kind of dial input that set the value, or None
                for a setting that no dial set.
            control: The dial that set the value, or None for a setting that
                no dial set.
        """

        settled_notice = self._rejected_setting_notice

        try:
            apply()
        except SimulationConfigurationError as error:
            refusal = error if control is None else setting_refusal_for_a_user(control, error)

            if refusal is not error:
                _LOG.error("Setting refused: %s", error)

            self._rejected_setting_notice = refused_setting_notice(refusal)
        else:
            self._rejected_setting_notice = None
            self._refused_reset_notice = None
            self._refused_reset_reason = None

        settled = settled_notice is None and self._rejected_setting_notice is None

        if dial_input is None or not settled:
            self.presentation_requested.emit(False)
            return

        self._refresh_against_last_frame(self.snapshot())

        if dial_input is DialInput.RELEASE:
            self.presentation_requested.emit(True)
        else:
            self.input_presentation_requested.emit()

    @halt_gate
    def start_adjustment(self) -> None:
        """Close any open adjustment, so that the changes that follow start a new one.

        The dashboard calls this method when a View says that the user
        began an input on one of this run's dials. It does not go through
        `_apply_setting`, because it records nothing and changes no state.
        Without it, two inputs on one dial would be one adjustment on the
        record.
        """

        self.controller.begin_control_adjustment()

    @halt_gate
    def request_preview(self, control: ControlInput, value: float) -> None:
        """Preview the value a held thumb stands at, or drop the preview if the run would refuse it.

        The dashboard calls this method when a View says where a held dial
        of this run stands. During the drag, the run keeps its current setting (`ParameterSlider`).
        The value is checked by building the settings it would give
        (`SimulationController.preview_settings`). A value that the run would
        refuse draws no preview, so the chart never predicts a future the run
        cannot have.

        The run refuses a value when the run has stopped, when the value is
        outside the core's range, or when the core holds a setting the
        controller did not record. Applying the value is refused for the same
        reason, so the release reports each of these refusals through
        `_apply_setting`, and the drag shows none of them. The run also
        refuses a preview whose trial run differs from this run
        (`PreviewOfAnotherCase`), which happens when a data file changed after
        the run began. The release applies such a value, because applying it
        rebuilds nothing, so the release would report nothing. So the banner
        states this refusal while the thumb is held, and the failure log
        records each value that differs, once for each drag (`PL-412F`).

        Each control has a preview of its own, and the newest is shown. A
        control that asks again becomes the newest.

        The dashboard draws the chart at once for the first move, and within
        `INPUT_FRAME_INTERVAL_MS` for each move after it
        (`SimulationView.present_input`, `PL-NKFD`).
        """

        self._end_previews_under_another_name()
        setting = SettingPreview(control, value)
        # Taken out first, so that the control's new preview goes in last.
        before = self._previews.pop(control, None)

        try:
            self.controller.preview_settings(setting)
        except PreviewOfAnotherCase as refusal:
            self._refuse_preview(control, refusal, log=not isinstance(before, _RefusedPreview))
        except SimulationConfigurationError, SimulationExecutionError:
            # The run would refuse the value, so this control previews nothing.
            pass
        else:
            self._previews[control] = PreviewRequest(
                setting,
                preview_label(
                    control,
                    value,
                    self.controller.settings().agent_display_name,
                    self._preview_name,
                ),
            )

        self.input_presentation_requested.emit()

    def _refuse_preview(
        self, control: ControlInput, refusal: PreviewOfAnotherCase, *, log: bool
    ) -> None:
        """Put the banner's notice of `refusal` in place of the preview `control` asked for."""

        if log:
            _LOG.error("Preview refused: %s", "\n".join(refusal.__notes__))

        self._previews[control] = _RefusedPreview(refused_preview_notice(refusal))

    def _recheck_shown_preview(self) -> None:
        """Check the shown preview again before a frame draws it (`PL-DV2W`).

        `request_preview` checked it against the settings and the data files
        of that moment. Another dial can apply a setting while this one is
        held, and a preview that another dial's preview covered can be shown
        again. If a data file has changed by then, building the preview in the
        frame would raise, and the dashboard would halt every run. So the
        banner states that refusal, as it does when a preview is asked for. A
        preview whose value the run now refuses is dropped, and the one before
        it is checked in its place.

        A run that has stopped draws no preview, so nothing is checked. The
        controller caches the last preview's settings, so checking the same
        preview on every frame builds nothing.
        """

        while not self.controller.refuses_settings:
            shown = self._shown_preview

            if not isinstance(shown, PreviewRequest):
                return

            control = shown.setting.control

            try:
                self.controller.preview_settings(shown.setting)
            except PreviewOfAnotherCase as refusal:
                self._refuse_preview(control, refusal, log=True)
            except SimulationConfigurationError, SimulationExecutionError:
                del self._previews[control]
            else:
                return

    @halt_gate
    def end_preview(self, control: ControlInput) -> None:
        """Drop the preview that `control` asked for, and redraw at once.

        The dashboard calls this method when a View says that a dial's preview
        is over. A preview that outlived the drag could be mistaken for a run
        that happened, so it is gone from the frame drawn when it ends. Where
        the user let go of the handle, the slider has applied the released
        value by then (`ParameterSlider`), so that frame shows the run under
        its new setting (`PL-5B1N`). Where the program let go of it, nothing
        was applied (`ParameterSlider.let_go`). A notice that the preview was
        refused ends with it (`PL-412F`).

        The preview that another dial has asked for stays, because that dial
        has not ended it. The frame shows it again where this one was drawn in
        its place (`PL-DV2W`).

        Args:
            control: The control whose handle was let go, or whose box no
                longer holds a step to preview.
        """

        self._previews.pop(control, None)
        self.presentation_requested.emit(False)

    @halt_gate
    def refuse_typed_setting(self, refusal: str) -> None:
        """Show a typed setting the user left unapplied as a refused setting, and redraw.

        A setting's box drops text that is not one of the slider's steps when
        the user leaves it, and a step when the program closes the box first
        (`ParameterSlider.entry_refused`). The banner then says so, as it does
        for a dial value that the run refused, so the user is not left
        believing the typed value is in force (`PL-KCQX`, `PL-69MQ`). The run
        changed nothing. The refusal stays until a setting is applied, as a
        refused drag's does (`_apply_setting`).

        A click outside the box reports the refusal at its press. The banner
        then waits for the release (`AfterMouseRelease`), so that it moves
        nothing under the pointer during the click, and so that a click that
        applies something, such as Start, does not clear it before it is seen.

        Args:
            refusal: The banner's first half, from `typed_setting_refusal` or
                `typed_setting_unapplied`.
        """

        self._typed_refusal = refusal

        if QGuiApplication.mouseButtons() == Qt.MouseButton.NoButton:
            self._show_typed_refusal()
        else:
            self._after_release.wait()

    @halt_gate
    def _show_typed_refusal(self) -> None:
        """Put the typed refusal that waits to be shown in the banner, and redraw."""

        if self._typed_refusal is None:
            return

        self._rejected_setting_notice = self._typed_refusal
        self._typed_refusal = None
        self.presentation_requested.emit(False)

    @halt_gate
    def request_setting(self, control: ControlInput, value: float, dial_input: DialInput) -> None:
        """Apply the value that one of this run's dials was moved to, in whichever View holds it.

        The dashboard calls this method when a View asks for the change.
        `dial_input` decides when the frame for it is drawn (`_apply_setting`).
        """

        handlers: Mapping[ControlInput, Callable[[float, DialInput], None]] = {
            ControlInput.FRESH_GAS_FLOW: self._handle_fresh_gas_flow_change,
            ControlInput.DELIVERED: self._handle_delivered_concentration_change,
            ControlInput.ALVEOLAR_VENTILATION: self._handle_alveolar_ventilation_change,
            ControlInput.CARDIAC_OUTPUT: self._handle_cardiac_output_change,
        }
        handlers[control](value, dial_input)

    # Each dial's value is built into its checked type inside the call that
    # `_apply_setting` makes. So a value that the model refuses is refused
    # inside that call, and is reported as a refused setting. The vaporizer
    # dial's `Percent` below works the same way (`PL-0YYV`).
    #
    # Each handler takes the kind of dial input that set the value
    # (`_apply_setting`). A test that calls a handler stands for a key, the
    # wheel or a click on the track, which is the default.

    def _handle_fresh_gas_flow_change(
        self, flow_l_min: float, dial_input: DialInput = DialInput.STEP
    ) -> None:
        self._apply_setting(
            lambda: self.controller.set_fresh_gas_flow(FreshGasFlow(flow_l_min)),
            dial_input=dial_input,
            control=ControlInput.FRESH_GAS_FLOW,
        )

    def _handle_delivered_concentration_change(
        self, percent: float, dial_input: DialInput = DialInput.STEP
    ) -> None:
        self._apply_setting(
            lambda: self.controller.set_delivered_concentration_percent(
                Percent(percent, name="delivered_concentration_percent")
            ),
            dial_input=dial_input,
            control=ControlInput.DELIVERED,
        )

    def _handle_alveolar_ventilation_change(
        self, flow_l_min: float, dial_input: DialInput = DialInput.STEP
    ) -> None:
        self._apply_setting(
            lambda: self.controller.set_alveolar_ventilation(AlveolarVentilation(flow_l_min)),
            dial_input=dial_input,
            control=ControlInput.ALVEOLAR_VENTILATION,
        )

    def _handle_cardiac_output_change(
        self, flow_l_min: float, dial_input: DialInput = DialInput.STEP
    ) -> None:
        self._apply_setting(
            lambda: self.controller.set_cardiac_output(CardiacOutput(flow_l_min)),
            dial_input=dial_input,
            control=ControlInput.CARDIAC_OUTPUT,
        )

    # ----------------------------------------------------------- transport

    @halt_gate
    def _handle_start(self) -> None:
        """Start the run, and show a notice if the controller refuses the start."""

        self._apply_setting(self.controller.start)

    @halt_gate
    def _handle_pause(self) -> None:
        self.controller.pause()
        self.presentation_requested.emit(False)

    def ask_before_reset(self, question: Callable[[], NewCaseQuestion | None]) -> None:
        """Make this run's Reset ask first whenever `question` returns a question.

        The dashboard sets it on the trunk, whose Reset discards every branch
        with it (`PL-W5WX`). This view cannot see those branches, so the
        dashboard decides whether there is anything to ask about. `question`
        is called on each press rather than once, because what a branch holds
        changes while it runs.

        Args:
            question: Returns what to ask, or None where the Reset discards
                nothing outside this run and so asks nothing.
        """

        self._reset_question = question

    @halt_gate
    def _handle_reset(self) -> None:
        """Respond to a press of Reset by starting over at once, or by asking first.

        It asks only when the dashboard says that this Reset would discard
        work in another run (`ask_before_reset`). Starting this run over needs
        no question, because pressing its own Reset is the request to discard
        it (`docs/INTERFACE.md` § "Discarding a run, and the questions that
        guard it").
        """

        question = None if self._reset_question is None else self._reset_question()

        if question is None:
            self._reset_now()
            return

        dialog = NewCaseDialog(question, self)
        dialog.finished.connect(self._handle_reset_finished)
        # The dialog is deleted once answered, for the same reason as the
        # new-case dialog.
        dialog.finished.connect(dialog.deleteLater)
        self._reset_dialog = dialog
        dialog.open()

    @halt_gate
    def _handle_reset_finished(self, result: int) -> None:
        self._resolve_reset(result == QDialog.DialogCode.Accepted)

    def _resolve_reset(self, confirmed: bool) -> None:
        """Act on the answer to the Reset question once, however many times it is reported.

        Args:
            confirmed: True to start the case over and discard the branches.
                False to keep every run as it is.
        """

        if self._reset_dialog is None:
            return

        self._reset_dialog = None

        if confirmed:
            self._reset_now()
            return

        self.presentation_requested.emit(False)

    def _reset_now(self) -> None:
        """Start over, clearing the run and any refusal in effect, but not the playback rate.

        `case_restarted` is emitted before the frame is asked for. So by the
        time the frame is assembled, the dashboard has already dropped any
        branch of the run that just ended. If a branch were still drawn beside
        a trunk that is back at induction, the two curves would claim to show
        one case when they no longer do.

        **A Reset that the core refuses halts the run instead.**
        `SimulationController.reset()` refuses before it clears anything. It
        refuses when the settings record is one on which the next step would
        also be refused. So the run is left exactly as it was, and it is
        stopped through the failed-step path. That path records the refusal,
        and the status word, the transport controls and the banner show it. In
        any other halt, the banner names Reset as the way out. For this halt,
        the way out is `REFUSED_RESET_WAY_OUT_TEXT`, which says that no setting
        can repair the refusal (`PL-01GY`). Every exception from `reset()`
        halts the run, just as an exception from a step does. A
        `SimulationConfigurationError` here is not treated as a refused
        setting, because the run it leaves cannot be cleared (`PL-M4M0`).
        `case_restarted` is not emitted, since no case restarted. The frame is
        asked for, as after any halt.

        The exit text is chosen before the halt records the refusal, because
        its wording depends on what the banner's reason will be. A controller
        keeps the first reason it was given. So on a run that had already
        failed for something else, the banner's reason stays that earlier
        failure, and the exit text itself has to state the refusal.
        `refused_reset_exit` tells that run apart from a run that this same
        refusal stopped on an earlier press (`PL-M4M0`). This method then
        raises the refusal again, to the halt gate of the slot that called it,
        and that gate halts the run once. This method used to halt the run
        itself. When showing that halt raised an exception, the gate caught
        the new exception and halted the run a second time (blind review of
        `PL-HJKN`).

        **A Reset that raises after it has begun to clear the run still starts
        the run over** (`PL-MVCF`). The run on screen is then gone, so the
        start-over is recorded before the exception reaches the halt gate,
        `case_restarted` is emitted, and the halt withholds every compartment
        value. The controller's `runs_discarded` count says whether clearing
        began. That halt is a failure, not the refusal above, so the banner
        names the failure and Reset as the way out, as it does after a failed
        step. A refused-setting sentence about the discarded run is cleared
        with it (blind review of `PL-MVCF`).

        Raises:
            Exception: What `SimulationController.reset()` raised, once the exit
                text is chosen.
        """

        discarded = self.controller.runs_discarded

        try:
            self.controller.reset()
        except Exception as error:
            if self.controller.runs_discarded == discarded:
                self._refused_reset_notice = refused_reset_exit(
                    error, recorded_failure_reason=self.controller.status().failure_reason
                )
                _, self._refused_reset_reason = halt_disposition(error)
            else:
                self._rejected_setting_notice = None
                self._refused_reset_notice = None
                self._refused_reset_reason = None
                self._announce_the_start_over()

            raise

        self._rejected_setting_notice = None
        self._refused_reset_notice = None
        self._refused_reset_reason = None
        self._announce_the_start_over()
        self.presentation_requested.emit(False)

    @halt_gate
    def _handle_playback_rate_change(self, index: int) -> None:
        """Store the playback rate that the user chose, for the next tick to read.

        If the control offers a multiplier that is not in `SUPPORTED_PLAYBACK_RATES`,
        `playback_rate_for` raises `SimulationConfigurationError`. A mismatch between
        the control's multipliers and `SUPPORTED_PLAYBACK_RATES` is a defect. The halt
        gate halts the run for it, so the defect is shown on screen. The selector keeps
        the rate that the user picked. The run keeps the rate that it held before,
        and the line beside the selector names that rate.
        """

        multiplier = self._playback_rate_dropdown.itemData(index)

        if multiplier is None:
            return

        self._playback_rate = playback_rate_for(int(multiplier))
        # A faster rate gives each tick more steps to take, so the ticks
        # measured at the old rate say nothing about the new one.
        self._pace.restart()
        self.presentation_requested.emit(False)

    # ---------------------------------------------------- the new-case flow

    @halt_gate
    def _handle_agent_change(self, index: int) -> None:
        """Respond to a selection by doing nothing, starting a new case at once, or asking.

        Selecting the same agent is no change. A run that has recorded
        nothing has nothing to lose, so it switches at once. Otherwise the
        selector is put back to the running agent and the user is asked,
        because the switch discards the case (`PL-R3KB`). While that question
        is open, a further selection is put back and gets no response. The
        open dialog names one agent, and its answer must start that agent and
        no other (`PL-25KS`).

        When reading the run's snapshot raises, the response to the selection is to
        show the halt for that exception again. The gate halts the run. Then
        `show_presentation` puts the selector back to the agent that the controller's
        record names, because the snapshot that would name it is what raised
        (`PL-V2HC`). Reset is the way out that the halt banner names, unless a
        refused Reset has left its own way out in effect.
        """

        agent_id = self._agent_dropdown.itemData(index)

        if agent_id is None:
            return

        snapshot = self.snapshot()

        if self._pending_agent_id is not None:
            self._show_running_agent(snapshot.agent_id)
            return

        if agent_id == snapshot.agent_id:
            return

        if not snapshot.has_recorded_run:
            self._start_new_case(agent_id)
            return

        self._confirm_new_case(snapshot, agent_id)

    def _show_running_agent(self, agent_id: str) -> None:
        """Put the selector back on `agent_id`, this run's agent, without responding to the pick.

        The combo box changes to the user's pick before the handler runs.
        So a pick that is not acted on leaves the selector naming an agent
        that the run is not using, until the selector is put back. This
        method puts back a pick made while a question is open. On a run whose
        snapshot raises, the halt puts the selector back instead, through
        `show_presentation`. Signals are blocked while the selector is put back, so
        that the change is not treated as a second pick.
        """

        with QSignalBlocker(self._agent_dropdown):
            self._agent_dropdown.setCurrentIndex(self._agent_dropdown.findData(agent_id))

    def _start_new_case(self, agent_id: str) -> None:
        """Switch the run to `agent_id` through `_apply_setting`, like any other setting.

        `SimulationController.set_agent` refuses to switch the agent of a branch
        (`PL-TFX5`), and that refusal reaches the user as a refused-setting notice.
        `set_agent` also carries the settings over from the run's snapshot. So
        if reading the snapshot raises, `set_agent` raises too, and
        `_apply_setting` would record that exception as a refused setting.
        This method therefore reads the snapshot first, outside
        `_apply_setting`. If that read raises, the exception reaches the halt
        gate of the slot that called this method. The gate treats it as the
        halt that it is and shows that halt again, and nothing is recorded as
        refused (`PL-V2HC`). The confirmation path reaches this method holding
        a snapshot that was read when the question was asked. A halt since
        then makes that snapshot out of date.

        **An accepted switch emits `case_restarted`**, as Reset does, because
        it too starts a new case. The signal is emitted inside the setting
        call, after `set_agent` returns and before the frame is requested.
        So the dashboard drops everything that belonged to the old case
        before it draws, including a refusal on the branch panel
        (`PL-BM6X`). A refused switch changes nothing and emits nothing. A
        switch that raised after it began to replace the run has discarded
        the run on screen, so it emits `case_restarted` too (`PL-MVCF`).
        """

        self.snapshot()

        def switch() -> None:
            discarded = self.controller.runs_discarded

            try:
                self.controller.set_agent(agent_id)
            finally:
                # A switch that raised after it began to rebuild the run has
                # still discarded the run on screen (`PL-MVCF`).
                if self.controller.runs_discarded != discarded:
                    self._announce_the_start_over()

        self._apply_setting(switch)

    def _announce_the_start_over(self) -> None:
        """Record that the run has started over since the last frame drew, then say so.

        `_reset_now` and an accepted agent change call this method. Until a
        frame draws, every compartment value on screen describes the run that
        was discarded, so a halt withholds them
        (`run_presentation.halted_run`). After recording the start-over, this
        method emits `case_restarted` for the dashboard. The simulated time
        that playback owed the discarded run is cleared, so the new run's
        first step comes one whole step of owed time after it starts.

        A preview held across the start-over ends here. It previewed a setting
        of the discarded run, and its label names that run's agent, so it
        would describe a run that is no longer shown (`PL-1WFW`). The dials
        View then lets go of the thumb, so its release applies nothing to the
        new run (`views.RunDials`, `PL-HPD0`). A notice that the preview was
        refused ends with it, because it named a dial of the discarded run
        (`PL-412F`). So does a typed value refused by the press of the click
        that started the run over, which is not shown once the click ends
        (`refuse_typed_setting`, `PL-KCQX`).
        """

        self._previews.clear()
        self._typed_refusal = None
        self._owed_time.clear()
        self._pace.restart()
        self._case += 1
        self.case_restarted.emit()

    def _confirm_new_case(self, snapshot: SimulationSnapshot, agent_id: str) -> None:
        """Ask before discarding a recorded run, with the selector already put back.

        While the question is open, the selector shows the agent that is
        actually running. The changes that would be lost are counted in the
        same groups that the timeline panel lists.

        The pending agent is recorded only once the dialog is built. While an
        agent is pending, the selector puts back every later pick. The pending
        agent used to be recorded before the dialog was built. So when building
        the dialog raised an exception, the selector kept putting back every
        pick, even after the Reset that the halt names as the way out (blind
        review of `PL-HJKN`).
        """

        self._show_running_agent(snapshot.agent_id)

        question = new_case_question(
            snapshot, AGENT_DISPLAY_NAMES[agent_id], len(self.adjustments(snapshot))
        )
        dialog = NewCaseDialog(question, self)
        self._pending_agent_id = agent_id
        dialog.finished.connect(self._handle_new_case_finished)
        # The dialog is deleted once answered. Otherwise every question asked
        # would stay a child of this view, with its title in
        # `interface_strings` and its widgets in every walk of the widget
        # tree (`PL-25KS`).
        dialog.finished.connect(dialog.deleteLater)
        self._new_case_dialog = dialog
        dialog.open()

    @halt_gate
    def _handle_new_case_finished(self, result: int) -> None:
        self._resolve_new_case(result == QDialog.DialogCode.Accepted)

    def _resolve_new_case(self, confirmed: bool) -> None:
        """Act on the user's answer once, however many times the dialog reports it.

        The pending agent is cleared before anything else. So a second
        report, such as a dialog reporting its close after the button that
        closed it, finds nothing to act on. It cannot undo a switch that has
        already started.

        Args:
            confirmed: True to discard the case and start the new one. False
                to keep the case, which rebuilds nothing.
        """

        agent_id = self._pending_agent_id
        self._pending_agent_id = None

        if agent_id is None:
            return

        self._new_case_dialog = None

        if confirmed:
            self._start_new_case(agent_id)
            return

        self.presentation_requested.emit(False)

    # ---------------------------------------------------------------- halt

    def halt(self, error: BaseException, *, in_frame: bool = False) -> None:
        """Stop the run for an exception, and record the disposition that it calls for.

        This method draws nothing and writes nothing on screen. To show the
        halt, `_halt_run` and `SimulationView._halt_every_run` call `show_halt`
        after they call this method.

        Args:
            error: The exception that was raised.
            in_frame: True when the exception came from the dashboard that
                draws every run, either from its frame or from one of its own
                slots. False when it came from this run's own step or setting.
                The controller also records an exception from the dashboard,
                and a trunk with that record offers no branch
                (`SimulationController.record_failed_frame`).

        Raises:
            TypeError: If an `AgentSimulationValidationError` carries a check
                that is not a validation result (`rejected_check`). The run
                has failed by then.
        """

        disposition, reason = halt_disposition(error)

        # The run stops before anything is logged, so a log that fails cannot
        # leave it playing.
        try:
            if in_frame:
                self.controller.record_failed_frame(reason)

            if disposition is HaltDisposition.SUPPORTED_LIMIT:
                self.controller.halt_at_supported_limit(reason)
            elif isinstance(error, AgentSimulationValidationError):
                # The core rolled the step back, so only the error still holds the
                # rejected step's check (`PL-HF4B`). A check of the wrong type is a
                # defect in the code that raised the error, and it must not cancel
                # the halt. So the run fails first, and the `TypeError` that reports
                # the defect is raised afterwards.
                try:
                    rejected = rejected_check(error)
                except TypeError:
                    self.controller.fail(reason, kind=failure_kind(error))
                    raise

                self.controller.fail(reason, kind=failure_kind(error), rejected_accounting=rejected)
            else:
                self.controller.fail(reason, kind=failure_kind(error))
        finally:
            if not in_frame:
                # An exception from the dashboard is logged once, by the dashboard,
                # rather than once for each run it halts (`SimulationView._halt_every_run`).
                log_failure(run_label(self.run_id), error)

    def _halt_run(self, error: BaseException) -> None:
        """Halt the run, show the halt from its controller's record, then ask for the frame.

        The halt comes first, so a presentation that fails cannot undo it.
        When `SimulationView.present` cannot draw a frame, it halts every run.
        A controller keeps the first reason it was given, so this run still
        reports the exception that stopped it. The run's own status word and
        banner are written before the frame is asked for. So a run whose
        frame cannot be drawn still says that it stopped.

        `show_presentation` can raise an exception after it has written the halt,
        when a dial cannot be written (`PL-M3M2`). The frame is still asked
        for, because the dashboard rewrites its own panels, such as "Branch
        here", only when it draws a frame. No frame used to be asked for here,
        so those panels kept offering the halted run as it was before the halt
        (blind review of `PL-HJKN`).

        Args:
            error: The exception that was raised.

        Raises:
            Exception: What `halt` or `show_halt` raised, once the frame has been
                asked for.
        """

        try:
            self.halt(error)
        finally:
            try:
                self.show_halt()
            finally:
                self.presentation_requested.emit(False)

    def halt_for_slot(self, error: Exception) -> None:
        """Halt this run for an exception that one of its slots raised, through `_halt_run`.

        `app/halt_gate.py`'s `halt_gate` calls this method. A slot of this view
        acts on this run alone, so no other run stops.

        Args:
            error: The exception that the slot raised.

        Raises:
            ValueError: What `_halt_run` raises once the halt is shown.
        """

        self._halt_run(error)

    # -------------------------------------------------------------- timing

    @halt_gate
    def step_tick(self) -> None:
        """Advance the run by the steps that are due on this tick, and never draw.

        The method reads the playback rate once and adds one tick's simulated time
        to what playback owes the run (`OwedSimulatedTime`). It then takes one
        one-second step for each whole second owed, with nothing else serviced
        between them. At 1x and 5x most ticks take no step. So a setting changed
        while the run plays takes effect on the next step the loop takes
        (`PL-NBWP`). If the core refuses a step, the rest of that tick's
        steps are abandoned, and the gate halts the run on the last completed step.
        The slot keeps working afterwards, so Reset can restart the run. A tick that
        fires late costs the run real time but never changes its trajectory, because
        no step is made up. A tick takes no step while `hold_while`'s
        predicate returns True, that is, while a question is open.

        Each tick that plays the run records the monotonic clock in
        `TickPace`, which measures the rate the ticks deliver for the clock
        line (`PL-2NYN`). The reading never changes how many steps are taken.
        A tick that does not play the run restarts the measurement, so a
        pause is never counted as lost ticks.
        """

        if not self.controller.is_running or self._held():
            self._pace.restart()
            return

        self._pace.record(monotonic())

        steps = self._owed_time.steps_due(
            self._playback_rate, tick_interval_ms=SIMULATION_TICK_INTERVAL_MS
        )

        for _ in range(steps):
            self.controller.advance()

    def start_simulation_timer(self) -> None:
        """Start the tick timer, which only `stop_timers` stops and a failure never does."""

        self._step_timer.start()

    def stop_timers(self) -> None:
        """Stop the tick timer. The dashboard's `stop_timers` calls this for every run."""

        self._step_timer.stop()

    # -------------------------------------------------------------- layout

    def build_transport_row(self) -> QWidget:
        """This run's agent selector or chip, Start/Pause/Reset, playback rate, status and setting.

        There is one row per run rather than one for the dashboard. Each
        control acts on a particular controller, and a shared transport would
        leave a user unable to say which run a press acted on.
        """

        return self._transport_row

    def _lay_out_transport_row(self) -> QWidget:
        """Build the transport row around this run's controls, once, for the constructor.

        Only the constructor calls this method. A second call would move the
        controls out of the row on screen (`PL-KZR1`).
        """

        row = QWidget()
        column = QVBoxLayout(row)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(NOTE_LINE_SPACING)
        layout = QHBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(CONTROL_ROW_SPACING)
        column.addLayout(layout)
        # The line that the "i" button shows sits under the controls, in the
        # layout, so it moves the values below rather than covering them
        # (`docs/INTERFACE.md` § "No required value may be covered", `PL-029`).
        column.addWidget(self._agent_color_note.note)
        self._transport_layout = layout
        # Each selector's caption is its label for a screen reader as well
        # (`label_control`). The agent's caption stays beside the chip that
        # takes the selector's place while a run is locked to its agent.
        label_control(self._agent_caption, self._agent_dropdown)
        label_control(self._playback_caption, self._playback_rate_dropdown)
        layout.addWidget(self._run_name_text)
        layout.addWidget(self._agent_caption)
        layout.addWidget(self._agent_dropdown)
        layout.addWidget(self._running_agent_display)
        layout.addWidget(self._agent_color_note)
        layout.addWidget(self._start_button)
        layout.addWidget(self._pause_button)
        layout.addWidget(self._reset_button)
        layout.addWidget(self._playback_caption)
        layout.addWidget(self._playback_rate_dropdown)
        layout.addWidget(self._status_text)
        layout.addStretch(1)
        # The vaporizer setting sits with the run's controls, never on the
        # heading line beside "Model outputs", where it read as a modeled
        # concentration (`PL-M4WT`). It is in the same place whether one run
        # is shown or two.
        layout.addWidget(self._delivered_text)

        return row

    def build_notice(self) -> QWidget:
        """The banner for a halted run or a refused setting, placed above every value.

        A failed run's details sit under the banner (`FailureDetails`).
        """

        return self._halt_banner

    def build_readout_section(self) -> QWidget:
        """Return the substance heading with the interpretation line beside it, then the readouts.

        The heading says whose concentrations the seven panels under it show
        (`PL-TCD1`). The interpretation line sits on the same row, once,
        beside the values it qualifies (`PL-2K1R`). The agent's 1 MAC and the
        version-and-model badge close the same row (`PL-NWTM`). The vaporizer
        setting is on the transport row, away from the line that says the
        values are model outputs (`PL-M4WT`).
        """

        return self._readout_section

    def show_readings_of(self, other: RunView) -> tuple[QWidget, ...]:
        """Show `other`'s readouts in this run's panels, as one block for both runs.

        `docs/INTERFACE.md` § "Minimum displayed outputs" pairs two runs' values
        under one compartment name. So comparing them means reading one row
        rather than two (`PL-F2YS`). `other` keeps writing its own values, and
        only the place where they are drawn changes. The other run's own row
        is hidden, and this run's heading line states the other run's
        substance and 1 MAC. So nothing in the other run's readout section is
        left for the dashboard to show (`PL-QLZ5`).

        Args:
            other: The run being compared with this one.

        Returns:
            The widgets moved into this run's panels. Deleting them, as
            removing `other` does, takes them out again.
        """

        moved = self._readout_row.add_readings(other._readout_row)
        other._heading_shown_by = self

        return moved

    def _lay_out_readout_section(self) -> QWidget:
        """Build the section around this run's heading and readouts, once, for the constructor.

        Only the constructor calls this method. A second call would move the
        heading and readouts out of the section on screen (`PL-KZR1`).
        """

        section = QWidget()
        column = QVBoxLayout(section)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(READOUT_SECTION_SPACING)
        heading_row = QWidget()
        heading = QHBoxLayout(heading_row)
        heading.setContentsMargins(0, 0, 0, 0)
        heading.setSpacing(READOUT_HEADING_SPACING)
        self._heading_layout = heading
        heading.addWidget(self._compartment_substance_text)
        heading.addWidget(self._interpretation_text)
        heading.addStretch(1)
        heading.addWidget(self._one_mac_text)
        heading.addWidget(self._agent_header_badge)
        column.addWidget(heading_row)
        column.addWidget(self._readout_row)

        return section

    def build_control_record(self) -> QWidget:
        """This run's control-change panel, for the unconditional region.

        The record of what was changed during the run is unconditional
        (`docs/INTERFACE.md` § "Minimum displayed outputs"), so it is never
        placed in a surface a user can close (`PL-NWTM`).
        """

        return self._control_record_panel

    def unconditional_widgets(self) -> Mapping[UnconditionalValue, QWidget]:
        """The widget that draws each value of this run's unconditional set.

        `SimulationView` builds its unconditional region from this, and
        refuses a run whose set names a value this mapping lacks, so the
        declaration in `app/unconditional_set.py` is what decides what the
        region must hold (`PL-NWTM`). While another run's panels carry this
        run's readouts, that run's heading line draws this run's substance
        and 1 MAC, because the two runs share them (`PL-QLZ5`).

        Returns:
            One widget per value of `unconditional_set(INHALED_AGENT)`.
        """

        clock = self._readout_row.panels[_CLOCK_PANEL_INDEX]
        heading = self._heading_shown_by or self
        widgets: dict[UnconditionalValue, QWidget] = {
            UnconditionalValue.SIMULATED_TIME: clock.value_label,
            UnconditionalValue.PLAYBACK_RATE: self._playback_rate_text,
            UnconditionalValue.RUN_STATE: self._status_text,
            UnconditionalValue.HALT_REASON: self._notice_text,
            UnconditionalValue.ADMINISTERED_SUBSTANCE: heading._compartment_substance_text,
            UnconditionalValue.DELIVERED_CONCENTRATION: self._delivered_text,
            UnconditionalValue.ONE_MAC: heading._one_mac_text,
            UnconditionalValue.CONTROL_INPUT_RECORD: self._control_record_panel,
        }

        for panel, readout_panel in zip(self._readout_row.panels, READOUT_PANELS, strict=True):
            if not readout_panel.is_clock:
                widgets[compartment_value(readout_panel.compartment())] = panel.value_label

        return widgets

    def _lay_out_control_record(self) -> QWidget:
        """Build the control-change panel, once, for the constructor.

        Only the constructor calls this method. A second call would move the
        labels out of the panel on screen (`PL-N67T`).
        """

        timeline_panel_frame = panel_frame("controlTimelinePanel")
        timeline_column = QVBoxLayout(timeline_panel_frame)
        timeline_column.setContentsMargins(
            PANEL_PADDING, PANEL_PADDING, PANEL_PADDING, PANEL_PADDING
        )
        timeline_column.setSpacing(CONTROL_TIMELINE_ROW_SPACING)
        timeline_column.addWidget(self._control_timeline_heading_text)
        timeline_column.addWidget(self._control_timeline_summary_text)
        caption = LinesHeldLabel(CONTROL_TIMELINE_CAPTION)
        style_label(caption, color=MUTED, size_px=METRIC_QUALIFIER_SIZE, italic=True, wrap=True)
        timeline_column.addWidget(caption)
        # Only the entries scroll, inside this run's own panel. Each run's
        # heading and count then stay in view when two runs' records share
        # the column and one of them is long (`PL-HF1B`).
        self._control_timeline_entries = FittedScroll(
            (self._control_timeline_text,), RECORD_ENTRIES_LEAST_HEIGHT, CONTROL_TIMELINE_HEADING
        )
        self._control_timeline_entries.add_to(timeline_column)

        return timeline_panel_frame


def _widest_rendering_px(label: QLabel, parts: tuple[str, ...]) -> int:
    """Return the width, in pixels, of the widest of `parts` in `label`'s font.

    Each digit is measured as the font's widest digit. In a font whose
    digits differ in width, "10.0" can be wider than "12.0", so measuring
    the largest value alone would not bound every value below it.
    """

    label.ensurePolished()
    metrics = label.fontMetrics()
    widest_digit = max("0123456789", key=metrics.horizontalAdvance)

    return max(
        metrics.horizontalAdvance(
            "".join(widest_digit if character in "0123456789" else character for character in part)
        )
        for part in parts
    )
