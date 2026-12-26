"""The dashboard, driven headless against real runs.

These tests cover its constructor, transport, sliders and playback.

`simulation_view_support.py` describes the whole suite.
"""

import re
from collections.abc import Callable
from enum import Enum

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QAccessible, QAccessibleInterface, QKeyEvent, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QProxyStyle,
    QSlider,
    QStyle,
    QStyleFactory,
    QStyleHintReturn,
    QStyleOption,
    QStyleOptionSlider,
    QWidget,
)

from anesthesia_sim.app.control_record import CONTROL_INPUT_DISPLAY_UNITS
from anesthesia_sim.app.controller import SimulationController
from anesthesia_sim.app.dashboard_frame import MAX_DISPLAYED_RUNS, slider_position
from anesthesia_sim.app.formatting import (
    CONCENTRATION_DISPLAY_DECIMALS,
    FLOW_DISPLAY_DECIMALS,
    format_flow,
    format_playback_rate,
)
from anesthesia_sim.app.playback import (
    DEFAULT_PLAYBACK_RATE,
    SUPPORTED_PLAYBACK_RATES,
    playback_rate_for,
)
from anesthesia_sim.app.qt_widgets import ParameterSlider
from anesthesia_sim.app.run_view import RunView
from anesthesia_sim.app.simulation_view import SimulationView
from anesthesia_sim.app.theme import ACCENT_TEXT, INK, MUTED, PANEL
from anesthesia_sim.app.view_registry import (
    AGENT_ACCOUNTING,
    CONCENTRATION_CHART,
    PARAMETER_CONTROLS,
)
from anesthesia_sim.app.views import CompartmentSchematicView, ConcentrationView, WashInView
from anesthesia_sim.app.workspace_tabs import DUPLICATE_LABEL
from anesthesia_sim.core.simulation_step import SIMULATION_STEP_S
from anesthesia_sim.core.supported_ranges import (
    MAXIMUM_ALVEOLAR_VENTILATION_L_MIN,
    MAXIMUM_CARDIAC_OUTPUT_L_MIN,
    MAXIMUM_FRESH_GAS_FLOW_L_MIN,
    MINIMUM_ALVEOLAR_VENTILATION_L_MIN,
    MINIMUM_CARDIAC_OUTPUT_L_MIN,
    MINIMUM_FRESH_GAS_FLOW_L_MIN,
    FreshGasFlow,
)
from anesthesia_sim.layout.model import LayoutModel
from anesthesia_sim.layout.shipped import shipped_workspaces
from anesthesia_sim.layout.tree import Area, AreaId, Orientation, Split, Window
from anesthesia_sim.layout.workspace import Origin, Workspace, WorkspaceName, WorkspaceSet
from tests.integration.simulation_view.simulation_view_support import (
    _EVERY_VIEW,
    _advance,
    _branched_case,
    _case_view,
    _concentration,
    _dials,
    _drag,
    _hold_thumb,
    _leave_the_box,
    _select_agent,
    _select_playback_rate,
    _set_delivered_percent,
    _set_fresh_gas_flow,
    _setting_row,
    _settle,
    _shown_view,
    _steps,
    _take_fork,
    _visible_strings,
    _wash_in,
)

# ------------------------------------------------------- the constructor


def test_a_dashboard_refuses_to_be_built_with_no_run() -> None:
    """A dashboard with no run has no agent, no ruler and nothing to draw."""

    with pytest.raises(
        ValueError,
        match=re.escape(f"the dashboard displays 1 to {MAX_DISPLAYED_RUNS} runs at once, not 0"),
    ):
        SimulationView(())


def test_a_dashboard_refuses_more_runs_than_may_be_displayed() -> None:
    """`ROADMAP.md` limits the comparison to two runs, for the reason below.

    With three runs, no visual channel is left to tell one run from another.
    Color and line style carry the compartment, and line width has only two
    levels. A third curve would be drawn with nothing to identify it.
    """

    assert MAX_DISPLAYED_RUNS == 2

    with pytest.raises(
        ValueError,
        match=re.escape(f"the dashboard displays 1 to {MAX_DISPLAYED_RUNS} runs at once, not 3"),
    ):
        SimulationView(tuple(SimulationController() for _ in range(MAX_DISPLAYED_RUNS + 1)))


def test_a_dashboard_refuses_two_runs_on_different_agents() -> None:
    """One ×MAC ruler and one set of references cannot describe two agents.

    With two agents on one chart, one run's traces would be read against the
    other agent's divisor. That gives a correct number under the wrong label,
    which `CLAUDE.md`'s standard treats as a failure of the value.
    """

    with pytest.raises(
        ValueError,
        match=re.escape(
            "every displayed run must be on the same agent, because they share one MAC axis "
            "and one set of clinical references; given desflurane, sevoflurane"
        ),
    ):
        SimulationView((SimulationController(), SimulationController(agent_id="desflurane")))


# --------------------------------------------------------- the transport


def test_every_transport_button_declares_its_own_foreground(application: QApplication) -> None:
    """None of the three is left to take its label color from the host palette.

    `PL-DHBX`: a button that declares no foreground is drawn in the color of
    Qt's palette `ButtonText` role. That role follows the host appearance
    rather than this interface. Under macOS Dark it went near-white, while
    every surface around it kept this light theme's colors. Both states are
    checked because the defect arrived twice. Declaring `:enabled` alone still
    left the *unavailable* button invisible on the project owner's screen.

    `transport_button_stylesheet` carries the colors. This test checks that
    `RunView` applies them, which a test of the helper alone would not catch.
    """

    view = _shown_view(application, SimulationController())
    run = view.runs[0]
    transport = (run._start_button, run._pause_button, run._reset_button)

    for button in transport:
        sheet = button.styleSheet()

        assert f"QPushButton:enabled {{ color: {INK}; }}" in sheet
        assert f"QPushButton:disabled {{ color: {MUTED}; }}" in sheet
        assert f"background-color: {PANEL}" in sheet


def test_start_pause_reset_handlers_drive_the_real_controller(application: QApplication) -> None:
    """Each button acts on the run through its own click, and draws its own frame."""

    controller = SimulationController()
    view = _shown_view(application, controller)
    run = view.runs[0]
    presented = view.presented_frames

    run._start_button.click()

    assert controller.is_running is True
    assert run._status_text.text() == "Running"
    assert run._start_button.isEnabled() is False
    assert run._pause_button.isEnabled() is True
    assert view.presented_frames == presented + 1

    _steps(run, 10)
    run._pause_button.click()

    assert controller.is_running is False
    assert run._status_text.text() == "Paused"
    assert view.presented_frames == presented + 2

    run._reset_button.click()

    assert controller.snapshot().elapsed_s == 0.0
    assert run._elapsed_time_text.text() == "0s"
    assert view.presented_frames == presented + 3


def test_the_status_word_is_drawn_in_its_own_emphasis(application: QApplication) -> None:
    """Running is drawn in the accent color and Paused in muted, so word and color agree."""

    controller = SimulationController()
    view = _shown_view(application, controller)
    run = view.runs[0]

    assert MUTED in run._status_text.styleSheet()

    run._start_button.click()

    assert ACCENT_TEXT in run._status_text.styleSheet()
    assert MUTED not in run._status_text.styleSheet()


# ------------------------------------------------------------ the sliders


def test_the_integer_sliders_span_the_supported_input_ranges(application: QApplication) -> None:
    """The ranges are read from the constructed controls, not from module constants."""

    run = _shown_view(application, SimulationController()).runs[0]

    for control, minimum, maximum in (
        (
            _dials(run)._fresh_gas_flow_slider,
            MINIMUM_FRESH_GAS_FLOW_L_MIN,
            MAXIMUM_FRESH_GAS_FLOW_L_MIN,
        ),
        (
            _dials(run)._alveolar_ventilation_slider,
            MINIMUM_ALVEOLAR_VENTILATION_L_MIN,
            MAXIMUM_ALVEOLAR_VENTILATION_L_MIN,
        ),
        (
            _dials(run)._cardiac_output_slider,
            MINIMUM_CARDIAC_OUTPUT_L_MIN,
            MAXIMUM_CARDIAC_OUTPUT_L_MIN,
        ),
    ):
        assert control.slider.minimum() == slider_position(minimum, FLOW_DISPLAY_DECIMALS)
        assert control.slider.maximum() == slider_position(maximum, FLOW_DISPLAY_DECIMALS)


def _accessible_tree(root: QAccessibleInterface) -> list[QAccessibleInterface]:
    """Every node of the accessible tree under `root`, as Qt hands it to the platform."""

    nodes = [root]

    for node in nodes:
        nodes.extend(node.child(index) for index in range(node.childCount()))

    return nodes


def test_the_accessible_tree_names_each_setting_slider_and_gives_its_value_with_the_unit(
    application: QApplication,
) -> None:
    """`PL-9QY5`: each dial reaches assistive technology as its setting, not as a step count.

    The walk reads the tree that Qt hands to the platform's accessibility
    interface, from the window down, as `PL-QR6Q` did when it found each
    slider unnamed and valued in steps, such as 180 for 1.80% sevoflurane.
    """

    view = _shown_view(application, SimulationController())
    dials = _dials(view.runs[0]).sliders
    reached = {
        id(node.object()): node
        for node in _accessible_tree(QAccessible.queryAccessibleInterface(view.window()))
        if node.role() is QAccessible.Role.Slider
    }

    for dial in dials:
        node = reached.get(id(dial.slider))
        unit = CONTROL_INPUT_DISPLAY_UNITS[dial.slider.control].label

        assert node is not None, dial.name_label.text()
        assert node.text(QAccessible.Text.Name) == f"{dial.name_label.text()}, {unit}"
        assert node.text(QAccessible.Text.Value) == dial.value_label.text()
        assert node.valueInterface().currentValue() == dial.value()


def test_each_compared_run_s_dials_name_the_run_to_a_screen_reader(
    application: QApplication,
) -> None:
    """Two runs have a row of the same four dials each, so each dial's name names its run.

    Without the run's name, a screen reader moving to the second row hears
    the same names again and cannot tell which run a change goes to.
    """

    view = _case_view(application, _branched_case())
    _take_fork(view, 60.0)
    view.present(False)
    _settle(application)
    trunk, branch = view.runs

    assert _setting_row(branch).name_text.text() == "Run 2"

    for run in (trunk, branch):
        run_name = _setting_row(run).name_text.text()

        assert run_name, "a compared run is named above its dials"

        for dial in _dials(run).sliders:
            unit = CONTROL_INPUT_DISPLAY_UNITS[dial.slider.control].label

            assert (
                dial.slider.accessibleName() == f"{dial.name_label.text()} for {run_name}, {unit}"
            )


def test_every_slider_endpoint_reaches_the_core_and_is_accepted(application: QApplication) -> None:
    """The interface must not offer a position the model refuses."""

    controller = SimulationController()
    view = _shown_view(application, controller)
    run = view.runs[0]

    for control in (
        _dials(run)._fresh_gas_flow_slider,
        _dials(run)._alveolar_ventilation_slider,
        _dials(run)._cardiac_output_slider,
        _dials(run)._delivered_concentration_slider,
    ):
        for endpoint in (control.slider.minimum(), control.slider.maximum()):
            control.slider.setValue(endpoint)

            assert run._rejected_setting_notice is None, (
                f"the core refused {endpoint}, an endpoint of a slider the interface offers: "
                f"{run._rejected_setting_notice}"
            )


def test_fresh_gas_flow_slider_forwards_value_to_controller(application: QApplication) -> None:
    controller = SimulationController()
    run = _shown_view(application, controller).runs[0]

    _set_fresh_gas_flow(run, 7.0)

    assert controller.snapshot().fresh_gas_flow_l_min == 7.0
    assert _dials(run)._fresh_gas_flow_slider.value_label.text() == "7.0 L/min"


def test_the_delivered_dial_reaches_the_core_as_the_percent_dialled(
    application: QApplication,
) -> None:
    """The dial is in percent and so is what the core holds (`PL-NJPB`).

    The model treats that value as a fraction of one atmosphere, and the
    second assertion checks that magnitude.
    """

    controller = SimulationController()
    run = _shown_view(application, controller).runs[0]

    _set_delivered_percent(run, 6.5)

    assert controller.snapshot().delivered_concentration_percent == 6.5
    assert controller.snapshot().delivered_partial_pressure_fraction == pytest.approx(0.065)
    assert _dials(run)._delivered_concentration_slider.value_label.text() == "6.50%"


def test_alveolar_ventilation_slider_forwards_value_to_controller(
    application: QApplication,
) -> None:
    controller = SimulationController()
    run = _shown_view(application, controller).runs[0]

    _drag(_dials(run)._alveolar_ventilation_slider, 8.0, FLOW_DISPLAY_DECIMALS)

    assert controller.snapshot().alveolar_ventilation_l_min == 8.0
    assert _dials(run)._alveolar_ventilation_slider.value_label.text() == "8.0 L/min"


def test_cardiac_output_slider_forwards_value_to_controller(application: QApplication) -> None:
    controller = SimulationController()
    run = _shown_view(application, controller).runs[0]

    _drag(_dials(run)._cardiac_output_slider, 6.5, FLOW_DISPLAY_DECIMALS)

    assert controller.snapshot().cardiac_output_l_min == 6.5
    assert _dials(run)._cardiac_output_slider.value_label.text() == "6.5 L/min"


def test_the_sliders_declare_an_adjustment_boundary_when_an_input_begins(
    application: QApplication,
) -> None:
    """Without the boundary, two inputs on one dial would be recorded as one adjustment.

    Each slider's announced input is wired to the boundary, so a second act
    on the same control after an input begins is a second adjustment. The test observes this
    through the controller rather than by inspecting the connection, because
    PySide6 does not expose the connection.
    """

    for slider_name in (
        "_fresh_gas_flow_slider",
        "_delivered_concentration_slider",
        "_alveolar_ventilation_slider",
        "_cardiac_output_slider",
    ):
        controller = SimulationController()
        run = _shown_view(application, controller).runs[0]
        controller.start()
        controller.set_fresh_gas_flow(FreshGasFlow(3.0))
        controller.advance()

        control: ParameterSlider = getattr(_dials(run), slider_name)
        control.slider.input_started.emit()
        controller.set_fresh_gas_flow(FreshGasFlow(2.0))

        assert {change.adjustment for change in controller.snapshot().control_timeline} == {1, 2}, (
            f"{slider_name}'s press did not declare an adjustment boundary"
        )


def test_a_declared_boundary_reaches_the_controller(application: QApplication) -> None:
    controller = SimulationController()
    run = _shown_view(application, controller).runs[0]

    controller.start()
    controller.set_fresh_gas_flow(FreshGasFlow(3.0))
    controller.advance()
    run.start_adjustment()
    controller.set_fresh_gas_flow(FreshGasFlow(2.0))

    assert {change.adjustment for change in controller.snapshot().control_timeline} == {1, 2}


def test_a_drag_of_one_slider_is_marked_and_listed_once(application: QApplication) -> None:
    """One drag is one mark and one entry, at its release, however long the thumb was held.

    The run goes on stepping while the thumb is moved through three values.
    None of them is applied until the release (`PL-5B1N`), so the record
    holds one change, from the setting before the drag to the released value.
    """

    controller = SimulationController()
    view = _shown_view(application, controller)
    run = view.runs[0]
    controller.start()
    _advance(controller, 10)
    slider = _dials(run)._delivered_concentration_slider.slider

    slider.setSliderDown(True)

    for percent in (3.0, 3.5, 4.0):
        slider.setSliderPosition(slider_position(percent, CONCENTRATION_DISPLAY_DECIMALS))
        controller.advance()

    slider.setSliderDown(False)
    view.present(False)
    released_at_s = 10 + 3 * SIMULATION_STEP_S

    assert len(run._control_timeline_text.text().splitlines()) == 1
    assert controller.record().control_timeline[0].new_value == 4.0
    assert _concentration(view).chart.control_mark_times(0) == (pytest.approx(released_at_s),)
    assert _wash_in(view).chart.control_mark_times(0) == (pytest.approx(released_at_s),)


class _Input(Enum):
    """One discrete input on a slider, each of which is an adjustment of its own."""

    KEY = "arrow key"
    WHEEL = "wheel notch"
    TRACK = "click on the track"


def _scroll_up(slider: QSlider, phase: Qt.ScrollPhase) -> None:
    """Send the slider one wheel event of one notch, 120 units, upward, in the given phase."""

    centre = QPointF(slider.width() / 2, slider.height() / 2)
    notch = QWheelEvent(
        centre,
        slider.mapToGlobal(centre),
        QPoint(),
        QPoint(0, 120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        phase,
        False,
    )
    QApplication.sendEvent(slider, notch)


def _step_up(slider: QSlider, step: _Input) -> None:
    """Step a Fusion-styled slider up by one count with one input of the given kind."""

    if step is _Input.KEY:
        QTest.keyClick(slider, Qt.Key.Key_Right)
    elif step is _Input.WHEEL:
        _scroll_up(slider, Qt.ScrollPhase.NoScrollPhase)
    else:
        track_end = QPoint(slider.width() - 1, slider.height() // 2)
        QTest.mouseClick(
            slider, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, track_end
        )


@pytest.mark.parametrize("step", list(_Input), ids=[step.value for step in _Input])
def test_one_input_on_a_dial_of_a_running_run_draws_every_part_of_the_screen_at_one_step(
    application: QApplication, step: _Input
) -> None:
    """A key press, a wheel notch or a click on the track draws its frame at once (`PL-2WVC`).

    The last frame is drawn at the start, and the run then takes 30 steps
    with no frame drawn, as it does between two render ticks. One input on
    the flow dial then follows. Before the fix, the input rewrote the run's
    readouts and the compartment schematic at once and left both charts to
    the render tick. So for up to 0.2 s the readouts and the schematic stood
    at 30 s while both charts still ended at 0 s.

    The expected instant is written out by hand: 30 steps of one second each.
    """

    controller = SimulationController()
    view = _shown_view(application, controller)
    run = view.runs[0]
    controller.start()
    slider = _dials(run)._fresh_gas_flow_slider.slider
    _style_slider(slider, _Platform.FUSION)
    slider.setFocus()
    _advance(controller, 30)

    _step_up(slider, step)

    schematic = next(
        v for v in view.layout_container.views() if isinstance(v, CompartmentSchematicView)
    )
    concentration_frame = _concentration(view).chart.frame
    wash_in_frame = _wash_in(view).chart.frame
    assert concentration_frame is not None
    assert wash_in_frame is not None
    assert controller.snapshot().fresh_gas_flow_l_min == pytest.approx(4.1)
    assert {
        "readout clock": run._readout_row.panels[0].value_label.text(),
        "schematic": schematic.schematics[0].name_text.text(),
        "concentration chart": concentration_frame.runs[0].elapsed_s,
        "wash-in chart": wash_in_frame.runs[0].elapsed_s,
    } == {
        "readout clock": "30s",
        "schematic": "At 30s of simulated time",
        "concentration chart": 30.0,
        "wash-in chart": 30.0,
    }


def test_a_burst_of_wheel_events_draws_one_frame_at_once_and_the_rest_when_the_wait_ends(
    application: QApplication,
) -> None:
    """Five wheel events in a burst draw one frame at once and one when the wait ends, not five.

    On Windows and on Linux under X11, Qt reports every event of a spinning
    wheel or a trackpad swipe with no scroll phase, so the phase cannot tell
    a burst from one notch (`PL-2WVC`). The first event draws its frame at
    once. The other four come during the wait after that frame, so they
    leave their frame to the wait's end, which draws the latest state, so
    the last value is never left undrawn. The wait keeps a cheap frame to
    Nielsen Norman Group's 0.1 s limit for direct manipulation
    (`input_frame_wait_ms`, `PL-NKFD`). Once a wait ends with nothing owed,
    a lone notch draws its frame at once again. Before `PL-2WVC`, each of
    the five events drew a frame of its own. Before `PL-NKFD`, the four
    waited for the render tick, up to 0.2 s.

    The test stands for the end of the wait by calling the method that the
    timer calls, as other tests stand for the render tick by calling
    `render_tick`.

    Each notch steps the flow by one count, 0.1 L/min, from 4.0 L/min. The
    run takes one step of one second before each notch, so the notches are
    at 1 s to 5 s, and each is an adjustment of its own with its own mark on
    the charts. The marks show which notches a drawn frame includes.
    """

    controller = SimulationController()
    view = _shown_view(application, controller)
    run = view.runs[0]
    controller.start()
    slider = _dials(run)._fresh_gas_flow_slider.slider
    _style_slider(slider, _Platform.FUSION)
    presented = view.presented_frames
    plots = (_concentration(view).chart, _wash_in(view).chart)

    for _ in range(5):
        _advance(controller, 1)
        _scroll_up(slider, Qt.ScrollPhase.NoScrollPhase)

    assert controller.settings().fresh_gas_flow_l_min == pytest.approx(4.5)
    assert view.presented_frames == presented + 1
    assert view._render_pending is True
    assert view._input_frame_timer.isActive()
    assert [plot.control_mark_times(0) for plot in plots] == [(1.0,), (1.0,)]

    view.input_frame_due()

    assert view.presented_frames == presented + 2
    assert view._render_pending is False
    assert view._input_frame_timer.isActive()
    assert [plot.control_mark_times(0) for plot in plots] == [(1.0, 2.0, 3.0, 4.0, 5.0)] * 2

    view.input_frame_due()

    assert view.presented_frames == presented + 2
    assert not view._input_frame_timer.isActive()

    _scroll_up(slider, Qt.ScrollPhase.NoScrollPhase)

    assert controller.settings().fresh_gas_flow_l_min == pytest.approx(4.6)
    assert view.presented_frames == presented + 3
    assert view._render_pending is False


def test_a_render_tick_that_draws_a_burst_s_owed_frame_ends_the_burst(
    application: QApplication,
) -> None:
    """When the render tick draws the frame that a burst owed, the end of the wait draws nothing.

    The render tick and the end of the wait after an input's frame both draw
    a frame that an input left owed (`PL-NKFD`). Whichever comes first draws
    it. A tick during the wait is drawn as an input frame and starts the
    wait again, so the end of the wait then has nothing to draw, and the
    next input draws its frame at once.
    """

    controller = SimulationController()
    view = _shown_view(application, controller)
    run = view.runs[0]
    slider = _dials(run)._fresh_gas_flow_slider.slider
    _style_slider(slider, _Platform.FUSION)
    presented = view.presented_frames

    _scroll_up(slider, Qt.ScrollPhase.NoScrollPhase)
    _scroll_up(slider, Qt.ScrollPhase.NoScrollPhase)
    view.render_tick()

    assert view.presented_frames == presented + 2
    assert view._render_pending is False

    view.input_frame_due()

    assert view.presented_frames == presented + 2
    assert not view._input_frame_timer.isActive()

    _scroll_up(slider, Qt.ScrollPhase.NoScrollPhase)

    assert controller.settings().fresh_gas_flow_l_min == pytest.approx(4.3)
    assert view.presented_frames == presented + 3


def test_a_click_that_moves_the_handle_to_the_pointer_draws_one_frame(
    application: QApplication,
) -> None:
    """A left click on the track under macOS draws one frame, not a second at its release.

    On macOS a left click on the track moves the handle to the pointer and
    marks the handle held, but starts no preview (`PL-57LD`). The press
    applies 10.0 L/min, the slider's maximum, and draws its frame at once
    (`PL-2WVC`). Before the fix, the release then ended a preview that had
    never started, and that drew a second frame.
    """

    controller = SimulationController()
    view = _shown_view(application, controller)
    run = view.runs[0]
    controller.start()
    slider = _dials(run)._fresh_gas_flow_slider.slider
    _style_slider(slider, _Platform.MACOS)
    track_end = QPoint(slider.width() - 1, slider.height() // 2)
    presented = view.presented_frames

    QTest.mouseClick(slider, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, track_end)

    assert controller.settings().fresh_gas_flow_l_min == 10.0
    assert view.presented_frames == presented + 1


@pytest.mark.parametrize("step", list(_Input), ids=[step.value for step in _Input])
def test_each_step_of_a_dial_at_a_new_instant_is_marked_and_listed(
    application: QApplication, step: _Input
) -> None:
    """Three steps of one dial, at 10 s, 40 s and 100 s, give three marks and three lines.

    `docs/INTERFACE.md` § "The control-input timeline" makes each key press,
    wheel notch and click on the track an adjustment of its own. Before
    `PL-0T2H` the three steps were joined into one adjustment, so both charts
    marked only 10 s, and a later step changed the curves with no mark. Under
    Fusion each input steps the flow by one count, 0.1 L/min.
    """

    controller = SimulationController()
    view = _shown_view(application, controller)
    run = view.runs[0]
    controller.start()
    slider = _dials(run)._fresh_gas_flow_slider.slider
    _style_slider(slider, _Platform.FUSION)
    slider.setFocus()

    for elapsed_s in (10, 40, 100):
        _advance(controller, elapsed_s - controller.snapshot().elapsed_s)
        _step_up(slider, step)

    view.present(False)

    timeline = controller.record().control_timeline
    assert [change.elapsed_s for change in timeline] == [10, 40, 100]
    assert [change.new_value for change in timeline] == pytest.approx([4.1, 4.2, 4.3])
    assert len(run._control_timeline_text.text().splitlines()) == 3
    assert _concentration(view).chart.control_mark_times(0) == (10.0, 40.0, 100.0)
    assert _wash_in(view).chart.control_mark_times(0) == (10.0, 40.0, 100.0)


def test_a_held_arrow_key_is_one_adjustment_and_the_next_press_another(
    application: QApplication,
) -> None:
    """A key held from 10 s to 100 s is marked once, and a fresh press at 130 s again.

    Qt sends a held key as one press followed by repeats, each marked as a
    repeat. Were each repeat at a new instant an adjustment, one held key on a
    playing run could fill the chart's marks and push the earlier ones off
    (`PL-PXTT`). The list shows the hold as one line over its interval.
    """

    controller = SimulationController()
    view = _shown_view(application, controller)
    run = view.runs[0]
    controller.start()
    slider = _dials(run)._fresh_gas_flow_slider.slider
    slider.setFocus()

    for elapsed_s, repeat in ((10, False), (40, True), (100, True)):
        _advance(controller, elapsed_s - controller.snapshot().elapsed_s)
        QApplication.sendEvent(
            slider,
            QKeyEvent(
                QEvent.Type.KeyPress, Qt.Key.Key_Right, Qt.KeyboardModifier.NoModifier, "", repeat
            ),
        )

    _advance(controller, 30)
    QTest.keyClick(slider, Qt.Key.Key_Right)
    view.present(False)

    timeline = controller.record().control_timeline
    assert [change.elapsed_s for change in timeline] == [10, 40, 100, 130]
    assert [change.adjustment for change in timeline] == [1, 1, 1, 2]
    # The list puts the newest adjustment first, and joins each value to its
    # unit with a no-break space.
    lines = run._control_timeline_text.text().replace("\N{NO-BREAK SPACE}", " ").splitlines()
    assert lines == [
        "2m10s · Fresh gas flow 4.3 L/min -> 4.4 L/min",
        "10s–1m40s · Fresh gas flow 4.0 L/min -> 4.3 L/min (3 settings)",
    ]
    assert _concentration(view).chart.control_mark_times(0) == (10.0, 130.0)
    assert _wash_in(view).chart.control_mark_times(0) == (10.0, 130.0)


def test_a_trackpad_swipe_is_one_adjustment_and_the_next_swipe_another(
    application: QApplication,
) -> None:
    """A swipe that begins at 10 s and coasts to 100 s is marked once, and the next swipe again.

    A trackpad sends one event that begins the swipe, then updates, then
    momentum after the fingers lift. Were each event at a new instant an
    adjustment, one swipe on a playing run could fill the chart's marks, as a
    held key could (`PL-PXTT`). Each event here moves the flow one count.
    """

    controller = SimulationController()
    view = _shown_view(application, controller)
    run = view.runs[0]
    controller.start()
    slider = _dials(run)._fresh_gas_flow_slider.slider
    _style_slider(slider, _Platform.FUSION)

    for elapsed_s, phase in (
        (10, Qt.ScrollPhase.ScrollBegin),
        (40, Qt.ScrollPhase.ScrollUpdate),
        (100, Qt.ScrollPhase.ScrollMomentum),
        (130, Qt.ScrollPhase.ScrollBegin),
    ):
        _advance(controller, elapsed_s - controller.snapshot().elapsed_s)
        _scroll_up(slider, phase)

    view.present(False)

    timeline = controller.record().control_timeline
    assert [change.elapsed_s for change in timeline] == [10, 40, 100, 130]
    assert [change.adjustment for change in timeline] == [1, 1, 1, 2]
    assert _concentration(view).chart.control_mark_times(0) == (10.0, 130.0)
    assert _wash_in(view).chart.control_mark_times(0) == (10.0, 130.0)


# --------------------------------------- a press on a slider, on each platform


class _MacSliderHints(QProxyStyle):
    """Qt's Fusion style, with the two slider hints that Qt's macOS style returns.

    Qt's source at tag v6.11.2 was read on 2026-11-22. In
    `src/plugins/styles/mac/qmacstyle_mac.mm`, `SH_Slider_AbsoluteSetButtons`
    is `Qt::LeftButton|Qt::MiddleButton` and `SH_Slider_PageSetButtons` is 0.
    In `src/widgets/styles/qcommonstyle.cpp`, which Fusion inherits, they are
    `Qt::MiddleButton` and `Qt::LeftButton`. So on macOS a left click on the
    track moves the handle to the pointer, and under Fusion it steps one page.
    """

    def styleHint(  # Qt spells this in camelCase.
        self,
        hint: QStyle.StyleHint,
        option: QStyleOption | None = None,
        widget: QWidget | None = None,
        returnData: QStyleHintReturn | None = None,
    ) -> int:
        if hint == QStyle.StyleHint.SH_Slider_AbsoluteSetButtons:
            return Qt.MouseButton.LeftButton.value | Qt.MouseButton.MiddleButton.value

        if hint == QStyle.StyleHint.SH_Slider_PageSetButtons:
            return 0

        return super().styleHint(hint, option, widget, returnData)


class _Platform(Enum):
    """The slider hints a test gives a slider."""

    FUSION = "Fusion"
    MACOS = "macOS hints"


#: Every style a test gives a slider. A widget does not own its style, so each
#: is kept here for as long as the module runs.
_STYLES_IN_USE: list[QStyle] = []


def _style_slider(slider: QSlider, platform: _Platform) -> None:
    """Give one slider Fusion, or Fusion with the macOS slider hints."""

    fusion = QStyleFactory.create("Fusion")
    style = fusion if platform is _Platform.FUSION else _MacSliderHints(fusion)
    _STYLES_IN_USE.append(style)
    slider.setStyle(style)


def _handle_rect(slider: QSlider) -> tuple[int, int, int]:
    """The handle's left edge, center and right edge, in the slider's pixels."""

    options = QStyleOptionSlider()
    slider.initStyleOption(options)
    handle = slider.style().subControlRect(
        QStyle.ComplexControl.CC_Slider, options, QStyle.SubControl.SC_SliderHandle, slider
    )

    return handle.left(), handle.center().x(), handle.right()


def _flow_slider_at_four(
    application: QApplication, platform: _Platform, workspaces: WorkspaceSet = _EVERY_VIEW
) -> tuple[SimulationController, SimulationView, RunView, ParameterSlider, list[object]]:
    """A run paused at 300 s at 4.0 L/min, its flow slider styled, and a list of its signals."""

    controller = SimulationController()
    controller.start()
    _advance(controller, 300)
    controller.pause()
    view = _shown_view(application, controller, workspaces=workspaces)
    run = view.runs[0]
    control = _dials(run)._fresh_gas_flow_slider
    _style_slider(control.slider, platform)
    assert controller.settings().fresh_gas_flow_l_min == 4.0
    signals: list[object] = []
    control.value_changed.connect(lambda value, _input: signals.append(("applied", value)))
    control.preview_moved.connect(lambda value: signals.append(("preview", value)))
    control.preview_ended.connect(lambda: signals.append("preview ended"))

    return controller, view, run, control, signals


@pytest.mark.parametrize(
    ("platform", "button", "applied"),
    [
        (_Platform.FUSION, Qt.MouseButton.LeftButton, 4.1),
        (_Platform.MACOS, Qt.MouseButton.LeftButton, 10.0),
        (_Platform.FUSION, Qt.MouseButton.MiddleButton, 10.0),
    ],
    ids=["Fusion left button", "macOS left button", "Fusion middle button"],
)
def test_a_click_on_a_slider_s_track_applies_at_once_and_draws_no_preview(
    application: QApplication, platform: _Platform, button: Qt.MouseButton, applied: float
) -> None:
    """A click on the track is one input on each platform, so it applies and previews nothing.

    The click is at the track's right end, well clear of the handle. Under
    Fusion a left click steps one page, which is one count of 0.1 L/min. On
    macOS a left click, and under Fusion a middle click, moves the handle to
    the pointer, which is the slider's maximum of 10.0 L/min
    (`MAXIMUM_FRESH_GAS_FLOW_L_MIN` in `core/supported_ranges.py`). Before
    the fix, the jump applied 10.0 L/min, and the chart then labeled it
    "Preview: Fresh gas flow 10.0 L/min, not applied" for as long as the
    button was down (`PL-57LD`).
    """

    controller, view, _, control, signals = _flow_slider_at_four(application, platform)
    slider = control.slider
    _, _, handle_right = _handle_rect(slider)
    track_end = QPoint(slider.width() - 1, slider.height() // 2)
    assert track_end.x() > handle_right + 50, "the click must land well clear of the handle"
    plots = (_concentration(view).chart, _wash_in(view).chart)

    QTest.mousePress(slider, button, Qt.KeyboardModifier.NoModifier, track_end)
    view.render_tick()
    held = (
        controller.settings().fresh_gas_flow_l_min,
        len(controller.record().control_timeline),
        [plot.preview_label(0) for plot in plots],
        [plot.preview_region(0) for plot in plots],
    )
    # The button is released before any assertion, so that a failure here
    # leaves no button held for the tests that follow.
    QTest.mouseRelease(slider, button, Qt.KeyboardModifier.NoModifier, track_end)
    view.render_tick()

    assert held == (applied, 1, [None, None], [None, None])
    assert controller.settings().fresh_gas_flow_l_min == applied
    assert len(controller.record().control_timeline) == 1
    assert [plot.preview_label(0) for plot in plots] == [None, None]
    assert ("applied", applied) in signals
    assert not [
        signal for signal in signals if isinstance(signal, tuple) and signal[0] == "preview"
    ]


@pytest.mark.parametrize("platform", list(_Platform), ids=[p.value for p in _Platform])
def test_a_press_on_the_handle_off_its_centre_released_unmoved_applies_nothing(
    application: QApplication, platform: _Platform
) -> None:
    """A press on the handle grabs it, previews the setting in force, and applies nothing.

    The press is 3 px right of the handle's center. One count of the flow
    slider is about 2 px wide here, so with the macOS hints Qt's own press
    moved the handle a count to 4.1 L/min and applied it before any drag
    (`PL-57LD`). Under either style the press now previews 4.0 L/min, the
    setting in force, and the release leaves it in force.
    """

    controller, view, _, control, signals = _flow_slider_at_four(application, platform)
    slider = control.slider
    _, handle_centre, handle_right = _handle_rect(slider)
    off_centre = QPoint(handle_centre + 3, slider.height() // 2)
    assert off_centre.x() < handle_right, "the press must land on the handle"
    chart = _concentration(view).chart

    QTest.mousePress(slider, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, off_centre)
    view.render_tick()
    held_label = chart.preview_label(0)
    QTest.mouseRelease(
        slider, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, off_centre
    )
    view.render_tick()

    assert held_label == "Preview: Fresh gas flow 4.0 L/min, not applied"
    assert controller.settings().fresh_gas_flow_l_min == 4.0
    assert controller.record().control_timeline == ()
    assert chart.preview_label(0) is None
    assert signals == [("preview", 4.0), "preview ended"]


def _drag_from_off_centre(
    application: QApplication, platform: _Platform, moved_px: int
) -> tuple[float, float]:
    """Press the flow handle 5 px right of its center, move it, release it.

    Returns the flow that the chart previews just before the release, and
    the flow in force after it, in L/min.
    """

    controller, view, _, control, signals = _flow_slider_at_four(application, platform)
    slider = control.slider
    _, handle_centre, handle_right = _handle_rect(slider)
    pressed = QPoint(handle_centre + 5, slider.height() // 2)
    assert pressed.x() < handle_right, "the press must land on the handle"
    moved = QPoint(pressed.x() + moved_px, pressed.y())

    QTest.mousePress(slider, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pressed)
    QTest.mouseMove(slider, moved)
    previews = [
        signal[1] for signal in signals if isinstance(signal, tuple) and signal[0] == "preview"
    ]
    QTest.mouseRelease(slider, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, moved)

    return previews[-1], controller.settings().fresh_gas_flow_l_min


@pytest.mark.parametrize("moved_px", [1, 12], ids=["1 px", "12 px"])
def test_a_drag_from_off_the_handle_s_centre_moves_the_setting_only_as_far_as_the_pointer_moves(
    application: QApplication, moved_px: int
) -> None:
    """With the macOS hints, a drag from off the handle's center moves the setting as Fusion's does.

    Fusion grabs the handle with Qt's own code, which measures the drag from
    where the pointer pressed it, so Fusion's result for the same gesture is
    the expected value. Before the fix, the macOS hints measured the drag
    from the handle's center: a press 5 px right of it and a movement of
    1 px previewed and applied 4.2 L/min, two counts, where Fusion stays
    within one count of 4.0 L/min (`PL-57LD`).
    """

    expected = _drag_from_off_centre(application, _Platform.FUSION, moved_px)

    assert _drag_from_off_centre(application, _Platform.MACOS, moved_px) == expected


def test_a_drag_that_follows_a_jump_to_the_pointer_previews_and_applies_at_release(
    application: QApplication,
) -> None:
    """With the macOS hints, a click on the track applies the jump, and a drag after it previews.

    The jump to 10.0 L/min is one input and is applied at the press. The
    button stays down and the pointer moves left, which is a drag: it
    previews the value under the handle, and applies that value only at
    the release, as a drag that started on the handle does (`PL-57LD`).
    """

    controller, view, _, control, _ = _flow_slider_at_four(application, _Platform.MACOS)
    slider = control.slider
    track_end = QPoint(slider.width() - 1, slider.height() // 2)
    middle = QPoint(slider.width() // 2, slider.height() // 2)
    chart = _concentration(view).chart

    QTest.mousePress(slider, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, track_end)
    QTest.mouseMove(slider, middle)
    view.render_tick()
    held_label = chart.preview_label(0)
    held_flow = controller.settings().fresh_gas_flow_l_min
    QTest.mouseRelease(slider, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, middle)
    view.render_tick()
    released = controller.settings().fresh_gas_flow_l_min

    assert held_flow == 10.0
    assert 4.0 < released < 10.0
    assert held_label == f"Preview: Fresh gas flow {format_flow(released)}, not applied"
    assert controller.record().control_timeline[-1].new_value == released
    assert chart.preview_label(0) is None


def _start_over(application: QApplication, run: RunView, how: str) -> None:
    """Start the run over by a Reset or by a change to desflurane, answering any question."""

    if how == "Reset":
        run._reset_button.click()
        dialog = run._reset_dialog
    else:
        _select_agent(run, "desflurane")
        dialog = run._new_case_dialog

    if dialog is not None:
        dialog.discard_button.click()

    _settle(application)


@pytest.mark.parametrize("how", ["Reset", "agent change"])
@pytest.mark.parametrize("platform", list(_Platform), ids=[p.value for p in _Platform])
def test_a_thumb_held_when_the_run_starts_over_is_let_go_and_its_release_applies_nothing(
    application: QApplication, platform: _Platform, how: str
) -> None:
    """A drag begun before a Reset or an agent change does not set the new run.

    The pointer presses the flow handle and drags it right, which previews a
    flow above 4.0 L/min. The run then starts over while the button is still
    down. The start-over lets go of the handle, as a platform cancels a
    gesture whose target is taken away. The pointer then moves further and
    the button is released. Before the fix, that release applied the dragged
    flow to the new run as an ordinary change (`PL-HPD0`). Now the handle
    follows no move after the start-over, and the release applies nothing,
    so the new run's settings and its record of changes are what the
    start-over left. The handle shows the flow in force.
    """

    controller, view, run, control, signals = _flow_slider_at_four(application, platform)
    slider = control.slider
    _, handle_centre, _ = _handle_rect(slider)
    pressed = QPoint(handle_centre, slider.height() // 2)
    dragged = QPoint(handle_centre + 40, pressed.y())
    further = QPoint(handle_centre + 80, pressed.y())

    QTest.mousePress(slider, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pressed)
    QTest.mouseMove(slider, dragged)
    view.render_tick()
    previewed = [
        signal[1] for signal in signals if isinstance(signal, tuple) and signal[0] == "preview"
    ]
    _start_over(application, run, how)
    view.render_tick()
    held_after_start_over = slider.isSliderDown()
    started_over = (controller.settings(), controller.record().control_timeline)
    QTest.mouseMove(slider, further)
    position_after_move = slider.sliderPosition()
    # The button is released before any assertion, so that a failure here
    # leaves no button held for the tests that follow.
    QTest.mouseRelease(slider, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, further)
    _settle(application)
    view.render_tick()

    assert previewed[-1] > 4.0, "the drag previewed a flow other than the one in force"
    assert held_after_start_over is False
    assert position_after_move == slider.value()
    assert started_over[1] == ()
    assert (controller.settings(), controller.record().control_timeline) == started_over
    assert control.value() == started_over[0].fresh_gas_flow_l_min
    assert not [
        signal for signal in signals if isinstance(signal, tuple) and signal[0] == "applied"
    ]
    assert "preview ended" not in signals
    assert _concentration(view).chart.preview_label(0) is None


@pytest.mark.parametrize("how", ["Reset", "agent change"])
def test_a_press_held_on_the_track_when_the_run_starts_over_sets_nothing_on_the_new_run(
    application: QApplication, how: str
) -> None:
    """`PL-0VY7`: Fusion repeats a held track press, and a start-over ends the repeat.

    Before the fix, the flow went on climbing in the new run while the button
    was held. The wait is longer than the 500 ms that Qt leaves before the
    first repeat.
    """

    controller, view, run, control, _ = _flow_slider_at_four(application, _Platform.FUSION)
    slider = control.slider
    window = view.windowHandle()
    track_end = slider.mapTo(view, QPoint(slider.width() - 1, slider.height() // 2))
    left, none = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier

    QTest.mousePress(window, left, none, track_end)
    stepped = controller.settings().fresh_gas_flow_l_min
    _start_over(application, run, how)
    started_over = (controller.settings(), controller.record().control_timeline)
    QTest.qWait(700)
    held_on = (controller.settings(), controller.record().control_timeline)
    QTest.mouseRelease(window, left, none, track_end)
    _settle(application)

    assert stepped == 4.1
    assert started_over[1] == ()
    assert held_on == started_over
    assert (controller.settings(), controller.record().control_timeline) == started_over


def _next_workspace(view: SimulationView) -> None:
    """Press the shortcut that shows the next Workspace, as the window receives it."""

    QTest.keyClick(view.windowHandle(), Qt.Key.Key_PageDown, Qt.KeyboardModifier.ControlModifier)


def _a_copy_of_the_workspace(view: SimulationView) -> None:
    """Duplicate the Workspace, which switches to a copy that draws the same Views."""

    duplicate = next(
        operation
        for operation in view.tab_strip.operations(view.workspaces.active)
        if operation.label == DUPLICATE_LABEL
    )
    view.tab_strip.choose(duplicate)


def _another_view_for_the_dials(view: SimulationView) -> None:
    """Choose another View for the Area that shows the dials."""

    view.layout_container.choose_view(_area_of_the_dials(view), AGENT_ACCOUNTING)


def _another_view_beside_the_dials(view: SimulationView) -> None:
    """Choose another View for an Area other than the dials', which keep their View."""

    beside = next(
        area.id
        for area in view.layout_container.model.areas()
        if area.id != _area_of_the_dials(view) and area.view != AGENT_ACCOUNTING
    )
    view.layout_container.choose_view(beside, AGENT_ACCOUNTING)


def _area_of_the_dials(view: SimulationView) -> AreaId:
    return next(
        area.id for area in view.layout_container.model.areas() if area.view == PARAMETER_CONTROLS
    )


@pytest.mark.parametrize(
    "replace_the_areas",
    [
        _next_workspace,
        _a_copy_of_the_workspace,
        _another_view_for_the_dials,
        _another_view_beside_the_dials,
    ],
    ids=["Workspace switch", "switch to a copy", "View change", "View change in another Area"],
)
def test_a_thumb_held_when_the_areas_are_replaced_is_let_go_and_leaves_no_preview(
    application: QApplication, replace_the_areas: Callable[[SimulationView], None]
) -> None:
    """`PL-DV2W`: a drag cut short by a change of the Areas applies nothing and previews nothing.

    The pointer drags the flow handle, and the Areas change before the button
    is released. Before the fix, the preview of the dragged flow stayed on
    every chart, because the slider that would have ended it was deleted. The
    events go to the window, as a platform sends them, because the slider may
    not outlive the change.
    """

    controller, view, run, control, signals = _flow_slider_at_four(
        application, _Platform.FUSION, shipped_workspaces()
    )
    view.activateWindow()
    slider = control.slider
    window = view.windowHandle()
    _, handle_centre, _ = _handle_rect(slider)
    pressed = slider.mapTo(view, QPoint(handle_centre, slider.height() // 2))
    dragged = pressed + QPoint(40, 0)
    left, none = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier

    QTest.mousePress(window, left, none, pressed)
    QTest.mouseMove(window, dragged)
    view.render_tick()
    while_held = _preview_labels(view)

    replace_the_areas(view)
    _settle(application)
    view.render_tick()
    after_the_change = (run.preview, _preview_labels(view))
    QTest.mouseMove(window, dragged + QPoint(20, 0))
    QTest.mouseRelease(window, left, none, dragged + QPoint(20, 0))
    _settle(application)
    view.render_tick()

    assert while_held != set(), "the drag must preview a flow before the Areas change"
    assert after_the_change == (None, set())
    assert (run.preview, _preview_labels(view)) == (None, set())
    assert signals[-1] == "preview ended"
    assert not controller.has_failed
    assert controller.settings().fresh_gas_flow_l_min == 4.0
    assert controller.record().control_timeline == ()


def test_a_thumb_held_in_a_second_controls_view_on_a_second_run_is_let_go(
    application: QApplication,
) -> None:
    """`PL-DV2W`: every dial of every run in every setting controls View is let go.

    Two runs are compared, and two Areas show the setting controls. The
    alveolar ventilation handle of the second run is held in the second of
    them, and another Area's View changes. The dial's preview ends, nothing is
    applied, and no run stops.
    """

    tree = Split(
        Orientation.ROW,
        (0.3, 0.3, 0.4),
        (
            Area(AreaId(1), PARAMETER_CONTROLS),
            Area(AreaId(2), PARAMETER_CONTROLS),
            Area(AreaId(3), CONCENTRATION_CHART),
        ),
    )
    layout = LayoutModel((Window(tree),), AreaId(4))
    workspaces = WorkspaceSet((Workspace(WorkspaceName("Two"), Origin.mine(), layout),), 0)
    controllers = (SimulationController(), SimulationController())
    view = _shown_view(application, *controllers, workspaces=workspaces)
    second = view._dials_views()[1].rows[1].controls
    assert second is not None
    control = second._alveolar_ventilation_slider
    in_force = controllers[1].settings()

    _hold_thumb(control, 6.0, FLOW_DISPLAY_DECIMALS)
    view.render_tick()
    while_held = view.runs[1].preview
    view.layout_container.choose_view(AreaId(3), AGENT_ACCOUNTING)
    _settle(application)
    view.render_tick()

    assert while_held is not None and "Alveolar ventilation 6.0" in while_held.label
    assert [run.preview for run in view.runs] == [None, None]
    assert not control.slider.isSliderDown()
    assert controllers[1].settings() == in_force
    assert not any(controller.has_failed for controller in controllers)


def _open_a_question(view: SimulationView) -> None:
    """Choose another agent with the arrow key, which asks before it discards the run."""

    selector = view.runs[0]._agent_dropdown
    selector.setFocus(Qt.FocusReason.TabFocusReason)
    QTest.keyClick(selector, Qt.Key.Key_Down)


def _open_a_menu(view: SimulationView) -> None:
    """Open the current tab's menu, as Shift+F10 on the tab does."""

    tab = view.tab_strip.tab_at(view.workspaces.active)
    tab.setFocus(Qt.FocusReason.TabFocusReason)
    QTest.keyClick(tab, Qt.Key.Key_F10, Qt.KeyboardModifier.ShiftModifier)


def _menu_or_question(view: SimulationView) -> QWidget | None:
    return QApplication.activePopupWidget() or view.runs[0]._new_case_dialog


@pytest.mark.parametrize(
    ("open_it", "part"),
    [
        (_open_a_question, "handle"),
        (_open_a_menu, "handle"),
        (_open_a_question, "track"),
        (_open_a_menu, "track"),
    ],
    ids=["question, handle", "menu, handle", "question, track", "menu, track"],
)
def test_a_slider_whose_release_went_to_a_question_or_a_menu_is_let_go(
    application: QApplication, open_it: Callable[[SimulationView], None], part: str
) -> None:
    """`PL-0VY7`: a hold ends with the mouse button, whatever took the release.

    A mouse button holds the flow slider while the keyboard opens a question
    or a menu. Qt then gives the slider no release. Before the fix, a held
    handle kept its preview on the charts, and a held press on Fusion's track
    kept raising the flow after the user had let go. Now the slider is let go
    when the question or the menu opens.
    """

    controller, view, run, control, _ = _flow_slider_at_four(application, _Platform.FUSION)
    # An agent change asks its question only when there is a recorded run to lose.
    controller.start()
    _advance(controller, 60)
    controller.pause()
    view.render_tick()
    view.activateWindow()
    slider = control.slider
    window = view.windowHandle()
    _, handle_centre, _ = _handle_rect(slider)
    x = handle_centre if part == "handle" else slider.width() - 2
    pressed = slider.mapTo(view, QPoint(x, slider.height() // 2))
    left, none = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier

    QTest.mousePress(window, left, none, pressed)

    if part == "handle":
        QTest.mouseMove(window, pressed + QPoint(40, 0))

    view.render_tick()
    while_held = (slider.hold is not None, _preview_labels(view) != set())
    open_it(view)
    opened = _menu_or_question(view) is not None
    QTest.qWait(150)
    after_opening = (controller.settings().fresh_gas_flow_l_min, run.preview)
    # Longer than the 500 ms that Qt leaves before it repeats a step.
    QTest.qWait(600)
    before_release = (controller.settings().fresh_gas_flow_l_min, run.preview)
    # Released far from the menu, so that it chooses none of the entries.
    QTest.mouseRelease(window, left, none, QPoint(view.width() - 4, view.height() - 4))

    if (still_open := _menu_or_question(view)) is not None:
        QTest.keyClick(still_open, Qt.Key.Key_Escape)

    QTest.qWait(700)
    view.render_tick()

    assert while_held == (True, part == "handle")
    assert opened, "the keyboard must open the question or the menu during the hold"
    assert slider.hold is None
    assert run.preview is None
    assert _preview_labels(view) == set()
    assert after_opening == (4.0 if part == "handle" else 4.1, None)
    assert before_release == after_opening
    assert controller.settings().fresh_gas_flow_l_min == after_opening[0]


def test_letting_go_of_one_dial_keeps_the_preview_of_the_value_typed_for_another(
    application: QApplication,
) -> None:
    """`PL-DV2W`: a dial ends only its own preview, and the charts then draw the other dial's.

    With the flow handle held, 8 is typed in the cardiac output box, so the
    charts preview a cardiac output of 8.0 L/min. The handle then moves by one
    step, so they preview the flow. Before the fix, letting go of the flow
    handle left no preview, moved or not, while the box still held 8.
    """

    controller, view, run, control, _ = _flow_slider_at_four(application, _Platform.FUSION)
    output = _dials(run)._cardiac_output_slider
    slider = control.slider
    _, handle_centre, _ = _handle_rect(slider)
    pressed = QPoint(handle_centre, slider.height() // 2)
    left, none = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
    typed = {"Preview: Cardiac output 8.0 L/min, not applied"}

    QTest.mousePress(slider, left, none, pressed)
    QTest.mouseMove(slider, pressed + QPoint(40, 0))
    _enter_flow(output, "8")
    view.render_tick()
    while_held = _preview_labels(view)
    QTest.mouseMove(slider, pressed + QPoint(60, 0))
    view.render_tick()
    moved_again = _preview_labels(view)
    QTest.mouseRelease(slider, left, none, pressed + QPoint(60, 0))
    view.render_tick()
    after_release = (output.entry.text(), _preview_labels(view))
    flow_applied = controller.settings().fresh_gas_flow_l_min
    QTest.keyClick(output.entry, Qt.Key.Key_Return)
    view.render_tick()

    assert while_held == typed
    assert len(moved_again) == 1 and "Fresh gas flow" in moved_again.pop()
    assert after_release == ("8", typed)
    assert flow_applied > 4.0
    assert controller.settings().cardiac_output_l_min == 8.0
    assert _preview_labels(view) == set()


def test_a_typed_value_that_ends_gives_the_charts_back_to_the_handle_still_held(
    application: QApplication,
) -> None:
    """`PL-DV2W`: Return in one dial's box leaves the preview of the handle held on another.

    The flow handle is held, 8 is typed in the cardiac output box, and Return
    applies it. The handle still stands at a flow that nothing has applied, so
    the charts preview that flow again.
    """

    controller, view, run, control, _ = _flow_slider_at_four(application, _Platform.FUSION)
    output = _dials(run)._cardiac_output_slider
    slider = control.slider
    _, handle_centre, _ = _handle_rect(slider)
    pressed = QPoint(handle_centre, slider.height() // 2)
    left, none = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier

    QTest.mousePress(slider, left, none, pressed)
    QTest.mouseMove(slider, pressed + QPoint(40, 0))
    view.render_tick()
    held = _preview_labels(view)
    _enter_flow(output, "8")
    view.render_tick()
    typed = _preview_labels(view)
    QTest.keyClick(output.entry, Qt.Key.Key_Return)
    view.render_tick()
    after_return = _preview_labels(view)
    applied = controller.settings()
    QTest.mouseRelease(slider, left, none, pressed + QPoint(40, 0))
    view.render_tick()

    assert len(held) == 1
    assert typed == {"Preview: Cardiac output 8.0 L/min, not applied"}
    assert (applied.cardiac_output_l_min, applied.fresh_gas_flow_l_min) == (8.0, 4.0)
    assert after_return == held
    assert _preview_labels(view) == set()


def _preview_labels(view: SimulationView) -> set[str]:
    """The preview labels that the charts in the Areas draw for the first run."""

    labels = (
        drawn.chart.preview_label(0)
        for drawn in view.layout_container.views()
        if isinstance(drawn, ConcentrationView | WashInView)
    )

    return {label for label in labels if label is not None}


def _enter_flow(control: ParameterSlider, text: str) -> None:
    """Open the flow box with Return on its slider, then enter `text` in one edit, as pasted."""

    control.slider.setFocus(Qt.FocusReason.TabFocusReason)
    QTest.keyClick(control.slider, Qt.Key.Key_Return)
    control.entry.insert(text)


def test_a_flow_typed_in_its_box_previews_in_both_plots_until_return_applies_it(
    application: QApplication,
) -> None:
    """`PL-LS34`: a keyboard user sees what a flow would do before applying it.

    While the box holds 6.5, both plots label the preview as a drag's preview
    is labeled. The flow in force, the value above the slider and the run's
    record of changes stay as they were. Return applies 6.5 L/min once, and
    the frame after it draws no preview.
    """

    controller, view, _, control, signals = _flow_slider_at_four(application, _Platform.FUSION)
    plots = (_concentration(view).chart, _wash_in(view).chart)

    _enter_flow(control, "6.5")
    view.render_tick()
    held = (
        [plot.preview_label(0) for plot in plots],
        controller.settings().fresh_gas_flow_l_min,
        control.value_label.text(),
        controller.record().control_timeline,
    )
    QTest.keyClick(control.entry, Qt.Key.Key_Return)
    view.render_tick()

    assert held == (["Preview: Fresh gas flow 6.5 L/min, not applied"] * 2, 4.0, "4.0 L/min", ())
    assert controller.settings().fresh_gas_flow_l_min == 6.5
    assert [change.new_value for change in controller.record().control_timeline] == [6.5]
    assert [plot.preview_label(0) for plot in plots] == [None, None]
    assert signals == [("preview", 6.5), ("applied", 6.5), "preview ended"]


# The range is the model's supported fresh gas flow, 0.0 to 10.0 L/min, in
# core/supported_ranges.py. The reference machine declares no narrower
# deliverable range, so the slider offers that whole interval.
_REFUSED_6_5 = (
    'Setting refused — the fresh gas flow box held "6,5", which is not a number. '
    "Use digits, with a point for decimals. "
    "Enter 0.0 L/min to 10.0 L/min, in steps of 0.1 L/min. "
    "The simulation is unchanged and keeps its previous setting."
)


def test_a_flow_left_in_its_box_as_text_that_is_not_a_step_is_reported_in_the_banner(
    application: QApplication,
) -> None:
    """`PL-KCQX`: a flow typed with a decimal comma is not dropped without a word.

    Return on "6,5" applies nothing and shows the note below the box. Leaving
    the box then drops the text, and the run's banner says that the
    fresh gas flow was refused, quotes the text, says why, and says that the
    run is unchanged. The flow in force, the value above the slider and the
    run's record of changes stay as they were, and no plot draws a preview.
    The next applied setting clears the banner, as it clears a refused drag's.
    Before the fix the banner said nothing.
    """

    controller, view, run, control, signals = _flow_slider_at_four(application, _Platform.FUSION)
    plots = (_concentration(view).chart, _wash_in(view).chart)

    _enter_flow(control, "6,5")
    QTest.keyClick(control.entry, Qt.Key.Key_Return)
    view.render_tick()
    noted = (control.entry_note.isVisible(), run._notice_text.notice())
    _leave_the_box(control)
    view.render_tick()

    assert noted == (True, None)
    assert run._notice_text.notice() == _REFUSED_6_5
    assert not control.entry.isVisible()
    assert not control.entry_note.isVisible()
    assert controller.settings().fresh_gas_flow_l_min == 4.0
    assert control.value_label.text() == "4.0 L/min"
    assert controller.record().control_timeline == ()
    assert [plot.preview_label(0) for plot in plots] == [None, None]
    assert signals == []

    _enter_flow(control, "6.5")
    QTest.keyClick(control.entry, Qt.Key.Key_Return)
    view.render_tick()

    assert controller.settings().fresh_gas_flow_l_min == 6.5
    assert run._notice_text.notice() is None


def test_a_flow_refused_by_the_click_that_presses_start_is_still_reported_after_the_click(
    application: QApplication,
) -> None:
    """`PL-KCQX`: the banner opens after the click on Start, so the run starts and the banner stays.

    The press on Start drops "6,5" from the flow box, and the release starts
    the run. Before the fix the banner opened at the press, which moved the
    page under the pointer during the click, and the start then cleared it,
    so the user never saw it. Now nothing moves between the press and the
    release, and the banner opens once the click has ended. It says the run
    keeps its previous setting, which is true of a running run and a paused
    one alike. The flow stays 4.0 L/min.
    """

    controller, view, run, control, _ = _flow_slider_at_four(application, _Platform.FUSION)
    button = run._start_button
    centre = button.mapTo(view, button.rect().center())

    _enter_flow(control, "6,5")
    QTest.mousePress(
        view.windowHandle(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, centre
    )
    at_the_press = (run._notice_text.notice(), button.mapTo(view, button.rect().center()))
    QTest.mouseRelease(
        view.windowHandle(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, centre
    )
    _settle(application)
    view.render_tick()

    assert at_the_press == (None, centre)
    assert controller.is_running
    assert run._notice_text.notice() == _REFUSED_6_5
    assert controller.settings().fresh_gas_flow_l_min == 4.0
    assert not control.entry.isVisible()


@pytest.mark.parametrize("how", ["Reset", "agent change"])
def test_a_flow_typed_when_the_run_starts_over_is_dropped_and_applies_nothing(
    application: QApplication, how: str
) -> None:
    """A value typed before a Reset or an agent change does not set the new run.

    The start-over ends the box's preview as it ends a drag's (`PL-HPD0`) and
    closes the box. The new run's settings and its record of changes are what
    the start-over left, and the box opens again on the new run's flow.
    """

    controller, view, run, control, signals = _flow_slider_at_four(application, _Platform.FUSION)

    _enter_flow(control, "6.5")
    view.render_tick()
    _start_over(application, run, how)
    view.render_tick()
    started_over = (controller.settings(), controller.record().control_timeline)
    open_after_start_over = control.entry.isVisible()
    _settle(application)
    view.render_tick()
    control.slider.setFocus(Qt.FocusReason.TabFocusReason)
    QTest.keyClick(control.slider, Qt.Key.Key_Return)

    assert started_over[1] == ()
    assert open_after_start_over is False
    assert control.entry.text() == f"{started_over[0].fresh_gas_flow_l_min:.1f}"
    assert (controller.settings(), controller.record().control_timeline) == started_over
    assert signals == [("preview", 6.5)]
    assert _concentration(view).chart.preview_label(0) is None


def test_a_click_on_reset_leaves_the_box_so_the_typed_flow_applies_before_the_run_starts_over(
    application: QApplication,
) -> None:
    """A press on Reset is a click outside the box, so it applies the typed step first.

    Blender's number field applies a typed value on a click outside it, and
    the Reset button is outside the box. So the old run records 6.5 L/min at
    the press, before the Reset question, and the new run keeps it, because a
    Reset keeps the settings (`SimulationController.reset`). That is what
    Return and then Reset would give. The click goes through the window, as
    the window system sends it, so the box's watch for a press outside it
    sees the press.
    """

    controller, view, run, control, signals = _flow_slider_at_four(application, _Platform.FUSION)
    button = run._reset_button

    _enter_flow(control, "6.5")
    view.render_tick()
    QTest.mouseClick(
        view.windowHandle(),
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
        button.mapTo(view, button.rect().center()),
    )
    at_the_click = (list(signals), control.entry.isVisible())

    if run._reset_dialog is not None:
        run._reset_dialog.discard_button.click()

    _settle(application)
    view.render_tick()

    assert at_the_click == ([("preview", 6.5), ("applied", 6.5), "preview ended"], False)
    assert controller.settings().fresh_gas_flow_l_min == 6.5
    assert control.entry.isVisible() is False


# ---------------------------------------------------------- the playback


def test_the_default_playback_rate_is_real_time(application: QApplication) -> None:
    run = _shown_view(application, SimulationController()).runs[0]

    assert run._playback_rate == DEFAULT_PLAYBACK_RATE
    assert run._playback_rate.multiplier == 1


def test_every_supported_playback_rate_is_offered_by_the_control(application: QApplication) -> None:
    combo = _shown_view(application, SimulationController()).runs[0]._playback_rate_dropdown

    assert [combo.itemData(index) for index in range(combo.count())] == [
        rate.multiplier for rate in SUPPORTED_PLAYBACK_RATES
    ]
    assert [combo.itemText(index) for index in range(combo.count())] == [
        format_playback_rate(rate.multiplier) for rate in SUPPORTED_PLAYBACK_RATES
    ]


def test_the_control_and_the_clock_state_the_rate_identically(application: QApplication) -> None:
    run = _shown_view(application, SimulationController()).runs[0]
    combo = run._playback_rate_dropdown
    offered = {combo.itemData(index): combo.itemText(index) for index in range(combo.count())}

    _select_playback_rate(run, 60)

    assert run._playback_rate_text.text() == offered[60]


def test_selecting_a_rate_changes_the_loop_and_the_readout_together(
    application: QApplication,
) -> None:
    run = _shown_view(application, SimulationController()).runs[0]

    _select_playback_rate(run, 60)

    assert run._playback_rate.multiplier == 60
    assert run._playback_rate_text.text() == format_playback_rate(60)

    _select_playback_rate(run, 1)

    assert run._playback_rate.multiplier == 1
    assert run._playback_rate_text.text() == format_playback_rate(1)


def test_the_mounted_interface_states_the_playback_rate(application: QApplication) -> None:
    view = _shown_view(application, SimulationController())

    assert format_playback_rate(1) in _visible_strings(view)


def test_the_playback_control_is_never_disabled(application: QApplication) -> None:
    """A view control stays enabled while the run's own controls are locked."""

    controller = SimulationController()
    view = _shown_view(application, controller)
    controller.start()
    view.present(False)

    assert view.runs[0]._agent_dropdown.isEnabled() is False
    assert view.runs[0]._playback_rate_dropdown.isEnabled() is True


def test_reset_leaves_the_playback_rate_alone(application: QApplication) -> None:
    run = _shown_view(application, SimulationController()).runs[0]

    _select_playback_rate(run, 20)
    run._reset_button.click()

    assert run._playback_rate == playback_rate_for(20)
    assert run._playback_rate_text.text() == format_playback_rate(20)
