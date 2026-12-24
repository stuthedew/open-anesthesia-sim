"""The dashboard, driven headless against real runs.

These tests cover the page and its window.

`simulation_view_support.py` describes the whole suite.
"""

import ast
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Final

import pytest
from PySide6.QtCore import QEvent, QObject, QPoint, QRect, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QScrollArea, QSlider, QWidget

from anesthesia_sim.app import area_layout, dashboard_frame, formatting
from anesthesia_sim.app.controller import SimulationController
from anesthesia_sim.app.dashboard_frame import TYPED_SETTING_MOST_CHARACTERS
from anesthesia_sim.app.failures import FailureKind, failure_kind
from anesthesia_sim.app.qt_widgets import EntryNote, ParameterSlider
from anesthesia_sim.app.run_series import RecordedQuantity
from anesthesia_sim.app.simulation_view import SimulationView
from anesthesia_sim.app.theme import AREA_HANDLE_WIDTH, PAGE_SPACING, PARAMETER_SLIDER_LEAST_LENGTH
from anesthesia_sim.app.view_registry import (
    AGENT_ACCOUNTING,
    COMPARTMENT_SCHEMATIC,
    CONCENTRATION_CHART,
    PARAMETER_CONTROLS,
    REGISTERED,
    too_small_title,
)
from anesthesia_sim.app.views import (
    AccountingView,
    ConcentrationView,
    ParameterControlsView,
    WashInView,
)
from anesthesia_sim.app.workspace_tabs import WorkspaceTabs
from anesthesia_sim.core import supported_ranges as supported_ranges_module
from anesthesia_sim.core.exceptions import SimulationConfigurationError, SimulationExecutionError
from anesthesia_sim.core.simulation_step import SIMULATION_STEP_S
from anesthesia_sim.core.supported_ranges import AlveolarVentilation
from anesthesia_sim.layout.model import MAIN_WINDOW
from anesthesia_sim.layout.tree import Area, AreaId, Node, Orientation
from anesthesia_sim.layout.workspace import WorkspaceName
from tests.integration.simulation_view.simulation_view_support import (
    _SHOWN_VIEWS,
    _WINDOW_HEIGHT_PX,
    _WINDOW_WIDTH_PX,
    _accounting,
    _accounting_panel,
    _advance,
    _branched_case,
    _concentration,
    _delete_shown_views,
    _dials,
    _leave_the_box,
    _middle_of,
    _page_of,
    _real_step_failure,
    _record_panels,
    _reject_the_next_accounting_check,
    _settle,
    _shown_view,
    _steps,
    _take_fork,
    _wash_in,
)

#: The macOS job also runs this module's tests under Qt's `cocoa` platform, in
#: macOS's own style and font (`tests/conftest.py`, `PL-2Y1L`).
pytestmark = pytest.mark.macos_layout

#: U+00A0, the no-break space that keeps a record line's parts whole.
_NBSP = "\u00a0"

# ---------------------------------------------------------------- the page


def test_the_dashboard_fits_its_window_without_a_horizontal_scrollbar(
    application: QApplication,
) -> None:
    """Nothing holds the page wider than the window: the sidebar and every slider are on screen.

    The readout row reports a one-column minimum and the legend rows wrap.
    So the page's minimum width is well inside the window, and the scroll
    area never widens it. The chart column alone asks for less than a
    thousand pixels.

    The record panels measured are the ones the page holds, as the test below
    proves. They used to come from a second build of the panels, and those
    panels had no parent. `mapTo(page, ...)` assumes that the page is an
    ancestor and checks nothing. So the last two assertions compared
    coordinates that were never on the page, and they could not fail
    (`PL-JS0X`).
    """

    controller = SimulationController()
    view = _shown_view(application, controller)
    scroll, middle = _middle_of(view)
    page = _page_of(view)

    assert middle.minimumSizeHint().width() <= scroll.viewport().width()
    assert middle.width() == scroll.viewport().width()
    assert scroll.horizontalScrollBar().maximum() == 0
    assert page.width() <= view.width()
    assert _concentration(view).minimumSizeHint().width() < 1000

    for slider in _dials(view.runs[0]).sliders:
        right_edge = slider.mapTo(page, slider.rect().bottomRight()).x()

        assert right_edge <= page.width(), "a setting control is laid beyond the page"

    for panel in _record_panels(view.runs[0]):
        assert page.isAncestorOf(panel), "a record panel measured is not on the page"
        assert panel.mapTo(page, panel.rect().bottomRight()).x() <= page.width()


@pytest.mark.parametrize("version_is_known", [True, False])
def test_the_control_change_record_is_readable_at_the_minimum_window_width(
    application: QApplication, monkeypatch: pytest.MonkeyPatch, version_is_known: bool
) -> None:
    """At the narrowest window, the record's widest line part fits without a scroll bar.

    The run rows used to hold their width at the transport row's minimum,
    which grew with the version badge's text. So a narrow window took its
    whole shortfall from the record, and "Alveolar ventilation 12.0 L/min ->"
    lost its arrow behind a horizontal scroll bar (`PL-6XPZ`, `PL-92XM`).
    The badge carries its longest text when the version cannot be read.
    """

    monkeypatch.setattr(formatting, "APP_VERSION_IS_KNOWN", version_is_known)
    controller = SimulationController()
    _advance(controller, 10)
    controller.set_alveolar_ventilation(AlveolarVentilation(10.0))
    _advance(controller, 10)
    view = _shown_view(application, controller, width_px=1)
    _settle(application)
    run = view.runs[0]
    label = run._control_timeline_text
    metrics = label.fontMetrics()
    widest_part = metrics.horizontalAdvance(
        f"Alveolar{_NBSP}ventilation{_NBSP}12.0{_NBSP}L/min{_NBSP}->"
    )

    assert view.width() == view.minimumSizeHint().width()
    assert ("unavailable" in run._subtitle_text.text()) is not version_is_known
    assert "->" in label.text()
    assert label.width() >= widest_part
    assert run._control_timeline_entries.horizontalScrollBar().maximum() == 0


@pytest.mark.parametrize(("version_is_known", "width_px"), [(True, 1366), (False, 1920)])
def test_the_version_and_model_label_keeps_one_line_where_its_row_has_room(
    application: QApplication,
    monkeypatch: pytest.MonkeyPatch,
    version_is_known: bool,
    width_px: int,
) -> None:
    """The label wraps only where its row is short of room, not at a width Qt guesses.

    Qt's word wrap asks a layout for about forty characters' width, so the
    label broke over two lines at every window width, and the transport row
    grew taller in a wide window too. The blind review of `PL-6XPZ` found it.
    A development build's label fits on one line at 1366 px. The longest
    text, for a build whose version cannot be read, needs a wider window,
    and wraps at 1366 px because the row is then short of room.
    """

    monkeypatch.setattr(formatting, "APP_VERSION_IS_KNOWN", version_is_known)
    view = _shown_view(application, SimulationController(), width_px=width_px)
    _settle(application)
    label = view.runs[0]._subtitle_text
    one_line = label.fontMetrics().lineSpacing()

    assert ("unavailable" in label.text()) is not version_is_known
    assert label.width() > label.fontMetrics().horizontalAdvance(label.text())
    assert label.height() < 2 * one_line


def test_the_sidebar_panels_measured_are_the_ones_the_page_holds(application: QApplication) -> None:
    """Each panel the width test measures is the page's only panel of its kind, and is shown.

    Each panel is matched against the page's own children by the object name
    that scopes the panel's stylesheet. So a rebuilt panel fails here. So does
    a widget that might come to sit between the heading and the panel. The
    second build of the panels, which this check replaced, also moved the
    run's live labels out of the column that the earlier assertions had
    measured (`PL-JS0X`, `PL-N67T`).
    """

    view = _shown_view(application, SimulationController())
    page = _page_of(view)
    accounting, timeline = _record_panels(view.runs[0])

    for panel, name in ((accounting, "accountingPanel"), (timeline, "controlTimelinePanel")):
        assert page.findChildren(QWidget, name) == [panel], f"{name} is not the page's own"
        assert panel.isVisible(), f"{name} is not shown"


def test_a_second_build_of_the_record_panels_leaves_the_run_labels_on_screen(
    application: QApplication,
) -> None:
    """A second accounting View, or a second ask for the control-change panel, moves no label.

    The method that built both panels used to build two new panels on every
    call and lay the run's own labels into them. A layout takes a widget from
    wherever it sits. So a second call moved the accounting status, its
    amounts and the control changes into panels with no parent, and they
    vanished from the sidebar a user was reading (`PL-N67T`). Each label
    must be on screen and in its shared column before the call as well as
    after it, so the test cannot pass on a column that never showed them. The
    overflow line is hidden while nothing overflows, so the test checks only
    that it is in its column. The accounting View builds the accounting panel,
    in the sidebar or any other Area that shows the View, so a second
    accounting View builds a panel of its own and leaves the first where it
    is (`PL-NWTM`, `PL-9LNF`, `PL-RF2S`). The control-change panel stays in
    the unconditional region's record column, so a second ask returns the
    placed one.
    """

    view = _shown_view(application, SimulationController())
    run = view.runs[0]
    sidebar = _accounting(view)
    records = view._record_column.parentWidget()
    placed = _record_panels(run)
    shown = (
        (_accounting_panel(run)._accounting_heading_text, sidebar),
        (_accounting_panel(run)._agent_accounting_status_text, sidebar),
        (_accounting_panel(run)._agent_accounting_detail_text, sidebar),
        (_accounting_panel(run)._agent_amounts_text, sidebar),
        (run._control_timeline_heading_text, records),
        (run._control_timeline_text, records),
    )

    assert sidebar is not None and records is not None

    for label, column in shown:
        assert label.isVisible(), "a run label is off screen before the second call"
        assert column is not None and column.isAncestorOf(label), (
            "a run label is outside its column to begin with"
        )

    again = run.build_control_record()
    view.layout_container.choose_view(AreaId(3), AGENT_ACCOUNTING)
    _settle(application)
    (second,) = (
        panel
        for chosen in view.layout_container.views()
        if isinstance(chosen, AccountingView) and chosen is not sidebar
        for panel in chosen.panels
    )

    for label, column in shown:
        assert label.isVisible(), "a second call took a run label off screen"
        assert column is not None and column.isAncestorOf(label), (
            "a second call moved a run label out of its column"
        )

    assert records.isAncestorOf(run._control_timeline_summary_text)
    assert second is not placed[0], "the second View took the placed accounting panel"
    assert again is placed[1], "a second call built a new control-change panel"


def test_a_second_build_call_leaves_each_run_widget_on_screen(application: QApplication) -> None:
    """Asking a run again for its transport row or readouts hands back the placed one.

    Each of the three methods used to lay the run's live widgets into a new
    container on every call. So a second call took the Start button, the
    substance heading and the fresh gas flow slider off screen, and dropping
    its result deleted them (`PL-KZR1`). The check works like the sidebar's
    test above (`PL-N67T`). Every widget must be on the page before the call
    as well as after it, and each shown widget must stay shown, so the test
    cannot pass on a row that never showed them. Each case names a widget
    that has to be shown to begin with. The lone run's name and the agent
    chip are hidden in this state, so the test checks only that they are on
    the page. The setting controls are not among the cases, because the
    setting controls View builds them, and a second View builds its own for
    another Area (`tests/integration/test_run_surfaces.py`).
    """

    view = _shown_view(application, SimulationController())
    run = view.runs[0]
    page = _page_of(view)
    transport = (
        run._run_name_text,
        run._agent_dropdown,
        run._running_agent_display,
        run._start_button,
        run._pause_button,
        run._reset_button,
        run._playback_rate_dropdown,
        run._status_text,
    )
    readouts = (run._compartment_substance_text, run._interpretation_text, run._readout_row)
    cases = (
        ("transport row", run.build_transport_row, run._start_button, transport),
        ("readout section", run.build_readout_section, run._compartment_substance_text, readouts),
    )

    for name, build, witness, widgets in cases:
        placed = widgets[-1].parentWidget()
        shown = tuple(widget for widget in widgets if widget.isVisible())

        assert witness in shown, f"the {name} is off screen before the second call"
        assert all(page.isAncestorOf(widget) for widget in widgets), f"the {name} is off the page"

        again = build()
        _settle(application)

        assert all(widget.isVisible() for widget in shown), f"a second call hid the {name}"
        assert all(page.isAncestorOf(widget) for widget in widgets), f"the {name} left the page"
        assert again is placed, f"a second call built a new {name}"


def test_spare_height_goes_to_the_plots_and_not_to_the_readouts(application: QApplication) -> None:
    """The unconditional region keeps its own height, and the Areas take the rest.

    At the fixed test size, the Areas' least heights add up to more than the
    room between the region and the disclaimer. So the Areas are at their least
    height and the page scrolls by the difference. Since `PL-CBYS`, the page
    grows past its window only where the window is too small for those least
    heights, and a View taller than its Area scrolls inside the Area.

    Once the window is tall enough for the page to stop scrolling, every extra
    pixel of height makes the Areas taller, while the region that holds the
    readouts keeps its height. The test measures the readout section inside the
    region, where the section has been since `PL-NWTM`. The setting controls
    have been a View in an Area since `PL-2KXB`, so they take their share of
    the Areas' height.
    """

    controller = SimulationController()
    view = _shown_view(application, controller)
    chart_row = view.layout_container
    readout_section = view.unconditional_region
    scroll, _ = _middle_of(view)
    bar = scroll.verticalScrollBar()

    assert abs(readout_section.height() - readout_section.sizeHint().height()) <= 2
    assert chart_row.height() == chart_row.minimumSizeHint().height()

    settled_chart_row_height = chart_row.height()
    spare = 400
    hidden = bar.maximum()
    view.resize(_WINDOW_WIDTH_PX, view.height() + hidden + spare)
    application.processEvents()

    assert bar.maximum() == 0
    assert abs(readout_section.height() - readout_section.sizeHint().height()) <= 2
    assert chart_row.height() >= settled_chart_row_height + spare - 2

    view.resize(_WINDOW_WIDTH_PX, _WINDOW_HEIGHT_PX)
    application.processEvents()


def test_the_page_takes_the_height_the_areas_ask_for_after_the_views_draw(
    application: QApplication,
) -> None:
    """The Areas are as tall as their size hint straight after the first frame (`PL-PHPZ`).

    The setting controls sit in an Area above the charts. They build each
    run's dials on their first frame, which changes the Areas' size hint.
    Before the fix, the page kept the hint that it read before that frame. So
    after the frame the Areas were 62 px shorter than their hint, and 45 px
    taller once the event loop had run. At the test size the window is too
    small for the Areas' least heights, so since `PL-CBYS` the height they ask
    for is their own least height, not a height that the page worked out.
    """

    view = _shown_view(application, SimulationController())
    areas = view.layout_container

    assert areas.height() == areas.minimumSizeHint().height()
    application.processEvents()
    assert areas.height() == areas.minimumSizeHint().height()


_COMMON_SCREENS_PX = ((1366, 768), (1920, 1080))
"""A laptop screen and a desktop screen, the two sizes `PL-CBYS` measured."""


#: How far the run in `_shipped_view_at` has advanced.
_SHIPPED_RUN_S: Final = 300

#: The supported run length that `_a_run_at_the_supported_run_length` shortens
#: the model to, so that `_shipped_view_at`'s own run stops exactly there.
_SHORTENED_RUN_STEPS: Final = _SHIPPED_RUN_S // SIMULATION_STEP_S


def _shipped_view_at(
    application: QApplication,
    workspace: str,
    width_px: int,
    height_px: int,
    *,
    branched: bool = False,
) -> SimulationView:
    """A dashboard over the shipped Workspaces, on `workspace`, at 300 s of one run.

    With `branched`, a branch is taken at 60 s in the Default Workspace,
    which shows the branch control, before the switch to `workspace`. The
    dashboard draws a frame again after the switch, as its render timer
    would, so the Views that the switch built show the runs.
    """

    from anesthesia_sim.layout.shipped import shipped_workspaces

    case = _branched_case()
    case.trunk.start()
    _advance(case.trunk, _SHIPPED_RUN_S)
    _delete_shown_views(application)
    view = SimulationView((case.trunk,), case=case, workspaces=shipped_workspaces())
    _SHOWN_VIEWS.append(view)
    view.resize(width_px, height_px)
    view.show()
    application.processEvents()
    view.present(False)

    if branched:
        _take_fork(view, 60.0)
        _settle(application)
        assert len(view.runs) == 2

    view.tab_strip.activate(view.workspaces.position_of(WorkspaceName(workspace)))
    _settle(application)
    view.present(False)
    _settle(application)

    # A test named for a screen size must run at that size, or at the
    # window's least size where it asks for less. A platform can make a
    # window larger than both: under macOS's own platform, a window asked for
    # at 1366 by 420 came out 431 px tall, though its least height was 319 px
    # (`PL-2Y1L`).
    least = view.minimumSize()
    expected = (max(width_px, least.width()), max(height_px, least.height()))
    assert (view.width(), view.height()) == expected, (
        f"the window is {view.width()} by {view.height()}, not {expected[0]} by {expected[1]}"
    )

    return view


class _NarrowPaints(QObject):
    """Record each paint of a View that is narrower than its least width when it paints."""

    def __init__(self) -> None:
        super().__init__()
        self.view: SimulationView | None = None
        self.narrow: list[tuple[str, int, int]] = []
        self.paints = 0

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() != QEvent.Type.Paint or self.view is None:
            return False

        areas = self.view.layout_container

        for area in areas.model.areas():
            frame = areas.frame(area.id)
            content = frame.content

            if isinstance(watched, QWidget) and (
                watched is content or content.isAncestorOf(watched)
            ):
                self.paints += 1
                least = content.minimumSizeHint().width()
                # The user sees the narrower of the View and the Area's window
                # onto it: a View wider than its window is cut off at the edge.
                seen = content.width()

                if frame.view_scroll is not None:
                    seen = min(seen, frame.view_scroll.viewport().width())

                if seen < least:
                    self.narrow.append((area.view, seen, least))

        return False


def _shipped_workspace_names() -> tuple[str, ...]:
    from anesthesia_sim.layout.shipped import shipped_workspaces

    return tuple(str(workspace.name) for workspace in shipped_workspaces().workspaces)


@pytest.mark.parametrize(("width_px", "height_px"), _COMMON_SCREENS_PX)
@pytest.mark.parametrize("workspace", _shipped_workspace_names())
def test_no_shipped_workspace_scrolls_the_page(
    application: QApplication, workspace: str, width_px: int, height_px: int
) -> None:
    """`PL-CBYS`: on a laptop or a desktop screen, the Areas fit above the disclaimer.

    Before the change the page grew to hold every View's content. At 1366 by
    768 the Induction Workspace's page scrolled 832 px, and its wash-in chart
    opened below the fold. Now a View that needs more room than its Area
    scrolls inside the Area, so the page itself never scrolls at these sizes.
    No View scrolls sideways either, because an Area's least width comes from
    its View's content.
    """

    view = _shipped_view_at(application, workspace, width_px, height_px)
    page, _ = _middle_of(view)
    areas = view.layout_container

    assert page.verticalScrollBar().maximum() == 0
    assert page.horizontalScrollBar().maximum() == 0

    for area in areas.model.areas():
        frame = areas.frame(area.id)
        assert frame.view_scroll is not None, f"Area {area.id} ({area.view}) shows a notice"
        assert frame.content.isVisible(), f"Area {area.id} ({area.view}) hides its View"
        assert frame.view_scroll.horizontalScrollBar().maximum() == 0, (
            f"the {area.view} View scrolls sideways in its Area"
        )
        least = frame.content.minimumSizeHint().width()
        seen = min(frame.content.width(), frame.view_scroll.viewport().width())
        assert seen >= least, (
            f"the {area.view} View is shown {seen} px wide, narrower than "
            f"its least width of {least} px"
        )


def _stacked_least_px(view: SimulationView, node: Node) -> int:
    """The least height of `node`'s Areas, added up from each Area frame's least height.

    A column holds its children one above the next, with a border between
    each two, and a row holds them side by side, so it is as tall as its
    tallest child. The sum reads each frame's own least height, and not the
    least height the Areas report to the page, so it checks that report.
    """

    if isinstance(node, Area):
        return view.layout_container.frame(node.id).minimumHeight()

    heights = [_stacked_least_px(view, child) for child in node.children]

    if node.orientation is Orientation.COLUMN:
        return sum(heights) + AREA_HANDLE_WIDTH * (len(heights) - 1)

    return max(heights)


@pytest.mark.parametrize("branched", [True, False], ids=["two runs", "one run"])
@pytest.mark.parametrize("workspace", _shipped_workspace_names())
def test_a_page_that_scrolls_grows_only_by_what_the_areas_lack(
    application: QApplication, workspace: str, branched: bool
) -> None:
    """`PL-5J1X`: where the Areas need more height than the window has, the page grows by that much.

    At 1366 by 768 with a branch open, the region above the Areas shows two
    runs and the Parameters View shows two rows of dials, so the Areas'
    least height is more than the room the window leaves them, and the page
    scrolls. The Areas must then be held at their least height, and the page
    must scroll by what that height lacks. A page that grew further would put
    more of the plot below the window's edge for nothing. With one run, the
    Areas fit, and the page must not scroll at all.

    The room is the page's height less the Workspace tab strip and the middle
    layout's margins and spacing, each read from its own widget rather than
    from the drawn height of the Areas. So height given to the middle outside
    the Areas also fails the test. Each Area's least height is the height its
    View needs as the layout measures it, at the width the Area is drawn (`PL-744F`).
    """

    view = _shipped_view_at(application, workspace, 1366, 768, branched=branched)
    page, middle = _middle_of(view)
    areas = view.layout_container
    least_px = _stacked_least_px(view, areas.model.windows[MAIN_WINDOW].tree)
    column = middle.layout()
    assert column is not None
    tabs = view.findChild(WorkspaceTabs)
    assert tabs is not None
    margins = column.contentsMargins()
    around_px = (
        tabs.sizeHint().height()
        + margins.top()
        + margins.bottom()
        + column.spacing() * (column.count() - 1)
    )
    room_px = page.viewport().height() - around_px

    if branched:
        assert least_px > room_px, "the case under test does not scroll"
    else:
        assert least_px <= room_px, "the case under test does not fit"

    assert areas.height() == max(least_px, room_px)
    assert page.verticalScrollBar().maximum() == max(0, least_px - room_px)


@pytest.mark.parametrize("workspace", ["Induction", "Maintenance"])
def test_a_whole_view_is_held_at_the_height_it_needs_at_the_width_it_is_drawn(
    application: QApplication, workspace: str
) -> None:
    """`PL-744F`: the Parameters Area is as tall as its dials need at its drawn width.

    In Induction and Maintenance at 1366 by 768 with a branch open, the page
    scrolls, so the Parameters Area is held at its least height. Its View
    never scrolls up and down, and its wrapped labels take fewer lines at a
    wider width. The height is measured at the Area's drawn width less the
    room a scroll bar takes, so that the View fits whether or not Qt has
    shown the bar, and the bar is then never needed. In Induction the Area
    was held at the height measured at its least width, 30 px more than this,
    and the page scrolled 30 px further for nothing. In Maintenance the
    labels wrap the same at both widths, so the height is unchanged. The
    expected height is the View's own layout's least height at that width,
    worked out here from Qt rather than read from the layout under test.
    """

    view = _shipped_view_at(application, workspace, 1366, 768, branched=True)
    areas = view.layout_container
    (area,) = [area for area in areas.model.areas() if area.view == PARAMETER_CONTROLS]
    frame = areas.frame(area.id)
    scroll = frame.view_scroll
    assert scroll is not None
    content = frame.content
    layout = content.layout()
    assert layout is not None and layout.hasHeightForWidth()
    width_px = scroll.viewport().width() - scroll.verticalScrollBar().sizeHint().width()
    content_px = max(
        content.minimumSizeHint().height(),
        layout.totalMinimumHeightForWidth(max(width_px, content.minimumSizeHint().width())),
        REGISTERED[PARAMETER_CONTROLS].minimum.height_px,
    )
    header_px = frame.height() - scroll.height()

    assert scroll.verticalScrollBar().maximum() == 0
    assert frame.height() == header_px + content_px


def test_a_frame_that_changes_no_need_does_not_lay_the_areas_out_again(
    application: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`PL-744F`: where the narrowed needs were refused, a later frame leaves the Areas alone.

    The layout keeps the needs measured at each Area's drawn width only when
    laying the Areas out with them keeps every width. The test makes it refuse
    them every time, by having the width comparison never match. A frame that
    changes nothing must then not lay the Areas out again. A check that
    compared the needs at the drawn widths with the needs the refused layout
    kept found them unequal on every frame, so every tick of the run laid out
    the whole page again.
    """

    view = _shipped_view_at(application, "Induction", 1366, 768, branched=True)
    areas = view.layout_container
    monkeypatch.setattr(area_layout, "_widths", lambda fit: {AreaId(1): id(fit)})
    # A resize lays the Areas out again, now with the narrowed needs refused.
    view.resize(1370, 768)
    _settle(application)
    view.present(False)
    _settle(application)
    settles: list[object] = []
    original = area_layout.AreaLayout._settle

    def counted(self: area_layout.AreaLayout, kept: object) -> None:
        settles.append(kept)
        original(self, kept)  # type: ignore[arg-type]

    monkeypatch.setattr(area_layout.AreaLayout, "_settle", counted)

    for _ in range(3):
        view.present(False)
        _settle(application)

    assert areas.isVisible()
    assert settles == []


@pytest.mark.parametrize("height_px", range(1000, 1037, 4))
def test_a_layout_drawn_again_keeps_its_sizes_where_the_page_scroll_bar_comes_and_goes(
    application: QApplication, height_px: int
) -> None:
    """`PL-744F`: a second frame draws every Area where the first one did.

    A whole View's need is measured at the width its Area is drawn. The page's
    scroll bar takes width from the Areas when it appears, so a need that fed
    back through it could give a different layout on each frame. Induction
    with a branch open at 1366 px wide needs about 1,020 px of window height
    for the page not to scroll, in both of the fonts the tests are drawn in,
    since the parameter controls moved beside the chart (`PL-YS8M`). So these
    heights put the window on both sides of the height at which the scroll bar
    comes and goes.
    """

    view = _shipped_view_at(application, "Induction", 1366, height_px, branched=True)
    areas = view.layout_container

    def drawn() -> list[tuple[int, int, int, int]]:
        return [areas.frame(area.id).geometry().getRect() for area in areas.model.areas()]

    first = drawn()
    view.present(False)
    application.processEvents()

    assert drawn() == first


@pytest.mark.parametrize(("width_px", "height_px"), _COMMON_SCREENS_PX)
@pytest.mark.parametrize("workspace", _shipped_workspace_names())
def test_no_view_paints_narrower_than_its_least_width_after_a_workspace_switch(
    application: QApplication, workspace: str, width_px: int, height_px: int
) -> None:
    """`PL-2NNM`: a View is never drawn squeezed while the Areas settle after a switch.

    A View's least width can grow when its first frame is drawn, as the
    compartment schematic's does, and the Areas then settle again. Until they
    have, the View is narrower than its least width. At 1366 by 768 the
    schematic in Maintenance is 663 px wide against a least width of 706 px
    for one pass of the event loop after the switch. A View drawn at such a
    width cuts off or overlaps what it shows, and so does an Area whose window
    onto the View is narrower than the View. The test records every paint of
    every View from the switch until the dashboard has settled after its next
    frame, and compares the narrower of the two widths with the least width.
    The scroll bar that the test above reads is checked only once the
    dashboard has settled.
    """

    view = _shipped_view_at(application, "Default", width_px, height_px)
    watch = _NarrowPaints()
    watch.view = view
    application.installEventFilter(watch)

    try:
        view.tab_strip.activate(view.workspaces.position_of(WorkspaceName(workspace)))
        _settle(application)
        view.present(False)
        _settle(application)
    finally:
        application.removeEventFilter(watch)

    # Paints were seen, or the test shows nothing about them.
    assert watch.paints > 0
    assert watch.narrow == [], watch.narrow[:5]


def test_a_view_taller_than_its_area_scrolls_inside_the_area(application: QApplication) -> None:
    """`PL-CBYS`: a compartment schematic taller than its Area is shown by scrolling the Area.

    In the Maintenance Workspace at 1920 by 1080, with a branch open, the
    schematic shows one drawing for each run, and the two are taller than its
    Area. The View stays shown, with no notice in its place, and its Area's
    scroll bar covers the height the View does not get. The concentration plot
    is wholly on screen in its own Area. At 1366 by 768 the Area is too short
    to show one row of containers whole, so it shows its too-small notice
    there instead (`PL-GWTR`).
    """

    view = _shipped_view_at(application, "Maintenance", 1920, 1080, branched=True)
    areas = view.layout_container
    (schematic,) = (area for area in areas.model.areas() if area.view == COMPARTMENT_SCHEMATIC)
    frame = areas.frame(schematic.id)
    scroll = frame.view_scroll

    assert scroll is not None
    assert frame.content.isVisible()
    bar = scroll.verticalScrollBar()
    assert bar.maximum() > 0
    assert bar.maximum() == frame.content.height() - scroll.viewport().height()

    chart = _concentration(view).chart
    around = [area for area in view.findChildren(QScrollArea) if area.isAncestorOf(chart)]
    assert len(around) == 2, "the plot is not in its Area's scroll and the page's"

    for area in around:
        top = chart.mapTo(area.viewport(), QPoint(0, 0)).y()
        assert 0 <= top, f"the plot's top is {-top} px above a scroll box"
        assert top + chart.height() <= area.viewport().height(), "the plot runs below a scroll box"


#: What each Workspace named for a task must show whole with one run (`PL-D5J4`,
#: `PL-YS8M`). The wash-in curve is Induction's lesson. Maintenance's is the
#: schematic's containers with their labels and the share bar under each label
#: (`PL-PR1W`, `PL-8PL4`), all drawn by one canvas, and the line that says what
#: the shares are of, without which a share reads as a share of the agent in the
#: patient alone. The bookmark editor sits in the Bookmarks View since
#: `PL-CHX0`, and it scrolls inside its Area.
_LESSONS: dict[str, frozenset[str]] = {
    "Induction": frozenset({"wash-in plot"}),
    "Maintenance": frozenset({"containers and shares", "share caption"}),
}

#: The window sizes at which each Workspace shows its lesson whole with one
#: run. Induction's wash-in plot scrolls inside its Area at 1366 by 768 and at
#: 1536 by 864, so those sizes are left out for it (`PL-YS8M`).
_LESSON_WHOLE_SCREENS_PX: tuple[tuple[str, int, int], ...] = (
    ("Induction", 1440, 900),
    ("Induction", 1920, 1080),
    ("Maintenance", 1366, 768),
    ("Maintenance", 1440, 900),
    ("Maintenance", 1536, 864),
    ("Maintenance", 1920, 1080),
)


def _lesson_widgets(view: SimulationView) -> dict[str, QWidget]:
    """The shown wash-in plot, schematic canvas and share caption, by name."""

    from anesthesia_sim.app.qt_schematic import RunSchematic

    found: dict[str, QWidget] = {}

    for wash_in in view.findChildren(WashInView):
        if wash_in.isVisible():
            found["wash-in plot"] = wash_in.chart

    for schematic in view.findChildren(RunSchematic):
        if schematic.isVisible():
            found["containers and shares"] = schematic.canvas
            found["share caption"] = schematic.share_text

    return found


#: The window sizes at which the run's banner, shown for a refused setting or
#: a halted run, takes enough height from the Areas that the lesson scrolls
#: inside its Area (`PL-11K6`, `PL-95TL`). `docs/INTERFACE.md`'s paragraph
#: "The run's notice banner takes its height from the Areas while it shows"
#: says why. The test below fails if the halted run's banner, the taller of
#: the two, comes to leave the lesson whole at one of these sizes, so that the
#: list and the document stay true. It fails as well if the refused setting's
#: banner leaves the Maintenance lesson whole. Whether that banner moves the
#: Induction lesson at 1440 by 900 depends on the font (`PL-2Y1L`).
_BANNER_SCROLLS_THE_LESSON_PX: frozenset[tuple[str, int, int]] = frozenset(
    {("Induction", 1440, 900), ("Maintenance", 1366, 768)}
)

#: What each banner says first, so a test can tell that it shows the banner it
#: is about.
_BANNER_OPENINGS = {"refused setting": "Setting refused", "halted run": "Simulation stopped"}

#: Each banner, as a test parameter. A refused setting is typed and then left
#: through `_leave_the_box`, so neither banner depends on which window the
#: platform has made active (`PL-R4W9`).
_BANNERS = ("halted run", "refused setting")


def _the_flow_box(view: SimulationView) -> ParameterSlider:
    """The shown fresh gas flow card."""

    (flow,) = (
        card
        for card in view.findChildren(ParameterSlider)
        if card.isVisible() and card.name_label.text() == "Fresh gas flow"
    )

    return flow


def _leave_the_flow_box(application: QApplication, card: ParameterSlider) -> None:
    """Leave the box as `_leave_the_box` does, and let the page settle."""

    _leave_the_box(card)
    _settle(application)


def _refuse_a_typed_flow(application: QApplication, view: SimulationView) -> None:
    """Type "6,5" in the flow box and leave it, which the box refuses."""

    flow = _the_flow_box(view)
    flow.open_entry()
    _settle(application)
    flow.entry.setText("6,5")
    _leave_the_flow_box(application, flow)


def _halt_the_run(
    application: QApplication, view: SimulationView, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Halt the shown run on the failure the core raises for a broken step.

    The banner then names the failure, and the line under it offers the
    details (`FailureDetails`).
    """

    run = view.runs[0]
    error = _real_step_failure()

    def advance() -> None:
        raise error

    monkeypatch.setattr(run.controller, "advance", advance)
    _steps(run, 1)
    _settle(application)


def _show_the_banner(
    application: QApplication, view: SimulationView, banner: str, monkeypatch: pytest.MonkeyPatch
) -> QWidget:
    """Show the run's banner of kind `banner`, a key of `_BANNER_OPENINGS`, and return it."""

    if banner == "refused setting":
        _refuse_a_typed_flow(application, view)
    else:
        _halt_the_run(application, view, monkeypatch)

    view.present(False)
    _settle(application)
    shown = view.runs[0].build_notice()

    assert shown.isVisible()
    assert view.runs[0]._notice_text.notice().startswith(_BANNER_OPENINGS[banner])

    return shown


def _lesson_scroll(view: SimulationView, lesson: dict[str, QWidget]) -> QScrollArea:
    """Return the scroll box of the Area that holds the lesson's widgets."""

    (scroll,) = {
        box
        for widget in lesson.values()
        for box in view.findChildren(area_layout.ViewScroll)
        if box.isAncestorOf(widget)
    }

    return scroll


def _scrolled_to_the_lesson(
    application: QApplication, view: SimulationView, lesson: dict[str, QWidget]
) -> int:
    """Scroll the lesson's Area down until its widgets' feet are in view, and return by how far."""

    scroll = _lesson_scroll(view, lesson)
    below = max(
        widget.mapTo(scroll.viewport(), QPoint(0, 0)).y()
        + widget.height()
        - scroll.viewport().height()
        for widget in lesson.values()
    )
    bar = scroll.verticalScrollBar()
    bar.setValue(bar.value() + below)
    _settle(application)

    return below


@dataclass(frozen=True)
class _PageState:
    """One state the page can be showing, with the dashboard that reaches it.

    Attributes:
        walk: Puts the page into the state and yields a plain description of
            each state it reaches. It yields more than once where the page
            holds several of one kind of state, such as the box that every
            setting card has.
        branched: Whether the dashboard shows a second run.
        at_the_supported_run_length: Whether the run has stopped at the
            supported run length. A run reaches it only if the length is
            shortened before the run advances, so this state needs its own
            dashboard rather than a change to one already built.
    """

    walk: Callable[[QApplication, SimulationView, pytest.MonkeyPatch], Iterator[str]]
    branched: bool = False
    at_the_supported_run_length: bool = False


def _shown_cards(view: SimulationView) -> list[ParameterSlider]:
    """Every setting card the page is showing."""

    return [card for card in view.findChildren(ParameterSlider) if card.isVisible()]


def _nothing_else_shown(
    application: QApplication, view: SimulationView, monkeypatch: pytest.MonkeyPatch
) -> Iterator[str]:
    """One run that is advancing, with no banner, no note and no open box."""

    yield "nothing else shown"


def _each_setting_box_open(
    application: QApplication, view: SimulationView, monkeypatch: pytest.MonkeyPatch
) -> Iterator[str]:
    """Each shown card's box, opened in turn. The box takes its slider's place."""

    for card in _shown_cards(view):
        card.open_entry()
        _settle(application)
        view.present(False)
        _settle(application)

        yield f"the {card.name_label.text()} box open"

        QTest.keyClick(card.entry, Qt.Key.Key_Escape)
        _settle(application)


def _each_refused_typed_value(
    application: QApplication, view: SimulationView, monkeypatch: pytest.MonkeyPatch
) -> Iterator[str]:
    """Each shown card's box given "6,5" and a Return, which raises the card's note."""

    for card in _shown_cards(view):
        card.open_entry()
        _settle(application)
        card.entry.setText("6,5")
        QTest.keyClick(card.entry, Qt.Key.Key_Return)
        _settle(application)
        view.present(False)
        _settle(application)

        assert card.entry_note.isVisible()

        yield f"the {card.name_label.text()} note showing"

        QTest.keyClick(card.entry, Qt.Key.Key_Escape)
        _settle(application)


def _a_refused_setting(
    application: QApplication, view: SimulationView, monkeypatch: pytest.MonkeyPatch
) -> Iterator[str]:
    """A flow left in its box that the box refuses, which the run's banner reports."""

    _refuse_a_typed_flow(application, view)
    view.present(False)
    _settle(application)

    assert view.runs[0].build_notice().isVisible()

    yield "a refused setting in the banner"


def _the_longest_refused_text(
    application: QApplication, view: SimulationView, monkeypatch: pytest.MonkeyPatch
) -> Iterator[str]:
    """The flow box left holding the longest text it takes, which it refuses.

    The banner and the note both quote the box's text, and digits give the
    longest quotation of that many characters, because a run of them has no
    space to break at (`PL-YXBZ`).
    """

    flow = _the_flow_box(view)
    flow.open_entry()
    _settle(application)
    flow.entry.setText("1" * TYPED_SETTING_MOST_CHARACTERS)
    _leave_the_flow_box(application, flow)
    view.present(False)
    _settle(application)

    assert view.runs[0].build_notice().isVisible()

    yield "the longest text the box takes, refused in the banner"


def _a_run_at_the_supported_run_length(
    application: QApplication, view: SimulationView, monkeypatch: pytest.MonkeyPatch
) -> Iterator[str]:
    """A run stopped where the model's supported run length ends."""

    assert view.runs[0].controller.has_reached_supported_limit is True
    assert view.runs[0].build_notice().isVisible()

    yield "a run stopped at the supported run length"


def _a_halt_of_kind(kind: FailureKind) -> Callable[..., Iterator[str]]:
    """Return a walk that halts the run with a failure of `kind`.

    The banner's words for a halt come from the kind alone
    (`dashboard_frame.FAILURE_CAUSE_TEXTS`) and never from the exception's own
    message, which the details under the banner give. So a halt of each kind is
    a state of its own, and the exception only has to be one that
    `failures.failure_kind` reads as that kind.
    """

    def walk(
        application: QApplication, view: SimulationView, monkeypatch: pytest.MonkeyPatch
    ) -> Iterator[str]:
        if kind is FailureKind.ACCOUNTING:
            _reject_the_next_accounting_check(monkeypatch)
            _steps(view.runs[0], 1)
        else:
            error = _HALTING_ERRORS[kind]()
            assert failure_kind(error) is kind

            def advance() -> None:
                raise error

            monkeypatch.setattr(view.runs[0].controller, "advance", advance)
            _steps(view.runs[0], 1)

        _settle(application)
        view.present(False)
        _settle(application)

        assert view.runs[0].controller.has_failed is True
        assert view.runs[0].build_notice().isVisible()

        yield f"a halt of the {kind.value} kind, with its details closed"

    return walk


#: One exception for each kind of failure that the simulator tells apart,
#: other than the accounting check, which `_reject_the_next_accounting_check`
#: makes fail through the core's own guard. The numerical kind takes the
#: exception the core itself raises. The others are built here, because the
#: situations that raise them cannot be reached from any supported setting,
#: and the banner reads only the kind.
_HALTING_ERRORS: Final[Mapping[FailureKind, Callable[[], BaseException]]] = MappingProxyType(
    {
        FailureKind.NUMERICAL: _real_step_failure,
        FailureKind.CONFIGURATION: lambda: SimulationConfigurationError(
            "one part of the simulator gave another a value it does not accept"
        ),
        FailureKind.EXECUTION: lambda: SimulationExecutionError(
            "the run cannot be continued safely"
        ),
        FailureKind.UNEXPECTED: lambda: TypeError(
            "an error the simulator does not raise on purpose"
        ),
    }
)

#: Each state the page can be showing, from the types that decide what it
#: shows: the three stopped states a `RunStatus` can hold, with a failure of
#: each `FailureKind`; each refusal that `dashboard_frame.notice` reports in
#: the run's banner; the note a refused typed value raises over the window; an
#: open setting box; the longest text a refusal can quote; and one or two
#: runs. A new member of `FailureKind` is a new state here without anybody
#: writing a test for it. `_ONE_STATE_SCENARIOS` in
#: `tests/integration/simulation_view/test_simulation_view_run_stops_itself.py`
#: lists the paths a run takes to a stopped state, to check that every value
#: on screen describes one step. This list is of what the page is showing, to
#: check the room it leaves the Workspace's lesson, so the two lists answer
#: different questions. A halt whose details the user has opened is left out,
#: because which sizes then show the lesson whole depends on the font, and
#: `test_a_halted_run_s_open_details_move_each_lesson_no_further_than_the_banner_s_height`
#: checks that state in a way that does not depend on the font.
_PAGE_STATES: Final[Mapping[str, _PageState]] = MappingProxyType(
    {
        "nothing else shown": _PageState(_nothing_else_shown),
        "a setting box open": _PageState(_each_setting_box_open),
        "a refused typed value": _PageState(_each_refused_typed_value),
        "a refused setting": _PageState(_a_refused_setting),
        "the longest refused text": _PageState(_the_longest_refused_text),
        "the supported run length": _PageState(
            _a_run_at_the_supported_run_length, at_the_supported_run_length=True
        ),
        "two runs": _PageState(_nothing_else_shown, branched=True),
    }
    | {
        f"a halt of the {kind.value} kind": _PageState(_a_halt_of_kind(kind))
        for kind in FailureKind
    }
)


#: How much of a Workspace's lesson the user can see, worst last. Each state
#: below is read from the page as one of these, and must come out no worse
#: than `_LESSON_LOSES_ROOM` allows it to, so the same state coming out better
#: in another font always passes. An Area that shows its too-small notice is
#: counted as better than one that shows the lesson cut, because a container
#: or a share bar shown without the caption that says what the shares are of
#: could be misread, which is why the schematic's Area shows the notice
#: instead (`PL-GWTR`, `PL-8PL4`).
_WHOLE: Final = "whole on screen"
_SCROLLS: Final = "whole once its Area is scrolled"
_NOT_SHOWN: Final = "not shown, with its Area's too-small notice in its place"
_TALLER_THAN_ITS_AREA: Final = "taller than its Area's view, so whole at no scroll position"
_REACH: Final = (_WHOLE, _SCROLLS, _NOT_SHOWN, _TALLER_THAN_ITS_AREA)

#: The worst the user may have to do to see a Workspace's lesson, for each
#: state in which the page's own content takes the lesson's room at a window
#: size. `docs/INTERFACE.md` § "Values that must stay reachable" records each
#: of these. A state that is not written here must show the lesson whole, so a
#: state that comes to take the lesson's room fails the test below until the
#: loss has been measured and written both here and in that document. The
#: measurements of 2026-12-24 are in `PL-C5TS`.
_LESSON_LOSES_ROOM: Final[Mapping[tuple[str, str, int, int], str]] = MappingProxyType(
    {
        ("a refused setting", "Induction", 1440, 900): _SCROLLS,
        ("a refused setting", "Maintenance", 1366, 768): _SCROLLS,
        ("the longest refused text", "Induction", 1440, 900): _SCROLLS,
        ("the longest refused text", "Maintenance", 1366, 768): _SCROLLS,
        # macOS draws the three lines of this banner taller than either Linux
        # font does, so on a Mac it costs the Induction lesson 19 px more than
        # it has, and leaves the Maintenance Area too short for the schematic,
        # which then shows its too-small notice (measured on the macOS runner,
        # 2026-12-24).
        ("the supported run length", "Induction", 1440, 900): _SCROLLS,
        ("the supported run length", "Maintenance", 1366, 768): _NOT_SHOWN,
        ("two runs", "Induction", 1440, 900): _TALLER_THAN_ITS_AREA,
        ("two runs", "Induction", 1920, 1080): _SCROLLS,
        ("two runs", "Maintenance", 1366, 768): _NOT_SHOWN,
        ("two runs", "Maintenance", 1440, 900): _TALLER_THAN_ITS_AREA,
        ("two runs", "Maintenance", 1536, 864): _NOT_SHOWN,
        ("two runs", "Maintenance", 1920, 1080): _SCROLLS,
    }
    | {
        (f"a halt of the {kind.value} kind", workspace, width_px, height_px): _SCROLLS
        for kind in FailureKind
        for workspace, width_px, height_px in _BANNER_SCROLLS_THE_LESSON_PX
    }
)


def _notes_over_the_window(view: SimulationView) -> list[EntryNote]:
    """Every note that is drawn over the window's other widgets."""

    return [note for note in view.findChildren(EntryNote) if note.isVisible()]


def _every_lesson_widget(view: SimulationView) -> list[tuple[str, QWidget]]:
    """Each shown widget of a Workspace's lesson, named, once for every run that draws one.

    `_lesson_widgets` keys its result by name, so with two runs it keeps only
    the last of each kind. Every run's lesson has to be measured, because a
    state that leaves the first run's plot cut and the second run's whole is
    the same loss to the user.
    """

    from anesthesia_sim.app.qt_schematic import RunSchematic

    found = [
        ("wash-in plot", wash_in.chart)
        for wash_in in view.findChildren(WashInView)
        if wash_in.isVisible()
    ]
    found += [
        (name, widget)
        for schematic in view.findChildren(RunSchematic)
        if schematic.isVisible()
        for name, widget in (
            ("containers and shares", schematic.canvas),
            ("share caption", schematic.share_text),
        )
    ]

    return found


def _reach_in_one_area(
    application: QApplication, view: SimulationView, lesson: dict[str, QWidget]
) -> tuple[str, int]:
    """How much of one Area's part of the lesson the user can see, and how far it falls short.

    The scroll this takes to find out is undone before it returns, so the
    state the walk reaches next starts where this one left the page.

    Args:
        application: The running application.
        view: The dashboard.
        lesson: The lesson's widgets in one Area, by name.

    Returns:
        One of `_WHOLE`, `_SCROLLS` and `_TALLER_THAN_ITS_AREA`, and how far
        below the Area's view the lesson's foot sits, which is 0 where the
        lesson is whole.
    """

    if all(_wholly_in_view(view, widget) for widget in lesson.values()):
        return _WHOLE, 0

    bar = _lesson_scroll(view, lesson).verticalScrollBar()
    held = bar.value()
    below = _scrolled_to_the_lesson(application, view, lesson)
    whole = all(_wholly_in_view(view, widget) for widget in lesson.values())
    bar.setValue(held)
    _settle(application)

    return (_SCROLLS if whole else _TALLER_THAN_ITS_AREA), below


def _lesson_reach(
    application: QApplication, view: SimulationView, workspace: str
) -> tuple[str, int]:
    """How much of `workspace`'s lesson the user can see, over every widget that draws it.

    The lesson's widgets are grouped by the Area that holds them, and each
    Area is read on its own, because each has its own scroll. The outcome
    returned is the worst of them, since a state that leaves one of them out of
    reach is that much of the lesson the user cannot see. With two runs
    compared, Induction draws both runs in one wash-in plot, and Maintenance
    draws a schematic for each run in one Area (measured 2026-12-24), so this
    reads four widgets there and two in Induction. Where no widget of the
    lesson is shown at all, the Area shows its too-small notice in place of the
    View, and the outcome is `_NOT_SHOWN`.

    Args:
        application: The running application.
        view: The dashboard.
        workspace: The Workspace the dashboard is showing.

    Returns:
        One of `_REACH`, and how far below its Area's view the furthest
        lesson's foot sits.
    """

    found = _every_lesson_widget(view)
    by_area: dict[int, dict[str, QWidget]] = {}

    for name, widget in found:
        box = _lesson_scroll(view, {name: widget})
        by_area.setdefault(id(box), {})[name] = widget

    if not by_area:
        return _NOT_SHOWN, 0

    assert {name for name, _ in found} == _LESSONS[workspace], (
        f"part of {workspace}'s lesson is missing: {sorted(name for name, _ in found)}"
    )

    worst = _WHOLE
    furthest = 0

    for lesson in by_area.values():
        reach, below = _reach_in_one_area(application, view, lesson)
        furthest = max(furthest, below)

        if _REACH.index(reach) > _REACH.index(worst):
            worst = reach

    return worst, furthest


def _the_too_small_notices(view: SimulationView) -> list[str]:
    """The title of each notice that an Area is showing in place of its View."""

    return [
        frame.too_small_notice.title_label.text()
        for frame in view.findChildren(area_layout.AreaFrame)
        if frame.too_small_notice is not None and frame.too_small_notice.isVisible()
    ]


@pytest.mark.parametrize("state_name", list(_PAGE_STATES))
@pytest.mark.parametrize(("workspace", "width_px", "height_px"), _LESSON_WHOLE_SCREENS_PX)
def test_each_shipped_workspace_keeps_its_lesson_in_view_in_every_page_state(
    application: QApplication,
    monkeypatch: pytest.MonkeyPatch,
    workspace: str,
    width_px: int,
    height_px: int,
    state_name: str,
) -> None:
    """`PL-C5TS`: a Workspace's lesson keeps its room whatever else the page is showing.

    A Workspace named for a task gets the height that the rest of the page
    leaves it, and the rest of the page grows with what it shows. Four defects
    between `PL-2DMD` and `PL-YXBZ` each found one more state in which a
    lesson lost its room, and each was closed by a test of that one state.
    This test walks `_PAGE_STATES` instead, which the types that decide what
    the page shows give it, so a new state is a new entry in that list rather
    than a test somebody has to think of.

    In every state the lesson must be whole on screen, and no note drawn over
    the window may cover it, unless `_LESSON_LOSES_ROOM` records that state as
    one where the page's own content takes the room. Then the lesson must be
    no harder to reach than that record allows: brought whole into view by
    scrolling its own Area, shown in part in an Area shorter than itself, or
    left out with the Area's too-small notice in its place.
    `test_the_run_s_banner_moves_each_lesson_no_further_than_its_own_height`
    holds the banner to its own height where the lesson scrolls, and
    `test_a_halted_run_s_open_details_move_each_lesson_no_further_than_the_banner_s_height`
    checks what the too-small notice says while a halt's details are open.
    """

    state = _PAGE_STATES[state_name]

    if state.at_the_supported_run_length:
        monkeypatch.setattr(supported_ranges_module, "MAXIMUM_STEP_COUNT", _SHORTENED_RUN_STEPS)

    view = _shipped_view_at(application, workspace, width_px, height_px, branched=state.branched)
    reached = 0

    for shown in state.walk(application, view, monkeypatch):
        reached += 1
        where = f"{workspace} at {width_px} by {height_px} with {shown}"
        window = view.window()

        for note in _notes_over_the_window(view):
            for name, widget in _every_lesson_widget(view):
                drawn = QRect(widget.mapTo(window, QPoint(0, 0)), widget.size())

                assert not drawn.intersects(note.geometry()), f"a note covers the {name} in {where}"

        reach, below = _lesson_reach(application, view, workspace)
        allowed = _LESSON_LOSES_ROOM.get((state_name, workspace, width_px, height_px), _WHOLE)

        assert _REACH.index(reach) <= _REACH.index(allowed), (
            f"the lesson is {reach} in {where}, {below} px below its Area's view, where it "
            f"should be at worst {allowed}. Give the lesson its room back, or measure what "
            "takes it and record that in docs/INTERFACE.md and in _LESSON_LOSES_ROOM"
        )

        if reach == _NOT_SHOWN:
            notices = _the_too_small_notices(view)
            schematic = too_small_title(REGISTERED[COMPARTMENT_SCHEMATIC].title)

            assert schematic in notices, (
                f"the lesson is not shown in {where}, and no Area says that it is too "
                f"small for the schematic: {notices}"
            )

    assert reached, (
        f"the walk for {state_name} put the page in no state in {workspace} at {width_px} "
        f"by {height_px}, so nothing was checked. A walk over the setting cards yields "
        "nothing where the page shows none."
    )


#: Which state shows each banner that the run's banner is built from, or None
#: where the walk above does not reach it, with the reason. The names are read
#: from `app/dashboard_frame.py` itself, so a banner added to one of the
#: functions that build it fails
#: `test_every_banner_the_page_can_write_has_a_state_or_a_recorded_reason`
#: until a state here shows it or a line here says why not. The four that no
#: state reaches are recorded in `PL-C5TS`, and `PL-CLT6` is the item that
#: brings them into the walk.
_BANNER_STATES: Final[Mapping[str, str | None]] = MappingProxyType(
    {
        "FAILURE_NOTICE_TEMPLATE": "a halt of the numerical kind",
        "REJECTED_ACCOUNTING_NOTICE_TEMPLATE": "a halt of the accounting kind",
        "SUPPORTED_LIMIT_NOTICE_TEMPLATE": "the supported run length",
        "REFUSED_SETTING_NOTICE_TEMPLATE": "a refused setting",
        # Shown only until the first frame of a stopped run has been drawn.
        # `_shipped_view_at` has drawn 300 s of frames before any state starts,
        # so reaching these needs a run whose frame is refused as well as
        # halted. `tests/unit/test_run_presentation.py` checks their wording.
        "UNDRAWN_FAILURE_NOTICE_TEMPLATE": None,
        "STARTED_OVER_UNDRAWN_FAILURE_NOTICE_TEMPLATE": None,
        "CHARTS_WITHHELD_UNDRAWN_FAILURE_NOTICE_TEMPLATE": None,
        # Shown while a run is still advancing towards the supported run
        # length. The state above shortens that length so that the run stops
        # exactly at it, so the countdown is gone by the time the page is read.
        "APPROACHING_LIMIT_NOTICE_TEMPLATE": None,
        # Puts a run's name in front of another banner while two runs show.
        # The two-run state shows no banner.
        "COMPARED_RUN_NOTICE_TEMPLATE": None,
    }
)


def _banner_templates() -> frozenset[str]:
    """Every notice template named by the functions that build the run's banner.

    Read from the module's own source, so that this file does not keep a
    second list of the banners the page can write.
    """

    source = ast.parse(Path(dashboard_frame.__file__).read_text())
    builders = {"notice", "halt_notice", "run_notice", "compared_run_notice"}
    found: set[str] = set()
    read: set[str] = set()

    for node in ast.walk(source):
        if isinstance(node, ast.FunctionDef) and node.name in builders:
            read.add(node.name)
            found |= {
                inner.id
                for inner in ast.walk(node)
                if isinstance(inner, ast.Name) and inner.id.endswith("_NOTICE_TEMPLATE")
            }

    assert read == builders, f"the banner is built elsewhere now: {sorted(builders - read)}"

    return frozenset(found)


def test_every_banner_the_page_can_write_has_a_state_or_a_recorded_reason() -> None:
    """`PL-C5TS`: a banner added to the page is a state of the walk, or its absence is recorded.

    The walk above checks the room a Workspace's lesson has in each state the
    page can show. A banner that no state shows is not checked, and nothing
    would say so, because a state the walk never reaches is one that
    `_LESSON_LOSES_ROOM` treats as showing the lesson whole. So the banners
    are read from `app/dashboard_frame.py`, and each must either name the
    state that shows it or carry a line saying why the walk cannot reach it.
    """

    named = _banner_templates()

    assert set(_BANNER_STATES) == named, (
        "the banners the page can write have changed: "
        f"{sorted(named - set(_BANNER_STATES))} are new, and "
        f"{sorted(set(_BANNER_STATES) - named)} are gone. Show each new one in a state of "
        "_PAGE_STATES, or write why the walk cannot reach it"
    )

    for template, state in _BANNER_STATES.items():
        assert state is None or state in _PAGE_STATES, (
            f"{template} names the state {state!r}, which _PAGE_STATES does not hold"
        )


@pytest.mark.parametrize("banner", _BANNERS)
@pytest.mark.parametrize(("workspace", "width_px", "height_px"), _LESSON_WHOLE_SCREENS_PX)
def test_the_run_s_banner_moves_each_lesson_no_further_than_its_own_height(
    application: QApplication,
    monkeypatch: pytest.MonkeyPatch,
    workspace: str,
    width_px: int,
    height_px: int,
    banner: str,
) -> None:
    """`PL-11K6`, `PL-95TL`: the run's banner moves the lesson by no more than its own height.

    The banner sits above the readouts, outside the Areas. A refused "6,5" in
    the flow box gives a banner two lines tall at these widths. A halted run
    gives one three lines tall, with the line that offers its details under
    it. At the sizes in `_BANNER_SCROLLS_THE_LESSON_PX` the lesson's Area loses
    the banner's height and the page's spacing under it. The halted run's
    banner then moves the lesson's foot out of view, and the refused setting's
    banner does so in some fonts. Where the foot is out of view, the lesson
    scrolls inside its Area, and scrolling that Area alone, by no more than
    that height, brings the lesson whole into view. At every other size the
    lesson stays whole.
    """

    view = _shipped_view_at(application, workspace, width_px, height_px)
    shown = _show_the_banner(application, view, banner, monkeypatch)
    found = _lesson_widgets(view)

    assert set(found) == _LESSONS[workspace], f"the lesson is gone in {workspace}: {found}"

    if (workspace, width_px, height_px) not in _BANNER_SCROLLS_THE_LESSON_PX:
        for name, widget in found.items():
            assert _wholly_in_view(view, widget), (
                f"the {name} is not wholly on screen in {workspace} with the {banner} banner"
            )
        return

    if all(_wholly_in_view(view, widget) for widget in found.values()):
        assert (banner, workspace) == ("refused setting", "Induction"), (
            f"the lesson now fits in {workspace} at {width_px} by {height_px} with the {banner} "
            "banner, so take that size out of _BANNER_SCROLLS_THE_LESSON_PX and the document"
        )
        return

    below = _scrolled_to_the_lesson(application, view, found)

    assert 0 < below <= shown.height() + PAGE_SPACING

    for name, widget in found.items():
        assert _wholly_in_view(view, widget), (
            f"the {name} is not wholly on screen in {workspace} with the {banner} banner "
            f"and its Area scrolled down by {below} px"
        )


#: How tall the wash-in plot's view is in the Induction Workspace at 1440 by
#: 900 on macOS with a halted run's details open, as measured on a GitHub
#: macOS runner on 2026-12-10 (run 48529379733). The plot is 120 px tall, so
#: it scrolls there (`PL-C5TS`), and a test fails on any further loss.
_MACOS_WASH_IN_VIEW_PX = 92


@pytest.mark.parametrize(("workspace", "width_px", "height_px"), _LESSON_WHOLE_SCREENS_PX)
def test_a_halted_run_s_open_details_move_each_lesson_no_further_than_the_banner_s_height(
    application: QApplication,
    monkeypatch: pytest.MonkeyPatch,
    workspace: str,
    width_px: int,
    height_px: int,
) -> None:
    """`PL-95TL`: with a halted run's details open, the lesson scrolls or its Area says it is short.

    The user opens the details with "Show details", which makes the banner
    about 140 to 150 px tall. The lesson then stays whole, or scrolls inside
    its Area by no more than the banner's height and the page's spacing.
    Where the schematic's Area is left too short to show a whole row of
    containers, the Area shows its too-small notice in place of the schematic
    (`PL-GWTR`), and the notice names hiding the details first. Where the
    schematic's Area is taller than a row of containers but shorter than the
    whole lesson, the user scrolls the Area to the lesson's foot. Which sizes
    do which depends on the font, so the test checks each size for one of
    these, rather than a list of sizes. In macOS's font, Induction at 1440 by
    900 leaves the wash-in plot taller than its Area's view (`PL-C5TS`).
    """

    view = _shipped_view_at(application, workspace, width_px, height_px)
    shown = _show_the_banner(application, view, "halted run", monkeypatch)
    details = view.runs[0]._failure_details
    details.toggle.click()
    _settle(application)
    view.present(False)
    _settle(application)
    found = _lesson_widgets(view)

    # The premise: the details are open, so the banner is taller than closed.
    assert details.details_text.isVisible()
    assert shown.height() > 2 * details.toggle.height()

    if not found:
        notices = [
            frame.too_small_notice
            for frame in view.findChildren(area_layout.AreaFrame)
            if frame.too_small_notice is not None and frame.too_small_notice.isVisible()
        ]
        schematic = REGISTERED[COMPARTMENT_SCHEMATIC].title
        assert workspace == "Maintenance" and [notice.title_label.text() for notice in notices] == [
            too_small_title(schematic)
        ], (
            f"no lesson and no schematic too-small notice in {workspace} "
            f"at {width_px} by {height_px}"
        )
        assert "Hide the failure details, " in notices[0].body_label.text()

        # Closing the details gives the schematic back.
        details.toggle.click()
        _settle(application)
        view.present(False)
        _settle(application)

        assert set(_lesson_widgets(view)) == _LESSONS[workspace], (
            f"the lesson stays hidden in {workspace}"
        )
        return

    assert set(found) == _LESSONS[workspace], f"part of the lesson is gone in {workspace}"

    if all(_wholly_in_view(view, widget) for widget in found.values()):
        return

    scroll = _lesson_scroll(view, found)
    tops = [widget.mapTo(scroll.viewport(), QPoint(0, 0)).y() for widget in found.values()]
    feet = [top + widget.height() for top, widget in zip(tops, found.values(), strict=True)]

    # Where the lesson is taller than its Area's view, the user scrolls the
    # Area through it, and a container the edge cuts is not drawn (`PL-GWTR`).
    # In macOS's font the Induction Workspace at 1440 by 900 leaves the wash-in
    # plot taller than its Area's view too, so no scroll position shows it
    # whole there, as with two runs compared (`PL-2Y1L`, `PL-C5TS`).
    if max(feet) - min(tops) > scroll.viewport().height():
        size = (workspace, width_px, height_px)
        macos_wash_in = size == ("Induction", 1440, 900) and application.platformName() == "cocoa"

        assert workspace == "Maintenance" or macos_wash_in, (
            f"the {workspace} lesson is taller than its Area"
        )

        if macos_wash_in:
            assert scroll.viewport().height() >= _MACOS_WASH_IN_VIEW_PX, (
                f"the wash-in plot's view is {scroll.viewport().height()} px tall on macOS"
            )

        bar = scroll.verticalScrollBar()
        bar.setValue(bar.maximum())
        _settle(application)
        foot = max(
            widget.mapTo(scroll.viewport(), QPoint(0, widget.height())).y()
            for widget in found.values()
        )

        assert bar.maximum() > 0 and foot <= scroll.viewport().height(), (
            f"scrolling the schematic's Area to its end leaves its foot {foot} px down "
            f"a view {scroll.viewport().height()} px tall"
        )
        return

    below = _scrolled_to_the_lesson(application, view, found)

    assert 0 < below <= shown.height() + PAGE_SPACING

    for name, widget in found.items():
        assert _wholly_in_view(view, widget), (
            f"the {name} is not wholly on screen in {workspace} with the details open "
            f"and its Area scrolled down by {below} px"
        )


@pytest.mark.needs_active_window
def test_a_workspace_switch_from_the_keyboard_reports_a_flow_left_in_its_box(
    application: QApplication,
) -> None:
    """`PL-KCQX`: Ctrl+Page Down with "6,5" in the flow box is reported, as a click on the tab is.

    The switch builds every View again, so the box hides without a Tab or a
    click, and its check runs once control returns to the event loop. Qt
    delivers posted events in the order they were posted, and the switch
    posts the box's check before the deletion of the old Views. So the events
    are delivered here in that order, as the running application delivers
    them. `_settle` alone would delete the old Views first, which the running
    application never does. The setting the run had before the text was typed
    is the one it keeps.
    """

    view = _shipped_view_at(application, "Induction", 1440, 900)
    (flow,) = (
        card
        for card in view.findChildren(ParameterSlider)
        if card.isVisible() and card.name_label.text() == "Fresh gas flow"
    )
    shown = view.workspaces.active
    before = view.runs[0].controller.settings().fresh_gas_flow_l_min

    flow.open_entry()
    flow.entry.setText("6,5")
    QTest.keyClick(flow.entry, Qt.Key.Key_PageDown, Qt.KeyboardModifier.ControlModifier)
    application.processEvents()
    _settle(application)
    view.present(False)

    assert view.workspaces.active != shown
    assert view.runs[0]._notice_text.notice() == (
        'Setting refused — the fresh gas flow box held "6,5", which is not a number. '
        "Use digits, with a point for decimals. "
        "Enter 0.0 L/min to 10.0 L/min, in steps of 0.1 L/min. "
        "The simulation is unchanged and keeps its previous setting."
    )
    assert view.runs[0].controller.settings().fresh_gas_flow_l_min == before


@pytest.mark.needs_active_window
def test_a_workspace_switch_from_the_keyboard_applies_a_flow_typed_in_its_box(
    application: QApplication,
) -> None:
    """`PL-YX5Q`: Ctrl+Page Down with 6.5 in the flow box applies it, as a click on the tab does.

    Before the fix the switch dropped the typed step with no word, so a user
    who had looked away from the box could believe 6.5 L/min was set. The
    events are delivered in the order the running application delivers them,
    as in the test above.
    """

    view = _shipped_view_at(application, "Induction", 1440, 900)
    (flow,) = (
        card
        for card in view.findChildren(ParameterSlider)
        if card.isVisible() and card.name_label.text() == "Fresh gas flow"
    )
    shown = view.workspaces.active

    assert view.runs[0].controller.settings().fresh_gas_flow_l_min != 6.5

    flow.open_entry()
    flow.entry.setText("6.5")
    QTest.keyClick(flow.entry, Qt.Key.Key_PageDown, Qt.KeyboardModifier.ControlModifier)
    application.processEvents()
    _settle(application)
    view.present(False)

    assert view.workspaces.active != shown
    assert view.runs[0].controller.settings().fresh_gas_flow_l_min == 6.5
    assert view.runs[0]._notice_text.notice() is None


def test_a_flow_left_in_its_box_is_refused_while_another_window_is_active(
    application: QApplication,
) -> None:
    """`PL-R4W9`: the refusal does not depend on which window the platform has made active.

    Before the fix these tests left the flow box with a Tab. `QWidget.setFocus`
    gives a widget the focus only while its window is the active window, so a
    window that an earlier test had left active kept the box from ever losing
    the focus, and the box then never refused and no banner appeared. Four runs
    of CI failed that way, one of them on `main`, and each failure on a pull
    request cost it a second full run of its checks. This test makes another
    window active first, which fails against the Tab every time and so turns an
    intermittent failure into one a session can see.
    """

    other = QWidget()
    other.show()
    other.activateWindow()
    _settle(application)

    view = _shipped_view_at(application, "Induction", 1440, 900)
    other.activateWindow()
    _settle(application)

    assert not view.window().isActiveWindow()

    _refuse_a_typed_flow(application, view)
    view.present(False)
    _settle(application)

    notice = view.runs[0]._notice_text.notice()

    assert notice is not None
    assert notice.startswith('Setting refused — the fresh gas flow box held "6,5"')
    assert not _the_flow_box(view).entry.isVisible()


def test_a_long_paste_in_the_flow_box_leaves_the_window_as_wide_as_it_was(
    application: QApplication,
) -> None:
    """`PL-YXBZ`: the box refuses a long paste, and its longest text keeps the banner in the window.

    The note below the box and the run's banner quote the box's text, and a
    run of digits has no space to break at. Before the fix, 400 pasted digits
    left in the flow box by a Tab made the banner 2,085 px wide in Induction
    at 1440 by 900, and the window grew to 2,357 px, so the values drawn past
    the screen's edge were out of view. The box now refuses the paste whole
    and keeps what it held. Thirty-two digits, the most the box takes, give a
    note and a banner that both stay inside the window.
    """

    view = _shipped_view_at(application, "Induction", 1440, 900)
    window = view.window()
    flow = _the_flow_box(view)

    flow.open_entry()
    _settle(application)
    held = flow.entry.text()
    QApplication.clipboard().setText("1" * 400)
    flow.entry.selectAll()
    flow.entry.paste()
    _leave_the_flow_box(application, flow)
    view.present(False)
    _settle(application)

    assert flow.entry.text() == held
    assert window.width() == 1440

    flow.open_entry()
    _settle(application)
    flow.entry.setText("1" * 32)
    QTest.keyClick(flow.entry, Qt.Key.Key_Return)
    _settle(application)

    assert flow.entry_note.isVisible()
    assert window.rect().contains(flow.entry_note.geometry())

    _leave_the_flow_box(application, flow)
    view.present(False)
    _settle(application)
    banner = view.runs[0]._notice_text
    shown = banner.notice()

    assert shown is not None
    assert shown.startswith(f'Setting refused — the fresh gas flow box held "{"1" * 32}"')
    assert window.width() == 1440
    assert window.rect().contains(QRect(banner.mapTo(window, QPoint(0, 0)), banner.size()))


@pytest.mark.parametrize(("workspace", "width_px", "height_px"), _LESSON_WHOLE_SCREENS_PX)
def test_each_area_s_header_is_as_wide_as_its_area_where_the_page_does_not_scroll_sideways(
    application: QApplication, workspace: str, width_px: int, height_px: int
) -> None:
    """`PL-BQB6`: once a shipped Workspace has settled, each Area's header spans the whole Area.

    A header spans only the part of its Area in view, and its lines wrap at
    that width. While a Workspace is laid out, a splitter can for a moment be
    narrower than an Area it holds, and then grow with the Area keeping its
    size and place inside it. Before the fix, the Area's header kept the
    narrower width. In Maintenance at 1366 by 768 the schematic's header and
    pinned row ended 190 px short of the Area's right edge, so the pinned row
    wrapped onto more lines and pushed the containers' share lines below the
    Area. The page does not scroll sideways at these sizes, so every Area is
    wholly in view across.
    """

    view = _shipped_view_at(application, workspace, width_px, height_px)
    container = view.layout_container

    assert view._page_scroll.horizontalScrollBar().maximum() == 0

    for area in container.model.areas():
        frame = container.frame(area.id)
        left = frame.header.mapTo(frame, QPoint(0, 0)).x()
        spans = (left, left + frame.header.width())

        assert spans == (0, frame.width()), f"{area.view} in {workspace}: header spans {spans}"


def test_each_area_s_header_is_as_wide_as_its_area_after_the_page_s_scroll_bar_goes(
    application: QApplication,
) -> None:
    """`PL-BQB6`: a header spans its whole Area once the page no longer needs its scroll bar.

    In Maintenance at 1366 by 768 with two runs, the page scrolls down. A
    pinned second run takes the branch control off the page, so the page fits
    the window and its scroll bar goes. The page's box then grows by the bar's
    width, and no Area moves or changes size. Before the fix, the
    compartment schematic's header and pinned row kept the width they had
    with the bar shown, and ended 14 px short of the Area's right edge.
    """

    view = _shipped_view_at(application, "Maintenance", 1366, 768, branched=True)
    down = view._page_scroll.verticalScrollBar()
    position = view.workspaces.position_of(WorkspaceName("Maintenance"))
    assert down.maximum() > 0

    view.tab_strip.choose(
        next(op for op in view.tab_strip.operations(position) if op.label == "Pin Run 2")
    )
    _settle(application)
    view.present(False)
    _settle(application)
    container = view.layout_container

    # The premise: the page's scroll bar has gone, and the page does not
    # scroll sideways.
    assert down.maximum() == 0
    assert view._page_scroll.horizontalScrollBar().maximum() == 0

    for area in container.model.areas():
        frame = container.frame(area.id)
        left = frame.header.mapTo(frame, QPoint(0, 0)).x()
        spans = (left, left + frame.header.width())

        assert spans == (0, frame.width()), f"{area.view}: header spans {spans}"


#: The font the test below draws in. DejaVu Sans is the font the Linux CI
#: runners draw the tests in, and it is installed in this repository's cloud
#: container too, so the test measures the same font wherever it runs.
_MAC_MARGIN_FONT_FAMILY = "DejaVu Sans"

#: How much lower the foot of the Maintenance Workspace's schematic canvas
#: stands in its box at 1366 by 768 in macOS's font and style than in DejaVu
#: Sans at 9 pt. Measured on 2026-11-28 with the containers 96 px tall
#: (`PL-H100`): on a GitHub macOS runner, under Qt's `cocoa` platform, the
#: canvas's foot stood 20 px below the box's foot, and in DejaVu Sans under the
#: offscreen platform it stood 14 px above it.
_MAC_CANVAS_FOOT_LOWER_PX = 34


@pytest.mark.parametrize("typing", [False, True], ids=["no box open", "the flow box open"])
def test_the_maintenance_schematic_leaves_room_for_macos_text_at_1366_by_768(
    application: QApplication, typing: bool
) -> None:
    """`PL-H100`: on a Mac, the containers and their share lines stay whole at 1366 by 768.

    macOS's system font draws taller lines than the Linux fonts the tests run
    in, and its controls are taller. So the canvas's foot stands lower in its
    box on a Mac. Before the fix every Linux test passed while the share line
    under each container was cut through at the box's lower edge on a Mac. On
    Linux this test draws in DejaVu Sans and keeps the canvas's foot at least
    as far above the box's foot as it stands higher there than on a Mac. The
    macOS job in CI runs it under macOS's own platform (`PL-2Y1L`), where it
    draws in the system font, that room is already taken, and it asks only
    that the canvas's foot be inside the box. The room must hold while the
    flow's box is open too, because both plots then draw its preview
    (`PL-LS34`).
    """

    from PySide6.QtGui import QFont, QFontInfo

    from anesthesia_sim.app.qt_schematic import RunSchematic

    font = application.font()
    on_macos = application.platformName() == "cocoa"
    least_room_px = 0 if on_macos else _MAC_CANVAS_FOOT_LOWER_PX

    try:
        if not on_macos:
            application.setFont(QFont(_MAC_MARGIN_FONT_FAMILY, 9))
            # Qt substitutes another family without an error when the one
            # asked for is missing, and the test would then measure a font it
            # does not name.
            assert QFontInfo(application.font()).family() == _MAC_MARGIN_FONT_FAMILY

        view = _shipped_view_at(application, "Maintenance", 1366, 768)

        if typing:
            (flow, *_) = (card for card in view.findChildren(ParameterSlider) if card.isVisible())
            flow.open_entry()
            _settle(application)
            view.present(False)
            _settle(application)

        (canvas,) = (
            schematic.canvas
            for schematic in view.findChildren(RunSchematic)
            if schematic.isVisible()
        )
        boxes = [box for box in view.findChildren(QScrollArea) if box.isAncestorOf(canvas)]
        (box,) = (
            box
            for box in boxes
            if not any(other is not box and box.isAncestorOf(other) for other in boxes)
        )
        foot = canvas.mapTo(box.viewport(), QPoint(0, canvas.height())).y()
        room = box.viewport().height() - foot
    finally:
        application.setFont(font)
        _delete_shown_views(application)

    assert room >= least_room_px, f"the canvas's foot has {room} px of room"


@pytest.mark.parametrize(("width_px", "height_px"), _COMMON_SCREENS_PX)
def test_the_parameter_controls_stand_where_they_did_after_a_tab_switch(
    application: QApplication, width_px: int, height_px: int
) -> None:
    """`PL-YS8M`: the controls' Area keeps its top and right edges in every shipped Workspace.

    A user who switches tabs and then changes a setting should find the
    controls where they were (project owner, 2026-11-26). Every shipped
    Workspace puts them at the top of the column right of the chart, at the
    same shares of the window. Where a View in that column needs more width
    than the column's share, the column is as wide as that View needs, so the
    Area keeps its top and right edges and is wider there. On a 1366 by 768
    screen that happens where the wash-in plot or the schematic sits under the
    controls. On a 1920 by 1080 screen the share is wide enough for every View
    in the Linux test fonts, so the Area is the same in every Workspace there.
    In macOS's font the Maintenance schematic needs 1 px more than the share,
    so the Area is 1 px wider in Maintenance (`PL-2Y1L`).
    """

    drawn: dict[str, tuple[int, int, int, int]] = {}
    # The least width of the widest Area whose left edge is the controls' left
    # edge, which is the least width of the column that holds the controls.
    column_least: dict[str, int] = {}

    for workspace in _shipped_workspace_names():
        view = _shipped_view_at(application, workspace, width_px, height_px)
        areas = view.layout_container
        (parameters,) = (area for area in areas.model.areas() if area.view == PARAMETER_CONTROLS)
        frame = areas.frame(parameters.id)
        corner = frame.mapTo(view, QPoint(0, 0))
        drawn[workspace] = (corner.x(), corner.y(), frame.width(), frame.height())
        column_least[workspace] = max(
            other.minimumWidth()
            for other in (areas.frame(area.id) for area in areas.model.areas())
            if other.mapTo(view, QPoint(0, 0)).x() == corner.x()
        )

    rights = {workspace: x + width for workspace, (x, _, width, _) in drawn.items()}
    tops = {workspace: y for workspace, (_, y, _, _) in drawn.items()}

    assert len(set(rights.values())) == 1, rights
    assert len(set(tops.values())) == 1, tops

    if width_px >= 1920:
        share = min(width for _, _, width, _ in drawn.values())

        assert len({height for _, _, _, height in drawn.values()}) == 1, drawn

        for workspace, (_, _, width, _) in drawn.items():
            assert width == max(share, column_least[workspace]), (workspace, drawn, column_least)


@pytest.mark.parametrize(("width_px", "height_px"), _COMMON_SCREENS_PX)
@pytest.mark.parametrize("workspace", _shipped_workspace_names())
def test_the_parameters_area_is_not_far_taller_than_its_controls(
    application: QApplication, workspace: str, width_px: int, height_px: int
) -> None:
    """`PL-4JCC`: on a laptop or desktop screen, the Parameters Area holds its controls and no more.

    Before the fix, at 1920 by 1080, the Area below its header was 239 px tall
    in Default and Induction for about 90 px of controls, and that height was
    lost to the Views beside it. Below its header the Area is now no taller
    than the View's declared least height, or than the row of controls at its
    narrowest, where each setting's name breaks onto a second line. The whole
    row of controls is inside it, with no scroll bar, because a row cut at the
    Area's edge reads as a row with no values.
    """

    view = _shipped_view_at(application, workspace, width_px, height_px)
    areas = view.layout_container
    (parameters,) = (area for area in areas.model.areas() if area.view == PARAMETER_CONTROLS)
    scroll = areas.frame(parameters.id).view_scroll

    assert scroll is not None
    controls = scroll.widget()
    layout = controls.layout()
    assert layout is not None
    narrowest_px = layout.totalMinimumHeightForWidth(controls.minimumSizeHint().width())
    assert scroll.height() <= max(REGISTERED[PARAMETER_CONTROLS].minimum.height_px, narrowest_px)
    assert scroll.verticalScrollBar().maximum() == 0


@pytest.mark.parametrize(("width_px", "height_px"), _COMMON_SCREENS_PX)
@pytest.mark.parametrize("workspace", _shipped_workspace_names())
def test_the_parameters_area_shows_both_runs_dials_once_a_branch_is_taken(
    application: QApplication, workspace: str, width_px: int, height_px: int
) -> None:
    """`PL-D5J4`: once a branch is taken, no run's row of dials scrolls out of the Parameters Area.

    The View shows one row of dials for each run. Before the fix, the Area
    kept the height of one row, so the second run's dials were hidden below
    its edge. A user could then move the first run's dials while believing
    they were looking at the branch's. The Area now grows to hold every row,
    and the whole of the View is inside it.
    """

    view = _shipped_view_at(application, workspace, width_px, height_px, branched=True)
    areas = view.layout_container
    (parameters,) = (area for area in areas.model.areas() if area.view == PARAMETER_CONTROLS)
    scroll = areas.frame(parameters.id).view_scroll
    (controls,) = (shown for shown in view.findChildren(ParameterControlsView) if shown.isVisible())

    assert scroll is not None
    assert len(controls.findChildren(QSlider)) == 8
    assert scroll.verticalScrollBar().maximum() == 0


@pytest.mark.parametrize("workspace", _shipped_workspace_names())
def test_every_parameter_slider_is_long_enough_to_drag_at_1366_by_768(
    application: QApplication, workspace: str
) -> None:
    """`PL-V4Q8`: no setting slider is too short for a user to drag to a chosen value.

    Before the fix, in Default and Induction at every window size, the four
    sliders were 52, 85, 54 and 43 px long, so a drag moved several steps for
    each pixel. The value now has a row of its own above the slider, and the
    slider has a least length, so every slider is at least that long and
    wholly on screen.
    """

    view = _shipped_view_at(application, workspace, 1366, 768)
    (controls,) = (shown for shown in view.findChildren(ParameterControlsView) if shown.isVisible())
    sliders = controls.findChildren(QSlider)

    assert len(sliders) == 4

    for slider in sliders:
        assert slider.width() >= PARAMETER_SLIDER_LEAST_LENGTH
        assert _wholly_in_view(view, slider)


def test_the_concentration_plot_takes_half_its_area_on_a_laptop(application: QApplication) -> None:
    """`PL-K4CZ`: in the Default Workspace at 1366 by 768, the plot has at least half the Area.

    Before the fix the 1 MAC and MAC-awake values had a line each above the
    legend, as well as an entry each in it, and the window shown had a line
    of its own. The plot widget was then 209 px of a 488 px Area, and the
    rows that explain the plot took more height than the plot. Each entry now
    states its value, and the time axis's title states the window. Every row
    above the plot is still on screen, because the box that holds them does
    not scroll. The share depends on the font: the test machines draw with a
    wider one than the development container, and the bar holds on both.
    """

    view = _shipped_view_at(application, "Default", 1366, 768)
    areas = view.layout_container
    (area,) = (area for area in areas.model.areas() if area.view == CONCENTRATION_CHART)
    chart_view = _concentration(view)
    (key,) = chart_view.findChildren(QScrollArea)

    assert 2 * chart_view.chart.height() >= areas.frame(area.id).height()
    assert key.verticalScrollBar().maximum() == 0


def test_the_concentration_view_gives_no_gap_to_a_row_it_does_not_show(
    application: QApplication,
) -> None:
    """Every row that the chart View's column shows has height, so no gap goes to an empty row.

    The column puts a gap of spacing beside each row it shows. Before the fix,
    the columns that hold each run's line about traces above the axis, and
    each run's line about unmarked changes, were shown while they held no
    line. Each took a gap from the plot for nothing: 12 px together at 1366 by
    768. On a Mac that left the plot less than half its Area (`PL-2Y1L`).
    """

    view = _shipped_view_at(application, "Default", 1366, 768)
    chart_view = _concentration(view)
    column = chart_view.layout()
    assert column is not None
    rows = [column.itemAt(index).widget() for index in range(column.count())]
    shown = [row for row in rows if row is not None and row.isVisible()]

    # The premise: the plot is one of the rows shown.
    assert chart_view.chart in shown
    assert [row for row in shown if row.height() == 0] == []


def test_the_1_mac_value_stays_on_screen_where_the_rows_above_the_plot_scroll(
    application: QApplication,
) -> None:
    """`PL-K4CZ`: the clinical references are the legend's first row, above the compartments.

    In the Induction Workspace at 1366 by 768 the box above the plot was
    squeezed to its first rows, and the rest scrolled. The 1 MAC value had a
    line of its own second in that box. It now sits in the clinical
    references row, and that row must come before the compartment rows, or
    the value scrolls out of sight. Since the parameter controls left the
    space under the chart (`PL-YS8M`), the box scrolls at 1366 by 768 only
    where the chart is narrow and its rows wrap, as in Maintenance with a
    branch open, so the test uses that case.
    """

    view = _shipped_view_at(application, "Maintenance", 1366, 768, branched=True)
    chart_view = _concentration(view)
    (key,) = chart_view.findChildren(QScrollArea)
    (one_mac,) = (
        label
        for label in chart_view.legend.findChildren(QLabel)
        if label.text() == chart_view.legend.one_mac_text
    )
    top = one_mac.mapTo(key.viewport(), QPoint(0, 0)).y()

    assert key.verticalScrollBar().maximum() > 0, "the box no longer scrolls here"
    assert key.verticalScrollBar().value() == 0
    assert 0 <= top
    assert top + one_mac.height() <= key.viewport().height()


@pytest.mark.parametrize("workspace", ("Default", "Induction"))
def test_a_chart_views_least_width_holds_every_row_above_its_plot(
    application: QApplication, workspace: str
) -> None:
    """`PL-CBYS`: no row above a chart's plot is cut off at the right in a narrow Area.

    The window statement, the reference values and the legend sit in a box
    that scrolls up and down and never sideways. An Area is never made
    narrower than its View's least width. So that width must hold the widest
    of those rows, with room for the box's scroll bar. Before the fix the box
    reported a least width of its own scroll bar alone. The concentration
    View's least width was then 357 px, and its MAC-awake line needs 410 px.
    In an Area dragged to its narrowest, that line lost the end of its band
    and its unit.
    """

    view = _shipped_view_at(application, workspace, 1366, 768)

    for chart_view in (*view.findChildren(ConcentrationView), *view.findChildren(WashInView)):
        if not chart_view.isVisible():
            continue

        (key,) = chart_view.findChildren(QScrollArea)
        rows = key.widget()
        assert rows is not None
        needed = rows.minimumSizeHint().width() + key.verticalScrollBar().sizeHint().width()

        assert key.minimumSizeHint().width() >= needed, type(chart_view).__name__
        assert chart_view.minimumSizeHint().width() >= needed, type(chart_view).__name__


def test_the_wash_in_view_never_scrolls_modelled_away_from_a_whole_plot(
    application: QApplication,
) -> None:
    """`PL-CBYS`: the line saying the plot is modeled never scrolls in the box above the plot.

    The safety standard requires those three words beside the plot
    (`PL-F9TQ`). The box above a chart's plot is squeezed before the plot is,
    so it can show its first two rows while the plot is whole. With the line
    as the box's third row, the Induction Workspace at 1366 by 948 to 1366 by
    1028 showed the whole wash-in plot with the line scrolled out of the box's
    view. It is now a row of its own under the heading, so wherever the View
    fits its Area, the line is on screen. Where the View is taller than its
    Area, as at 1366 by 768, the line and the plot cannot both be on screen;
    `PL-26BZ` holds that question.
    """

    view = _shipped_view_at(application, "Induction", 1366, 768)
    wash_in = _wash_in(view)
    line = _modelled_line(view)
    areas = view.layout_container
    (frame,) = (
        areas.frame(area.id)
        for area in areas.model.areas()
        if areas.frame(area.id).content is wash_in
    )
    inside = [box for box in frame.findChildren(QScrollArea) if box.isAncestorOf(line)]

    assert line.isVisible()
    assert inside == [], "the line is in a box that scrolls inside the Area"


@pytest.mark.parametrize(("width_px", "height_px"), _COMMON_SCREENS_PX)
@pytest.mark.parametrize("workspace", _shipped_workspace_names())
def test_the_wash_in_curve_is_never_on_screen_without_modelled(
    application: QApplication, workspace: str, width_px: int, height_px: int
) -> None:
    """`PL-26BZ`: wherever the wash-in plot is in view, the line saying it is modeled is too.

    The safety standard requires a predicted value to be told apart from a
    measurement on screen, and the F_A/F_I curve is a prediction
    (`PL-F9TQ`). In the Induction Workspace at 1366 by 768 the wash-in View is
    taller than its Area and scrolls inside it. Before the fix, the line sat
    under the heading, so a user who scrolled down to the curve scrolled
    the line out of the Area. The test scrolls the View through its whole
    range, a few pixels at a time, and at each position checks the line
    wherever any part of the plot is in view.
    """

    view = _shipped_view_at(application, workspace, width_px, height_px)
    shown = [wash_in for wash_in in view.findChildren(WashInView) if wash_in.isVisible()]

    for wash_in in shown:
        line = _modelled_line(view)
        areas = view.layout_container
        (frame,) = (
            areas.frame(area.id)
            for area in areas.model.areas()
            if areas.frame(area.id).content is wash_in
        )
        assert frame.view_scroll is not None
        bar = frame.view_scroll.verticalScrollBar()

        for position in range(0, bar.maximum() + 1, 4):
            bar.setValue(position)
            application.processEvents()

            if not _partly_in_view(view, wash_in.chart):
                continue

            assert _wholly_in_view(view, line), (
                f"at scroll {position} of {bar.maximum()} the plot is in view and the line is not"
            )


def _modelled_line(view: SimulationView) -> QLabel:
    """The line that says the one shown wash-in View's values are modeled."""

    (wash_in,) = (wash_in for wash_in in view.findChildren(WashInView) if wash_in.isVisible())

    return wash_in.modelled_label


def _partly_in_view(view: SimulationView, widget: QWidget) -> bool:
    """Whether any of `widget` is inside the view of every scroll area around it."""

    for box in view.findChildren(QScrollArea):
        if not box.isAncestorOf(widget):
            continue

        top = widget.mapTo(box.viewport(), QPoint(0, 0)).y()

        if top + widget.height() <= 0 or top >= box.viewport().height():
            return False

    return True


def _wholly_in_view(view: SimulationView, widget: QWidget) -> bool:
    """Whether all of `widget` is inside the view of every scroll area around it."""

    for box in view.findChildren(QScrollArea):
        if not box.isAncestorOf(widget):
            continue

        top = widget.mapTo(box.viewport(), QPoint(0, 0)).y()

        if top < 0 or top + widget.height() > box.viewport().height():
            return False

    return widget.isVisible()


def test_a_view_kept_across_a_rebuild_keeps_its_scroll_position(application: QApplication) -> None:
    """`PL-CBYS`: splitting one Area does not scroll a View in another Area back to its top.

    Each rebuild of the layout gives every View a new frame and a new scroll
    box. In the Maintenance Workspace at 1920 by 1080, with a branch open, the
    compartment schematic scrolls inside its Area. Before the fix, a user who
    had scrolled such a View partway down found it back at the top after
    splitting a different Area, though the same View was kept. Before
    `PL-CBYS` the scroll sat inside the View and moved with it. The split can
    change the Area's height by a pixel, so the test scrolls to the middle,
    where that change cannot move the position.
    """

    from anesthesia_sim.app.area_layout import SPLIT_SIDE_BY_SIDE_LABEL

    view = _shipped_view_at(application, "Maintenance", 1920, 1080, branched=True)
    areas = view.layout_container
    (scrolled,) = (area for area in areas.model.areas() if area.view == COMPARTMENT_SCHEMATIC)
    kept = areas.frame(scrolled.id).content
    scroll = areas.frame(scrolled.id).view_scroll
    assert scroll is not None
    bar = scroll.verticalScrollBar()
    assert bar.maximum() > 0, "the schematic does not scroll at this size"
    bar.setValue(bar.maximum() // 2)
    scrolled_to = bar.value()
    assert scrolled_to > 0
    other = next(
        area
        for area in areas.model.areas()
        if area.id != scrolled.id
        and any(
            operation.label == SPLIT_SIDE_BY_SIDE_LABEL and operation.available
            for operation in areas.operations(area.id)
        )
    )
    (split,) = (
        operation
        for operation in areas.operations(other.id)
        if operation.label == SPLIT_SIDE_BY_SIDE_LABEL
    )

    areas.perform(split)
    _settle(application)

    frame = areas.frame(scrolled.id)
    assert frame.content is kept
    assert frame.view_scroll is not None
    assert frame.view_scroll.verticalScrollBar().value() == scrolled_to


def test_the_page_scrolls_only_where_the_window_is_too_small_for_every_view(
    application: QApplication,
) -> None:
    """`PL-CBYS`: in a window too small for every View, the page grows and no Area loses its View.

    `docs/INTERFACE.md` § "Minimum displayed outputs" says that a user who
    chooses a View sees the View itself, never only a notice that the Area is
    too small. So where the Areas' least heights add up to more than the
    window has, the page grows past the window and scrolls by the difference,
    and no Area swaps its View for the notice.
    """

    view = _shipped_view_at(application, "Induction", 1366, 500)
    page, middle = _middle_of(view)
    areas = view.layout_container

    assert page.verticalScrollBar().maximum() > 0
    assert areas.height() == areas.minimumSizeHint().height()
    assert page.verticalScrollBar().maximum() == middle.height() - page.viewport().height()

    for area in areas.model.areas():
        frame = areas.frame(area.id)
        assert frame.view_scroll is not None, f"Area {area.id} shows a notice"
        assert frame.content.isVisible(), f"Area {area.id} hides its View behind a notice"


def test_the_screen_walk_reads_the_mac_awake_entry_whole_where_its_words_wrap(
    application: QApplication,
) -> None:
    """`PL-K4CZ`: the MAC-awake entry states the same words in a narrow window as in a wide one.

    The entry breaks its words after a clause where its row is narrow, so its
    label's text holds line breaks. The walk over what is on screen reads the
    words on one line, so a check that a value is on screen does not depend
    on the window's width.
    """

    view = _shipped_view_at(application, "Default", 1000, 768)
    legend = _concentration(view).legend
    words = legend.band_mark.label
    (band,) = (label for label in legend.findChildren(QLabel) if "MAC-awake" in label.text())

    assert "\n" in band.text()
    assert words in view.visible_strings()
    assert band.text() not in view.visible_strings()


def test_an_advisory_above_the_concentration_plot_grows_its_area_and_keeps_the_plot_whole(
    application: QApplication,
) -> None:
    """`PL-S6CP`: in Induction on a laptop, the plot's time axis never scrolls out of sight.

    A second run adds the notice that the chart draws at most two compartments
    per run, and hiding every trace adds the advisory that none is shown. Each
    sits above the plot. The chart's Area grows by their height, so the plot
    stays whole and its time axis stays in sight (project owner, 2026-11-22,
    ratified). Keeping room for every advisory all the time would leave the
    Areas unmoved, but at this size one advisory with one run already makes
    the page scroll 47 px in Induction, so there is no room to keep. Whether
    the page scrolls with two runs is `PL-5J1X`'s question, not this test's.
    """

    view = _shipped_view_at(application, "Induction", 1366, 768, branched=True)
    areas = view.layout_container
    (chart_area,) = (area for area in areas.model.areas() if area.view == CONCENTRATION_CHART)
    frame = areas.frame(chart_area.id)
    chart_view = frame.content
    assert isinstance(chart_view, ConcentrationView)
    assert not chart_view.capped_traces_text.isHidden()
    before_px = frame.height()

    for quantity in RecordedQuantity:
        view._handle_compartment_request(quantity, False)

    _settle(application)
    scroll = frame.view_scroll
    assert scroll is not None

    assert not chart_view.hidden_traces_text.isHidden()
    # The chart's Area already has the column's full height since `PL-YS8M`,
    # so it may not grow further. It must not shrink.
    assert frame.height() >= before_px
    assert scroll.verticalScrollBar().maximum() == 0
    plot = chart_view.chart.geometry()
    assert plot.bottom() < scroll.viewport().height(), (plot, scroll.viewport().height())
