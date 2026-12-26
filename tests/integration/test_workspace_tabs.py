"""Tests of the Workspace tab strip, run headless.

`app/workspace_tabs.py` draws one tab per Workspace from a `WorkspaceSet` it
does not own, and hands every change a user makes back as a new set
(`PL-2KXB`). These tests check `PL-QW1Z`'s decisions: the shipped tabs come
first and a rule follows them, the current tab is the checked one, each menu
entry is worked out before it is shown, Delete and Reset ask first, and a tab
is renamed in place. The dashboard tests check what the strip does to the
page. A tab switches the Areas and never a run. A Workspace that the user
leaves and comes back to is as it was left. A pinned Workspace draws its run
alone, or says that the run is not open (`PL-WV9K` Q6). The tests render under
the `offscreen` platform that `tests/conftest.py` selects.
"""

from collections.abc import Iterator
from typing import NoReturn

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QContextMenuEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QComboBox,
    QLabel,
    QListWidget,
    QSlider,
    QStyleFactory,
    QWidget,
)

from anesthesia_sim.app import simulation_view as simulation_view_module
from anesthesia_sim.app.area_layout import AreaFrame, JoinPreview, SplitPreview, SwapPreview
from anesthesia_sim.app.bookmarks import TimeBookmark
from anesthesia_sim.app.chart_time_base import time_base_for_span
from anesthesia_sim.app.controller import BranchedCase, SimulationController
from anesthesia_sim.app.qt_widgets import ForkPanel, ordinary_spaces
from anesthesia_sim.app.simulation_view import SimulationView
from anesthesia_sim.app.view_contract import View, ViewScope
from anesthesia_sim.app.view_registry import BOOKMARKS, BRANCH, CONCENTRATION_CHART, WASH_IN
from anesthesia_sim.app.views import (
    BookmarksView,
    BranchView,
    ConcentrationView,
    ParameterControlsView,
)
from anesthesia_sim.app.workspace_tabs import (
    DELETE_LABEL,
    DUPLICATE_LABEL,
    MOVE_LEFT_LABEL,
    MOVE_RIGHT_LABEL,
    NEXT_WORKSPACE_LABEL,
    PREVIOUS_WORKSPACE_LABEL,
    RENAME_LABEL,
    RESET_ALL_LABEL,
    RESET_LABEL,
    RESTORE_SHIPPED_LABEL,
    SAVE_AS_DEFAULT_LABEL,
    TabOperation,
    WorkspaceTabs,
    display_order,
    tab_operations,
)
from anesthesia_sim.core.simulation_step import SIMULATION_STEP_S
from anesthesia_sim.core.supported_ranges import CaseInstant
from anesthesia_sim.layout.exceptions import ShippedWorkspaceError
from anesthesia_sim.layout.model import Handle, LayoutModel
from anesthesia_sim.layout.run_identity import RunId, RunIdentities, SessionToken
from anesthesia_sim.layout.shipped import shipped_workspace, shipped_workspaces
from anesthesia_sim.layout.tree import Area, AreaId, Orientation, Split, Window
from anesthesia_sim.layout.workspace import (
    Origin,
    ShippedWorkspaceId,
    Workspace,
    WorkspaceName,
    WorkspaceSet,
)

_SESSION = SessionToken("0" * 32)
_RUN_1 = RunId(_SESSION, 1)
_RUN_2 = RunId(_SESSION, 2)


@pytest.fixture(scope="module")
def application() -> Iterator[QApplication]:
    existing = QApplication.instance()

    yield existing if isinstance(existing, QApplication) else QApplication([])


class _Owner:
    """Stand in for a dashboard: hold the set, and redraw the strip on each change."""

    def __init__(self, workspaces: WorkspaceSet, runs: tuple[RunId, ...] = (_RUN_1,)) -> None:
        self.changes: list[WorkspaceSet] = []
        self.runs = runs
        self.strip = WorkspaceTabs(workspaces, self.change, lambda: self.runs, session=_SESSION)
        self.strip.resize(900, 40)
        self.strip.show()

    def change(self, workspaces: WorkspaceSet) -> None:
        self.changes.append(workspaces)
        self.strip.show_set(workspaces)

    @property
    def names(self) -> list[str]:
        return [tab.text() for tab in self.strip.tabs]


@pytest.fixture
def owner(application: QApplication) -> Iterator[_Owner]:
    made = _Owner(_with_mine(shipped_workspaces()))
    yield made
    made.strip.close()
    made.strip.deleteLater()
    application.processEvents()


def _with_mine(workspaces: WorkspaceSet) -> WorkspaceSet:
    """Return the shipped set with a copy of the Default after it, and the Default active."""

    return workspaces.duplicate(0).activate(0)


def _entries(strip: WorkspaceTabs, index: int) -> list[tuple[str, bool]]:
    """Return the tab's own entries, which are those before the first separator of its menu."""

    actions = strip.menu_for(index).actions()
    end = next((place for place, action in enumerate(actions) if action.isSeparator()), None)

    return [(action.text(), action.isEnabled()) for action in actions[:end]]


def _named(operations: tuple[TabOperation, ...], label: str) -> TabOperation:
    return next(operation for operation in operations if operation.label == label)


def test_the_shipped_tabs_come_first_and_a_rule_follows_them(owner: _Owner) -> None:
    """`PL-QW1Z` Q4: shipped tabs, a separator, the user's own, each group in the set's order."""

    workspaces = owner.strip.workspaces
    assert [ws.name for ws in workspaces.workspaces] == [
        "Default",
        "Default (copy)",
        "Induction",
        "Maintenance",
    ]
    assert display_order(workspaces) == (0, 2, 3, 1)
    assert owner.names == ["Default", "Induction", "Maintenance", "Default (copy)"]

    row = owner.strip.row
    items = [row.itemAt(i) for i in range(row.count())]
    widgets = [None if item is None else item.widget() for item in items]
    assert widgets.index(owner.strip.separator) == 3
    assert owner.strip.separator.isVisible()
    assert widgets[5] is owner.strip.add_button


def test_the_rule_is_hidden_while_one_group_has_every_tab(application: QApplication) -> None:
    made = _Owner(shipped_workspaces())

    assert not made.strip.separator.isVisible()
    made.strip.close()


def test_the_current_tab_is_the_checked_one_and_a_click_makes_another_current(
    owner: _Owner,
) -> None:
    assert [tab.isChecked() for tab in owner.strip.tabs] == [True, False, False, False]

    QTest.mouseClick(owner.strip.tab_at(2), Qt.MouseButton.LeftButton)

    assert owner.changes[-1].current.name == "Induction"
    assert [tab.isChecked() for tab in owner.strip.tabs] == [False, True, False, False]


def test_a_click_on_the_current_tab_changes_nothing_and_leaves_it_checked(owner: _Owner) -> None:
    QTest.mouseClick(owner.strip.tab_at(0), Qt.MouseButton.LeftButton)

    assert owner.changes == []
    assert owner.strip.tab_at(0).isChecked()


def test_the_menu_lists_q3s_entries_in_order(owner: _Owner) -> None:
    """Rename, Duplicate, Move left, Move right, pin, Reset on a shipped tab, then Delete."""

    assert _entries(owner.strip, 0) == [
        (RENAME_LABEL, True),
        (DUPLICATE_LABEL, True),
        (MOVE_LEFT_LABEL, False),
        (MOVE_RIGHT_LABEL, True),
        ("Pin Run 1", True),
        (RESET_LABEL, True),
        (DELETE_LABEL, True),
    ]
    # The user's own Workspace has no shipped file to reset to.
    assert _entries(owner.strip, 1) == [
        (RENAME_LABEL, True),
        (DUPLICATE_LABEL, True),
        (MOVE_LEFT_LABEL, False),
        (MOVE_RIGHT_LABEL, False),
        ("Pin Run 1", True),
        (DELETE_LABEL, True),
    ]


def test_a_tabs_menu_ends_with_the_entries_for_every_workspace(owner: _Owner) -> None:
    """`PL-R5G4`: a tab's menu ends with the entries that act on every Workspace.

    The strip has no Layout button, so these entries are on each tab's menu for
    the keyboard to reach. After the tab's own entries come Previous and Next
    Workspace, then the three entries that keep or undo a session's changes. A
    separator comes before each of these two groups.
    """

    actions = owner.strip.menu_for(0).actions()
    separators = [place for place, action in enumerate(actions) if action.isSeparator()]
    assert len(separators) == 2
    first, second = separators

    assert [action.text() for action in actions[first + 1 : second]] == [
        PREVIOUS_WORKSPACE_LABEL,
        NEXT_WORKSPACE_LABEL,
    ]
    assert [action.text() for action in actions[second + 1 :]] == [
        SAVE_AS_DEFAULT_LABEL,
        RESTORE_SHIPPED_LABEL,
        RESET_ALL_LABEL,
    ]


def test_moves_stay_inside_the_tabs_group(owner: _Owner) -> None:
    """Maintenance is last of the shipped tabs, so it cannot move right onto the user's own."""

    operations = tab_operations(owner.strip.workspaces, 3, (_RUN_1,), session=_SESSION)
    right = _named(operations, MOVE_RIGHT_LABEL)

    assert not right.available
    assert right.refusal == "Not available: this tab is already last in its group."

    left = _named(operations, MOVE_LEFT_LABEL).result
    assert left is not None
    assert [ws.name for ws in left.workspaces] == [
        "Default",
        "Default (copy)",
        "Maintenance",
        "Induction",
    ]
    # Default stays the current Workspace.
    assert left.current.name == "Default"


def test_a_move_across_a_tab_of_the_other_group_lands_beside_its_neighbour() -> None:
    """Induction's left neighbor in the strip is Default, which is two places away in the set."""

    workspaces = _with_mine(shipped_workspaces())
    moved = _named(tab_operations(workspaces, 2, (), session=_SESSION), MOVE_LEFT_LABEL).result

    assert moved is not None
    assert display_order(moved) == (0, 1, 3, 2)
    assert [moved.workspaces[i].name for i in display_order(moved)] == [
        "Induction",
        "Default",
        "Maintenance",
        "Default (copy)",
    ]


def test_each_open_run_can_be_pinned_and_a_pinned_run_unpinned(application: QApplication) -> None:
    """`PL-WV9K` Q6: a Workspace pins one run by its identity, and unpins it."""

    workspaces = shipped_workspaces()
    pins = [
        operation
        for operation in tab_operations(workspaces, 1, (_RUN_1, _RUN_2), session=_SESSION)
        if operation.label.startswith("Pin")
    ]

    assert [pin.label for pin in pins] == ["Pin Run 1", "Pin Run 2"]
    pinned = pins[1].result
    assert pinned is not None
    assert pinned.workspaces[1].pinned_run == _RUN_2
    assert pinned.workspaces[0].pinned_run is None

    # A pinned run that has closed can still be unpinned.
    unpin = _named(tab_operations(pinned, 1, (_RUN_1,), session=_SESSION), "Unpin Run 2")
    assert unpin.result is not None
    assert unpin.result.workspaces[1].pinned_run is None


def test_no_run_to_pin_is_shown_unavailable() -> None:
    pin = _named(tab_operations(shipped_workspaces(), 0, (), session=_SESSION), "Pin run")

    assert not pin.available
    assert pin.refusal == "Not available: no run is open."


def test_the_last_workspaces_delete_is_shown_unavailable_with_its_reason() -> None:
    """`PL-WV9K` Q2: the one-Workspace minimum is shown, never met as an error after a click."""

    lone = WorkspaceSet((shipped_workspace(ShippedWorkspaceId("default")),), 0)
    delete = _named(tab_operations(lone, 0, (), session=_SESSION), DELETE_LABEL)

    assert not delete.available
    assert delete.refusal == "Not available: there is always at least one Workspace."


def test_delete_asks_first_naming_the_workspace_and_its_origin(owner: _Owner) -> None:
    menu = owner.strip.menu_for(2)
    entry = next(action for action in menu.actions() if action.text() == DELETE_LABEL)
    entry.trigger()

    question = owner.strip.question
    assert question is not None
    assert owner.changes == []
    texts = [label.text() for label in question.findChildren(type(owner.strip.refusal_label))]
    assert (
        'Delete the shipped Workspace "Induction"? "Restore shipped Workspaces" in the Layout '
        "menu brings back the shipped version." in texts
    )

    question.keep_button.click()
    assert owner.changes == []

    delete = _named(owner.strip.operations(1), DELETE_LABEL)
    assert delete.question is not None
    assert delete.question.text == 'Delete your Workspace "Default (copy)"? This cannot be undone.'
    owner.strip.choose(delete)
    question = owner.strip.question
    assert question is not None
    question.proceed_button.click()

    assert owner.names == ["Default", "Induction", "Maintenance"]


def test_reset_asks_first_and_restores_the_shipped_layout_and_name(owner: _Owner) -> None:
    workspaces = owner.strip.workspaces
    induction = workspaces.workspaces[2]
    edited = induction.renamed(WorkspaceName("Mine now")).with_view_state(
        AreaId(1), induction.layout.areas()[0].view, {"version": 1}
    )
    owner.change(workspaces.replace(2, edited))

    reset = _named(owner.strip.operations(2), RESET_LABEL)
    assert reset.question is not None
    assert reset.question.text.startswith(
        'Reset "Mine now" to the Workspace shipped as "Induction"?'
    )
    owner.strip.choose(reset)
    question = owner.strip.question
    assert question is not None
    question.accept()

    assert owner.changes[-1].workspaces[2] == shipped_workspace(ShippedWorkspaceId("induction"))


def test_a_reset_the_set_refuses_is_shown_unavailable(application: QApplication) -> None:
    """The reason shown is a shipped file that fails to load, or a name another tab uses."""

    def broken(shipped_id: ShippedWorkspaceId) -> Workspace:
        raise ShippedWorkspaceError(f"{shipped_id}.json does not read")

    reset = _named(
        tab_operations(shipped_workspaces(), 0, (), broken, session=_SESSION), RESET_LABEL
    )

    assert not reset.available
    assert reset.refusal == "Not available: default.json does not read"


def test_a_double_click_renames_in_place_and_return_takes_the_name(owner: _Owner) -> None:
    tab = owner.strip.tab_at(1)
    QTest.mouseDClick(tab, Qt.MouseButton.LeftButton)
    QTest.mouseRelease(tab, Qt.MouseButton.LeftButton)
    editor = owner.strip.editor

    assert editor is not None
    assert editor.text() == "Default (copy)"
    editor.setText("Wash-in study")
    QTest.keyClick(editor, Qt.Key.Key_Return)

    assert owner.strip.editor is None
    assert owner.changes[-1].workspaces[1].name == "Wash-in study"
    assert owner.names[-1] == "Wash-in study"


def test_a_taken_name_is_refused_and_the_editor_stays_open(owner: _Owner) -> None:
    owner.strip.rename(1)
    editor = owner.strip.editor
    assert editor is not None
    editor.setText("Induction")
    QTest.keyClick(editor, Qt.Key.Key_Return)

    assert owner.strip.editor is editor
    assert owner.changes == []
    assert owner.strip.refusal_label.isVisible()
    assert "Induction" in owner.strip.refusal_label.text()

    QTest.keyClick(editor, Qt.Key.Key_Escape)
    assert owner.strip.editor is None
    assert not owner.strip.refusal_label.isVisible()
    assert owner.names[-1] == "Default (copy)"


def test_a_taken_name_left_with_tab_is_refused_in_words_and_the_focus_goes_to_its_tab(
    owner: _Owner, application: QApplication
) -> None:
    """Tab closes the editor on a refused name, keeps the reason shown and focuses the tab.

    The editor is gone, so the message is the only sign that the name was not
    taken, and the tab is where a keyboard user goes on from.
    """

    owner.strip.activateWindow()
    owner.strip.rename(1)
    editor = owner.strip.editor
    assert editor is not None
    application.processEvents()
    assert editor.hasFocus()
    editor.setText("Induction")
    QTest.keyClick(editor, Qt.Key.Key_Tab)

    assert owner.strip.editor is None
    assert owner.changes == []
    assert owner.names[-1] == "Default (copy)"
    assert owner.strip.refusal_label.isVisible()
    assert "Induction" in owner.strip.refusal_label.text()
    assert application.focusWidget() is owner.strip.tab_at(1)


def test_f2_renames_the_focused_tab(owner: _Owner) -> None:
    tab = owner.strip.tab_at(3)
    tab.setFocus()
    QTest.keyClick(tab, Qt.Key.Key_F2)

    editor = owner.strip.editor
    assert editor is not None
    assert editor.text() == "Maintenance"


def test_the_arrow_keys_move_the_focus_along_the_strip(
    owner: _Owner, application: QApplication
) -> None:
    owner.strip.activateWindow()
    application.processEvents()
    first = owner.strip.tabs[0]
    first.setFocus()
    assert application.focusWidget() is first
    QTest.keyClick(first, Qt.Key.Key_Right)

    assert application.focusWidget() is owner.strip.tabs[1]


def test_plus_duplicates_the_current_workspace_and_opens_it_for_renaming(owner: _Owner) -> None:
    QTest.mouseClick(owner.strip.tab_at(2), Qt.MouseButton.LeftButton)
    owner.strip.add_button.click()

    made = owner.changes[-1]
    assert made.current.name == "Induction (copy)"
    assert not made.current.origin.is_shipped
    editor = owner.strip.editor
    assert editor is not None
    assert editor.index == made.active
    assert editor.text() == "Induction (copy)"


def test_shift_f10_and_the_menu_key_open_the_tabs_menu(
    owner: _Owner, monkeypatch: pytest.MonkeyPatch
) -> None:
    opened: list[int] = []
    monkeypatch.setattr(owner.strip, "open_menu", lambda index, at: opened.append(index))

    tab = owner.strip.tab_at(2)
    QTest.keyClick(tab, Qt.Key.Key_F10, Qt.KeyboardModifier.ShiftModifier)
    at = QPoint(2, 2)
    keyboard = QContextMenuEvent.Reason.Keyboard
    QApplication.sendEvent(tab, QContextMenuEvent(keyboard, at, tab.mapToGlobal(at)))

    assert opened == [2, 2]


# --------------------------------------------------------------- the dashboard


@pytest.fixture
def shown(application: QApplication) -> Iterator[list[SimulationView]]:
    """Collect every dashboard that a test shows, and close each one after the test."""

    views: list[SimulationView] = []
    yield views

    for view in views:
        view.stop_timers()
        view.close()
        view.deleteLater()

    application.processEvents()


def _dashboard(
    application: QApplication,
    shown: list[SimulationView],
    *controllers: SimulationController,
    workspaces: WorkspaceSet | None = None,
) -> SimulationView:
    """Return a dashboard over these runs, numbered from 1 in `_SESSION`, shown and drawn once."""

    view = SimulationView(
        controllers, run_identities=RunIdentities(_SESSION), workspaces=workspaces
    )
    shown.append(view)
    view.resize(1400, 1000)
    view.show()
    application.processEvents()
    view.present(False)

    return view


def _shows_the_case(frame: AreaFrame) -> bool:
    """Whether the Area's View shows the case rather than the runs (`PL-1D3Z`)."""

    return isinstance(frame.content, View) and frame.content.scope is ViewScope.CASE


def _ran(seconds: float) -> SimulationController:
    controller = SimulationController()

    for _ in range(round(seconds / SIMULATION_STEP_S)):
        controller.advance()

    return controller


def _concentration(view: SimulationView) -> ConcentrationView:
    return next(v for v in view.layout_container.views() if isinstance(v, ConcentrationView))


# For each Area of Induction that a drag starts in: the Area beside it that a
# join or a swap points at, and the border that a border drag moves. Default
# and Maintenance, on either side of Induction, both have an Area 3 and the
# window's main border. Neither has an Area 5 or the border beside it.
_DRAGS_IN_INDUCTION = {3: (AreaId(2), Handle(0, (), 0)), 5: (AreaId(4), Handle(0, (1, 2), 0))}


@pytest.mark.parametrize("key", [Qt.Key.Key_PageUp, Qt.Key.Key_PageDown])
@pytest.mark.parametrize("area", _DRAGS_IN_INDUCTION)
@pytest.mark.parametrize("gesture", ["split", "join", "swap", "border"])
def test_switching_workspace_during_a_drag_ends_the_drag(
    application: QApplication, shown: list[SimulationView], gesture: str, area: int, key: Qt.Key
) -> None:
    """`PL-P9SG`: Ctrl+Page Up or Ctrl+Page Down leaves no line behind and does not end the app.

    The events go to the window, as a platform sends them, because the widget
    that was pressed is deleted by the switch while the button is still held.
    The preview is checked before anything is painted, since painting one for
    an Area that is not there ends the process.
    """

    view = _dashboard(application, shown, _ran(30.0))
    areas = view.layout_container
    window = view.windowHandle()
    ctrl = Qt.KeyboardModifier.ControlModifier
    view.activateWindow()
    QTest.keyClick(window, Qt.Key.Key_PageDown, ctrl)
    application.processEvents()
    assert view.workspaces.current.name == "Induction"

    frame = areas.frame(AreaId(area))
    neighbour, border = _DRAGS_IN_INDUCTION[area]

    if gesture == "border":
        handle = areas._handle_widget(border)
        start = handle.mapTo(view, handle.rect().center())
        target = start + QPoint(30, 0)
    else:
        start = frame.mapTo(view, QPoint(4, 4))
        inside = frame if gesture == "split" else areas.frame(neighbour)
        target = inside.mapTo(view, inside.rect().center())

    held = ctrl if gesture == "swap" else Qt.KeyboardModifier.NoModifier
    QTest.mousePress(window, Qt.MouseButton.LeftButton, held, start)
    QTest.mouseMove(window, target)
    previews = {"split": SplitPreview, "join": JoinPreview, "swap": SwapPreview}

    if gesture == "border":
        assert handle.lit
    else:
        assert isinstance(areas.preview, previews[gesture])

    QTest.keyClick(window, key, ctrl)

    assert areas.preview is None
    assert view.workspaces.current.name != "Induction"
    application.processEvents()
    view.grab()
    switched = areas.model

    QTest.mouseMove(window, target + QPoint(20, 20))
    assert areas.preview is None

    QTest.mouseRelease(window, Qt.MouseButton.LeftButton, held, target + QPoint(20, 20))
    application.processEvents()

    assert areas.preview is None
    assert areas.model == switched
    assert not view.runs[0].controller.refuses_settings


def test_switching_to_an_unchanged_copy_during_a_drag_ends_the_drag(
    application: QApplication, shown: list[SimulationView]
) -> None:
    """The copy draws the same Views, so they stay, and a join begun in the other does not follow.

    Without this, letting go would join two Areas of the copy, although the
    drag began in the Workspace it was copied from (`PL-P9SG`).
    """

    view = _dashboard(application, shown, _ran(30.0))
    areas = view.layout_container
    window = view.windowHandle()
    ctrl = Qt.KeyboardModifier.ControlModifier
    view.activateWindow()
    view.tab_strip.choose(_named(view.tab_strip.operations(0), DUPLICATE_LABEL))
    application.processEvents()
    copied = view.workspaces.current.name
    views = areas.views()
    before = areas.model

    start = areas.frame(AreaId(3)).mapTo(view, QPoint(4, 4))
    lower = areas.frame(AreaId(4))
    target = lower.mapTo(view, lower.rect().center())
    QTest.mousePress(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
    QTest.mouseMove(window, target)
    assert isinstance(areas.preview, JoinPreview) and areas.preview.result is not None

    # The copy's tab is the last one, so the next Workspace is the first tab.
    QTest.keyClick(window, Qt.Key.Key_PageDown, ctrl)

    assert view.workspaces.current.name != copied
    assert areas.views() == views
    assert areas.preview is None

    QTest.mouseRelease(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, target)
    application.processEvents()

    assert areas.model == before


def test_the_dashboard_opens_on_the_shipped_default_with_the_strip_over_the_areas(
    application: QApplication, shown: list[SimulationView]
) -> None:
    """`PL-QW1Z` Q1: the strip sits under the region and directly above the Areas."""

    view = _dashboard(application, shown, SimulationController())

    assert view.workspaces.current.name == "Default"
    assert view.layout_container.model == shipped_workspace(ShippedWorkspaceId("default")).layout
    strip, areas = view.tab_strip, view.layout_container
    assert strip.parentWidget() is areas.parentWidget()
    assert strip.mapTo(view, QPoint(0, strip.height())).y() <= areas.mapTo(view, QPoint()).y()
    region = view.unconditional_region
    assert region.mapTo(view, QPoint(0, region.height())).y() <= strip.mapTo(view, QPoint()).y()
    assert [tab.text() for tab in strip.tabs] == ["Default", "Induction", "Maintenance"]


def test_a_tab_switches_the_layout_and_leaves_the_run(
    application: QApplication, shown: list[SimulationView]
) -> None:
    """`PL-WV9K` Q6: a switch changes which Views are drawn, and the run is not touched."""

    controller = _ran(30.0)
    before = controller.snapshot()
    view = _dashboard(application, shown, controller)
    run = view.runs[0]
    readouts = run.unconditional_widgets()
    # The notice banner is hidden while it has nothing to say. So the test
    # checks that each widget is shown or hidden as it was before the switch.
    visible = {value: widget.isVisibleTo(view) for value, widget in readouts.items()}

    QTest.mouseClick(view.tab_strip.tab_at(1), Qt.MouseButton.LeftButton)

    induction = shipped_workspace(ShippedWorkspaceId("induction"))
    assert view.workspaces.current.name == "Induction"
    assert view.layout_container.model == induction.layout
    assert [type(v).__name__ for v in view.layout_container.views()] == [
        "ConcentrationView",
        "ParameterControlsView",
        "WashInView",
        "BookmarksView",
        "BranchView",
    ]
    # The same run, at the same instant, with the same readouts in the region.
    assert view.runs == (run,)
    assert run.controller is controller
    assert controller.snapshot().elapsed_s == before.elapsed_s
    assert run.unconditional_widgets() == readouts

    for widget in readouts.values():
        assert widget is not None
        assert not view.layout_container.isAncestorOf(widget)

    assert {value: widget.isVisibleTo(view) for value, widget in readouts.items()} == visible


def test_the_induction_tab_opens_its_chart_on_the_15_minute_window(
    application: QApplication, shown: list[SimulationView]
) -> None:
    """`PL-L59K`: switching to Induction draws its concentration chart from its saved window.

    The shipped file saves the chart at 15 minutes. The chart must draw a
    15-minute frame, not "Fit run", once the tab loads that state.
    """

    view = _dashboard(application, shown, _ran(30.0))

    QTest.mouseClick(view.tab_strip.tab_at(1), Qt.MouseButton.LeftButton)

    chart = _concentration(view)
    frame = chart.chart.frame
    assert view.workspaces.current.name == "Induction"
    assert chart.time_base_selector.currentData() == "900.0"
    assert frame is not None and not frame.fitted
    assert frame.time_base == time_base_for_span(900.0)
    assert (frame.start_s, frame.stop_s) == (0.0, 900.0)


def test_a_workspace_left_and_come_back_to_is_as_it_was_left(
    application: QApplication, shown: list[SimulationView]
) -> None:
    view = _dashboard(application, shown, SimulationController())
    view.layout_container.choose_view(AreaId(2), WASH_IN)
    left = view.layout_container.model

    QTest.mouseClick(view.tab_strip.tab_at(2), Qt.MouseButton.LeftButton)
    assert view.workspaces.current.name == "Maintenance"
    QTest.mouseClick(view.tab_strip.tab_at(0), Qt.MouseButton.LeftButton)

    assert view.layout_container.model == left
    assert view.workspaces.workspaces[0].layout == left


def test_plus_copies_the_layout_the_reader_sees(
    application: QApplication, shown: list[SimulationView]
) -> None:
    """The copy is of the Workspace as drawn, after the user's change, not as it was opened."""

    view = _dashboard(application, shown, SimulationController())
    view.layout_container.choose_view(AreaId(2), WASH_IN)
    seen = view.layout_container.model
    view.tab_strip.add_button.click()

    assert view.workspaces.current.name == "Default (copy)"
    assert view.workspaces.current.layout == seen
    assert view.layout_container.model == seen
    assert view.tab_strip.editor is not None


def test_a_pinned_workspace_draws_its_run_alone_and_names_it_on_every_area(
    application: QApplication, shown: list[SimulationView]
) -> None:
    view = _dashboard(application, shown, SimulationController(), SimulationController())
    assert _concentration(view).legend._run_names == ("Run 1", "Run 2")

    pin = _named(view.tab_strip.operations(0), "Pin Run 2")
    view.tab_strip.choose(pin)

    assert view.workspaces.current.pinned_run == _RUN_2
    assert _concentration(view).legend._run_names == ("Run 2",)

    case_areas = 0

    for area in view.layout_container.model.areas():
        frame = view.layout_container.frame(area.id)
        assert frame.content.isVisible()

        if _shows_the_case(frame):
            # The View shows the whole case, so its header names no run (`PL-1D3Z`).
            case_areas += 1
            assert not frame.pin_label.isVisible()
        else:
            assert frame.pin_label.isVisible()
            assert frame.pin_label.text() == "Run 2"

    assert case_areas > 0, "the Workspace shows no View of the case, so the test reads none"

    # Both runs are still open, and the region still shows both.
    assert len(view.runs) == 2

    view.tab_strip.choose(_named(view.tab_strip.operations(0), "Unpin Run 2"))

    assert _concentration(view).legend._run_names == ("Run 1", "Run 2")
    assert not view.layout_container.frame(AreaId(1)).pin_label.isVisible()


def test_a_dial_moved_in_a_workspace_pinned_to_the_second_run_sets_that_run_alone(
    application: QApplication, shown: list[SimulationView]
) -> None:
    """A pinned Workspace shows its run's dials alone, and they change that run.

    The Workspace is pinned to Run 2, so the setting controls View shows one
    row of dials. Both runs hold a fresh gas flow of 4.0 L/min. The user
    moves the dial to 4.2 L/min with two presses of an arrow key, which hold
    no thumb. The second press comes before any render tick, so it leaves
    its frame to the tick (`PL-2WVC`). Run 2 takes the setting and Run 1
    keeps its own. A View that found a run's dials by their place in the
    list would hand Run 2 the dials built for Run 1, and the move would set
    Run 1 (`PL-RF2S`).

    The dashboard hands the Views the runs at once after the move, with no
    frame. That tick follows the pin too, so the View still shows one row,
    and the row shows 4.2 L/min.
    """

    first, second = SimulationController(), SimulationController()
    view = _dashboard(application, shown, first, second)
    view.tab_strip.choose(_named(view.tab_strip.operations(0), "Pin Run 2"))
    controls = next(
        v for v in view.layout_container.views() if isinstance(v, ParameterControlsView)
    )
    assert len(controls.rows) == 1
    dials = controls.rows[0].controls
    assert dials is not None
    dial = dials._fresh_gas_flow_slider
    frames = view.presented_frames

    QTest.keyClick(dial.slider, Qt.Key.Key_Right)
    QTest.keyClick(dial.slider, Qt.Key.Key_Right)

    assert float(second.settings().fresh_gas_flow_l_min) == pytest.approx(4.2)
    assert float(first.settings().fresh_gas_flow_l_min) == 4.0
    assert second.has_failed is False
    assert first.has_failed is False
    assert view.presented_frames == frames + 1, (
        "the second press drew a frame, so the tick with no frame was not seen"
    )
    assert len(controls.rows) == 1, "the tick with no frame showed a run the pin leaves out"
    assert controls.rows[0].controls is dials
    assert dial.value_label.text() == "4.2 L/min"


def test_a_pinned_run_dropped_while_every_frame_fails_is_stated_as_not_open(
    application: QApplication, shown: list[SimulationView], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A halt says in every Area of the runs that the pinned run is gone, as a drawn frame does.

    The Workspace is pinned to the branch. While every frame fails, the
    trunk's Reset drops the branch. No View of the runs is handed anything
    for a pinned run that is not open, so each still holds the branch's
    panels. The halt therefore names the pinned run on each of their Areas,
    and each shows its notice in place of its View (`PL-RF2S`). A View of the
    case still shows the case, under a header that names no run
    (`PL-1D3Z`).
    """

    def failing(*args: object, **kwargs: object) -> NoReturn:
        raise RuntimeError("this frame could not be assembled")

    trunk = SimulationController()
    trunk.start()

    for _ in range(round(60.0 / SIMULATION_STEP_S)):
        trunk.advance()

    trunk.pause()
    case = BranchedCase(trunk)
    view = SimulationView((trunk,), case=case, run_identities=RunIdentities(_SESSION))
    shown.append(view)
    view.resize(1400, 1000)
    view.show()
    application.processEvents()
    view.present(False)
    view.add_run(case.fork_here())
    view.present(False)
    view.tab_strip.choose(_named(view.tab_strip.operations(0), "Pin Run 2"))

    for area in view.layout_container.model.areas():
        assert view.layout_container.frame(area.id).content.isVisible()

    monkeypatch.setattr(simulation_view_module, "assemble_chart_frame", failing)
    view.runs[0]._reset_button.click()
    application.processEvents()

    assert len(view.runs) == 1
    assert trunk.has_failed is True

    for area in view.layout_container.model.areas():
        frame = view.layout_container.frame(area.id)
        notice = frame.absent_notice

        if _shows_the_case(frame):
            assert notice is None or not notice.isVisible()
            assert frame.content.isVisible()
            assert not frame.pin_label.isVisible()
            continue

        assert notice is not None
        assert notice.isVisible()
        assert ordinary_spaces(notice.title_label.text()) == "Run 2 is not open."
        assert not frame.content.isVisible()


def _pinned_to_a_branch(
    application: QApplication, shown: list[SimulationView]
) -> tuple[SimulationView, SimulationController, SimulationController, QSlider]:
    """Return a dashboard pinned to a branch, its trunk, the branch and the branch's flow slider."""

    trunk = SimulationController()
    trunk.start()

    for _ in range(round(60.0 / SIMULATION_STEP_S)):
        trunk.advance()

    trunk.pause()
    case = BranchedCase(trunk)
    view = SimulationView((trunk,), case=case, run_identities=RunIdentities(_SESSION))
    shown.append(view)
    view.resize(1400, 1000)
    view.show()
    application.processEvents()
    view.present(False)
    branch = case.fork_here()
    view.add_run(branch)
    view.present(False)
    view.tab_strip.choose(_named(view.tab_strip.operations(0), "Pin Run 2"))
    controls = next(
        v for v in view.layout_container.views() if isinstance(v, ParameterControlsView)
    )
    dials = controls.rows[0].controls
    assert dials is not None

    return view, trunk, branch, dials._fresh_gas_flow_slider.slider


def test_a_dial_held_on_a_pinned_branch_that_is_dropped_leaves_the_case_running(
    application: QApplication, shown: list[SimulationView]
) -> None:
    """The branch's dials outlive it in the pinned Workspace, so its held handle is let go.

    Before this, the switch of Workspace let go of the handle, which asked the
    dashboard to end a preview on a run it no longer held. That halted the
    trunk with a failure (blind review of `PL-DV2W`, pass 2 F1).
    """

    view, trunk, _, slider = _pinned_to_a_branch(application, shown)
    slider.setSliderDown(True)
    held = slider.isSliderDown()

    view.runs[0]._reset_button.click()
    application.processEvents()
    view.tab_strip.cycle(1)
    application.processEvents()

    assert held, "the handle must be held for this to test it"
    assert len(view.runs) == 1
    assert not trunk.has_failed


def test_a_press_held_on_a_dropped_branch_s_dial_stops_stepping_and_leaves_the_case_running(
    application: QApplication, shown: list[SimulationView]
) -> None:
    """`PL-0VY7`: Fusion repeats a press held on a dial's track, also after the dial's run is gone.

    The Workspace is pinned to a branch, so the branch's dials stay when a
    Reset drops it. Before the fix, the next repeated step asked for a change
    to a run that was gone, which halted the trunk. The wait is longer than
    the 500 ms that Qt leaves before the first repeat.
    """

    view, trunk, branch, slider = _pinned_to_a_branch(application, shown)
    fusion = QStyleFactory.create("Fusion")
    fusion.setParent(slider)
    slider.setStyle(fusion)
    before = branch.settings().fresh_gas_flow_l_min
    left, none = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
    window = view.windowHandle()
    track_end = slider.mapTo(view, QPoint(slider.width() - 2, slider.height() // 2))

    QTest.mousePress(window, left, none, track_end)
    stepped = branch.settings().fresh_gas_flow_l_min
    view.runs[0]._reset_button.click()
    # The step is work in the branch, so the Reset asks before it drops it.
    question = view.runs[0]._reset_dialog
    assert question is not None
    question.discard_button.click()
    QTest.qWait(700)
    QTest.mouseRelease(window, left, none, track_end)

    assert stepped > before, "the press must step the branch's flow"
    assert len(view.runs) == 1
    assert not trunk.has_failed


def test_a_border_keeps_its_line_when_the_workspace_becomes_an_unchanged_copy(
    application: QApplication, shown: list[SimulationView]
) -> None:
    """The border still has the keyboard focus, and its line is the only sign of it.

    A switch to a copy that matches keeps the drawn Areas, and so the focus
    (blind review of `PL-DV2W`, pass 1 F3). The resize ends, so Escape does
    not bring back a size from the Workspace that was left.
    """

    view = _dashboard(application, shown, _ran(30.0))
    areas = view.layout_container
    view.activateWindow()
    border = Handle(0, (), 0)
    areas.focus_border(border)
    handle = areas._handle_widget(border)
    QTest.keyClick(handle, Qt.Key.Key_Down)
    QTest.keyClick(handle, Qt.Key.Key_Right)
    resized = areas.model
    assert handle.lit

    view.tab_strip.choose(_named(view.tab_strip.operations(0), DUPLICATE_LABEL))

    assert areas._handle_widget(border) is handle
    assert handle.hasFocus() and handle.lit

    QTest.keyClick(handle, Qt.Key.Key_Escape)

    assert areas.model == resized


def test_a_pinned_run_that_is_not_open_is_stated_in_every_area_of_the_runs(
    application: QApplication, shown: list[SimulationView]
) -> None:
    """A run from an earlier session with the same number is a different run (`PL-7Z84`).

    The open run is Run 1, and so was the pinned run in its own session. No
    text about the pin gives that number, because the user would take it for
    the open run (`PL-7H9X`).
    """

    earlier = RunId(SessionToken("f" * 32), 1)
    shipped = shipped_workspaces()
    pinned = shipped.replace(0, shipped.current.pinned_to(earlier))
    view = _dashboard(application, shown, SimulationController(), workspaces=pinned)

    for area in view.layout_container.model.areas():
        frame = view.layout_container.frame(area.id)
        notice = frame.absent_notice

        if _shows_the_case(frame):
            assert notice is None or not notice.isVisible()
            assert frame.content.isVisible()
            assert not frame.pin_label.isVisible()
            continue

        assert notice is not None
        assert notice.isVisible()
        assert notice.title_label.text() == "A run from an earlier session is not open."
        assert notice.body_label.text() == (
            "This Workspace is pinned to a run from an earlier session, so its Views show "
            "no run. Unpin it from the Workspace's tab to show the runs that are open."
        )
        assert frame.pin_label.isVisible()
        assert frame.pin_label.text() == "A run from an earlier session"
        assert not frame.content.isVisible()

    assert "Unpin a run from an earlier session" in [
        operation.label for operation in view.tab_strip.operations(0)
    ]
    # The entry gives no number even while no run is open.
    assert "Unpin a run from an earlier session" in [
        operation.label for operation in tab_operations(pinned, 0, (), session=_SESSION)
    ]

    # The region still shows the open run, which the pin never touches.
    assert view.runs[0].run_id == _RUN_1
    unpinned = _dashboard(application, shown, SimulationController())
    assert {
        value: widget.isVisibleTo(view)
        for value, widget in view.runs[0].unconditional_widgets().items()
    } == {
        value: widget.isVisibleTo(unpinned)
        for value, widget in unpinned.runs[0].unconditional_widgets().items()
    }

    QTest.mouseClick(view.tab_strip.tab_at(1), Qt.MouseButton.LeftButton)
    # A widget added to a shown layout is shown on the next pass of the loop.
    application.processEvents()

    for area in view.layout_container.model.areas():
        frame = view.layout_container.frame(area.id)
        assert frame.absent_notice is None or not frame.absent_notice.isVisible()
        assert frame.content.isVisible()


def _pinned_fork_notice(pinned: str) -> str:
    """What the Branch View says above its control while the Workspace is pinned (`PL-RXR8`)."""

    return (
        f"This Workspace is pinned to {pinned}, so it will not draw a branch taken here beside "
        "it. Unpin it from the Workspace's tab to compare the two runs here."
    )


def _case_words(view: SimulationView) -> dict[str, list[str]]:
    """The words a user reads in each View of the case, keyed by the View's class.

    A widget the View hides is left out, so two Views give the same words
    only when a user reads the same in both.
    """

    words: dict[str, list[str]] = {}

    for drawn in view.layout_container.views():
        if not isinstance(drawn, BookmarksView | BranchView):
            continue

        read: list[str] = []

        for child in drawn.findChildren(QWidget):
            if not child.isVisibleTo(drawn):
                continue

            if isinstance(child, QLabel | QAbstractButton):
                read.append(child.text())
            elif isinstance(child, QComboBox):
                read.extend(child.itemText(index) for index in range(child.count()))
            elif isinstance(child, QListWidget):
                read.extend(child.item(row).text() for row in range(child.count()))

        words[type(drawn).__name__] = read

    return words


def _case_with_a_branch() -> BranchedCase:
    """A trunk run for 60 s and paused, with a mark at 30 s, before any branch is taken."""

    trunk = SimulationController()
    trunk.add_time_bookmark(TimeBookmark(CaseInstant(30), "first look"))
    trunk.start()

    for _ in range(round(60.0 / SIMULATION_STEP_S)):
        trunk.advance()

    trunk.pause()

    return BranchedCase(trunk)


def _case_dashboard(
    application: QApplication, shown: list[SimulationView], workspaces: WorkspaceSet
) -> SimulationView:
    case = _case_with_a_branch()
    view = SimulationView(
        (case.trunk,), case=case, run_identities=RunIdentities(_SESSION), workspaces=workspaces
    )
    shown.append(view)
    view.resize(1400, 1000)
    view.show()
    application.processEvents()
    view.present(False)

    return view


def test_a_workspace_pinned_to_a_run_that_is_not_open_still_shows_the_case_s_marks_and_branch(
    application: QApplication, shown: list[SimulationView]
) -> None:
    """The Bookmarks and Branch Views show the case whatever run the Workspace is pinned to.

    The marks and the branch points belong to the case, and no run owns them.
    The Workspace here is pinned to a run of an earlier session, which is
    not open. Before `PL-1D3Z`, the pin's notice covered both Views, and the
    user lost the marks and the branch control until they unpinned the
    Workspace. Each View must read as it reads in the same Workspace unpinned,
    built afresh over a case built the same way: the mark at 30 s is listed,
    and the branch control offers induction and the mark. Neither Area's
    header names the pinned run.
    """

    layout = _case_views_layout()
    unpinned = _case_dashboard(application, shown, layout)
    expected = _case_words(unpinned)
    earlier = RunId(SessionToken("f" * 32), 1)
    pinned = _case_dashboard(
        application, shown, layout.replace(0, layout.current.pinned_to(earlier))
    )

    assert sorted(expected) == ["BookmarksView", "BranchView"]
    assert any("first look" in word for word in expected["BookmarksView"])
    # The one difference is the pin's notice above the branch control (`PL-RXR8`).
    assert _case_words(pinned) == {
        **expected,
        "BranchView": [
            _pinned_fork_notice("a run from an earlier session"),
            *expected["BranchView"],
        ],
    }

    for area in pinned.layout_container.model.areas():
        frame = pinned.layout_container.frame(area.id)

        if area.view in (BOOKMARKS, BRANCH):
            assert frame.content.isVisible(), f"the {area.view} View is covered"
            assert not frame.pin_label.isVisible(), f"the {area.view} header names the pin"
            assert frame.absent_notice is None or not frame.absent_notice.isVisible()
        else:
            assert not frame.content.isVisible()
            assert frame.absent_notice is not None and frame.absent_notice.isVisible()


def test_a_case_view_s_header_never_names_the_open_run_a_workspace_is_pinned_to(
    application: QApplication, shown: list[SimulationView]
) -> None:
    """While the pinned run is open, the headers of the Views of the case name no run (`PL-1D3Z`).

    The Bookmarks and Branch Views show the whole case while the Workspace is
    pinned to the trunk, so a header naming the trunk would say that the
    marks and the branch points are the trunk's alone. The chart's header
    names the trunk, as `PL-7Z84` asks of a View that shows one run.
    """

    layout = _case_views_layout()
    view = _case_dashboard(application, shown, layout)
    expected = _case_words(view)
    view.tab_strip.choose(_named(view.tab_strip.operations(0), "Pin Run 1"))

    assert _case_words(view) == {
        **expected,
        "BranchView": [_pinned_fork_notice("Run 1"), *expected["BranchView"]],
    }

    for area in view.layout_container.model.areas():
        frame = view.layout_container.frame(area.id)
        assert frame.content.isVisible()
        assert frame.pin_label.isVisible() is (area.view not in (BOOKMARKS, BRANCH)), area.view

        if frame.pin_label.isVisible():
            assert frame.pin_label.text() == "Run 1"


def _branch_here(view: SimulationView) -> BranchView:
    """Press "Branch here" in the dashboard's Branch View, and return that View."""

    branch_view = next(
        drawn for drawn in view.layout_container.views() if isinstance(drawn, BranchView)
    )
    panel = branch_view.panel
    assert panel is not None and panel.here_button.isVisible()
    panel.here_button.click()

    return branch_view


def _lock_caption(branch_view: BranchView) -> str:
    panel = branch_view.panel
    assert panel is not None and panel.lock_text.isVisible()

    return ordinary_spaces(panel.lock_text.text())


def test_a_branch_taken_in_a_workspace_pinned_to_a_run_that_is_not_open_says_where_it_went(
    application: QApplication, shown: list[SimulationView]
) -> None:
    """The Branch View says why the new comparison is not drawn, and how to draw it (`PL-YQ5J`).

    The Workspace is pinned to a run of an earlier session, so its chart's
    Area says that run is not open. Before `PL-YQ5J`, a branch taken there
    opened in no Area of the Workspace and nothing on screen said where it
    went. The branch opens as Run 2 beside Run 1. The chart's Area still
    shows the pinned run's notice and no other run. The Branch View's
    caption names the pin and the way to compare the two runs, and the page
    keeps the Branch View, not the hidden chart, in view.
    """

    layout = _case_views_layout()
    earlier = RunId(SessionToken("f" * 32), 1)
    view = _case_dashboard(application, shown, layout.replace(0, layout.current.pinned_to(earlier)))
    branch_view = _branch_here(view)
    application.processEvents()

    assert [run.run_id for run in view.runs] == [_RUN_1, _RUN_2]
    assert _lock_caption(branch_view).endswith(
        "This Workspace is pinned to a run from an earlier session, so it does not draw this "
        "comparison. Unpin it from the Workspace's tab to compare Run 1 and Run 2."
    )
    assert view._kept_in_view() is branch_view.panel

    for area in view.layout_container.model.areas():
        frame = view.layout_container.frame(area.id)

        if area.view == CONCENTRATION_CHART:
            assert not frame.content.isVisible()
            assert frame.absent_notice is not None and frame.absent_notice.isVisible()


def test_a_branch_taken_in_a_workspace_pinned_to_the_trunk_says_so_until_it_is_unpinned(
    application: QApplication, shown: list[SimulationView]
) -> None:
    """A Workspace pinned to the trunk draws the trunk alone, so a branch taken there is named.

    The chart keeps showing Run 1 alone after the branch, as the pin asks.
    The Branch View's caption names the pin and the way to compare the
    runs. Unpinning the Workspace draws both runs on the chart, and the
    caption is the comparison's lock alone again.
    """

    view = _case_dashboard(application, shown, _case_views_layout())
    view.tab_strip.choose(_named(view.tab_strip.operations(0), "Pin Run 1"))
    branch_view = _branch_here(view)
    application.processEvents()
    pinned_away = (
        "This Workspace is pinned to Run 1, so it does not draw this comparison. "
        "Unpin it from the Workspace's tab to compare Run 1 and Run 2."
    )

    assert [run.run_id for run in view.runs] == [_RUN_1, _RUN_2]
    assert _lock_caption(branch_view).endswith(pinned_away)
    assert _concentration(view).isVisible()

    view.tab_strip.choose(_named(view.tab_strip.operations(0), "Unpin Run 1"))
    application.processEvents()
    branch_view = next(
        drawn for drawn in view.layout_container.views() if isinstance(drawn, BranchView)
    )

    assert pinned_away not in _lock_caption(branch_view)
    assert "One comparison at a time." in _lock_caption(branch_view)
    assert view._kept_in_view() is _concentration(view).chart


def test_a_pinned_workspace_says_before_a_branch_that_it_will_not_draw_it(
    application: QApplication, shown: list[SimulationView]
) -> None:
    """The Branch View names the pin before the press, and stops once it is lifted (`PL-RXR8`).

    `PL-YQ5J` said where a branch went only after it was taken, once the case's
    one comparison slot was full. Here the Workspace is pinned to the trunk
    and no branch has been taken. The Branch View still offers its buttons,
    and above them says that a branch taken here will not be drawn beside
    the trunk. Unpinning the Workspace takes the sentence away. A Workspace
    pinned to a run of an earlier session says so in the same place.
    """

    view = _case_dashboard(application, shown, _case_views_layout())
    view.tab_strip.choose(_named(view.tab_strip.operations(0), "Pin Run 1"))
    application.processEvents()
    panel = _branch_panel(view)

    assert panel.here_button.isVisible()
    assert panel.pin_text.isVisible()
    assert panel.pin_text.text() == _pinned_fork_notice("Run 1")

    view.tab_strip.choose(_named(view.tab_strip.operations(0), "Unpin Run 1"))
    application.processEvents()
    panel = _branch_panel(view)

    assert panel.here_button.isVisible()
    assert not panel.pin_text.isVisible()


def test_a_workspace_pinned_to_a_run_that_is_not_open_says_so_before_a_branch(
    application: QApplication, shown: list[SimulationView]
) -> None:
    """A pin to a run of an earlier session is named before the press as it is after it."""

    layout = _case_views_layout()
    earlier = RunId(SessionToken("f" * 32), 1)
    view = _case_dashboard(application, shown, layout.replace(0, layout.current.pinned_to(earlier)))
    application.processEvents()
    panel = _branch_panel(view)

    assert panel.pin_text.isVisible()
    assert panel.pin_text.text() == _pinned_fork_notice("a run from an earlier session")


def _branch_panel(view: SimulationView) -> ForkPanel:
    """Return the panel of the dashboard's Branch View."""

    branch_view = next(
        drawn for drawn in view.layout_container.views() if isinstance(drawn, BranchView)
    )
    panel = branch_view.panel
    assert panel is not None

    return panel


def _case_views_layout() -> WorkspaceSet:
    """One Workspace of three Areas: the concentration chart, the bookmarks and the branch."""

    return WorkspaceSet(
        (
            Workspace(
                WorkspaceName("Case"),
                Origin.mine(),
                LayoutModel(
                    (
                        Window(
                            Split(
                                Orientation.COLUMN,
                                (0.5, 0.25, 0.25),
                                (
                                    Area(AreaId(1), CONCENTRATION_CHART),
                                    Area(AreaId(2), BOOKMARKS),
                                    Area(AreaId(3), BRANCH),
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
