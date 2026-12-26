"""An Area's header and its View's pinned row stay in view wherever a page scroll leaves a value.

A window smaller than the dashboard scrolls the whole page, Areas and all. The
page can carry an Area's top past the window's edge while the lower part of
its View stays in view. The Area's header names the View, and the row the View
keeps above its scroll box states its units and that its values are modeled
(`PL-26BZ`). So a value seen without them could be read in the wrong unit or
taken for a measurement (`PL-DKQ5`). NUREG-0700 Rev. 3 (U.S. Nuclear
Regulatory Commission, 2020), guideline 1.5-15, p. 1-59, asks that general
labels "remain along the top (or bottom) and left (or right) edges of the
display" while it scrolls.

Each test puts every registered View in turn in an Area at the window's top,
beside or over the parameter controls, with a branch open. The controls need
their whole height and width, so the page scrolls. The test then scrolls the
page through every position. Where a value of any View is wholly in view and
clear of the Area's header, the header's View chooser and every line of the
View's pinned row are wholly in view too, above that value. Each is drawn
whole, at a height that holds every line its words wrap onto. Each is at
least as wide as its widest word, unless the part of its Area in view leaves
its row narrower than that (`PL-BQB6`). What counts as in view is worked out
here from where each widget stands, not read from the code that places the
header. The tests render under the `offscreen` platform that
`tests/conftest.py` selects.
"""

from collections.abc import Iterator

import pytest
from PySide6.QtCore import QEvent, QObject, QPoint, QRect, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from anesthesia_sim.app.area_layout import AreaFrame, ViewChooser, _AreaSplitter
from anesthesia_sim.app.compartment_schematic import AMOUNT_UNIT_TEXT, TENSION_UNIT_TEXT
from anesthesia_sim.app.controller import BranchedCase, SimulationController
from anesthesia_sim.app.dashboard_frame import (
    CHART_CEILING_LABEL,
    INTERPRETATION_DISCLAIMER_TEXT,
    UNSAVED_CHART_CEILING_TEXT,
)
from anesthesia_sim.app.qt_schematic import RunSchematic
from anesthesia_sim.app.qt_widgets import wrapped_lines, wrapping_label
from anesthesia_sim.app.simulation_view import SimulationView
from anesthesia_sim.app.theme import MUTED
from anesthesia_sim.app.view_registry import (
    AGENT_ACCOUNTING,
    AGENT_COST,
    BOOKMARKS,
    COMPARTMENT_SCHEMATIC,
    CONCENTRATION_CHART,
    PARAMETER_CONTROLS,
    REGISTERED,
    WASH_IN,
)
from anesthesia_sim.app.views import _panel_row, _PlotControls
from anesthesia_sim.layout.model import LayoutModel
from anesthesia_sim.layout.tree import Area, AreaId, Orientation, Split, ViewKind, Window
from anesthesia_sim.layout.workspace import Origin, Workspace, WorkspaceName, WorkspaceSet

SECONDS_PER_MINUTE = 60

#: Every registered View, in the order the View chooser lists them.
_KINDS = tuple(entry.kind for entry in REGISTERED.values())

# The wide Views that stand beside the View under test in the sideways test.
_WIDE = (COMPARTMENT_SCHEMATIC, AGENT_COST, WASH_IN, CONCENTRATION_CHART)

# A window this short scrolls the page with every View at its top, because
# the parameter controls are held at their whole height with two runs open.
_SHORT_WINDOW_PX = (1400, 400)

# Beside the parameter controls, a window this tall leaves the page's view
# taller than the schematic's header and pinned row, so its values can show
# below them, and the page still scrolls down.
_BESIDE_WINDOW_PX = (1400, 500)

# How far the page scrolls sideways at least, once the window has been made
# narrow enough.
_SIDEWAYS_SCROLL_PX = 120


@pytest.fixture(scope="module")
def application() -> Iterator[QApplication]:
    existing = QApplication.instance()

    yield existing if isinstance(existing, QApplication) else QApplication([])


@pytest.fixture
def shown(application: QApplication) -> Iterator[list[SimulationView]]:
    """The dashboards a test shows, closed and deleted when it ends."""

    views: list[SimulationView] = []

    yield views

    for view in views:
        view.stop_timers()
        view.close()
        view.deleteLater()

    application.sendPostedEvents(None, QEvent.Type.DeferredDelete)


@pytest.mark.parametrize("kind", _KINDS, ids=str)
@pytest.mark.parametrize("arranged", ["over", "beside"])
def test_a_page_scrolled_down_keeps_each_area_s_header_and_pinned_row_over_its_values(
    application: QApplication, shown: list[SimulationView], kind: ViewKind, arranged: str
) -> None:
    """`PL-DKQ5`: no value is seen while the page has scrolled its Area's header or pinned row away.

    The View is in the first Area, over the parameter controls in a window
    1400 by 400, or beside them in a window 1400 by 500. Over them, the
    schematic's Area is too short to draw, so the schematic is checked beside
    them, where its Area is as tall as theirs. Halfway down, the header
    starts to show a pinned run's name. Before the fix, the page carried the
    header and the pinned row above the window's edge with the View's lower
    part still in view: the wash-in plot without its line saying it is
    modeled, for one.
    """

    layout, size = (
        (_column_of(kind), _SHORT_WINDOW_PX)
        if arranged == "over"
        else (_beside(kind), _BESIDE_WINDOW_PX)
    )
    view = _paused_dashboard(application, shown, layout, size)
    page = view._page_scroll
    bar = page.verticalScrollBar()
    top = view.layout_container.frame(AreaId(1))

    # The premise: the page scrolls far enough to carry the top Area's header
    # out of the window.
    bar.setValue(0)
    application.processEvents()
    assert bar.maximum() > top.mapTo(page.viewport(), QPoint(0, 0)).y() + top.header.height()

    seen: set[AreaId] = set()
    painted: set[AreaId] = set()

    for position in range(bar.maximum() + 1):
        bar.setValue(position)

        if position == bar.maximum() // 2:
            top.show_pin("Run 1", absent=False)

        application.processEvents()
        where = f"{kind} {arranged} at page scroll {position}"
        seen |= _check_every_area(view, where)
        painted |= _check_chrome_drawn_over_its_view(view, where)

    # The View's own Area was checked, not only the Area beside it, and so
    # was the surface of a header standing over its View. Only an Area too
    # short for its View, which shows a notice instead, is left out.
    drawn = top.view_scroll is not None and not top.view_scroll.isHidden()
    assert drawn or arranged == "over", (kind, arranged)

    if drawn:
        assert AreaId(1) in seen, (kind, arranged, seen)
        assert AreaId(1) in painted, (kind, arranged, painted)


@pytest.mark.parametrize("kind", _KINDS, ids=str)
def test_a_page_scrolled_sideways_keeps_each_line_of_an_area_s_header_and_pinned_row_whole(
    application: QApplication, shown: list[SimulationView], kind: ViewKind
) -> None:
    """`PL-DKQ5`, `PL-BQB6`: no value is seen while a line of its Area's heading is cut or aside.

    The View is in the left Area of a row, beside three wide Views, in a
    window narrow enough that the page scrolls at least 120 px sideways. Each
    run's name and share caption, the general labels of the run's heading in
    the compartment schematic, must be whole in view as well. Before
    `PL-DKQ5`, a page scrolled to its right end hid the start of the View
    chooser's name and of the pinned row's lines, and of the run's name in
    the schematic. Before `PL-BQB6`, the window's right edge, or the Area's
    own right edge, cut the end of a long line, such as the schematic's
    "Tensions are in % of 1 atm." with its unit cut off.
    """

    view = _scrolling_sideways(application, shown, kind)
    page = view._page_scroll
    across = page.horizontalScrollBar()
    down = page.verticalScrollBar()
    seen: set[AreaId] = set()

    for vertical in sorted({0, down.maximum()}):
        down.setValue(vertical)

        for position in range(across.maximum() + 1):
            across.setValue(position)
            application.processEvents()
            seen |= _check_every_area(
                view, f"{kind} at page scroll {position} across, {vertical} down"
            )

    assert AreaId(1) in seen, (kind, seen)


def test_a_pinned_row_gives_each_of_its_lines_the_height_its_words_need_where_it_is_drawn(
    application: QApplication, shown: list[SimulationView]
) -> None:
    """`PL-BQB6`, `PL-BMBB`: a pinned row cuts no line, and hides a control it cannot hold.

    The row holds the schematic's unit lines, a control 80 px wide and the
    line the schematic shows under its axis-top control. Qt's box layout
    measures a line's height at no less than the line's least width. So the
    row measures each of its lines at the width it is drawn (`_panel_row`).
    Without that, the row's first line was given the height its words take at
    a wider width, and the line under it was cut. Drawn 90 px wide, as an
    Area's heading draws it where the Area's part in view is that narrow, the
    row's 14 px margins leave less room than the control. So the control is
    hidden rather than cut at the row's edge, and so is the line under it,
    which tells the user to use the control (`PL-BMBB`). At 110 px both show,
    and each line has the height its words need.
    """

    label = wrapping_label(
        f"{INTERPRETATION_DISCLAIMER_TEXT} {TENSION_UNIT_TEXT}\n{AMOUNT_UNIT_TEXT}", color=MUTED
    )
    notice = wrapping_label(UNSAVED_CHART_CEILING_TEXT, color=MUTED, italic=True)
    control = QPushButton("Axis top")
    control.setFixedWidth(80)
    row = _panel_row(label, "test_pinned_row", control, notice)
    host = QWidget()
    column = QVBoxLayout(host)
    column.setContentsMargins(0, 0, 0, 0)
    column.addWidget(row)
    column.addStretch(1)
    host.resize(90, 800)
    host.show()

    try:
        application.processEvents()

        # The premise: the row is drawn narrower than its control and margins.
        assert row.width() == 90 < control.width() + 2 * 14

        assert not control.isVisible() and not notice.isVisible()
        drawn = _clipped(host, label).height()
        assert drawn >= label.heightForWidth(label.width()) > 0, drawn

        host.resize(110, 800)
        application.processEvents()

        assert _clipped(host, control).size() == control.size()

        for line in (label, notice):
            drawn = _clipped(host, line).height()
            assert drawn >= line.heightForWidth(line.width()) > 0, (line.text(), drawn)
    finally:
        host.close()
        host.deleteLater()


def test_a_labelled_control_that_wraps_puts_its_control_under_its_label_where_the_row_is_narrow(
    application: QApplication,
) -> None:
    """`PL-BQB6`: in a pinned row narrower than a label and its control, the control moves down.

    The axis-top control and its label stand in the schematic's pinned row,
    which is drawn only as wide as the Area's part in view. Here the item is
    130 px wide, which holds the 120 px control but not the label beside it.
    The control must stand whole under the label, rather than run past the
    row's right edge beside it.
    """

    control = QPushButton("10%")
    control.setFixedWidth(120)
    item = _PlotControls("Compartment schematic").labelled(CHART_CEILING_LABEL, control, wraps=True)
    host = QWidget()
    column = QVBoxLayout(host)
    column.setContentsMargins(0, 0, 0, 0)
    column.addWidget(item)
    column.addStretch(1)
    host.resize(130, 400)
    host.show()

    try:
        application.processEvents()
        label = next(child for child in item.findChildren(QLabel) if child.isVisible())

        # The premise: the label and the control do not fit side by side.
        assert label.sizeHint().width() + control.width() > 130
        assert _clipped(host, control).size() == control.size()
        assert control.geometry().top() > label.geometry().bottom()
    finally:
        host.close()
        host.deleteLater()


def test_the_axis_top_hidden_by_a_sideways_scroll_hands_the_focus_to_the_view_chooser_and_back(
    application: QApplication, shown: list[SimulationView]
) -> None:
    """`PL-BMBB`: a pinned-row control hidden where it does not fit keeps the focus in its Area.

    The schematic's axis-top control has the keyboard focus. The page then
    scrolls sideways until the Area's part in view is narrower than the
    control, which the pinned row hides. Qt would move the focus to the next
    control in the focus order, and the page would scroll to show it. The
    focus goes to the Area's View chooser instead, as it does when the View
    hides (`PL-WV2L`), and back to the control once the page scrolls back.
    """

    view = _scrolling_sideways(application, shown, COMPARTMENT_SCHEMATIC)
    across = view._page_scroll.horizontalScrollBar()
    frame = view.layout_container.frame(AreaId(1))
    selector = frame.content.ceiling_selector
    # The window must be the active one for a widget in it to hold the focus.
    view.activateWindow()
    selector.setFocus(Qt.FocusReason.TabFocusReason)
    application.processEvents()
    assert application.focusWidget() is selector, "the window did not take the focus"

    # Scroll one pixel at a time to the first position that hides the control.
    for position in range(across.maximum() + 1):
        across.setValue(position)
        application.processEvents()

        if not selector.isVisible():
            break

    # The premise: the control is hidden, and the pinned row still shows.
    assert not selector.isVisible() and frame.pinned_row.isVisible(), position
    assert application.focusWidget() is frame.chooser
    assert across.value() == position, "the page moved to show the control with the focus"

    across.setValue(0)
    application.processEvents()

    assert selector.isVisible()
    assert application.focusWidget() is selector

    # A user who moves the focus off the chooser after the hand-over, and
    # then back to it, keeps it on the chooser when the control shows again.
    across.setValue(position)
    application.processEvents()
    assert application.focusWidget() is frame.chooser
    other = next(
        widget
        for widget in view.findChildren(QWidget)
        if widget.isVisible()
        and widget.focusPolicy() & Qt.FocusPolicy.TabFocus
        and widget not in (frame.chooser, selector)
    )
    other.setFocus(Qt.FocusReason.TabFocusReason)
    frame.chooser.setFocus(Qt.FocusReason.BacktabFocusReason)
    application.processEvents()
    across.setValue(0)
    application.processEvents()

    assert application.focusWidget() is frame.chooser


def _row_splitter(view: SimulationView) -> _AreaSplitter:
    """Return the splitter that holds the row of Areas `_row_of` lays out."""

    return next(
        splitter
        for splitter in view.layout_container.findChildren(_AreaSplitter)
        if not isinstance(splitter.parentWidget(), _AreaSplitter)
    )


def _check_spans(view: SimulationView, where: str) -> None:
    """Assert that each Area's heading spans the part of the Area in view, wherever a part is."""

    page = view._page_scroll
    areas = view.layout_container
    checked = 0

    for area in areas.model.areas():
        frame = areas.frame(area.id)
        part = _part_on_page(page, frame)

        if part.isEmpty():
            continue

        chrome = _on_page(page, frame.chrome)
        checked += 1
        assert (chrome.left(), chrome.right()) == (part.left(), part.right()), (
            f"{area.view} {where}: the heading spans {chrome.left()} to {chrome.right()} px, "
            f"and the Area's part in view {part.left()} to {part.right()} px"
        )

    # The premise: some Area was in view.
    assert checked, where


def test_each_header_follows_its_area_when_the_splitter_that_holds_it_moves(
    application: QApplication, shown: list[SimulationView]
) -> None:
    """`PL-BQB6`: a splitter that moves places the headings in it again.

    The schematic is in the left Area of a row, with the page scrolled
    100 px across. The row's splitter moves 30 px to the right, and each
    Area stays where it is inside the splitter, so no Area learns of the
    move. Each Area's header must still span the Area's part in view, which
    for the schematic's Area is now 30 px wider (`_AreaSplitter.moveEvent`).
    """

    view = _scrolling_sideways(application, shown, COMPARTMENT_SCHEMATIC)
    view._page_scroll.horizontalScrollBar().setValue(100)
    application.processEvents()
    row = _row_splitter(view)
    row.move(row.x() + 30, row.y())

    # The spans are read before the event loop runs, because the layout that
    # holds the row puts it back where it was once the loop runs.
    _check_spans(view, "after the row moved 30 px")


def test_each_header_follows_its_area_when_the_splitter_that_holds_it_grows_back(
    application: QApplication, shown: list[SimulationView]
) -> None:
    """`PL-BQB6`: a splitter that grows places the headings in it again.

    The schematic is in the left Area of a row, in a window that scrolls
    sideways, scrolled 100 px across. The row's splitter is made 200 px
    narrower, which is less than its Areas' least widths, and then given its
    width back. Each Area's header must span the Area's part in view once the
    splitter has its width back (`_AreaSplitter.resizeEvent`).
    """

    view = _scrolling_sideways(application, shown, COMPARTMENT_SCHEMATIC)
    view._page_scroll.horizontalScrollBar().setValue(100)
    application.processEvents()
    row = _row_splitter(view)
    width = row.width()
    row.resize(width - 200, row.height())
    application.processEvents()
    row.resize(width, row.height())
    application.processEvents()

    _check_spans(view, "after the row grew back by 200 px")


def test_the_schematic_comes_back_once_the_page_scrolls_back_to_where_it_fits(
    application: QApplication, shown: list[SimulationView]
) -> None:
    """`PL-BQB6`: a sideways scroll there and back leaves the schematic as it was.

    The schematic is over the bookmarks, in the left column of a row of four
    Areas, in a window 1400 by 800. The page scrolls across 20 px at a time
    until so little of the Area is in view that its run lines wrap onto too
    many lines for a row of containers to fit under them. The Area then shows
    its too-small notice. In Inter that happened 560 px across, with 160 px of
    the Area in view. Before the fix, the notice stayed once the page was back
    at its left end, and it gave the View's need as 249 px high where the
    View had fitted with 174 px. The run lines' margins were set back while
    the View was hidden, and their headings kept the height they had at the
    narrow width.
    """

    view = _paused_dashboard(application, shown, _schematic_over_bookmarks(), (1400, 800))
    areas = view.layout_container
    frame = areas.frame(AreaId(1))
    across = view._page_scroll.horizontalScrollBar()

    def scrolled_to(position: int) -> tuple[bool, int]:
        across.setValue(position)

        # A frame of the dashboard checks each Area's room against its View's
        # need, as the render timer would.
        for _ in range(3):
            application.processEvents()
            view.present(False)

        application.processEvents()
        assert frame.view_scroll is not None
        return frame.view_scroll.isHidden(), areas._legible_needs[AreaId(1)].height_px

    shown_at_start = scrolled_to(0)
    assert not shown_at_start[0]
    # The premise: at some position so little of the Area is in view that
    # the notice shows.
    assert any(scrolled_to(position)[0] for position in range(20, across.maximum() + 1, 20)), (
        "the notice never showed"
    )
    assert scrolled_to(0) == shown_at_start


def test_the_schematic_s_runs_move_by_each_step_of_its_scroll_while_the_page_is_scrolled_sideways(
    application: QApplication, shown: list[SimulationView]
) -> None:
    """`PL-BQB6`: scrolling the schematic moves its second run by the scroll and no more.

    The schematic is in the left Area of a row of four, in a window 700 px
    tall, with the page scrolled 400 px across, so 320 px of the Area is in
    view. The schematic's own box then scrolls down 1 px at a time, until the
    first run has left its top. Before the fix, a run out of view took its
    lines at the Area's full width. So as the first run left the box, its
    heading dropped from 72 to 42 px, and the second run moved 31 px for a
    1 px scroll.
    """

    view = _scrolling_sideways(application, shown, COMPARTMENT_SCHEMATIC)
    view.resize(view.width(), 700)
    across = view._page_scroll.horizontalScrollBar()
    across.setValue(400)

    # A frame of the dashboard checks the Area's room against the View's
    # need, as the render timer would.
    for _ in range(3):
        application.processEvents()
        view.present(False)

    application.processEvents()
    frame = view.layout_container.frame(AreaId(1))
    box = frame.view_scroll
    # The premise: the page is scrolled 400 px across, and the Area shows its
    # View.
    assert across.value() == 400
    assert box is not None and not box.isHidden()
    bar = box.verticalScrollBar()
    first, last = frame.content.findChildren(RunSchematic)
    places = []

    for value in range(bar.maximum() + 1):
        bar.setValue(value)
        application.processEvents()
        # Where the second run starts in the box's content, which a scroll
        # leaves where it is.
        places.append(last.mapTo(box.viewport(), QPoint(0, 0)).y() + bar.value())

    # The premise: the scroll carried the first run out of the box.
    assert _part_on_page(view._page_scroll, first).isEmpty()
    moved = [(value, place) for value, place in enumerate(places) if place != places[0]]
    assert not moved, f"the second run starts at {places[0]} px, then {moved[:3]}"


def test_a_typed_flow_whose_area_hides_its_view_is_dropped_and_reported(
    application: QApplication, shown: list[SimulationView]
) -> None:
    """`PL-XMJ8`: an Area that hides the box it moves the focus out of applies nothing.

    6.5 is typed in the trunk's flow box, and the Area holding the parameter
    controls then hides its View, as it does when it shows its too-small
    notice. The Area first moves the focus to its View chooser
    (`AreaFrame._move_focus_out_of`). The user did not leave the box, and the
    text could be a value still being typed, so the flow is not applied and
    the run's banner says so. A move of the focus out of a box that stays
    shown applies the typed step, so this is the path on which the program's
    own move must still drop it.

    The test hides the View through the frame's own method. In the shipped
    Workspaces the parameter controls are held at their whole height, so no
    window size or scroll found on 2026-12-07 made this Area show its notice.
    """

    from anesthesia_sim.app.qt_widgets import ParameterSlider

    view = _paused_dashboard(application, shown, _row_of(PARAMETER_CONTROLS), (1400, 900))
    frame = view.layout_container.frame(AreaId(1))
    trunk = view.runs[0]
    flow = next(
        card
        for card in frame.findChildren(ParameterSlider)
        if card.isVisible() and card.name_label.text() == "Fresh gas flow"
    )
    flow.open_entry()
    application.processEvents()
    flow.entry.selectAll()
    flow.entry.insert("6.5")

    assert flow.entry.hasFocus()

    frame._set_content_hidden(True)

    # The premise: the Area moved the focus to its View chooser.
    assert frame.chooser.hasFocus()

    for _ in range(3):
        application.processEvents()
        view.present(False)

    # The run starts at the reference fresh gas flow of 4.0 L/min, and nothing
    # has changed it.
    assert trunk.controller.settings().fresh_gas_flow_l_min == 4.0
    assert trunk._notice_text.notice() == (
        "Run 1: Setting not applied — the fresh gas flow box closed while it held 6.5 L/min, "
        "so the fresh gas flow is still at 4.0 L/min. The simulation is unchanged and keeps "
        "its previous setting."
    )


def test_a_header_given_a_pinned_run_s_name_is_never_drawn_too_short_for_its_lines(
    application: QApplication, shown: list[SimulationView]
) -> None:
    """`PL-BQB6`: each line of a header is drawn whole when a pinned run's name joins it.

    The wash-in plot is in the left Area of a row of four, with the page
    scrolled halfway across, so the Area's part in view is narrow and a long
    run name wraps. Each line of the header and the pinned row is watched as
    it is drawn. Before the fix, the Area was drawn once with its header as
    tall as it had been before the name, so the header cut 69 of the name's
    85 px and 16 of the pinned row's 60 px.
    """

    view = _scrolling_sideways(application, shown, WASH_IN)
    across = view._page_scroll.horizontalScrollBar()
    across.setValue(across.maximum() // 2)
    application.processEvents()
    areas = view.layout_container
    watch = _PaintsCut(areas.frame(AreaId(1)).chrome)
    application.installEventFilter(watch)

    try:
        areas.show_pin("Run 1 with a rather long name", absent=False)
        application.processEvents()
    finally:
        application.removeEventFilter(watch)

    # The premise: the header's lines were drawn after the name joined them.
    assert watch.painted
    assert not watch.cut, watch.cut


@pytest.mark.parametrize("kind", _KINDS, ids=str)
def test_shift_tab_up_a_scrolled_page_never_leaves_the_focus_under_an_area_s_header(
    application: QApplication, shown: list[SimulationView], kind: ViewKind
) -> None:
    """`PL-DKQ5`: a control given the focus by the keyboard stands clear of its Area's header.

    The View is in the top Area of a column over the parameter controls, in
    a window 1400 by 400, and the page is scrolled to its foot. The focus
    then moves back through every control with Shift+Tab. Each control that
    takes it in an Area must be in view, and its part in view clear of the
    header and pinned row that stand over the top of the Area's part in view. Qt's own
    scroll box stops 50 px inside its edge, which a header and a pinned row
    of two lines are taller than.
    """

    view = _paused_dashboard(application, shown, _column_of(kind), _SHORT_WINDOW_PX)
    page = view._page_scroll
    page.verticalScrollBar().setValue(page.verticalScrollBar().maximum())
    application.processEvents()
    areas = view.layout_container
    frames = [areas.frame(area.id) for area in areas.model.areas()]
    focusable = [
        widget
        for frame in frames
        for widget in frame.body.findChildren(QWidget)
        if widget.focusPolicy() & Qt.FocusPolicy.TabFocus and widget.isVisible()
    ]
    assert focusable, kind
    # The window must be the active one for a widget in it to hold the focus.
    view.activateWindow()
    focusable[-1].setFocus(Qt.FocusReason.TabFocusReason)
    application.processEvents()
    assert application.focusWidget() is focusable[-1], "the window did not take the focus"
    checked = 0

    for _ in range(3 * len(focusable)):
        # Sent straight to the focused widget, as Qt's own key handling would.
        # `QTest.keyClick` needs a native window, which a window kept off a
        # Mac runner's screen does not have.
        press = QKeyEvent(
            QEvent.Type.KeyPress, Qt.Key.Key_Backtab, Qt.KeyboardModifier.ShiftModifier
        )
        QApplication.sendEvent(application.focusWidget(), press)
        application.processEvents()
        focused = application.focusWidget()
        assert focused is not None, f"{kind}: Shift+Tab left no widget with the focus"
        holder = next((frame for frame in frames if frame.body.isAncestorOf(focused)), None)

        if holder is None or holder.chrome.isAncestorOf(focused):
            continue

        checked += 1
        label = focused.text() if isinstance(focused, QAbstractButton) else ""
        name = f"{kind}: {type(focused).__name__} {focused.accessibleName() or label!r}"
        shown = _part_on_page(page, focused)
        assert not shown.isEmpty(), f"{name} is not in view"
        assert not shown.intersects(_on_page(page, holder.chrome)), (
            f"{name} is under its Area's header"
        )

    assert checked, kind


def _check_every_area(view: SimulationView, where: str) -> set[AreaId]:
    """Assert that every Area with a value seen has each line of its heading whole above it.

    The lines are the header's, the pinned row's, and each run's heading's
    in the compartment schematic (`_check_line_whole`). Returns each Area in
    which a value was seen, so a test can check that it checked the Area it
    is about.
    """

    page = view._page_scroll
    areas = view.layout_container
    seen_in: set[AreaId] = set()

    for area in areas.model.areas():
        frame = areas.frame(area.id)

        if frame.view_scroll is None or frame.view_scroll.isHidden():
            continue

        chrome = _on_page(page, frame.chrome)
        runs = frame.content.findChildren(RunSchematic)
        # A value counts as seen wherever its whole width and any part of its
        # height are in view below the header, so a canvas taller than the
        # window counts as well. A run's heading in the schematic is not a
        # value. Its lines are checked as heading lines below.
        seen = [
            value
            for value in _values(frame)
            if not _below(page, value, chrome).isEmpty()
            and not any(run.heading.isAncestorOf(value) for run in runs)
        ]

        if not seen:
            continue

        seen_in.add(area.id)
        highest = min(_below(page, value, chrome).top() for value in seen)
        # The heading spans the part of the Area in view, so a line wraps at
        # that part's right edge rather than running on past it.
        part = _part_on_page(page, frame)
        assert (chrome.left(), chrome.right()) == (part.left(), part.right()), (
            f"{where}: the heading spans {chrome.left()} to {chrome.right()} px, "
            f"and the Area's part in view {part.left()} to {part.right()} px"
        )
        qualifiers: list[QLabel | QAbstractButton] = [frame.chooser, *_labels_in(frame.pinned_row)]

        if frame.pin_label.isVisible():
            qualifiers.append(frame.pin_label)

        for qualifier in qualifiers:
            if not _check_line_whole(page, qualifier, where):
                # Where the part of the Area in view leaves a line no room
                # for even an ellipsis, nothing of the line can be drawn. Then
                # no value with words or digits is whole in that part either.
                worded = [value for value in seen if _words_of(value)]
                assert not worded, f"{where}: {_words_of(worded[0])!r} is seen without its heading"
                continue

            text = qualifier.text()
            assert _on_page(page, qualifier).bottom() < highest, f"{where}: {text!r} is below"

        # A control in the pinned row, such as the schematic's axis top, is
        # shown whole wherever the Area's part in view is as wide as the
        # control and the row's margins. Where the part is narrower, the
        # control is hidden, never drawn cut (`PL-BMBB`).
        if frame.pinned_row is not None and frame.pinned_row.isVisible():
            margins = frame.pinned_row.layout().contentsMargins()
            room = part.width() - margins.left() - margins.right()

            for control in _controls_in(frame.pinned_row):
                name = f"{where}: {control.accessibleName()!r}"

                if control.isVisible():
                    shown = _clipped(page, control).size()
                    assert shown == control.size(), f"{name} is cut"

                assert control.isVisible() == (room >= control.width()), (
                    f"{name} is {'shown' if control.isVisible() else 'hidden'} in {room} px"
                )

        for run in runs:
            # The heading's own lines can stand at the window's lower edge,
            # with the run's values below it, out of view.
            if any(run.isAncestorOf(value) for value in seen):
                view_top = max(_on_page(page, frame.view_scroll.viewport()).top(), 0)

                for line in (run.name_text, run.share_text):
                    if line.isHidden():
                        continue

                    # Each line stands below its Area's header, not under it.
                    line_on_page = _on_page(page, line)
                    assert not line_on_page.intersects(chrome), (
                        f"{where}: {line.text()!r} is under its Area's header"
                    )
                    assert line_on_page.top() >= view_top, (
                        f"{where}: {line.text()!r} is above the part in view"
                    )
                    _check_line_whole(page, line, where)

    return seen_in


def _scrolling_sideways(
    application: QApplication, shown: list[SimulationView], kind: ViewKind
) -> SimulationView:
    """Return a dashboard with `kind` in the left Area of a row, in a window that scrolls across.

    The window is narrowed until the page scrolls at least
    `_SIDEWAYS_SCROLL_PX` sideways.
    """

    view = _paused_dashboard(application, shown, _row_of(kind), _SHORT_WINDOW_PX)
    across = view._page_scroll.horizontalScrollBar()
    width = _SHORT_WINDOW_PX[0]
    view.resize(width, 1000)
    application.processEvents()

    while across.maximum() < _SIDEWAYS_SCROLL_PX and width > view.minimumSizeHint().width():
        width -= 10
        view.resize(width, 1000)
        application.processEvents()

    # The premise: the page scrolls sideways.
    assert across.maximum() >= _SIDEWAYS_SCROLL_PX, (width, across.maximum())

    return view


def _check_line_whole(page: QScrollArea, line: QLabel | QAbstractButton, where: str) -> bool:
    """Assert that `line` is wholly in view, drawn whole, and as wide as its row lets it be.

    Drawn whole means that no widget around it cuts it, and that it is as
    tall as the lines its words wrap onto at its width need. The line is at
    least as wide as its widest word, or as wide as its row's line, so it is
    narrower than its widest word only where the part of its Area in view
    leaves its row narrower than that. Such a word ends in an ellipsis, which
    `tests/integration/test_qt_widgets.py` checks (`PL-BQB6`). No line but
    the last of a label ends in a number, whose unit would then start the
    next line.

    Returns False, with nothing else asserted, where the line draws no part
    of its words, because its row leaves it less room than an ellipsis
    takes. The View chooser's menu arrow gives its room to the title first
    (`ViewChooser.title_lines`).
    """

    text = line.text()

    if line.width() < line.minimumSizeHint().width():
        holder = line.parentWidget()
        margins = holder.layout().contentsMargins()
        room = max(holder.width() - margins.left() - margins.right(), 0)
        assert line.width() >= room, f"{where}: {text!r} is {line.width()} px of {room} px"

    drawn = (
        line.title_lines()
        if isinstance(line, ViewChooser)
        else wrapped_lines(text, line.font(), _words_room(line))
    )

    if not drawn:
        return False

    assert _wholly_in_every_box(page, line), f"{where}: {text!r} is not wholly in view"
    shown = _clipped(page, line).size()
    assert shown == line.size(), f"{where}: {text!r} is cut to {shown.width()} by {shown.height()}"

    if line.hasHeightForWidth():
        needed = line.heightForWidth(line.width())
        assert line.height() >= needed, f"{where}: {text!r} is {line.height()} px of {needed}"

    if isinstance(line, QLabel):
        assert not any(earlier[-1:].isdigit() for earlier in drawn[:-1]), f"{where}: {drawn!r}"

    return True


def _words_room(line: QLabel | QAbstractButton) -> int:
    """Return how wide the words of a label can be drawn, inside its margins, in px."""

    margin = line.margin() if isinstance(line, QLabel) else 0

    return line.contentsRect().width() - 2 * margin


class _PaintsCut(QObject):
    """Record each line of an Area's header and pinned row that is drawn cut off at its foot.

    A line is cut where the widgets around it, up to the header and the
    pinned row's holder, leave less of its height than it has.
    """

    def __init__(self, chrome: QWidget) -> None:
        super().__init__()
        self.chrome = chrome
        self.painted = 0
        self.cut: list[tuple[str, int, int]] = []

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # Qt spells this in camelCase.
        if (
            event.type() == QEvent.Type.Paint
            and isinstance(watched, (QLabel, QAbstractButton))
            and self.chrome.isAncestorOf(watched)
            and watched.text()
        ):
            self.painted += 1
            part = watched.rect()
            holder = watched.parentWidget()

            while holder is not None and holder is not self.chrome.parentWidget():
                part = part.intersected(QRect(watched.mapFrom(holder, QPoint(0, 0)), holder.size()))
                holder = holder.parentWidget()

            if part.height() < watched.height():
                self.cut.append((watched.text(), part.height(), watched.height()))

        return False


def _words_of(widget: QWidget) -> str:
    """Return the words or digits that `widget` shows as a label or a button, or an empty string."""

    if isinstance(widget, (QLabel, QAbstractButton)):
        return widget.text().strip()

    return ""


def _check_chrome_drawn_over_its_view(view: SimulationView, where: str) -> set[AreaId]:
    """Assert that each header standing over its View hides what is under it.

    Where the page has carried an Area's top above the window's edge, the
    part of the page under the Area's header must show the header as drawn
    on its own, so no value shows through it or is drawn over it. Returns
    each Area whose header was checked this way.
    """

    page = view._page_scroll
    areas = view.layout_container
    checked: set[AreaId] = set()

    for area in areas.model.areas():
        frame = areas.frame(area.id)
        drawn = _clipped(page, frame.chrome)
        # The header stands over its View once the Area's own top is above
        # the window's edge by more than a few pixels.
        if frame.mapTo(page.viewport(), QPoint(0, 0)).y() > -10 or drawn.height() < 10:
            continue

        alone = frame.chrome.grab(drawn).toImage()
        on_page = page.viewport().grab(drawn.translated(_on_page(page, frame.chrome).topLeft()))
        assert on_page.toImage() == alone, (
            f"{where}: something shows through Area {area.id}'s header"
        )
        checked.add(area.id)

    return checked


def _beside(kind: ViewKind) -> WorkspaceSet:
    """Return one Workspace whose left Area shows `kind`, beside the parameter controls.

    Where `kind` is the parameter controls, the right Area shows the agent
    accounting instead. Each Area is as tall as the parameter controls need,
    so the schematic draws while the page scrolls down.
    """

    other = AGENT_ACCOUNTING if kind == PARAMETER_CONTROLS else PARAMETER_CONTROLS

    return _workspace(Orientation.ROW, (kind, other))


def _values(frame: AreaFrame) -> list[QWidget]:
    """Return each widget of the frame's View that draws a value or a line, and holds no other.

    These are the View's labels, plots and canvases. A widget with children
    is left out, because its children are counted.
    """

    widgets = [frame.content, *frame.content.findChildren(QWidget)]

    return [
        widget
        for widget in widgets
        if widget.isVisible()
        and widget.width() > 0
        and widget.height() > 0
        and not any(child.isVisible() for child in widget.findChildren(QWidget))
    ]


def _labels_in(row: QWidget | None) -> list[QLabel]:
    """Return the visible labels of a View's pinned row, or none where the View has no row."""

    if row is None:
        return []

    return [label for label in row.findChildren(QLabel) if label.isVisible() and label.text()]


def _below(page: QScrollArea, value: QWidget, chrome: QRect) -> QRect:
    """Return the part of `value` in view on the page that is below `chrome`, its Area's header."""

    shown = _part_on_page(page, value).intersected(page.viewport().rect())

    if shown.width() < value.width():
        return QRect()

    if shown.top() <= chrome.bottom() and shown.intersects(chrome):
        shown.setTop(chrome.bottom() + 1)

    return shown if shown.height() > 0 and shown.width() > 0 else QRect()


def _controls_in(row: QWidget) -> list[QWidget]:
    """Return the controls of a View's pinned row that Tab reaches, whether shown or hidden.

    A control's pop-up list, such as a selector's, is a window of its own and
    is left out.
    """

    return [
        widget
        for widget in row.findChildren(QWidget)
        if widget.focusPolicy() & Qt.FocusPolicy.TabFocus and widget.window() is row.window()
    ]


def _clipped(page: QWidget, widget: QWidget) -> QRect:
    """Return the part of `widget` that every widget around it, up to `page`, leaves drawn."""

    part = widget.rect()
    holder = widget.parentWidget()

    while holder is not None and holder is not page:
        part = part.intersected(QRect(widget.mapFrom(holder, QPoint(0, 0)), holder.size()))
        holder = holder.parentWidget()

    return part


def _part_on_page(page: QScrollArea, widget: QWidget) -> QRect:
    """Return the part of `widget` inside the viewport of each scroll box around it, on the page."""

    part = _on_page(page, widget)

    for box in _boxes_around(page, widget):
        part = part.intersected(_on_page(page, box.viewport()))

    return part


def _boxes_around(page: QScrollArea, widget: QWidget) -> Iterator[QScrollArea]:
    """Return each scroll box that holds `widget`, from the nearest one out to the page itself.

    A `widget` that is a scroll box is returned first, because what it shows
    is cut to its own viewport as well.
    """

    holder: QWidget | None = widget

    while holder is not None:
        if isinstance(holder, QScrollArea):
            yield holder

        if holder is page:
            return

        holder = holder.parentWidget()


def _on_page(page: QScrollArea, widget: QWidget) -> QRect:
    """Return where `widget` stands, in the page viewport's pixels."""

    return QRect(widget.mapTo(page.viewport(), QPoint(0, 0)), widget.size())


def _wholly_in_every_box(page: QScrollArea, widget: QWidget) -> bool:
    """Return whether all of `widget` lies inside the viewport of every scroll box around it."""

    if not widget.isVisible():
        return False

    for box in _boxes_around(page, widget):
        viewport = box.viewport()
        placed = QRect(widget.mapTo(viewport, QPoint(0, 0)), widget.size())

        if not viewport.rect().contains(placed):
            return False

    return True


def _column_of(kind: ViewKind) -> WorkspaceSet:
    """Return one Workspace whose top Area shows `kind`, over the parameter controls.

    Where `kind` is the parameter controls, the lower Area shows the agent
    accounting instead.
    """

    other = AGENT_ACCOUNTING if kind == PARAMETER_CONTROLS else PARAMETER_CONTROLS

    return _workspace(Orientation.COLUMN, (kind, other))


def _schematic_over_bookmarks() -> WorkspaceSet:
    """Return one Workspace: the schematic over the bookmarks in the left column of a row of four.

    The schematic takes 62% of its column. The other three Areas show the
    agent cost, the wash-in plot and the concentration chart.
    """

    column = Split(
        Orientation.COLUMN,
        (0.62, 0.38),
        (Area(AreaId(1), COMPARTMENT_SCHEMATIC), Area(AreaId(2), BOOKMARKS)),
    )
    others = (
        Area(AreaId(3), AGENT_COST),
        Area(AreaId(4), WASH_IN),
        Area(AreaId(5), CONCENTRATION_CHART),
    )
    tree = Split(Orientation.ROW, (0.25, 0.25, 0.25, 0.25), (column, *others))

    return WorkspaceSet(
        (
            Workspace(
                WorkspaceName("schematic over bookmarks"),
                Origin.mine(),
                LayoutModel((Window(tree),), AreaId(6)),
            ),
        ),
        0,
    )


def _row_of(kind: ViewKind) -> WorkspaceSet:
    """Return one Workspace whose left Area shows `kind`, beside three wide Views.

    The four Views' least widths add up to more than the window's least
    width, which the region above the page sets, so the page scrolls sideways.
    """

    others = [other for other in _WIDE if other != kind][:3]

    return _workspace(Orientation.ROW, (kind, *others))


def _workspace(orientation: Orientation, kinds: tuple[ViewKind, ...]) -> WorkspaceSet:
    """Return one Workspace of one Area for each of `kinds`, in order, sharing its room evenly."""

    areas = tuple(Area(AreaId(index + 1), kind) for index, kind in enumerate(kinds))
    tree = Split(orientation, tuple(1 / len(areas) for _ in areas), areas)

    return WorkspaceSet(
        (
            Workspace(
                WorkspaceName(f"{kinds[0]} first"),
                Origin.mine(),
                LayoutModel((Window(tree),), AreaId(len(areas) + 1)),
            ),
        ),
        0,
    )


def _paused_dashboard(
    application: QApplication,
    shown: list[SimulationView],
    workspaces: WorkspaceSet,
    size: tuple[int, int],
) -> SimulationView:
    """Return a dashboard at `size`, paused 10 minutes into a run, with a branch open.

    The branch opens at the run's last second. The page's scroll that a
    branch holds on the concentration chart is ended, so the test's own
    scrolls are the only ones.
    """

    controller = SimulationController()
    controller.start()

    while controller.snapshot().elapsed_s < 10 * SECONDS_PER_MINUTE:
        controller.advance()

    controller.pause()
    case = BranchedCase(controller)
    view = SimulationView((controller,), case=case, workspaces=workspaces)
    shown.append(view)
    view.resize(*size)
    view.show()
    application.processEvents()
    view.present(False)
    view._show_branch(case.fork_here())
    application.processEvents()
    view.present(False)
    view._release_chart_view()
    application.processEvents()

    return view
