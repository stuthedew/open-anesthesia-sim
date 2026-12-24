"""Shared constants and helpers for the dashboard's integration tests in this directory.

The tests were one file, `tests/integration/test_simulation_view.py`, until `PL-1FPR` split them by
the behavior each checks. This module holds what more than one of the new files uses. Its
description of the whole suite follows.

The dashboard, driven headless against real runs.

`app/run_view.py` and `app/simulation_view.py` are the half of the dashboard
that uses the toolkit. `app/dashboard_frame.py` settles every string and every
per-tick claim without a toolkit, and `tests/unit/test_dashboard_frame.py`
tests that half. These tests cover the other half, against real
`SimulationController`s, under the `offscreen` platform that
`tests/conftest.py` selects. They check that the widgets say what the frame
said, and that a control a user moves changes the run it belongs to and no
other. They check that the two timer slots keep the stepping and the drawing
separate. They also check that a refusal is shown as a notice, while an
exception raised by the run halts it.

The tests were ported claim by claim from the Flet suite that this file
replaces (`PL-25KS`). Each surviving test keeps its name where a closed item's
verify line greps for it. Flet's own mechanism is not carried over: the
wire-protocol patch counts, the per-point tooltip objects and the control
identity across frames. The one count that survives is
`SimulationView.presented_frames`, because the coalescing rule (`PL-R2YM`) is
about that count.

The dashboard is shown at one fixed size before its first presentation. A
frame is assembled from the plot's laid-out width, and a widget with no size
has no pixels for the hover to measure against.
"""

import ast
import importlib
import pkgutil
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Final, NoReturn

import pytest
from PySide6 import QtWidgets
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QBrush, QColor, QFocusEvent
from PySide6.QtWidgets import (
    QAbstractButton,
    QAbstractSlider,
    QAbstractSpinBox,
    QApplication,
    QComboBox,
    QDialog,
    QLabel,
    QLayout,
    QLineEdit,
    QListWidget,
    QScrollArea,
    QWidget,
)

import anesthesia_sim.app
from anesthesia_sim.app.bookmarks import MacTarget, TimeBookmark
from anesthesia_sim.app.chart_time_base import ChartTimeBase
from anesthesia_sim.app.controller import BranchedCase, SimulationController, SimulationSnapshot
from anesthesia_sim.app.dashboard_frame import (
    READOUT_PANELS,
    SIMULATION_TICK_INTERVAL_MS,
    WITHHELD_ACCOUNTING,
    ComparedRuns,
    accounting,
    run_label,
    slider_position,
)
from anesthesia_sim.app.formatting import (
    CONCENTRATION_DISPLAY_DECIMALS,
    FLOW_DISPLAY_DECIMALS,
    format_elapsed,
)
from anesthesia_sim.app.qt_widgets import BookmarksPanel, ForkPanel, MarkEditor, ParameterSlider
from anesthesia_sim.app.run_series import RecordedQuantity
from anesthesia_sim.app.run_surfaces import AccountingPanel, ParameterControls
from anesthesia_sim.app.run_view import RunView
from anesthesia_sim.app.simulation_view import SimulationView
from anesthesia_sim.app.view_registry import (
    AGENT_ACCOUNTING,
    AGENT_COST,
    BOOKMARKS,
    BRANCH,
    COMPARTMENT_SCHEMATIC,
    CONCENTRATION_CHART,
    PARAMETER_CONTROLS,
    REGISTERED,
    WASH_IN,
)
from anesthesia_sim.app.views import (
    AccountingView,
    BookmarksView,
    BranchView,
    ConcentrationView,
    ParameterControlsView,
    RunDials,
    WashInView,
)
from anesthesia_sim.core.agent_amount import AgentAmount
from anesthesia_sim.core.agent_simulation_validation import (
    AgentSimulationValidationResult,
    AgentSimulationValidator,
)
from anesthesia_sim.core.alveolar import AlveolarCompartment
from anesthesia_sim.core.blood_flow import PerfusionFraction
from anesthesia_sim.core.concentration import Fraction, MacMultiple
from anesthesia_sim.core.exceptions import SimulationNumericalError
from anesthesia_sim.core.governing_equations import ALVEOLAR_FRACTION
from anesthesia_sim.core.simulation_step import SIMULATION_STEP_S
from anesthesia_sim.core.stored_states import StoredStates
from anesthesia_sim.core.supported_ranges import CaseInstant, FreshGasFlow
from anesthesia_sim.core.tissue import TissueGroup
from anesthesia_sim.core.units import MILLISECONDS_PER_SECOND
from anesthesia_sim.core.uptake_system import AgentUptakeSystem
from anesthesia_sim.layout.model import LayoutModel
from anesthesia_sim.layout.run_identity import RunId, SessionToken
from anesthesia_sim.layout.tree import Area, AreaId, Orientation, Split, Window
from anesthesia_sim.layout.workspace import Origin, Workspace, WorkspaceName, WorkspaceSet

#: The Areas that tests read by number, row by row from the top. The
#: parameter controls run across the top. Under them, the concentration chart
#: sits over the F_A/F_I plot, beside the accounting. That was the dashboard's
#: layout before it began opening on the shipped Workspaces (`PL-2KXB`). The
#: bookmarks and the branch control share the row under that, where that
#: layout had them before they became Views (`PL-9YPR`).
_ARRANGED_ROWS: Final[tuple[Area | Split, ...]] = (
    Area(AreaId(4), PARAMETER_CONTROLS),
    Split(
        Orientation.ROW,
        (0.82, 0.18),
        (
            Split(
                Orientation.COLUMN,
                (0.55, 0.45),
                (Area(AreaId(1), CONCENTRATION_CHART), Area(AreaId(3), WASH_IN)),
            ),
            Area(AreaId(2), AGENT_ACCOUNTING),
        ),
    ),
    Split(Orientation.ROW, (0.5, 0.5), (Area(AreaId(5), BOOKMARKS), Area(AreaId(6), BRANCH))),
)

#: The share of the window's height each row of `_ARRANGED_ROWS` takes, and
#: then the row of every other registered View.
_ARRANGED_ROW_SHARES: Final = (0.15, 0.5, 0.15)
_LAST_ROW_SHARE: Final = 0.2


def _areas_of(node: Area | Split) -> tuple[Area, ...]:
    """Every Area under `node`, in the order the tree holds them."""

    if isinstance(node, Area):
        return (node,)

    return tuple(area for child in node.children for area in _areas_of(child))


def _every_view() -> WorkspaceSet:
    """Return one Workspace that holds every View this build registers, each in its own Area.

    The Areas in `_ARRANGED_ROWS` keep their numbers, because tests choose a
    View for an Area by its number. Every registered kind that those rows
    leave out stands in one more row at the foot, numbered on from them. The
    kinds are read from the registry, so a kind registered later is in the
    Workspace with no edit here, and every test that restates a run's state
    builds it (`PL-B8DL`).
    """

    placed = {area.view for row in _ARRANGED_ROWS for area in _areas_of(row)}
    rest = tuple(
        Area(AreaId(7 + index), kind)
        for index, kind in enumerate(kind for kind in REGISTERED if kind not in placed)
    )
    rows: tuple[Area | Split, ...] = _ARRANGED_ROWS
    shares: tuple[float, ...] = _ARRANGED_ROW_SHARES

    if len(rest) == 1:
        rows, shares = (*rows, rest[0]), (*shares, _LAST_ROW_SHARE)
    elif rest:
        last = Split(Orientation.ROW, (1 / len(rest),) * len(rest), rest)
        rows, shares = (*rows, last), (*shares, _LAST_ROW_SHARE)

    total = sum(shares)
    tree = Split(Orientation.COLUMN, tuple(share / total for share in shares), rows)
    layout = LayoutModel((Window(tree),), AreaId(7 + len(rest)))

    return WorkspaceSet((Workspace(WorkspaceName("Every View"), Origin.mine(), layout),), 0)


#: One Workspace that holds every View this build registers (`_every_view`).
#: Each test then finds the View it reads, whichever Workspace is shipped
#: first.
_EVERY_VIEW = _every_view()

#: The size of a window in which every Area of `every_registered_view` is large
#: enough for its View, so that each View is drawn and none is replaced by the
#: notice that its Area is too small.
EVERY_REGISTERED_VIEW_SIZE_PX: Final = (2400, 3600)


def every_registered_view() -> WorkspaceSet:
    """Return one Workspace that shows every registered kind of View, each in an Area of its own.

    The kinds are read from the registry, so a kind registered later is in the
    Workspace with no edit here. The two color tests build it, so that a
    control added to any View is in their walk (`PL-R51H`). The Areas stand in
    rows of two. An odd last kind takes a row to itself.
    """

    areas = tuple(Area(AreaId(number), kind) for number, kind in enumerate(REGISTERED, start=1))
    rows: list[Area | Split] = []

    for first in range(0, len(areas), 2):
        pair = areas[first : first + 2]
        rows.append(pair[0] if len(pair) == 1 else Split(Orientation.ROW, (0.5, 0.5), pair))

    tree = Split(Orientation.COLUMN, (1.0 / len(rows),) * len(rows), tuple(rows))
    layout = LayoutModel((Window(tree),), AreaId(len(areas) + 1))

    return WorkspaceSet((Workspace(WorkspaceName("Every View"), Origin.mine(), layout),), 0)


def built_view_kinds(view: SimulationView) -> list[str]:
    """Return the class name of each View the dashboard draws now, sorted."""

    return sorted(type(drawn).__name__ for drawn in view.layout_container.views())


def interface_dialog_classes() -> frozenset[str]:
    """Return the full class name of every dialog that `src/anesthesia_sim/app/` can open.

    A dialog reaches the interface in one of two ways, and both are counted, so
    a dialog added later is found with no edit here and the two color tests
    fail until they open it (`PL-VHBW`).

    1. The package defines a subclass of `QDialog`. Every module is imported,
       and the subclasses of `QDialog` are walked to any depth.
    2. The package calls one of Qt's own dialog classes, such as
       `QMessageBox(...)` or `QFileDialog.getOpenFileName(...)`. Each module's
       source is parsed for such a call. A call on `QDialog` itself, such as
       `QDialog.accept(self)`, calls a base method and builds no dialog.
    """

    package = anesthesia_sim.app.__name__
    modules = [
        importlib.import_module(module.name)
        for module in pkgutil.iter_modules(anesthesia_sim.app.__path__, f"{package}.")
    ]

    found: set[str] = set()
    pending: list[type[QDialog]] = [QDialog]

    while pending:
        for subclass in pending.pop().__subclasses__():
            pending.append(subclass)

            if subclass.__module__.startswith(f"{package}."):
                found.add(dialog_class_name(subclass))

    qt_dialogs = {
        name
        for name in dir(QtWidgets)
        if isinstance(getattr(QtWidgets, name), type)
        and issubclass(getattr(QtWidgets, name), QDialog)
    }

    for module in modules:
        assert module.__file__ is not None, f"{module.__name__} has no source file to parse"
        tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))

        for call in (node for node in ast.walk(tree) if isinstance(node, ast.Call)):
            callee = call.func
            built = _named(callee)

            if built not in qt_dialogs and isinstance(callee, ast.Attribute):
                built = _named(callee.value)
                built = None if built == "QDialog" else built

            if built is not None and built in qt_dialogs:
                found.add(dialog_class_name(getattr(QtWidgets, built)))

    return frozenset(found)


def dialog_class_name(kind: type) -> str:
    """Return a class's module and name, so that two dialogs of one name in two modules differ."""

    return f"{kind.__module__}.{kind.__qualname__}"


def _named(node: ast.expr) -> str | None:
    """Return the name a bare or dotted reference ends in, such as `QMessageBox`."""

    if isinstance(node, ast.Name):
        return node.id

    if isinstance(node, ast.Attribute):
        return node.attr

    return None


def open_every_dialog(view: SimulationView) -> tuple[QDialog, ...]:
    """Open each dialog the interface defines, through the action that opens it in the app.

    A dialog is built only when a user is asked a question, so a walk of the
    dashboard at rest reaches none of them (`PL-VHBW`). Each one is opened as
    a user opens it, so it is parented and declared exactly as on screen,
    and a walk of `view`'s children reaches it.

    1. `NewCaseDialog` asks before a recorded run is discarded for another
       agent. It is opened by choosing another agent in the first run, so
       that run must already hold a recorded run.
    2. `WorkspaceQuestionDialog` asks before the Workspaces are changed. It
       is opened by choosing "Reset all layouts" from the Workspace strip.

    Returns:
        The open dialogs. The caller compares their classes with
        `interface_dialog_classes`, so that a dialog this function does not
        open fails there.
    """

    run = view.runs[0]
    running = run.snapshot().agent_id
    combo = run._agent_dropdown
    other = next(
        agent
        for agent in (combo.itemData(index) for index in range(combo.count()))
        if agent is not None and agent != running
    )
    _select_agent(run, other)
    strip = view.tab_strip
    _restore, reset_all = strip.default_operations()
    strip.choose(reset_all)

    new_case, workspace_question = run._new_case_dialog, strip.question

    assert new_case is not None, "choosing another agent asked nothing: the run holds no record"
    assert workspace_question is not None, "Reset all layouts asked nothing"

    return (new_case, workspace_question)


# The identities that a dashboard gives the first runs it places, in order.
# They render as "Run 1", "Run 2" and "Run 3". A run is named from its identity,
# not from where it is drawn (`PL-7Z84`).
TEST_SESSION = SessionToken("0" * 32)
RUN_IDS = tuple(RunId(TEST_SESSION, number) for number in (1, 2, 3))
FIRST_RUN, SECOND_RUN = RUN_IDS[:2]
COMPARED = ComparedRuns(run_label(FIRST_RUN), run_label(SECOND_RUN))


# The size every dashboard here is shown at: wide enough for the seven
# readouts to stand side by side and for a chart column with pixels to
# measure hover distances in.
_WINDOW_WIDTH_PX = 1400
_WINDOW_HEIGHT_PX = 1000
# A window tall enough that the concentration plot has its preferred height,
# `theme.CHART_HEIGHT`, in the test Workspace (`PL-CBYS`).
_TALL_WINDOW_HEIGHT_PX = 2800

#: The two required glosses, restated rather than imported so an edit to the
#: application cannot move both sides of the assertion at once.
_ALVEOLAR_METRIC_QUALIFIER = "end-tidal-equivalent"
#: Any spelling of end-tidal not followed by the hedge, anywhere on screen,
#: and the abbreviations that clinicians and anesthesia monitors use for it
#: (`PL-86VL`). "ET" and "FET" count at the start of a word unless another
#: capital follows, so "ET2.1%" and "ETsevo" count and "FETCH" does not. "Et"
#: counts unless a small letter follows, so "Et1.8", "EtSevo" and "EtAA" count
#: and "Etc" does not. A small "et" counts only when a capital or a digit
#: follows, as in "etSev", so that "et" inside a word such as "Reset" is not one.
# regex: a search through free interface text for a word and its capitalized
# abbreviations, where whether a letter follows decides the match. No parser
# reads this text, and a string method cannot test the following letter.
_UNHEDGED_END_TIDAL = re.compile(
    r"(?i:end[\s-]?tidal)(?!-equivalent)|\bF?ET(?![A-Z])|\bEt(?![a-z])|\bet(?=[A-Z0-9])"
)

#: A word that negates a wake-up phrase. It hedges the phrase only when it
#: stands in the phrase's own clause and among the few words just before it,
#: because a negation's reach is short and ends at the end of its clause, as
#: NegEx ends it at the end of the sentence (`PL-86VL`). "Modeled, not
#: measured, predicted wake" is therefore not hedged: the "not" belongs to
#: "measured".
_NEGATIONS = frozenset({"not", "never", "no", "cannot"})

#: How many words before a wake-up phrase a negation may stand and still
#: govern it. "does not predict a time to wake" puts "not" three words before
#: the phrase. Four allows one more word, such as an adverb, and no more.
_NEGATION_REACH_WORDS = 4

#: Where a clause ends: a sentence's end, a semicolon, a colon, a comma, a dash
#: or a new line. Each is turned into a new line, and the text is split there.
_CLAUSE_ENDS_TO_NEW_LINE = str.maketrans(dict.fromkeys(".;:!?,\u2014\u2013", "\n"))

#: Phrases that would state a time to wake up as a prediction for this patient.
_WAKE_PREDICTIONS = (
    "time to wake",
    "time to awaken",
    "wake-up time",
    "wakeup time",
    "emergence time",
    "time to emergence",
    "predicted wake",
    "will wake",
)


def _unhedged_wake_predictions(text: str) -> list[str]:
    """Each wake-up prediction in `text` with no negation just before it in its own clause."""

    found: list[str] = []

    clauses = text.lower().replace(" - ", "\n").translate(_CLAUSE_ENDS_TO_NEW_LINE).split("\n")

    for clause in clauses:
        for phrase in _WAKE_PREDICTIONS:
            start = clause.find(phrase)
            while start != -1:
                words_before = clause[:start].split()[-_NEGATION_REACH_WORDS:]
                if _NEGATIONS.isdisjoint(word.strip("'\"()") for word in words_before):
                    found.append(phrase)
                start = clause.find(phrase, start + 1)

    return found


#: The index of each readout panel in the row, from the table the widgets are
#: built from, so a test names a compartment rather than a column number.
_READOUT_INDEX = {panel.quantity: index for index, panel in enumerate(READOUT_PANELS)}
_CLOCK_INDEX = _READOUT_INDEX[None]


#: The dashboards that `_shown_view` built and has not yet deleted. A view left
#: to the garbage collector is deleted whenever a collection happens to run.
#: That can be inside a later test's `show()`, or at interpreter shutdown after
#: Qt's own statics have gone. Either one is a fatal error rather than a test
#: failure. So each view is kept here and deleted deliberately, before the next
#: dashboard is shown. `_torn_down_views` deletes the last one. Each time, the
#: event loop is still able to deliver the deferred deletion. The views are
#: deleted one at a time rather than all at the end, because draining a hundred
#: deferred deletions in one call took twenty seconds, and one takes twenty
#: milliseconds.
_SHOWN_VIEWS: list[SimulationView] = []


def _delete_shown_views(application: QApplication) -> None:
    for view in _SHOWN_VIEWS:
        view.stop_timers()
        view.close()
        view.deleteLater()

    _SHOWN_VIEWS.clear()
    application.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    application.processEvents()


# ------------------------------------------------------------------ helpers


def _fork_panel(view: SimulationView) -> ForkPanel:
    """The branch control in the dashboard's first Area that shows the branch View."""

    panel = next(v for v in view.layout_container.views() if isinstance(v, BranchView)).panel
    assert panel is not None, "the branch View holds no control: the dashboard has no case"

    return panel


def _marks_panel(view: SimulationView) -> BookmarksPanel:
    """The lists of marks in the dashboard's first Area that shows the bookmarks View."""

    panel = next(v for v in view.layout_container.views() if isinstance(v, BookmarksView)).panel
    assert panel is not None, "the bookmarks View has not drawn its first frame"

    return panel


def _concentration(view: SimulationView) -> ConcentrationView:
    """The concentration chart View in the dashboard's first Area that shows one."""

    return next(v for v in view.layout_container.views() if isinstance(v, ConcentrationView))


def _accounting(view: SimulationView) -> AccountingView:
    """The agent accounting View in the dashboard's first Area that shows one."""

    return next(v for v in view.layout_container.views() if isinstance(v, AccountingView))


def _wash_in(view: SimulationView) -> WashInView:
    """The F_A/F_I View in the dashboard's first Area that shows one."""

    return next(v for v in view.layout_container.views() if isinstance(v, WashInView))


def _advance(controller: SimulationController, seconds: int) -> None:
    for _ in range(seconds // SIMULATION_STEP_S):
        controller.advance()


def _advance_to(controller: SimulationController, elapsed_s: int) -> None:
    while controller.snapshot().elapsed_s < elapsed_s:
        controller.advance()


def _shown_view(
    application: QApplication,
    *controllers: SimulationController,
    width_px: int = _WINDOW_WIDTH_PX,
    case: BranchedCase | None = None,
    height_px: int = _WINDOW_HEIGHT_PX,
    workspaces: WorkspaceSet = _EVERY_VIEW,
) -> SimulationView:
    """A dashboard over these runs, shown at the fixed size and presented once.

    The order is the one `main.py` follows: show, let the layout settle, then
    present, because the first frame reads the plot's laid-out width.
    """

    _delete_shown_views(application)
    view = SimulationView(controllers, case=case, workspaces=workspaces)
    _SHOWN_VIEWS.append(view)
    view.resize(width_px, height_px)
    view.show()
    application.processEvents()
    view.present(False)

    return view


def _settle(application: QApplication) -> None:
    """Deliver the deferred deletions and events an action has posted."""

    application.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    application.processEvents()


def _leave_the_box(card: ParameterSlider) -> None:
    """Send this card's box the focus-out event that Qt delivers on a Tab out of it.

    A test that left the box with `QTest.keyClick(card.entry, Qt.Key.Key_Tab)`
    depended on which window the platform had made active, because Qt moves the
    keyboard focus only inside the active window (`QWidget::setFocus`,
    https://doc.qt.io/qt-6/qwidget.html). So the box never lost the focus, and
    never applied or refused its text, whenever an earlier test had left
    another window active. Five runs of CI failed that way, one of them on
    `main` (`PL-R4W9`, `PL-6FPQ`, `PL-BMC3`). The box applies or refuses its
    text in `focusOutEvent`, which this event reaches as a real Tab does, so a
    test that leaves the box this way exercises the same code and no longer
    rests on which window is active. What it does not reproduce is the focus move
    itself: a real Tab has already given the focus to the next control, while
    after this event the box still holds it in an active window and hands it to
    its own slider. So this helper says nothing about where the keyboard lands.
    `test_a_focus_move_past_the_open_list_leaves_the_box_as_a_tab_does` in
    `tests/integration/test_qt_widgets.py` presses the real key, in a window
    that its own fixture activates.
    """

    QApplication.sendEvent(
        card.entry, QFocusEvent(QEvent.Type.FocusOut, Qt.FocusReason.TabFocusReason)
    )


def _widest_chord_px(view: SimulationView) -> int:
    """The widest gap, in plot pixels, between two consecutive drawn alveolar instants."""

    chart = _concentration(view).chart
    times, percents = chart.drawn_points(0, RecordedQuantity.ALVEOLAR)
    xs = [
        chart.plot_pixel(time_s, percent)[0]
        for time_s, percent in zip(times, percents, strict=True)
    ]

    return max(right - left for left, right in zip(xs, xs[1:], strict=False))


def _page_of(view: SimulationView) -> QWidget:
    """The whole page the dashboard lays itself out on.

    It holds the unconditional region at the top, the scrolling middle and
    the use disclaimer at the foot (`PL-NNML`).
    """

    page = view.findChild(QWidget, "dashboardPage")
    assert page is not None, "the dashboard has no page"

    return page


def _middle_of(view: SimulationView) -> tuple[QScrollArea, QWidget]:
    """The scroll area between the region and the disclaimer, and the middle it scrolls."""

    scroll = view.findChild(QScrollArea)
    assert scroll is not None, "the dashboard has no scroll area"
    middle = scroll.widget()
    assert middle is not None, "the scroll area holds no middle"

    return scroll, middle


def _dashboard_of(run: RunView) -> SimulationView:
    """The dashboard that holds `run`."""

    dashboard = run.parent()
    assert isinstance(dashboard, SimulationView), "the run is on no dashboard"

    return dashboard


def _setting_controls(view: SimulationView) -> ParameterControlsView:
    """The setting controls View in the dashboard's first Area that shows one."""

    return next(v for v in view.layout_container.views() if isinstance(v, ParameterControlsView))


def _failure_details(run: RunView) -> str:
    """Return the details under a failed run's banner, which name the exception that stopped it.

    The banner gives the user plain words for the kind of failure, and the
    exception's own message is shown only in these details (`PL-XWCH`).
    """

    details = run._failure_details.details()
    assert details is not None, "the run shows no details of a failure"

    return details


def _setting_row(run: RunView) -> RunDials:
    """A run's place in the first setting controls View of the dashboard that holds the run."""

    dashboard = _dashboard_of(run)

    return _setting_controls(dashboard).rows[dashboard.runs.index(run)]


def _dials(run: RunView) -> ParameterControls:
    """A run's four dials, in the first setting controls View of the dashboard that holds the run.

    A run holds no dial of its own. Each setting controls View builds the
    dials of every displayed run, and writes them from the run's
    presentation on every tick (`PL-RF2S`).
    """

    controls = _setting_row(run).controls
    assert controls is not None, "the View shows no dials for this run"

    return controls


def _accounting_panel(run: RunView) -> AccountingPanel:
    """A run's accounting panel, in the first accounting View of the run's dashboard."""

    dashboard = _dashboard_of(run)

    return _accounting(dashboard).panels[dashboard.runs.index(run)]


def _record_panels(run: RunView) -> tuple[QWidget, QWidget]:
    """The accounting and control-change panels of a run on the page, in that order.

    The accounting panel is in the sidebar beside the charts, where the
    accounting View builds it. The control-change panel is in the
    unconditional region (`PL-NWTM`). The control-change panel is found
    through the heading placed in it, not through the run's build method. So
    the tests below measure what the page holds, whatever that method
    returns. A second call to the method that built both panels used to build
    new panels with no parent and move the run's live labels into them
    (`PL-N67T`).
    """

    timeline = run._control_timeline_heading_text.parentWidget()
    assert timeline is not None, "the control-change heading is in no panel"

    return _accounting_panel(run), timeline


def _setting_sections(view: SimulationView) -> list[QWidget]:
    """Each run's setting controls, in the first Area that shows the parameter controls."""

    return list(_setting_controls(view).rows)


#: How many ticks of the run loop pass for each step of a run played at real
#: time. `test_simulation_view_loops.py` checks the count against a literal,
#: in its test of the run loop at real time.
_TICKS_PER_STEP_AT_REAL_TIME: Final = (
    SIMULATION_STEP_S * MILLISECONDS_PER_SECOND // SIMULATION_TICK_INTERVAL_MS
)


def _ticks(run: RunView, ticks: int) -> None:
    """Fire the run's tick slot `ticks` times, as its timer does every 100 ms."""

    for _ in range(ticks):
        run.step_tick()


def _steps(run: RunView, steps: int) -> None:
    """Fire the tick slot for as long as a run at real time takes to be owed `steps` steps.

    A tick owes a run played at real time 100 ms of simulated time, and a step
    is one second. So the run takes one step on every tenth tick, and `steps`
    steps take ten times as many ticks. That count holds for a run that is
    playing at 1x, is not held, and was owed nothing when the ticks began. A
    test at another rate fires its ticks with `_ticks`.
    """

    _ticks(run, steps * _TICKS_PER_STEP_AT_REAL_TIME)


def _read_the_alveolar_quotient_as(monkeypatch: pytest.MonkeyPatch, quotient: float) -> None:
    """Make the snapshot and the stepper alike read `quotient` as the alveolar fraction.

    No supported setting produces a fraction outside 0 to 1
    (`core/concentration.py`), and a run stores only a state whose fractions
    it has checked. So the fraction is replaced where it is read. The
    snapshot, the chart and the marks read a stored state
    (`core/stored_states.py`), and the stepper reads the compartment.
    """

    stored_state_at = StoredStates.state_at

    def state_at(record: StoredStates, instant_s: CaseInstant) -> tuple[float, ...]:
        state = list(stored_state_at(record, instant_s))
        state[ALVEOLAR_FRACTION] = quotient

        return tuple(state)

    monkeypatch.setattr(StoredStates, "state_at", state_at)
    monkeypatch.setattr(
        AlveolarCompartment, "partial_pressure_fraction", property(lambda compartment: quotient)
    )


def _readout_value(run: RunView, quantity: RecordedQuantity) -> str:
    return run._readout_row.panels[_READOUT_INDEX[quantity]].value_label.text()


def _hold_thumb(control: ParameterSlider, value: float, decimals: int) -> None:
    """Press a slider's thumb and drag it to `value`, without releasing it."""

    control.slider.setSliderDown(True)
    control.slider.setSliderPosition(slider_position(value, decimals))


def _drag(control: ParameterSlider, value: float, decimals: int) -> None:
    """Move a slider the way a user's drag moves it, through the QSlider itself.

    The move goes through the control that the run actually holds and the
    signal it actually wired. So the tests check the wiring as well as the
    effect. A handler bound to the wrong run is exactly the mistake that a
    comparison of two runs has to guard against. The thumb is pressed, moved
    and released, so the value is applied at the release as a user's drag
    applies it (`PL-5B1N`).
    """

    _hold_thumb(control, value, decimals)
    control.slider.setSliderDown(False)


def _set_fresh_gas_flow(run: RunView, flow_l_min: float) -> None:
    _drag(_dials(run)._fresh_gas_flow_slider, flow_l_min, FLOW_DISPLAY_DECIMALS)


def _set_delivered_percent(run: RunView, percent: float) -> None:
    _drag(_dials(run)._delivered_concentration_slider, percent, CONCENTRATION_DISPLAY_DECIMALS)


def _select_playback_rate(run: RunView, multiplier: int) -> None:
    combo = run._playback_rate_dropdown
    index = combo.findData(multiplier)
    assert index >= 0, f"the playback control does not offer {multiplier}x"
    combo.setCurrentIndex(index)


def _chosen_time_base(view: SimulationView) -> ChartTimeBase | None:
    """The window the concentration chart draws next, None for "Fit run"."""

    request = _concentration(view).frame_request()
    assert request is not None

    return request.window.time_base


def _select_time_base(view: SimulationView, key: str) -> None:
    combo = _concentration(view).time_base_selector
    index = combo.findData(key)
    assert index >= 0, f"the time-base control does not offer {key!r}"
    combo.setCurrentIndex(index)


def _set_trace_shown(
    application: QApplication, view: SimulationView, quantity: RecordedQuantity, shown: bool
) -> None:
    """Check or uncheck one compartment in the legend, as a user clicking would.

    The change goes through the box, which is the route a click takes. The
    legend makes a request, and the dashboard's decision is what both the
    boxes and the chart then show (`PL-VN6M`). Once the two-compartment cap is
    in force, that decision keeps what was just asked for and drops the
    oldest selection.
    """

    _concentration(view).legend.set_compartment_shown(quantity, shown)
    application.processEvents()


def _paused_run_with_history(elapsed_s: int = 60) -> SimulationController:
    """A real, paused run holding both elapsed time and a recorded input.

    The run has both on purpose. `SimulationSnapshot.has_recorded_run` checks
    the two together, and a fixture that carried only one would leave the
    other untested by every test built on it.
    """

    controller = SimulationController()
    controller.start()
    _advance_to(controller, elapsed_s)
    controller.set_fresh_gas_flow(FreshGasFlow(2.0))
    controller.pause()

    return controller


def _branched_case(elapsed_s: int = 60) -> BranchedCase:
    """A case whose trunk is paused with a recorded run and two instants to fork at.

    `_paused_run_with_history` records one setting change, so the trunk holds
    a keyframe at induction and another at `elapsed_s`. Those two instants are
    what `BranchedCase.fork_points_s` offers.
    """

    return BranchedCase(_paused_run_with_history(elapsed_s))


def _case_view(
    application: QApplication,
    case: BranchedCase,
    width_px: int = _WINDOW_WIDTH_PX,
    height_px: int = _WINDOW_HEIGHT_PX,
) -> SimulationView:
    """A dashboard opened over a case's trunk, the way `main()` opens one."""

    return _shown_view(application, case.trunk, width_px=width_px, height_px=height_px, case=case)


def _offered_fork_instants(view: SimulationView) -> tuple[float, ...]:
    """The instants the permanent selector holds, in the order it holds them."""

    selector = _fork_panel(view).point_selector

    return tuple(float(selector.itemData(index)) for index in range(selector.count()))


def _take_fork(view: SimulationView, instant_s: float) -> None:
    """Choose an offered instant in the branch control and press its button.

    `findData` returns the first entry at that instant. Where a mark is also
    set at the same instant, that entry is the recorded control event, because
    `fork_offer` lists the control event first.
    """

    panel = _fork_panel(view)
    index = panel.point_selector.findData(instant_s)
    assert index >= 0, f"the branch control does not offer {instant_s} s"
    panel.point_selector.setCurrentIndex(index)
    panel.take_button.click()


def _select_fork_entry(view: SimulationView, label: str) -> None:
    """Choose the branch control's entry that reads `label`, as a user picks it by its words."""

    selector = _fork_panel(view).point_selector
    index = selector.findText(label)
    assert index >= 0, (
        f"the branch control offers no {label!r}; it offers "
        f"{[selector.itemText(row) for row in range(selector.count())]}"
    )
    selector.setCurrentIndex(index)


# The mark the halt tests stop the trunk on: later than the keyframe
# `_branched_case` records at 60 s, so the instant a branch opens at is not one
# of the trunk's keyframes and cannot be confused with one.
_HALT_MARK_S = 80

# A budget rather than "step until it stops": a test that fails by hanging
# reports nothing. 80 s from the trunk's 60 s is 20 steps, so this is ample.
_TRUNK_STEP_BUDGET = 1000


def _halted_trunk_case(application: QApplication) -> tuple[BranchedCase, SimulationView]:
    """A case whose trunk ran onto a mark the user set and is standing on it.

    The sequence `docs/ARCHITECTURE.md` § "How a user takes one" describes,
    in the order a user does it: the trunk has a recorded run and a keyframe
    at 60 s, the user marks a later instant, and the run is stepped until
    the mark halts it. The frame is drawn afterwards, so the panel under test
    is the one a user would be looking at.
    """

    case = _branched_case()
    view = _case_view(application, case)
    case.trunk.add_time_bookmark(TimeBookmark(CaseInstant(_HALT_MARK_S), "the decision point"))
    case.trunk.start()

    for _ in range(_TRUNK_STEP_BUDGET):
        if case.trunk.snapshot().bookmark_halt is not None:
            break

        case.trunk.advance()
    else:
        raise AssertionError(
            f"the trunk ran {_TRUNK_STEP_BUDGET} steps without halting on the mark at "
            f"{_HALT_MARK_S} s; it stands at {case.trunk.snapshot().elapsed_s} s"
        )

    view.present(False)

    return case, view


# The rewind tests' trunk records one setting change at 30 s and is paused at
# 120 s. So a mark between the two lies behind the trunk's clock, at an instant
# for which the trunk holds no keyframe. That is the case `PL-W4XQ` asked for,
# and only a branch taken at a mark can open there.
_REWIND_CHANGE_S = 30
_REWIND_PAUSE_S = 120

# The mark set behind that clock. A mark's instant is a whole second, so a
# branch taken at the mark opens at the instant the user typed.
_BEHIND_MARK_S = 75

# What the selector says for that mark, restated rather than built from
# `MARK_FORK_LABEL_TEMPLATE`, so an edit to the template cannot move both sides
# of an assertion at once.
_BEHIND_MARK_LABEL = f"{format_elapsed(_BEHIND_MARK_S)}, on your mark"


def _rewind_case(application: QApplication) -> tuple[BranchedCase, SimulationView, TimeBookmark]:
    """A case whose trunk is paused past a setting change, marked behind its clock.

    This is the owner's sequence at the scale of minutes. A user paused at
    3 h marks 1 h, to go back and try something else there. The mark is set
    after the clock has passed it, so no step crossed it and the trunk never
    halted on it. The frame is drawn afterwards, so the panel is the one a
    user would be looking at.
    """

    trunk = SimulationController()
    trunk.start()
    _advance_to(trunk, _REWIND_CHANGE_S)
    trunk.set_fresh_gas_flow(FreshGasFlow(2.0))
    _advance_to(trunk, _REWIND_PAUSE_S)
    trunk.pause()
    case = BranchedCase(trunk)
    view = _case_view(application, case)
    mark = TimeBookmark(CaseInstant(_BEHIND_MARK_S), "what if")
    case.trunk.add_time_bookmark(mark)
    view.present(False)

    return case, view, mark


def _select_agent(run: RunView, agent_id: str) -> None:
    """Pick an agent from the selector, through the combo's own signal."""

    combo = run._agent_dropdown
    index = combo.findData(agent_id)
    assert index >= 0, f"the selector does not offer {agent_id!r}"

    if index == combo.currentIndex():
        # A combo reports no change when the same item is chosen again. A
        # user who opens and closes it on the running agent still triggers
        # the handler, so the helper calls the handler directly.
        run._handle_agent_change(index)
    else:
        combo.setCurrentIndex(index)


def _colour_name(value: object) -> str:
    """One spelling for a color however the widget layer stores it."""

    if isinstance(value, QBrush):
        value = value.color()

    if isinstance(value, QColor):
        return value.name().lower()

    return QColor(str(value)).name().lower()


def _identity_controls(run: RunView) -> tuple[QWidget, ...]:
    """The six controls `_apply_agent_color_scheme` writes, and nothing else."""

    return (
        run._agent_header_badge,
        run._subtitle_text,
        run._running_agent_display,
        run._running_agent_text,
        run._running_agent_lock_text,
        run._agent_dropdown,
    )


def _interface_strings(view: SimulationView) -> set[str]:
    """Every string the dashboard holds, hidden ones included, to check what is never said."""

    return set(view.interface_strings())


def _visible_strings(view: SimulationView) -> set[str]:
    """The strings a user can see now, to check what the user is told (`PL-904Y`)."""

    return set(view.visible_strings())


def _strings_of(widget: QWidget, skip: Sequence[QWidget]) -> set[str]:
    """Every string a widget subtree shows, skipping `skip` by identity."""

    strings: set[str] = set()
    widgets = [widget, *widget.findChildren(QWidget)]

    for child in widgets:
        if any(child is skipped for skipped in skip):
            continue

        if isinstance(child, QLabel | QAbstractButton):
            strings.add(child.text())
        elif isinstance(child, QComboBox):
            strings.update(child.itemText(index) for index in range(child.count()))

    return strings


def _strings_between(
    after: QWidget | None, before: QWidget, *, skip: Sequence[QWidget] = ()
) -> set[str]:
    """The strings laid out between two widgets of one column, in layout order.

    Walks the layout of the widget that holds `before`, recursing into
    nested layouts and into any widget that contains a boundary, so the
    result is what a user passes between the two on screen.
    """

    column = before.parentWidget()
    assert column is not None, "the plot has no parent to walk"
    layout = column.layout()
    assert layout is not None, "the plot's parent has no layout to walk"
    strings: set[str] = set()
    collecting = after is None

    def contains(widget: QWidget, boundary: QWidget) -> bool:
        return widget is boundary or widget.isAncestorOf(boundary)

    def walk(items: QLayout) -> bool:
        nonlocal collecting

        for index in range(items.count()):
            item = items.itemAt(index)
            if item is None:
                continue
            nested = item.layout()
            widget = item.widget()

            if nested is not None:
                if walk(nested):
                    return True
                continue

            if widget is None:
                continue

            if widget is before:
                return True

            if after is not None and widget is after:
                collecting = True
                continue

            if contains(widget, before) or (after is not None and contains(widget, after)):
                inner = widget.layout()
                assert inner is not None
                if walk(inner):
                    return True
                continue

            if collecting:
                strings.update(_strings_of(widget, skip))

        return False

    assert walk(layout), "the walk never reached the plot it was to stop at"

    return strings


def _real_step_failure() -> SimulationNumericalError:
    """Capture the exception the core actually raises on a broken step.

    Reusing the real exception rather than inventing one keeps these tests
    tied to what `core/` does. If the core stopped raising a
    `SimulationNumericalError` here, this helper would fail, instead of letting
    the interface tests pass against an invented error. The failure is
    injected, because the exact propagator cannot carry a compartment out of
    range on its own (`PL-GS5X`). The injected failure stands in for the case
    that the guard still protects against.
    """

    system = AgentUptakeSystem.for_agent("isoflurane")
    original = system.patient.fat

    class _FatThatRefusesTheStep(TissueGroup):
        def set_partial_pressure_fraction(self, partial_pressure_fraction: Fraction) -> None:
            super().set_partial_pressure_fraction(Fraction(-1.0))

    system.patient.fat = _FatThatRefusesTheStep(
        name=original.name,
        volume_l=original.volume_l,
        perfusion_fraction=original.perfusion_fraction,
        tissue_gas_partition_coefficient=original.tissue_gas_partition_coefficient,
    )

    try:
        system.advance()
    except SimulationNumericalError as error:
        return error

    raise AssertionError("expected the coupled step to be refused by the fat compartment")


class _StepFailingController(SimulationController):
    """A real controller whose next `advance()` raises, once."""

    def __init__(self, error: Exception) -> None:
        super().__init__()
        self._pending_error: Exception | None = error

    def advance(self) -> None:
        if self._pending_error is not None:
            error, self._pending_error = self._pending_error, None
            raise error

        super().advance()


def _with_stale_tissue_flows(controller: SimulationController, cardiac_output_l_min: float) -> None:
    """Make the tissue flows sum to `cardiac_output_l_min`, past the tissues' guard.

    Each tissue's perfusion fraction is multiplied by `cardiac_output_l_min`
    divided by the patient's output, and written past the tissue's own guard.
    The patient keeps its output. A run's definition opens on a settings
    record, and that record then refuses the tissue flows, because they no
    longer sum to the output. It refuses them at the next step and at Reset
    (`PL-M4M0`), and no setting repairs them. No guarded write can produce
    this record now. Every flow is formed from the output (`PL-HQF5`), and a
    fraction is written once (`PL-Z0HN`). Before those changes, a tissue's
    `set_blood_flow` could produce it, and a cardiac output change repaired
    it. `_with_the_tissue_fractions_put_back` stands in for that repair.
    """

    patient = controller._state.uptake_system.patient
    scale = cardiac_output_l_min / patient.cardiac_output_l_min

    for tissue in patient.tissues:
        object.__setattr__(
            tissue, "perfusion_fraction", PerfusionFraction(tissue.perfusion_fraction * scale)
        )


def _with_the_tissue_fractions_put_back(controller: SimulationController) -> None:
    """Write back the reference adult's perfusion fractions, past the tissues' guard.

    The fractions are typed from `data/patients/reference_adult.json`. With
    them back, the settings record no longer refuses the tissue flows.
    """

    for tissue, fraction in zip(
        controller._state.uptake_system.patient.tissues, (0.76, 0.18, 0.06), strict=True
    ):
        object.__setattr__(tissue, "perfusion_fraction", PerfusionFraction(fraction))


def _failing_assembly(*args: object, **kwargs: object) -> NoReturn:
    """Stand in for `assemble_chart_frame` in a test where every frame must fail."""

    raise RuntimeError("this frame could not be assembled")


#: The names `_widget_attributes` gives a run's dials, the line shown in their
#: place and its accounting panel, which the Views of the run's dashboard hold.
_SETTING_CONTROLS: Final = "<setting controls>"
_NO_SETTING_CONTROLS_LINE: Final = "<setting row>.not_shown_text"
_ACCOUNTING_PANEL: Final = "<accounting panel>"


def _widget_attributes(run: RunView) -> dict[str, QWidget]:
    """Every widget a `RunView` holds as an attribute, by name, and each widget of a tuple.

    The run's four dials and its accounting panel are included too, each with
    every widget it holds. The run does not hold them. The first setting
    controls View and the first accounting View of the run's dashboard build
    them (`PL-RF2S`). They are named `<setting controls>` and
    `<accounting panel>`, so the lists below keep checking them. The dials
    are left out while the View shows none for the run. The line that the
    View shows in their place is always included, hidden or not.
    """

    widgets: dict[str, QWidget] = {}

    for name, value in vars(run).items():
        if isinstance(value, QWidget):
            widgets[name] = value
        elif isinstance(value, tuple) and value and all(isinstance(v, QWidget) for v in value):
            widgets.update({f"{name}[{index}]": item for index, item in enumerate(value)})

    panels: dict[str, QWidget | None] = {
        _SETTING_CONTROLS: _setting_row(run).controls,
        _ACCOUNTING_PANEL: _accounting_panel(run),
    }

    widgets[_NO_SETTING_CONTROLS_LINE] = _setting_row(run).not_shown_text

    for name, panel in panels.items():
        if panel is None:
            continue

        widgets[name] = panel
        widgets.update(
            {
                f"{name}.{inner}": item
                for inner, item in vars(panel).items()
                if isinstance(item, QWidget)
            }
        )

    return widgets


def _widget_state(widget: QWidget) -> tuple[object, ...]:
    """What a user can see of one widget, its children apart.

    It reads whether the widget is hidden and enabled, its style sheet, the
    text of a label, button, entry or spin box, whether a check box is ticked,
    the rows of a list, a combo box's choice and a slider's range and value.
    A widget that paints text without a label, such as the compartment
    schematic's canvas or any View, says what it paints through
    `painted_strings` (`SchematicCanvas.painted_strings`,
    `view_contract.View.painted_strings`). That text is part of its state,
    so a painted amount left from an earlier run reads as a difference here,
    as a label's text does (`PL-0G2P`).
    """

    state: list[object] = [
        type(widget).__name__,
        widget.isHidden(),
        widget.isEnabled(),
        widget.styleSheet(),
    ]

    if isinstance(widget, QLabel | QAbstractButton | QLineEdit | QAbstractSpinBox):
        state.append(widget.text())

    if isinstance(widget, QAbstractButton) and widget.isCheckable():
        state.append(widget.isChecked())

    if isinstance(widget, QListWidget):
        state.append(tuple(widget.item(row).text() for row in range(widget.count())))

    if isinstance(widget, QComboBox):
        state.extend((widget.currentIndex(), widget.currentText()))

    if isinstance(widget, QAbstractSlider):
        state.extend((widget.minimum(), widget.maximum(), widget.value()))

    painted = getattr(widget, "painted_strings", None)

    if callable(painted):
        state.append(painted())

    return tuple(state)


def _accounting_reading(panel: AccountingPanel) -> dict[str, object]:
    return {
        "verdict": panel._agent_accounting_status_text.text(),
        "detail": panel._agent_accounting_detail_text.text(),
        "amounts": panel._agent_amounts_text.text(),
    }


def _accounting_of(step: SimulationSnapshot) -> dict[str, object]:
    """The accounting group as one completed step states it."""

    shown = accounting(step)

    return {"verdict": shown.status.text, "detail": shown.detail, "amounts": shown.amounts}


def _withheld_accounting() -> dict[str, object]:
    """The accounting group while it withholds the last frame's verdict and amounts."""

    return {
        "verdict": WITHHELD_ACCOUNTING.status.text,
        "detail": WITHHELD_ACCOUNTING.detail,
        "amounts": WITHHELD_ACCOUNTING.amounts,
    }


def _fresh_run(
    seconds: int, agent_id: str = "sevoflurane", **settings: Any
) -> SimulationController:
    """A run built directly with `settings` and stepped for `seconds`, then paused.

    Each scenario below takes the step it expects from such a run, built without the
    control or the failure that the scenario exercises (`.claude/rules/test-oracles.md`
    rule 2).
    """

    controller = SimulationController(agent_id, **settings)
    controller.start()
    _advance(controller, seconds)
    controller.pause()

    return controller


def _no_setting(settings: object) -> NoReturn:
    """Stand in for `setting_readouts` in a test where no dial can be written."""

    raise ValueError("this control can offer no setting")


# How a stopped run states a dial that it refused (`PL-3B34`). This is written as
# a literal rather than read from the controller or `dashboard_frame`, so a change
# to the wording fails here.
_REFUSED_ON_A_STOPPED_RUN_TEMPLATE: Final = (
    "Setting refused — the {setting} setting cannot be changed on a stopped run, "
    "because no step will run under a new one"
)
_CARDIAC_OUTPUT_REFUSED_ON_A_STOPPED_RUN: Final = _REFUSED_ON_A_STOPPED_RUN_TEMPLATE.format(
    setting="cardiac output"
)


# --------------------------------------------------------------- bookmarks
#
# These tests cover the editing path end to end: a form filled in, a mark
# reaching both runs, and the listing a user sees.
# `tests/unit/test_bookmarks.py` tests what a mark refuses, and
# `tests/unit/test_dashboard_frame.py` tests what a row says. These tests
# check that the editor is wired to every run rather than to one (`PL-LPLD`).


def _mark_editor(view: SimulationView) -> MarkEditor:
    """The marks editor in the dashboard's first Area that shows the bookmarks View."""

    return _marks_panel(view).editor


# The branch halts on 0.50 xMAC at 115 s, 55 steps after it opens at 60 s.
# A budget rather than "step until it stops": a test that fails by hanging
# reports nothing and costs a whole run to find out.
_BRANCH_STEP_BUDGET = 2000


def _halted_branch_view(application: QApplication) -> SimulationView:
    """A trunk paused below a marked height, and a branch that ran up through it.

    The trunk is paused at 60 s at 0.17 xMAC alveolar and never advances, so
    it is still running for a target at 0.50 xMAC. The branch is opened at
    that instant, and its delivered concentration is raised to the agent's
    maximum. It is then stepped until the crossing halts it, at 110 s. A bare
    uptake system with the same settings reads 0.4955 xMAC at 109 s and
    0.5030 xMAC at 110 s, so 110 s is the first whole second past the mark
    (measured 2026-11-22, with sevoflurane's MAC at 1.80%). The offscreen
    reproduction on `PL-LHBY` put the halt at 115 s while the stored MAC was
    2.0%.

    The time bookmark is added for the second half of the same defect. At
    30 s it is behind the trunk's clock and before the branch's own opening
    instant, so the two runs describe it in opposite words.
    """

    case = _branched_case()
    view = _case_view(application, case)
    case.trunk.add_mac_target(MacTarget(RecordedQuantity.ALVEOLAR, MacMultiple(0.5)))
    case.trunk.add_time_bookmark(TimeBookmark(CaseInstant(30), "check"))

    _take_fork(view, 60.0)

    branch = view.runs[1].controller
    branch.set_delivered_concentration_percent(
        branch.snapshot().max_delivered_concentration_percent
    )
    branch.start()

    for _ in range(_BRANCH_STEP_BUDGET):
        if not branch.snapshot().is_running:
            break

        branch.advance()
    else:
        raise AssertionError(
            f"the branch ran {_BRANCH_STEP_BUDGET} steps without halting on the target; "
            f"it stands at {branch.snapshot().elapsed_s} s"
        )

    view.present(False)

    return view


# --- one readout block at a laptop's width (`PL-F2YS`) -----------------------

#: The laptop reference width at which `PL-J8K2` and `PL-84QX` measured the region.
_LAPTOP_WIDTH_PX = 1366


# ------------------------------------------------- Views in the dashboard

#: One Workspace that holds the three Views which name a run on each run's
#: panel: the accounting, the compartment schematic and the agent cost.
_RUN_PANEL_VIEWS = WorkspaceSet(
    (
        Workspace(
            WorkspaceName("Run panels"),
            Origin.mine(),
            LayoutModel(
                (
                    Window(
                        Split(
                            Orientation.ROW,
                            (0.3, 0.4, 0.3),
                            (
                                Area(AreaId(1), AGENT_ACCOUNTING),
                                Area(AreaId(2), COMPARTMENT_SCHEMATIC),
                                Area(AreaId(3), AGENT_COST),
                            ),
                        )
                    ),
                ),
                AreaId(4),
            ),
        ),
    ),
    0,
)


def _dial_readings(row: RunDials) -> list[tuple[str, int]]:
    """Each dial of one run in a setting controls View: its value label and its thumb's place."""

    controls = row.controls
    assert controls is not None, "the View shows no dials for this run"

    return [
        (dial.value_label.text(), dial.slider.sliderPosition())
        for dial in controls.findChildren(ParameterSlider)
    ]


def _a_failing_check() -> AgentSimulationValidationResult:
    """Return a failing accounting check with totals that no run in these tests reaches.

    A run at the default settings has delivered about 0.4 L of agent at 5 minutes.
    So a panel that pairs this check's verdict with the restored step's amounts shows
    different numbers from a panel that shows this check's own amounts. The restored
    step is the one that the run returns to when the core rolls a rejected step back.
    The validator builds the check from these totals, the same way that it builds the
    check for a step.
    """

    validator = AgentSimulationValidator()
    validator.record_external_agent_transfer(delivered_agent_l=40.0, exhausted_agent_l=20.0)

    return validator.check_agent_accounting(currently_stored_agent_l=AgentAmount(14.0))


def _reject_the_next_accounting_check(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make the next step's accounting check fail, once, with the check from `_a_failing_check`.

    For one call, `require_valid_agent_accounting` evaluates that check instead of the
    step's own check. So the step raises the real `AgentSimulationValidationError`,
    built by the real code, and the core rolls the step back. The failure is injected
    because no supported setting makes the accounting fail. The injected check's totals
    differ from the restored step's totals by enough to change what the panel shows.
    Until the test-strength pass of `PL-J5GC`, the injected check used the step's own
    totals, and one 0.1 s step changed no amount that the panel shows. So a panel that
    showed the restored step's amounts with the rejected verdict still passed the test.
    """

    real_require = AgentSimulationValidator.require_valid_agent_accounting
    rejected = _a_failing_check()
    armed = [True]

    def failed_check(
        validator: AgentSimulationValidator, currently_stored_agent_l: float
    ) -> AgentSimulationValidationResult:
        return rejected

    def require_once(
        validator: AgentSimulationValidator, currently_stored_agent_l: float
    ) -> AgentSimulationValidationResult:
        if not armed:
            return real_require(validator, currently_stored_agent_l)

        armed.clear()

        with pytest.MonkeyPatch.context() as once:
            once.setattr(AgentSimulationValidator, "check_agent_accounting", failed_check)
            return real_require(validator, currently_stored_agent_l)

    monkeypatch.setattr(AgentSimulationValidator, "require_valid_agent_accounting", require_once)
