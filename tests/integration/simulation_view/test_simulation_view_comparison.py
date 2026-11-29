"""The dashboard, driven headless against real runs.

These tests cover comparing a trunk and its branch: the lock, resets that drop a branch, and adding
a run.

`simulation_view_support.py` describes the whole suite.
"""

import re

import pytest
import shiboken6
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QAbstractSlider, QApplication, QLayout, QScrollArea, QWidget

from anesthesia_sim.app.area_layout import AreaNotice
from anesthesia_sim.app.controller import BranchedCase, SimulationController
from anesthesia_sim.app.dashboard_frame import (
    BRANCH_AGENT_LOCK_TEXT,
    BRANCH_RUN_INDEX,
    COMPARING_AGENT_LOCK_TEXT,
    MAX_DISPLAYED_RUNS,
    READOUT_PANELS,
    RESET_LABEL,
    TRUNK_RUN_INDEX,
    comparing_fork_lock_text,
    fork_offer,
    readouts,
    run_label,
)
from anesthesia_sim.app.playback import DEFAULT_PLAYBACK_RATE
from anesthesia_sim.app.qt_agent_cost import RunAgentCost
from anesthesia_sim.app.qt_schematic import RunSchematic
from anesthesia_sim.app.qt_widgets import ordinary_spaces
from anesthesia_sim.app.run_series import RecordedQuantity
from anesthesia_sim.app.run_surfaces import AccountingPanel
from anesthesia_sim.app.run_view import RunView
from anesthesia_sim.app.simulation_view import SimulationView
from anesthesia_sim.app.views import RunDials
from anesthesia_sim.core.supported_ranges import CaseInstant
from tests.integration.simulation_view.simulation_view_support import (
    COMPARED,
    RUN_IDS,
    _advance_to,
    _branched_case,
    _case_view,
    _concentration,
    _dials,
    _fork_panel,
    _mark_editor,
    _marks_panel,
    _paused_run_with_history,
    _select_agent,
    _set_fresh_gas_flow,
    _settle,
    _shown_view,
    _steps,
    _take_fork,
    _ticks,
    _visible_strings,
)


def test_a_branch_shows_the_agent_chip_in_place_of_the_selector(application: QApplication) -> None:
    """`PL-QRD1`, the branch half: a branch carries the agent of the case it continues.

    `SimulationController.set_agent` refuses a branch outright (`PL-TFX5`),
    so a selector on its row would refuse every input it accepted. The chip
    says which lock is in force, and it is not the one a Pause would lift.
    """

    view = _case_view(application, _branched_case())
    _take_fork(view, 60.0)
    branch = view.runs[1]

    assert branch._agent_dropdown.isHidden() is True
    assert branch._agent_dropdown.isEnabled() is False
    assert branch._running_agent_display.isHidden() is False
    assert branch._running_agent_lock_text.text() == BRANCH_AGENT_LOCK_TEXT


def test_the_trunks_selector_is_locked_while_two_runs_are_shown(application: QApplication) -> None:
    """`PL-QRD1`, the trunk half: `set_agent` succeeds on a trunk and destroys the case.

    With a branch displayed and the trunk paused, the trunk's selector was
    enabled. Choosing another agent restarted the trunk and left
    `BranchedCase` listing a branch of a run that no longer existed.
    `assemble_chart_frame` then refused the frame over the shared MAC axis.
    So `_halt_every_run` failed both runs over an input to one of them. The
    switch is now refused before it reaches the controller.
    """

    case = _branched_case()
    view = _case_view(application, case)
    trunk = view.runs[0]

    assert trunk._agent_dropdown.isHidden() is False

    _take_fork(view, 60.0)

    assert trunk._agent_dropdown.isHidden() is True
    assert trunk._agent_dropdown.isEnabled() is False
    assert trunk._running_agent_lock_text.text() == COMPARING_AGENT_LOCK_TEXT
    assert trunk.snapshot().agent_id == "sevoflurane"

    trunk._reset_button.click()
    _settle(application)

    assert trunk._agent_dropdown.isHidden() is False
    assert trunk._running_agent_display.isHidden() is True


def test_resetting_the_trunk_ends_the_comparison(application: QApplication) -> None:
    """Reset is the way back to one run, and the case it leaves has no branches.

    The trunk has started over, so it never passed through the instant at
    which the branch was taken. A branch left on the chart would show two
    curves claiming one patient under two managements, when they no longer
    describe one patient.
    """

    case = _branched_case()
    view = _case_view(application, case)
    _take_fork(view, 60.0)

    assert len(view.runs) == 2

    view.runs[0]._reset_button.click()
    _settle(application)

    assert len(view.runs) == 1
    assert view.case is not None
    assert view.case is not case
    assert view.case.trunk is view.runs[0].controller
    assert view.case.branches == ()
    assert _concentration(view).legend._run_count == 1
    assert view.runs[0]._run_name_text.isHidden() is True
    assert _fork_panel(view).take_button.isHidden() is False
    assert _fork_panel(view).lock_text.isHidden() is True
    assert _fork_panel(view).notice.notice() is None
    # A branch just taken holds nothing, so the Reset asked nothing (`PL-W5WX`).
    assert view.runs[0]._reset_dialog is None


def test_a_refused_branch_does_not_survive_a_one_run_reset(application: QApplication) -> None:
    """`PL-75P5`: a refusal names an instant of the run the trunk's Reset has just ended.

    The one-run case is every case before a user branches. The guard that
    spares a one-run dashboard its layout work once returned before the
    refusal was cleared. So the banner went on reporting an instant that the
    restarted run does not hold, since that run is back at induction.
    """

    case = _branched_case()
    view = _case_view(application, case)
    panel = _fork_panel(view)
    panel.set_offer(
        fork_offer(
            (CaseInstant(0), CaseInstant(60), CaseInstant(90)), marks=(), comparing=None, here=None
        ),
        None,
    )
    # The trunk is paused at 60 s, so a branch at 90 s is refused.
    panel.point_selector.setCurrentIndex(panel.point_selector.findData(90.0))
    panel.take_button.click()

    assert len(view.runs) == 1
    refusal = panel.notice.notice()
    assert refusal is not None
    assert "1m30s" in refusal

    view.runs[TRUNK_RUN_INDEX]._reset_button.click()
    _settle(application)

    assert view.runs[TRUNK_RUN_INDEX].snapshot().elapsed_s == 0.0
    assert view._fork_refusal is None
    assert panel.notice.notice() is None


def test_a_one_run_reset_leaves_a_case_with_no_branches(application: QApplication) -> None:
    """The case is a record of the trunk's run, so its Reset rebuilds it whatever is drawn.

    A fork whose drawing raised leaves a branch that the case keeps but the
    dashboard does not draw (`PL-08SS`). The test builds such a branch by
    forking the case directly. It must not outlive the trunk's Reset as a
    branch of a run that no longer exists, merely because one run was on
    screen.
    """

    case = _branched_case()
    view = _case_view(application, case)
    case.fork_at(CaseInstant(60))

    assert len(view.runs) == 1
    assert len(case.branches) == 1

    view.runs[TRUNK_RUN_INDEX]._reset_button.click()
    _settle(application)

    assert view.case is not None
    assert view.case is not case
    assert view.case.trunk is view.runs[TRUNK_RUN_INDEX].controller
    assert view.case.branches == ()


def test_resetting_a_branch_leaves_the_comparison_standing(application: QApplication) -> None:
    """A branch's Reset returns it to its fork, and only the trunk's Reset starts a new case.

    The test checks that the lock is still there, because that is the part
    that surprises a user (`PL-WG73`). The run they were trying to end has
    lost four steps of simulated case, and the control they were sent to
    press is still refused, under the same sentence.
    """

    case = _branched_case()
    view = _case_view(application, case)
    _take_fork(view, 60.0)
    branch = view.runs[BRANCH_RUN_INDEX]
    branch._start_button.click()
    _steps(branch, 4)
    branch._reset_button.click()
    _settle(application)

    assert len(view.runs) == 2
    assert view.case is case
    assert len(case.branches) == 1
    assert branch.snapshot().elapsed_s == pytest.approx(60.0)
    assert _fork_panel(view).lock_text.isHidden() is False
    assert _fork_panel(view).take_button.isHidden() is True


def _branch_holding_work(view: SimulationView, application: QApplication, work: str) -> RunView:
    """Take a branch at 60 s and give it one of the two kinds of work `has_recorded_run` checks.

    `elapsed` runs it four steps past its fork with nothing touched, and
    `change` records one fresh gas flow change at the fork with no time run.
    Either alone is work the trunk's Reset would discard.
    """

    _take_fork(view, 60.0)
    branch = view.runs[BRANCH_RUN_INDEX]

    if work == "elapsed":
        branch._start_button.click()
        _steps(branch, 4)
        branch._pause_button.click()
    else:
        _set_fresh_gas_flow(branch, 3.0)

    _settle(application)

    return branch


@pytest.mark.parametrize(
    ("work", "warning", "listed"),
    [
        (
            "elapsed",
            "Run 2 — branched at 1m and run to 1m4s, 1 recorded control change — will be "
            "discarded along with its chart history. This cannot be undone.",
            1,
        ),
        (
            "change",
            "Run 2 — branched at 1m, 2 recorded control changes — will be discarded along with "
            "its chart history. This cannot be undone.",
            2,
        ),
    ],
)
def test_resetting_the_trunk_asks_before_dropping_a_branch_that_holds_work(
    application: QApplication, work: str, warning: str, listed: int
) -> None:
    """Reset on Run 1 does not discard Run 2's work until the user agrees (`PL-W5WX`).

    The `work` parameter takes the values `elapsed` and `change`, one for each
    condition that `has_recorded_run` checks. A question that checked only one
    of them would miss the other. The expected warning is a literal string.
    Four steps of one second from the fork at 60 s reach 1m4s on the case clock.
    In both cases the branch's "Control changes" panel lists the trunk's
    change at 1m, which the branch opened with. For `change`, it also lists
    the user's change, recorded after the opened entry. The question
    counts what the panel lists (`PL-ZR49`).
    """

    case = _branched_case()
    view = _case_view(application, case)
    branch = _branch_holding_work(view, application, work)
    before = (branch.snapshot().elapsed_s, branch.controller.run_segments)

    view.runs[TRUNK_RUN_INDEX]._reset_button.click()
    _settle(application)

    dialog = view.runs[TRUNK_RUN_INDEX]._reset_dialog
    assert dialog is not None
    assert dialog.isVisible() is True
    assert ordinary_spaces(dialog.title_label.text()) == "Reset Run 1 and discard Run 2?"
    assert ordinary_spaces(dialog.body_labels[1].text()) == warning
    assert len(branch._control_timeline_text.text().splitlines()) == listed
    assert len(view.runs) == 2
    assert view.case is case
    assert (branch.snapshot().elapsed_s, branch.controller.run_segments) == before
    assert view.runs[TRUNK_RUN_INDEX].snapshot().elapsed_s == pytest.approx(60.0)


def test_resetting_the_trunk_asks_before_dropping_a_branch_set_back_to_the_earlier_flow(
    application: QApplication,
) -> None:
    """A branch that the user set back to the trunk's earlier flow holds work (`PL-ZR49`).

    The trunk's fresh gas flow went from 4 to 2 L/min at 1m, and a branch is
    taken there. The branch opens at 2 L/min, which is what the dial said.
    The user sets it back to 4 L/min at the fork. The branch's "Control
    changes" panel lists the trunk's change and then the user's, and the
    trunk's Reset asks before it discards the branch. Both blind review
    passes of the rework found that the user's change deleted the opened
    entry instead. The panel was then empty, and the trunk's Reset discarded
    the branch without asking.
    """

    case = _branched_case()
    view = _case_view(application, case)
    _take_fork(view, 60.0)
    branch = view.runs[BRANCH_RUN_INDEX]
    _set_fresh_gas_flow(branch, 4.0)
    _settle(application)

    assert branch.snapshot().fresh_gas_flow_l_min == 4.0
    assert len(branch._control_timeline_text.text().splitlines()) == 2

    view.runs[TRUNK_RUN_INDEX]._reset_button.click()
    _settle(application)

    dialog = view.runs[TRUNK_RUN_INDEX]._reset_dialog
    assert dialog is not None
    assert dialog.isVisible() is True
    assert ordinary_spaces(dialog.body_labels[1].text()) == (
        "Run 2 — branched at 1m, 2 recorded control changes — will be discarded along with "
        "its chart history. This cannot be undone."
    )
    assert len(view.runs) == 2
    assert view.case is case


def test_an_open_trunk_reset_question_follows_a_running_branch(application: QApplication) -> None:
    """The Reset question reports the branch's work as it is now (`PL-WM5P`).

    The question does not report the work as it was when it was asked.
    Before `PL-TPBH` a branch went on running while the trunk's question was
    open. The runs' ticks now hold while it is open, so the test moves the
    branch's controller directly, and the rewrite is kept as a guard. The
    test compares the warning with a literal string. Four steps of one second
    from the fork at 60 s reach 1m4s, and four more reach 1m8s. The one
    recorded change is the trunk's change at 1m. The branch opened with that
    change, and its "Control changes" panel lists it (`PL-ZR49`).
    """

    case = _branched_case()
    view = _case_view(application, case)
    branch = _branch_holding_work(view, application, "elapsed")
    trunk = view.runs[TRUNK_RUN_INDEX]
    branch._start_button.click()

    trunk._reset_button.click()
    dialog = trunk._reset_dialog
    assert dialog is not None
    assert "run to 1m4s" in dialog.body_labels[1].text()

    for _ in range(4):
        branch.controller.advance()

    view.present(False)

    assert ordinary_spaces(dialog.body_labels[1].text()) == (
        "Run 2 — branched at 1m and run to 1m8s, 1 recorded control change — will be "
        "discarded along with its chart history. This cannot be undone."
    )
    assert ordinary_spaces(dialog.title_label.text()) == "Reset Run 1 and discard Run 2?"


def _ten_tick_advance_s(run: RunView) -> int:
    """Fire ten ticks on `run`, one second of real time, and return how far its clock moved.

    A run played at real time takes one step in ten ticks. A run that is
    paused or held takes none.
    """

    before = run.snapshot().elapsed_s
    _ticks(run, 10)

    return run.snapshot().elapsed_s - before


@pytest.mark.parametrize("trunk_running", [True, False], ids=["running", "paused"])
def test_the_run_does_not_advance_while_a_reset_question_is_open(
    application: QApplication, trunk_running: bool
) -> None:
    """Every run holds while the trunk's Reset question is open, and resumes as it was (`PL-TPBH`).

    The question is window-modal, so the reader cannot press Pause while it
    is open. The project owner decided on 2026-10-31 that the runs hold and
    then carry on as they were. The branch is running throughout. The trunk
    is running in one case and paused in the other. After Keep, each run is
    in the state it was in before the question, at the same playback rate.
    """

    case = _branched_case()
    view = _case_view(application, case)
    branch = _branch_holding_work(view, application, "elapsed")
    trunk = view.runs[TRUNK_RUN_INDEX]
    branch._start_button.click()

    if trunk_running:
        trunk._start_button.click()

    tick_s = {run.run_id: _ten_tick_advance_s(run) for run in view.runs}
    assert tick_s[branch.run_id] > 0
    assert (tick_s[trunk.run_id] > 0) is trunk_running

    trunk._reset_button.click()
    dialog = trunk._reset_dialog
    assert dialog is not None
    assert dialog.isModal()
    held_at = [run.snapshot().elapsed_s for run in view.runs]

    for run in view.runs:
        _steps(run, 10)

    assert [run.snapshot().elapsed_s for run in view.runs] == held_at
    assert [run.is_running for run in view.runs] == [trunk_running, True]

    dialog.keep_button.click()
    _settle(application)

    assert trunk._reset_dialog is None
    assert {run.run_id: _ten_tick_advance_s(run) for run in view.runs} == tick_s
    assert [run.is_running for run in view.runs] == [trunk_running, True]


def test_a_running_run_holds_while_its_new_case_question_is_open(application: QApplication) -> None:
    """The question asked before a new agent discards the run holds it too (`PL-TPBH`)."""

    controller = _paused_run_with_history(60)
    controller.start()
    view = _shown_view(application, controller)
    run = view.runs[0]
    tick_s = _ten_tick_advance_s(run)

    _select_agent(run, "desflurane")
    dialog = run._new_case_dialog
    assert dialog is not None
    assert dialog.isModal()
    held_at = run.snapshot().elapsed_s
    _steps(run, 10)

    assert run.snapshot().elapsed_s == held_at

    dialog.keep_button.click()
    _settle(application)

    assert run._new_case_dialog is None
    assert run.is_running
    assert _ten_tick_advance_s(run) == tick_s != 0


def test_a_running_run_holds_while_a_workspace_question_is_open(application: QApplication) -> None:
    """A Workspace question blocks Pause as a Reset question does, so it holds the run too."""

    controller = _paused_run_with_history(60)
    controller.start()
    view = _shown_view(application, controller)
    run = view.runs[0]
    tick_s = _ten_tick_advance_s(run)
    strip = view.tab_strip
    _restore, reset_all = strip.default_operations()
    assert reset_all.question is not None

    strip.choose(reset_all)
    question = strip.question
    assert question is not None
    assert question.isModal()
    held_at = run.snapshot().elapsed_s
    _steps(run, 10)

    assert run.snapshot().elapsed_s == held_at

    question.keep_button.click()
    _settle(application)

    assert strip.question is None
    assert _ten_tick_advance_s(run) == tick_s != 0


def _shown_windows(application: QApplication) -> set[int]:
    """Every top-level window that is on screen now, by the identity of its widget."""

    return {id(widget) for widget in application.topLevelWidgets() if widget.isVisible()}


def test_editing_a_mark_while_a_run_plays_opens_no_window(application: QApplication) -> None:
    """A mark is added and removed with the run playing, and no window opens over the readouts.

    The marks editor was a window. While a run played it could cover the
    delivered concentration and four of the six compartment readouts, and on
    Wayland the application could neither place it nor find out where the
    reader had dragged it (`PL-CHX0`). The editor's fields are now in the
    Bookmarks View, inside an Area. So the only window on screen after the
    edits is the dashboard's own, and the run goes on and can be paused, as it
    could while the old editor was open (`PL-TPBH` blind review).
    """

    controller = _paused_run_with_history(60)
    controller.start()
    view = _shown_view(application, controller)
    run = view.runs[0]
    _settle(application)
    before = _shown_windows(application)

    editor = _mark_editor(view)
    editor.instant_spin.setValue(600)
    editor.time_label_edit.setText("intubation")
    editor.add_time_button.click()
    editor.compartment_combo.setCurrentIndex(
        editor.compartment_combo.findData(RecordedQuantity.ALVEOLAR.value)
    )
    editor.height_spin.setValue(0.8)
    editor.add_target_button.click()
    _marks_panel(view).times.rows[0].remove_button.click()
    _settle(application)

    assert controller.bookmarks.time_bookmarks == ()
    assert len(controller.bookmarks.mac_targets) == 1
    assert _shown_windows(application) == before
    assert id(view.window()) in before
    assert [w for w in view.findChildren(QWidget) if w.isWindow() and w.isVisible()] == []
    assert run.is_running
    assert _ten_tick_advance_s(run) > 0

    run._pause_button.click()

    assert not run.is_running


def test_declining_the_trunks_reset_leaves_every_run_as_it_was(application: QApplication) -> None:
    """Keeping the branch keeps the trunk too: nothing is reset, and the comparison stays open."""

    case = _branched_case()
    view = _case_view(application, case)
    branch = _branch_holding_work(view, application, "elapsed")
    trunk = view.runs[TRUNK_RUN_INDEX]
    branch_before = (branch.snapshot().elapsed_s, branch.controller.run_segments)
    trunk_before = (trunk.snapshot().elapsed_s, trunk.controller.run_segments)

    trunk._reset_button.click()
    dialog = trunk._reset_dialog
    assert dialog is not None
    assert dialog.keep_button.text() == "Keep Run 2"
    dialog.keep_button.click()
    _settle(application)

    assert trunk._reset_dialog is None
    assert len(view.runs) == 2
    assert view.case is case
    assert (branch.snapshot().elapsed_s, branch.controller.run_segments) == branch_before
    assert (trunk.snapshot().elapsed_s, trunk.controller.run_segments) == trunk_before


def test_confirming_the_trunks_reset_starts_the_case_over_without_the_branch(
    application: QApplication,
) -> None:
    """Confirming does what the trunk's Reset did unasked before `PL-W5WX`."""

    case = _branched_case()
    view = _case_view(application, case)
    _branch_holding_work(view, application, "elapsed")
    trunk = view.runs[TRUNK_RUN_INDEX]

    trunk._reset_button.click()
    dialog = trunk._reset_dialog
    assert dialog is not None
    assert dialog.discard_button.text() == "Reset and discard Run 2"
    dialog.discard_button.click()
    _settle(application)

    assert trunk._reset_dialog is None
    assert len(view.runs) == 1
    assert view.case is not None
    assert view.case is not case
    assert view.case.branches == ()
    assert trunk.snapshot().elapsed_s == 0.0


def _chart_span_in_viewport(view: SimulationView) -> tuple[int, int, int]:
    """The chart's top and bottom edges in the page's viewport, and the viewport's height."""

    scroll = view.findChild(QScrollArea)
    assert scroll is not None, "the dashboard has no scroll area"
    viewport = scroll.viewport()
    chart = _concentration(view).chart
    top = chart.mapTo(viewport, QPoint(0, 0)).y()

    return top, top + chart.height(), viewport.height()


@pytest.mark.parametrize("door", ["selector", "here"])
def test_taking_a_branch_leaves_the_concentration_chart_in_view(
    application: QApplication, door: str
) -> None:
    """`PL-562Z`: the chart the user branched to compare on is wholly on screen afterwards.

    At 1600 x 1000 the branch's readouts push the chart down to about
    y 869-1229 of a 1000 px viewport, measured with this scroll removed on
    2026-10-18. Both branch controls are pressed, because both are ways to
    ask for the comparison.
    """

    view = _case_view(application, _branched_case(), width_px=1600)

    if door == "selector":
        _take_fork(view, 60.0)
    else:
        _fork_panel(view).here_button.click()

    _settle(application)
    _settle(application)

    assert len(view.runs) == 2
    top, bottom, viewport_height = _chart_span_in_viewport(view)
    assert top >= 0
    assert bottom <= viewport_height


def test_the_page_stops_holding_the_chart_once_the_reader_scrolls(
    application: QApplication,
) -> None:
    """The scroll a branch makes is the dashboard's until the reader scrolls the page themselves.

    After that the reader owns the page. So a later change of layout does not
    scroll the page back. Here that change is a shorter window, which moves
    the chart. Since `PL-CBYS` the page scrolls only where the window is too
    small for the Areas' least heights, so the test opens a 700 px window.
    """

    view = _case_view(application, _branched_case(), width_px=1600, height_px=700)
    _take_fork(view, 60.0)
    _settle(application)
    scroll = view.findChild(QScrollArea)
    assert scroll is not None
    bar = scroll.verticalScrollBar()
    assert bar.value() > 0

    bar.triggerAction(QAbstractSlider.SliderAction.SliderToMinimum)
    view.resize(1600, 600)
    _settle(application)

    assert bar.value() == 0


def test_the_comparison_lock_names_the_run_whose_reset_ends_it(application: QApplication) -> None:
    """`PL-WG73` end to end: the words in the lock are on screen, on the button that works.

    `test_the_comparison_lock_names_a_control_the_user_can_press` checks
    the sentence against what `run_label` and `RESET_LABEL` say. This test
    checks that the runs those names refer to are the ones drawn, and that
    each carries its name where a reader meets its Reset. It also checks that
    the Reset the sentence sends the reader to is the one that lifts the
    lock. Neither half is worth anything alone, because a name attributes a
    control only if the reader can find what it refers to.
    """

    view = _case_view(application, _branched_case())
    _take_fork(view, 60.0)

    lock = ordinary_spaces(_fork_panel(view).lock_text.text())

    assert lock == comparing_fork_lock_text(COMPARED)

    for index, run in enumerate(view.runs):
        assert run._run_name_text.text() == run_label(RUN_IDS[index])
        assert run._run_name_text.isHidden() is False
        assert run._run_name_text.text() in lock
        assert run._reset_button.text() == RESET_LABEL
        assert run._reset_button.isHidden() is False

    # Find the run that the way out is about by reading the sentence as a
    # user reads it, not by looking it up by position. A lock that named
    # both runs correctly but paired each with the other's outcome would pass
    # every assertion above. It would still send the reader to the button
    # that keeps the mode.
    way_out, _, _ = lock.partition(";")
    named = [run for run in view.runs if run._run_name_text.text() in way_out]

    assert len(named) == 1
    assert named[0] is view.runs[TRUNK_RUN_INDEX]

    named[0]._reset_button.click()
    _settle(application)

    assert len(view.runs) == 1
    assert _fork_panel(view).lock_text.isHidden() is True
    assert _fork_panel(view).take_button.isHidden() is False


def test_a_branch_added_while_the_dashboard_runs_gets_its_own_step_timer(
    application: QApplication,
) -> None:
    """`start_simulation_timer` started the runs that existed then, and this one did not exist.

    Without its own timer a branch would sit at its fork however often the
    user pressed Start.
    """

    view = _case_view(application, _branched_case())

    _take_fork(view, 60.0)
    assert view.runs[1]._step_timer.isActive() is False

    view.runs[0]._reset_button.click()
    _settle(application)
    view.start_simulation_timer()

    try:
        _take_fork(view, 0.0)

        assert view.runs[1]._step_timer.isActive() is True
    finally:
        view.stop_timers()


def test_a_run_added_to_a_paused_dashboard_is_drawn_on_the_next_tick(
    application: QApplication,
) -> None:
    """`add_run` draws nothing, and the next render tick draws the run it added.

    A caller of the public method that did not present afterwards left the
    plot on the old run set while both legends already named the new one,
    because the tick drew only while a run was running or a frame was owed
    (`PL-0LG6`). The tick now reads the run set and the new run's unwritten
    record itself (`PL-X7D5`). A branch taken through the control still
    draws exactly once: its press draws the frame, and the tick after it
    finds nothing owed.
    """

    case = _branched_case()
    view = _case_view(application, case)
    presented = view.presented_frames

    view.add_run(case.fork_at(CaseInstant(60)))

    assert view.presented_frames == presented, "add_run drew a frame of its own"

    view.render_tick()

    assert view.presented_frames == presented + 1
    assert _concentration(view).chart.frame is not None
    assert len(_concentration(view).chart.frame.runs) == 2
    assert _concentration(view).chart.drawn_points(BRANCH_RUN_INDEX, RecordedQuantity.ALVEOLAR)[0]

    view.render_tick()

    assert view.presented_frames == presented + 1, "a frame drawn for nothing owed"

    taken = _case_view(application, _branched_case())
    presented = taken.presented_frames

    _take_fork(taken, 60.0)
    taken.render_tick()

    assert taken.presented_frames == presented + 1


def test_adding_a_third_run_is_refused(application: QApplication) -> None:
    """The cap belongs to the display, so it applies to the public method as well as the control."""

    view = _case_view(application, _branched_case())
    _take_fork(view, 60.0)

    with pytest.raises(
        ValueError,
        match=re.escape(f"the dashboard displays 1 to {MAX_DISPLAYED_RUNS} runs at once, not 3"),
    ):
        view.add_run(SimulationController())


def test_adding_a_run_on_another_agent_is_refused(application: QApplication) -> None:
    """One ×MAC ruler cannot describe two agents, whenever the second run arrives."""

    view = _case_view(application, _branched_case())

    with pytest.raises(
        ValueError,
        match=re.escape(
            "every displayed run must be on the same agent, because they share one MAC axis "
            "and one set of clinical references; the dashboard is showing sevoflurane and "
            "this run is on desflurane"
        ),
    ):
        view.add_run(SimulationController(agent_id="desflurane"))


def test_a_mark_added_after_a_fork_reaches_both_runs(application: QApplication) -> None:
    """The marks belong to the case, so the run added after construction is written too."""

    view = _case_view(application, _branched_case())
    _take_fork(view, 60.0)
    editor = _mark_editor(view)
    editor.instant_spin.setValue(300)
    editor.add_time_button.click()

    marked = [run.snapshot().bookmarks.time_bookmarks for run in view.runs]

    assert len(marked) == 2
    assert marked[0] == marked[1]
    assert [bookmark.instant_s for bookmark in marked[0]][-1] == pytest.approx(300.0)


def test_resetting_a_case_less_dashboards_first_run_keeps_the_others(
    application: QApplication,
) -> None:
    """`PL-LQ19`: a dashboard with no case has no branches, so Reset drops nothing.

    The runs of a case-less dashboard are independent trunks. The constructor
    accepts them, and the two-trunk tests build them. So the first run
    starting over says nothing about the second. Dropping the second would
    destroy a recorded run over an input to another one, through the action
    a reader uses to start a single run again.
    """

    other = _paused_run_with_history()
    view = _shown_view(application, SimulationController(), other)

    assert view.case is None
    assert len(view.runs) == 2

    view.runs[0]._reset_button.click()
    _settle(application)

    assert len(view.runs) == 2
    assert view.runs[1].controller is other
    assert view.runs[1].snapshot().elapsed_s == pytest.approx(60.0)
    assert view.runs[1].snapshot().has_recorded_run is True


def test_add_run_refuses_a_run_the_case_never_sanctioned(application: QApplication) -> None:
    """`PL-K5NY`: two curves on one axis claim one patient, so a stranger is refused.

    Every guard but this one passed a fresh controller on the displayed
    agent: it was placed as "Run 2", drawn in the same frame against the same
    ×MAC ruler and named by `run_label` exactly as a branch is, while the
    case went on holding one run. `CLAUDE.md` names the correct number under
    the wrong patient context as a failure of the value.
    """

    case = _branched_case()
    view = _case_view(application, case)
    stranger = SimulationController()

    with pytest.raises(
        ValueError,
        match=re.escape(
            "a displayed run must be a branch of the case on the dashboard, because two "
            "curves on one axis assert one patient under two managements; this run is a "
            "trunk of its own and was never branched from this case"
        ),
    ):
        view.add_run(stranger)

    assert len(view.runs) == 1
    assert stranger not in case.runs


def test_add_run_refuses_a_branch_of_another_case(application: QApplication) -> None:
    """A run that is somebody else's branch is refused, and the message says which."""

    view = _case_view(application, _branched_case())
    elsewhere = BranchedCase(_paused_run_with_history())
    foreign = elsewhere.fork_at(CaseInstant(60))

    with pytest.raises(ValueError, match=re.escape("opened at 60 s but belongs to another case")):
        view.add_run(foreign)

    assert len(view.runs) == 1


def test_a_dashboard_with_no_case_cannot_gain_a_run(application: QApplication) -> None:
    """A second run is a branch of the first, and loose runs have no case to branch."""

    view = _shown_view(application, SimulationController())

    with pytest.raises(
        ValueError,
        match=re.escape("this dashboard holds no case, so it has no branches to display"),
    ):
        view.add_run(SimulationController())

    assert len(view.runs) == 1


# ------------------------------------------- what a branch asks for, and what it leaves


def _fresh_branch_at(elapsed_s: int) -> SimulationController:
    """A run built the way `_branched_case`'s trunk was, then played on to `elapsed_s` and paused.

    A branch taken at the trunk's 60 s keyframe opens on the trunk's state there, under the trunk's
    settings. So this run, built without the branch control, holds the state that the branch
    holds once it has been played to the same instant (`.claude/rules/test-oracles.md` rule 2).
    """

    controller = _paused_run_with_history()
    controller.start()
    _advance_to(controller, elapsed_s)
    controller.pause()

    return controller


def test_a_branch_paused_after_it_ran_is_drawn_at_its_new_instant_at_once(
    application: QApplication,
) -> None:
    """A branch's Pause draws the frame it asks for at the press, at the instant it reached.

    A run asks for a frame through its `presentation_requested` signal, and `_place_run` connects
    that signal to the dashboard's `present`. It is the only connection, for the runs the
    dashboard opened over and for a branch taken later alike (`PL-FKN7`). Pause is a discrete
    action, so it draws one frame at once (`PL-R2YM`). Steps draw nothing, the render tick is not
    fired, and nothing here presents after the press. So the frame read is the one the press
    drew. Without the connection, the chart and the branch's readouts would still show the branch
    at 1m, the frame its Start drew, until a later render tick found its record changed.

    The expected readouts are those of a run built directly and played to the same instant.
    """

    view = _case_view(application, _branched_case())
    _take_fork(view, 60.0)
    branch = view.runs[BRANCH_RUN_INDEX]
    branch._start_button.click()
    _steps(branch, 10)
    presented = view.presented_frames

    branch._pause_button.click()

    assert view.presented_frames == presented + 1, "the branch's Pause drew no frame"
    branch_times, _ = _concentration(view).chart.drawn_points(
        BRANCH_RUN_INDEX, RecordedQuantity.ALVEOLAR
    )
    assert max(branch_times) == pytest.approx(70.0)
    assert [
        (panel.value_label.text(), panel.secondary_label.text())
        for panel in branch._readout_row.panels
    ] == [
        (readout.value, readout.secondary)
        for readout in readouts(_fresh_branch_at(70).snapshot(), DEFAULT_PLAYBACK_RATE)
    ]


def test_a_key_press_on_a_branchs_dial_draws_its_control_mark_at_once(
    application: QApplication,
) -> None:
    """A step of a branch's dial reaches the dashboard, which draws the change on the chart at once.

    A dial input asks for its frame through the run's `input_presentation_requested` signal,
    which `_place_run` connects to the dashboard's `present_input` (`PL-2WVC`). The first input of
    a burst draws its frame at once. The branch has been played to 1m10s and paused, so the
    change is recorded at 70 s, an instant at which neither run's chart held a mark before.
    """

    view = _case_view(application, _branched_case())
    _take_fork(view, 60.0)
    branch = view.runs[BRANCH_RUN_INDEX]
    branch._start_button.click()
    _steps(branch, 10)
    branch._pause_button.click()
    chart = _concentration(view).chart

    assert 70.0 not in chart.control_mark_times(BRANCH_RUN_INDEX)

    presented = view.presented_frames
    QTest.keyClick(_dials(branch)._fresh_gas_flow_slider.slider, Qt.Key.Key_Right)

    assert view.presented_frames == presented + 1, "the step of the branch's dial drew no frame"
    assert 70.0 in chart.control_mark_times(BRANCH_RUN_INDEX)
    assert 70.0 not in chart.control_mark_times(TRUNK_RUN_INDEX)


def test_a_dropped_branch_can_no_longer_make_the_dashboard_draw(application: QApplication) -> None:
    """`_remove_run` disconnects both of a run's requests for a frame before it deletes the run.

    The run is deleted with `deleteLater`, so it still exists until Qt next delivers deferred
    deletions. Until then its signals can still fire. Disconnected, they reach nothing, so a run
    that is no longer on the dashboard cannot make it draw a frame or leave one owed (`PL-FKN7`).
    """

    view = _case_view(application, _branched_case())
    _take_fork(view, 60.0)
    dropped = view.runs[BRANCH_RUN_INDEX]
    # The branch was just taken and holds nothing, so the trunk's Reset asks nothing.
    view.runs[TRUNK_RUN_INDEX]._reset_button.click()

    assert len(view.runs) == 1
    assert shiboken6.isValid(dropped), (
        "the dropped branch was deleted before its signals could fire"
    )

    presented = view.presented_frames
    dropped.presentation_requested.emit(False)
    dropped.presentation_requested.emit(True)
    dropped.input_presentation_requested.emit()

    assert view.presented_frames == presented, "the dropped branch made the dashboard draw"
    assert view._render_pending is False, "the dropped branch left the dashboard owing a frame"

    _settle(application)

    assert not shiboken6.isValid(dropped)


def _laid_out_widgets(layout: QLayout) -> tuple[QWidget, ...]:
    """The widgets that `layout` holds directly, in its order, without nested layouts or spacers."""

    items = (layout.itemAt(index) for index in range(layout.count()))

    return tuple(
        widget for item in items if item is not None and (widget := item.widget()) is not None
    )


def _added_widgets(
    before: dict[QLayout, tuple[QWidget, ...]], layouts: set[QLayout]
) -> set[QWidget]:
    """The widgets that `layouts` hold now and did not hold in `before`."""

    return {
        widget
        for layout in layouts
        for widget in _laid_out_widgets(layout)
        if widget not in before[layout]
    }


def test_resetting_the_trunk_takes_every_widget_the_branch_placed_off_the_dashboard(
    application: QApplication,
) -> None:
    """The trunk's Reset leaves no part of the dropped branch on the dashboard.

    A fork adds the branch's widgets in two places (`PL-R17Y`). Outside the Areas, `_place_run`
    adds the branch's notice, a holder in each of the transport, readout and record columns, and
    one reading in each of the trunk's readout panels. `_remove_run` must take every one of them
    out, or a second run's controls and readings would stay on screen around a run that no
    longer exists. The test finds these widgets by comparing every layout before and after the
    fork, rather than by reading the dashboard's list of them. So it also catches a widget placed
    without being listed for removal.

    Inside the Areas, the Views build the branch's dials, schematic and panels from each frame,
    and the frame after the Reset holds one run. The test first checks that the fork built each
    of them, so that their deletion is checked rather than assumed. An Area builds a notice of
    its own the first time it is too small for its View, and keeps it, hidden, while the View
    fits. That notice is the Area's and not the run's, so it may stay once the run is gone.
    """

    view = _case_view(application, _branched_case())
    container = view.layout_container
    before = {layout: _laid_out_widgets(layout) for layout in view.findChildren(QLayout)}
    _take_fork(view, 60.0)
    _settle(application)
    branch = view.runs[BRANCH_RUN_INDEX]
    (branch_name,) = {panel.run_name_label.text() for panel in branch._readout_row.panels}
    changed = {layout for layout in before if _laid_out_widgets(layout) != before[layout]}
    in_areas = {
        layout
        for layout in changed
        if (holder := layout.parentWidget()) is not None and container.isAncestorOf(holder)
    }
    shared = changed - in_areas
    placed = _added_widgets(before, shared)
    built_in_areas = _added_widgets(before, in_areas)

    # The notice, the three holders, and one reading in each readout panel.
    assert len(placed) == 4 + len(READOUT_PANELS)
    assert placed == set(view._slots[BRANCH_RUN_INDEX].placed), (
        "the dashboard did not list for removal every widget it placed for the branch"
    )
    built_types = {type(widget) for widget in built_in_areas}
    assert {RunDials, RunSchematic, AccountingPanel, RunAgentCost} <= built_types, (
        f"the Views built only {sorted(kind.__name__ for kind in built_types)} for the branch"
    )
    assert any(branch_name in text for text in _visible_strings(view))

    view.runs[TRUNK_RUN_INDEX]._reset_button.click()
    _settle(application)

    assert {layout: _laid_out_widgets(layout) for layout in shared} == {
        layout: before[layout] for layout in shared
    }
    assert [widget for widget in placed if shiboken6.isValid(widget)] == []
    assert not shiboken6.isValid(branch)
    kept = [widget for widget in built_in_areas if shiboken6.isValid(widget)]
    assert all(isinstance(widget, AreaNotice) for widget in kept), (
        f"the Areas kept the branch's {[type(widget).__name__ for widget in kept]}"
    )
    assert not any(widget.isVisible() for widget in kept)
    assert [text for text in _visible_strings(view) if branch_name in text] == []
