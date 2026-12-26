"""Tests of the adapter between the layout model and the widgets, run headless.

`app/area_layout.py` is the one module that builds splitters (`PL-W9P6`).
These tests check what it promises. Each split in the model is a splitter,
and each Area holds its View. The splitters take the model's sizes. A
user's drag changes the model, and every widget follows the model. A layout
that the model rejects changes nothing. An Area whose View kind the registry
does not hold shows only the failure notice, while its neighbors draw as
usual (`PL-R1WQ`). Each Area's View is built by its registry entry's factory.
The tests also check that the adapter keeps its side of the View contract
(`PL-TH35`): every Area gets a View of its own, a View's state is kept when
the View is replaced, and every View is drawn from one tick. Each expected
size is worked out here from the pixels, never read back from the adapter.
The tests render under the `offscreen` platform that `tests/conftest.py`
selects.
"""

from collections import Counter
from collections.abc import Callable, Iterator, Mapping
from itertools import pairwise

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QPoint, QPointF, QRect, Qt
from PySide6.QtGui import QContextMenuEvent, QEnterEvent, QImage, QKeyEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QMenu,
    QScrollArea,
    QSplitter,
    QStyleFactory,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from anesthesia_sim.app import area_layout as area_layout_module
from anesthesia_sim.app.area_layout import (
    _HEADER_MARGIN_PX,
    AREA_MENU_LABEL,
    CLOSE_AREA_LABEL,
    JOIN_WITH_LABEL,
    RESIZE_LABEL,
    SPLIT_SIDE_BY_SIDE_LABEL,
    SPLIT_STACKED_LABEL,
    SWAP_WITH_LABEL,
    AreaFrame,
    AreaLayout,
    AreaMenu,
    AreaNotice,
    AreaOperation,
    JoinPreview,
    SplitPreview,
    SwapPreview,
    ViewChooser,
    _AreaHandle,
)
from anesthesia_sim.app.chart_frame import RunInput, assemble_chart_frame
from anesthesia_sim.app.chart_time_base import ChartWindow, time_base_for_span
from anesthesia_sim.app.compartment_selection import CompartmentSelection
from anesthesia_sim.app.controller import SimulationController
from anesthesia_sim.app.dashboard_frame import run_label
from anesthesia_sim.app.formatting import ChartCeiling
from anesthesia_sim.app.preferences import Preferences
from anesthesia_sim.app.qt_widgets import ordinary_spaces, wrapped_lines
from anesthesia_sim.app.run_presentation import ShownFrame, ValuesStanding, shown_drawn
from anesthesia_sim.app.run_series import COMPARTMENT_QUANTITIES
from anesthesia_sim.app.theme import (
    AREA_HANDLE_LINE_WIDTH,
    AREA_HANDLE_WIDTH,
    AREA_KEYBOARD_STEP,
    CONTROL_BORDER_WIDTH,
    MENU_ARROW_ROOM,
    PRIMARY,
    VIEW_CHOOSER_PADDING_LEFT,
)
from anesthesia_sim.app.view_contract import (
    STATE_VERSION_KEY,
    AreaName,
    CasePresentation,
    FrameRequest,
    MarksPresentation,
    PreferencesInForce,
    SavedState,
    ViewContext,
    ViewRequests,
    ViewScope,
    ViewTick,
)
from anesthesia_sim.app.view_registry import (
    COMPARTMENT_SCHEMATIC,
    REGISTERED,
    RegisteredView,
    RetiredTag,
    registry,
    retirements,
)
from anesthesia_sim.layout.exceptions import InvalidLayout
from anesthesia_sim.layout.model import Handle, LayoutModel
from anesthesia_sim.layout.run_identity import RunId, SessionToken
from anesthesia_sim.layout.sizing import Apportionment, PixelSize, TooSmall, apportion
from anesthesia_sim.layout.tree import Area, AreaId, Node, Orientation, Split, ViewKind, Window

_VIEW = ViewKind("test_view")
_UNKNOWN = ViewKind("retired_view")

# Every test View built, in the order it was built. `_forget_the_views` empties
# it before each test.
_BUILT: list[_TestView] = []

# Every test View refreshed, in the order the adapter refreshed it.
_REFRESHED: list[_TestView] = []

# A View asks the dashboard for nothing here.
_REQUESTS = ViewRequests(
    frame=lambda: None,
    compartment=lambda _quantity, _shown: None,
    agent_cost_unit=lambda _unit: None,
    chart_ceiling=lambda _ceiling: None,
    agent_price=lambda _agent, _price: None,
    refused_entries_discard=lambda: None,
    adjustment_start=lambda _run: None,
    setting=lambda _run, _control, _value, _input: None,
    preview=lambda _run, _control, _value: None,
    preview_end=lambda _run, _control: None,
    typed_setting_refused=lambda _run, _refusal: None,
    mark_entry=lambda _entry: None,
    mark_edit=lambda _button, _entry: None,
    mark_remove=lambda _button, _row: None,
    mark_undo=lambda: None,
    branch_point=lambda _point: None,
    branch=lambda: None,
    branch_here=lambda: None,
)
_PREFERENCES = PreferencesInForce(
    Preferences(), None, chart_ceiling_unsaved=False, preferences_file_unused=False
)


#: The case's panels for a tick here: no marks listed yet, and no case to branch.
_NO_CASE = CasePresentation(MarksPresentation(None, None, None, None, None), None)


class _TestView(QWidget):
    """A View that draws nothing, and records what it was built from and shown.

    Args:
        context: What the View is built from.
    """

    def __init__(self, context: ViewContext) -> None:
        super().__init__()
        self.context = context
        self.ticks: list[ViewTick] = []
        self.request: FrameRequest | None = None
        # What `refresh` raises once it has recorded the tick, or None to raise nothing.
        self.failure: Exception | None = None
        self.setting = 0
        # What the View shows. A test of a View of the case sets it.
        self.scope = ViewScope.RUNS
        # Each name the View was told its Area has, in the order it was told.
        self.area_names: list[AreaName] = []
        # Small enough that Qt's own minimum never stops a drag here.
        self.setMinimumSize(10, 10)
        _BUILT.append(self)

        if context.saved_state is not None:
            setting = context.saved_state["setting"]
            assert isinstance(setting, int)
            self.setting = setting

    def refresh(self, tick: ViewTick) -> None:
        self.ticks.append(tick)
        _REFRESHED.append(self)

        if self.failure is not None:
            raise self.failure

    @property
    def owes_a_frame(self) -> bool:
        return not self.ticks

    def frame_request(self) -> FrameRequest | None:
        return self.request

    def save_state(self) -> SavedState:
        return {STATE_VERSION_KEY: 1, "setting": self.setting}

    def painted_strings(self) -> tuple[str, ...]:
        return (f"painted {self.setting}",)

    def name_controls(self, area: AreaName) -> None:
        self.area_names.append(area)


class _OtherView(_TestView):
    """The View of `_OTHER`, told apart from `_TestView` by its class."""


class _ThirdView(_TestView):
    """The View of `_THIRD`."""


# The tests draw a View kind of their own, so they register it themselves.
_REGISTERED = registry(RegisteredView(_VIEW, "Test view", _TestView))

# A container of this size leaves 800 px for the children of a split of two,
# once the 8 px handle is taken out, so a fraction converts directly to pixels.
# A quarter of 800 px is wider than an Area's header, and an Area is never
# drawn narrower than its header (`PL-K285`).
_SIDE_PX = 800 + AREA_HANDLE_WIDTH


def _area(number: int) -> Area:
    return Area(AreaId(number), _VIEW)


def _layout(tree: Node, next_id: int) -> LayoutModel:
    return LayoutModel((Window(tree),), AreaId(next_id))


def _row(sizes: tuple[float, ...], *children: Node) -> Split:
    return Split(Orientation.ROW, sizes, children)


def _column(sizes: tuple[float, ...], *children: Node) -> Split:
    return Split(Orientation.COLUMN, sizes, children)


@pytest.fixture(scope="module")
def application() -> Iterator[QApplication]:
    existing = QApplication.instance()

    yield existing if isinstance(existing, QApplication) else QApplication([])


@pytest.fixture(autouse=True)
def _forget_the_views() -> Iterator[None]:
    _BUILT.clear()
    _REFRESHED.clear()
    yield
    _BUILT.clear()
    _REFRESHED.clear()


@pytest.fixture
def shown(application: QApplication) -> Iterator[list[AreaLayout]]:
    """Collect every container that a test shows, and close each one after the test."""

    containers: list[AreaLayout] = []
    yield containers

    for container in containers:
        container.close()
        container.deleteLater()

    application.processEvents()


def _show(
    application: QApplication,
    shown: list[AreaLayout],
    model: LayoutModel,
    size: tuple[int, int] = (_SIDE_PX, _SIDE_PX),
) -> AreaLayout:
    container = AreaLayout(model, _REQUESTS, registered=_REGISTERED)
    container.resize(*size)
    container.show()
    application.processEvents()
    shown.append(container)

    return container


def _splitters(container: AreaLayout) -> dict[tuple[int, ...], QSplitter]:
    """Return each splitter in the container, keyed by the path of the split it draws."""

    return {splitter.path: splitter for splitter in container.findChildren(QSplitter)}  # type: ignore[attr-defined]


def _drag(application: QApplication, splitter: QSplitter, index: int, by_px: int) -> None:
    """Drag `splitter`'s handle `index` by `by_px` along the splitter's axis, as a mouse does."""

    handle = splitter.handle(index)
    start = handle.rect().center()
    step = (
        QPoint(by_px, 0)
        if splitter.orientation() == Qt.Orientation.Horizontal
        else QPoint(0, by_px)
    )
    QTest.mousePress(handle, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
    QTest.mouseMove(handle, start + step)
    QTest.mouseRelease(
        handle, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start + step
    )
    application.processEvents()


def _content(widget: QWidget) -> QWidget:
    """Return what the Area `widget` shows under its header: its View or its notice."""

    assert isinstance(widget, AreaFrame), f"{widget!r} is not an Area's frame"

    return widget.content


def _tree(container: AreaLayout) -> Node:
    return container.model.windows[0].tree


def _primary_pixels(image: QImage) -> int:
    return sum(
        1
        for x in range(image.width())
        for y in range(image.height())
        if image.pixelColor(x, y).name().upper() == PRIMARY.upper()
    )


# ------------------------------------------------------------ building


def test_each_split_is_a_splitter_and_each_area_its_view(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """A column holding a row of Areas 1 and 2 above Area 3 is two splitters, nested."""

    model = _layout(_column((0.5, 0.5), _row((0.5, 0.5), _area(1), _area(2)), _area(3)), 4)
    container = _show(application, shown, model)
    splitters = _splitters(container)

    assert set(splitters) == {(), (0,)}
    assert splitters[()].orientation() == Qt.Orientation.Vertical
    assert splitters[(0,)].orientation() == Qt.Orientation.Horizontal
    assert splitters[()].widget(0) is splitters[(0,)]
    assert len(_BUILT) == 3
    assert _content(splitters[(0,)].widget(0)) is _BUILT[0]
    assert _content(splitters[(0,)].widget(1)) is _BUILT[1]
    assert _content(splitters[()].widget(1)) is _BUILT[2]
    assert container.views() == tuple(_BUILT)


def test_every_handle_is_live_and_no_area_can_be_dragged_to_nothing(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """The handles v0.4.26 built inert are enabled, at `PL-RQT1`'s width, with split cursors."""

    model = _layout(_column((0.5, 0.5), _row((0.5, 0.5), _area(1), _area(2)), _area(3)), 4)
    splitters = _splitters(_show(application, shown, model))
    cursors = {(): Qt.CursorShape.SplitVCursor, (0,): Qt.CursorShape.SplitHCursor}

    for path, splitter in splitters.items():
        assert not splitter.childrenCollapsible()
        assert splitter.handleWidth() == AREA_HANDLE_WIDTH
        assert splitter.handle(1).isEnabled()
        assert splitter.handle(1).cursor().shape() == cursors[path]


def test_a_layout_of_one_area_is_its_view_alone(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    container = _show(application, shown, LayoutModel.single_area(_VIEW))

    assert _splitters(container) == {}
    (view,) = _BUILT
    # An Area holds its View in a scroll box under the header (`PL-CBYS`).
    scroll = container.frame(AreaId(1)).view_scroll
    assert scroll is not None and scroll.widget() is view
    assert scroll.parentWidget() is container.frame(AreaId(1)).body
    assert container.frame(AreaId(1)).parentWidget() is container
    assert view.isVisible()


def test_the_splitters_take_the_sizes_the_model_holds(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """A quarter and three quarters of 800 px are 200 px and 600 px."""

    container = _show(application, shown, _layout(_row((0.25, 0.75), _area(1), _area(2)), 3))

    assert _splitters(container)[()].sizes() == [200, 600]


def test_a_layout_of_two_windows_is_refused() -> None:
    """This build opens one window, so an Area in a second would not be drawn at all."""

    model = LayoutModel((Window(_area(1)), Window(_area(2))), AreaId(3))

    with pytest.raises(InvalidLayout, match="draws one window, and the layout holds 2"):
        AreaLayout(model, _REQUESTS, registered=_REGISTERED)


def test_a_refused_layout_leaves_no_widget_behind(application: QApplication) -> None:
    """`PL-Q18P`: the layout is refused before any widget is built, so nothing half-built is left.

    The test keeps the exception that refused the layout while it counts the
    widgets. The exception's traceback holds the constructor's frame, so a
    widget built before the refusal would still exist at this point. Such a
    widget is destroyed only once nothing holds that traceback. That can happen
    during another test, which is how a test worker crashed on `main`.

    It looks only for widgets that did not exist before the refusal. A count
    of every widget also changed when another test's widget was destroyed
    meanwhile, which failed a pull request that left nothing behind
    (`PL-F4T4`).
    """

    model = LayoutModel((Window(_area(1)), Window(_area(2))), AreaId(3))
    before = set(QApplication.allWidgets())

    with pytest.raises(InvalidLayout, match="draws one window, and the layout holds 2") as refused:
        AreaLayout(model, _REQUESTS, registered=_REGISTERED)

    assert [widget for widget in QApplication.allWidgets() if widget not in before] == []
    del refused


# --------------------------------------------------------- a user's drag


def test_a_drag_on_a_border_changes_the_layout_model(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """Dragging the border 200 px right of the middle of 800 px leaves it three quarters across."""

    container = _show(application, shown, _layout(_row((0.5, 0.5), _area(1), _area(2)), 3))
    changed: list[LayoutModel] = []
    container.layout_changed.connect(changed.append)

    _drag(application, _splitters(container)[()], 1, 200)

    tree = _tree(container)
    assert isinstance(tree, Split)
    assert tree.sizes == pytest.approx((0.75, 0.25), abs=1 / 800)
    assert changed == [container.model]
    assert _splitters(container)[()].sizes() == [600, 200]


def test_a_drag_moves_every_handle_on_the_dragged_line(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """Two rows stacked, each split at the middle: dragging the top border moves the bottom one.

    The two borders are one line, as they are one edge in Blender, so the
    model moves both (`PL-5HSG`). The bottom splitter's widgets follow the
    model, even though nobody dragged that splitter.
    """

    model = _layout(
        _column(
            (0.5, 0.5), _row((0.5, 0.5), _area(1), _area(2)), _row((0.5, 0.5), _area(3), _area(4))
        ),
        5,
    )
    container = _show(application, shown, model)
    splitters = _splitters(container)

    _drag(application, splitters[(0,)], 1, -200)

    tree = _tree(container)
    assert isinstance(tree, Split)

    for row in tree.children:
        assert isinstance(row, Split)
        assert row.sizes == pytest.approx((0.25, 0.75), abs=1 / 800)

    assert splitters[(0,)].sizes() == [200, 600]
    assert splitters[(1,)].sizes() == [200, 600]


def test_a_drag_leaves_a_border_on_another_line_where_it_was(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """The bottom border, at 0.7, is not on the top border's line at 0.5, so it stays."""

    model = _layout(
        _column(
            (0.5, 0.5), _row((0.5, 0.5), _area(1), _area(2)), _row((0.7, 0.3), _area(3), _area(4))
        ),
        5,
    )
    container = _show(application, shown, model)
    splitters = _splitters(container)

    _drag(application, splitters[(0,)], 1, -200)

    tree = _tree(container)
    assert isinstance(tree, Split)
    bottom = tree.children[1]
    assert isinstance(bottom, Split)
    assert bottom.sizes == (0.7, 0.3)
    assert splitters[(1,)].sizes() == [560, 240]


def _press(
    handle: QWidget, modifier: Qt.KeyboardModifier = Qt.KeyboardModifier.NoModifier
) -> QPoint:
    start = handle.rect().center()
    QTest.mousePress(handle, Qt.MouseButton.LeftButton, modifier, start)

    return start


def _along(splitter: QSplitter, by_px: int) -> QPoint:
    if splitter.orientation() == Qt.Orientation.Horizontal:
        return QPoint(by_px, 0)

    return QPoint(0, by_px)


_PAST_A_NEIGHBOUR = _layout(
    _column(
        (0.5, 0.5),
        _row((0.5, 0.5), _area(1), _area(2)),
        _row((0.5, 0.3, 0.2), _area(3), _area(4), _area(5)),
    ),
    6,
)


def test_a_drag_stops_where_a_neighbour_reaches_its_least_size_and_its_line_turns_warning(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """`PL-RQT1` Q3: the border goes no further, and both handles on its line say so.

    The bottom row's first border is on the top border's line, so it moves
    with it. Area 4 lies between that border and the next one, at 0.8 of
    the window. A drag of 300 px to the right would carry the line to 0.875,
    past 0.8. So the line stops where Area 4 is as narrow as Qt would draw
    it, the minimum size set on Area 4's frame. The bottom row has two
    handles, so its three Areas share the container's width less 16 px, and
    the line stops that minimum's share of those pixels short of 0.8
    (`PL-501T`).
    """

    container = _show(application, shown, _PAST_A_NEIGHBOUR)
    splitters = _splitters(container)
    top, bottom = splitters[(0,)].handle(1), splitters[(1,)].handle(1)
    least = container.frame(AreaId(4)).minimumWidth()
    shared_px = container.width() - 2 * AREA_HANDLE_WIDTH
    expected = 0.8 - least / shared_px
    assert isinstance(top, _AreaHandle) and isinstance(bottom, _AreaHandle)

    start = _press(top)
    back = top.mapToGlobal(start + _along(splitters[(0,)], 10))
    QTest.mouseMove(top, start + _along(splitters[(0,)], 300))
    application.processEvents()

    # A numerical limit of one pixel of the shared width: the splitter rounds each
    # Area to whole pixels, so the stop is found to within a pixel (`pixel_sizes`).
    one_pixel = 1 / shared_px
    assert container.model.position(Handle(0, (0,), 0)) == pytest.approx(expected, abs=one_pixel)
    assert container.model.position(Handle(0, (1,), 0)) == pytest.approx(expected, abs=one_pixel)
    assert splitters[(1,)].sizes()[1] == least
    assert top.lit and top.warning
    assert bottom.lit and bottom.warning
    assert not splitters[()].handle(1).lit

    # The handle has moved, and QTest places the pointer relative to it.
    QTest.mouseMove(top, top.mapFromGlobal(back))
    application.processEvents()

    assert not top.warning
    assert container.model.position(Handle(0, (0,), 0)) == pytest.approx(410 / 800)

    QTest.mouseRelease(
        top, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start + QPoint(10, 0)
    )
    application.processEvents()

    assert not top.warning and not bottom.warning


def test_a_drag_with_shift_moves_only_the_border_under_the_pointer(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """The two rows' borders are one line, but with Shift held only the top one moves."""

    model = _layout(
        _column(
            (0.5, 0.5), _row((0.5, 0.5), _area(1), _area(2)), _row((0.5, 0.5), _area(3), _area(4))
        ),
        5,
    )
    container = _show(application, shown, model)
    splitters = _splitters(container)
    top, bottom = splitters[(0,)].handle(1), splitters[(1,)].handle(1)
    assert isinstance(top, _AreaHandle) and isinstance(bottom, _AreaHandle)

    start = _press(top, Qt.KeyboardModifier.ShiftModifier)
    QTest.mouseMove(top, start + QPoint(-200, 0))
    application.processEvents()

    assert top.lit and not bottom.lit

    QTest.mouseRelease(
        top, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier, start + QPoint(-200, 0)
    )
    application.processEvents()

    tree = _tree(container)
    assert isinstance(tree, Split)
    upper, lower = tree.children
    assert isinstance(upper, Split) and isinstance(lower, Split)
    assert upper.sizes == pytest.approx((0.25, 0.75), abs=1 / 800)
    assert lower.sizes == (0.5, 0.5)
    assert splitters[(0,)].sizes() == [200, 600]
    assert splitters[(1,)].sizes() == [400, 400]


def test_escape_returns_a_border_drag_to_where_it_started(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """The Areas followed the pointer live, so Escape announces the layout it returns to."""

    model = _layout(_row((0.5, 0.5), _area(1), _area(2)), 3)
    container = _show(application, shown, model)
    changed: list[LayoutModel] = []
    container.layout_changed.connect(changed.append)
    splitter = _splitters(container)[()]
    handle = splitter.handle(1)

    start = _press(handle)
    QTest.mouseMove(handle, start + QPoint(200, 0))
    application.processEvents()

    assert splitter.sizes() == [600, 200]

    QTest.keyClick(handle, Qt.Key.Key_Escape)
    QTest.mouseRelease(
        handle, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start + QPoint(200, 0)
    )
    application.processEvents()

    assert container.model == model
    assert splitter.sizes() == [400, 400]
    assert changed[-1] == model and len(changed) == 2


def test_a_resize_keeps_the_fractions_and_changes_no_model(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """After a drag to three quarters, a window twice as wide draws 1200 px and 400 px."""

    container = _show(application, shown, _layout(_row((0.5, 0.5), _area(1), _area(2)), 3))
    _drag(application, _splitters(container)[()], 1, 200)
    dragged = container.model
    changed: list[LayoutModel] = []
    container.layout_changed.connect(changed.append)

    container.resize(1600 + AREA_HANDLE_WIDTH, _SIDE_PX)
    application.processEvents()

    assert container.model == dragged
    assert changed == []
    assert _splitters(container)[()].sizes() == [1200, 400]


# ---------------------------------------------------- a layout set in code


def test_new_sizes_keep_every_view_where_it_is(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    container = _show(application, shown, _layout(_row((0.5, 0.5), _area(1), _area(2)), 3))
    splitter = _splitters(container)[()]
    changed: list[LayoutModel] = []
    container.layout_changed.connect(changed.append)

    resized = container.model.resize(Handle(0, (), 0), 0.25)
    container.set_model(resized)
    application.processEvents()

    assert container.model == resized
    assert _splitters(container)[()] is splitter
    assert splitter.sizes() == [200, 600]
    assert changed == []
    assert len(_BUILT) == 2


def test_a_swap_moves_each_view_to_the_other_area(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """The splitters are built again, and each View is moved, not made again."""

    container = _show(application, shown, _layout(_row((0.25, 0.75), _area(1), _area(2)), 3))
    first, second = _BUILT

    container.set_model(container.model.swap(AreaId(1), AreaId(2)))
    application.processEvents()
    splitter = _splitters(container)[()]

    assert _content(splitter.widget(0)) is second
    assert _content(splitter.widget(1)) is first
    assert first.isVisible() and second.isVisible()
    assert splitter.sizes() == [200, 600]
    assert _BUILT == [first, second]


def test_a_view_the_new_layout_does_not_hold_leaves_the_container(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """Joining Area 2 into Area 1 leaves one View, and the other View is taken out and deleted."""

    container = _show(application, shown, _layout(_row((0.5, 0.5), _area(1), _area(2)), 3))
    kept, removed = _BUILT
    deleted: list[bool] = []
    removed.destroyed.connect(lambda: deleted.append(True))

    container.set_model(container.model.join(AreaId(1), AreaId(2)))
    application.processEvents()

    assert _splitters(container) == {}
    scroll = container.frame(AreaId(1)).view_scroll
    assert scroll is not None and scroll.widget() is kept
    assert removed.parentWidget() is None
    assert container.views() == (kept,)

    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    assert deleted, "the View no Area shows was kept alive"


# ------------------------------------------------- an unknown View kind

# The notice's two lines, written out here rather than read from the module
# that writes them (`PL-DB5G` Q2).
_NOTICE_TITLE = "This Area's View is not in this build."
_NOTICE_BODY = (
    "It was saved as the View kind 'retired_view'. This build does not know it. "
    "Choose a View from the menu above. The saved name is kept until you do."
)


def _texts(widget: QWidget) -> list[str]:
    """Return every string that `widget` and its descendants show, in the order they were built."""

    return [
        ordinary_spaces(label.text()) for label in widget.findChildren(QLabel) if label.isVisible()
    ]


def test_an_area_of_an_unknown_kind_shows_the_notice_and_nothing_else(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """The middle Area of three fails alone, and its neighbors draw their Views."""

    model = _layout(_row((0.25, 0.5, 0.25), _area(1), Area(AreaId(2), _UNKNOWN), _area(3)), 4)
    container = _show(application, shown, model, (800 + 2 * AREA_HANDLE_WIDTH, 400))
    splitter = _splitters(container)[()]
    notice = _content(splitter.widget(1))

    assert _content(splitter.widget(0)) is _BUILT[0]
    assert _content(splitter.widget(2)) is _BUILT[1]
    assert isinstance(notice, AreaNotice)
    assert notice.isVisible()
    assert _texts(notice) == [_NOTICE_TITLE, _NOTICE_BODY]
    assert len(_BUILT) == 2
    assert splitter.sizes() == [200, 400, 200]


def test_the_model_keeps_the_unknown_kind_so_a_save_writes_back_what_was_read(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """A drag beside the failed Area changes its size and never its kind."""

    model = _layout(_row((0.5, 0.5), _area(1), Area(AreaId(2), _UNKNOWN)), 3)
    container = _show(application, shown, model)

    _drag(application, _splitters(container)[()], 1, 100)

    assert container.model.unknown_kinds(_REGISTERED.keys()) == (Area(AreaId(2), _UNKNOWN),)
    assert container.model != model


def test_a_layout_of_one_unknown_area_is_the_notice_alone(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    container = _show(application, shown, _layout(Area(AreaId(1), _UNKNOWN), 2))

    assert _splitters(container) == {}
    assert [type(child) for child in container.findChildren(AreaNotice)] == [AreaNotice]
    assert _texts(container) == [_NOTICE_TITLE, _NOTICE_BODY]
    assert _BUILT == []


def test_a_rebuild_deletes_the_notices_the_old_layout_drew(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """Replacing the failed Area's layout leaves no notice behind, not even a hidden one."""

    model = _layout(_row((0.5, 0.5), _area(1), Area(AreaId(2), _UNKNOWN)), 3)
    container = _show(application, shown, model)

    container.set_model(_layout(_row((0.5, 0.5), _area(1), _area(2)), 3))
    application.processEvents()

    assert container.findChildren(AreaNotice) == []
    assert _content(_splitters(container)[()].widget(1)) is _BUILT[-1]
    assert len(_BUILT) == 2


def test_the_default_registry_holds_no_test_kind(application: QApplication) -> None:
    """Built with the shipped registry, the adapter draws a test-only kind as a failure."""

    container = AreaLayout(_layout(_area(1), 2), _REQUESTS)

    try:
        assert len(container.findChildren(AreaNotice)) == 1
        assert _BUILT == []
    finally:
        container.deleteLater()


# ------------------------------------------------------------- the handle


def test_a_handle_draws_nothing_at_rest_and_lights_its_whole_line_under_the_pointer(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """`PL-RQT1` Q1 and Q2: a gap at rest, and a line on every handle a drag would move.

    The top and bottom borders are one line, so the pointer over the top one
    lights both, while the column's own handle, on another line, stays dark.
    """

    model = _layout(
        _column(
            (0.5, 0.5), _row((0.5, 0.5), _area(1), _area(2)), _row((0.5, 0.5), _area(3), _area(4))
        ),
        5,
    )
    splitters = _splitters(_show(application, shown, model))
    top, bottom, across = (splitters[path].handle(1) for path in ((0,), (1,), ()))

    assert [_primary_pixels(handle.grab().toImage()) for handle in (top, bottom, across)] == [
        0,
        0,
        0,
    ]

    point = QPointF(top.rect().center())
    QApplication.sendEvent(top, QEnterEvent(point, point, point))

    # A 2 px line down the whole height of each lit handle, and none across.
    assert [_primary_pixels(handle.grab().toImage()) for handle in (top, bottom, across)] == [
        AREA_HANDLE_LINE_WIDTH * top.height(),
        AREA_HANDLE_LINE_WIDTH * bottom.height(),
        0,
    ]

    QApplication.sendEvent(top, QEvent(QEvent.Type.Leave))

    assert [_primary_pixels(handle.grab().toImage()) for handle in (top, bottom, across)] == [
        0,
        0,
        0,
    ]


# ------------------------------------------------- the header and the chooser

_OTHER = ViewKind("other_view")
_THIRD = ViewKind("third_view")

# Three kinds, so that a correct order in the chooser, and its one checked
# entry, can be told apart from an order or a check that only happens to match.
_THREE = registry(
    RegisteredView(_VIEW, "Test view", _TestView),
    RegisteredView(_OTHER, "Other view", _OtherView),
    RegisteredView(_THIRD, "Third view", _ThirdView),
)


def _show_with(
    application: QApplication,
    shown: list[AreaLayout],
    model: LayoutModel,
    registered: Mapping[str, RegisteredView] = _THREE,
    retired: Mapping[str, RetiredTag] | None = None,
) -> AreaLayout:
    container = AreaLayout(
        model, _REQUESTS, registered=registered, retired={} if retired is None else retired
    )
    container.resize(800 + AREA_HANDLE_WIDTH, 400)
    container.show()
    application.processEvents()
    shown.append(container)

    return container


def _entries(chooser: ViewChooser) -> list[tuple[str, bool]]:
    menu = chooser.menu()
    assert menu is not None

    return [(action.text(), action.isChecked()) for action in menu.actions()]


def _pick(application: QApplication, chooser: ViewChooser, title: str) -> None:
    """Trigger the chooser's menu entry `title`, as a user's click on it does."""

    menu = chooser.menu()
    assert menu is not None
    (action,) = [action for action in menu.actions() if action.text() == title]
    action.trigger()
    application.processEvents()


def test_every_area_has_a_header_whose_chooser_names_its_view(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """`PL-MS34` Q2: the chooser is the header's first control and shows the View's title."""

    model = _layout(_row((0.5, 0.5), Area(AreaId(1), _VIEW), Area(AreaId(2), _OTHER)), 3)
    container = _show_with(application, shown, model)

    for area_id, title in ((1, "Test view"), (2, "Other view")):
        frame = container.frame(AreaId(area_id))

        assert frame.chooser.text() == title
        assert frame.header.layout().itemAt(0).widget() is frame.chooser
        assert frame.header.isVisible() and frame.chooser.isVisible()
        assert frame.view_scroll is not None
        assert frame.header.geometry().bottom() < frame.view_scroll.geometry().top()
        assert frame.chooser.focusPolicy() == Qt.FocusPolicy.StrongFocus


def test_the_chooser_lists_every_registered_kind_in_order_with_the_current_one_checked(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """`PL-RBXL` Q2: a plain menu in registry order, whatever the layout names."""

    model = _layout(_row((0.5, 0.5), Area(AreaId(1), _OTHER), Area(AreaId(2), _OTHER)), 3)
    container = _show_with(application, shown, model)

    assert _entries(container.frame(AreaId(1)).chooser) == [
        ("Test view", False),
        ("Other view", True),
        ("Third view", False),
    ]


def test_choosing_a_view_sets_it_in_that_area_and_nowhere_else(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    model = _layout(_row((0.5, 0.5), Area(AreaId(1), _VIEW), Area(AreaId(2), _VIEW)), 3)
    container = _show_with(application, shown, model)
    changed: list[LayoutModel] = []
    container.layout_changed.connect(changed.append)
    replaced = container.frame(AreaId(1)).content
    kept = container.frame(AreaId(2)).content

    _pick(application, container.frame(AreaId(1)).chooser, "Other view")

    expected = _layout(_row((0.5, 0.5), Area(AreaId(1), _OTHER), Area(AreaId(2), _VIEW)), 3)
    assert container.model == expected
    assert changed == [expected]
    assert isinstance(container.frame(AreaId(1)).content, _OtherView)
    assert container.frame(AreaId(1)).chooser.text() == "Other view"
    assert container.frame(AreaId(2)).content is kept
    assert replaced.parentWidget() is None


def test_choosing_the_view_already_shown_changes_nothing(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    model = _layout(_row((0.5, 0.5), Area(AreaId(1), _VIEW), Area(AreaId(2), _OTHER)), 3)
    container = _show_with(application, shown, model)
    frame = container.frame(AreaId(1))
    changed: list[LayoutModel] = []
    container.layout_changed.connect(changed.append)

    _pick(application, frame.chooser, "Test view")

    assert container.model == model
    assert changed == []
    assert container.frame(AreaId(1)) is frame


def test_two_areas_of_one_kind_each_get_a_view_of_their_own(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """`PL-TH35` Q8: the factory builds a View for each Area, so neither Area is a notice."""

    model = _layout(_row((0.5, 0.5), _area(1), _area(2)), 3)
    container = _show_with(application, shown, model)
    first, second = (container.frame(AreaId(n)).content for n in (1, 2))

    assert isinstance(first, _TestView) and isinstance(second, _TestView)
    assert first is not second
    assert container.findChildren(AreaNotice) == []
    assert first.isVisible() and second.isVisible()


def _area_widget_names(frame: AreaFrame) -> tuple[str, ...]:
    """Return what a screen reader calls an Area's chooser, its scroll box and its four corners."""

    assert frame.view_scroll is not None

    return (
        frame.chooser.accessibleName(),
        frame.view_scroll.accessibleName(),
        *(zone.accessibleName() for zone in frame.corners),
    )


def _named(title: str) -> tuple[str, ...]:
    """The names `_area_widget_names` returns for an Area called `title`, written out here."""

    return (
        title,
        title,
        f"Area corner, {title}, top left",
        f"Area corner, {title}, top right",
        f"Area corner, {title}, bottom left",
        f"Area corner, {title}, bottom right",
    )


def _border_names(container: AreaLayout) -> dict[tuple[int, ...], list[str]]:
    """Return what a screen reader calls each border, keyed by the path of its splitter."""

    return {
        path: [splitter.handle(index).accessibleName() for index in range(1, splitter.count())]
        for path, splitter in _splitters(container).items()
    }


def test_each_area_is_named_by_its_view_and_numbered_among_areas_of_the_same_kind(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """`PL-XV64`: two Areas of one kind are told apart, and each border names the pane before it.

    The Areas are numbered through the layout's splits, the left or upper part
    of each split first, and an Area alone of its kind has no number. The
    W3C's "Window Splitter" pattern names a border by the pane whose size it
    sets, which here is the pane before it. The name says which
    side of that pane the border lies on: to its right in a row, below it in a
    column.
    """

    model = _layout(
        _row((0.5, 0.5), _area(1), _column((0.5, 0.5), Area(AreaId(2), _OTHER), _area(3))), 4
    )
    container = _show_with(application, shown, model)
    first, second, third = (container.frame(AreaId(number)) for number in (1, 2, 3))

    assert _area_widget_names(first) == _named("Test view 1")
    assert _area_widget_names(second) == _named("Other view")
    assert _area_widget_names(third) == _named("Test view 2")
    assert _border_names(container) == {
        (): ["Area border, right of Test view 1"],
        (1,): ["Area border, below Other view"],
    }

    for frame, name in ((first, AreaName("Test view", 1)), (third, AreaName("Test view", 2))):
        assert isinstance(frame.content, _TestView)
        assert frame.content.area_names[-1] == name


def test_after_a_swap_the_areas_are_numbered_by_their_new_places_not_by_their_ids(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """`PL-XV64`: the Areas are numbered from the left, whatever ids they carry.

    A split gives the new Area the next id and puts it after the one it came
    from, so before a swap the ids and the places count the same way. Swapping
    the outer two of three Areas makes them count opposite ways. The Area with
    id 3 now sits on the left and is "Test view 1", and the View that moved
    with Area 1 to the right is told that it is now "Test view 3".
    """

    model = _layout(_row((0.25, 0.5, 0.25), _area(1), _area(2), _area(3)), 4)
    container = _show_with(application, shown, model)
    moved = container.frame(AreaId(1)).content
    assert isinstance(moved, _TestView)
    assert moved.area_names[-1] == AreaName("Test view", 1)

    container.set_model(container.model.swap(AreaId(1), AreaId(3)))
    application.processEvents()

    assert _area_widget_names(container.frame(AreaId(3))) == _named("Test view 1")
    assert _area_widget_names(container.frame(AreaId(2))) == _named("Test view 2")
    assert _area_widget_names(container.frame(AreaId(1))) == _named("Test view 3")
    assert _border_names(container) == {
        (): ["Area border, right of Test view 1", "Area border, right of Test view 2"]
    }
    assert container.frame(AreaId(1)).content is moved
    assert moved.area_names[-1] == AreaName("Test view", 3)


def test_the_names_are_worked_out_again_when_a_view_is_changed_and_an_area_closed(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """A change of View renumbers the Areas, and a kept View is told its Area's new name.

    The Area that keeps its View is told it is "Test view" once no other Area
    shows that kind, and the two Areas that now show "Other view" are
    numbered. Closing one of those leaves the other with no number again.
    """

    model = _layout(_row((0.5, 0.5), _area(1), _area(2)), 3)
    container = _show_with(application, shown, model)
    kept = container.frame(AreaId(1)).content
    assert isinstance(kept, _TestView)
    assert kept.area_names[-1] == AreaName("Test view", 1)

    container.choose_view(AreaId(2), _OTHER)
    application.processEvents()

    assert container.frame(AreaId(1)).content is kept
    assert kept.area_names[-1] == AreaName("Test view")
    assert _area_widget_names(container.frame(AreaId(1))) == _named("Test view")
    assert _area_widget_names(container.frame(AreaId(2))) == _named("Other view")
    assert _border_names(container) == {(): ["Area border, right of Test view"]}

    container.set_model(
        _layout(
            _row((1 / 3, 1 / 3, 1 / 3), _area(1), *(Area(AreaId(n), _OTHER) for n in (2, 3))), 4
        )
    )
    application.processEvents()

    assert [container.frame(AreaId(n)).chooser.accessibleName() for n in (1, 2, 3)] == [
        "Test view",
        "Other view 1",
        "Other view 2",
    ]
    assert _border_names(container) == {
        (): ["Area border, right of Test view", "Area border, right of Other view 1"]
    }

    (close,) = [
        operation
        for operation in container.operations(AreaId(3))
        if operation.label == CLOSE_AREA_LABEL
    ]
    container.perform(close)
    application.processEvents()

    assert [container.frame(AreaId(n)).chooser.accessibleName() for n in (1, 2)] == [
        "Test view",
        "Other view",
    ]


def test_a_border_after_a_pane_of_three_areas_names_all_three_with_a_serial_comma(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """A pane of three or more Areas is named as a list, with a comma before its last "and".

    The border after the whole pane says that it lies to the right of all
    three, and each border inside the pane says that it lies below one Area.
    So the border after the pane is not taken for a border between its Areas.
    """

    pane = _column(
        (1 / 3, 1 / 3, 1 / 3), _area(1), Area(AreaId(2), _OTHER), Area(AreaId(3), _THIRD)
    )
    container = _show_with(application, shown, _layout(_row((0.5, 0.5), pane, _area(4)), 5))

    assert _border_names(container) == {
        (): ["Area border, right of Test view 1, Other view, and Third view"],
        (0,): ["Area border, below Test view 1", "Area border, below Other view"],
    }


def test_a_border_after_a_pane_of_two_areas_joins_their_names_with_and_alone(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """A pane of two Areas is named "Test view 1 and Other view", with no comma before the "and"."""

    pane = _column((0.5, 0.5), _area(1), Area(AreaId(2), _OTHER))
    container = _show_with(application, shown, _layout(_row((0.5, 0.5), pane, _area(3)), 4))

    assert _border_names(container) == {
        (): ["Area border, right of Test view 1 and Other view"],
        (0,): ["Area border, below Test view 1"],
    }


def test_a_view_replaced_and_chosen_again_comes_back_with_its_state(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """A replaced View's state is kept under its Area and kind (`PL-TH35` Q10).

    Area 2 shows the same kind and keeps its own setting. So the test shows
    that the state is kept apart by Area as well as by kind.
    """

    model = _layout(_row((0.5, 0.5), _area(1), _area(2)), 3)
    container = _show_with(application, shown, model)
    first = container.frame(AreaId(1)).content
    assert isinstance(first, _TestView)
    first.setting = 7

    _pick(application, container.frame(AreaId(1)).chooser, "Other view")
    other = container.frame(AreaId(1)).content

    assert isinstance(other, _OtherView)
    assert other.context.saved_state is None

    _pick(application, container.frame(AreaId(1)).chooser, "Test view")
    back = container.frame(AreaId(1)).content

    assert isinstance(back, _TestView) and back is not first
    assert back.context.saved_state == {STATE_VERSION_KEY: 1, "setting": 7}
    assert back.setting == 7
    second = container.frame(AreaId(2)).content
    assert isinstance(second, _TestView)
    assert second.setting == 0


def _broken(_context: ViewContext) -> _TestView:
    raise RuntimeError("no chart to draw on")


def test_a_view_that_cannot_be_built_is_a_notice_in_its_area_alone(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """A factory that raises, or builds no View, leaves its Area saying so and the rest drawn.

    A widget that cannot be refreshed would leave its Area showing a stale
    picture. An exception raised from the chooser's menu would be lost, and
    such an exception used to leave the layout half built: the Area's old View
    had moved into a frame that was never shown.
    """

    cases = (
        (_broken, "Building 'Third view' failed: RuntimeError: no chart to draw on."),
        (
            lambda _context: QWidget(),
            "Building 'Third view' failed: TypeError: the factory for the View kind "
            "'third_view' returned a QWidget, which is not a QWidget that satisfies the "
            "View contract.",
        ),
    )

    for built, body in cases:
        registered = registry(
            RegisteredView(_VIEW, "Test view", _TestView),
            RegisteredView(_OTHER, "Other view", _OtherView),
            RegisteredView(_THIRD, "Third view", built),
        )
        model = _layout(_row((0.5, 0.5), Area(AreaId(1), _VIEW), Area(AreaId(2), _OTHER)), 3)
        container = _show_with(application, shown, model, registered=registered)
        kept = container.frame(AreaId(1)).content

        _pick(application, container.frame(AreaId(2)).chooser, "Third view")
        notice = container.frame(AreaId(2)).content

        assert isinstance(notice, AreaNotice)
        assert _texts(notice) == [
            "This Area's View could not be built.",
            f"{body} Choose a View from the menu above.",
        ]
        assert container.frame(AreaId(1)).content is kept
        assert kept.isVisible()
        assert container.model.area(AreaId(2)).view == _THIRD

        _pick(application, container.frame(AreaId(2)).chooser, "Other view")

        assert isinstance(container.frame(AreaId(2)).content, _OtherView)


def _frames(
    windows: tuple[ChartWindow, ...],
) -> tuple[dict[ChartWindow, ShownFrame], CompartmentSelection]:
    """Return a frame drawn for each of `windows` from one unstarted run, as the dashboard does."""

    controller = SimulationController()
    snapshot = controller.snapshot()
    selection = CompartmentSelection(COMPARTMENT_QUANTITIES, 1)
    inputs = [RunInput(run_label(RunId(SessionToken("0" * 32), 1)), controller, snapshot, ())]
    frames = {
        window: shown_drawn(
            assemble_chart_frame(
                inputs,
                window.time_base,
                selection.shown,
                plot_width_px=400.0,
                held_start_s=window.held_start_s,
                ceiling=ChartCeiling.STANDARD,
            ),
            selection,
        )
        for window in windows
    }

    return frames, selection


def test_every_view_is_drawn_in_reading_order_with_the_frame_for_its_window(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """Each View gets the frame it asked for, or none, and a frame is owed until each has drawn."""

    model = _layout(_row((0.25, 0.5, 0.25), _area(1), Area(AreaId(2), _OTHER), _area(3)), 4)
    container = _show_with(application, shown, model)
    zoomed = time_base_for_span(900.0)
    frames, selection = _frames((ChartWindow(None, None), ChartWindow(zoomed, None)))

    for setting, view in enumerate(_BUILT):
        view.setting = setting

    _BUILT[0].request = FrameRequest(ChartWindow(None, None), 300.0)
    _BUILT[2].request = FrameRequest(ChartWindow(zoomed, None), 300.0)

    assert container.owes_a_frame

    container.refresh(frames, (), selection, _PREFERENCES, _NO_CASE)

    assert [len(view.ticks) for view in _BUILT] == [1, 1, 1]
    assert [view.ticks[0].frame for view in _BUILT] == [
        frames[ChartWindow(None, None)],
        None,
        frames[ChartWindow(zoomed, None)],
    ]
    assert all(view.ticks[0].selection is selection for view in _BUILT)
    assert all(view.ticks[0].preferences is _PREFERENCES for view in _BUILT)
    assert _REFRESHED == _BUILT
    assert not container.owes_a_frame
    assert [text for _, text in container.painted_strings()] == [
        "painted 0",
        "painted 1",
        "painted 2",
    ]


def test_a_view_asking_for_a_window_with_no_frame_is_refused(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """A View asking for a window that has no frame raises, rather than drawing another frame.

    The exception halts every run.
    """

    model = _layout(_row((0.5, 0.5), _area(1), _area(2)), 3)
    container = _show_with(application, shown, model)
    frames, selection = _frames((ChartWindow(None, None),))
    _BUILT[1].request = FrameRequest(ChartWindow(time_base_for_span(900.0), None), 300.0)

    with pytest.raises(KeyError):
        container.refresh(frames, (), selection, _PREFERENCES, _NO_CASE)


def test_a_tick_with_no_frame_reaches_every_view_and_carries_each_window_s_frame_as_shown(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """Every View is handed a tick when no frame was drawn, a chart with its window's frame.

    The dashboard hands such a tick on a halt, when no frame can be
    assembled (`PL-RF2S`). Each window's frame in it is kept or withheld, and
    a View that asks for a window gets that window's.
    """

    model = _layout(_row((0.5, 0.5), _area(1), _area(2)), 3)
    container = _show_with(application, shown, model)
    _, selection = _frames((ChartWindow(None, None),))
    zoomed = time_base_for_span(900.0)
    _BUILT[1].request = FrameRequest(ChartWindow(zoomed, None), 300.0)
    withheld = ShownFrame(ValuesStanding.WITHHELD, None, selection)

    case = _NO_CASE

    container.refresh({ChartWindow(zoomed, None): withheld}, (), selection, _PREFERENCES, case)

    assert [len(view.ticks) for view in _BUILT] == [1, 1]
    assert [view.ticks[0].frame for view in _BUILT] == [None, withheld]
    assert all(view.ticks[0].selection is selection for view in _BUILT)
    assert all(view.ticks[0].preferences is _PREFERENCES for view in _BUILT)
    assert all(view.ticks[0].case is case for view in _BUILT)


def test_a_tick_with_no_frame_reaches_every_view_though_one_raises(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """A View that raises on a tick with no frame does not keep that tick from the Views after it.

    On a halt, the tick with no frame is the only thing that tells a View
    which runs are left and what each one shows. So every View is handed it,
    and the first exception is raised once the last View has been handed it
    (`PL-RF2S`). Two of the three Views raise here, so the test tells the
    first exception from the last.
    """

    model = _layout(_row((0.25, 0.5, 0.25), _area(1), _area(2), _area(3)), 4)
    container = _show_with(application, shown, model)
    _, selection = _frames((ChartWindow(None, None),))
    _BUILT[0].failure = RuntimeError("the first View could not show the tick")
    _BUILT[1].failure = RuntimeError("the second View could not show the tick")

    with pytest.raises(RuntimeError, match="the first View could not show the tick"):
        container.refresh({}, (), selection, _PREFERENCES, _NO_CASE)

    assert [len(view.ticks) for view in _BUILT] == [1, 1, 1]
    assert _REFRESHED == _BUILT


def test_a_tick_with_a_frame_stops_at_the_first_view_that_raises(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """A View that raises while it draws a frame keeps that frame from the Views after it.

    The dashboard halts every run on that exception, and the halt then hands
    every View a tick with no frame.
    """

    model = _layout(_row((0.25, 0.5, 0.25), _area(1), _area(2), _area(3)), 4)
    container = _show_with(application, shown, model)
    frames, selection = _frames((ChartWindow(None, None),))
    _BUILT[1].failure = RuntimeError("the second View could not draw the frame")

    with pytest.raises(RuntimeError, match="the second View could not draw the frame"):
        container.refresh(frames, (), selection, _PREFERENCES, _NO_CASE)

    assert [len(view.ticks) for view in _BUILT] == [1, 1, 0]


def test_each_window_is_sampled_for_the_widest_view_that_asks_for_it(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """A View that draws no frame asks for nothing, and with none asking there is no window."""

    model = _layout(_row((0.25, 0.25, 0.25, 0.25), _area(1), _area(2), _area(3), _area(4)), 5)
    container = _show_with(application, shown, model)
    zoomed = time_base_for_span(900.0)

    assert container.frame_requests() == {}

    _BUILT[0].request = FrameRequest(ChartWindow(None, None), 300.0)
    _BUILT[1].request = FrameRequest(ChartWindow(zoomed, None), 200.0)
    _BUILT[2].request = FrameRequest(ChartWindow(None, None), 650.5)
    _BUILT[3].request = FrameRequest(ChartWindow(zoomed, None), 120.0)

    assert container.frame_requests() == {
        ChartWindow(None, None): 650.5,
        ChartWindow(zoomed, None): 200.0,
    }


def test_an_unknown_kind_can_be_replaced_from_its_own_chooser(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """The notice's chooser lists every kind, none checked, and a choice replaces the notice."""

    model = _layout(_row((0.5, 0.5), Area(AreaId(1), _VIEW), Area(AreaId(2), _UNKNOWN)), 3)
    container = _show_with(application, shown, model)
    chooser = container.frame(AreaId(2)).chooser

    assert chooser.text() == "retired_view"
    assert [checked for _, checked in _entries(chooser)] == [False, False, False]

    _pick(application, chooser, "Other view")

    assert isinstance(container.frame(AreaId(2)).content, _OtherView)
    assert container.findChildren(AreaNotice) == []


def test_a_renamed_kind_is_offered_its_new_tag_and_never_mapped_to_it(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """`PL-R1WQ` Q3: the notice offers the rename, and only the user's click takes it."""

    retired = retirements(_THREE, RetiredTag(_UNKNOWN, "0.7.0", _OTHER))
    model = _layout(_row((0.5, 0.5), Area(AreaId(1), _VIEW), Area(AreaId(2), _UNKNOWN)), 3)
    container = _show_with(application, shown, model, retired=retired)
    notice = container.frame(AreaId(2)).content

    assert isinstance(notice, AreaNotice)
    assert notice.offer_button is not None
    assert notice.offer_button.text() == "Show 'Other view'"
    assert container.model.area(AreaId(2)).view == _UNKNOWN

    notice.offer_button.click()
    application.processEvents()

    assert container.model.area(AreaId(2)).view == _OTHER
    assert isinstance(container.frame(AreaId(2)).content, _OtherView)


def test_a_removed_or_unknown_kind_offers_no_button(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    gone = ViewKind("gone_view")
    retired = retirements(_THREE, RetiredTag(gone, "0.7.0"))
    model = _layout(_row((0.5, 0.5), Area(AreaId(1), gone), Area(AreaId(2), _UNKNOWN)), 3)
    container = _show_with(application, shown, model, retired=retired)

    for area_id in (1, 2):
        notice = container.frame(AreaId(area_id)).content
        assert isinstance(notice, AreaNotice)
        assert notice.offer_button is None


# ------------------------------------------------------------ the Area menu

# Three Areas: Area 1 on the left half, and Areas 2 and 3 stacked on the right.
# Area 1 meets both along part of its right edge, and 2 and 3 share a whole edge.
_LEFT_AND_STACK = _layout(_row((0.5, 0.5), _area(1), _column((0.5, 0.5), _area(2), _area(3))), 4)


def _operation(
    container: AreaLayout, area_id: int, label: str, group: str | None = None
) -> AreaOperation:
    (found,) = [
        operation
        for operation in container.operations(AreaId(area_id))
        if operation.label == label and operation.group == group
    ]

    return found


def _labels(container: AreaLayout, area_id: int) -> list[tuple[str | None, str, bool]]:
    return [
        (operation.group, operation.label, operation.available)
        for operation in container.operations(AreaId(area_id))
    ]


def test_a_header_holds_the_chooser_and_no_menu_button(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """`PL-R5G4`: the chooser is the header's only button, and no button opens the Area menu.

    The project owner found the "Area" button in every header intrusive on
    2026-10-19. Blender's headers carry no such button.
    """

    container = _show(application, shown, _LEFT_AND_STACK, size=(800, 600))

    for number in (1, 2, 3):
        frame = container.frame(AreaId(number))
        row = frame.header.layout()
        assert row is not None

        assert isinstance(frame.menu, AreaMenu)
        assert frame.menu.title() == AREA_MENU_LABEL
        assert row.itemAt(0).widget() is frame.chooser
        assert frame.header.findChildren(QToolButton) == [frame.chooser]


@pytest.mark.parametrize("style", ["Fusion", "Windows"])
def test_the_choosers_arrow_sits_to_the_right_of_its_title(
    application: QApplication, shown: list[AreaLayout], style: str
) -> None:
    """`PL-R5G4`: the arrow drew over the title's last letters on the owner's screen.

    The chooser is drawn three ways at one size: as it is, with no title, and
    with neither title nor menu. The pixels that differ between the first two
    drawings belong to the title. The pixels that differ between the last two
    belong to the arrow. The arrow must start at least a space's width to the
    right of the title, and must lie within the title's line rather than below it.

    The owner's macOS style is not available here. Of the two styles that are,
    the Windows style drew the arrow over the title's last letter before the
    fix, so it is the one that reproduces the defect.
    """

    container = _show(application, shown, _LEFT_AND_STACK, size=(800, 600))
    chooser = container.frame(AreaId(1)).chooser
    base = QStyleFactory.create(style)
    assert base is not None
    chooser.setStyle(base)
    chooser.setStyleSheet(chooser.styleSheet())
    title, menu = chooser.text(), chooser.menu()
    titled = chooser.grab().toImage()
    chooser.setText("")
    untitled = chooser.grab().toImage()
    chooser.setMenu(None)
    plain = chooser.grab().toImage()
    chooser.setMenu(menu)
    chooser.setText(title)

    def changed(first: QImage, second: QImage) -> list[tuple[int, int]]:
        return [
            (x, y)
            for x in range(first.width())
            for y in range(first.height())
            if first.pixelColor(x, y) != second.pixelColor(x, y)
        ]

    title_ink = changed(titled, untitled)
    arrow_ink = changed(untitled, plain)
    assert title_ink and arrow_ink
    space_px = chooser.fontMetrics().horizontalAdvance(" ")

    assert min(x for x, _ in arrow_ink) - max(x for x, _ in title_ink) > space_px
    assert min(y for _, y in title_ink) <= min(y for _, y in arrow_ink)
    assert max(y for _, y in arrow_ink) <= max(y for _, y in title_ink)


def test_a_chooser_narrower_than_its_title_wraps_the_title_at_the_left_and_grows_taller(
    application: QApplication,
) -> None:
    """`PL-BQB6`: in a narrow part of an Area in view, the title wraps rather than being cut.

    The chooser is drawn as it is and with no title. The pixels that differ
    belong to the title. Each of the title's two lines starts at the left of
    the space inside the chooser's edge and padding, as Microsoft's
    "Typography in Windows" asks ("Align left by default"). The style alone
    would center each line, which would start the shorter line about half
    the difference in the two words' widths further right.
    """

    chooser = ViewChooser(
        Area(AreaId(1), COMPARTMENT_SCHEMATIC), REGISTERED, lambda _area, _kind: None
    )
    chooser.show()
    application.processEvents()
    metrics = chooser.fontMetrics()
    first, second = chooser.text().split()
    edge = CONTROL_BORDER_WIDTH + VIEW_CHOOSER_PADDING_LEFT
    around = edge + CONTROL_BORDER_WIDTH + MENU_ARROW_ROOM
    narrow = around + max(metrics.horizontalAdvance(first), metrics.horizontalAdvance(second)) + 1
    one_line = chooser.sizeHint()

    # The premise: the two words fit one under the other, not side by side.
    assert narrow < around + metrics.horizontalAdvance(chooser.text())
    assert abs(metrics.horizontalAdvance(first) - metrics.horizontalAdvance(second)) > 8

    assert chooser.heightForWidth(one_line.width()) == one_line.height()
    assert chooser.heightForWidth(narrow) == one_line.height() + metrics.lineSpacing()

    ink = _title_ink(application, chooser, narrow)
    middle = chooser.height() // 2
    starts = [min(x for x, y in ink if upper == (y < middle)) for upper in (True, False)]

    assert chooser.title_lines() == [first, second]
    assert ink
    assert all(_starts_at(edge, start) for start in starts), starts
    # The two lines start from one edge, so they differ only by their first
    # letters' bearings and antialiasing (`_starts_at`).
    assert abs(starts[0] - starts[1]) <= 2, starts
    chooser.close()


def _starts_at(edge: int, start: int) -> bool:
    """Return whether ink first drawn at `start` px belongs to a line of text drawn from `edge`.

    A letter's ink starts its left side bearing past the place its text is
    drawn from. For the Views' titles that bearing is 0 or 1 px in Inter and
    in DejaVu Sans (`QFontMetrics.leftBearing`, measured 2026-11-28), and
    antialiasing can shade the pixel on either side of a letter's edge. So
    the ink may start from 1 px before `edge` to 2 px after it.
    """

    return edge - 1 <= start <= edge + 2


def _title_ink(
    application: QApplication, chooser: ViewChooser, width: int
) -> list[tuple[int, int]]:
    """Return the pixels of the chooser's title, drawn `width` px wide.

    The chooser is drawn as it is and with no title. The pixels that differ
    belong to the title, and to the arrow where the title has taken its room.
    """

    chooser.resize(width, chooser.heightForWidth(width))
    application.processEvents()
    titled = chooser.grab().toImage()
    title = chooser.text()
    chooser.setText("")
    untitled = chooser.grab().toImage()
    chooser.setText(title)

    return [
        (x, y)
        for x in range(titled.width())
        for y in range(titled.height())
        if titled.pixelColor(x, y) != untitled.pixelColor(x, y)
    ]


def test_a_chooser_s_title_stays_where_it_is_as_the_chooser_narrows_until_it_wraps(
    application: QApplication,
) -> None:
    """`PL-BQB6`: narrowing the chooser by 1 px moves its title by no more than 1 px.

    The style centers a title on one line, and the chooser draws a wrapped
    title at the left. Before the fix, the chooser drew the title itself as
    soon as it was narrower than its full width, so the title jumped 6 px to
    the left as the page scrolled the Area 1 px further out of view. Every
    width is tried, from the chooser's full width down to the narrowest at
    which the title is on one line.
    """

    chooser = ViewChooser(
        Area(AreaId(1), COMPARTMENT_SCHEMATIC), REGISTERED, lambda _area, _kind: None
    )
    chooser.show()
    application.processEvents()
    edge = CONTROL_BORDER_WIDTH + VIEW_CHOOSER_PADDING_LEFT
    around = edge + CONTROL_BORDER_WIDTH + MENU_ARROW_ROOM
    one_line = around + chooser.fontMetrics().horizontalAdvance(chooser.text())
    widths = range(chooser.sizeHint().width(), one_line - 1, -1)
    starts = [min(x for x, _ in _title_ink(application, chooser, width)) for width in widths]
    chooser.close()

    # The premise: the style leaves room on each side of the title at full
    # width, which the chooser gives up before the title wraps.
    assert len(starts) > 4
    assert all(abs(later - earlier) <= 1 for earlier, later in pairwise(starts)), starts
    # At the narrowest, the title starts where a wrapped one does.
    assert _starts_at(edge, starts[-1]), starts


def test_a_chooser_s_title_never_runs_into_its_menu_arrow(application: QApplication) -> None:
    """`PL-BQB6`: at every width near the one where it wraps, the title ends before the arrow.

    The arrow and the space on each side of it take `MENU_ARROW_ROOM` px at
    the chooser's right end, inside its border. Every width is tried from the
    chooser's full width down to 10 px below the narrowest at which the title
    is on one line. At each, every line of the title must fit the room left
    of the arrow, and no pixel of the title may be drawn in the arrow's room.
    So a title kept on one line in less room than it needs fails here.
    """

    chooser = ViewChooser(
        Area(AreaId(1), COMPARTMENT_SCHEMATIC), REGISTERED, lambda _area, _kind: None
    )
    chooser.show()
    application.processEvents()
    metrics = chooser.fontMetrics()
    edge = CONTROL_BORDER_WIDTH + VIEW_CHOOSER_PADDING_LEFT
    around = edge + CONTROL_BORDER_WIDTH + MENU_ARROW_ROOM
    one_line = around + metrics.horizontalAdvance(chooser.text())
    too_wide: dict[int, list[str]] = {}
    over: dict[int, int] = {}

    for width in range(chooser.sizeHint().width(), one_line - 11, -1):
        end = max(x for x, _ in _title_ink(application, chooser, width))
        lines = chooser.title_lines()

        if any(metrics.horizontalAdvance(line) > width - around for line in lines):
            too_wide[width] = lines

        if end > width - CONTROL_BORDER_WIDTH - MENU_ARROW_ROOM:
            over[width] = end

    chooser.close()

    assert not too_wide, too_wide
    assert not over, over


def test_a_chooser_too_narrow_for_its_arrow_and_an_ellipsis_still_names_its_view(
    application: QApplication,
) -> None:
    """`PL-BQB6`: the menu arrow gives its room to the title before the title is lost.

    The chooser is drawn 1 px too narrow to hold an ellipsis beside its
    arrow. Before the fix, the chooser drew its arrow and no part of its
    title there, while a value of its View could be wholly in view below it.
    """

    chooser = ViewChooser(
        Area(AreaId(1), COMPARTMENT_SCHEMATIC), REGISTERED, lambda _area, _kind: None
    )
    chooser.show()
    application.processEvents()
    metrics = chooser.fontMetrics()
    edge = CONTROL_BORDER_WIDTH + VIEW_CHOOSER_PADDING_LEFT
    around = edge + CONTROL_BORDER_WIDTH + MENU_ARROW_ROOM
    width = around + metrics.horizontalAdvance("\N{HORIZONTAL ELLIPSIS}") - 1

    ink = _title_ink(application, chooser, width)
    chooser.close()

    # The title's first line starts with its first letter, at the left.
    assert ink
    assert _starts_at(edge, min(x for x, _ in ink))
    assert chooser.title_lines()[0].startswith(chooser.text()[0]), chooser.title_lines()


def _opened_by(application: QApplication, menu: QMenu, target: QWidget, send: QEvent) -> bool:
    """Return whether sending `send` to `target` opens `menu`, and close the menu afterwards."""

    assert not menu.isVisible()
    QApplication.sendEvent(target, send)
    application.processEvents()
    opened = menu.isVisible()
    menu.close()
    application.processEvents()

    return opened


def test_a_right_click_on_the_header_or_its_chooser_opens_the_area_menu(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """`PL-R5G4`: as in Blender, the header's context menu holds the Area's operations."""

    container = _show(application, shown, _LEFT_AND_STACK, size=(800, 600))
    frame = container.frame(AreaId(2))
    menu = frame.menu
    assert menu is not None
    mouse = QContextMenuEvent.Reason.Mouse

    # The empty middle of the header, past the chooser.
    middle = QPoint(frame.header.width() // 2, frame.header.height() // 2)
    assert frame.header.childAt(middle) is None
    assert _opened_by(
        application,
        menu,
        frame.header,
        QContextMenuEvent(mouse, middle, frame.header.mapToGlobal(middle)),
    )

    on_chooser = QPoint(4, 4)
    assert _opened_by(
        application,
        menu,
        frame.chooser,
        QContextMenuEvent(mouse, on_chooser, frame.chooser.mapToGlobal(on_chooser)),
    )

    # Shift+F10 on the chooser, the keyboard's route to the same menu.
    shift_f10 = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_F10, Qt.KeyboardModifier.ShiftModifier)
    assert _opened_by(application, menu, frame.chooser, shift_f10)

    # Another Area's header opens that Area's menu, not this one.
    other = container.frame(AreaId(1))
    assert other.menu is not None and other.menu is not menu
    assert other.menu.area_id == AreaId(1)


def test_the_menu_offers_each_operation_and_shows_a_join_the_layout_cannot_make(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """A neighbor along part of an edge is listed and unavailable, never left out (`PL-2KXB`).

    Each other Area is named as a screen reader hears it, with its number
    among the Areas of its kind. So the two neighbors on the right, which
    show one kind of View, are told apart (`PL-XV64`).
    """

    container = _show(application, shown, _LEFT_AND_STACK, size=(800, 600))

    assert _labels(container, 1) == [
        (None, SPLIT_SIDE_BY_SIDE_LABEL, True),
        (None, SPLIT_STACKED_LABEL, True),
        (JOIN_WITH_LABEL, "Test view 2, on the right", False),
        (JOIN_WITH_LABEL, "Test view 3, on the right", False),
        (SWAP_WITH_LABEL, "Test view 2, above, on the right", True),
        (SWAP_WITH_LABEL, "Test view 3, below, on the right", True),
        (None, CLOSE_AREA_LABEL, False),
    ]
    assert _labels(container, 2) == [
        (None, SPLIT_SIDE_BY_SIDE_LABEL, True),
        (None, SPLIT_STACKED_LABEL, True),
        (JOIN_WITH_LABEL, "Test view 1, on the left", False),
        (JOIN_WITH_LABEL, "Test view 3, below", True),
        (SWAP_WITH_LABEL, "Test view 1, below, on the left", True),
        (SWAP_WITH_LABEL, "Test view 3, below", True),
        (None, CLOSE_AREA_LABEL, True),
    ]

    refused = container.operations(AreaId(1))[2]

    assert "do not share a whole edge" in refused.refusal
    assert "Area 1" not in refused.refusal
    assert "only Area" not in _operation(container, 1, CLOSE_AREA_LABEL).refusal
    assert "none can take its place" in _operation(container, 1, CLOSE_AREA_LABEL).refusal


def test_join_split_swap_and_close_each_draw_the_layout_worked_out_by_hand(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """Each expected layout is built here, not read back from the model."""

    container = _show(application, shown, _LEFT_AND_STACK, size=(800, 600))
    changes: list[LayoutModel] = []
    container.layout_changed.connect(changes.append)

    container.perform(_operation(container, 2, "Test view 3, below", JOIN_WITH_LABEL))
    application.processEvents()

    assert container.model == _layout(_row((0.5, 0.5), _area(1), _area(2)), 4)
    assert changes == [container.model]

    container.perform(_operation(container, 1, SPLIT_SIDE_BY_SIDE_LABEL))
    application.processEvents()

    assert container.model == _layout(_row((0.25, 0.25, 0.5), _area(1), _area(4), _area(2)), 5)

    container.perform(_operation(container, 4, CLOSE_AREA_LABEL))
    application.processEvents()

    # Area 4's first neighbor sharing a whole edge is Area 1 on its left.
    assert container.model == _layout(_row((0.5, 0.5), _area(1), _area(2)), 5)

    view_of_1 = _content(container.frame(AreaId(1)))
    container.perform(_operation(container, 1, "Test view 2, on the right", SWAP_WITH_LABEL))
    application.processEvents()

    assert container.model == _layout(_row((0.5, 0.5), _area(2), _area(1)), 5)
    assert _content(container.frame(AreaId(1))) is view_of_1
    assert len(changes) == 4


def _settings(container: AreaLayout) -> dict[int, int]:
    """Return each Area's `_TestView` setting, keyed by Area id, in reading order."""

    shown: dict[int, int] = {}

    for area in container.model.areas():
        view = container.frame(area.id).content
        assert isinstance(view, _TestView)
        shown[int(area.id)] = view.setting

    return shown


def test_the_new_half_of_a_split_starts_from_a_copy_of_the_cut_views_state(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """`PL-TH35` Q10: a split from the menu or by the corner copies the source's settings.

    Three Areas each hold a different setting, so a copy taken from the wrong
    Area, or given to an Area the split did not make, changes the result.
    """

    container = _show(application, shown, _LEFT_AND_STACK, size=(800, 600))

    for area_id, setting in ((1, 5), (2, 7), (3, 9)):
        view = container.frame(AreaId(area_id)).content
        assert isinstance(view, _TestView)
        view.setting = setting

    source = container.frame(AreaId(2)).content
    container.perform(_operation(container, 2, SPLIT_SIDE_BY_SIDE_LABEL))
    application.processEvents()

    assert _settings(container) == {1: 5, 2: 7, 4: 7, 3: 9}
    assert container.frame(AreaId(2)).content is source
    assert container.frame(AreaId(4)).content is not source

    _corner_drag(container, 1, [(100, 300), (200, 300)])
    container.corner_released(_global(container, 200, 300))
    application.processEvents()

    assert _settings(container) == {1: 5, 5: 5, 2: 7, 4: 7, 3: 9}


def test_a_split_is_refused_where_a_half_could_not_hold_its_header(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """`PL-30L5` Q2: a split is refused where a half could not hold its header.

    A half is too small when it is less than the header row plus one line of a notice.
    """

    container = _show(application, shown, LayoutModel.single_area(_VIEW), size=(800, 40))
    stacked = _operation(container, 1, SPLIT_STACKED_LABEL)

    assert not stacked.available
    assert "too small to hold its header" in stacked.refusal
    assert _operation(container, 1, SPLIT_SIDE_BY_SIDE_LABEL).available

    with pytest.raises(ValueError, match="unavailable"):
        container.perform(stacked)

    assert container.model == LayoutModel.single_area(_VIEW)


def test_a_lone_area_can_be_split_and_nothing_else(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    container = _show(application, shown, LayoutModel.single_area(_VIEW), size=(800, 600))

    assert _labels(container, 1) == [
        (None, SPLIT_SIDE_BY_SIDE_LABEL, True),
        (None, SPLIT_STACKED_LABEL, True),
        (None, CLOSE_AREA_LABEL, False),
    ]
    assert "only Area" in _operation(container, 1, CLOSE_AREA_LABEL).refusal


def test_the_drawn_menu_disables_each_unavailable_entry_and_says_why(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """The user sees the entry, grayed, with its reason as the tooltip."""

    container = _show(application, shown, _LEFT_AND_STACK, size=(800, 600))
    menu = container.frame(AreaId(1)).menu
    assert menu is not None
    menu.fill()
    # The Resize submenu, which comes before Close Area, is tested in `test_layout_keyboard.py`.
    top = {action.text(): action for action in menu.actions() if action.text() != RESIZE_LABEL}

    assert list(top) == [
        SPLIT_SIDE_BY_SIDE_LABEL,
        SPLIT_STACKED_LABEL,
        JOIN_WITH_LABEL,
        SWAP_WITH_LABEL,
        CLOSE_AREA_LABEL,
    ]
    assert not top[CLOSE_AREA_LABEL].isEnabled()
    assert "none can take its place" in top[CLOSE_AREA_LABEL].toolTip()

    join = top[JOIN_WITH_LABEL].menu()
    assert join is not None
    assert [action.isEnabled() for action in join.actions()] == [False, False]
    assert all("whole edge" in action.toolTip() for action in join.actions())

    swap = top[SWAP_WITH_LABEL].menu()
    assert swap is not None
    swap.actions()[0].trigger()
    application.processEvents()

    assert container.model == _layout(
        _row((0.5, 0.5), _area(2), _column((0.5, 0.5), _area(1), _area(3))), 4
    )


def test_a_lone_areas_drawn_menu_shows_join_and_swap_unavailable(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    container = _show(application, shown, LayoutModel.single_area(_VIEW), size=(800, 600))
    menu = container.frame(AreaId(1)).menu
    assert menu is not None
    menu.fill()
    top = {action.text(): action for action in menu.actions()}

    assert not top[JOIN_WITH_LABEL].isEnabled()
    assert not top[SWAP_WITH_LABEL].isEnabled()


# ------------------------------------------------------------ the corner drag


def _global(container: AreaLayout, x: int, y: int) -> QPoint:
    return container.mapToGlobal(QPoint(x, y))


def _corner_drag(container: AreaLayout, area: int, path: list[tuple[int, int]]) -> None:
    """Press in Area `area`'s top-left corner and move through `path`, in container pixels."""

    corner = container.frame_rect(AreaId(area)).topLeft() + QPoint(4, 4)
    container.corner_pressed(AreaId(area), container.mapToGlobal(corner))

    for x, y in path:
        container.corner_moved(_global(container, x, y))


def test_each_area_has_a_zone_at_every_corner_that_shows_a_grip_only_while_the_pointer_is_in_it(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """`PL-30L5` Q1: a cross cursor over a 16 px zone, and a grip only in the Area being handled."""

    from anesthesia_sim.app.theme import AREA_CORNER_ZONE

    container = _show(application, shown, _LEFT_AND_STACK, size=(800, 600))
    frame = container.frame(AreaId(1))

    assert len(frame.corners) == 4
    assert {(zone.x(), zone.y()) for zone in frame.corners} == {
        (0, 0),
        (frame.width() - AREA_CORNER_ZONE, 0),
        (0, frame.height() - AREA_CORNER_ZONE),
        (frame.width() - AREA_CORNER_ZONE, frame.height() - AREA_CORNER_ZONE),
    }
    assert all(zone.cursor().shape() == Qt.CursorShape.CrossCursor for zone in frame.corners)

    QApplication.sendEvent(frame, QEvent(QEvent.Type.Leave))

    assert not any(zone.grip_shown for zone in frame.corners)

    QApplication.sendEvent(
        frame,
        QEnterEvent(QPointF(50, 50), QPointF(50, 50), QPointF(frame.mapToGlobal(QPoint(50, 50)))),
    )

    assert all(zone.grip_shown for zone in frame.corners)
    assert not any(zone.grip_shown for zone in container.frame(AreaId(2)).corners)

    QApplication.sendEvent(frame, QEvent(QEvent.Type.Leave))

    assert not any(zone.grip_shown for zone in frame.corners)


def test_a_header_control_starts_after_the_corner_zone(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """The zone must not take the chooser's first click (`PL-30L5` Q1)."""

    from anesthesia_sim.app.theme import AREA_CORNER_ZONE

    container = _show(application, shown, _LEFT_AND_STACK, size=(800, 600))
    frame = container.frame(AreaId(1))

    assert frame.chooser.mapTo(frame, QPoint(0, 0)).x() >= AREA_CORNER_ZONE


def test_a_corner_drag_inside_its_area_previews_the_split_and_makes_it_on_release(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """A sideways drag cuts left and right at the pointer, and nothing changes until release."""

    container = _show(application, shown, LayoutModel.single_area(_VIEW), size=(800, 600))
    before = container.model

    _corner_drag(container, 1, [(100, 50), (200, 60)])
    preview = container.preview

    assert isinstance(preview, SplitPreview)
    assert preview.orientation is Orientation.ROW
    assert preview.at == pytest.approx(200 / 800)
    assert preview.result is not None
    assert container.model == before

    container.corner_released(_global(container, 200, 60))
    application.processEvents()

    assert container.model == _layout(_row((0.25, 0.75), _area(1), _area(2)), 3)
    assert container.preview is None


def test_a_downward_corner_drag_previews_a_cut_into_top_and_bottom(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    container = _show(application, shown, LayoutModel.single_area(_VIEW), size=(800, 600))

    _corner_drag(container, 1, [(30, 300)])
    preview = container.preview

    assert isinstance(preview, SplitPreview)
    assert preview.orientation is Orientation.COLUMN
    assert preview.at == pytest.approx(300 / 600)


def test_a_split_too_close_to_an_edge_is_previewed_refused_and_release_does_nothing(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """`PL-30L5` Q2: a split too close to an edge turns the preview line WARNING.

    A split is too close when a half would be smaller than the header and a line of text.
    """

    container = _show(application, shown, LayoutModel.single_area(_VIEW), size=(800, 600))
    before = container.model

    _corner_drag(container, 1, [(30, 20)])
    preview = container.preview

    assert isinstance(preview, SplitPreview)
    assert preview.result is None

    container.corner_released(_global(container, 30, 20))
    application.processEvents()

    assert container.model == before


def test_a_corner_drag_into_a_neighbour_previews_the_join_and_makes_it_on_release(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """The Area dragged from keeps its View and takes the other's place."""

    container = _show(application, shown, _LEFT_AND_STACK, size=(800, 600))
    lower = container.frame_rect(AreaId(3)).center()
    corner = container.frame_rect(AreaId(2)).topLeft() + QPoint(4, 4)
    container.corner_pressed(AreaId(2), container.mapToGlobal(corner))
    container.corner_moved(container.mapToGlobal(lower))
    preview = container.preview

    assert isinstance(preview, JoinPreview)
    assert (preview.keep, preview.remove) == (AreaId(2), AreaId(3))
    assert preview.result is not None

    container.corner_released(container.mapToGlobal(lower))
    application.processEvents()

    assert container.model == _layout(_row((0.5, 0.5), _area(1), _area(2)), 4)


def test_a_join_the_layout_cannot_make_is_previewed_refused_and_release_does_nothing(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """Area 1 meets Area 2 along only part of its edge, so the two cannot be joined."""

    container = _show(application, shown, _LEFT_AND_STACK, size=(800, 600))
    before = container.model
    upper = container.frame_rect(AreaId(2)).center()
    _corner_drag(container, 1, [])
    container.corner_moved(container.mapToGlobal(upper))
    preview = container.preview

    assert isinstance(preview, JoinPreview)
    assert preview.result is None

    container.corner_released(container.mapToGlobal(upper))
    application.processEvents()

    assert container.model == before


def test_escape_cancels_a_corner_drag_and_changes_nothing(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """The test drives the drag through the zone itself, with the mouse and the keyboard."""

    container = _show(application, shown, LayoutModel.single_area(_VIEW), size=(800, 600))
    before = container.model
    (zone,) = [
        zone for zone in container.frame(AreaId(1)).corners if (zone.x(), zone.y()) == (0, 0)
    ]

    QTest.mousePress(zone, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(4, 4))
    QTest.mouseMove(zone, QPoint(200, 60))
    application.processEvents()

    assert isinstance(container.preview, SplitPreview)

    QTest.keyClick(zone, Qt.Key.Key_Escape)
    QTest.mouseRelease(
        zone, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(200, 60)
    )
    application.processEvents()

    assert container.preview is None
    assert container.model == before


def test_a_drag_through_the_zone_with_the_mouse_makes_the_split(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    container = _show(application, shown, LayoutModel.single_area(_VIEW), size=(800, 600))
    (zone,) = [
        zone for zone in container.frame(AreaId(1)).corners if (zone.x(), zone.y()) == (0, 0)
    ]

    QTest.mousePress(zone, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(4, 4))
    QTest.mouseMove(zone, QPoint(400, 60))
    QTest.mouseRelease(
        zone, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(400, 60)
    )
    application.processEvents()

    assert container.model == _layout(_row((0.5, 0.5), _area(1), _area(2)), 3)


def test_ctrl_and_a_corner_drag_into_another_area_previews_a_swap_and_makes_it_on_release(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """`PL-R5G4`: Blender's "Swapping Contents", driven through the corner zone with the mouse.

    Area 1 fills the left half, and Areas 2 and 3 stack on the right. Area 1
    and Area 3 change places, and each place keeps its size. The expected
    tree is written by hand from that rule.
    """

    container = _show(application, shown, _LEFT_AND_STACK, size=(800, 600))
    (zone,) = [
        zone for zone in container.frame(AreaId(1)).corners if (zone.x(), zone.y()) == (0, 0)
    ]
    lower_right = zone.mapFrom(container, container.frame_rect(AreaId(3)).center())
    ctrl = Qt.KeyboardModifier.ControlModifier

    QTest.mousePress(zone, Qt.MouseButton.LeftButton, ctrl, QPoint(4, 4))
    QTest.mouseMove(zone, lower_right)
    application.processEvents()
    preview = container.preview

    assert isinstance(preview, SwapPreview)
    assert (preview.start, preview.other) == (AreaId(1), AreaId(3))

    QTest.mouseRelease(zone, Qt.MouseButton.LeftButton, ctrl, lower_right)
    application.processEvents()

    assert container.preview is None
    assert container.model == _layout(
        _row((0.5, 0.5), _area(3), _column((0.5, 0.5), _area(2), _area(1))), 4
    )


def test_ctrl_and_a_corner_drag_inside_its_own_area_neither_splits_nor_swaps(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    container = _show(application, shown, _LEFT_AND_STACK, size=(800, 600))
    before = container.model
    corner = container.frame_rect(AreaId(1)).topLeft() + QPoint(4, 4)
    inside = container.frame_rect(AreaId(1)).center()

    container.corner_pressed(AreaId(1), container.mapToGlobal(corner), swap=True)
    container.corner_moved(container.mapToGlobal(inside))

    assert container.preview is None

    container.corner_released(container.mapToGlobal(inside))
    application.processEvents()

    assert container.model == before


def test_the_overlay_outlines_both_areas_of_a_swap_in_primary(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    container = _show(application, shown, _LEFT_AND_STACK, size=(800, 600))
    left = container.frame_rect(AreaId(1))
    upper = container.frame_rect(AreaId(2))
    lower = container.frame_rect(AreaId(3))

    container.corner_pressed(
        AreaId(1), container.mapToGlobal(left.topLeft() + QPoint(4, 4)), swap=True
    )
    container.corner_moved(container.mapToGlobal(lower.center()))
    painted = container.grab().toImage()

    def edge_colour(rect: QRect) -> str:
        return painted.pixelColor(rect.left() + 1, rect.center().y()).name().upper()

    assert edge_colour(left) == PRIMARY.upper()
    assert edge_colour(lower) == PRIMARY.upper()
    assert edge_colour(upper) != PRIMARY.upper()
    container.corner_cancelled()


def test_the_overlay_draws_the_split_line_in_primary_and_a_refused_one_in_warning(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    from anesthesia_sim.app.theme import WARNING

    container = _show(application, shown, LayoutModel.single_area(_VIEW), size=(800, 600))

    _corner_drag(container, 1, [(200, 60)])
    painted = container.grab().toImage()

    assert painted.pixelColor(200, 300).name().upper() == PRIMARY.upper()

    _corner_drag(container, 1, [(30, 20)])
    painted = container.grab().toImage()

    assert painted.pixelColor(30, 300).name().upper() == WARNING.upper()
    container.corner_cancelled()


def test_the_overlay_draws_a_stacked_split_s_line_at_the_height_of_the_pointer(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """A drag down an Area draws the split line across it where the pointer is.

    The Area is the lower one on the right, so its top edge is not the
    container's, and a line measured from the wrong edge misses the pointer.
    The line is 2 px high and centered on the pointer, so it fills the
    pointer's row of pixels and the row above it.
    """

    container = _show(application, shown, _LEFT_AND_STACK, size=(800, 600))
    lower = container.frame_rect(AreaId(3))
    pointer = lower.center()

    _corner_drag(container, 3, [(lower.left() + 10, pointer.y())])
    preview = container.preview
    assert isinstance(preview, SplitPreview)
    assert preview.orientation is Orientation.COLUMN
    painted = container.grab().toImage()

    assert [
        y
        for y in range(lower.top(), lower.bottom() + 1)
        if painted.pixelColor(pointer.x(), y).name().upper() == PRIMARY.upper()
    ] == [pointer.y() - 1, pointer.y()]
    container.corner_cancelled()


_THREE_STACKED = _layout(_column((0.3, 0.3, 0.4), _area(1), _area(2), _area(4)), 5)

# Each way to replace the layout drawn now, with the layout it leaves drawn.
# Every route but the last leaves no Area 3 and builds the splitters again. The
# last keeps every Area and splitter, and changes only the sizes.
_REPLACEMENTS: dict[str, tuple[Callable[[AreaLayout], None], LayoutModel]] = {
    "another Workspace": (lambda container: container.load(_THREE_STACKED, {}), _THREE_STACKED),
    "a menu entry": (
        lambda container: container.perform(_operation(container, 3, CLOSE_AREA_LABEL)),
        _layout(_row((0.5, 0.5), _area(1), _area(2)), 4),
    ),
    "another layout set in code": (
        lambda container: container.set_model(_THREE_STACKED),
        _THREE_STACKED,
    ),
    "other sizes set in code": (
        lambda container: container.set_model(container.model.resize(Handle(0, (), 0), 0.25)),
        _layout(_row((0.25, 0.75), _area(1), _column((0.5, 0.5), _area(2), _area(3))), 4),
    ),
}


@pytest.mark.parametrize("route", _REPLACEMENTS)
@pytest.mark.parametrize("swap", [False, True])
def test_replacing_the_layout_ends_a_corner_drag(
    application: QApplication, shown: list[AreaLayout], route: str, swap: bool
) -> None:
    """`PL-P9SG`: the drag's preview is gone, and a later move or release changes nothing.

    The drag starts in Area 3 and points at Area 2, so it previews a join, or
    a swap with Ctrl. The overlay is painted after the layout is replaced,
    because that is where asking for an absent Area ended the process.
    """

    replace_layout, expected = _REPLACEMENTS[route]
    container = _show(application, shown, _LEFT_AND_STACK, size=(800, 600))
    corner = container.mapToGlobal(container.frame_rect(AreaId(3)).topLeft() + QPoint(4, 4))
    target = container.mapToGlobal(container.frame_rect(AreaId(2)).center())
    container.corner_pressed(AreaId(3), corner, swap=swap)
    container.corner_moved(target)
    assert isinstance(container.preview, SwapPreview if swap else JoinPreview)

    replace_layout(container)

    assert container.preview is None
    application.processEvents()
    container.grab()

    container.corner_moved(target)

    assert container.preview is None

    container.corner_released(target)
    application.processEvents()

    assert container.preview is None
    assert container.model == expected


def test_new_sizes_set_in_code_end_a_border_drag(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """The border's widget survives new sizes, so only the drag's own end stops it (`PL-P9SG`).

    A drag that went on would work each move out from the layout it started
    in, and Escape would return to that layout, over the sizes set in code.
    """

    container = _show(application, shown, _layout(_row((0.5, 0.5), _area(1), _area(2)), 3))
    handle = _splitters(container)[()].handle(1)
    assert isinstance(handle, _AreaHandle)
    start = _press(handle)
    QTest.mouseMove(handle, start + QPoint(100, 0))
    resized = _layout(_row((0.25, 0.75), _area(1), _area(2)), 3)

    container.set_model(resized)

    assert not handle.lit

    QTest.mouseMove(handle, start + QPoint(50, 0))
    assert container.model == resized

    QTest.keyClick(handle, Qt.Key.Key_Escape)
    QTest.mouseRelease(handle, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)

    assert container.model == resized


def test_new_sizes_set_in_code_end_a_keyboard_resize(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """Escape does not go back past the sizes set in code to those the resize began with."""

    container = _show(application, shown, _layout(_row((0.5, 0.5), _area(1), _area(2)), 3))
    border = _splitters(container)[()].handle(1)
    container.focus_border(Handle(0, (), 0))
    QTest.keyClick(border, Qt.Key.Key_Right)
    resized = _layout(_row((0.25, 0.75), _area(1), _area(2)), 3)

    container.set_model(resized)
    QTest.keyClick(border, Qt.Key.Key_Escape)

    assert container.model == resized


# ------------------------------------------- an Area too small for its View

_BIG = ViewKind("big_view")


class _BigView(_TestView):
    """The View of `_BIG`, whose registry entry declares a minimum of 300 by 200 px."""


# The test View and one that declares a minimum size, so that a test can tell
# an Area kept at the size its View needs from one kept only at the size of
# its header.
_SIZED = registry(
    RegisteredView(_VIEW, "Test view", _TestView),
    RegisteredView(_BIG, "Big view", _BigView, minimum=PixelSize(300, 200)),
)

# A View is drawn below its header row and the 1 px rule beneath that row.
_CHROME_PX = 27


def _show_sized(
    application: QApplication, shown: list[AreaLayout], model: LayoutModel, size: tuple[int, int]
) -> AreaLayout:
    container = AreaLayout(model, _REQUESTS, registered=_SIZED, retired={})
    container.resize(*size)
    container.show()
    application.processEvents()
    shown.append(container)

    return container


@pytest.fixture
def hosts(application: QApplication) -> Iterator[list[QWidget]]:
    """Collect every host that a test shows a container in, and close each one after the test."""

    shown_hosts: list[QWidget] = []
    yield shown_hosts

    for host in shown_hosts:
        host.close()
        host.deleteLater()

    application.processEvents()


def _host_sized(
    application: QApplication, hosts: list[QWidget], model: LayoutModel, size: tuple[int, int]
) -> tuple[QWidget, AreaLayout]:
    """Show `model` filling a window fixed at `size`, as on a screen too small for the layout.

    The window cannot grow to the layout's minimum size, so the layout is
    given less than its Areas need.
    """

    host = QWidget()
    column = QVBoxLayout(host)
    column.setContentsMargins(0, 0, 0, 0)
    container = AreaLayout(model, _REQUESTS, registered=_SIZED, retired={})
    column.addWidget(container)
    host.setFixedSize(*size)
    host.show()
    application.processEvents()
    hosts.append(host)

    return host, container


def _too_small_texts(width_px: int, height_px: int) -> list[str]:
    """The notice's two lines for a Big view in an Area `width_px` by `height_px` under its header.

    Written out here rather than read from the module that writes them
    (`PL-DB5G` Q3).
    """

    return [
        "Too small for Big view.",
        f"It needs at least 300 by 200 px; this Area is {width_px} by {height_px}. "
        "Drag a border to enlarge it, or choose a smaller View from the menu above.",
    ]


def test_the_header_and_the_rule_are_the_chrome_these_tests_allow_for(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    container = _show_sized(application, shown, LayoutModel.single_area(_BIG), (608, 600))
    frame = container.frame(AreaId(1))
    scroll = frame.view_scroll

    # The View fills the scroll box that holds it under the header (`PL-CBYS`).
    assert scroll is not None
    assert scroll.geometry().top() == _CHROME_PX
    assert scroll.height() == 600 - _CHROME_PX
    assert frame.content.height() == scroll.viewport().height() == 600 - _CHROME_PX


def test_a_split_whose_new_half_cannot_be_given_its_need_shows_the_size_the_view_needs(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """`PL-30L5` Q2: the split is allowed, and the half that must give way says what it lacks.

    500 px less the 8 px handle leaves 492, short of the 600 that two Big
    views need. Holding one half at the View's 300 px leaves the other 192 px,
    which is more than its floor. So only one half gives way (`PL-QZ7Z`). The
    halves have equal shares, so the later one, the new Area 2, gives way. Its
    View is hidden, not deleted, and it shows no value (`PL-DB5G` Q4).
    """

    container = _show_sized(application, shown, LayoutModel.single_area(_BIG), (500, 600))
    operation = _operation(container, 1, SPLIT_SIDE_BY_SIDE_LABEL)
    assert operation.available

    container.perform(operation)
    application.processEvents()

    assert _splitters(container)[()].sizes() == [300, 192]
    assert [entry.area_id for entry in container.too_small()] == [AreaId(2)]

    first, second = container.frame(AreaId(1)), container.frame(AreaId(2))
    assert first.content.isVisible() and _texts(first) == []
    assert not second.content.isVisible()
    assert _texts(second) == _too_small_texts(192, 600 - _CHROME_PX)

    assert len(_BUILT) == 2


def test_the_notice_restates_the_size_as_the_area_grows_and_clears_once_it_is_enough(
    application: QApplication, hosts: list[QWidget]
) -> None:
    """The notice restates the width as the Area grows, and clears at the 300 px the View needs.

    With the window 500 px wide, Area 1 is held at its View's 300 px, and Area 2
    has the other 192. At 560 px, Area 2 has 252 px. At 608 px, each half is
    300 px and draws the View.
    """

    model = _layout(_row((0.5, 0.5), Area(AreaId(1), _BIG), Area(AreaId(2), _BIG)), 3)
    host, container = _host_sized(application, hosts, model, (500, 600))
    second = container.frame(AreaId(2))
    assert _texts(second) == _too_small_texts(192, 600 - _CHROME_PX)

    host.setFixedSize(560, 600)
    application.processEvents()

    assert _texts(second) == _too_small_texts(252, 600 - _CHROME_PX)

    host.setFixedSize(608, 600)
    application.processEvents()

    assert container.too_small() == ()
    assert _splitters(container)[()].sizes() == [300, 300]
    assert second.content.isVisible() and _texts(second) == []
    assert container.model == model


def test_an_area_held_at_its_floor_shows_its_whole_notice(
    application: QApplication, hosts: list[QWidget]
) -> None:
    """`PL-Y65Q`: an Area held at its floor shows the notice's title and both sizes in full.

    The window is 170 by 300 px. The Big view's Area has a tenth of the window's height,
    far less than the 227 px its View needs. So that Area is held at its floor, and the
    neighboring Area takes the rest of the height. The floor used to hold only the header
    and one line, so the notice's title label and body label were both laid out 0 px tall.
    Now the floor holds the title and the short statement of the two sizes, each at the
    height that its wrapped text needs.
    """

    model = _layout(_column((0.9, 0.1), _area(1), Area(AreaId(2), _BIG)), 3)
    _, container = _host_sized(application, hosts, model, (170, 300))
    frame = container.frame(AreaId(2))
    notice = frame.too_small_notice

    assert [entry.area_id for entry in container.too_small()] == [AreaId(2)]
    assert frame.height() == frame.minimumHeight()
    assert notice is not None
    assert _texts(frame) == [
        "Too small for Big view.",
        f"Needs 300 by 200 px; has 170 by {frame.height() - _CHROME_PX}.",
    ]

    for label in (notice.title_label, notice.body_label):
        assert label.height() >= label.heightForWidth(label.width()) > 0


# A pinned run's name too long for a header 300 px wide, so the header wraps.
_LONG_PIN = "A run from an earlier session, with a name longer than the header"


def _pinned_long(application: QApplication, container: AreaLayout, frame: AreaFrame) -> int:
    """Pin `_LONG_PIN` on every Area, and return how much taller `frame`'s header grew.

    The Areas are checked against their Views' needs again, as each frame of
    the dashboard does (`AreaLayout.follow_needs`).
    """

    one_line = frame.header.height()
    container.show_pin(_LONG_PIN, absent=False)

    for _ in range(3):
        application.processEvents()
        container.follow_needs()

    application.processEvents()

    return frame.header.height() - one_line


def _notice_texts(frame: AreaFrame) -> list[str]:
    """Return what `frame` shows other than the pinned run's name."""

    return [text for text in _texts(frame) if text != _LONG_PIN]


def test_a_header_that_wraps_counts_each_of_its_lines_in_its_area_s_need_and_notice(
    application: QApplication, hosts: list[QWidget]
) -> None:
    """`PL-BQB6`: an Area holds its View under the header's height as drawn, every line of it.

    The window is 300 px wide and just tall enough for the Big view under a
    header of one line. A long pinned run's name wraps the header onto more
    lines, so the View no longer fits, and the Area shows its too-small
    notice. The notice gives the room the Area has under the header as drawn.
    The run's name wraps as well, so none of it runs past the header's edge.
    """

    _, container = _host_sized(
        application, hosts, LayoutModel.single_area(_BIG), (300, 200 + _CHROME_PX)
    )
    frame = container.frame(AreaId(1))
    # The premise: the View fits under a header of one line.
    assert frame.content.isVisible()

    grown = _pinned_long(application, container, frame)
    pin = frame.pin_label

    # The premise: the run's name wraps, and so the header is taller.
    assert grown > 0
    assert len(wrapped_lines(pin.text(), pin.font(), pin.width())) > 1
    assert pin.geometry().right() < frame.header.width()
    assert pin.height() >= pin.heightForWidth(pin.width())
    assert not frame.content.isVisible()
    assert _notice_texts(frame) == _too_small_texts(300, 200 - grown)


def test_an_area_held_at_its_floor_under_a_header_that_wraps_shows_its_whole_notice(
    application: QApplication, hosts: list[QWidget]
) -> None:
    """`PL-BQB6`: an Area's floor holds its header's every line as well as the whole notice.

    This is `test_an_area_held_at_its_floor_shows_its_whole_notice` with a
    long pinned run's name, which wraps the header of the Area 170 px wide.
    """

    model = _layout(_column((0.9, 0.1), _area(1), Area(AreaId(2), _BIG)), 3)
    _, container = _host_sized(application, hosts, model, (170, 300))
    frame = container.frame(AreaId(2))
    grown = _pinned_long(application, container, frame)
    notice = frame.too_small_notice

    # The premise: the header wraps, and the Area is held at its floor.
    assert grown > 0
    assert frame.height() == frame.minimumHeight()
    assert notice is not None
    assert _notice_texts(frame) == [
        "Too small for Big view.",
        f"Needs 300 by 200 px; has 170 by {frame.height() - _CHROME_PX - grown}.",
    ]

    for label in (notice.title_label, notice.body_label):
        assert label.height() >= label.heightForWidth(label.width()) > 0


_LEGIBLE = ViewKind("legible_view")


class _LegibleView(_TestView):
    """The View of `_LEGIBLE`, which shows its smallest part whole only in a box `legible` tall."""

    def __init__(self, context: ViewContext) -> None:
        super().__init__(context)
        # The least height, in pixels, of a box that shows this View's smallest
        # part whole, or None for a View that can be shown in a box of any height.
        self.legible: int | None = 300

    def legible_height(self) -> int | None:
        return self.legible


# The test View and one that declares a legible height above its need.
_LEGIBLE_SIZED = registry(
    RegisteredView(_VIEW, "Test view", _TestView),
    RegisteredView(_LEGIBLE, "Legible view", _LegibleView, minimum=PixelSize(100, 100)),
)


def _host_legible(
    application: QApplication, hosts: list[QWidget], model: LayoutModel, size: tuple[int, int]
) -> tuple[QWidget, AreaLayout]:
    """Show `model` filling a window fixed at `size`, with a registry that holds `_LegibleView`."""

    host = QWidget()
    column = QVBoxLayout(host)
    column.setContentsMargins(0, 0, 0, 0)
    container = AreaLayout(model, _REQUESTS, registered=_LEGIBLE_SIZED, retired={})
    column.addWidget(container)
    host.setFixedSize(*size)
    host.show()
    application.processEvents()
    hosts.append(host)

    return host, container


def _legible_view(container: AreaLayout) -> _LegibleView:
    (view,) = (view for view in container.views() if isinstance(view, _LegibleView))

    return view


def test_an_area_shorter_than_its_view_s_legible_height_shows_the_notice_and_is_not_held_taller(
    application: QApplication, hosts: list[QWidget]
) -> None:
    """`PL-GWTR`: a View drawn only in part could be misread, so its Area shows the notice instead.

    The Legible view needs 100 by 100 px, and shows its smallest part whole
    only in a box 300 px tall. The window is 400 by 600 px. 600 px less the
    8 px handle leaves 592, and Area 1's 0.3 of it is 177.6. Rounded down, the
    two Areas have 177 and 414, and the pixel left over goes to Area 1, which
    lost more. So Area 1 is 178 px tall, and 151 px below its header. The
    layout gives it its need, so it is not held at the legible height, which
    would take room from Area 2. The notice says that a border drag can help,
    because Area 2 can give up room. Dragging the border 200 px down gives
    Area 1 a box of 351 px, and the View is shown.
    """

    model = _layout(_column((0.3, 0.7), Area(AreaId(1), _LEGIBLE), _area(2)), 3)
    _, container = _host_legible(application, hosts, model, (400, 600))
    frame = container.frame(AreaId(1))

    assert _splitters(container)[()].sizes() == [178, 414]
    assert frame.minimumHeight() == 100 + _CHROME_PX
    assert not frame.content.isVisible()
    assert _texts(frame) == [
        "Too small for Legible view.",
        "It needs at least 100 by 300 px; this Area is 400 by 151. "
        "Drag a border to enlarge it, or choose a smaller View from the menu above.",
    ]
    assert container.too_small() == (
        TooSmall(AreaId(1), PixelSize(100, 300 + _CHROME_PX), PixelSize(400, 178)),
    )

    _drag(application, _splitters(container)[()], 1, 200)

    assert _splitters(container)[()].sizes() == [378, 214]
    assert container.too_small() == ()
    assert frame.content.isVisible() and _texts(frame) == []


def test_an_area_no_border_can_make_legible_says_to_make_the_window_taller(
    application: QApplication, hosts: list[QWidget]
) -> None:
    """`PL-GWTR`: where no border can give the room, the notice does not advise dragging one.

    The Legible view fills a window 400 by 250 px, so its box is 223 px tall,
    short of the 300 it needs. No border can make a lone Area taller than the
    window. At 400 by 327 px the box is 300 px tall, and the View is shown.
    """

    host, container = _host_legible(
        application, hosts, LayoutModel.single_area(_LEGIBLE), (400, 250)
    )
    frame = container.frame(AreaId(1))

    assert not frame.content.isVisible()
    assert _texts(frame) == [
        "Too small for Legible view.",
        "It needs at least 100 by 300 px; this Area is 400 by 223. "
        "Make the window taller, or choose a smaller View from the menu above.",
    ]

    host.setFixedSize(400, 300 + _CHROME_PX)
    application.processEvents()

    assert container.too_small() == ()
    assert frame.content.isVisible() and _texts(frame) == []


def test_an_area_follows_its_view_s_legible_height_when_the_view_drops_it(
    application: QApplication, hosts: list[QWidget]
) -> None:
    """A View whose legible height becomes None, as the schematic's is before a run, is shown."""

    _, container = _host_legible(application, hosts, LayoutModel.single_area(_LEGIBLE), (400, 250))
    frame = container.frame(AreaId(1))
    assert not frame.content.isVisible()

    _legible_view(container).legible = None
    container.follow_needs()
    application.processEvents()

    assert container.too_small() == ()
    assert frame.content.isVisible() and _texts(frame) == []


def test_a_wide_stacked_area_holds_a_lower_floor(
    application: QApplication, hosts: list[QWidget]
) -> None:
    """`PL-9Z74`: a too-small Area's floor wraps its notice at the width it is drawn at.

    A Big view's Area takes the bottom tenth of a window 200 px tall, far less than the
    227 px its View needs, so it is held at its floor. At 170 px wide the notice wraps
    onto more lines than at 800 px, so the wide Area's floor is lower. The wide notice
    still shows its title and its statement of the two sizes in full.

    The room that this saves goes to a neighbor. Two Big views stacked in a window 800 by
    350 px cannot both have their 227 px. The one that gives way is held at its floor.
    With its notice wrapped at 800 px, that floor is low enough for the other to keep its
    227 px. When the notice was wrapped at the floor's own width, the floor was too tall,
    and both Areas showed the notice.
    """

    model = _layout(_column((0.9, 0.1), _area(1), Area(AreaId(2), _BIG)), 3)
    _, narrow = _host_sized(application, hosts, model, (170, 200))
    _, wide = _host_sized(application, hosts, model, (800, 200))
    notice = wide.frame(AreaId(2)).too_small_notice

    assert [entry.area_id for entry in narrow.too_small()] == [AreaId(2)]
    assert [entry.area_id for entry in wide.too_small()] == [AreaId(2)]
    assert wide.frame(AreaId(2)).minimumHeight() < narrow.frame(AreaId(2)).minimumHeight()
    assert notice is not None

    for label in (notice.title_label, notice.body_label):
        assert label.height() >= label.heightForWidth(label.width()) > 0

    stacked = _layout(_column((0.5, 0.5), Area(AreaId(1), _BIG), Area(AreaId(2), _BIG)), 3)
    _, page = _host_sized(application, hosts, stacked, (800, 350))

    assert [entry.area_id for entry in page.too_small()] == [AreaId(2)]
    assert page.frame(AreaId(1)).content.isVisible()
    assert page.frame(AreaId(1)).height() >= 200 + _CHROME_PX


def test_a_floor_is_not_lowered_for_a_width_qt_does_not_draw(
    application: QApplication, hosts: list[QWidget]
) -> None:
    """`PL-9Z74`: the lower floor is used only where Qt draws the width it was measured at.

    A row gives 0.9 of a 340 px window to a Big view's Area and 0.05 to each of two more.
    The three floors and two handles need more than 340 px, so Qt draws the first Area at
    its floor's width, not at 0.9 of the window. Its notice must then be wrapped at that
    narrow width. So its floor is as tall as the floor of a Big view's Area in a window
    only as wide as that floor. Found by the branch's adversarial review.
    """

    model = _layout(
        _row(
            (0.9, 0.05, 0.05), Area(AreaId(1), _BIG), Area(AreaId(2), _BIG), Area(AreaId(3), _BIG)
        ),
        4,
    )
    _, container = _host_sized(application, hosts, model, (340, 250))
    frame = container.frame(AreaId(1))
    assert AreaId(1) in {entry.area_id for entry in container.too_small()}
    assert frame.width() == frame.minimumWidth()

    alone = _layout(_column((0.9, 0.1), _area(1), Area(AreaId(2), _BIG)), 3)
    _, narrow = _host_sized(application, hosts, alone, (frame.minimumWidth(), 200))

    assert [entry.area_id for entry in narrow.too_small()] == [AreaId(2)]
    assert frame.minimumHeight() == narrow.frame(AreaId(2)).minimumHeight()


def test_no_too_small_notice_is_cut_off_where_the_second_pass_narrows_an_area(
    application: QApplication, hosts: list[QWidget]
) -> None:
    """`PL-9Z74`: a floor lowered for one width is not kept where the Area ends up narrower.

    Four Big views nest in a window 640 by 180 px. A column holds a row above the fourth
    view. The row's first part is a column of two views, and the row gives 0.4 of its
    width to Area 3. A second pass that kept its lowered floors would draw Area 3 only
    253 px wide. That is narrower than the width at which its notice was measured, so the
    notice's statement of the two sizes would be cut off. That pass is discarded instead,
    so every notice that is shown has its title and that statement in full. Found by the
    branch's adversarial review.
    """

    model = _layout(
        _column(
            (0.7, 0.3),
            _row(
                (0.6, 0.4),
                _column((0.5, 0.5), Area(AreaId(1), _BIG), Area(AreaId(2), _BIG)),
                Area(AreaId(3), _BIG),
            ),
            Area(AreaId(4), _BIG),
        ),
        5,
    )
    _, container = _host_sized(application, hosts, model, (640, 180))

    assert container.too_small()

    for entry in container.too_small():
        notice = container.frame(entry.area_id).too_small_notice
        assert notice is not None

        for label in (notice.title_label, notice.body_label):
            assert label.height() >= label.heightForWidth(label.width()) > 0


def test_a_stacked_split_is_refused_where_a_half_could_not_hold_the_notice_at_its_width(
    application: QApplication, hosts: list[QWidget]
) -> None:
    """`PL-Y65Q`: a split is refused where a half could not hold the Area's floor.

    The Big view's Area fills a window 150 px wide and 250 px tall. Stacked halves would share
    that height less the 8 px handle between them, so each would be 150 px wide and
    (250 - 8) / 2 = 121 px tall. Each half would be too small for the Big view, so each would
    have to show the too-small notice. Wrapped at 150 px, the notice needs a floor 146 px
    tall. So both the Area menu and a corner drag refuse the split. Halves side by side would
    be (150 - 8) / 2 = 71 px wide, narrower than the 124 px header, so that split is refused
    too.
    """

    _, container = _host_sized(application, hosts, LayoutModel.single_area(_BIG), (150, 250))
    stacked = _operation(container, 1, SPLIT_STACKED_LABEL)

    assert not stacked.available
    assert "too small to hold its header and a notice" in stacked.refusal
    assert not _operation(container, 1, SPLIT_SIDE_BY_SIDE_LABEL).available

    _corner_drag(container, 1, [(8, 129)])
    preview = container.preview

    assert isinstance(preview, SplitPreview)
    assert preview.orientation is Orientation.COLUMN
    assert preview.result is None


def test_a_wide_area_splits_stacked_where_each_half_holds_the_notice_at_the_areas_width(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """`PL-7DXG`: a stacked half's floor is measured at the Area's width, not the floor's width.

    The Big view's Area is 400 px wide and 250 px tall. Stacked halves would each be 400 px
    wide and 121 px tall. Wrapped at 400 px, the too-small notice needs a floor 95 px tall,
    so each half holds its notice and the split is allowed. The check that refuses a split
    used to wrap the notice at the floor's own width of 124 px. There the notice needs a
    floor 146 px tall, so the check refused this split. A corner drag that cuts the Area
    129 px from its top is allowed too. It leaves halves 129 and 113 px tall. Halves side
    by side would be 196 px wide and 250 px tall. The notice wrapped at 196 px needs a floor
    112 px tall, so that split is allowed too.
    """

    container = _show_sized(application, shown, LayoutModel.single_area(_BIG), (400, 250))

    assert _operation(container, 1, SPLIT_STACKED_LABEL).available
    assert _operation(container, 1, SPLIT_SIDE_BY_SIDE_LABEL).available

    _corner_drag(container, 1, [(8, 129)])
    preview = container.preview

    assert isinstance(preview, SplitPreview)
    assert preview.orientation is Orientation.COLUMN
    assert preview.result is not None


def test_a_side_by_side_split_is_refused_where_a_narrower_half_could_not_hold_the_notice(
    application: QApplication, hosts: list[QWidget]
) -> None:
    """`PL-16BG`: a half beside another has the Area's floor measured at the half's own width.

    The Big view's Area fills a window 400 px wide and 104 px tall. That window is too small
    for the Big view, but it holds the Area's floor, which is 95 px tall at 400 px wide.
    Halves side by side would be (400 - 8) / 2 = 196 px wide, wider than the 124 px header.
    But the notice wrapped at 196 px needs a floor 112 px tall, more than the 104 px the
    halves would have. So the split is refused. Before the floor was defined only for a
    given width, the check compared only the halves' width and allowed this split.
    """

    _, container = _host_sized(application, hosts, LayoutModel.single_area(_BIG), (400, 104))
    beside = _operation(container, 1, SPLIT_SIDE_BY_SIDE_LABEL)

    assert container.too_small()
    assert not beside.available
    assert "too small to hold its header and a notice" in beside.refusal


def test_a_split_is_refused_where_its_halves_would_lose_the_width_the_view_held(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """`PL-16BG`: a half's floor is measured at the width at which `settle` would draw it.

    A Big view's Area takes 0.3 of the width of a row that is 500 px wide and 250 px tall.
    The Area is held 300 px wide, which is the width that its View needs. Stacked halves
    would share the height less the 8 px handle between them, so each would be
    (250 - 8) / 2 = 121 px tall. That is too small for the Big view. Once both halves show
    the too-small notice, they no longer need 300 px of width. The row then gives them only
    the Area's share of the row's width, which is less than 150 px. Wrapped at that width,
    the notice needs a floor 146 px tall, so the split is refused. Wrapped at the 300 px
    width of the Area's frame, the notice would need a floor only 95 px tall. A check that
    used the frame's width would therefore allow the split. The branch's blind review found
    this case.
    """

    model = _layout(_row((0.3, 0.7), Area(AreaId(1), _BIG), _area(2)), 3)
    container = _show_sized(application, shown, model, (500, 250))

    assert container.frame(AreaId(1)).width() >= 300
    assert not _operation(container, 1, SPLIT_STACKED_LABEL).available


def test_a_drag_stops_before_a_too_small_area_is_too_narrow_for_its_notice(
    application: QApplication, hosts: list[QWidget]
) -> None:
    """`PL-16BG`: a drag cannot shrink a too-small Area below its floor at its new width.

    Two Big views sit side by side in a window 808 px wide and 104 px tall. Each Area is
    400 px wide and too small for its View, so it shows the too-small notice. Wrapped at
    400 px, the notice needs a floor 95 px tall. Dragging the border between the Areas
    270 px to the left would leave the first Area about 130 px wide. At that width the
    notice needs a floor 146 px tall, which is more than the row's height. So the drag
    stops while the first Area's notice still fits, and every notice is shown in full. The
    branch's blind review found this case.
    """

    model = _layout(_row((0.5, 0.5), Area(AreaId(1), _BIG), Area(AreaId(2), _BIG)), 3)
    _, container = _host_sized(application, hosts, model, (808, 104))

    assert len(container.too_small()) == 2

    _drag(application, _splitters(container)[()], 1, -270)
    application.processEvents()

    assert container.frame(AreaId(1)).width() < 400

    for entry in container.too_small():
        frame = container.frame(entry.area_id)
        notice = frame.too_small_notice
        assert notice is not None
        assert frame.minimumHeight() <= 104

        for label in (notice.title_label, notice.body_label):
            assert label.height() >= label.heightForWidth(label.width()) > 0


def test_a_drag_stops_where_the_neighbour_reaches_its_views_declared_need(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """`PL-K285` Q1: a drag cannot make an Area too small for the View it draws.

    The right-hand Area's View needs 300 px. A drag of 200 px right from the
    middle of 800 px would leave it 200, so the border stops with it at 300.
    """

    model = _layout(_row((0.5, 0.5), _area(1), Area(AreaId(2), _BIG)), 3)
    container = _show_sized(application, shown, model, (_SIDE_PX, 600))

    _drag(application, _splitters(container)[()], 1, 200)

    # The two Areas share 800 px, so the border stops at 500 px, which is
    # 0.625 of the split. The handle is not counted twice (`PL-501T`). A
    # numerical limit of one pixel of the 800, the splitter's rounding.
    assert container.model.position(Handle(0, (), 0)) == pytest.approx(0.625, abs=1 / 800)
    assert _splitters(container)[()].sizes() == [500, 300]
    assert container.too_small() == ()


def test_a_drag_stops_where_an_area_in_a_nested_split_reaches_its_views_need(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """The stop counts the handles of the split that the Area is in (`PL-501T`).

    The bottom row has two handles, so its three Areas share 1016 - 16 = 1000 px.
    Its first border is on the top border's line, so a drag of the top border
    moves it too. Area 4 holds the Big view, which needs 300 px, and lies
    between that border and the one at 0.8. So the line stops at 0.8 - 300/1000
    = 0.5, where Area 4 is 300 px wide. A reading that took one handle from the
    Area's share of the window would stop at 0.8 - 308/1016, near 0.497, and
    draw Area 4 303 px wide.
    """

    model = _layout(
        _column(
            (0.5, 0.5),
            _row((0.4, 0.6), _area(1), _area(2)),
            _row((0.4, 0.4, 0.2), _area(3), Area(AreaId(4), _BIG), _area(5)),
        ),
        6,
    )
    container = _show_sized(application, shown, model, (1000 + 2 * AREA_HANDLE_WIDTH, 808))
    splitters = _splitters(container)
    top = splitters[(0,)].handle(1)
    assert isinstance(top, _AreaHandle)

    start = _press(top)
    QTest.mouseMove(top, start + QPoint(200, 0))
    application.processEvents()

    # A numerical limit of one pixel of the 1000 px the bottom row shares.
    assert container.model.position(Handle(0, (1,), 0)) == pytest.approx(0.5, abs=1 / 1000)
    assert splitters[(1,)].sizes() == [500, 300, 200]
    assert top.warning
    assert container.too_small() == ()

    QTest.mouseRelease(
        top, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start + QPoint(200, 0)
    )


def test_a_drag_stops_where_an_area_reaches_its_least_size_beside_a_neighbour_held_wider(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """An Area beside a neighbor held at its need is narrower than its share (`PL-501T`).

    The bottom row's three Areas share 800 px. Area 5 holds the Big view, whose
    share of 160 px is less than the 300 it needs, so it is held at 300. Areas 3
    and 4 share the other 500 px by their fractions. The top border's line
    carries the bottom row's first border, so Area 4 narrows as the line moves
    right. Its fraction of the window is 0.8 - p, so it is drawn 500 (0.8 - p) /
    0.8 px wide, and it reaches its least size at p = 0.8 - 0.8 least / 500. A
    reading from the Area's share of the whole window would let the line go on
    to 0.8 - (least + 8) / 816. The splitter would then hold Area 4 at its least
    size, and draw the border short of where the layout stores it.
    """

    model = _layout(
        _column(
            (0.5, 0.5),
            _row((0.4, 0.6), _area(1), _area(2)),
            _row((0.4, 0.4, 0.2), _area(3), _area(4), Area(AreaId(5), _BIG)),
        ),
        6,
    )
    container = _show_sized(application, shown, model, (800 + 2 * AREA_HANDLE_WIDTH, 808))
    splitters = _splitters(container)
    top = splitters[(0,)].handle(1)
    assert isinstance(top, _AreaHandle)
    least = container.frame(AreaId(4)).minimumWidth()
    assert splitters[(1,)].sizes() == [250, 250, 300]

    start = _press(top)
    QTest.mouseMove(top, start + QPoint(200, 0))
    application.processEvents()

    # A numerical limit of one pixel of the 500 px that Areas 3 and 4 share,
    # which is 0.8 / 500 of the window.
    assert container.model.position(Handle(0, (1,), 0)) == pytest.approx(
        0.8 - 0.8 * least / 500, abs=0.8 / 500
    )
    assert splitters[(1,)].sizes() == [500 - least, least, 300]
    assert top.warning

    QTest.mouseRelease(
        top, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start + QPoint(200, 0)
    )


def test_a_stopped_drag_among_twenty_areas_lays_out_each_area_s_start_once(
    application: QApplication, shown: list[AreaLayout], monkeypatch: pytest.MonkeyPatch
) -> None:
    """`PL-3YND`: one pointer move lays out each Area's starting size once, not once per candidate.

    Four rows of five Areas share 1600 px across and 800 px down. Every row's first
    border is at 0.2, so the four borders are one line, and a drag of the top one
    moves them all. Each row's second Area lies between 0.2 and 0.4. A drag of 300 px
    to the right would leave it 20 px wide, less than its least width. So the line
    stops where those Areas reach their least width, `least / 1600` short of 0.4.

    The search for that place tries many candidate layouts for the one move.
    Each is compared with the layout the drag started from. That layout is the
    same for every candidate, so `apportion` lays out each Area's size in it once.
    """

    rows = tuple(
        _row((0.2,) * 5, *(_area(5 * row + column + 1) for column in range(5))) for row in range(4)
    )
    model = _layout(_column((0.25,) * 4, *rows), 21)
    container = _show(
        application, shown, model, (1600 + 4 * AREA_HANDLE_WIDTH, 800 + 3 * AREA_HANDLE_WIDTH)
    )
    splitters = _splitters(container)
    top = splitters[(0,)].handle(1)
    assert isinstance(top, _AreaHandle)
    least = container.frame(AreaId(2)).minimumWidth()
    start_tree = _tree(container)
    # The Area that each layout of the starting tree measures: the one given no bound.
    measured: list[AreaId] = []

    def recording(
        tree: Node, extent: PixelSize, handle_px: int, bounds: Mapping[AreaId, PixelSize]
    ) -> Apportionment:
        if tree is start_tree:
            measured.extend(area for area, bound in bounds.items() if bound == PixelSize(0, 0))

        return apportion(tree, extent, handle_px, bounds)

    monkeypatch.setattr(area_layout_module, "apportion", recording)

    start = _press(top)
    QTest.mouseMove(top, start + QPoint(300, 0))
    application.processEvents()

    assert top.warning
    assert measured, "the move compared no candidate with the starting layout"
    assert all(count == 1 for count in Counter(measured).values()), Counter(measured)

    # A numerical limit of one pixel of the 1600 px that each row shares.
    for row in range(4):
        assert container.model.position(Handle(0, (row,), 0)) == pytest.approx(
            0.4 - least / 1600, abs=1 / 1600
        )

    QTest.mouseRelease(
        top, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start + QPoint(300, 0)
    )


def test_a_view_chosen_for_an_area_too_small_for_it_is_shown_as_too_small(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """`PL-K285` Q3: choosing it is allowed, and the Area states the size it needs.

    Each half of 392 px is 196. The Big view needs 300, which would leave
    its neighbor less than its header, so the neighbor keeps its View and
    the chosen one is too small.
    """

    model = _layout(_row((0.5, 0.5), _area(1), _area(2)), 3)
    container = _show_sized(application, shown, model, (400, 600))

    container.choose_view(AreaId(2), _BIG)
    application.processEvents()

    assert [(entry.area_id, entry.needed) for entry in container.too_small()] == [
        (AreaId(2), PixelSize(300, 200 + _CHROME_PX))
    ]
    assert _texts(container.frame(AreaId(2))) == _too_small_texts(196, 600 - _CHROME_PX)
    assert container.frame(AreaId(1)).content.isVisible()
    assert _splitters(container)[()].sizes() == [196, 196]


def test_a_neighbour_gives_way_to_hold_a_chosen_view_at_its_need(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """A neighbor that can give the room and keep its header does so, and the model stays."""

    model = _layout(_row((0.5, 0.5), _area(1), _area(2)), 3)
    container = _show_sized(application, shown, model, (_SIDE_PX, 600))

    container.choose_view(AreaId(2), _BIG)
    application.processEvents()

    assert container.too_small() == ()
    assert _splitters(container)[()].sizes() == [400, 400]

    container.resize(600, 600)
    application.processEvents()

    # 592 px between them: the Big view keeps its 300 and the other takes the rest.
    assert _splitters(container)[()].sizes() == [292, 300]
    assert container.model == model.set_view(AreaId(2), _BIG)


def test_a_layout_opened_in_a_window_too_small_for_it_draws_no_area_below_its_header(
    application: QApplication, hosts: list[QWidget]
) -> None:
    """`PL-K285` Q2: no Area is drawn at a zero or clipped size, and each says what it lacks.

    At 400 by 300 px no Big view can have its 300 by 227, so each is too
    small.
    """

    _, container = _host_sized(application, hosts, LayoutModel.single_area(_VIEW), (400, 300))
    model = _layout(
        _column(
            (0.5, 0.5),
            _row((0.5, 0.5), Area(AreaId(1), _BIG), Area(AreaId(2), _BIG)),
            Area(AreaId(3), _BIG),
        ),
        4,
    )

    container.set_model(model)
    application.processEvents()

    assert (container.width(), container.height()) == (400, 300)
    assert {entry.area_id for entry in container.too_small()} == {AreaId(1), AreaId(2), AreaId(3)}

    for area_id in (AreaId(1), AreaId(2), AreaId(3)):
        frame = container.frame(area_id)
        assert frame.width() >= frame.minimumWidth() > 0
        assert frame.height() >= frame.minimumHeight() > 0
        assert not frame.content.isVisible()


def test_a_layout_in_a_scrolling_page_makes_the_page_the_size_its_areas_need(
    application: QApplication, hosts: list[QWidget]
) -> None:
    """`PL-K285` Q2: no Area is too small where its host can grow, as the dashboard's page does.

    The page fills a 400 px viewport until the layout needs more. Two Big
    views side by side need 608 px, so the page grows to that and scrolls.
    """

    page = QScrollArea()
    page.setWidgetResizable(True)
    container = AreaLayout(LayoutModel.single_area(_VIEW), _REQUESTS, registered=_SIZED, retired={})
    page.setWidget(container)
    page.resize(400, 400)
    page.show()
    application.processEvents()
    hosts.append(page)

    container.set_model(_layout(_row((0.5, 0.5), Area(AreaId(1), _BIG), Area(AreaId(2), _BIG)), 3))
    application.processEvents()

    assert container.too_small() == ()
    assert container.width() == 608
    assert _splitters(container)[()].sizes() == [300, 300]


_NARROW = ViewKind("narrow_view")
_WIDE = ViewKind("wide_view")


class _NarrowView(_TestView):
    """The View of `_NARROW`, whose registry entry declares a minimum of 60 by 100 px."""


class _WideView(_TestView):
    """The View of `_WIDE`, whose registry entry declares a minimum of 400 by 100 px."""


# A View narrower than its Area's header, beside a wide one, so that a least
# size counted from the Views' needs alone is too small (`PL-C9XP`).
_NARROW_AND_WIDE = registry(
    RegisteredView(_VIEW, "Test view", _TestView),
    RegisteredView(_NARROW, "Narrow view", _NarrowView, minimum=PixelSize(60, 100)),
    RegisteredView(_WIDE, "Wide view", _WideView, minimum=PixelSize(400, 100)),
)


def test_the_minimum_size_hint_counts_each_area_at_its_floor(
    application: QApplication, hosts: list[QWidget]
) -> None:
    """`PL-C9XP`: a host that can grow grows enough to draw a View narrower than its Area's header.

    The narrow View needs 60 px, but its Area's header needs more, and an
    Area is never drawn narrower than its header. So the row needs that
    header's width, the 8 px handle and the wide View's 400 px. The sum of
    the Views' needs and the handle, 60 + 8 + 400 = 468 px, would leave the
    page too narrow and one of the Views too small.
    """

    model = _layout(_row((0.5, 0.5), Area(AreaId(1), _NARROW), Area(AreaId(2), _WIDE)), 3)
    waiting = AreaLayout(model, _REQUESTS, registered=_NARROW_AND_WIDE, retired={})
    unshown = waiting.minimumSizeHint()
    # Before it is shown, the narrow Area is held at its floor, not its need.
    unshown_floor = waiting.frame(AreaId(1)).chooser.sizeHint().width() + 2 * _HEADER_MARGIN_PX
    assert waiting.frame(AreaId(1)).minimumWidth() == unshown_floor

    page = QScrollArea()
    page.setWidgetResizable(True)
    container = AreaLayout(model, _REQUESTS, registered=_NARROW_AND_WIDE, retired={})
    page.setWidget(container)
    page.resize(400, 400)
    page.show()
    application.processEvents()
    hosts.append(page)
    waiting.deleteLater()

    # An Area's floor is as wide as its View chooser and the header's margins.
    floor = container.frame(AreaId(1)).chooser.sizeHint().width() + 2 * _HEADER_MARGIN_PX
    hint = container.minimumSizeHint()

    assert floor > 60
    assert hint.width() == floor + AREA_HANDLE_WIDTH + 400
    assert (unshown.width(), unshown.height()) == (hint.width(), hint.height())
    assert container.width() == hint.width()
    assert container.too_small() == ()
    assert container.frame(AreaId(1)).content.isVisible()
    assert container.frame(AreaId(2)).content.isVisible()


def test_a_one_pixel_nudge_of_a_held_border_keeps_the_stored_fraction(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """`PL-97WX`: a drag maps the pointer through the sizes the splitter draws.

    The row splits 800 px as 0.7 / 0.3. The Big view on the right needs 300 px,
    which is more than its 240 px share. So it is held at 300, and the border
    is drawn at 500, not at 560. A press and a nudge of 1 px toward the held
    View move nothing on screen. So they leave the stored 0.7 and emit no
    `layout_changed`.
    A drag of 20 px the other way draws the border at 480, a share of
    480 / 800 = 0.6.
    """

    model = _layout(_row((0.7, 0.3), _area(1), Area(AreaId(2), _BIG)), 3)
    container = _show_sized(application, shown, model, (_SIDE_PX, _SIDE_PX))
    splitter = _splitters(container)[()]
    handle = splitter.handle(1)
    changed: list[LayoutModel] = []
    container.layout_changed.connect(changed.append)
    assert splitter.sizes() == [500, 300]

    start = _press(handle)
    QTest.mouseMove(handle, start + QPoint(1, 0))
    application.processEvents()

    assert container.model == model
    assert changed == []
    assert splitter.sizes() == [500, 300]

    QTest.mouseMove(handle, start + QPoint(-20, 0))
    application.processEvents()

    assert container.model.position(Handle(0, (), 0)) == 0.6
    assert splitter.sizes() == [480, 320]
    assert len(changed) == 1

    QTest.mouseRelease(
        handle, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start + QPoint(-20, 0)
    )
    application.processEvents()


def test_a_drag_into_a_held_neighbour_lights_the_border_warning(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """`PL-XX18`: a drag stopped by a held neighbor shows WARNING, as a keyboard step does.

    The row splits 800 px as 0.7 / 0.3. The Big view on the right needs 300 px, so it is
    held at 300 and the border is drawn at 500. A drag of 30 px to the right would make
    that View narrower than it needs. So the border stays at 500, the stored 0.7 stays,
    and the border's line turns WARNING. With the pointer back on the border, the line is
    no longer WARNING.
    """

    model = _layout(_row((0.7, 0.3), _area(1), Area(AreaId(2), _BIG)), 3)
    container = _show_sized(application, shown, model, (_SIDE_PX, _SIDE_PX))
    splitter = _splitters(container)[()]
    handle = splitter.handle(1)
    assert isinstance(handle, _AreaHandle)
    changed: list[LayoutModel] = []
    container.layout_changed.connect(changed.append)
    assert splitter.sizes() == [500, 300]

    start = _press(handle)
    QTest.mouseMove(handle, start)
    application.processEvents()

    assert handle.lit and not handle.warning

    QTest.mouseMove(handle, start + QPoint(30, 0))
    application.processEvents()

    assert container.model == model
    assert changed == []
    assert splitter.sizes() == [500, 300]
    assert handle.lit and handle.warning

    QTest.mouseMove(handle, start)
    application.processEvents()

    assert handle.lit and not handle.warning

    QTest.mouseRelease(handle, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
    application.processEvents()

    assert container.model == model
    assert not handle.warning


def test_a_press_in_a_window_below_the_floors_keeps_the_stored_fractions(
    application: QApplication, hosts: list[QWidget]
) -> None:
    """`PL-MH5T`: in a window too small for the Areas' floors, a border press changes nothing.

    Three Big views sit side by side in a window fixed at 300 px wide. Each Area's floor
    is as wide as its header, so the three floors and the two 8 px handles need more
    than 300 px. Qt then draws every Area at its floor, whatever the stored fractions
    say, so no border can move on screen. The fractions come from the reproduction in
    `PL-MH5T`, (0.4026, 0.4647, 0.1328), with the middle one cut to 0.4646 so that
    they sum to one. A press and a move of zero pixels on either border used to rewrite
    the fractions. Now the fractions are kept, and no `layout_changed` is emitted. A drag
    of 30 px is stopped in the same way, and the border's line turns WARNING to say so.
    """

    fractions = (0.4026, 0.4646, 0.1328)
    model = _layout(
        _row(fractions, Area(AreaId(1), _BIG), Area(AreaId(2), _BIG), Area(AreaId(3), _BIG)), 4
    )
    _, container = _host_sized(application, hosts, model, (300, 300))
    splitter = _splitters(container)[()]
    floors = [container.frame(AreaId(number)).minimumWidth() for number in (1, 2, 3)]
    assert container.width() == 300
    assert sum(floors) + 2 * AREA_HANDLE_WIDTH > 300
    drawn = splitter.sizes()
    changed: list[LayoutModel] = []
    container.layout_changed.connect(changed.append)

    for index in (1, 2):
        handle = splitter.handle(index)
        assert isinstance(handle, _AreaHandle)

        start = _press(handle)
        QTest.mouseMove(handle, start)
        application.processEvents()

        assert _tree(container).sizes == fractions
        assert changed == []
        assert not handle.warning

        QTest.mouseMove(handle, start + QPoint(-30, 0))
        application.processEvents()

        assert _tree(container).sizes == fractions
        assert changed == []
        assert splitter.sizes() == drawn
        assert handle.warning

        QTest.mouseRelease(handle, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
        application.processEvents()

        assert not handle.warning

    assert container.model == model


def test_a_press_on_a_border_inside_a_split_below_its_floors_keeps_the_stored_fractions(
    application: QApplication, hosts: list[QWidget]
) -> None:
    """`PL-MH5T`: a border whose enclosing split is too small for its floors does not move.

    The outer row gives 0.8 of a 370 px window to a column and 0.2 to a fourth Area. The
    column's top half is a row of two Areas. The floors of those two Areas, the fourth
    Area's floor and the two handles together need more than 370 px. So Qt draws the
    column, and the row inside it, narrower than the 0.8 of the window that the
    apportionment gives them. Qt also holds each Area's frame at its floor. A press and a
    move of zero pixels on the inner row's border used to rewrite the row's 0.5 / 0.5. Now
    the 0.5 / 0.5 is kept, no `layout_changed` is emitted, and the border's line does not
    turn WARNING. Found by the branch's blind review.
    """

    model = _layout(
        _row(
            (0.8, 0.2),
            _column((0.5, 0.5), _row((0.5, 0.5), _area(1), _area(2)), _area(3)),
            _area(4),
        ),
        5,
    )
    _, container = _host_sized(application, hosts, model, (370, 400))
    inner = _splitters(container)[(0, 0)]
    floors = [container.frame(AreaId(number)).minimumWidth() for number in (1, 2, 4)]
    assert sum(floors) + 2 * AREA_HANDLE_WIDTH > 370
    handle = inner.handle(1)
    assert isinstance(handle, _AreaHandle)
    changed: list[LayoutModel] = []
    container.layout_changed.connect(changed.append)

    start = _press(handle)
    QTest.mouseMove(handle, start)
    application.processEvents()

    assert container.model == model
    assert changed == []
    assert not handle.warning

    QTest.mouseRelease(handle, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
    application.processEvents()

    assert container.model == model


def test_the_least_size_of_the_layout_is_the_sum_of_what_its_areas_need(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """`PL-K285` Q4: Qt's minimum size is the model's, so the window cannot be made smaller.

    Two Big views side by side need 300 + 8 + 300 px across. Each Big view
    needs 200 px and the 27 px header and rule, so the column needs two of
    those with the handle between them.
    """

    model = _layout(
        _column(
            (0.5, 0.5),
            _row((0.5, 0.5), Area(AreaId(1), _BIG), Area(AreaId(2), _BIG)),
            Area(AreaId(3), _BIG),
        ),
        4,
    )
    container = _show_sized(application, shown, model, (_SIDE_PX, _SIDE_PX))
    need = 200 + _CHROME_PX

    assert container.minimum_extent() == PixelSize(608, 2 * need + AREA_HANDLE_WIDTH)
    hint = container.minimumSizeHint()
    assert (hint.width(), hint.height()) == (608, 2 * need + AREA_HANDLE_WIDTH)


_WRAPPED = ViewKind("wrapped_view")


class _WrappedView(_TestView):
    """The View of `_WRAPPED`: one long label that wraps, whose entry asks for the whole View."""

    def __init__(self, context: ViewContext) -> None:
        super().__init__(context)
        self.label = QLabel(" ".join(["A sentence long enough to wrap onto many lines."] * 8))
        self.label.setWordWrap(True)
        QVBoxLayout(self).addWidget(self.label)


_WHOLE = registry(
    RegisteredView(_VIEW, "Test view", _TestView),
    RegisteredView(_WRAPPED, "Wrapped view", _WrappedView, minimum=PixelSize(60, 20), whole=True),
)


def test_a_view_that_asks_to_be_whole_gets_every_line_of_a_wrapped_label(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """`PL-D5J4`: an Area whose View asks to be whole holds every line of a label that wraps.

    Qt's least size for a widget counts a wrapped label as one line. The
    wrapped View has a small share under the test View, so its Area is held at
    its need, and the container is narrow, so the label takes many lines. Its
    Area must hold all of them, with no scroll bar. Before the fix the Area
    was sized from the least size alone, and most of the label was below its
    edge.
    """

    model = _layout(_column((0.95, 0.05), Area(AreaId(1), _VIEW), Area(AreaId(2), _WRAPPED)), 3)
    container = AreaLayout(model, _REQUESTS, registered=_WHOLE, retired={})
    container.resize(300, 800)
    container.show()
    application.processEvents()
    shown.append(container)
    container.follow_needs()
    application.processEvents()
    frame = container.frame(AreaId(2))
    scroll = frame.view_scroll
    (view,) = (built for built in _BUILT if isinstance(built, _WrappedView))
    line = view.label.fontMetrics().lineSpacing()

    assert scroll is not None
    assert view.label.height() > 4 * line, "the label did not wrap onto many lines"
    assert scroll.verticalScrollBar().maximum() == 0


def test_the_least_size_is_what_the_views_need_even_where_their_areas_are_too_small(
    application: QApplication, hosts: list[QWidget]
) -> None:
    """A host that cannot give the room is still told how much room would draw every View."""

    model = _layout(_row((0.5, 0.5), Area(AreaId(1), _BIG), Area(AreaId(2), _BIG)), 3)
    _, container = _host_sized(application, hosts, model, (500, 600))

    assert [entry.area_id for entry in container.too_small()] == [AreaId(2)]
    hint = container.minimumSizeHint()
    assert (hint.width(), hint.height()) == (608, 200 + _CHROME_PX)


def test_a_keyboard_step_toward_a_held_view_keeps_the_stored_fraction(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """`PL-97WX`: a step is mapped through the drawn sizes, as a drag is.

    The row splits 800 px as 0.7 / 0.3. The Big view on the right is held at
    300 px, so the border is drawn at 500. A step right would make that View
    narrower than it needs, so the border stops there. The border's line turns
    WARNING, and the stored 0.7 stays. A step left draws the border at
    500 - 20 = 480, a share of 480 / 800 = 0.6.
    """

    model = _layout(_row((0.7, 0.3), _area(1), Area(AreaId(2), _BIG)), 3)
    container = _show_sized(application, shown, model, (_SIDE_PX, _SIDE_PX))
    splitter = _splitters(container)[()]
    border = splitter.handle(1)
    assert isinstance(border, _AreaHandle)
    changed: list[LayoutModel] = []
    container.layout_changed.connect(changed.append)
    container.focus_border(Handle(0, (), 0))
    application.processEvents()

    QTest.keyClick(border, Qt.Key.Key_Right)
    application.processEvents()

    assert container.model == model
    assert changed == []
    assert splitter.sizes() == [500, 300]
    assert border.warning

    QTest.keyClick(border, Qt.Key.Key_Left)
    application.processEvents()

    assert container.model.position(Handle(0, (), 0)) == (500 - AREA_KEYBOARD_STEP) / 800
    assert splitter.sizes() == [500 - AREA_KEYBOARD_STEP, 300 + AREA_KEYBOARD_STEP]
    assert len(changed) == 1
    assert not border.warning


def test_escape_after_a_drag_of_a_focused_border_leaves_the_drag_in_place(
    application: QApplication, shown: list[AreaLayout]
) -> None:
    """A drag ends the keyboard resize, so Escape does not go back past it (`PL-M352`)."""

    container = _show(application, shown, _layout(_row((0.5, 0.5), _area(1), _area(2)), 3))
    splitter = _splitters(container)[()]
    border = splitter.handle(1)
    container.focus_border(Handle(0, (), 0))
    application.processEvents()
    QTest.keyClick(border, Qt.Key.Key_Right)
    step = AREA_KEYBOARD_STEP
    assert splitter.sizes() == [400 + step, 400 - step]

    _drag(application, splitter, 1, 100)
    dragged = container.model
    assert splitter.sizes() == [500 + step, 300 - step]

    QTest.keyClick(border, Qt.Key.Key_Escape)
    assert container.model == dragged
    assert splitter.sizes() == [500 + step, 300 - step]
