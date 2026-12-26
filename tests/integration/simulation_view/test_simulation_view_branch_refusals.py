"""The dashboard, driven headless against real runs.

These tests cover a branch the case refuses, and how the refusal is shown.

`simulation_view_support.py` describes the whole suite.
"""

import dataclasses
import logging
from typing import NoReturn

import pytest
from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QApplication, QWidget

from anesthesia_sim.app import run_presentation as run_presentation_module
from anesthesia_sim.app.bookmarks import MacTarget, TimeBookmark
from anesthesia_sim.app.controller import MarkForkPoint
from anesthesia_sim.app.dashboard_frame import (
    FORK_NOTHING_SELECTED_TEXT,
    HERE_FORK_LABEL_TEMPLATE,
    STATUS_FAILED_TEXT,
    ForkPoint,
    fork_offer,
)
from anesthesia_sim.app.formatting import format_elapsed
from anesthesia_sim.app.run_series import RecordedQuantity
from anesthesia_sim.app.view_registry import AGENT_ACCOUNTING, BRANCH
from anesthesia_sim.core.concentration import MacMultiple, MacPercent
from anesthesia_sim.core.parameters import load_agent_parameters
from anesthesia_sim.core.supported_ranges import CaseInstant
from tests.integration.announcement_support import ASSERTIVE, Announcement, record_announcements
from tests.integration.simulation_view.simulation_view_support import (
    _branched_case,
    _case_view,
    _failure_details,
    _fork_panel,
    _halted_trunk_case,
    _marks_panel,
    _paused_run_with_history,
    _read_the_alveolar_quotient_as,
    _select_agent,
    _select_fork_entry,
    _set_fresh_gas_flow,
    _settle,
    _shown_view,
    _take_fork,
)


def test_a_branch_rebuilt_on_changed_data_is_refused_in_the_user_s_words(
    application: QApplication, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """A branch whose rebuilt values differ from its trunk's tells the user what to do.

    The agent's MAC is read again from its file when a branch is built, so a
    file edited after the trunk began gives the branch another MAC. The branch
    panel used to show the code's field names and each value's `repr`, such as
    "agent_mac is 1.8 in this run and 1.9 on the branch", and nothing a user
    could do (`PL-72X2`). The panel now shows a sentence for the user, and
    the field-by-field detail goes to the failure log.
    """

    case = _branched_case()
    view = _case_view(application, case)
    panel = _fork_panel(view)
    on_file = load_agent_parameters(case.trunk.snapshot().agent_id)
    edited = dataclasses.replace(
        on_file, mac_at_age_40_percent=MacPercent(on_file.mac_at_age_40_percent + 0.1)
    )
    monkeypatch.setattr(
        "anesthesia_sim.core.uptake_system.load_agent_parameters", lambda agent_id: edited
    )
    panel.point_selector.setCurrentIndex(panel.point_selector.findData(60.0))

    with caplog.at_level(logging.ERROR, logger="anesthesia_sim"):
        panel.take_button.click()

    assert len(view.runs) == 1
    assert case.branches == ()
    assert panel.notice.notice() == (
        "Branch not opened — a branch at 1m would not open on the values this run held "
        "there, so it would be a different case rather than another way of managing this "
        "one. The simulator's data may have changed since this run began, or the "
        "simulator may have a fault. Reopen the simulator and run the case again to "
        "branch it. If this notice comes back at the same point, the cause is a fault in "
        "the simulator"
    )
    assert "agent_mac is " in caplog.text


@pytest.mark.parametrize("door", ["take", "here"])
def test_a_fork_on_a_run_whose_snapshot_refuses_keeps_no_branch(
    application: QApplication,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
    door: str,
) -> None:
    """A fork on a trunk whose snapshot raises ends in the halt, and the case keeps no branch.

    The case used to keep the branch before `add_run` read its snapshot to draw it. On a
    run whose snapshot rejects a value (`PL-7DJK`), that read raised out of the slot. The
    press showed nothing and left a branch that was kept but never drawn. A second press
    kept a second one (`PL-08SS`). Both fork handlers now read the trunk's snapshot first,
    through the halt.
    """

    case = _branched_case()
    view = _case_view(application, case)
    _read_the_alveolar_quotient_as(monkeypatch, 1.0000001)
    capfd.readouterr()

    if door == "take":
        _take_fork(view, 60.0)
    else:
        _fork_panel(view).here_button.click()

    assert "Traceback" not in capfd.readouterr().err
    assert case.branches == ()
    assert len(view.runs) == 1
    assert case.trunk.has_failed is True
    assert view.runs[0]._status_text.text() == STATUS_FAILED_TEXT


@pytest.mark.parametrize("kind", ["time", "target"])
def test_removing_a_mark_on_a_run_whose_snapshot_refuses_restates_the_halt(
    application: QApplication,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
    kind: str,
) -> None:
    """Pressing a mark's Remove button on a run whose snapshot raises shows the halt.

    The remove handler reads the reference run's snapshot to find the pressed row's mark.
    They used to read it outside the code that halts the run on an error. So on a run
    whose snapshot rejects a value, the press raised out of the slot. The button did
    nothing, and nothing on screen said why (`PL-F2T2`). The read now goes through the
    halt, so the run shows as stopped and the mark stays where it was.
    """

    controller = _paused_run_with_history()
    time_mark = TimeBookmark(CaseInstant(30), "check")
    target = MacTarget(RecordedQuantity.ALVEOLAR, MacMultiple(0.5))
    controller.add_time_bookmark(time_mark)
    controller.add_mac_target(target)
    view = _shown_view(application, controller)
    panel = _marks_panel(view)
    remove = (panel.times if kind == "time" else panel.targets).rows[0].remove_button
    _read_the_alveolar_quotient_as(monkeypatch, 1.0000001)
    capfd.readouterr()

    remove.click()

    assert "Traceback" not in capfd.readouterr().err
    assert controller.has_failed is True
    assert view.runs[0]._status_text.text() == STATUS_FAILED_TEXT
    assert controller.bookmarks.time_bookmarks == (time_mark,)
    assert controller.bookmarks.mac_targets == (target,)


def test_a_drag_whose_readouts_refuse_halts_the_run(
    application: QApplication, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    """A dial whose readouts cannot be built after a drag halts the run, and says so on screen.

    After a dragged dial is applied, the run's own labels are rewritten at once from a
    snapshot. `setting_readouts` raises there for a control that can offer no setting.
    Only the apply step was inside the guard. So the exception escaped the slot, and the
    run still showed "Paused" with no banner (`PL-M3M2`). The exception now halts the run
    first. The dial write in the halt raises again, and that second exception still
    reaches the console.
    """

    controller = _paused_run_with_history()
    view = _shown_view(application, controller)
    run = view.runs[0]

    def no_setting(settings: object) -> NoReturn:
        raise ValueError("this control can offer no setting")

    monkeypatch.setattr(run_presentation_module, "setting_readouts", no_setting)
    capfd.readouterr()

    _set_fresh_gas_flow(run, 4.0)

    assert controller.has_failed is True
    assert run._status_text.text() == STATUS_FAILED_TEXT
    assert run._start_button.isEnabled() is False
    notice = run._notice_text.notice()
    assert notice is not None
    assert "can offer no setting" in _failure_details(run)


def test_unmarking_the_mark_the_trunk_stopped_on_leaves_the_fork_here(
    application: QApplication,
) -> None:
    """Unmarking ends the halt and not the pause, so the control stays and drops the mark.

    The run stays where it stopped either way, and a user who unmarks the
    instant they stopped on can still branch at it. What changes is that no
    mark stopped the run there any more, so the label stops saying one did.
    """

    case, view = _halted_trunk_case(application)
    halted_s = case.trunk.snapshot().elapsed_s
    mark = case.trunk.snapshot().bookmarks.time_bookmarks[0]
    case.trunk.remove_time_bookmark(mark)
    view.present(False)

    assert case.trunk.snapshot().bookmark_halt is None
    assert _fork_panel(view).here_button.text() == HERE_FORK_LABEL_TEMPLATE.format(
        instant=format_elapsed(halted_s)
    )

    _fork_panel(view).here_button.click()

    assert len(case.branches) == 1
    assert case.branches[0].began_at_s == halted_s


def test_a_branch_the_case_refuses_is_reported_and_adds_no_run(application: QApplication) -> None:
    """`resumed_at` refuses a second the run has not reached rather than approximating.

    The trunk is paused at 60 s, so it stores no state for 90 s. The control
    cannot offer such an instant, because `fork_offer` builds the offer from
    `fork_points_s`. So the test gives the dashboard an offer that lists one,
    as a frame gives it the real offer, and hands it to the branch View, to
    reach the guard behind it. A
    refusal leaves the case and the display untouched and says which instant
    was refused.
    """

    case = _branched_case()
    view = _case_view(application, case)
    panel = _fork_panel(view)
    unreached = ForkPoint(CaseInstant(90), format_elapsed(90.0), None)
    view._show_fork_offer(
        fork_offer(
            (CaseInstant(0), CaseInstant(60), unreached.instant_s),
            marks=(),
            comparing=None,
            here=None,
        )
    )
    view._show_case_views()
    panel.point_selector.setCurrentIndex(panel.point_selector.findData(90.0))

    assert panel.selected_point() == unreached
    assert case.trunk.snapshot().elapsed_s == 60

    panel.take_button.click()

    assert len(view.runs) == 1
    assert case.branches == ()
    notice = panel.notice.notice()
    assert notice is not None
    # The refused instant is written as the entry the user chose wrote it,
    # "1m30s", not in raw seconds (`PL-CCVP`).
    assert unreached.label == "1m30s"
    assert f"no state at {unreached.label} to branch from" in notice
    assert "90 s" not in notice


def test_a_mark_branch_the_case_refuses_is_reported_and_adds_no_run(
    application: QApplication,
) -> None:
    """A branch taken at a mark asks the case again on the press, and a refusal reaches the notice.

    An entry can outlive what it offers, by the gap between a frame and a
    press. So `_handle_fork` hands the mark back to the case rather than
    trusting the entry. Here the dashboard's last offer, and so the panel,
    holds an entry for a mark that the trunk does not hold. An unmark that
    lands in that gap leaves such an entry behind. `fork_at_mark` refuses it
    and names the instant, rather than branching anywhere near it.
    """

    case = _branched_case()
    view = _case_view(application, case)
    panel = _fork_panel(view)
    unmarked = TimeBookmark(CaseInstant(30), "since removed")
    view._show_fork_offer(
        fork_offer(
            case.fork_points_s,
            marks=(MarkForkPoint(unmarked, CaseInstant(30)),),
            comparing=None,
            here=None,
        )
    )
    view._show_case_views()
    _select_fork_entry(view, f"{format_elapsed(30)}, on your mark")

    selected = panel.selected_point()
    assert selected is not None
    assert selected.mark == unmarked
    assert case.trunk.snapshot().bookmarks.time_bookmarks == ()

    panel.take_button.click()

    assert len(view.runs) == 1
    assert case.branches == ()
    notice = panel.notice.notice()
    assert notice is not None
    assert "no time bookmark stands at 30s," in notice


def test_a_branch_control_with_nothing_selected_says_so(application: QApplication) -> None:
    """A press that cannot name an instant is reported rather than ignored."""

    view = _case_view(application, _branched_case())
    _fork_panel(view).point_selector.clear()
    _fork_panel(view).take_button.click()

    assert len(view.runs) == 1
    assert _fork_panel(view).notice.notice() == FORK_NOTHING_SELECTED_TEXT


def test_each_refused_branch_press_is_read_out_once(
    application: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A screen reader is interrupted at each refused press, and at nothing else (`PL-J7Z5`).

    A user who presses again is told again, so a second press is not met
    with silence. A branch View built again shows the standing refusal
    without reading it out.
    """

    view = _case_view(application, _branched_case())
    recorded = record_announcements(monkeypatch)
    _fork_panel(view).point_selector.clear()

    for _ in range(2):
        _fork_panel(view).take_button.click()
        _settle(application)

    assert recorded == [Announcement(FORK_NOTHING_SELECTED_TEXT, ASSERTIVE)] * 2

    recorded.clear()
    (area,) = (area for area in view.layout_container.model.areas() if area.view == BRANCH)
    view.layout_container.choose_view(area.id, AGENT_ACCOUNTING)
    _settle(application)
    view.layout_container.choose_view(area.id, BRANCH)
    _settle(application)
    view.present(False)
    _settle(application)

    assert _fork_panel(view).notice.notice() == FORK_NOTHING_SELECTED_TEXT
    assert recorded == []


def test_a_refused_branch_shows_its_reason_between_the_selector_and_the_here_button(
    application: QApplication,
) -> None:
    """The reason for a refused press is the row under the button that was pressed (`PL-9YPR`).

    As the panel's last row, the reason fell below the fold of a short Area,
    under the "Branch here" row. A refused press then changed nothing that a
    user could see.
    """

    view = _case_view(application, _branched_case())
    panel = _fork_panel(view)
    panel.point_selector.setCurrentIndex(-1)
    panel.take_button.click()
    _settle(application)

    assert panel.notice.notice() == FORK_NOTHING_SELECTED_TEXT
    assert panel.here_button.isHidden() is False

    def top(widget: QWidget) -> int:
        return widget.mapTo(panel, QPoint(0, 0)).y()

    assert top(panel.take_button) < top(panel.notice) < top(panel.here_button)


def test_an_agent_change_clears_the_fork_refusal_notice(application: QApplication) -> None:
    """`PL-BM6X`: an agent change clears a branch-panel notice about the case it ended.

    An agent change on the trunk starts a new case, as Reset does. Until
    `PL-BM6X`, only Reset told the dashboard so, and the branch panel went on
    saying "Select an instant to branch at" about a case no longer on screen.
    Both ways of changing the agent are checked: a run that has recorded
    something asks first, and one that has recorded nothing switches at once.
    """

    view = _case_view(application, _branched_case())
    trunk = view.runs[0]
    _fork_panel(view).point_selector.clear()
    _fork_panel(view).take_button.click()

    assert _fork_panel(view).notice.notice() == FORK_NOTHING_SELECTED_TEXT

    _select_agent(trunk, "desflurane")
    dialog = trunk._new_case_dialog
    assert dialog is not None
    dialog.discard_button.click()

    assert trunk.controller.agent_id == "desflurane"
    assert _fork_panel(view).notice.notice() is None

    _fork_panel(view).point_selector.clear()
    _fork_panel(view).take_button.click()

    assert _fork_panel(view).notice.notice() == FORK_NOTHING_SELECTED_TEXT
    assert trunk.controller.snapshot().has_recorded_run is False

    _select_agent(trunk, "isoflurane")

    assert trunk._new_case_dialog is None
    assert trunk.controller.agent_id == "isoflurane"
    assert _fork_panel(view).notice.notice() is None
