"""The shared part of the dashboard, which every displayed run uses, in PySide6.

The dashboard is divided into a part that all runs share and a part for each
run (`PL-B9PY`). `SimulationView` is the shared part. It holds what two runs
cannot each have a copy of: the compartment selection, the Areas (resizable
panes) and the Views in them, the marks and the branch control. The marks and
the branch control are shown by Views. The dashboard holds what they show and
hands it to every View in each tick (`view_contract.CasePresentation`,
`PL-9YPR`). It also holds one `RunView` per run, and each `RunView` holds
everything else for its run. The layout adapter (`app/area_layout.py`) builds
the Views through the View registry, each from the View contract's context
(`app/view_contract.py`, `PL-TH35`). So this class names no View, except to
keep the concentration chart in view after a branch, and to ask whether a
branch control is on screen.

**The unconditional region is outside the splitters** (`PL-NWTM`). It holds
the values that must be on screen at all times. `docs/INTERFACE.md` § "Minimum
displayed outputs" requires them in every Workspace, and
`app/unconditional_set.py` declares which values they are. Each run's
transport row, its notice banner, its readouts and its control-change record
sit in a band across the top of the page. The use disclaimer sits in a line
across the foot of the page. A run is rejected when the band does not hold
every value that the run declares (`_place_run`). Under the band is the
Workspace tab strip, and under the strip are the Areas of the current
Workspace (`PL-2KXB`). The layout adapter draws the Areas from that
Workspace's layout model, so a user can drag the borders between them
(`PL-W9P6`). The Areas are the layout container. No widget in the band sits
inside an Area, so no split, join or close of an Area and no Workspace switch
can affect the band.

**The dashboard owns the Workspaces** (`PL-2KXB`). It holds the
`WorkspaceSet` and opens on its current Workspace. When the tab strip hands it
a set whose current Workspace differs from the drawn one, it switches the
Areas. A switch changes which Views are drawn and never touches a run
(`PL-WV9K` Q6). A Workspace pinned to a run draws that run alone, with the
run's name on the header of every Area that shows the runs. If the pinned run
is not open, each of those Areas says so in place of its View. The Views of the
case show the whole case whatever the pin (`PL-1D3Z`).

**One snapshot per run feeds every View, and then each run's own panel.**
`_refresh_view` reads one snapshot per run, and builds each run's
`RunPresentation` from it before anything is drawn. For each time window that
a View asks for, it assembles one `ChartFrame` through `app/chart_frame.py`.
Each chart has its own window (`PL-L59K`). `_refresh_view` hands each View the
frame for its window and the presentations of the displayed runs, and only
then has each run show its own presentation. So the readouts, the traces, the
panels in the Areas and the sentences beside them all show one instant of one
run (decision D2). Every claim in a caption comes from
`app/dashboard_frame.py`. This class formats nothing, and it decides nothing
that a user interprets.

**Every View is handed the runs when no frame is drawn, too** (`PL-RF2S`).
On a halt, and at once after a dial is dragged, the dashboard hands every View
a tick that carries no frame. The case's panels are values in every tick, so a
halt shows its restated marks and branch offer through the same call. Each
run's presentation in that tick is built from the run's controller's record,
and builds no compartment value (`RunView.presentation`). So a View shows a
halted run as the run's own panel shows it, drops a run that was removed while
frames fail, and shows the runs when a user chooses it while frames fail.

**Stepping and drawing run on separate timers** (decision D7). Each run's own
timer steps that run. This view's render timer draws, but only while a run is
running or a frame is owed, meaning a redraw is due. A frame is owed after a
coalesced slider change (`PL-R2YM`), after a change to the run set, or when a
run's record differs from what its view last wrote (`PL-X7D5`). A frame that
cannot be drawn halts every run, because an exception raised in the shared
drawing path cannot be attributed to any one run. No wall clock is read
anywhere.

**Every slot is wrapped in the halt gate** (`PL-HJKN`). Each method that Qt or
a View calls back, here and in `RunView`, is wrapped in `halt_gate` from
`app/halt_gate.py`. An exception raised inside one of this class's slots halts
every run, as a frame that cannot be drawn does, because these slots act on
the case. A test fails on a connected slot that is not wrapped in the gate.

**The legend follows the plot** (`PL-G3K7`). The legend's View hands it the
selection that a frame was assembled from, but only after the plot has drawn
that frame. So the legend's boxes name the curves on the plot, even when the
frame that a click asked for fails.

**Hover belongs to the chart** (decision D6). `qt_chart` shows its hover
readout whenever the pointer is over a drawn point, whether the run is running
or paused. The dashboard adds nothing to it.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, replace
from functools import partial
from time import perf_counter
from typing import Final

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QAccessible, QShowEvent
from PySide6.QtWidgets import (
    QAbstractButton,
    QBoxLayout,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from anesthesia_sim.app.area_layout import AreaLayout
from anesthesia_sim.app.bookmarks import BookmarkSet, BookmarkStandings
from anesthesia_sim.app.chart_frame import RunInput, assemble_chart_frame
from anesthesia_sim.app.chart_time_base import ChartWindow
from anesthesia_sim.app.compartment_selection import (
    INITIAL_COMPARTMENT_SELECTION,
    CompartmentSelection,
)
from anesthesia_sim.app.control_record import ControlInput
from anesthesia_sim.app.control_timeline import group_adjustments
from anesthesia_sim.app.controller import (
    BranchedCase,
    RemovedMark,
    RunSettings,
    SimulationController,
    SimulationSnapshot,
)
from anesthesia_sim.app.dashboard_frame import (
    FORK_NOTHING_SELECTED_TEXT,
    MAX_DISPLAYED_RUNS,
    RENDER_INTERVAL_S,
    TRUNK_RUN_INDEX,
    USE_DISCLAIMER_TEXT,
    WORKSPACE_PAGE_NAME,
    BookmarkPanel,
    BranchAtStake,
    CaseMarks,
    ComparedRuns,
    ForkOffer,
    ForkPoint,
    NewCaseQuestion,
    branch_at_stake,
    case_marks,
    comparing_fork_lock_text,
    displayed_run_count,
    fork_offer,
    input_frame_wait_ms,
    kept_fork_selection,
    pinned_run_label,
    refused_branch_notice,
    refused_setting_notice,
    run_label,
    stated_mark,
    trunk_reset_question,
)
from anesthesia_sim.app.formatting import AgentAmountUnit, ChartCeiling
from anesthesia_sim.app.halt_gate import halt_gate
from anesthesia_sim.app.pinned_heading import HeadingScroll, pin_on_scroll, scroll_clear_into_view
from anesthesia_sim.app.preferences import (
    AgentPrice,
    LoadedPreferences,
    Preferences,
    PreferencesFileError,
    PreferencesStore,
    refusals_notice,
    unsaved_preferences_notice,
)
from anesthesia_sim.app.qt_widgets import (
    ClauseWrappingLabel,
    DialInput,
    FocusRing,
    MarkButton,
    MarkEntry,
    MarkRefusal,
    MarkUndo,
    announce,
    styled_label,
)
from anesthesia_sim.app.run_presentation import (
    KeptFrames,
    kept_frames,
    kept_frames_match,
    kept_on_a_halt,
    shown_drawn,
    shown_without_a_frame,
)
from anesthesia_sim.app.run_series import RecordedQuantity
from anesthesia_sim.app.run_view import RunView, log_failure
from anesthesia_sim.app.stylesheets import page_stylesheet, scroll_area_stylesheet
from anesthesia_sim.app.theme import PAGE_PADDING, PAGE_SPACING, WARNING
from anesthesia_sim.app.unconditional_set import INHALED_AGENT, unconditional_set, window_region
from anesthesia_sim.app.view_contract import (
    BranchPresentation,
    CasePresentation,
    MarksPresentation,
    PreferencesInForce,
    ViewRequests,
    ViewScope,
)
from anesthesia_sim.app.views import BranchView, ConcentrationView, ParameterControlsView
from anesthesia_sim.app.workspace_tabs import WorkspaceTabs
from anesthesia_sim.core.exceptions import SimulationConfigurationError
from anesthesia_sim.core.units import MILLISECONDS_PER_SECOND
from anesthesia_sim.layout.model import MAIN_WINDOW
from anesthesia_sim.layout.run_identity import RunId, RunIdentities
from anesthesia_sim.layout.shipped import shipped_workspaces
from anesthesia_sim.layout.store import WorkspaceStore
from anesthesia_sim.layout.workspace import PinnedRunAbsent, WorkspaceSet

#: The fractions of the unconditional region's width that the run rows and
#: the control-change records take. They match the shares that the charts and
#: the accounting sidebar had before the dashboard opened on the shipped
#: Workspaces, and that split is the width `PL-J8K2` Q3 gave the records. In a
#: window 1366 px wide, the run rows' share of 0.82 leaves room for all seven
#: panels in one run's readout row (`PL-F2YS`). A box layout's stretch factor
#: is a whole number, so each share is given in hundredths.
_RUN_ROWS_STRETCH: Final = 82
_RECORD_COLUMN_STRETCH: Final = 18

#: The object names that the stylesheets use to style the page and the case's controls.
_PAGE_NAME: Final = "dashboardPage"
# The scrolling part of the page, between the region and the disclaimer.
_MIDDLE_NAME: Final = "dashboardMiddle"
_REGION_NAME: Final = "unconditionalRegion"
_RECORD_COLUMN_NAME: Final = "controlRecordColumn"


def _within(widget: QWidget, ancestor: QWidget) -> bool:
    """Whether `ancestor` is `widget` or one of the widgets it sits inside."""

    current: QWidget | None = widget

    while current is not None:
        if current is ancestor:
            return True

        current = current.parentWidget()

    return False


@dataclass(frozen=True, slots=True)
class InterfaceText:
    """One string the dashboard holds, and whether a user can see it now (`PL-904Y`).

    Attributes:
        text: The string.
        visible: Whether a user can see it now. A string only a screen
            reader is told is never visible.
        spoken_as: For a string only a screen reader is told, which of the
            widget's texts it is and what kind of widget says it, such as
            "Description of ConcentrationChart" (`PL-96MX`). It is `None` for
            a string the screen shows.
    """

    text: str
    visible: bool
    spoken_as: str | None = None


def _seen_by_reader(widget: QWidget) -> bool:
    """Whether a user can see `widget` now, setting scrolling aside.

    The widget and every widget it sits inside are shown, its window is shown
    and not minimized, and it has an area to draw in. A widget scrolled out
    of view still counts as seen, because the user reaches it by scrolling
    without opening, choosing or switching anything. A View that no Area
    draws has no shown window, so it is not seen.
    """

    return (
        widget.isVisible()
        and not widget.window().isMinimized()
        and widget.width() > 0
        and widget.height() > 0
    )


def _widget_text(widget: QWidget) -> Iterator[InterfaceText]:
    """The strings `widget` draws itself, not those of the widgets inside it."""

    seen = _seen_by_reader(widget)

    if isinstance(widget, QDialog):
        yield InterfaceText(widget.windowTitle(), seen)

    if isinstance(widget, ClauseWrappingLabel):
        yield InterfaceText(widget.words(), seen)
    elif isinstance(widget, QLabel | QAbstractButton):
        yield InterfaceText(widget.text(), seen)

    if isinstance(widget, QComboBox):
        current = widget.currentIndex()

        for index in range(widget.count()):
            yield InterfaceText(widget.itemText(index), seen and index == current)
    elif isinstance(widget, QSpinBox | QDoubleSpinBox):
        # The unit beside an entered value, such as " ×MAC" on a MAC
        # target's height, is drawn in the field.
        for text in (widget.prefix(), widget.suffix()):
            if text:
                yield InterfaceText(text, seen)
    elif isinstance(widget, QLineEdit) and widget.placeholderText():
        yield InterfaceText(widget.placeholderText(), seen and not widget.text())


#: How `_spoken_text` names each of the two texts it reads.
_SPOKEN_TEXT_KINDS: Final = (
    (QAccessible.Text.Name, "Name"),
    (QAccessible.Text.Description, "Description"),
)


def _spoken_text(widget: QWidget) -> Iterator[InterfaceText]:
    """The name and the description a screen reader is told for `widget`, line by line.

    A screen reader reads both from the widget's accessible interface. Qt
    writes them from the accessible name and description set on the widget,
    from its tool tip or from the label it is named by. A chart or a diagram
    writes them from what it last drew (`qt_widgets.DescribedGraphic`). A text
    that the widget itself shows, or its window title, is left out, because
    `_widget_text` already yields it. A description of several lines yields
    one string for each line.

    None of these strings counts as seen, because a screen reader says them
    and the screen does not show them. Each carries which text it is and the
    kind of widget that says it (`InterfaceText.spoken_as`). So a line that a
    chart's description drops still differs from the approved list where the
    screen, or another kind of widget, says the same words (`PL-96MX`).
    """

    shown = {widget.windowTitle(), *(text.text for text in _widget_text(widget))}

    if isinstance(widget, QLabel | QAbstractButton):
        shown.add(widget.text())

    node = QAccessible.queryAccessibleInterface(widget)

    if node is None:
        return

    for kind, label in _SPOKEN_TEXT_KINDS:
        spoken = node.text(kind)

        if spoken not in shown:
            for line in spoken.splitlines():
                yield InterfaceText(line, False, f"{label} of {type(widget).__name__}")


#: The Qt property that `SimulationView._order_focus` sets on each widget it
#: places in Tab's order, so that a widget built since can be told apart.
_TAB_ORDERED: Final = "placedInTabOrder"


def _focusable_widgets(window: QWidget) -> list[QWidget]:
    """Return each widget under `window` that Tab can reach, in the widget tree's order.

    The tree holds each widget's children in the order in which they were
    placed in it, and a layout places them in the order it lays them out. A
    View that builds a widget again moves it back to its drawn place in the
    tree (`_RunWidgets.follow`). Hidden and disabled widgets are included,
    because they keep their place in the order and Tab skips them only while
    they cannot take the focus. A widget inside a window of its own, such as
    a selector's list of choices, is left out, because Tab does not move
    between windows.

    The list comes from `findChildren`, which returns the widgets in the
    tree's order.
    """

    return [
        widget
        for widget in window.findChildren(QWidget)
        if widget.focusPolicy() & Qt.FocusPolicy.TabFocus and widget.window() is window.window()
    ]


def _spaced_column(widget: QWidget, spacing: int) -> QVBoxLayout:
    """A vertical layout on `widget` with no margins and the given spacing."""

    column = QVBoxLayout(widget)
    column.setContentsMargins(0, 0, 0, 0)
    column.setSpacing(spacing)

    return column


def _holder(
    layout: QBoxLayout, widgets: Sequence[QWidget], *, before_stretch: bool = False
) -> QWidget:
    """Wrap one run's widgets for a shared layout, so that they can be taken out again.

    The run's widgets go into a holder rather than straight into the layout,
    because the dashboard's run set changes while the dashboard is alive. A
    run added after construction has to land in the same place in each of
    these layouts that it would have had at construction. A run taken off has
    to leave nothing behind. With one holder per run per layout, each of
    those is a single insertion or a single deletion. The holder's own layout
    has no margins, so the holder itself is invisible.

    Args:
        layout: The shared layout to add the holder to.
        widgets: This run's widgets for that layout, in order.
        before_stretch: True where the layout ends in a stretch and the run's
            widgets must stay in front of it, as in the record column.

    Returns:
        The holder, already placed.
    """

    holder = QWidget()
    # The holder's own spacing is the shared layout's, so a run whose widgets
    # sit inside one is laid out exactly as it would have been laid out
    # directly: a run's panels keep the gap the column gives them.
    column = _spaced_column(holder, layout.spacing())

    for widget in widgets:
        column.addWidget(widget)

    if before_stretch:
        layout.insertWidget(layout.count() - 1, holder)
    else:
        layout.addWidget(holder)

    return holder


class _RecordColumn(QWidget):
    """The column of control-change records, as tall as the run rows beside it.

    Each run's list of changes scrolls inside its own panel and gives up
    height before that panel's heading and count of changes do. So every
    run's heading and count stay in view, however long another run's list
    grows (`PL-HF1B`). The column asks for no more height than those parts
    need. Asked for its wrapped text's height instead, it would make the
    region as tall as every list in it, and push the Areas down.
    """

    def hasHeightForWidth(self) -> bool:  # Qt spells this in camelCase.
        """The column's height follows the run rows, never the width of its text."""

        return False

    def sizeHint(self) -> QSize:  # Qt spells this in camelCase.
        """The records' width, and the least height that shows every heading and count."""

        return QSize(super().sizeHint().width(), self.minimumSizeHint().height())


@dataclass(frozen=True, slots=True)
class _MarkRemoval:
    """One removal of a mark from every displayed run, kept so that an Undo can reverse it.

    Attributes:
        button: The kind of Remove button pressed, which names the list.
        removed: Each run's record of the mark it removed, in drawing order.
        controllers: The runs the mark was removed from, in the same order.
        marks_after: The case's marks just after the removal. An Undo is
            offered only while the marks are still these, so that it never
            reverses one edit on top of another that came after it.
    """

    button: MarkButton
    removed: tuple[RemovedMark, ...]
    controllers: tuple[SimulationController, ...]
    marks_after: BookmarkSet


@dataclass(frozen=True, slots=True)
class _RunSlots:
    """Where one displayed run's widgets sit among the layouts that every run shares.

    A run's setting controls are not among them. The `parameter_controls`
    View builds them, in whichever Areas show it (`PL-TH35`, `PL-2KXB`).

    Attributes:
        placed: Every widget that this run put into a shared layout. For any
            run after the first, it also holds the readings that the run put
            into the first run's readout panels. Removing the run means
            deleting these widgets.
    """

    placed: tuple[QWidget, ...]


def _chart_ceiling_kept_by(preferences: Preferences) -> tuple[ChartCeiling, bool]:
    """Return the axis top that `preferences` hold, and whether they hold no refused top.

    A launch opens at that top when these preferences are the ones in the
    file. A refused top in the file is named again at the next launch, so the
    pair differs from the one a user's pick leaves (`PL-GWSY`).
    """

    return preferences.chart_ceiling, preferences.refused_chart_ceiling is None


class SimulationView(QWidget):
    """The dashboard over one or two runs on one agent.

    Attributes:
        presented_frames: How many frames `_refresh_view` has drawn. The
            tests count this number where they counted the Flet build's page
            updates. It is also the count that the coalescing rule (`PL-R2YM`)
            limits.
    """

    compartment_selection_changed = Signal(object)
    """Emitted with the selection a frame was assembled from, once every View has drawn it.

    It is not emitted when the selection is set, whether by a user's request
    or by a change to the run set. When it was emitted at that point, a frame
    that then failed left the legend naming curves that the plot was not
    drawing (`PL-G3K7`). Every View is handed the same selection in its
    `ViewTick`. A legend outside the Areas connects to this signal, so a
    legend that has been closed simply stops receiving it (`PL-VN6M`).
    """

    def __init__(
        self,
        controllers: Sequence[SimulationController],
        parent: QWidget | None = None,
        *,
        case: BranchedCase | None = None,
        run_identities: RunIdentities | None = None,
        workspaces: WorkspaceSet | None = None,
        store: WorkspaceStore | None = None,
        notice: str | None = None,
        preferences: LoadedPreferences | None = None,
        preferences_store: PreferencesStore | None = None,
    ) -> None:
        """Build the dashboard with one `RunView` for each of `controllers`, and draw nothing yet.

        The dashboard is first presented after `show()`, once the layout has
        settled, because a frame is assembled from the plot's laid-out width.
        `main.py` calls `present(False)` after the window is shown.

        Args:
            controllers: The runs, in drawing order. The first is the
                reference run for the MAC ruler and the clinical references.
            parent: The Qt parent.
            case: The case whose trunk is the first run, if there is one. The
                branch control offers instants from this case and takes
                branches through it. Without a case the branch control is not
                shown. A dashboard given controllers that belong to no case
                has nothing to branch, and a control that could only refuse
                would present itself as working. When a case is given, it must
                be the case rooted in `controllers[0]`. Two runs drawn on one
                axis claim to be one patient under two managements. A case
                with some other trunk would attach that claim to the wrong run.
            run_identities: The source from which each placed run takes its
                identity. A test passes its own to pin a run by an identity it
                knows.
            workspaces: The Workspaces the tab strip offers, opened on the
                current one. By default, the shipped Workspaces.
            store: The store `workspaces` was loaded from, which the Layout
                menu's "Save as default" writes to. Without one, that entry
                is shown unavailable, so a test never writes a file.
            notice: What the user is told about how `workspaces` was
                loaded, shown under the tab strip, or `None`.
            preferences: What `preferences_store` loaded: the user's
                preferences, whether they may be saved, and the notice about
                them. By default, the default preferences, with no notice.
            preferences_store: The store `preferences` was loaded from, which
                a change of preference is saved to (`PL-B396`). Without one,
                a change lasts for the session, so a test never writes a file.

        Raises:
            ValueError: If no run is given, if more than
                `MAX_DISPLAYED_RUNS` are, if the runs are not all on one
                agent, or if `case` is not rooted in the first of them. The
                runs must share one agent because one ×MAC ruler, one
                MAC-awake band and one 1 MAC line are drawn across the chart
                that every run shares. All three are the agent's own published
                values. With two agents on one axis, one run's traces would be
                read against the other agent's divisor. That is a correct
                number under the wrong label, which `CLAUDE.md`'s
                safety-critical standard treats as a failure of the value.
        """

        displayed_run_count(len(controllers))

        agent_ids = {controller.snapshot().agent_id for controller in controllers}

        if len(agent_ids) > 1:
            raise ValueError(
                "every displayed run must be on the same agent, because they share one MAC "
                f"axis and one set of clinical references; given {', '.join(sorted(agent_ids))}"
            )

        if case is not None and case.trunk is not controllers[0]:
            raise ValueError(
                "a dashboard's case must be the one rooted in its first run, which is the "
                "trunk every branch of it is taken from"
            )

        super().__init__(parent)
        self._case = case
        # The one source from which every run this dashboard places takes its
        # identity. So no number is given out twice in the session, and a
        # dropped branch's number is never reused for a later branch (`PL-7Z84`).
        self._run_identities = RunIdentities() if run_identities is None else run_identities
        # The user's Workspaces, including the current one that the Areas
        # draw. Here the current Workspace's layout and View states are the
        # ones it had when it was last drawn. The `workspaces` property reads
        # the live ones from the Areas (`PL-2KXB`).
        self._workspaces = shipped_workspaces() if workspaces is None else workspaces
        # The store that "Save as default" writes to, and what the user is
        # told about the load. Both are handed to the tab strip when it is
        # built (`PL-DWHG`).
        self._store = store
        self._notice = notice
        # These hold the user's preferences, which every View is shown on each
        # tick, the store that a change is saved to, and the notice the user is
        # shown about them. The dashboard owns them, as it owns the compartment
        # selection, so two agent cost Views can never show two units (`PL-B396`).
        loaded = (
            LoadedPreferences(Preferences(), writable=False, notice=None)
            if preferences is None
            else preferences
        )
        self._preferences = loaded.preferences
        self._preferences_notice = loaded.notice
        self._preferences_store = preferences_store
        # The axis top that the next launch will open at, and whether the file
        # holds no refused top: the one loaded, and then the one last saved, or
        # the one in the file when a save fails.
        # While the top in force differs from it and the notice says why,
        # every chart and schematic says the top could not be saved
        # (`PL-GWSY`). A top picked and then picked back is the kept one, so
        # nothing is said about it.
        self._kept_chart_ceiling = _chart_ceiling_kept_by(loaded.preferences)
        # Whether the launch could not use the preferences file, so a top saved
        # in it is not in force. Every chart and schematic says that too.
        self._preferences_file_unused = preferences_store is not None and not loaded.writable
        self._runs: tuple[RunView, ...] = ()
        self._slots: tuple[_RunSlots, ...] = ()
        # Why the branch last asked for was not taken, or None. It is kept
        # across ticks for the same reason as `RunView._rejected_setting_notice`.
        # A refusal written into the panel and then overwritten by the next
        # render tick would be gone before a user could read it.
        self._fork_refusal: str | None = None
        # The compartments that both runs are drawn with. This view owns the
        # selection and hands it to the legend and to every frame. So neither
        # reads it back from the other, and closing the legend loses nothing
        # (`PL-VN6M`).
        self._compartment_selection = INITIAL_COMPARTMENT_SELECTION
        self._render_pending = False
        # How many runs the last attempted frame was drawn over. `render_tick`
        # draws when the run set has changed since then (`PL-0LG6`).
        self._drawn_run_count = 0
        # The Views the last frame was attempted for, and whether it failed
        # before every View had drawn it. A View owes a frame only while it
        # has not been offered one, so a frame that failed for these Views is
        # not retried every tick.
        self._offered_views: tuple[QWidget, ...] = ()
        self._frame_failed = False
        # The frames the Views last drew, and the runs and cases they belong
        # to, or None before the first frame. A tick that draws no frame keeps
        # or withholds them (`run_presentation.shown_without_a_frame`).
        self._kept_frames: KeptFrames | None = None
        self.presented_frames = 0
        # Whether the page is keeping the concentration chart in view. It does
        # so from the moment a branch is taken until the user scrolls the
        # page themselves (`_keep_chart_in_view`, `PL-562Z`).
        self._chart_view_owed = False
        # Whether `_halt_every_run` is running. A slot that the halt's own frame
        # sets off, and that raises, must not start the halt again (`PL-HJKN`).
        self._halting_every_run = False

        # The marks belong to the *case* and not to any one run. That is why
        # they are built here beside the Areas rather than in `RunView`
        # (`docs/ARCHITECTURE.md` § "Where new code belongs": a control shared
        # between runs must not be duplicated into each). Every run holds its
        # own copy of the marks, and this code is the only thing that writes
        # them, so the copies stay equal by construction. The arrangement exists
        # to make one failure impossible: two runs compared at two different
        # heights because a user typed one of them twice.
        #
        # A bookmarks View shows the marks and the editor that changes them.
        # `_marks_shown` holds the lists that every tick hands each such View,
        # or None where the lists are withdrawn (`PL-9YPR`). The editor's
        # entry, its refusal and the bound on its height control are kept here
        # rather than in a View, so every copy shows the same and a copy built
        # later shows them too (`PL-CHX0`).
        self._marks_shown: BookmarkPanel | None = None
        self._mark_entry: MarkEntry | None = None
        self._mark_refusal: MarkRefusal | None = None
        self._reachable_height_mac: float | None = None
        # The removals that Undo can reverse, the latest last (`PL-5GX4`).
        # Each was made on top of the one before it, so undoing the latest
        # leaves the marks as the one before it left them.
        self._removals: list[_MarkRemoval] = []

        # The offer that every branch View shows, and the selected point. The
        # dashboard keeps them for the same reason that it keeps the marks.
        # Both offer instants of the *case*, so neither belongs inside a
        # `RunView`. The selected point is kept here and not in a View, so
        # that it outlives every copy of the control (`kept_fork_selection`).
        self._fork_offer_shown: ForkOffer | None = None
        self._fork_selection: ForkPoint | None = None

        # Whether Tab's order must be set again before the next draw ends
        # (`_order_focus`).
        self._focus_order_owed = True
        self._build_page()

        for controller in controllers:
            self._place_run(controller)

        # The order is set before the window is first shown. The first draw
        # sets it again, once each View has built its rows, and the first show
        # gives the first run's first control the focus (`showEvent`).
        self._order_focus()
        self._focus_given = False

        self._render_timer = QTimer(self)
        self._render_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._render_timer.setInterval(round(RENDER_INTERVAL_S * MILLISECONDS_PER_SECOND))
        self._render_timer.timeout.connect(self.render_tick)
        # Runs from the end of a dial input's frame until the next may draw
        # (`input_frame_wait_ms`). An input in that time leaves its frame to
        # the timer's end (`present_input`, `PL-NKFD`).
        self._input_frame_timer = QTimer(self)
        self._input_frame_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._input_frame_timer.setSingleShot(True)
        self._input_frame_timer.timeout.connect(self.input_frame_due)

    @property
    def runs(self) -> tuple[RunView, ...]:
        """The displayed runs, in the order given."""

        return self._runs

    @property
    def case(self) -> BranchedCase | None:
        """The case being displayed, or None where the dashboard was handed loose runs.

        Its trunk is always `runs[0]`'s controller. It is replaced rather
        than mutated when the trunk starts over, so a reader of this
        property holds the case the dashboard is showing rather than one it
        used to show.
        """

        return self._case

    @property
    def compartment_selection(self) -> CompartmentSelection:
        """The compartments the chart draws, which the legend shows and asks to change."""

        return self._compartment_selection

    # -------------------------------------------------------------- layout

    def _build_page(self) -> None:
        """Lay the dashboard out from top to bottom, with only its middle scrolling.

        The unconditional region comes first and stays at the top of the window.
        It holds the values that no Workspace may remove. The use disclaimer is the
        last line and stays at the foot of the window. Everything between them
        scrolls when the window is too short to show it all. So no window height
        and no amount of scrolling can move the region or the disclaimer out of
        view (`PL-NNML`).

        For each run, the region holds the transport row, the notice banner and
        the readouts. Every run's record of control changes sits in a column to
        their right (`PL-J8K2` Q1 and Q3). The notice banners sit under the
        transport rows and above every displayed value. So a user sees a halted
        run's notice before the values that the notice explains.

        Under the region comes the Workspace tab strip, directly above the Areas
        that it switches (`PL-QW1Z` Q1). Then come the Areas, which take the spare
        height. `app/area_layout.py` draws the Areas from the current Workspace's
        layout. It builds each Area's View through the View registry, from the
        state that the Workspace keeps for that Area (`PL-TH35`). This is how a
        user can drag the borders between the Areas and choose any View for any
        Area. The case's controls, the marks and the branch control are Views in
        those Areas (`PL-9YPR`). The use disclaimer follows the Areas, outside the
        scrolling part.

        This method places no run. Instead, it keeps every layout that a run adds
        widgets to. `_place_run` then fills those layouts in the same order, both
        at construction and when a user takes a branch. A page laid out for
        the set of runs it was first built with could not gain a run without
        being rebuilt.
        """

        page = QWidget()
        page.setObjectName(_PAGE_NAME)
        page.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        page.setStyleSheet(page_stylesheet(_PAGE_NAME))
        column = QVBoxLayout(page)
        column.setContentsMargins(PAGE_PADDING, PAGE_PADDING, PAGE_PADDING, PAGE_PADDING)
        column.setSpacing(PAGE_SPACING)

        column.addWidget(self._build_unconditional_region())

        # The part between the region and the disclaimer, which scrolls.
        middle = QWidget()
        middle.setObjectName(_MIDDLE_NAME)
        middle.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        middle.setStyleSheet(page_stylesheet(_MIDDLE_NAME))
        # The Workspace tab strip and the Areas sit together, with no spacing
        # between them, so the strip reads as the Areas' own.
        middle_column = _spaced_column(middle, 0)

        self._tabs = WorkspaceTabs(
            self._workspaces,
            self._change_workspaces,
            self._open_runs,
            session=self._run_identities.session,
            live=lambda: self.workspaces,
            store=self._store,
            notice=self._notice,
        )
        requests = ViewRequests(
            frame=self._handle_frame_request,
            compartment=self._handle_compartment_request,
            agent_cost_unit=self._handle_agent_cost_unit_request,
            chart_ceiling=self._handle_chart_ceiling_request,
            agent_price=self._handle_agent_price_request,
            refused_entries_discard=self._handle_refused_entries_discard_request,
            adjustment_start=self._handle_adjustment_start_request,
            setting=self._handle_setting_request,
            preview=self._handle_preview_request,
            preview_end=self._handle_preview_end_request,
            typed_setting_refused=self._handle_typed_setting_refusal,
            mark_entry=self._handle_mark_entry_request,
            mark_edit=self._handle_mark_edit_request,
            mark_remove=self._handle_mark_remove_request,
            mark_undo=self._handle_mark_undo_request,
            branch_point=self._handle_branch_point_request,
            branch=self._handle_fork,
            branch_here=self._handle_here_fork,
        )
        current = self._workspaces.current
        self._areas = AreaLayout(current.layout, requests, states=current.view_state)
        self._areas.gestures_ended.connect(self._let_go_of_held_dials)
        self._areas.views_changed.connect(self._owe_focus_order)
        self._areas.views_changed.connect(partial(self.present, False))
        middle_column.addWidget(self._tabs)
        middle_column.addWidget(self._areas, 1)

        scroll = HeadingScroll()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet(scroll_area_stylesheet())
        scroll.setWidget(middle)
        scroll.setAccessibleName(WORKSPACE_PAGE_NAME)
        FocusRing(scroll)
        # `actionTriggered` fires when the user scrolls with the wheel, the
        # keys or the bar. It does not fire for a scroll that this view makes.
        # So this signal tells the view to stop keeping the chart in view.
        scroll.verticalScrollBar().actionTriggered.connect(self._release_chart_view)
        # The page's height changes with each pass of layout that moves the
        # chart, so the bar's range changing is when to follow it.
        scroll.verticalScrollBar().rangeChanged.connect(self._follow_chart)
        # A page scroll moves every Area, and with it the part of each View
        # in view, so each heading that stays in view moves with it (`PL-3NGZ`).
        # So does a change of the page's scroll range, such as a taller
        # window, which can bring an Area into view with no scroll (`PL-H55Q`).
        pin_on_scroll(scroll)
        self._page_scroll = scroll
        column.addWidget(scroll, 1)
        column.addWidget(styled_label(USE_DISCLAIMER_TEXT, color=WARNING, bold=True, wrap=True))
        outer = _spaced_column(self, 0)
        outer.addWidget(page)

    def _build_unconditional_region(self) -> QWidget:
        """Build the band that holds every run's unconditional values, with no runs in it yet.

        The band's left column stacks every run's transport row, then every
        notice banner, then the first run's readout section. A later run's
        readouts join the first run's panels (`RunView.show_readings_of`).
        Each run's vaporizer setting sits on its own transport row
        (`PL-M4WT`), and the first run's heading states the values the runs
        share. So a later run's readout section is not shown (`PL-QLZ5`).
        The band's right column holds every run's control-change record.
        That column scrolls within itself, so a long record never makes the
        band taller than the rows beside it (`PL-J8K2` Q3). The two
        columns split the band's width in the same shares as the charts and
        the sidebar split the Areas' width. So one run's seven readouts stand
        in one row in a 1366 px window (`PL-F2YS`). Nothing new is drawn
        around the region (`PL-J8K2` Q4).

        Returns:
            The region. `unconditional_region` gives access to this widget.
        """

        region = QWidget()
        region.setObjectName(_REGION_NAME)
        row = QHBoxLayout(region)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(PAGE_SPACING)

        run_rows = QWidget()
        run_column = _spaced_column(run_rows, PAGE_SPACING)

        transport_rows = QWidget()
        self._transport_column = _spaced_column(transport_rows, PAGE_SPACING)
        run_column.addWidget(transport_rows)

        # Each run's notice banner goes straight into the run column, between
        # the transport rows and the readouts, rather than into a column and a
        # holder of its own. A layout gives a hidden widget no height and no
        # spacing. So a banner with nothing to say takes no room, and a shown
        # banner sits in the same place whichever run it belongs to (`PL-T91K`).
        self._run_column = run_column

        readouts = QWidget()
        self._readout_column = _spaced_column(readouts, PAGE_SPACING)
        run_column.addWidget(readouts)
        self._readout_rows = readouts

        records = _RecordColumn()
        records.setObjectName(_RECORD_COLUMN_NAME)
        records.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        records.setStyleSheet(page_stylesheet(_RECORD_COLUMN_NAME))
        self._record_column = _spaced_column(records, PAGE_SPACING)
        self._record_column.addStretch(1)

        # The run rows keep their own height at the top of the band. Where the
        # records beside them need more height, the band is that tall, and the
        # rest of the run rows' side stays empty rather than stretching each
        # run's line (`PL-HF1B`). The top alignment is what holds them to
        # their own height. Their own height is the one their width needs: a
        # heading line that wraps at a narrow window makes the rows taller.
        # A height cap at the rows' preferred height reads that height as if
        # nothing wrapped, and so pressed the readout panels into less than
        # their height and cut off the foot of each value (`PL-2DMD`).
        row.addWidget(run_rows, _RUN_ROWS_STRETCH, Qt.AlignmentFlag.AlignTop)
        row.addWidget(records, _RECORD_COLUMN_STRETCH)
        self._unconditional_region = region
        self._run_rows = run_rows
        self._records = records

        return region

    @property
    def unconditional_region(self) -> QWidget:
        """The band holding every run's unconditional values, outside every splitter."""

        return self._unconditional_region

    @property
    def layout_container(self) -> AreaLayout:
        """The Areas, which are the widget tree that the adapter draws from the layout model.

        No unconditional value may sit inside this widget. A user can resize,
        replace and close what is in it (`PL-W9P6`, `PL-2KXB`). Its `model` is
        the layout drawn now, after every drag the user has made.
        """

        return self._areas

    @property
    def tab_strip(self) -> WorkspaceTabs:
        """The Workspace tab strip above the Areas."""

        return self._tabs

    @property
    def workspaces(self) -> WorkspaceSet:
        """The user's Workspaces, with the current one as the Areas draw it now.

        The current Workspace carries the layout after every drag and the
        state of every View drawn. So when the user duplicates, leaves or
        saves a Workspace, the result matches what the user sees
        (`PL-2KXB`).
        """

        current = self._workspaces.current
        drawn = replace(current, layout=self._areas.model, view_state=self._areas.view_states())

        return self._workspaces.replace(self._workspaces.active, drawn)

    def _open_runs(self) -> tuple[RunId, ...]:
        """The identities of the runs open now, in drawing order."""

        return tuple(run.run_id for run in self._runs)

    @halt_gate
    def _change_workspaces(self, workspaces: WorkspaceSet) -> None:
        """Take the tab strip's new set, and switch the Areas if its current Workspace differs.

        A switch draws the incoming Workspace's layout, builds each View from
        the state the Workspace kept for it, and leaves every run as it was
        (`PL-WV9K` Q6). Some changes keep the current Workspace's layout and
        Views, such as a rename or a pin. Such a change keeps the drawn Views
        and only draws a new frame, because a pin changes which runs the Views
        show. So does a switch to a copy that still matches the Workspace it
        was made from. A drag on the Areas and a held dial both end in every
        case, before the set changes, so that no gesture goes on in a
        Workspace other than the one it began in (`AreaLayout.end_gestures`).
        """

        self._areas.end_gestures()
        drawn = self.workspaces.current
        current = workspaces.current
        self._workspaces = workspaces

        if (current.layout, current.view_state) != (drawn.layout, drawn.view_state):
            self._areas.load(current.layout, current.view_state)
        else:
            self.present(False)

        self._tabs.show_set(workspaces)
        self._owe_focus_order()
        self._order_focus_if_owed()

    # ------------------------------------------------------------ Tab's order

    def _owe_focus_order(self) -> None:
        """Mark Tab's order as stale, so that the next draw sets it again."""

        self._focus_order_owed = True

    def _order_focus_if_owed(self) -> None:
        """Set Tab's order where something has changed which widgets the dashboard holds.

        Three changes mark the order as stale: a run placed, a Workspace
        change and a View replaced (`_owe_focus_order`). A View can also build
        a control on any later draw, such as a run's dials built again after
        a halt in which they could not be built. Qt puts a newly built widget
        at the end of the window's focus chain, so that control would be
        reached after every Area and border. So the widgets themselves are
        read too: `_order_focus` marks each widget it places, and a focusable
        widget without the mark was built since (`PL-81YL`). The mark is a
        property of the Qt object, so a widget built where a deleted one stood
        in memory does not carry it.
        """

        if self._focus_order_owed or any(
            widget.property(_TAB_ORDERED) is None for widget in _focusable_widgets(self)
        ):
            self._focus_order_owed = False
            self._order_focus()

    def _order_focus(self) -> None:
        """Set the order in which Tab reaches the dashboard's controls to its reading order.

        Qt's own order follows the order in which the widgets were built. So
        Tab reached the control-change record and the Workspace tabs before
        Start, and reached the parameter dials about twenty stops after the
        Parameters Area's chooser, because each View builds its rows at its
        first draw (`PL-B45W`). WCAG 2.2 Success Criterion 2.4.3, Focus Order,
        asks for an order that preserves meaning and operability.

        The order is the region above the Areas, from the left: each run's
        transport row and readouts, then the record of control changes. Then
        the Workspace tabs and "+", then each Area in reading order with its
        View chooser followed by its View's controls (`AreaLayout.focus_order`).
        The Area borders and the page's scroll area come last. Within each
        part, widgets come in the order the widget tree holds them
        (`_focusable_widgets`).
        """

        chain = _focusable_widgets(self)
        placed = [
            *[widget for widget in chain if self._run_rows.isAncestorOf(widget)],
            *[widget for widget in chain if self._records.isAncestorOf(widget)],
            *self._tabs.focus_order(),
            *self._areas.focus_order(chain),
        ]
        order = [*placed, *[widget for widget in chain if widget not in placed]]

        for before, after in zip(order, order[1:], strict=False):
            QWidget.setTabOrder(before, after)

        for widget in order:
            widget.setProperty(_TAB_ORDERED, True)

    def showEvent(self, event: QShowEvent) -> None:
        """Give the first run's first control the focus when the dashboard is first shown.

        The focus is given here and not when the dashboard is built, because
        `main()` builds the dashboard as a window of its own and then moves it
        into the main window. Qt forgets a widget's focus when the widget moves
        to another window, so a focus given while building was lost
        (`PL-B45W`).
        """

        super().showEvent(event)

        if not self._focus_given:
            self._focus_given = True
            self._focus_first_control()

    def _focus_first_control(self) -> None:
        """Give the first run's first control the focus that a new window starts with.

        Without this, Qt gave the focus to the record of control changes,
        whatever the order. Qt cannot place the dashboard itself in the order,
        because the dashboard takes no focus. Qt's guide to keyboard focus
        says to call `setFocus` on the widget where the focus should start
        (https://doc.qt.io/qt-6/focus.html). Qt gives that widget the focus
        when its window becomes active.
        """

        first = next(
            widget
            for widget in _focusable_widgets(self)
            if self._run_rows.isAncestorOf(widget) and not widget.isHidden()
        )
        first.setFocus(Qt.FocusReason.OtherFocusReason)

    # ------------------------------------------------------------ the runs

    def _place_run(self, controller: SimulationController) -> RunView:
        """Build a view for `controller` and put its widgets in each shared layout.

        This is the only path by which a run reaches the dashboard. The run may
        be one of those the dashboard was built over, or a branch taken from
        one of them an hour later. Afterwards, everything that depends on how many runs
        there are is rewritten from the new set rather than assumed from the
        old one. That includes both legends' run counts, the names the runs are
        called by, and whether an agent selector may be used.

        Args:
            controller: The run to display, already checked against the
                runs already shown.

        Returns:
            The view built for it.

        Raises:
            RuntimeError: The unconditional region does not hold every value
                the run must show. The run's widgets are taken out of every
                shared layout before the error is raised.
        """

        run_id = self._run_identities.mint()
        run = RunView(
            controller,
            self,
            run_id=run_id,
            branch_control=self._branch_control_shown,
            name=self._run_name,
            charts_withheld=self._charts_withheld,
            chart_ceiling=self._chart_ceiling,
        )

        if not self._runs:
            # Only a restart of the first run starts a new case. A branch's
            # Reset returns the branch to the fork it opened at. The case and
            # every other run of it stay as they were.
            run.case_restarted.connect(self._handle_case_restarted)
            run.ask_before_reset(self._trunk_reset_question)

        run.presentation_requested.connect(self.present)
        run.input_presentation_requested.connect(self.present_input)
        run.failure_details_toggled.connect(self._state_run_details)
        run.hold_while(self._a_question_is_open)
        readout_section = _holder(self._readout_column, (run.build_readout_section(),))
        notice = run.build_notice()
        self._run_column.insertWidget(self._run_column.indexOf(self._readout_rows), notice)
        placed: tuple[QWidget, ...] = (
            _holder(self._transport_column, (run.build_transport_row(),)),
            notice,
            readout_section,
            _holder(self._record_column, (run.build_control_record(),), before_stretch=True),
        )
        # A later run's readouts join the first run's panels, so two runs
        # appear as one block of seven (`PL-F2YS`). The readouts leave with the
        # run. The first run's heading then states the substance and the 1 MAC
        # that the runs share. Every run's vaporizer setting is on its own
        # transport row (`PL-M4WT`). So the later run's readout section has
        # nothing left to show, and it takes no height (`PL-QLZ5`).
        if self._runs:
            placed = (*placed, *self._runs[0].show_readings_of(run))
            readout_section.setHidden(True)

        try:
            self._require_unconditional_values(run)
        except RuntimeError:
            # The holders are already in the shared layouts, and the trunk's
            # panels already hold this run's readings. If the holders and the
            # readings stayed there, the refused run would stay on screen
            # frozen, with no slot to refresh or remove it. So the run is
            # removed the same way as a dropped branch (`PL-KDZW`).
            self._remove_run(run, _RunSlots(placed))
            raise

        self._runs = (*self._runs, run)
        self._slots = (*self._slots, _RunSlots(placed))
        self._state_run_details()
        self._fit_selection_to_run_count()
        self._owe_focus_order()

        return run

    def _a_question_is_open(self) -> bool:
        """Whether a window-modal question is open, in which case every run holds.

        The questions are a run's Reset or new-case question and the Workspace
        strip's question. Each blocks the Pause button of every run while it
        is open, so a question about one run holds them all
        (`RunView.hold_while`).
        """

        return self._tabs.question is not None or any(run.asks_a_question for run in self._runs)

    def add_run(self, controller: SimulationController) -> RunView:
        """Draw a second run beside the one already shown, from the next frame on.

        A fork opens into this second run, and that is why the dashboard's run
        set is not fixed at construction. The new run is drawn last. So the run
        that happened keeps the first position. Every reference that the chart
        takes from the reference run, such as the ×MAC ruler and the MAC-awake
        band, is still taken from that run.

        Args:
            controller: The run to add: a branch of this dashboard's own case.

        Returns:
            The view built for it.

        Raises:
            ValueError: If the dashboard holds no case, if it already displays
                `MAX_DISPLAYED_RUNS` runs, if `controller` is on another
                agent, or if `controller` is not a branch of this case. The
                last check matters most, and it is the one a caller is most
                likely to get wrong. Two curves on one axis assert that they
                are one patient under two managements. Nothing about a run
                from another case makes that true. Such a run would be drawn
                against the same ×MAC ruler and named by `run_label` exactly
                as a branch is. So the wrong claim would appear on a chart
                that looks correct. `CLAUDE.md`'s safety-critical standard
                treats that as a failure of the value rather than of its
                presentation.

                A branch carries the agent and the cap of the case it
                continues. So the first three errors cannot be raised through
                the branch control. They can be raised through this method,
                which is public.
        """

        if self._case is None:
            raise ValueError(
                "this dashboard holds no case, so it has no branches to display; a second run "
                "is a branch of the first, and a dashboard built over loose runs has no case "
                "to take one from"
            )

        displayed_run_count(len(self._runs) + 1)

        agent_id = controller.snapshot().agent_id
        displayed = self._runs[0].snapshot().agent_id

        if agent_id != displayed:
            raise ValueError(
                "every displayed run must be on the same agent, because they share one MAC "
                f"axis and one set of clinical references; the dashboard is showing "
                f"{displayed} and this run is on {agent_id}"
            )

        if controller not in self._case.branches:
            opened_from = controller.opened_from

            raise ValueError(
                "a displayed run must be a branch of the case on the dashboard, because two "
                "curves on one axis assert one patient under two managements; this run "
                + (
                    f"opened at {opened_from.fork.instant_s} s but belongs to another case"
                    if opened_from is not None
                    else "is a trunk of its own and was never branched from this case"
                )
            )

        run = self._place_run(controller)

        if self._render_timer.isActive():
            # The dashboard is already running its cadences, so this run needs
            # its own step timer started here. `start_simulation_timer` started
            # the timers of the runs that existed at the time, and it cannot
            # start one for a run that did not exist yet. A timer on a paused
            # run takes no step.
            run.start_simulation_timer()

        return run

    @halt_gate
    def _handle_case_restarted(self) -> None:
        """Take every branch off the dashboard, because the run they were taken from has ended.

        A branch is a second management of a case, starting from an instant
        that the trunk passed through. Once the trunk has started over, it has
        not passed through that instant. A branch drawn beside it would then
        be two curves asserting one patient under two managements, when they
        are no longer one patient. And `BranchedCase` would go on listing a
        branch of a run that no longer exists. So the case is rebuilt on the
        restarted trunk, as what it now is: a case with no branches.

        **A dashboard with no case has no branches, and this method does
        nothing to it.** Its runs are independent trunks. The constructor
        accepts them, and the two-trunk tests build them. So the first run
        starting over says nothing about the second. Dropping the second run
        would destroy a recorded run because of an input to another one. Reset
        is the gesture a user reaches for to start one run again, which is
        precisely the wrong place to put a surprise (`PL-LQ19`).

        **The case and a standing fork refusal belong to the run that ended,
        not to how many runs are drawn.** So both are cleared on every trunk
        Reset and every accepted agent change, even when only one run is
        drawn (`PL-BM6X`). A refusal names an instant of the run
        that has just started over, so it goes as the setting refusal
        `RunView._reset_now` clears does (`PL-75P5`). The case is a record
        of the trunk's run rather than of the display, so it is rebuilt
        whatever is on screen: a branch it kept but never drew, which
        `PL-08SS`'s fork leaves, would otherwise outlive the run it was taken
        from. Only the layout waits for a second run to drop.
        """

        if self._case is None:
            return

        self._case = BranchedCase(self._runs[0].controller)
        self._fork_refusal = None
        self._chart_view_owed = False

        if len(self._runs) == 1:
            return

        dropped = tuple(zip(self._runs[1:], self._slots[1:], strict=True))
        self._runs = self._runs[:1]
        self._slots = self._slots[:1]
        gone = [run.run_id for run, _ in dropped]

        # A Workspace pinned to a dropped branch keeps the branch's dials, and
        # the user may be holding one.
        for view in self._dials_views():
            view.cancel_holds(gone)

        for run, slots in dropped:
            self._remove_run(run, slots)

        self._fit_selection_to_run_count()

    def _trunk_reset_question(self) -> NewCaseQuestion | None:
        """Return what the trunk's Reset must ask, or None if it discards no branch's work.

        The trunk's Reset drops every branch drawn beside it
        (`_handle_case_restarted`), and a branch is not the run the user
        pressed Reset on. So Reset asks first whenever a drawn branch has run
        past its fork or holds a control change made since it opened
        (`PL-W5WX`, `SimulationSnapshot.has_recorded_run`). A dashboard with no
        case drops nothing on a Reset, so it asks nothing.
        """

        if self._case is None:
            return None

        branches = (
            self._branch_at_stake(run)
            for index, run in enumerate(self._runs)
            if index != TRUNK_RUN_INDEX
        )
        at_stake = tuple(branch for branch in branches if branch is not None)

        if not at_stake:
            return None

        return trunk_reset_question(run_label(self._runs[TRUNK_RUN_INDEX].run_id), at_stake)

    @staticmethod
    def _branch_at_stake(run: RunView) -> BranchAtStake | None:
        """Return what discarding this drawn branch would lose, or None if it holds nothing.

        A branch whose snapshot rejects a value still holds work. So this
        method builds what the branch would lose from what its controller can
        report without a snapshot, which is the branch's fork and its recorded
        control changes (`branch_at_stake`). This method does not handle the
        rejection. The rejection is the branch's own halt, and the branch's
        own frame reports it.

        The count covers the whole control timeline, grouped as the branch's
        "Control changes" panel lists it. So the Reset question and the panel
        give the same number. The count includes a change that the branch
        opened with, such as the trunk's change at the instant where the
        branch was taken (`PL-ZR49`). Whether to ask at all is decided by
        `has_recorded_run`, which counts only the changes made since the
        branch opened. Any change made since the branch opened is also an
        entry in its timeline. So the question never says "0 recorded control
        changes" for a branch that has not run.
        """

        try:
            snapshot: SimulationSnapshot | None = run.snapshot()
        except Exception:
            snapshot = None

        record = run.controller.record() if snapshot is None else snapshot

        return branch_at_stake(
            run_label(run.run_id),
            run.controller.began_at_s,
            snapshot,
            len(group_adjustments(record.control_timeline)),
        )

    def _remove_run(self, run: RunView, slots: _RunSlots) -> None:
        """Stop a run's timer, take its widgets out of every shared layout, and delete both.

        The caller has already taken `run` out of `self._runs`, because the
        widgets deleted here are ones the view would write on its next
        refresh.

        Args:
            run: The view to remove.
            slots: Where its widgets were placed.
        """

        run.stop_timers()
        run.presentation_requested.disconnect(self.present)
        run.input_presentation_requested.disconnect(self.present_input)
        run.failure_details_toggled.disconnect(self._state_run_details)

        for widget in slots.placed:
            widget.setParent(None)
            widget.deleteLater()

        run.setParent(None)
        run.deleteLater()
        self._state_run_details()

    @halt_gate
    def _state_run_details(self) -> None:
        """Tell the Areas whether any run's failure details are open above them (`PL-95TL`).

        Open details make the Areas shorter, so a too-small notice names hiding
        them (`AreaLayout.show_run_details`).
        """

        self._areas.show_run_details(any(run.failure_details_shown() for run in self._runs))

    def _require_unconditional_values(self, run: RunView) -> None:
        """Refuse a run whose unconditional values are not all inside the region.

        The run's set is read from `app/unconditional_set.py`, so the
        declaration rather than this method decides what the region must
        hold. The region belongs to the main window. So it must hold what
        `window_region` returns for the main window of the layout that the
        Areas draw. Every agent this build loads is an inhaled agent, so every
        run must show the values of `INHALED_AGENT`'s tier.

        Args:
            run: The run just placed.

        Raises:
            RuntimeError: A declared value has no widget, or its widget is
                outside the region or inside the layout container. Either is
                a layout that could take a value that `docs/INTERFACE.md`
                § "The unconditional values" requires off the screen, so the
                dashboard is not built.
        """

        widgets = run.unconditional_widgets()
        misplaced = []

        owed = window_region(
            unconditional_set(INHALED_AGENT), MAIN_WINDOW, len(self._areas.model.windows)
        )

        for value in owed:
            widget = widgets.get(value)

            if widget is None or not _within(widget, self._unconditional_region):
                misplaced.append(value.value)
            elif _within(widget, self._areas):
                misplaced.append(value.value)

        if misplaced:
            raise RuntimeError(
                "the unconditional region does not hold "
                f"{', '.join(misplaced)}, which docs/INTERFACE.md requires on screen in every "
                "layout (app/unconditional_set.py)"
            )

    def _run_name(self, run_id: RunId) -> str | None:
        """Return what the run with `run_id` is called now, or None while it is the only run.

        A lone run is given no name, because there is nothing to tell it
        apart from. When there are two runs, each is named by `run_label`
        from its identity, which is also what the legend entries call it.
        `docs/INTERFACE.md` § "Naming the run in a comparison" requires a
        value's run to be named whenever another run is drawn anywhere. Until
        a run can be drawn outside this dashboard, every run is drawn in it.
        So another run is drawn somewhere exactly when this dashboard holds
        more than one run (`PL-7Z84`).

        Each run reads its name from here whenever it builds a presentation,
        so the name travels with the run's values to the run's own panel and
        to every View (`RunView.presentation`, `PL-RF2S`). Nothing writes a
        name on its own path. The frame, or the halt, that follows every
        change to the run set shows the new names (`PL-C3GS`).
        """

        return run_label(run_id) if len(self._runs) > 1 else None

    def _fit_selection_to_run_count(self) -> None:
        """Fit the compartment selection to the run count, on every change to the run set.

        The run count decides whether the compartment selection is limited to
        the cap on how many compartments are drawn while runs are compared
        (`CompartmentSelection.with_run_count`). It also decides each run's
        name and whether an agent selector may be used, and each run reads
        both when it builds its next presentation (`_run_name`).

        Neither legend is told here. Each legend names the curves that a
        drawn frame drew, so each learns of the new run set from the frame
        that the change requires (`PL-G3K7`, `PL-0LG6`).

        **This method draws nothing, and nothing it calls may draw**
        (`PL-B1R9`). The frame that the change requires is drawn by whatever
        changed the run set, once this method returns. That is the press
        that took a branch, the Reset that dropped one, `main()` after the
        window is shown, or the render tick. The render tick draws whenever
        the run count differs from the one that the last frame was drawn
        over (`PL-0LG6`). Where that frame cannot be drawn, the halt that
        follows shows every run and hands every View the runs with no frame,
        so the new names are on screen either way (`_halt_every_run`).
        """

        self._compartment_selection = self._compartment_selection.with_run_count(len(self._runs))

    # ----------------------------------------------------------- branching

    @halt_gate
    def _handle_fork(self) -> None:
        """Create a branch at the selected point, and draw it beside the trunk.

        Every copy of the branch control shows the one selected point that
        this dashboard keeps, so the branch opens at the point that the
        pressed copy shows (`PL-9YPR`).

        There are three ways to start a branch, and the panel's selector offers two of
        them. The selected point decides which one is used. A branch
        at a recorded control event is made through `BranchedCase.fork_at`, at the
        event's instant. A branch at a mark that the trunk has passed is made through
        `fork_at_mark`, which is given the mark itself (`PL-W4XQ`). So the case works
        out from the mark where the branch opens, rather than being handed the time as
        a float. A press does not prove that what the last frame offered is still
        there, so either call may refuse. If one does, its reason goes to the notice
        rather than being swallowed.

        The method refuses to fork while a comparison is already shown. The display is
        capped at two runs, and no run selector exists yet. So a second branch could
        only replace the one on screen, while the first stayed inside `BranchedCase`.
        That is hidden state, of exactly the kind this interface refuses elsewhere. The
        control is not offered in that state. This check makes the refusal a property
        of the dashboard, rather than of the widget that happens to be hidden.

        The trunk's snapshot is read before the case keeps anything. If that read fails,
        the gate halts every run and the fork ends with the halt on screen, rather than
        with a branch that is kept but never drawn (`PL-08SS`).
        """

        case = self._case

        if case is None:
            return

        compared = self._compared_runs()

        if compared is not None:
            # `MAX_DISPLAYED_RUNS` is two, so a second run on the chart is the cap.
            self._refuse_branch(comparing_fork_lock_text(compared))
            self.present(False)

            return

        self._runs[TRUNK_RUN_INDEX].snapshot()
        point = self._fork_selection

        if point is None:
            self._refuse_branch(FORK_NOTHING_SELECTED_TEXT)
            self.present(False)

            return

        try:
            branch = (
                case.fork_at(point.instant_s)
                if point.mark is None
                else case.fork_at_mark(point.mark)
            )
        except SimulationConfigurationError as error:
            self._refuse_branch(refused_branch_notice(error))
            self.present(False)

            return

        self._show_branch(branch)

    @halt_gate
    def _handle_here_fork(self) -> None:
        """Create a branch where the trunk is paused, whether or not it stopped on a mark.

        This is the third way to start a branch (`PL-Y2SL`). It follows the sequence that
        `docs/ARCHITECTURE.md` § "How a user takes one" describes. A user pauses at
        the decision point, or a mark stops the run there, and this control branches at
        that point. The method passes no instant, because `BranchedCase.fork_here` forks
        wherever the trunk is. So a caller cannot pass a wrong instant, the one thing it
        could otherwise get wrong.

        The method checks the state rather than trusting the button, for the same reason
        as `_handle_fork`. It checks the two-run cap here too, so refusing a second
        branch is a property of the dashboard rather than of a hidden widget. The case
        also reads the trunk's position again when the button is pressed. The trunk can
        be started between the frame that drew the button and the press, so that frame
        does not prove the fork is still possible. `fork_here` makes this check by
        raising, and its reason goes to the notice rather than being swallowed. The
        trunk's snapshot is read first, as `_handle_fork` reads it (`PL-08SS`).
        """

        case = self._case

        if case is None:
            return

        compared = self._compared_runs()

        if compared is not None:
            # `MAX_DISPLAYED_RUNS` is two, so a second run on the chart is the cap.
            self._refuse_branch(comparing_fork_lock_text(compared))
            self.present(False)

            return

        self._runs[TRUNK_RUN_INDEX].snapshot()

        try:
            branch = case.fork_here()
        except SimulationConfigurationError as error:
            self._refuse_branch(refused_branch_notice(error))
            self.present(False)

            return

        self._show_branch(branch)

    def _show_branch(self, branch: SimulationController) -> None:
        """Draw a branch just taken beside the trunk, and bring the charts comparing them into view.

        Both branch controls finish by calling this method. The new run's
        readouts are laid out above the chart. So without the scroll, most of
        the chart that the user branched in order to compare would fall
        below the visible part of the page (`PL-562Z`).
        """

        self._fork_refusal = None
        self.add_run(branch)
        self.present(False)
        self._keep_chart_in_view()

    def _keep_chart_in_view(self) -> None:
        """Scroll the page to the concentration chart, and keep it there until the user scrolls.

        The chart is the plot of the first Area that shows a concentration
        chart View, or the Areas themselves where no Area does
        (`_kept_in_view`). After the press returns, the new run's widgets
        reach their final size over several layout passes, and each pass
        moves the chart. So the page scrolls once now, and once more each time
        the page's height changes (`_follow_chart`). This continues until the
        user scrolls the page themselves or the trunk's Reset ends the
        comparison. Each scroll goes only as far as Qt's `ensureWidgetVisible`
        needs, so nothing moves when the chart is already in view. This
        scrolling will be removed when v0.6.0's tiled layout replaces the
        scrolling page.
        """

        self._chart_view_owed = True
        scroll_clear_into_view(self._page_scroll, self._kept_in_view())

    def _kept_in_view(self) -> QWidget:
        """Return the widget that `_keep_chart_in_view` keeps on screen.

        That is the plot of the first Area that shows a concentration chart
        View, or the Areas themselves where no Area does. Where the current
        Workspace is pinned to one run, its Views draw no comparison. The
        widget is then the first branch control on screen, because its
        caption says where the comparison is (`COMPARISON_PINNED_AWAY_TEMPLATE`,
        `PL-YQ5J`). Before that, the page scrolled to a chart hidden under the
        pinned run's notice.
        """

        compared = self._compared_runs()

        if compared is not None and compared.pinned_away is not None:
            return next(
                (
                    view.panel
                    for view in self._areas.views()
                    if isinstance(view, BranchView)
                    and view.panel is not None
                    and view.panel.isVisibleTo(self)
                ),
                self._areas,
            )

        return next(
            (view.chart for view in self._areas.views() if isinstance(view, ConcentrationView)),
            self._areas,
        )

    @halt_gate
    def _release_chart_view(self) -> None:
        """Stop holding the chart in view, because the user has scrolled the page."""

        self._chart_view_owed = False

    @halt_gate
    def _follow_chart(self) -> None:
        """Bring the chart back into view after a pass of layout, while the page is holding it."""

        if self._chart_view_owed:
            scroll_clear_into_view(self._page_scroll, self._kept_in_view())

    def _restate_fork_panel(self) -> None:
        """Restate the branch offer from the case on a halt, and offer nothing if that raises.

        Apart from this method, the offer is worked out only by a frame. So
        without this method, a halt whose frame failed left "Branch here"
        enabled over a trunk that every other control said had failed. A press
        was then refused, and the next failing frame overwrote the refusal
        (`PL-MMNX`). The case computes its offer from the trunk's own state, so
        the restatement needs no frame. On a trunk whose dashboard failed, the
        control offers no branch (`PL-T2Q2`). The halt then hands every View
        the restated offer in its tick.

        The call is wrapped in a `try`, because it runs inside the halt path.
        There, an exception would escape the halt gate that started the halt
        and reach the toolkit. If the case raises while computing its offer,
        the control offers no branch rather than keeping the last frame's offer.
        """

        if self._case is None:
            return

        try:
            self._show_fork_offer(self._fork_offer_now())
        except Exception:
            self._show_fork_offer(
                fork_offer(
                    (),
                    marks=(),
                    comparing=self._compared_runs(),
                    here=None,
                    refusal=self._fork_refusal,
                )
            )

    def _fork_offer_now(self) -> ForkOffer:
        """Return the branch offer that the trunk's state makes this tick.

        The points offered are the trunk's own: its keyframes and the marks
        that its clock has passed. So a running case adds a point every time
        a setting changes or the clock reaches a mark, and the panel has to
        follow. The panel keeps the user's selection while the selected
        point is still offered. The fork at the paused point follows the same tick. It
        appears on the frame that the trunk stops on, and it is gone on the
        first frame drawn after the trunk starts again.

        **The paused point and the marks are read from the trunk rather than
        from the displayed runs.** `BranchedCase.fork_here` and `fork_at_mark`
        fork the trunk, and they refuse a branch outright. So a panel drawn
        from a *branch's* paused point or marks would offer a fork that the
        case cannot take. That is a control that can only apologize, which
        `.claude/rules/expert-review.md` prefers to prevent. The trunk is the
        first displayed run today. But that is a property of how the
        dashboard is built, and this method does not need to rely on it.
        Asking the case costs one reading of the marks' standings per frame.

        Raises:
            ValueError: The dashboard holds no case. A caller asks only for a
                case it holds.
        """

        case = self._case

        if case is None:
            raise ValueError("a dashboard handed loose runs has no case to offer a branch of")

        return fork_offer(
            case.fork_points_s,
            marks=case.mark_fork_points,
            comparing=self._compared_runs(),
            here=case.here_fork_point,
            refusal=self._fork_refusal,
            pinned_to=self._pinned_to(),
        )

    def _show_fork_offer(self, offer: ForkOffer) -> None:
        """Keep `offer` as the one every branch View shows, with the selected point carried over.

        The selected point is carried from the last offer to this one by
        `kept_fork_selection`, whether or not any branch View is on screen.
        """

        shown = self._fork_offer_shown
        self._fork_selection = kept_fork_selection(
            None if shown is None else shown.points, self._fork_selection, offer.points
        )

        # The caption that takes the branch control's place says where the
        # comparison is drawn, so a screen reader is told it when it appears
        # or changes. The dashboard tells it once, rather than each branch
        # View, which is built again on every Workspace switch (`PL-J7Z5`).
        if (
            shown is not None
            and offer.locked
            and (not shown.locked or shown.lock_reason != offer.lock_reason)
        ):
            announce(self, offer.lock_reason, interrupt=False)

        self._fork_offer_shown = offer

    def _refuse_branch(self, refusal: str) -> None:
        """Keep the branch control's refusal for every branch View, and tell a screen reader once.

        Each press that is refused is announced, so a user who presses again
        hears the refusal again. A branch View built later shows the refusal
        without announcing it (`qt_widgets.NoticeLabel`, `PL-J7Z5`).
        """

        self._fork_refusal = refusal
        announce(self, refusal, interrupt=True)

    def _refuse_mark(self, refusal: MarkRefusal) -> None:
        """Keep a refused mark edit for every Bookmarks View, and tell a screen reader once.

        As `_refuse_branch` does for the branch control.
        """

        self._mark_refusal = refusal
        announce(self, refusal.text, interrupt=True)

    @halt_gate
    def _handle_branch_point_request(self, point: ForkPoint | None) -> None:
        """Take the point a user chose in one branch View, and show it in every other.

        The View that asked already shows the point. Handing it the same offer
        and point changes nothing in it, because the control rebuilds its
        entries only when the offer has changed (`ForkPanel.set_offer`).
        """

        self._fork_selection = point
        self._show_case_views()

    def _branch_control_shown(self) -> bool:
        """Whether a branch control is on screen, so that a banner may send a user to it.

        A dashboard with no case has no control. A dashboard with a case has
        one only while an Area shows the branch View and draws it.
        """

        return any(
            isinstance(view, BranchView) and view.panel is not None and view.panel.isVisibleTo(self)
            for view in self._areas.views()
        )

    def _case_presentation(self) -> CasePresentation:
        """What the case's panels show now, as every tick hands it to each View."""

        return CasePresentation(
            MarksPresentation(
                self._marks_shown,
                self._reachable_height_mac,
                self._mark_entry,
                self._mark_refusal,
                self._undo_offer(),
            ),
            None
            if self._case is None
            else BranchPresentation(self._fork_offer_shown, self._fork_selection),
        )

    def _compared_runs(self) -> ComparedRuns | None:
        """What the trunk and its branch are called while both are open, or None while one is.

        The result also names the run that the current Workspace is pinned
        to, where that pin keeps the comparison off its Views. The Workspace
        is read on every call, so a pin set or removed, or a switch of
        Workspace, changes the result on the next tick (`PL-YQ5J`).
        """

        if len(self._runs) < MAX_DISPLAYED_RUNS:
            return None

        trunk, branch = self._runs

        return ComparedRuns(run_label(trunk.run_id), run_label(branch.run_id), self._pinned_to())

    def _pinned_to(self) -> str | None:
        """The name of the run that the current Workspace is pinned to, or None while it is not.

        A pinned Workspace draws that run alone, so it never draws a
        comparison. Both the lock caption after a branch (`_compared_runs`)
        and the notice before one (`_fork_offer_now`) read the pin here, so
        the two cannot name different runs (`PL-RXR8`). A pin to a run of an
        earlier session is named by `pinned_run_label`.
        """

        workspace = self._workspaces.current
        shown = workspace.shown_runs(self._open_runs())

        if isinstance(shown, PinnedRunAbsent):
            return pinned_run_label(shown.pinned, self._run_identities.session)

        if workspace.pinned_run is not None:
            return run_label(workspace.pinned_run)

        return None

    # ---------------------------------------------------------- presenting

    @halt_gate
    def present(self, coalesce: bool) -> None:
        """Draw a frame now or leave it to the render tick, and halt every run if drawing fails.

        This method is wrapped in the halt gate, as `render_tick` is. Discrete actions,
        such as Start and Reset, call this method through a signal. The toolkit prints
        an exception raised inside a slot, and the exception is otherwise lost.
        Without the gate, a frame that could not be drawn for a Start or a
        Reset would leave every run running behind a display that had
        stopped.

        A frame drawn now replaces any frame that was owed. So drawing at once
        clears the pending flag first.

        A coalesced frame leaves the charts to the render tick, but every
        View is handed the runs at once, with no frame. A run that asks for
        a coalesced frame has already rewritten its own readouts
        (`RunView._apply_setting`). So the dials, the accounting panel, the
        schematic and the agent cost panel in the Areas move with those
        readouts, and do not wait for the tick (`PL-RF2S`). Until the tick,
        those panels show a later step than the charts. So a dial input asks
        through `present_input`, which coalesces only an input that follows
        another within `INPUT_FRAME_INTERVAL_MS` (`PL-2WVC`, `PL-NKFD`).

        Args:
            coalesce: True to mark a frame as owed and let the render tick
                draw it, as a released thumb's value does until the end of
                its preview. False to draw at once, as every discrete action
                does (`PL-R2YM`).
        """

        if coalesce:
            self._render_pending = True
            self._show_views_the_runs()
            return

        self._render_pending = False
        self._refresh_view()

    @halt_gate
    def present_input(self) -> None:
        """Draw a frame for a dial input at once, or when the wait after the last one ends.

        A key press, a wheel event, a click on the track or a move of a held
        thumb draws its frame at once, so the readouts, the schematic and the
        charts show the same step after it (`PL-2WVC`). An input during the
        wait after that frame leaves its frame to the wait's end, which draws
        the latest state (`input_frame_due`). So during a burst of inputs,
        such as a held key, a spinning wheel, a trackpad swipe or a dragged
        thumb, frames start 100 ms apart while a frame takes less than half
        of that, and leave the thread free for as long as they drew when a
        frame takes longer (`input_frame_wait_ms`, `PL-R2YM`, `PL-NKFD`).
        The rule does not depend on what the platform reports about a wheel
        event's phase.
        """

        if self._input_frame_timer.isActive():
            self.present(True)
            return

        self._draw_input_frame()

    def _draw_input_frame(self) -> None:
        """Draw a frame now, then start the wait before the next input's frame from its cost."""

        started_s = perf_counter()
        self.present(False)
        cost_ms = (perf_counter() - started_s) * MILLISECONDS_PER_SECOND
        self._input_frame_timer.start(input_frame_wait_ms(cost_ms))

    @halt_gate
    def input_frame_due(self) -> None:
        """Draw the frame that an input left owed, and start the next interval if one was.

        The input timer calls this method when the wait after an input's
        frame ends. Nothing is drawn when the render tick has drawn the owed
        frame since, and the burst then ends, so the next input draws at
        once.
        """

        # The timer has stopped by the time it calls this method. A test that
        # calls it directly stands for that moment.
        self._input_frame_timer.stop()

        if not self._render_pending:
            return

        self._draw_input_frame()

    @halt_gate
    def render_tick(self) -> None:
        """Draw a frame when one is owed or a run is running, and halt all runs if drawing fails.

        A frame is owed in four cases: when a change asked for one
        (`present(True)`), when the run set differs from the one the last frame
        was drawn over, when a run's record differs from the one its view last
        wrote (`RunView.owes_a_frame`), and when a View owes one
        (`View.owes_a_frame`). A View owes a frame until it has been offered
        its first, or when it is a chart wider than the frame it drew was
        sampled for. The last three cases are read from the runs and the Views. They
        are not asked for by whatever changed them. That design has these
        effects:

        - A run that stops itself inside its own step tick is redrawn within
          one tick (`PL-T995`).
        - A run added without a frame is drawn on the next tick (`PL-0LG6`).
        - A View that a user chooses for an Area is drawn at once, through
          `AreaLayout.views_changed`, and on the next tick if nothing has drawn
          it yet (`PL-TH35`).
        - A chart whose Area a user widens is redrawn, although the window
          kept its size (`PL-9LNF`).
        - A path added later is covered without being named (`PL-X7D5`).

        The pending flag is cleared before the frame is drawn. So a frame
        that raises cannot leave the change that asked for it owed forever.
        The run count and each run's record are stored where they are written,
        including in the halt, so neither of them can leave a frame owed
        forever either.
        """

        if (
            not any(run.is_running for run in self._runs)
            and not self._render_pending
            and len(self._runs) == self._drawn_run_count
            and not any(run.owes_a_frame for run in self._runs)
            and not self._views_owe_a_frame()
        ):
            return

        self._render_pending = False

        # A tick during a burst of dial inputs is drawn as an input's frame,
        # so the wait before the next input frame starts again from it. A
        # drag on a playing run then does not draw two frames a few
        # milliseconds apart (`PL-NKFD`).
        if self._input_frame_timer.isActive():
            self._draw_input_frame()
            return

        self._refresh_view()

    def _views_owe_a_frame(self) -> bool:
        """Whether a View owes a frame that has not already failed for the same Views.

        A View chosen while every frame fails, or a chart widened then, would
        otherwise owe a frame on every tick. Each tick would assemble the
        frame again and halt every run again.
        """

        if self._frame_failed and self._areas.views() == self._offered_views:
            return False

        return self._areas.owes_a_frame

    def _refresh_view(self) -> None:
        """Read every run once, assemble a frame per window, draw each View, then show each run.

        Every run's presentation is built from its snapshot before anything
        is drawn. So a presentation that cannot be built leaves the charts,
        the Views and every run's panel on the earlier frame, and never some
        of them on this frame and some on the last (`PL-RF2S`).

        Each chart View asks for its own window (`PL-L59K`). The dashboard
        assembles one frame for each distinct window, sampled for the widest
        plot that asks for it. A chord is the straight line drawn between two
        neighboring drawn columns. Sampling for the widest plot means that no
        plot draws a chord wider than a pixel (`PL-GS3R`). Charts at the same
        window share one frame, rather than each having a frame at its own
        width. The two plots' widths differ by about 53 px at every
        application-window width measured. So a frame for each plot would mean
        two assemblies on every tick, and two plots at the same window would
        not draw the same instants (`PL-9LNF`). The adapter hands each View the
        frame for its window in its `ViewTick` (`PL-TH35`).

        Each legend is told what its plot drew only after the plot has drawn
        it. So where the frame fails, the legend goes on naming the curves
        still on the plot (`PL-G3K7`).

        The frames are kept as soon as every View has drawn them, before any
        run's own panel is written. A panel that refuses the frame, because
        its dials or its 1 MAC line cannot be built, has already written its
        readouts from it. So the halt that follows keeps the frame that the
        charts and the readouts both show. Every run's panel is written
        before the first refusal is raised, so no run's readouts are left on
        an earlier frame than its traces (blind review of `PL-RF2S`). On a
        tick that draws no View, because the Workspace is pinned to a run
        that is not open, no frame is kept. A frame kept from before the pin
        would otherwise be handed to a chart shown later, beside readouts
        that the runs have since moved past.

        **The case's panels are worked out before anything is drawn, too.**
        The marks are listed from the snapshots, and the branch offer from the
        case. A frame whose marks cannot be listed then halts with every View
        and every run's panel still on the earlier frame. Every View is handed
        the case's panels in its tick (`view_contract.CasePresentation`).

        **A pinned Workspace draws its run alone** (`PL-WV9K` Q6). Its Views
        of the runs are handed frames assembled from the pinned run only, and
        the run's name is on their Areas. Where the pinned run is not open,
        those Areas say so, and only the Views of the case are drawn
        (`PL-1D3Z`). Either way, a frame is still assembled over every open run
        for each window, so its checks still run. Each run shows its own
        presentation, so a pin never changes a readout.

        Raises:
            ValueError: If the runs have come to use different agents since
                construction (`assemble_chart_frame`).
            Exception: Whatever building a run's presentation, listing the
                marks or drawing a View raises. Also the first exception that
                writing a run's panel raises, once every run's panel has been
                written.
        """

        # These are stored before anything can raise. A frame that fails over
        # a new run set, or for new Views, is handled by the halt that its
        # exception causes, and it is not retried every tick.
        self._drawn_run_count = len(self._runs)
        self._offered_views = self._areas.views()
        self._frame_failed = True
        selection = self._compartment_selection
        snapshots = tuple(run.snapshot() for run in self._runs)
        presentations = tuple(
            run.presentation(snapshot) for run, snapshot in zip(self._runs, snapshots, strict=True)
        )
        inputs = tuple(
            RunInput(
                run_label(run.run_id),
                run.controller,
                snapshot,
                run.adjustments(snapshot),
                preview=run.preview,
            )
            for run, snapshot in zip(self._runs, snapshots, strict=True)
        )
        # With no chart shown, one frame is still assembled, at "Fit run" and
        # the narrowest sampling. Its checks therefore still run, such as the
        # check for runs that have come to use different agents, and they halt
        # the runs whatever the Areas hold.
        requests = self._areas.frame_requests() or {ChartWindow(None, None): 0.0}
        frames = {
            window: assemble_chart_frame(
                inputs,
                window.time_base,
                selection.shown,
                plot_width_px=width_px,
                held_start_s=window.held_start_s,
                ceiling=self._preferences.chart_ceiling,
            )
            for window, width_px in requests.items()
        }
        marks_now = self._marks_now(
            tuple(snapshot.bookmarks for snapshot in snapshots),
            tuple(snapshot.bookmark_standings for snapshot in snapshots),
            snapshots,
        )
        offer_now = None if self._case is None else self._fork_offer_now()
        self._show_marks(marks_now)

        if offer_now is not None:
            self._show_fork_offer(offer_now)

        drawn = self._runs_the_views_show()
        preferences = self._preferences_in_force()

        if drawn is None:
            self._kept_frames = None
            self._areas.refresh(
                {}, (), selection, preferences, self._case_presentation(), only=ViewScope.CASE
            )
        else:
            view_frames = frames
            shown = tuple(presentations[i] for i in drawn)

            if len(drawn) < len(self._runs):
                view_frames = {
                    window: assemble_chart_frame(
                        tuple(inputs[i] for i in drawn),
                        window.time_base,
                        selection.shown,
                        plot_width_px=width_px,
                        held_start_s=window.held_start_s,
                        ceiling=self._preferences.chart_ceiling,
                    )
                    for window, width_px in requests.items()
                }

            self._areas.refresh(
                {
                    time_base: shown_drawn(frame, selection)
                    for time_base, frame in view_frames.items()
                },
                shown,
                selection,
                preferences,
                self._case_presentation(),
            )
            self._kept_frames = kept_frames(view_frames, shown, selection)

        self._frame_failed = False
        self.compartment_selection_changed.emit(selection)
        refusal: Exception | None = None

        for run, presentation in zip(self._runs, presentations, strict=True):
            try:
                run.show_presentation(presentation)
            except Exception as raised:
                refusal = refusal or raised

        if refusal is not None:
            raise refusal

        # Each run's own panel is written after the Areas drew. A banner shown
        # or hidden there changes the height that the Areas are given, so the
        # Areas are laid out again now (`PL-MXMG`).
        self._areas.follow_needs()
        # The Views and the runs' panels have now built every widget they show.
        self._order_focus_if_owed()
        self.presented_frames += 1

    def _charts_withheld(self) -> bool:
        """Whether the charts withhold their frame on a tick that draws none.

        Each run reads this when it builds a presentation, so that a halt's
        banner says that the charts are withheld exactly when they are
        (`RunPanelState.charts_withheld`). Where the Workspace is pinned to a
        run that is not open, no chart shows a frame, so this returns True.
        """

        shown = self._workspaces.current.shown_runs(self._open_runs())

        if isinstance(shown, PinnedRunAbsent):
            return True

        cases = tuple((run.run_id, run.case) for run in self._runs if run.run_id in shown)

        return not kept_frames_match(self._kept_frames, cases)

    def _chart_ceiling(self) -> ChartCeiling:
        """Return the top that the user chose for every concentration chart and schematic.

        It is held once, in the user's preferences (`PL-7LZ7`). Each frame
        is assembled at it, and each run reads it when it builds a
        presentation, so every chart and every schematic on a frame draws
        against the same top.
        """

        return self._preferences.chart_ceiling

    def _runs_the_views_show(self) -> tuple[int, ...] | None:
        """Name the pinned run on every Area, and say which runs the Views show.

        A frame and a tick with no frame both come here, so a pinned
        Workspace is read in one place.

        Returns:
            The places in `self._runs` of the runs that the Views of the
            current Workspace show, in drawing order. That is every run, or
            the pinned run alone. None where the Workspace is pinned to a
            run that is not open. Every Area then says so in place of its
            View, and no View is handed anything.
        """

        shown = self._workspaces.current.shown_runs(self._open_runs())

        if isinstance(shown, PinnedRunAbsent):
            self._areas.show_pin(
                pinned_run_label(shown.pinned, self._run_identities.session), absent=True
            )

            return None

        pinned = self._workspaces.current.pinned_run
        self._areas.show_pin(None if pinned is None else run_label(pinned), absent=False)

        return tuple(i for i, run in enumerate(self._runs) if run.run_id in shown)

    def _show_views_the_runs(self, only: ViewScope | None = None) -> None:
        """Hand every View the runs it shows and the case's panels, with no frame.

        Each run's presentation is built from its controller's record, which
        builds no compartment value (`RunView.presentation`). Its values are
        the ones that the run's panel last wrote, or are withheld when the
        run has started over since then. So this method can run on a halt
        whose cause is a compartment value that cannot be built
        (`PL-7DJK`), and for a run that has not halted it restates what the
        run's own panel shows.

        The tick carries the case's panels as the dashboard holds them now. A
        halt restates them before it calls this method, so every View of the
        case shows the marks and the branch control as the halt restated them.
        Where the Workspace is pinned to a run that is not open, only the
        Views of the case are handed a tick, and it names no run (`PL-1D3Z`).

        Args:
            only: The scope of the Views to hand the tick to, or None for
                every View. A change to the case's panels alone, such as the
                user typing in the marks editor, is handed only to the
                Views of the case.

        Raises:
            Exception: The first exception that a View raises while it writes
                the tick. Every View is handed the tick all the same
                (`AreaLayout.refresh`).
        """

        drawn = self._runs_the_views_show()
        selection = self._compartment_selection
        preferences = self._preferences_in_force()

        if drawn is None:
            self._areas.refresh(
                {}, (), selection, preferences, self._case_presentation(), only=ViewScope.CASE
            )
            self._order_focus_if_owed()

            return

        runs = tuple(self._runs[i].presentation() for i in drawn)
        self._areas.refresh(
            {
                window: shown_without_a_frame(self._kept_frames, window, runs, selection)
                for window in self._areas.frame_requests()
            },
            runs,
            selection,
            preferences,
            self._case_presentation(),
            only=only,
        )
        self._order_focus_if_owed()

    def _show_case_views(self) -> None:
        """Hand the Views of the case a tick, after a change to the case's panels alone."""

        self._show_views_the_runs(ViewScope.CASE)

    # -------------------------------------------------------------- bookmarks

    def _restate_bookmark_panel(self) -> None:
        """On a halt, restate both lists of marks from every run, or withdraw them if that raises.

        A mark's standing says whether the run has reached it. Apart from this
        method, the marks are listed only from a drawn frame's snapshots. So
        without this method, a halt that came from a failed frame left the last
        frame's standings on screen. A mark ahead of the clock still showed as
        yet to come, although every other control said that the run had
        failed (`PL-YHR3`). Each run's controller gives its marks and their
        standings without building a snapshot. So the restatement needs no
        frame. The halt then hands every View the restated lists in its tick.

        The restatement is wrapped in a `try`, as in `_restate_fork_panel`. It
        runs inside the halt path, where an exception would escape the halt
        gate that started the halt and reach the toolkit. If the lists cannot
        be restated, they are withdrawn rather than left showing the last
        frame's rows. Every bookmarks View then hides its lists, and the
        editor's lists and their Remove buttons with them, so the two places
        that list the marks agree (`PL-F5KT`).
        """

        controllers = tuple(run.controller for run in self._runs)

        try:
            self._show_marks(
                self._marks_now(
                    tuple(controller.bookmarks for controller in controllers),
                    tuple(controller.bookmark_standings() for controller in controllers),
                    tuple(controller.settings() for controller in controllers),
                )
            )
        except Exception:
            self._marks_shown = None

    def _marks_now(
        self,
        bookmarks: Sequence[BookmarkSet],
        standings: Sequence[BookmarkStandings],
        settings: Sequence[RunSettings],
    ) -> CaseMarks:
        """List both collections of marks from every run, with the bound on the height control.

        **Every value is read from every run** (`PL-LHBY`, `PL-4KZD`,
        `PL-RF2S`). The set of marks and the height control's bound belong to
        the case, and `dashboard_frame.case_marks` states each only when every
        displayed run agrees on it. `_apply_to_every_run` is the only thing
        that writes a mark, so every displayed run carries the same set.
        `test_every_displayed_run_carries_the_same_marks_after_an_add_and_a_removal`
        enforces that. The bound is the agent's published maximum delivered
        concentration divided by the agent's MAC, and two displayed runs are
        locked to one agent (`COMPARING_AGENT_LOCK_TEXT`,
        `BRANCH_AGENT_LOCK_TEXT`). A run's standings on the marks are its own,
        computed from its own clock, opening instant and halts, and the panel
        names each run where they differ.

        A drawn frame passes in the parts of its snapshots, so the lists show
        the values that the frame was assembled from. A halt passes the same
        parts, read instead from each run's controller
        (`_restate_bookmark_panel`).

        Args:
            bookmarks: Every displayed run's marks, in drawing order.
            standings: Every displayed run's standings on its marks, in
                drawing order.
            settings: Every displayed run's agent and settings, in drawing
                order, which set the limits of the height control.

        Raises:
            ValueError: If the runs disagree on the marks or on the bound
                (`case_marks`). The dashboard then halts through `present`
                rather than drawing one run's marks beside another run's
                standings, which is the direction `CLAUDE.md`'s
                safety-critical standard asks for.
            SimulationConfigurationError: As `bookmark_panel` raises it.
        """

        return case_marks(
            tuple(run_label(run.run_id) for run in self._runs), bookmarks, standings, settings
        )

    def _show_marks(self, marks: CaseMarks) -> None:
        """Keep `marks` as the lists every bookmarks View shows, and the entry as they hold it.

        The bound can lower the height without the user editing anything.
        The entry is kept as the editor then holds it (`MarkEntry.held_within`),
        so a copy built later shows what the copies on screen show.
        """

        self._marks_shown = marks.panel
        self._reachable_height_mac = marks.reachable_height_mac

        if self._mark_entry is not None:
            self._mark_entry = self._mark_entry.held_within(marks.reachable_height_mac)

    @halt_gate
    def _handle_mark_entry_request(self, entry: MarkEntry) -> None:
        """Keep what the user entered in one copy of the marks editor, and show it in every other.

        Each copy of the editor is built for one Area, and the user edits
        one copy at a time. The dashboard keeps the entry, as it keeps the
        branch control's selected point (`_handle_branch_point_request`). So
        two Areas that show the Bookmarks View never show two different
        entries, and the Add buttons of every copy act on the same values.
        The copy that the user edits already holds the entry, so the tick
        leaves its fields as they are and the cursor does not move.
        """

        self._mark_entry = entry
        self._show_case_views()

    @halt_gate
    def _handle_mark_edit_request(self, button: MarkButton, entry: MarkEntry) -> None:
        """Add the mark that `button` asks for to every run, with the entry of the copy pressed.

        The mark is read from the entry, and both name fields are emptied
        once the mark is offered to the runs (`MarkEntry.without_names`). A
        refusal is shown under the button that asked for the mark, in every
        copy of the editor.
        """

        self._mark_entry = entry
        self._mark_refusal = None
        self._show_edit(self._add_mark(button, entry))

    @halt_gate
    def _handle_mark_remove_request(self, button: MarkButton, row: int) -> None:
        """Remove the mark at `row` of the list that `button` belongs to, from every run.

        The mark itself is read from the trunk's snapshot, because each row
        of the list is drawn from it. If the snapshot rejects a value, the
        read raises, and the gate halts every run with the halt on screen
        (`PL-F2T2`). A refusal is shown under that list, in every copy of
        the View. The entry in the add forms is left as it is.
        """

        self._mark_refusal = None
        bookmarks = self._runs[TRUNK_RUN_INDEX].snapshot().bookmarks

        if button is MarkButton.REMOVE_TIME:
            self._remove_mark(
                bookmarks.time_bookmarks,
                row,
                lambda run, mark: run.remove_time_bookmark(mark),
                button,
            )
        else:
            self._remove_mark(
                bookmarks.mac_targets, row, lambda run, mark: run.remove_mac_target(mark), button
            )

        self.present(False)

    @halt_gate
    def _handle_mark_undo_request(self) -> None:
        """Put back the mark that the latest removal took, in every run, as each run had it.

        Each run puts back its own record of the mark (`restore_mark`), so the
        mark returns to its row with the standing it had. A press that finds
        no removal to undo changes nothing: a copy of the View can still show
        an offer that another copy's press has just used.
        """

        if self._latest_removal() is None:
            return

        removal = self._removals.pop()
        self._mark_refusal = None

        for controller, removed in zip(removal.controllers, removal.removed, strict=True):
            controller.restore_mark(removed)

        self.present(False)

    def _undo_offer(self) -> MarkUndo | None:
        """Return the removal that an Undo would reverse, or None where there is none."""

        latest = self._latest_removal()

        if latest is None:
            return None

        return MarkUndo(latest.button, stated_mark(latest.removed[TRUNK_RUN_INDEX].mark))

    def _latest_removal(self) -> _MarkRemoval | None:
        """Return the latest removal while an Undo can still reverse it, and forget it otherwise.

        The latest removal can be undone only while the same runs are on
        screen and the case's marks are the ones it left. Any other edit, a
        branch opened or closed, or a new case ends that. A Reset or an agent
        change starts a new case on the same controller, so the offer also
        ends when a run's `runs_discarded` count has moved since the removal.
        The removal and every one before it are then forgotten, because each
        was made on top of the next, and none can be undone without it.
        """

        if not self._removals:
            return None

        latest = self._removals[-1]
        controllers = tuple(run.controller for run in self._runs)
        same_runs = len(controllers) == len(latest.controllers) and all(
            held is shown and shown.runs_discarded == removed.run_number
            for held, shown, removed in zip(
                latest.controllers, controllers, latest.removed, strict=True
            )
        )

        if not same_runs or controllers[TRUNK_RUN_INDEX].bookmarks != latest.marks_after:
            self._removals.clear()

            return None

        return latest

    def _show_edit(self, applied: bool) -> None:
        """Draw what an edit of the marks changed.

        An edit offered to the runs is drawn in a frame, because it can
        change every run's marks. A refusal before any run was asked changes
        only the editor, so only the Views of the case are handed a tick.
        """

        if applied:
            self.present(False)
        else:
            self._show_case_views()

    def _add_mark(self, button: MarkButton, entry: MarkEntry) -> bool:
        """Add the mark that `entry` describes to every run, or refuse an entry that describes none.

        Returns:
            Whether the mark was offered to the runs.

        Raises:
            ValueError: A target whose compartment row selects no compartment
                (`MarkEntry.mac_target`).
        """

        try:
            if button is MarkButton.ADD_TIME:
                bookmark = entry.time_bookmark()
                self._mark_entry = entry.without_names()

                return self._apply_to_every_run(lambda run: run.add_time_bookmark(bookmark), button)

            target = entry.mac_target()
        except SimulationConfigurationError as error:
            # The entry describes no mark that the case accepts, so nothing
            # was offered to any run.
            self._refuse_mark(MarkRefusal(button, refused_setting_notice(error)))

            return False

        self._mark_entry = entry.without_names()

        return self._apply_to_every_run(lambda run: run.add_mac_target(target), button)

    def _remove_mark[M](
        self,
        marks: Sequence[M],
        row: int,
        remove: Callable[[SimulationController, M], RemovedMark],
        button: MarkButton,
    ) -> None:
        """Remove the mark at `row` of `marks` from every run, and keep the removal for Undo.

        Each row's Remove button is drawn from the same marks, and the list
        is drawn again before the next press can arrive, so `row` is always
        within them. The loop stops at the first run that refuses, for the
        reasons `_apply_to_every_run` gives, and a refused removal is not
        kept. A removal made on top of marks that the latest kept removal
        did not leave starts the record afresh, so each kept removal was made
        on top of the one before it.

        Raises:
            IndexError: `row` is outside `marks`, so the list on screen no
                longer matches the case's marks. The halt gate halts every run
                and says so, rather than removing a mark the user did not
                press.
        """

        if not 0 <= row < len(marks):
            raise IndexError(
                f"a Remove button asked for row {row} of a list of {len(marks)} marks, "
                "so the list on screen no longer matches the case's marks"
            )

        selected = marks[row]
        controllers = tuple(run.controller for run in self._runs)

        # Forgets the kept removals unless this one is made on top of the latest.
        self._latest_removal()

        try:
            removed = tuple(remove(controller, selected) for controller in controllers)
        except SimulationConfigurationError as error:
            self._refuse_mark(MarkRefusal(button, refused_setting_notice(error)))

            return

        self._removals.append(
            _MarkRemoval(button, removed, controllers, controllers[TRUNK_RUN_INDEX].bookmarks)
        )

    def _apply_to_every_run(
        self, edit: Callable[[SimulationController], None], button: MarkButton
    ) -> bool:
        """Make one change to every displayed run, or have the first of them refuse it.

        The marks belong to the case. A mark added to one run and refused by
        another would leave two runs of one case with different marks.
        That is exactly the state the bookmarks View exists to prevent. The
        loop writes run by run and stops at the first refusal, with no second
        phase. That is safe for three reasons. Every `BookmarkSet` operation
        is a pure function of the set and the mark. The displayed runs hold
        equal sets. And nothing interleaves with a synchronous loop. So
        either every run accepts the change, or the first run refuses it and
        no run has changed. This relies on the sets being equal, and
        `_marks_now` halts the dashboard on the first frame in which they are
        not (`PL-LHBY`). An earlier version of this docstring described a
        write computed against copies and committed only once every run had
        accepted. It was never built, and it is not built now either. It
        would guard an invariant that the frame already enforces more loudly,
        and the fuzzing that `PL-RBMK` records found no divergence.

        Args:
            edit: What to do to one run.
            button: The editor's button that asked for the change. A
                refusal is shown under that button.

        Returns:
            True, because the change was offered to the runs, whether or not
            the first of them refused it.
        """

        try:
            for run in self._runs:
                edit(run.controller)
        except SimulationConfigurationError as error:
            self._refuse_mark(MarkRefusal(button, refused_setting_notice(error)))

        return True

    def halt_for_slot(self, error: Exception) -> None:
        """Halt every run for an exception that one of this view's slots raised.

        `app/halt_gate.py`'s `halt_gate` calls this method. This view's slots belong to
        the branch controls, the marks editor, the Workspaces and the frame, and they act
        on the case rather than on one run. So the exception belongs to no single run,
        and every run halts, as it does for a frame that cannot be drawn. Before the halt
        gate, when the trunk's snapshot rejected a value (`PL-7DJK`), pressing one of
        these controls raised an exception inside its slot. Then either the press did
        nothing and nothing on screen said why (`PL-F2T2`), or a branch was kept that was
        never drawn (`PL-08SS`).

        The halt draws a frame, and laying that frame out can call one of this view's
        slots, such as `_follow_chart`. If that slot raises while every run is being
        halted, this method raises the exception again so that it is printed, rather
        than starting the halt again inside the halt already under way. Before this
        rule, one exception in `_follow_chart` started the halt 21 times, nested 6 deep
        (blind review of `PL-HJKN`).

        Args:
            error: The exception that the slot raised.

        Raises:
            Exception: `error` itself, when every run is already being halted.
            ValueError: What `_halt_every_run` raises once the halt is shown.
        """

        if self._halting_every_run:
            raise error

        self._halt_every_run(error)

    @halt_gate
    def _handle_frame_request(self) -> None:
        """Draw at once for a View that changed its own drawing setting, such as its window.

        A chart's window is the chart's own (`PL-L59K`). Changing it touches
        no simulation state. The time base is a view control. It is never
        disabled, and Reset leaves it alone (`PL-012`).
        """

        self.present(False)

    @halt_gate
    def _handle_agent_cost_unit_request(self, unit: AgentAmountUnit) -> None:
        """Put the user's choice of unit into the preferences, save them, and draw at once.

        The unit is a preference rather than a View's own setting, so every
        agent cost View shows the new unit on the frame drawn here (`PL-B396`).
        A unit the View does not offer is refused by
        `Preferences.with_agent_cost_unit`.

        Raises:
            SimulationConfigurationError: If `unit` is not one the agent cost
                View offers. The halt gate halts every run, because a View that
                asks for such a unit disagrees with the preferences store.
        """

        self._change_preferences(self._preferences.with_agent_cost_unit(unit))

    @halt_gate
    def _handle_chart_ceiling_request(self, ceiling: ChartCeiling) -> None:
        """Put the user's choice of axis top into the preferences, save them, and draw at once.

        The top is a preference rather than a View's own setting, so every
        concentration chart and every schematic shows the new top on the
        frame drawn here (`PL-7LZ7`). A top off the `ChartCeiling` ladder is
        refused by `Preferences.with_chart_ceiling`.

        Raises:
            TypeError: If `ceiling` is not a `ChartCeiling`. The halt gate
                halts every run, because a View that asks for such a top
                disagrees with the preferences store.
        """

        self._change_preferences(self._preferences.with_chart_ceiling(ceiling))

    @halt_gate
    def _handle_agent_price_request(self, agent_id: str, price: AgentPrice | None) -> None:
        """Set or remove the user's price for one agent, save it, and draw at once.

        Every cost at that agent's price is redrawn on the frame drawn here,
        whether or not the run is advancing (`docs/INTERFACE.md` § "A cost at the
        user's price", `PL-1P15`). Setting a price drops any refused entry
        for the agent. Removing a price drops both the price and any refused
        entry.

        Raises:
            SimulationConfigurationError: If `price` is for an agent other
                than `agent_id`. The halt gate halts every run, because a View
                that asks for that disagrees with itself.
            TypeError: If `price` is neither an `AgentPrice` nor None.
        """

        if price is None:
            self._change_preferences(self._preferences.without_price(agent_id))
            return

        if price.agent_id != agent_id:
            raise SimulationConfigurationError(
                f"a price for {price.agent_id!r} was asked for under {agent_id!r}"
            )

        self._change_preferences(self._preferences.with_price(price))

    @halt_gate
    def _handle_refused_entries_discard_request(self) -> None:
        """Discard every refused entry of the preferences file, save, and draw at once.

        The save then writes the file without them, so the next launch names
        none of them. Every price and the unit in force are kept (`PL-7KXN`).
        """

        self._change_preferences(self._preferences.without_refused_entries())

    def _change_preferences(self, preferences: Preferences) -> None:
        """Put `preferences` in force, save them, and draw at once.

        The preferences are saved when there is a store. If the save fails, or
        saving is off for the session, the change still applies until the
        application closes, and the agent cost View says why it will not be
        kept. The notice also names any refused entry that is still in the
        file. With no store, nothing is saved, and the launch's notice already
        says so. A save that succeeds writes the axis top in force, so it
        becomes the one the next launch opens at (`PL-GWSY`).
        """

        self._preferences = preferences

        if self._preferences_store is not None:
            try:
                self._preferences_store.save(self._preferences)
            except PreferencesFileError as error:
                # Another open copy of the application may have saved the file
                # since. So the refused entries that are still in it, and the
                # top that the next launch opens at, are read from the file as
                # it is now (`PL-MTBY`). Where the file cannot be used, which
                # entries it holds is not known, so all of them are kept.
                file = self._preferences_store.next_launch()

                if file.writable:
                    self._preferences = self._preferences.with_refused_entries_still_in(
                        file.preferences
                    )

                unsaved = unsaved_preferences_notice(error)
                refusals = refusals_notice(self._preferences_store.path, self._preferences)
                self._preferences_notice = unsaved if refusals is None else f"{unsaved}. {refusals}"
                self._kept_chart_ceiling = _chart_ceiling_kept_by(file.preferences)
            else:
                self._kept_chart_ceiling = _chart_ceiling_kept_by(self._preferences)
                self._preferences_notice = refusals_notice(
                    self._preferences_store.path, self._preferences
                )

        self.present(False)

    def _preferences_in_force(self) -> PreferencesInForce:
        """Return the preferences every View is drawn with on this tick.

        The axis top counts as unsaved only while there is a notice, because
        the line under the axis top control points at it. There is no notice
        only for a dashboard that a test builds with no store, which saves
        nothing and says nothing (`PL-GWSY`).
        """

        unsaved = (
            self._preferences_notice is not None
            and _chart_ceiling_kept_by(self._preferences) != self._kept_chart_ceiling
        )

        return PreferencesInForce(
            self._preferences,
            self._preferences_notice,
            chart_ceiling_unsaved=unsaved,
            preferences_file_unused=self._preferences_file_unused,
        )

    @halt_gate
    def _handle_compartment_request(self, quantity: RecordedQuantity, shown: bool) -> None:
        """Handle a user's click in the legend by changing the selection and drawing at once.

        The legend only asks for the change (`PL-VN6M`). The next frame is
        assembled from the selection that this method leaves. That includes a
        click beyond the two-compartment cap, where the selection rather than
        the legend decides which compartment makes room. The legend's boxes
        are written from the same selection once that frame has drawn
        (`_refresh_view`). If the frame fails, nothing writes the boxes. The
        legend then puts the clicked box back to the selection it last showed,
        which matches the frame still on the plot (`PL-G3K7`).
        """

        self._compartment_selection = self._compartment_selection.with_compartment(quantity, shown)
        self.present(False)

    def _run_with(self, run_id: RunId) -> RunView:
        """Return the displayed run with the identity `run_id`.

        Raises:
            ValueError: If the dashboard holds no run with that identity. A
                View that names such a run was not told that the run is gone.
        """

        for run in self._runs:
            if run.run_id == run_id:
                return run

        raise ValueError(
            f"a View asked for a change to {run_label(run_id)}, which this dashboard does not "
            f"hold; it holds {', '.join(run_label(run.run_id) for run in self._runs)}"
        )

    @halt_gate
    def _handle_adjustment_start_request(self, run_id: RunId) -> None:
        """Tell the run named by a View that the user began an input on one of its dials.

        The run's own method passes the run's halt gate, so an exception
        raised there halts that run alone.

        Raises:
            ValueError: If the dashboard holds no such run (`_run_with`). The
                halt gate then halts every run.
        """

        self._run_with(run_id).start_adjustment()

    @halt_gate
    def _handle_setting_request(
        self, run_id: RunId, control: ControlInput, value: float, dial_input: DialInput
    ) -> None:
        """Ask the run that a View named to take `value` as its setting on `control`.

        `dial_input` says which kind of input applied the value, and so when
        its frame is drawn (`RunView.request_setting`).

        Raises:
            ValueError: If the dashboard holds no such run (`_run_with`). The
                halt gate then halts every run.
        """

        self._run_with(run_id).request_setting(control, value, dial_input)

    @halt_gate
    def _handle_preview_request(self, run_id: RunId, control: ControlInput, value: float) -> None:
        """Tell the run named by a View where its held dial stands.

        Raises:
            ValueError: If the dashboard holds no such run (`_run_with`). The
                halt gate then halts every run.
        """

        self._run_with(run_id).request_preview(control, value)

    @halt_gate
    def _handle_preview_end_request(self, run_id: RunId, control: ControlInput) -> None:
        """Tell the run named by a View that the preview `control` asked for is over.

        Raises:
            ValueError: If the dashboard holds no such run (`_run_with`). The
                halt gate then halts every run.
        """

        self._run_with(run_id).end_preview(control)

    @halt_gate
    def _let_go_of_held_dials(self) -> None:
        """Let go of every held dial in the Areas, applying nothing, and end its preview.

        The Areas ask for this before they are replaced
        (`AreaLayout.gestures_ended`). The dial that is held may be deleted
        with its View, and only that dial says when its preview is over. A
        preview left behind would show the future of a setting that nobody is
        choosing (`PL-DV2W`).
        """

        for view in self._dials_views():
            view.let_go()

    def _dials_views(self) -> tuple[ParameterControlsView, ...]:
        """The setting controls Views in the Areas."""

        return tuple(
            view for view in self._areas.views() if isinstance(view, ParameterControlsView)
        )

    @halt_gate
    def _handle_typed_setting_refusal(self, run_id: RunId, refusal: str) -> None:
        """Show in the banner of the run that a View named that a typed setting was dropped.

        Raises:
            ValueError: If the dashboard holds no such run (`_run_with`). The
                halt gate then halts every run.
        """

        self._run_with(run_id).refuse_typed_setting(refusal)

    def _halt_every_run(self, error: BaseException) -> None:
        """Halt every run on an exception in the dashboard, show each halt, then try to draw.

        An exception raised in the shared render path, or in one of the dashboard's own
        slots, belongs to no single run, so every run stops. Each run shows its halt
        before the dashboard tries to draw the frame. It shows the halt from its
        controller's record, which builds no compartment value. The frame may be what
        just failed, and it may fail again for the same cause. For example, two runs may
        have come to use different agents, or a snapshot's own values may be rejected. A
        halt shown only through the frame would then never be seen (`PL-25KS`, `PL-7DJK`).
        If presenting the frame fails afterwards, the halt is not undone.

        The case's panels are restated without the frame, for the same reason as the
        halts. The branch offer is restated from the case (`_restate_fork_panel`,
        `PL-MMNX`). The bookmark standings are restated from each run's controller
        (`_restate_bookmark_panel`, `PL-YHR3`). The trunk records that its dashboard
        failed, so the case then offers no branch at all. A branch opened now would be
        drawn by the same dashboard and could fail the same way (`PL-T2Q2`).

        Every View is then handed the runs and the case's panels with no frame
        (`_show_views_the_runs`). So the panels in the Areas show each halted run as its
        own panel shows it, and every control outside a run is written from the
        restated case, because each is inside a View. A run that was removed while
        frames fail is dropped from every View, and a View that a user chose while
        frames fail shows the runs (`PL-RF2S`). This comes after each run's halt and the
        restatements, so a View that raises cannot hide either (`PL-25KS`). A View that
        raises on this tick does not keep the tick from the Views after it
        (`AreaLayout.refresh`).

        The frame is then tried again. When it fails again, some Views may already have
        drawn it: the Views placed before a View that raised. Those Views would show that
        frame beside a run's own panel that shows the one before it. So whenever the
        second attempt fails, the Views are handed the runs once more, and every panel of
        a run shows the frame that the run's own panel shows. When every View drew the
        frame and a run's own panel then refused it, the panels have written their
        readouts from that frame and the frame is kept, so each chart keeps it
        (`_refresh_view`).

        One run's `show_halt` can raise after it has shown the halt, when its dials
        cannot be built. That exception does not stop the halt path. Every other run
        still shows its halt, every panel is restated, every View is handed the runs, and
        the dashboard tries to draw the frame. Only then does the first exception escape,
        so it still reaches the console rather than being hidden (`PL-TLH4`).

        Raises:
            Exception: The first exception raised by a run's `halt` or `show_halt`, by
                the failure log or by a View that was handed the runs, once
                everything above has been done.
        """

        # Everything after the flag is set is inside the `try`. If an exception
        # left the flag set, no later error would halt the runs.
        try:
            self._halting_every_run = True

            first_raised: Exception | None = None

            for run in self._runs:
                try:
                    run.halt(error, in_frame=True)
                except Exception as raised:
                    first_raised = first_raised or raised

            # The runs have stopped by now, so a failure to log cannot leave
            # one playing. The log is still written before anything is drawn.
            try:
                log_failure("Every run on the dashboard", error)
            except Exception as raised:
                first_raised = first_raised or raised

            # A kept frame that shows a held dial's preview is dropped before any
            # run shows its halt, so that each banner says the charts are withheld
            # (`run_presentation.kept_on_a_halt`).
            self._kept_frames = kept_on_a_halt(self._kept_frames)

            for run in self._runs:
                try:
                    run.show_halt()
                except Exception as raised:
                    first_raised = first_raised or raised

            self._restate_fork_panel()
            self._restate_bookmark_panel()

            try:
                self._show_views_the_runs()
            except Exception as raised:
                first_raised = first_raised or raised

            try:
                self._refresh_view()
            except Exception:
                # The frame failed again. Any View that drew it before it
                # failed shows a later frame than the runs' own panels, so
                # every View is handed the runs once more.
                try:
                    self._show_views_the_runs()
                except Exception as raised:
                    first_raised = first_raised or raised
        finally:
            self._halting_every_run = False

        if first_raised is not None:
            raise first_raised

    # -------------------------------------------------------------- timing

    def start_simulation_timer(self) -> None:
        """Start every run's step timer and the render timer."""

        for run in self._runs:
            run.start_simulation_timer()

        self._render_timer.start()

    def stop_timers(self) -> None:
        """Stop every run's step timer and the dashboard's own timers, as a test's teardown does."""

        for run in self._runs:
            run.stop_timers()

        self._render_timer.stop()
        self._input_frame_timer.stop()

    # ------------------------------------------------------------- reading

    def interface_text(self) -> tuple[InterfaceText, ...]:
        """Every string the dashboard holds, each marked with whether a user can see it now.

        This is the one definition of "on screen" that the whole-interface
        tests assert through (`PL-904Y`). It covers every label and every
        button, the name that assistive technology announces for each, every
        entry of every combo box, every window and dialog title, and the text
        that every View paints itself, such as its plot's axis titles
        (`View.painted_strings`). The hover readout is not standing text. The
        chart's own tests check it.

        It walks the window, and a dialog the dashboard opens is a child of
        it, so the walk reaches that too. Every View the dashboard holds is
        in the window, because the adapter deletes a View that no Area draws
        any more and keeps only its saved state (`PL-TH35`). So no string
        can move out of the walk's reach while it is still held. A window
        broken out of the main one (`ROADMAP.md` planned-milestone item 34,
        not yet built) is to be added to this walk when it is built.

        A string is visible when `_seen_by_reader` returns True for the
        widget that draws it. Of a combo box's entries, only the current one
        is visible. The rest are a click away and not on screen. The strings
        of a widget that stays hidden until its condition is met, and of a
        window that is minimized, are still held by the dashboard but are not
        visible.
        """

        return tuple(self._interface_text())

    def interface_strings(self) -> tuple[str, ...]:
        """Every string the dashboard holds, whether or not a user can see it now.

        The strings include what a screen reader is told and the screen does
        not show, such as a chart's description (`_spoken_text`). Use it to
        show that something is never said anywhere, since a hidden string can
        be shown at any moment. To show that a user is told something, use
        `visible_strings`.
        """

        return tuple(text.text for text in self._interface_text())

    def interface_texts(self) -> tuple[InterfaceText, ...]:
        """Every string `interface_strings` returns, with whether it is seen and who says it.

        The interface's wording test reads it, to tell a line only a screen
        reader is told from the same words on screen (`PL-96MX`).
        """

        return tuple(self._interface_text())

    def visible_strings(self) -> tuple[str, ...]:
        """The strings a user can see now, in every window the dashboard owns.

        Use it to show that a user is told something. A string in a hidden
        widget is not among them, and nor is one only a screen reader is told.
        """

        return tuple(text.text for text in self._interface_text() if text.visible)

    def _interface_text(self) -> Iterator[InterfaceText]:
        window = self.window()
        yield InterfaceText(window.windowTitle(), _seen_by_reader(window))

        for view, text in self._areas.painted_strings():
            yield InterfaceText(text, _seen_by_reader(view))

        for widget in (self, *self.findChildren(QWidget)):
            yield from _widget_text(widget)
            yield from _spoken_text(widget)
