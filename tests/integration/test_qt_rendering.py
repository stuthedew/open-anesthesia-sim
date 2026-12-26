"""Render the whole dashboard headless at one fixed size, and read it back as pixels.

`tests/integration/simulation_view/` tests what the dashboard's
widgets say. These tests check what the dashboard *paints*, for a real run
advanced several simulated minutes, under the `offscreen` platform that
`tests/conftest.py` selects. Without them, a session in the web container
could not review a presentation change at all (`PL-YCWZ`, closing
`PL-2QMK`). Each dashboard here is built as `main()` in
`src/anesthesia_sim/app/main.py` builds it: the application's colors are
declared first, and the view is built over a `BranchedCase`, so its Branch
section is on the page (`PL-SGRS`). The grab that a test reads is therefore
the screenshot that `.claude/skills/run-the-app/SKILL.md` tells a session how
to take.

The assertions are chosen to last rather than to match pixels exactly. They
check that:

- the agent badge is filled in the agent's own color;
- the 1 MAC line is painted on the row to which the axis maps its value;
- the alveolar trace stays inside the plot;
- no readout is clipped by its panel;
- the row and the sidebar sit inside the page;
- the hover on the shipped chart says what the formatters say;
- the hover box, moved to the compartment chart's four corners and the
  wash-in plot's two ends, is painted inside the plot and hides what is
  drawn beneath it, with its text in `INK`.

A pixel snapshot would be brittle across Qt versions and font stacks, and it
would check nothing that a user interprets.

The module shows the dashboard once and closes it at the end. The dashboard
is wide enough for the seven readouts and the sidebar to stand side by side
without a horizontal scroll. The hover-box test shows a dashboard of its own,
at the same size, over a run that reaches the plot's edges.
"""

from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from math import ceil, floor
from pathlib import Path

import pytest
from PySide6.QtCore import QDeadlineTimer, QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QColor, QFontMetrics, QImage, QMouseEvent, QPalette
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QScrollArea, QWidget

from anesthesia_sim.app import qt_chart
from anesthesia_sim.app.chart_frame import ChartFrame, format_trace_hover
from anesthesia_sim.app.chart_time_base import SELECTABLE_TIME_BASES
from anesthesia_sim.app.controller import BranchedCase, SimulationController
from anesthesia_sim.app.qt_chart import ConcentrationChart, WashInChart
from anesthesia_sim.app.qt_widgets import ForkPanel, MetricPanel, declare_application_colours
from anesthesia_sim.app.run_series import RecordedQuantity
from anesthesia_sim.app.run_surfaces import AccountingPanel
from anesthesia_sim.app.simulation_view import SimulationView
from anesthesia_sim.app.theme import (
    AGENT_COLOR_SCHEMES,
    CHART_HEIGHT,
    INK,
    MUTED,
    ONE_MAC_LINE_COLOR,
    PANEL,
)
from anesthesia_sim.app.views import AccountingView, ConcentrationView, WashInView
from anesthesia_sim.core.concentration import Percent
from anesthesia_sim.core.simulation_step import SIMULATION_STEP_S
from tests.integration.simulation_view.simulation_view_support import _EVERY_VIEW

#: The macOS job also runs this module's tests under Qt's `cocoa` platform, in
#: macOS's own style and font (`tests/conftest.py`, `PL-2Y1L`).
pytestmark = pytest.mark.macos_layout

#: The size at which the dashboard is rendered. It is wide enough for the
#: page's own minimum width to fit inside the viewport. That minimum is set by
#: the seven readout panels beside one another, and by the chart column beside
#: the sidebar. So the tests can assert that the row and the sidebar lie inside
#: the page, rather than the page being sized to fit them. The page is taller
#: than this and scrolls, and the grab shows its top.
_WINDOW_WIDTH_PX = 1600
_WINDOW_HEIGHT_PX = 1000
# A window tall enough that the concentration plot has its preferred height,
# `theme.CHART_HEIGHT`, in the test Workspace (`PL-CBYS`).
_TALL_WINDOW_HEIGHT_PX = 2800

#: How far inside the badge's left edge the fill is sampled: past the
#: one-pixel border and before the padding ends and the text begins.
_BADGE_SAMPLE_INSET_PX = 3

#: How many pixels apart the blankness check samples the grab.
_SAMPLE_STRIDE_PX = 8

_AGENT_ID = "sevoflurane"
_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

#: The run that the hover-box test uses to reach the plot's edges. Sevoflurane
#: is dialed to 7.2%, four times its 1.80% MAC, for twenty minutes, and the
#: run is drawn in the 15-minute width. A chosen width follows the run, so its
#: newest points sit at the right edge. At 4 MAC the circuit and alveolar
#: traces climb to the top of the 3 MAC axis, where there is no room above a
#: point for the box. The right edge and the top of the axis are the two
#: places where the box flips. The dial was 8% while the stored MAC was 2.0%.
#: The model is linear in the dial, so 7.2% puts every trace at the height,
#: in MAC, that 8% did then.
_INDUCTION_DIAL_PERCENT = 7.2
_INDUCTION_S = 1200.0
_FOLLOWING_WIDTH_S = 15 * 60

#: How far the box may cross the plot's edge, in pixels. The two rectangles
#: are mapped in floating point. A box anchored on a point at the edge lands on
#: the edge itself, and it is measured as outside by less than 0.05 px
#: (`PL-J0F7`).
_EDGE_TOLERANCE_PX = 0.5

#: How far a box placed against an edge may sit from it, in pixels. The edge
#: is the plot's far edge or the hovered point's time. A box anchored at the
#: plot's right edge was measured 0.5 px inside it on 2026-11-22, so the limit
#: is twice that (`PL-YJ7N`).
_BOX_EDGE_TOLERANCE_PX = 1.0

#: How many drawn points apart the least-height hover test samples the
#: F_A/F_I stretch: about one point every 25 px of a 1600 px window.
_LEAST_HEIGHT_POINT_STRIDE = 20

#: The height of the tall concentration chart that the resize hover test
#: shrinks, in pixels: tall enough for the box to fit above a point at 0.88
#: of the axis top.
_TALL_CHART_HEIGHT_PX = 700

#: How far inside the box's edge its colors are read: past the one-pixel
#: border and the anti-aliasing either side of it.
_BOX_BORDER_INSET_PX = 2

#: The largest share of the pixels drawn beneath a box that may still show
#: through it. A few show through because the text's own pixels land on them.
#: The measured share was 0 to 1% with the fill, and 56 to 100% with the fill
#: taken away (`PL-J0F7`).
_SHOWING_THROUGH_FRACTION = 0.05

#: The fewest pixels that must be drawn beneath a box before the test checks the box's fill. With
#: fewer, the test fails, because it could not tell a fill from no fill. When this was set at 100,
#: the six cases had 239 to 3,271 such pixels each. The "top left" box hangs below the circuit
#: trace, so the trace runs along the box's top border. Sub-pixel placement decides whether the
#: trace's pixels fall inside the area the test reads. Rendered in DejaVu Sans alone, that case had
#: 228 pixels beneath the box on `main`. It had 45 once `PL-L59K` moved each run's off-scale and
#: wash-in lines out of the band above the plots and made the plot 25 px taller. CI measured the
#: same 45. With the minimum at 40, the 5% limit still allows only 2 pixels to show through.
_DRAWN_BENEATH_MIN_PX = 40

#: The longest that `_wait_until` waits for the hover to respond. It is Qt's
#: own default for `QTRY_COMPARE`. The wait ends as soon as the condition
#: holds, so a fast run pays none of it. The same 1000 ms limit in
#: `test_qt_chart.py` failed under a load average of about 30 on four cores
#: (`PL-FPLQ`).
_HOVER_WAIT_MS = 5000


@pytest.fixture(scope="module")
def application() -> Iterator[QApplication]:
    """Yield the application with its colors declared as `main()` declares them.

    The palette it had before is put back afterwards, so that no other module
    run in the same process is drawn under this one's declaration.
    """

    existing = QApplication.instance()
    application = existing if isinstance(existing, QApplication) else QApplication([])
    previous = QPalette(application.palette())
    declare_application_colours(application)

    yield application

    application.setPalette(previous)


def _shipped_view(controller: SimulationController) -> SimulationView:
    """Build the dashboard over `controller` as the case's trunk, as `main()` builds it.

    Built without `case=`, the view hides its Branch section, which every
    shipped dashboard shows.
    """

    case = BranchedCase(controller)

    return SimulationView((case.trunk,), case=case, workspaces=_EVERY_VIEW)


def _concentration(view: SimulationView) -> ConcentrationView:
    """Return the concentration chart View in the dashboard's first Area that shows one."""

    return next(v for v in view.layout_container.views() if isinstance(v, ConcentrationView))


def _wash_in(view: SimulationView) -> WashInView:
    """Return the F_A/F_I View in the dashboard's first Area that shows one."""

    return next(v for v in view.layout_container.views() if isinstance(v, WashInView))


def _advance(controller: SimulationController, seconds: float) -> None:
    for _ in range(round(seconds / SIMULATION_STEP_S)):
        controller.advance()


@pytest.fixture(scope="module")
def dashboard(application: QApplication) -> Iterator[SimulationView]:
    """Show the dashboard once, over one run: five minutes, a dial change, then three minutes more.

    The order is the one `main.py` follows: show, let the layout settle,
    then present, because the first frame reads the plot's laid-out width.
    """

    controller = SimulationController(agent_id=_AGENT_ID)
    controller.start()
    _advance(controller, 300.0)
    controller.begin_control_adjustment()
    controller.set_delivered_concentration_percent(
        Percent(controller.snapshot().delivered_concentration_percent * 1.5)
    )
    _advance(controller, 180.0)
    view = _shipped_view(controller)
    view.resize(_WINDOW_WIDTH_PX, _WINDOW_HEIGHT_PX)
    view.show()
    application.processEvents()
    view.present(False)
    application.processEvents()

    yield view

    view.close()


def _page(view: SimulationView) -> tuple[QScrollArea, QWidget]:
    scroll = view.findChild(QScrollArea)
    assert scroll is not None
    page = scroll.widget()
    assert page is not None

    return scroll, page


def _scroll_into_view(widget: QWidget) -> None:
    """Scroll every box around `widget` to it, because a pointer can rest only on what is in view.

    An Area scrolls its View, and the page scrolls its Areas.
    """

    ancestor = widget.parentWidget()

    while ancestor is not None:
        if isinstance(ancestor, QScrollArea):
            ancestor.ensureWidgetVisible(widget)

        ancestor = ancestor.parentWidget()


def _drawn_frame(view: SimulationView) -> ChartFrame:
    frame = _concentration(view).chart.frame
    assert frame is not None

    return frame


def _distinct_colours(image: QImage) -> set[str]:
    return {
        image.pixelColor(x, y).name()
        for x in range(0, image.width(), _SAMPLE_STRIDE_PX)
        for y in range(0, image.height(), _SAMPLE_STRIDE_PX)
    }


def _advance_px(label: QLabel) -> int:
    return QFontMetrics(label.font()).horizontalAdvance(label.text())


def _within(widget: QWidget, page: QWidget) -> bool:
    left = widget.mapTo(page, QPoint(0, 0)).x()

    return 0 <= left and left + widget.width() <= page.width()


def _move_pointer(chart: ConcentrationChart | WashInChart, pixel: QPoint) -> None:
    """Move the pointer onto one pixel of a chart, as the platform delivers a move.

    The move goes to the widget under that pixel rather than through
    `QTest.mouseMove`, which moves the platform cursor. The offscreen platform
    gives a cursor move to whichever window it finds at the screen position,
    and the module's own dashboard is at the same position.
    """

    under = chart.childAt(pixel)
    local = QPointF(under.mapFrom(chart, pixel))
    move = QMouseEvent(
        QEvent.Type.MouseMove,
        local,
        under.mapToGlobal(local),
        Qt.MouseButton.NoButton,
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
    )
    QApplication.sendEvent(under, move)


def _wait_for(condition: Callable[[], bool]) -> None:
    """Run the event loop until `condition` is true or `_HOVER_WAIT_MS` has passed.

    This waits the way `QTRY_COMPARE` does. The hover responds to a move made
    during its cooldown when the cooldown ends, from a timer rather than inside
    the move. The caller then asserts what is true.
    """

    deadline = QDeadlineTimer(_HOVER_WAIT_MS)

    while not condition() and not deadline.hasExpired():
        QTest.qWait(10)


def _painted_with_the_pointer_off(chart: ConcentrationChart | WashInChart) -> QImage:
    """Return the chart as painted once the pointer has left the plot and the box has gone.

    The pointer moves onto the axis rather than outside the widget, so the
    plot receives the move and the box responds by hiding.
    """

    _move_pointer(chart, QPoint(1, 1))
    _wait_for(lambda: chart.hover_text() is None)

    return chart.painted()


def _hover_on(chart: ConcentrationChart | WashInChart, time_s: float, value: float) -> None:
    """Move the pointer onto one drawn point, and wait for the box to appear."""

    _move_pointer(chart, QPoint(*chart.plot_pixel(time_s, value)))
    _wait_for(lambda: chart.hover_text() is not None)


def _distance(colour: QColor, to: str) -> float:
    other = QColor(to)

    return (
        float(
            (colour.red() - other.red()) ** 2
            + (colour.green() - other.green()) ** 2
            + (colour.blue() - other.blue()) ** 2
        )
        ** 0.5
    )


#: For how many paints after the first frame the test follows the page's height.
_FOLLOWED_PAINTS = 5


def _induction_view(application: QApplication) -> SimulationView:
    """`_INDUCTION_DIAL_PERCENT` for `_INDUCTION_S`, paused, in the following 15-minute width.

    The view is paused so that no frame is drawn while the pointer waits on the
    event loop. The points that the pointer is aimed at then stay where they
    were. The view is shown and drawn, and no event-loop pass follows the last
    frame.
    """

    controller = SimulationController(agent_id=_AGENT_ID)
    controller.begin_control_adjustment()
    controller.set_delivered_concentration_percent(Percent(_INDUCTION_DIAL_PERCENT))
    controller.start()
    _advance(controller, _INDUCTION_S)
    controller.pause()
    view = _shipped_view(controller)
    view.resize(_WINDOW_WIDTH_PX, _WINDOW_HEIGHT_PX)
    view.show()
    application.processEvents()
    view.present(False)
    width = next(base for base in SELECTABLE_TIME_BASES if base.span_s == _FOLLOWING_WIDTH_S)
    # Each chart keeps its own time window (`PL-L59K`), so both are set.
    # Before that change, one shared control set them both.
    for selector in (_concentration(view).time_base_selector, _wash_in(view).time_base_selector):
        index = selector.findData(str(width.span_s))
        assert index >= 0, "the time-base control does not offer the 15-minute width"
        selector.setCurrentIndex(index)

    view.present(False)

    return view


@pytest.fixture
def induction_dashboard(application: QApplication) -> Iterator[SimulationView]:
    """Yield the `_induction_view` dashboard painted once, so its pixel mapping is the drawn one."""

    view = _induction_view(application)
    # pyqtgraph's view box updates its mapping from data to pixels only when
    # it is next painted, so the page is painted before a pixel is read.
    view.grab()
    application.processEvents()

    yield view

    view.close()


def test_the_dashboard_page_keeps_its_height_from_its_first_paint(
    application: QApplication,
) -> None:
    """The page has its final height as soon as a frame is drawn (`PL-MXMG`).

    Before the fix, the page sized the Areas from what each View needed before
    Qt had handled the layout requests that the View's frame posted. At that
    point, a per-run line that a chart shows and then hides on its first frame
    still counted. So the page measured 15 px taller for its first paints and
    then shrank. A pixel read off a plot therefore depended on when it was read.
    """

    view = _induction_view(application)

    try:
        _, page = _page(view)
        heights = [page.height()]

        for _ in range(_FOLLOWED_PAINTS):
            view.grab()
            application.processEvents()
            heights.append(page.height())
    finally:
        view.close()

    assert heights == [heights[0]] * len(heights)


# -------------------------------------------------------------- the grab


def test_the_dashboard_renders_headless_at_a_fixed_size(dashboard: SimulationView) -> None:
    _, page = _page(dashboard)
    image = dashboard.grab().toImage()

    assert page.minimumSizeHint().width() <= _WINDOW_WIDTH_PX
    assert (image.width(), image.height()) == (_WINDOW_WIDTH_PX, _WINDOW_HEIGHT_PX)
    assert len(_distinct_colours(image)) > 1


def test_a_screenshot_of_the_running_interface_can_be_written(
    dashboard: SimulationView, tmp_path: Path
) -> None:
    path = tmp_path / "dashboard.png"

    assert dashboard.grab().save(str(path))
    assert path.stat().st_size > 0
    assert path.read_bytes().startswith(_PNG_SIGNATURE)


# ------------------------------------------------------------ the pixels


def test_the_agent_badge_is_painted_in_the_agents_own_fill(dashboard: SimulationView) -> None:
    badge = dashboard.runs[0]._agent_header_badge
    image = dashboard.grab().toImage()
    sample = badge.mapTo(dashboard, QPoint(_BADGE_SAMPLE_INSET_PX, badge.height() // 2))

    assert image.pixelColor(sample).name() == AGENT_COLOR_SCHEMES[_AGENT_ID].fill.lower()


def test_the_one_mac_line_is_painted_where_the_axis_says(dashboard: SimulationView) -> None:
    """The dashed line lies on the row to which `plot_pixel` maps `mac_percent`, three rows deep."""

    chart = _concentration(dashboard).chart
    frame = _drawn_frame(dashboard)
    image = chart.painted()
    left_x, y = chart.plot_pixel(frame.start_s, frame.mac_percent)
    right_x, _ = chart.plot_pixel(frame.stop_s, frame.mac_percent)
    along: Counter[str] = Counter()

    for row in (y - 1, y, y + 1):
        along.update(image.pixelColor(x, row).name() for x in range(left_x + 2, right_x - 2))

    # A dash pattern leaves gaps, so the test requires the bar's color along a
    # quarter of the row rather than all of it. A single anti-aliased crossing
    # would not reach that count.
    assert along[ONE_MAC_LINE_COLOR.lower()] >= (right_x - left_x) // 4, along


def test_the_alveolar_trace_is_drawn_inside_the_plot(dashboard: SimulationView) -> None:
    chart = _concentration(dashboard).chart
    frame = _drawn_frame(dashboard)
    times, percents = chart.drawn_points(0, RecordedQuantity.ALVEOLAR)

    assert times
    assert all(0.0 <= percent <= frame.axis_top_percent for percent in percents)

    for time_s, percent in zip(times, percents, strict=True):
        x, y = chart.plot_pixel(time_s, percent)

        assert 0 <= x < chart.width()
        assert 0 <= y < chart.height()


# ------------------------------------------------------------ the layout


def test_no_readout_value_is_clipped_by_its_panel(dashboard: SimulationView) -> None:
    """Each panel's value, in both of its units, fits the width the panel gives it (`PL-3355`)."""

    panels = dashboard.runs[0]._readout_row.panels

    assert panels

    for panel in panels:
        assert isinstance(panel, MetricPanel)
        assert panel.minimum_value_width_px <= panel.width()

        for label in (panel.value_label, panel.secondary_label):
            assert label.sizeHint().width() <= label.width(), label.text()
            assert _advance_px(label) <= label.width(), label.text()


def _accounting_panels(dashboard: SimulationView) -> list[AccountingPanel]:
    """Every run's accounting panel, in every Area that shows the agent accounting View."""

    return [
        panel
        for view in dashboard.layout_container.views()
        if isinstance(view, AccountingView)
        for panel in view.panels
    ]


def test_no_readout_value_is_clipped_once_a_run_is_going(dashboard: SimulationView) -> None:
    """The agent-accounting panel gets its whole height once a run is going (`PL-TZNM`).

    A running case writes the lines of the liters readout into the panel. A
    panel laid out from a size hint taken before those lines arrived would
    cut off its last line. The expected heights are the panel's and the
    readout's own size hints, not values read from the layout under test.
    """

    panels = _accounting_panels(dashboard)

    assert panels

    for panel in panels:
        amounts = panel._agent_amounts_text
        needed_px = (
            amounts.heightForWidth(amounts.width())
            if amounts.wordWrap()
            else amounts.sizeHint().height()
        )

        assert panel.isVisible()
        assert amounts.text()
        assert panel.sizeHint().height() <= panel.height()
        assert needed_px <= amounts.height(), amounts.text()


def test_the_readout_row_and_the_sidebar_are_inside_the_page(dashboard: SimulationView) -> None:
    """Nothing a user is meant to see is laid out beyond the page's right edge.

    The page is the whole dashboard column. It holds the region pinned above the
    scrolling middle, the scrolling middle itself, and the disclaimer below the
    middle (`PL-NNML`). The test asserts that the page is no wider than the window,
    and that the scrolling middle is no wider than its viewport. So a row that
    fits only because the page grew wider than the window fails the test.
    """

    scroll, middle = _page(dashboard)
    page = dashboard.findChild(QWidget, "dashboardPage")
    run = dashboard.runs[0]
    accounting_panel = _accounting_panels(dashboard)[0]
    timeline_panel = run._control_timeline_text.parentWidget()

    assert page is not None
    assert accounting_panel is not None
    assert timeline_panel is not None
    assert scroll.horizontalScrollBar().maximum() == 0
    assert middle.width() <= scroll.viewport().width()
    assert page.width() <= dashboard.width()
    assert all(_within(panel, page) for panel in run._readout_row.panels)
    assert _within(accounting_panel, page)
    assert _within(timeline_panel, page)


def test_the_rendered_dashboard_is_the_one_that_ships(dashboard: SimulationView) -> None:
    """The page these tests read carries the Branch section, as every shipped dashboard does.

    Before `PL-SGRS` the fixture built the view without a case. The view then
    hides its Branch section, so the geometry checks above never saw the page
    that `main()` shows.
    """

    page = dashboard.findChild(QWidget, "dashboardPage")
    shown = [panel for panel in dashboard.findChildren(ForkPanel) if panel.isVisible()]

    assert page is not None
    assert len(shown) == 1
    assert _within(shown[0], page)


# ------------------------------------------------------------- the hover


def test_the_hover_reports_the_drawn_state_on_the_shipped_chart(
    application: QApplication, dashboard: SimulationView
) -> None:
    """A hover on the shipped chart gives the agent, the compartment, its gloss and both units.

    The window is made tall enough for the plot's preferred height. At the
    fixture's size the plot is at its least height, where the circuit trace
    lies inside the hover's radius of the alveolar point too, and the readout
    then names both (`PL-CBYS`).
    """

    chart = _concentration(dashboard).chart
    dashboard.resize(_WINDOW_WIDTH_PX, _TALL_WINDOW_HEIGHT_PX)
    application.processEvents()

    try:
        assert chart.height() >= CHART_HEIGHT
        frame = _drawn_frame(dashboard)
        run = frame.runs[0]
        index = len(run.times_s) // 3
        readout = chart.readout_at(
            run.times_s[index], run.percents(RecordedQuantity.ALVEOLAR)[index]
        )
    finally:
        dashboard.resize(_WINDOW_WIDTH_PX, _WINDOW_HEIGHT_PX)
        application.processEvents()

    assert readout == format_trace_hover(run, RecordedQuantity.ALVEOLAR, index, len(frame.runs))
    assert readout is not None
    context, what, value = readout.splitlines()
    assert context.startswith(f"Modeled {run.agent_display_name.lower()} · ")
    assert what == "Alveolar (end-tidal-equivalent)"
    assert "%" in value
    assert value.endswith(" ×MAC")


def test_the_hover_box_stays_inside_the_plot_at_every_edge(
    induction_dashboard: SimulationView,
) -> None:
    """At each corner and end the box is painted inside the plot, over what is beneath (`PL-J0F7`).

    The box sits to the right of its point and above it. It flips to the
    left past the middle of the window. It flips below the point where the
    room above the point is less than the box's height (`PL-9BVQ`). So a
    wrong flip would cut the box off at the compartment chart's four
    corners. The right edge matters most, because a following window keeps
    its newest point there and a user's pointer spends most of its time
    there. The wash-in plot is tested at its two ends, where the left-right
    flip happens. Each case is a point that a pointer can rest on, with its
    pixel inside the plot. The window's first instant lies on the left edge.
    Its pixel can fall outside the plot, and then, correctly, no hover box
    appears.

    The plot's background is also `PANEL`, so the test checks the fill by what
    it hides. It compares the plot painted with the pointer off it against the
    plot with the box showing. The test checks the text by its darkest pixel,
    which a glyph's stem paints in `INK` or close to it in any font. It does
    not count exact `INK` pixels, because a font rendered with sub-pixel
    smoothing can leave none.
    """

    chart = _concentration(induction_dashboard).chart
    wash_in = _wash_in(induction_dashboard).chart
    frame = _drawn_frame(induction_dashboard)
    middle = (frame.start_s + frame.stop_s) / 2.0
    quarter = frame.axis_top_percent / 4.0

    def restable(
        plot: ConcentrationChart | WashInChart, points: Iterable[tuple[float, float]]
    ) -> list[tuple[float, float]]:
        area = plot.plot_area()

        return [point for point in points if area.contains(QPointF(*plot.plot_pixel(*point)))]

    def drawn(quantity: RecordedQuantity) -> list[tuple[float, float]]:
        return restable(chart, zip(*chart.drawn_points(0, quantity), strict=True))

    stretch = restable(wash_in, wash_in.drawn_stretches(0)[0])
    cases: dict[str, tuple[ConcentrationChart | WashInChart, tuple[float, float]]] = {
        "top right": (chart, drawn(RecordedQuantity.ALVEOLAR)[-1]),
        "top left": (chart, drawn(RecordedQuantity.CIRCUIT)[0]),
        "bottom right": (chart, drawn(RecordedQuantity.MUSCLE)[-1]),
        "bottom left": (chart, drawn(RecordedQuantity.MUSCLE)[0]),
        "wash-in right": (wash_in, stretch[-1]),
        "wash-in left": (wash_in, stretch[0]),
    }

    # Each point is where its case says, or the case tests nothing.
    for name, (_, (time_s, value)) in cases.items():
        assert (time_s > middle) == name.endswith("right"), name

        if name.startswith("top"):
            assert value > frame.axis_top_percent - quarter, name
        elif name.startswith("bottom"):
            assert value < quarter, name

    for name, (plot, (time_s, value)) in cases.items():
        _scroll_into_view(plot)
        beneath = _painted_with_the_pointer_off(plot)
        _hover_on(plot, time_s, value)
        unpainted = plot.hover_box()
        shown = plot.painted()
        box = plot.hover_box()
        area = plot.plot_area()

        assert box is not None, f"{name}: no hover answered"
        # The box is placed for the view as it is shown, not at its next paint.
        assert unpainted == box, f"{name}: the box measured {unpainted} before its paint"
        assert area.adjusted(
            -_EDGE_TOLERANCE_PX, -_EDGE_TOLERANCE_PX, _EDGE_TOLERANCE_PX, _EDGE_TOLERANCE_PX
        ).contains(box), f"{name}: the box {box} is not inside the plot {area}"

        inset = _BOX_BORDER_INSET_PX
        inside = [
            (x, y)
            for x in range(ceil(box.left()) + inset, floor(box.right()) - inset)
            for y in range(ceil(box.top()) + inset, floor(box.bottom()) - inset)
        ]
        drawn_beneath = [
            (x, y) for x, y in inside if beneath.pixelColor(x, y).name() != PANEL.lower()
        ]
        showing_through = [
            (x, y) for x, y in drawn_beneath if shown.pixelColor(x, y) == beneath.pixelColor(x, y)
        ]
        colours = Counter(shown.pixelColor(x, y).name() for x, y in inside)
        darkest = min((shown.pixelColor(x, y) for x, y in inside), key=lambda c: c.lightness())

        assert len(drawn_beneath) >= _DRAWN_BENEATH_MIN_PX, f"{name}: too little beneath the box"
        assert len(showing_through) <= _SHOWING_THROUGH_FRACTION * len(drawn_beneath), (
            f"{name}: {len(showing_through)} of {len(drawn_beneath)} pixels show through the box"
        )
        assert colours.most_common(1)[0][0] == PANEL.lower(), (name, colours.most_common(3))
        assert _distance(darkest, INK) < _distance(darkest, MUTED), (
            f"{name}: the text's darkest pixel {darkest.name()} is nearer MUTED than INK"
        )


def test_the_hover_box_stays_inside_a_plot_at_its_least_height(
    application: QApplication, induction_dashboard: SimulationView
) -> None:
    """Every hover box stays inside the F_A/F_I plot at the plot's smallest height (`PL-9BVQ`).

    A user can drag an Area down to its View's smallest size, which leaves
    the F_A/F_I plot only a few box heights tall. The box goes below its
    point when the room above the point is less than the box's height. When
    the flip was decided at a fraction of the axis instead, a point just
    below the top quarter put the box partly above the plot. The induction
    run's wash-in stretch climbs through that band. So the test hovers over
    sampled points of the stretch, and its highest point, each at a pixel
    inside the plot.
    """

    frame = _wash_in(induction_dashboard).chart.frame
    assert frame is not None
    chart = WashInChart()
    chart.resize(_WINDOW_WIDTH_PX, chart.minimumSizeHint().height())
    chart.show()
    application.processEvents()
    chart.draw(frame)
    chart.grab()
    application.processEvents()
    area = chart.plot_area()
    restable = [
        point
        for point in chart.drawn_stretches(0)[0]
        if area.contains(QPointF(*chart.plot_pixel(*point)))
    ]
    # Every twentieth point, and the stretch's highest, which has the least
    # room above it.
    points = [*restable[::_LEAST_HEIGHT_POINT_STRIDE], max(restable, key=lambda point: point[1])]
    box_height = None
    escaped = []

    for time_s, ratio in points:
        # Move off the plot first, so that the box measured below is the one
        # this point raised, not the previous point's.
        _painted_with_the_pointer_off(chart)
        _hover_on(chart, time_s, ratio)
        box = chart.hover_box()
        assert box is not None, f"no hover answered at {time_s} s"
        box_height = box.height()

        if not area.adjusted(
            -_EDGE_TOLERANCE_PX, -_EDGE_TOLERANCE_PX, _EDGE_TOLERANCE_PX, _EDGE_TOLERANCE_PX
        ).contains(box):
            escaped.append((time_s, ratio, box))

    # The plot must be short enough that a flip decided at a fraction of the
    # axis would have put the box outside it. Otherwise the test proves nothing
    # about the flip.
    assert box_height is not None
    assert area.height() < 4 * box_height, (area.height(), box_height)
    assert not escaped, (
        f"{len(escaped)} of {len(points)} boxes leave the plot {area}: {escaped[:3]}"
    )


def test_a_box_that_fits_neither_above_nor_below_its_point_goes_to_the_far_side(
    application: QApplication, induction_dashboard: SimulationView, monkeypatch: pytest.MonkeyPatch
) -> None:
    """At its least height the concentration plot can be about one box tall (`PL-YJ7N`).

    A box reporting several traces is up to 113 px tall, and the plot's data
    area about 120 px. Where the box fits neither above nor below the hovered
    point, it once sat beside the point and hid the curve on that side, which
    is what the value is read against. Now it sits at the far edge of the
    plot, in the half away from the point.

    Few hovers in the shipped runs raise so tall a box, so the test makes the
    box count as one pixel taller than the plot for the placement. No hover
    then fits above or below its point, because the room above and the room
    below add up to the plot's height.
    """

    frame = _concentration(induction_dashboard).chart.frame
    assert frame is not None
    chart = ConcentrationChart()
    chart.resize(_WINDOW_WIDTH_PX, chart.minimumSizeHint().height())
    chart.show()
    application.processEvents()
    chart.draw(frame)
    chart.grab()
    application.processEvents()
    area = chart.plot_area()
    monkeypatch.setattr(qt_chart._HoverReadout, "_box_height_px", lambda self: area.height() + 1)
    points = [
        (time_s, percent)
        for quantity in frame.visible
        for time_s, percent in list(zip(*chart.drawn_points(0, quantity), strict=True))[
            ::_LEAST_HEIGHT_POINT_STRIDE
        ]
        if area.contains(QPointF(*chart.plot_pixel(time_s, percent)))
    ]
    sides = set()
    beside = []

    for time_s, percent in points:
        _painted_with_the_pointer_off(chart)
        _hover_on(chart, time_s, percent)
        box = chart.hover_box()
        assert box is not None, f"no hover answered at {time_s} s"
        x, _ = chart.plot_pixel(time_s, percent)
        right_half = x > area.center().x()
        sides.add(right_half)
        if right_half:
            far = abs(box.left() - area.left()) <= _BOX_EDGE_TOLERANCE_PX and box.right() < x
        else:
            far = abs(box.right() - area.right()) <= _BOX_EDGE_TOLERANCE_PX and box.left() > x
        if not far or abs(box.top() - area.top()) > _BOX_EDGE_TOLERANCE_PX:
            beside.append((time_s, percent, box))

    # Points in both halves, or the test shows only one of the two placements.
    assert sides == {False, True}, sides
    assert not beside, f"{len(beside)} of {len(points)} boxes are not at the far edge: {beside[:3]}"


def test_a_box_wider_than_the_room_at_the_far_edge_stays_beside_its_point(
    application: QApplication, induction_dashboard: SimulationView, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A box at the far edge must not lie over the point it reports.

    In a narrow chart the box can be wider than half the plot. At the far edge
    it would then reach past the hovered point and hide it, so it stays beside
    the point, where it ends at the point's time (`PL-YJ7N`). The test makes
    the box count as one pixel taller than the plot, as the far-edge test does,
    and three quarters as wide as the plot.

    The test checks the points at which such a box is wider than the room at
    the far edge and still fits beside the point inside the chart. Where it
    fits on neither side, it is moved across so that all of it is inside the
    chart, and it then covers the point by design (`PL-HXSD`).
    """

    frame = _concentration(induction_dashboard).chart.frame
    assert frame is not None
    chart = ConcentrationChart()
    chart.resize(_WINDOW_WIDTH_PX, chart.minimumSizeHint().height())
    chart.show()
    application.processEvents()
    chart.draw(frame)
    chart.grab()
    application.processEvents()
    area = chart.plot_area()
    monkeypatch.setattr(qt_chart._HoverReadout, "_box_height_px", lambda self: area.height() + 1)
    box_width = 0.75 * area.width()
    monkeypatch.setattr(qt_chart._HoverReadout, "_box_width_px", lambda self: box_width)
    points = [
        (time_s, percent)
        for quantity in frame.visible
        for time_s, percent in list(zip(*chart.drawn_points(0, quantity), strict=True))[
            ::_LEAST_HEIGHT_POINT_STRIDE
        ]
        if area.contains(QPointF(*chart.plot_pixel(time_s, percent)))
    ]
    sides = set()
    away = []

    for time_s, percent in points:
        _painted_with_the_pointer_off(chart)
        _hover_on(chart, time_s, percent)
        box = chart.hover_box()
        assert box is not None, f"no hover answered at {time_s} s"
        x, _ = chart.plot_pixel(time_s, percent)
        right_half = x > area.center().x()

        if right_half:
            checked = x - area.left() < box_width <= x
        else:
            checked = area.right() - x < box_width <= chart.width() - x

        if not checked:
            continue

        sides.add(right_half)
        edge = box.right() if right_half else box.left()
        if abs(edge - x) > _BOX_EDGE_TOLERANCE_PX:
            away.append((time_s, percent, box))

    assert sides == {False, True}, sides
    assert not away, f"{len(away)} of {len(points)} boxes do not end at their point: {away[:3]}"


def test_no_hover_box_is_left_outside_a_plot_that_shrinks_under_a_resting_pointer(
    application: QApplication, induction_dashboard: SimulationView
) -> None:
    """A plot that shrinks under a resting pointer places its hover box again (`PL-9BVQ`).

    On a tall plot there is room for the box above a point high on the axis.
    The user then shrinks the Area while the run is paused and the pointer
    rests, so no frame is drawn and no pointer event arrives. Before the fix
    the box stayed where the tall plot had put it, with its top cut off above
    the short plot. Now the hover responds again to the pointer's
    position. That position may no longer be near any drawn point, and then
    no box is the correct result. Either way, no box stands outside the plot.
    """

    frame = _concentration(induction_dashboard).chart.frame
    assert frame is not None
    chart = ConcentrationChart()
    chart.resize(_WINDOW_WIDTH_PX, _TALL_CHART_HEIGHT_PX)
    chart.show()
    application.processEvents()
    chart.draw(frame)
    chart.grab()
    application.processEvents()
    area = chart.plot_area()
    top = frame.axis_top_percent
    # The highest drawn point below 0.88 of the axis top. The tall plot has
    # room above it for the box, and the shortest plot does not.
    time_s, percent = max(
        (
            (time_s, percent)
            for quantity in frame.visible
            for time_s, percent in zip(*chart.drawn_points(0, quantity), strict=True)
            if percent < 0.88 * top and area.contains(QPointF(*chart.plot_pixel(time_s, percent)))
        ),
        key=lambda point: point[1],
    )
    _hover_on(chart, time_s, percent)
    tall_box = chart.hover_box()
    assert tall_box is not None
    assert tall_box.center().y() < chart.plot_pixel(time_s, percent)[1], (
        "the tall plot put it below"
    )

    chart.resize(_WINDOW_WIDTH_PX, chart.minimumSizeHint().height())
    application.processEvents()
    chart.grab()
    application.processEvents()

    short_area = chart.plot_area()
    short_box = chart.hover_box()
    assert short_area.height() < area.height()
    assert short_box is None or short_area.adjusted(
        -_EDGE_TOLERANCE_PX, -_EDGE_TOLERANCE_PX, _EDGE_TOLERANCE_PX, _EDGE_TOLERANCE_PX
    ).contains(short_box), (short_area, short_box)
