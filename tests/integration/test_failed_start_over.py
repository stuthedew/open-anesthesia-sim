"""A Reset or an agent change that raises part-way still withholds the discarded run's values.

`PL-MVCF` found that `RunView` counted a start-over only after
`SimulationController.reset()` returned. `reset()` clears the run's state
before its last statements, so a Reset that raised after that point left a run
at 0 s while the panel still counted it as the run the last frame drew. When
frames then failed, the halt kept that frame's values: a clock of 10 min and a
circuit at 1.61 % under a run that stood at 0 s.

These tests inject the failure into `SimulationController._note_recorded_settings`,
which `reset()` calls after the run's state is cleared, and into
`_forget_reached_marks`, which an agent change calls after the run is replaced. They
also make every frame fail. The expected texts are typed from what a user sees on
a withheld card: a dash in place of the value, with its unit.

An agent change that fails before the run is replaced must change nothing
(`PL-SZ8Y`). A failed read of the patient's data file once left the new agent's
name on screen over the old agent's simulation, because the name was written
before the file was read. The last tests here make every call that builds the new
run fail in turn, and check that the old run is exactly as it was.
The tests render under the `offscreen` platform that `tests/conftest.py`
selects.
"""

import sys
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from types import CodeType, FrameType
from typing import NoReturn

import pytest
from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QApplication

from anesthesia_sim.app import simulation_view as simulation_view_module
from anesthesia_sim.app.bookmarks import BookmarkStandings, MacMultiple, MacTarget, MarkStanding
from anesthesia_sim.app.controller import RunStatus, SimulationController, SimulationSnapshot
from anesthesia_sim.app.dashboard_frame import READOUT_PANELS, REFUSED_RESET_WAY_OUT_TEXT
from anesthesia_sim.app.failures import FailureKind
from anesthesia_sim.app.run_series import RecordedQuantity
from anesthesia_sim.app.run_view import RunView
from anesthesia_sim.app.simulation_view import SimulationView
from anesthesia_sim.app.view_registry import AGENT_ACCOUNTING
from anesthesia_sim.app.views import AccountingView
from anesthesia_sim.core import parameters as parameters_module
from anesthesia_sim.core import uptake_system as uptake_system_module
from anesthesia_sim.core.exceptions import SimulationConfigurationError
from anesthesia_sim.core.governing_equations import UptakeEquationSettings
from anesthesia_sim.core.simulation_step import SIMULATION_STEP_S
from anesthesia_sim.core.supported_ranges import FreshGasFlow
from tests.integration.simulation_view.simulation_view_support import _failure_details

_SECONDS_PER_MINUTE = 60.0
_WINDOW_WIDTH_PX = 1400
_WINDOW_HEIGHT_PX = 1000

#: The index of the clock among the readout cards, and of every card that shows
#: a compartment's concentration.
_CLOCK_INDEX = next(index for index, panel in enumerate(READOUT_PANELS) if panel.quantity is None)
_COMPARTMENT_INDICES = tuple(
    index for index, panel in enumerate(READOUT_PANELS) if panel.quantity is not None
)

_SHOWN_VIEWS: list[SimulationView] = []


@pytest.fixture(scope="module")
def application() -> Iterator[QApplication]:
    existing = QApplication.instance()

    yield existing if isinstance(existing, QApplication) else QApplication([])


@pytest.fixture(autouse=True)
def _torn_down_views(application: QApplication) -> Iterator[None]:
    yield

    for view in _SHOWN_VIEWS:
        view.stop_timers()
        view.close()
        view.deleteLater()

    _SHOWN_VIEWS.clear()
    application.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    application.processEvents()


def _shown_run(application: QApplication, controller: SimulationController) -> RunView:
    """The only run of a dashboard over `controller`, shown and presented once."""

    view = SimulationView((controller,))
    _SHOWN_VIEWS.append(view)
    view.resize(_WINDOW_WIDTH_PX, _WINDOW_HEIGHT_PX)
    view.show()
    application.processEvents()
    view.present(False)

    return view.runs[0]


def _failing_assembly(*args: object, **kwargs: object) -> NoReturn:
    """Stand in for `assemble_chart_frame`, so that every frame fails."""

    raise RuntimeError("this frame could not be assembled")


def _failing_note(self: SimulationController) -> NoReturn:
    """Stand in for a method that runs after the state is cleared or replaced."""

    raise RuntimeError("the reset failed after it cleared the run")


def _refused_patient_load() -> NoReturn:
    """Stand in for `load_reference_adult_parameters`, whose file an agent change reads again."""

    raise SimulationConfigurationError("the reference adult's parameters could not be read")


def _refused_load(agent_id: str) -> NoReturn:
    """Stand in for `load_agent_parameters`, which runs before an agent change replaces the run."""

    raise SimulationConfigurationError(f"the {agent_id} parameters could not be read")


def _cards(run: RunView) -> list[tuple[str, str]]:
    return [
        (panel.value_label.text(), panel.secondary_label.text())
        for panel in run._readout_row.panels
    ]


def _a_paused_run_at_10_minutes() -> SimulationController:
    controller = SimulationController()
    controller.start()

    for _ in range(round(10 * _SECONDS_PER_MINUTE / SIMULATION_STEP_S)):
        controller.advance()

    controller.pause()

    return controller


def test_a_reset_that_raises_after_clearing_the_run_withholds_every_value(
    application: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The halt shows dashes, not the 10 min frame of the run that Reset discarded."""

    controller = _a_paused_run_at_10_minutes()
    run = _shown_run(application, controller)
    assert run._readout_row.panels[_CLOCK_INDEX].value_label.text() == "10m"
    # An accounting View is chosen into the last Area, so that its panel is
    # drawn when Reset fails (`PL-RF2S` builds the panel only where an Area
    # shows it).
    layout = _SHOWN_VIEWS[-1].layout_container
    layout.choose_view(list(layout._views)[-1], AGENT_ACCOUNTING)
    application.processEvents()
    monkeypatch.setattr(SimulationController, "_note_recorded_settings", _failing_note)
    monkeypatch.setattr(simulation_view_module, "assemble_chart_frame", _failing_assembly)

    run._reset_button.click()

    assert controller.has_failed is True
    assert controller.snapshot().elapsed_s == 0.0
    cards = _cards(run)
    assert cards[_CLOCK_INDEX][0] == "—"
    assert [cards[index] for index in _COMPARTMENT_INDICES] == [("—%", "— ×MAC")] * len(
        _COMPARTMENT_INDICES
    )
    accounting_panels = [
        shown.panels[0]
        for shown in _SHOWN_VIEWS[-1].layout_container.views()
        if isinstance(shown, AccountingView)
    ]
    assert accounting_panels
    assert [panel._agent_accounting_detail_text.text() for panel in accounting_panels] == [
        "No frame has been drawn since the run started over."
    ] * len(accounting_panels)
    # Reset ran, so the banner names the failure and does not say that Reset
    # was refused (blind review of `PL-MVCF`).
    notice = run._notice_text.notice()
    assert notice is not None
    assert "RuntimeError: the reset failed after it cleared the run" in _failure_details(run)
    assert REFUSED_RESET_WAY_OUT_TEXT not in notice


def test_a_reset_refused_before_it_clears_anything_keeps_the_last_frame(
    application: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A refusal that leaves the run as it was is not a start-over, so the halt keeps the frame.

    `reset()` reads the settings record before it clears anything, and that read
    is the one step the core refuses (`PL-M4M0`). The run then still stands at
    10 min, and the last frame drawn describes it.
    """

    controller = _a_paused_run_at_10_minutes()
    run = _shown_run(application, controller)
    drawn = _cards(run)
    # Scale each tissue's perfusion fraction, past its guard, so that the tissue
    # flows sum to 6 L/min against a cardiac output of 5 L/min. The settings
    # record that `reset()` reads first then refuses them (`PL-M4M0`).
    patient = controller._state.uptake_system.patient
    scale = 6.0 / patient.cardiac_output_l_min

    for tissue in patient.tissues:
        object.__setattr__(tissue, "perfusion_fraction", tissue.perfusion_fraction * scale)

    monkeypatch.setattr(simulation_view_module, "assemble_chart_frame", _failing_assembly)

    run._reset_button.click()

    assert controller.has_failed is True
    assert controller.snapshot().elapsed_s == pytest.approx(10 * _SECONDS_PER_MINUTE)
    assert _cards(run) == drawn
    assert drawn[_CLOCK_INDEX][0] == "10m"


def test_an_agent_change_that_raises_after_rebuilding_the_run_withholds_every_value(
    application: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A switch that raised after the run was rebuilt has still discarded the run on screen."""

    controller = SimulationController()
    run = _shown_run(application, controller)
    assert run._readout_row.panels[_CLOCK_INDEX].value_label.text() != "—"
    monkeypatch.setattr(SimulationController, "_forget_reached_marks", _failing_note)
    monkeypatch.setattr(simulation_view_module, "assemble_chart_frame", _failing_assembly)
    combo = run._agent_dropdown

    combo.setCurrentIndex(combo.findData("desflurane"))

    assert controller.has_failed is True
    assert controller.agent_id == "desflurane"
    cards = _cards(run)
    assert cards[_CLOCK_INDEX][0] == "—"
    assert [cards[index] for index in _COMPARTMENT_INDICES] == [("—%", "— ×MAC")] * len(
        _COMPARTMENT_INDICES
    )


def test_an_agent_change_refused_before_it_replaces_the_run_keeps_the_last_frame(
    application: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A switch refused before the run is replaced is a refused setting, not a start-over.

    An agent change reads the new agent's parameters before it writes
    anything to the controller. A refusal there leaves the run as it was, so
    the frame on screen still describes it (blind review of `PL-MVCF`).
    """

    controller = SimulationController()
    run = _shown_run(application, controller)
    drawn = _cards(run)
    assert drawn[_CLOCK_INDEX][0] == "0s"
    monkeypatch.setattr(uptake_system_module, "load_agent_parameters", _refused_load)
    monkeypatch.setattr(simulation_view_module, "assemble_chart_frame", _failing_assembly)
    combo = run._agent_dropdown

    combo.setCurrentIndex(combo.findData("desflurane"))

    assert controller.agent_id == "sevoflurane"
    assert _cards(run) == drawn
    notice = run._notice_text.notice()
    assert notice is not None
    assert "the desflurane parameters could not be read" in notice


def test_a_failed_read_of_the_patient_s_file_leaves_the_old_agent_named_and_playing(
    application: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The banner says that the simulation is unchanged, so the agent and the play state are too."""

    controller = SimulationController()
    run = _shown_run(application, controller)
    controller.start()
    monkeypatch.setattr(
        uptake_system_module, "load_reference_adult_parameters", _refused_patient_load
    )
    combo = run._agent_dropdown

    combo.setCurrentIndex(combo.findData("desflurane"))

    notice = run._notice_text.notice()
    assert notice is not None
    assert "the reference adult's parameters could not be read" in notice
    assert "The simulation is unchanged and keeps its previous setting." in notice
    assert combo.currentText() == "Sevoflurane"
    assert controller.is_running is True
    snapshot = controller.snapshot()
    assert snapshot.agent_id == "sevoflurane"
    assert snapshot.agent_display_name == "Sevoflurane"
    assert snapshot.agent_mac_percent == 1.80
    assert snapshot.max_delivered_concentration_percent == 8.0


#: A height that the run below reaches well before 300 s.
_MARK = MacTarget(RecordedQuantity.ALVEOLAR, MacMultiple(0.1))
_ASKED_AT_S = 300
_STEPPED_AFTER_S = 60

#: What `_build_state` calls after its first write to the controller, in order.
#: Each only assigns empty values, so it has nothing that can be refused.
_CALLED_AFTER_THE_FIRST_WRITE = (
    SimulationController._forget_reached_marks.__code__,
    SimulationController._clear_control_timeline.__code__,
)


class _CallFailed(Exception):
    """The failure that `_failing_at_call` puts in place of one call."""


@dataclass(frozen=True)
class _RunFacts:
    """Everything about a run that an agent change could alter."""

    snapshot: SimulationSnapshot
    status: RunStatus
    settings: UptakeEquationSettings
    standings: BookmarkStandings
    runs_discarded: int


def _facts(controller: SimulationController) -> _RunFacts:
    return _RunFacts(
        snapshot=controller.snapshot(),
        status=controller.status(),
        settings=controller._state.uptake_system.equation_settings(),
        standings=controller.bookmark_standings(),
        runs_discarded=controller.runs_discarded,
    )


def _step(controller: SimulationController, duration_s: int) -> None:
    for _ in range(duration_s // SIMULATION_STEP_S):
        controller.advance()


def _a_playing_run_that_has_reached_a_mark() -> SimulationController:
    """A sevoflurane run at 300 s, playing, with a changed flow and a mark it has passed."""

    controller = SimulationController()
    controller.set_fresh_gas_flow(FreshGasFlow(2.0))
    controller.add_mac_target(_MARK)
    controller.start()

    while controller.snapshot().elapsed_s < _ASKED_AT_S:
        # The run stops itself once, on the step that reaches the mark.
        controller.start()
        controller.advance()

    return controller


def _a_run_stopped_on_a_mark() -> SimulationController:
    """A sevoflurane run that stopped itself on the step that reached a mark."""

    controller = SimulationController()
    controller.add_mac_target(_MARK)
    controller.start()

    while controller.is_running:
        controller.advance()

    assert controller.snapshot().bookmark_halt is not None

    return controller


def _a_failed_run() -> SimulationController:
    """A sevoflurane run that a failure stopped, and that only a new run can clear."""

    controller = SimulationController()
    controller.start()
    _step(controller, _STEPPED_AFTER_S)
    controller.fail("the step failed", kind=FailureKind.NUMERICAL)

    return controller


def _change_agent_failing_at_call(controller: SimulationController, number: int) -> CodeType | None:
    """Change the agent to desflurane, and fail the call of that number in `_build_state`.

    Counting the calls, rather than naming them, also covers a file read or a
    constructor that is added to `_build_state` later.

    Args:
        controller: The run to ask.
        number: Which of the Python calls that `_build_state` makes itself
            fails, counted from zero. The call raises before it does anything.

    Returns:
        The code of the call that failed. `None` if `_build_state` makes fewer
        calls, and the agent has then changed.
    """

    building = SimulationController._build_state.__code__
    calls_seen = 0
    failed: list[CodeType] = []

    def fail_one_call(frame: FrameType, event: str, _argument: object) -> None:
        nonlocal calls_seen

        if event != "call" or frame.f_back is None or frame.f_back.f_code is not building:
            return

        if calls_seen == number:
            failed.append(frame.f_code)
            raise _CallFailed

        calls_seen += 1

    previous: Callable[..., object] | None = sys.getprofile()
    sys.setprofile(fail_one_call)

    try:
        controller.set_agent("desflurane")
    except _CallFailed:
        pass
    finally:
        sys.setprofile(previous)

    return failed[0] if failed else None


def test_an_agent_change_that_fails_at_any_call_that_builds_the_new_run_changes_nothing() -> None:
    """Each call is made to fail in turn, and the old run then goes on as if never asked."""

    never_asked = _a_playing_run_that_has_reached_a_mark()
    before = _facts(never_asked)
    _step(never_asked, _STEPPED_AFTER_S)
    after = _facts(never_asked)
    assert before.snapshot.is_running is True
    assert before.standings.mac_targets[_MARK] is MarkStanding.REACHED
    failed_calls: list[str] = []

    while True:
        controller = _a_playing_run_that_has_reached_a_mark()
        failed = _change_agent_failing_at_call(controller, len(failed_calls))

        if failed is None or failed in _CALLED_AFTER_THE_FIRST_WRITE:
            break

        failed_calls.append(failed.co_qualname)
        assert _facts(controller) == before, f"{failed.co_qualname} failed"
        _step(controller, _STEPPED_AFTER_S)
        assert _facts(controller) == after, f"{failed.co_qualname} failed"

    # The read of the data files and the build of the system are among the calls tried.
    assert "load_uptake_system_parameters" in failed_calls
    assert "AgentUptakeSystem.from_parameters" in failed_calls


@pytest.mark.parametrize("stopped_run", [_a_run_stopped_on_a_mark, _a_failed_run])
def test_a_failed_agent_change_leaves_a_stopped_run_stopped_for_the_same_reason(
    stopped_run: Callable[[], SimulationController],
) -> None:
    """A run that a failure stopped stays stopped, so Start stays off."""

    before = _facts(stopped_run())
    assert before.snapshot.is_running is False
    number = 0

    while True:
        controller = stopped_run()
        failed = _change_agent_failing_at_call(controller, number)

        if failed is None or failed in _CALLED_AFTER_THE_FIRST_WRITE:
            break

        assert _facts(controller) == before, f"{failed.co_qualname} failed"
        number += 1

    assert number > 0


def test_an_agent_change_calls_only_methods_that_clear_after_its_first_write() -> None:
    """So no call that could be refused comes after the old run is gone."""

    called_after: list[CodeType] = []
    number = 0

    while True:
        controller = SimulationController()
        failed = _change_agent_failing_at_call(controller, number)

        if failed is None:
            break

        if controller.runs_discarded != 1:
            called_after.append(failed)

        number += 1

    assert tuple(called_after) == _CALLED_AFTER_THE_FIRST_WRITE


def test_an_agent_change_reads_each_data_file_once(monkeypatch: pytest.MonkeyPatch) -> None:
    """The MAC shown and the system simulated come from one read of each file.

    A file that was edited between two reads could otherwise give the screen
    one MAC and the simulation another.
    """

    read = parameters_module._load_packaged_json
    names: list[str] = []

    def counted_read(package: str, filename: str) -> object:
        names.append(filename)

        return read(package, filename)

    controller = SimulationController()
    monkeypatch.setattr(parameters_module, "_load_packaged_json", counted_read)
    controller.set_agent("desflurane")
    snapshot = controller.snapshot()

    assert sorted(names) == [
        "desflurane.json",
        "reference_adult.json",
        "reference_circle_system.json",
    ]
    assert snapshot.agent_mac_percent == 6.6
    assert snapshot.delivered_concentration_percent == 6.6
