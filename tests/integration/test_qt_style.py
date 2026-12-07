"""Four control edges that Qt's Fusion style draws below 3:1, and how `InterfaceStyle` fixes them.

WCAG 2.2 SC 1.4.11 asks 3:1 of the visual information that identifies a
control, against the colours beside it. Fusion, the platform style on Linux and
in CI, derives four such edges from the declared palette at 1.1 to 2.0:1: a
scroll bar's handle against its groove, and the edge of a check box, an entry
and a spin box against the panel. `InterfaceStyle` draws over each one.

Fusion marks the focus by drawing the edge in a shade of the highlight colour,
which differs from the new edge by only 1.6:1. So the style draws the
interface's focus ring instead, and the focus tests ask that the pixels the
ring covers change by 3:1 or more when the focus arrives. That is the change
WCAG 2.2 SC 2.4.13 asks of a focus indicator, which `theme.FOCUS_RING_WIDTH`
cites. A scroll box's ring runs along the edge where Qt places the scroll bar,
whose handle the style fills, so one test asks the same 3:1 of every pixel
under that ring.

Each test measures the pixels as drawn, with `contrast_check.contrast_ratio`,
which computes WCAG 2.2's contrast ratio. The expected 3:1 is the criterion's
own figure, so no expected value is read from the code under test.

**Every 3:1 measurement carries a guard.** The same control, drawn by plain
Fusion, measures below 3:1 at the same pixels. Without the guard, a
measurement taken at the wrong pixel, such as two pixels of the panel, could
pass while measuring nothing. The tests that ask the style to leave pixels
alone compare them with the same pixels drawn by plain Fusion, or by the
style in another state.
"""

from collections.abc import Callable, Iterator

import contrast_check
import pytest
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPalette
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDateEdit,
    QDoubleSpinBox,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollBar,
    QSpinBox,
    QStyle,
    QStyleFactory,
    QStyleOptionButton,
    QStyleOptionComboBox,
    QStyleOptionSlider,
    QVBoxLayout,
    QWidget,
)

from anesthesia_sim.app.qt_style import FUSION_STYLE_NAME, InterfaceStyle, install_interface_style
from anesthesia_sim.app.qt_widgets import FittedScroll, declare_interface_colours
from anesthesia_sim.app.theme import FOCUS_RING_WIDTH, INK, PANEL

#: SC 1.4.11's minimum for a user-interface component, WCAG 2.2.
NON_TEXT_MINIMUM = 3.0

#: The pages built by `_drawn`, kept alive until the module ends. A page that
#: is garbage-collected takes the control under test with it.
_PAGES: list[QWidget] = []


@pytest.fixture(scope="module")
def application() -> Iterator[QApplication]:
    existing = QApplication.instance()

    yield existing if isinstance(existing, QApplication) else QApplication([])

    _PAGES.clear()


def _fusion() -> QStyle:
    style = QStyleFactory.create(FUSION_STYLE_NAME)
    assert style is not None, "Qt offers no Fusion style here, so nothing below can be measured"

    return style


def _drawn(
    control: QWidget,
    style: QStyle,
    application: QApplication,
    *,
    focused: bool = False,
    by_keyboard: bool = False,
) -> QImage:
    """Draw `control` in `style` on a panel, and return the panel's pixels.

    The control is laid out on a page whose colours are the interface's, as
    every panel's are. A button above it holds the focus, unless `focused`
    asks for the control to hold it. The pointer gives it the focus, unless
    `by_keyboard` asks for Tab to move the focus from the button to it.
    """

    page = QWidget()
    declare_interface_colours(page)
    layout = QVBoxLayout(page)
    sink = QPushButton("focus")
    layout.addWidget(sink)
    layout.addWidget(control)
    page.setStyle(style)
    control.setStyle(style)
    page.resize(240, 260)
    page.show()
    page.activateWindow()
    (control if focused and not by_keyboard else sink).setFocus(Qt.FocusReason.MouseFocusReason)
    application.processEvents()

    if focused and by_keyboard:
        QTest.keyClick(sink, Qt.Key.Key_Tab)
        application.processEvents()
        assert page.testAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange)

    assert control.hasFocus() is focused, "the focus is not where the test put it"
    _PAGES.append(page)
    image = page.grab().toImage()
    assert image.devicePixelRatio() == 1, "the pixel arithmetic below assumes one pixel a point"

    return image


def _ratio(image: QImage, first: QPoint, second: QPoint) -> float:
    return _change(image, first, image, second)


def _change(first: QImage, first_at: QPoint, second: QImage, second_at: QPoint) -> float:
    """Return the contrast ratio between a pixel of one image and a pixel of another."""

    return contrast_check.contrast_ratio(
        first.pixelColor(first_at).name().upper(), second.pixelColor(second_at).name().upper()
    )


def _field_edge(control: QWidget) -> tuple[QPoint, QPoint]:
    """Return the pixel of a field's left edge at mid-height, and the panel pixel left of it."""

    geometry = control.geometry()
    edge = QPoint(geometry.left(), geometry.center().y())

    return edge, edge - QPoint(1, 0)


def _box_edge(box: QCheckBox) -> tuple[QPoint, QPoint]:
    """Return the pixel of a check box's left edge at mid-height, and the panel pixel left of it."""

    option = QStyleOptionButton()
    box.initStyleOption(option)
    indicator = box.style().subElementRect(QStyle.SubElement.SE_CheckBoxIndicator, option, box)
    edge = box.geometry().topLeft() + QPoint(indicator.left(), indicator.center().y())

    return edge, edge - QPoint(1, 0)


def _entry() -> QWidget:
    return QLineEdit("1.8")


def _spin_box() -> QWidget:
    return QSpinBox()


def _double_spin_box() -> QWidget:
    return QDoubleSpinBox()


def _date_field() -> QWidget:
    """A date field with a calendar, as the agent cost View's price form builds it."""

    field = QDateEdit()
    field.setCalendarPopup(True)

    return field


def _check_box(state: Qt.CheckState) -> Callable[[], QWidget]:
    def build() -> QWidget:
        box = QCheckBox("Fat")
        box.setTristate(state == Qt.CheckState.PartiallyChecked)
        box.setCheckState(state)

        return box

    return build


_FIELDS = {"entry": _entry, "spin box": _spin_box, "double spin box": _double_spin_box}
_BOXES = {
    "unchecked": _check_box(Qt.CheckState.Unchecked),
    "checked": _check_box(Qt.CheckState.Checked),
    "partly checked": _check_box(Qt.CheckState.PartiallyChecked),
}


@pytest.mark.parametrize("build", _FIELDS.values(), ids=_FIELDS.keys())
def test_a_field_edge_meets_3_to_1_against_the_panel(
    build: Callable[[], QWidget], application: QApplication
) -> None:
    """An entry's and a spin box's edge reach SC 1.4.11's 3:1 against the panel beside them."""

    control = build()
    image = _drawn(control, InterfaceStyle(), application)
    edge, outside = _field_edge(control)

    plain = build()
    plain_image = _drawn(plain, _fusion(), application)

    assert _ratio(plain_image, *_field_edge(plain)) < NON_TEXT_MINIMUM, (
        "plain Fusion already meets 3:1 here, so this measurement may be at the wrong pixel"
    )
    assert _ratio(image, edge, outside) >= NON_TEXT_MINIMUM


@pytest.mark.parametrize("build", _BOXES.values(), ids=_BOXES.keys())
def test_a_check_box_edge_meets_3_to_1_against_the_panel(
    build: Callable[[], QWidget], application: QApplication
) -> None:
    """A check box's edge reaches 3:1 against the panel, in each of its three states."""

    box = build()
    assert isinstance(box, QCheckBox)
    image = _drawn(box, InterfaceStyle(), application)

    plain = build()
    assert isinstance(plain, QCheckBox)
    plain_image = _drawn(plain, _fusion(), application)

    assert _ratio(plain_image, *_box_edge(plain)) < NON_TEXT_MINIMUM, (
        "plain Fusion already meets 3:1 here, so this measurement may be at the wrong pixel"
    )
    assert _ratio(image, *_box_edge(box)) >= NON_TEXT_MINIMUM


@pytest.mark.parametrize("by_keyboard", [False, True], ids=["clicked", "tabbed"])
def test_a_focused_check_box_keeps_its_resting_edge(
    by_keyboard: bool, application: QApplication
) -> None:
    """A check box with the focus keeps the edge it has at rest, at 3:1, however the focus came.

    Fusion draws a check box that the keyboard focused with an edge in its
    focus colour, and leaves a clicked one with its faint resting edge. The
    style draws the same edge in all three cases, and shows the focus round
    the label instead. The guard checks that plain Fusion fails one of the
    two assertions.
    """

    def edge_colour_and_ratio(style: QStyle, *, focused: bool) -> tuple[str, float]:
        box = QCheckBox("Fat")
        image = _drawn(box, style, application, focused=focused, by_keyboard=by_keyboard)
        edge, outside = _box_edge(box)

        return image.pixelColor(edge).name().upper(), _ratio(image, edge, outside)

    plain_resting, _ = edge_colour_and_ratio(_fusion(), focused=False)
    plain_focused, plain_ratio = edge_colour_and_ratio(_fusion(), focused=True)
    assert plain_focused != plain_resting or plain_ratio < NON_TEXT_MINIMUM, (
        "plain Fusion already passes here, so this measurement may be at the wrong pixel"
    )

    resting, _ = edge_colour_and_ratio(InterfaceStyle(), focused=False)
    focused, ratio = edge_colour_and_ratio(InterfaceStyle(), focused=True)
    assert focused == resting
    assert ratio >= NON_TEXT_MINIMUM


def test_a_date_field_s_border_meets_3_to_1_beside_its_arrow(application: QApplication) -> None:
    """A date field's border reaches 3:1 above its arrow, where Fusion draws a button.

    The pixel measured is on the top edge, 8 px from the right end, which is
    above the arrow.
    """

    def above_arrow(field: QWidget) -> tuple[QPoint, QPoint]:
        geometry = field.geometry()
        edge = QPoint(geometry.right() - 8, geometry.top())

        return edge, edge - QPoint(0, 1)

    field = _date_field()
    image = _drawn(field, InterfaceStyle(), application)
    plain = _date_field()
    plain_image = _drawn(plain, _fusion(), application)

    assert _ratio(plain_image, *above_arrow(plain)) < NON_TEXT_MINIMUM, (
        "plain Fusion already meets 3:1 here, so this measurement may be at the wrong pixel"
    )
    assert _ratio(image, *above_arrow(field)) >= NON_TEXT_MINIMUM
    assert _ratio(image, *_field_edge(field)) >= NON_TEXT_MINIMUM


def test_a_focused_date_field_s_ring_runs_over_its_arrow(application: QApplication) -> None:
    """A focused date field's ring runs along the top of its arrow too.

    Fusion draws the arrow as a button over the right of the border, after
    the border and its focus mark. The pixel measured is one inside the top
    edge, 8 px from the right end, which is above the arrow.
    """

    def inside_top(field: QWidget) -> QPoint:
        geometry = field.geometry()

        return QPoint(geometry.right() - 8, geometry.top() + 1)

    drawn = {}

    for name, style in (("ours", InterfaceStyle), ("plain", _fusion)):
        for focused in (False, True):
            field = _date_field()
            drawn[name, focused] = (
                _drawn(field, style(), application, focused=focused),
                inside_top(field),
            )

    assert _change(*drawn["plain", False], *drawn["plain", True]) < NON_TEXT_MINIMUM, (
        "plain Fusion already changes by 3:1 here, so this measurement may be at the wrong pixel"
    )
    assert _change(*drawn["ours", False], *drawn["ours", True]) >= NON_TEXT_MINIMUM


def test_a_date_field_tabbed_into_shows_no_line_of_fusion_s_beside_its_arrow(
    application: QApplication,
) -> None:
    """A date field that the keyboard focused looks as at rest inside its ring, around the arrow.

    Fusion draws a line in the highlight colour down the left of the arrow
    when the keyboard gives the field the focus. The arrow's rectangle, less
    the ring along its top, right and bottom, is compared with the same
    rectangle at rest. The guard checks that plain Fusion's differs.
    """

    def arrow(field: QWidget) -> QRect:
        # Qt draws a date field with a calendar from such an option.
        option = QStyleOptionComboBox()
        option.initFrom(field)
        option.editable = True
        option.frame = True
        rect = field.style().subControlRect(
            QStyle.ComplexControl.CC_ComboBox, option, QStyle.SubControl.SC_ComboBoxArrow, field
        )
        ring = FOCUS_RING_WIDTH

        return rect.translated(field.geometry().topLeft()).adjusted(0, ring, -ring, -ring)

    drawn = {}

    for name, style in (("ours", InterfaceStyle), ("plain", _fusion)):
        for focused in (False, True):
            field = _date_field()
            image = _drawn(field, style(), application, focused=focused, by_keyboard=focused)
            drawn[name, focused] = image.copy(arrow(field))

    assert drawn["plain", True] != drawn["plain", False], (
        "plain Fusion draws no focus mark here, so this compares the wrong pixels"
    )
    assert drawn["ours", True] == drawn["ours", False]


@pytest.mark.parametrize(
    "build", [_spin_box, _double_spin_box], ids=["spin box", "double spin box"]
)
def test_a_spin_box_s_top_and_bottom_edges_lie_on_fusion_s_frame(
    build: Callable[[], QWidget], application: QApplication
) -> None:
    """A spin box's top and bottom edges lie on the rows of Fusion's frame, and no further out.

    Fusion leaves one row of the panel above and below a spin box's frame.
    The pixels measured are 10 px in from the left, clear of the rounded
    corner. The guard checks that plain Fusion's faint frame is on the rows
    measured.
    """

    def rows(box: QWidget) -> tuple[QPoint, QPoint, QPoint, QPoint, QPoint, QPoint]:
        geometry = box.geometry()
        left = geometry.left() + 10
        top, bottom = geometry.top(), geometry.bottom()

        return (
            QPoint(left, top - 1),
            QPoint(left, top),
            QPoint(left, top + 1),
            QPoint(left, bottom + 1),
            QPoint(left, bottom),
            QPoint(left, bottom - 1),
        )

    plain = build()
    plain_image = _drawn(plain, _fusion(), application)
    box = build()
    image = _drawn(box, InterfaceStyle(), application)
    plain_rows = rows(plain)
    box_rows = rows(box)

    for outside, blank, frame in (plain_rows[:3], plain_rows[3:]):
        assert plain_image.pixelColor(blank) == plain_image.pixelColor(outside), (
            "plain Fusion draws on the row outside its frame, so the rows measured are wrong"
        )
        assert plain_image.pixelColor(frame) != plain_image.pixelColor(outside)
        assert _ratio(plain_image, frame, outside) < NON_TEXT_MINIMUM, (
            "plain Fusion already meets 3:1 here, so this measurement may be at the wrong pixel"
        )

    for outside, blank, frame in (box_rows[:3], box_rows[3:]):
        assert image.pixelColor(blank) == image.pixelColor(outside)
        assert _ratio(image, frame, outside) >= NON_TEXT_MINIMUM


_FOCUSED_FIELDS = {**_FIELDS, "date field": _date_field}


@pytest.mark.parametrize("build", _FOCUSED_FIELDS.values(), ids=_FOCUSED_FIELDS.keys())
def test_a_focused_field_changes_by_3_to_1_where_its_ring_is(
    build: Callable[[], QWidget], application: QApplication
) -> None:
    """A field that takes the focus changes by 3:1 or more at the pixel inside its edge.

    The ring covers the edge and that pixel. A click gives the focus here,
    because Fusion marks a focused field however the focus came. Under plain
    Fusion the same pixel changes by less than 3:1, which is what the guard
    checks.
    """

    def inside_edge(field: QWidget) -> QPoint:
        edge, _ = _field_edge(field)

        return edge + QPoint(1, 0)

    resting = build()
    resting_image = _drawn(resting, InterfaceStyle(), application)
    focused = build()
    focused_image = _drawn(focused, InterfaceStyle(), application, focused=True)
    plain_resting = build()
    plain_resting_image = _drawn(plain_resting, _fusion(), application)
    plain_focused = build()
    plain_focused_image = _drawn(plain_focused, _fusion(), application, focused=True)

    plain_change = _change(
        plain_resting_image,
        inside_edge(plain_resting),
        plain_focused_image,
        inside_edge(plain_focused),
    )
    assert plain_change < NON_TEXT_MINIMUM, (
        "plain Fusion already changes by 3:1 here, so this measurement may be at the wrong pixel"
    )
    assert (
        _change(resting_image, inside_edge(resting), focused_image, inside_edge(focused))
        >= NON_TEXT_MINIMUM
    )
    assert _ratio(focused_image, *_field_edge(focused)) >= NON_TEXT_MINIMUM


def test_a_check_box_shows_a_ring_round_its_label_only_when_tabbed_into(
    application: QApplication,
) -> None:
    """A check box that the keyboard focused changes by 3:1 or more where Fusion frames its label.

    The pixel measured is the left side of the frame Fusion draws round the
    label, at mid-height. Fusion draws that frame faintly, which the guard
    checks. A check box that a click focused shows no ring, as Fusion shows
    no frame then.
    """

    def frame_side(box: QCheckBox) -> QPoint:
        option = QStyleOptionButton()
        box.initStyleOption(option)
        frame = box.style().subElementRect(QStyle.SubElement.SE_CheckBoxFocusRect, option, box)

        return box.geometry().topLeft() + QPoint(frame.left(), frame.center().y())

    images = {}

    for name, style in (("ours", InterfaceStyle), ("plain", _fusion)):
        for focused in (False, True):
            box = QCheckBox("Fat")
            image = _drawn(box, style(), application, focused=focused, by_keyboard=focused)
            images[name, focused] = image.pixelColor(frame_side(box)).name().upper()

    clicked = QCheckBox("Fat")
    clicked_image = _drawn(clicked, InterfaceStyle(), application, focused=True)

    plain_change = contrast_check.contrast_ratio(images["plain", False], images["plain", True])
    assert plain_change < NON_TEXT_MINIMUM, (
        "plain Fusion already changes by 3:1 here, so this measurement may be at the wrong pixel"
    )
    assert contrast_check.contrast_ratio(images["ours", False], images["ours", True]) >= (
        NON_TEXT_MINIMUM
    )
    assert clicked_image.pixelColor(frame_side(clicked)).name().upper() == images["ours", False]


def test_a_check_box_with_no_label_keeps_fusion_s_frame_inside_its_box(
    application: QApplication,
) -> None:
    """A check box with no label, tabbed into, gets no ring inside its box.

    A ring there would cross the tick. Fusion frames the focus of such a box
    inside the box. The pixels inside
    the box's edge are compared with the same pixels drawn by plain Fusion.
    """

    def inside(box: QCheckBox, image: QImage) -> QImage:
        option = QStyleOptionButton()
        box.initStyleOption(option)
        indicator = box.style().subElementRect(QStyle.SubElement.SE_CheckBoxIndicator, option, box)

        return image.copy(indicator.translated(box.geometry().topLeft()).adjusted(1, 1, -1, -1))

    drawn = []

    for style in (InterfaceStyle, _fusion):
        box = QCheckBox()
        box.setChecked(True)
        image = _drawn(box, style(), application, focused=True, by_keyboard=True)
        drawn.append(inside(box, image))

    assert drawn[0] == drawn[1]


def test_the_style_changes_only_the_edge_of_an_entry(application: QApplication) -> None:
    """Every pixel the style changes in an entry lies on the entry's edge.

    The edge is the outermost ring of pixels, and the pixel just inside each
    corner, which the edge's rounded corner crosses. The text, the fill and
    the line of shadow under the top edge stay as Fusion draws them.
    """

    ours, plain = QLineEdit("1.8"), QLineEdit("1.8")
    image = _drawn(ours, InterfaceStyle(), application).copy(ours.geometry())
    plain_image = _drawn(plain, _fusion(), application).copy(plain.geometry())
    right, bottom = image.width() - 1, image.height() - 1
    inner = QRect(1, 1, image.width() - 2, image.height() - 2)
    corners = {
        QPoint(1, 1),
        QPoint(right - 1, 1),
        QPoint(1, bottom - 1),
        QPoint(right - 1, bottom - 1),
    }
    changed = [
        QPoint(x, y)
        for y in range(image.height())
        for x in range(image.width())
        if image.pixelColor(x, y) != plain_image.pixelColor(x, y)
    ]

    assert changed, "nothing changed, so the style drew nothing over the entry"
    assert [point for point in changed if inner.contains(point) and point not in corners] == []


def _bar(orientation: Qt.Orientation) -> QScrollBar:
    bar = QScrollBar(orientation)
    bar.setRange(0, 100)
    bar.setPageStep(20)

    if orientation == Qt.Orientation.Vertical:
        bar.setFixedSize(16, 200)
    else:
        bar.setFixedSize(200, 16)

    return bar


def _handle_and_groove(bar: QScrollBar) -> tuple[QPoint, QPoint]:
    """Return the centre of a scroll bar's handle, and a groove pixel beyond it.

    The value is 0, so the handle is at the start of the bar and the groove
    pixel is halfway along it.
    """

    option = QStyleOptionSlider()
    bar.initStyleOption(option)
    handle = bar.style().subControlRect(
        QStyle.ComplexControl.CC_ScrollBar, option, QStyle.SubControl.SC_ScrollBarSlider, bar
    )
    origin = bar.geometry().topLeft()
    middle = bar.rect().center()
    assert not handle.contains(middle), "the handle covers the middle of the bar"

    return origin + handle.center(), origin + middle


_BARS = {"vertical": Qt.Orientation.Vertical, "horizontal": Qt.Orientation.Horizontal}


@pytest.mark.parametrize("orientation", _BARS.values(), ids=_BARS.keys())
def test_a_scroll_bar_handle_meets_3_to_1_against_its_groove(
    orientation: Qt.Orientation, application: QApplication
) -> None:
    """A scroll bar's handle reaches 3:1 against its groove."""

    bar = _bar(orientation)
    image = _drawn(bar, InterfaceStyle(), application)
    plain = _bar(orientation)
    plain_image = _drawn(plain, _fusion(), application)

    assert _ratio(plain_image, *_handle_and_groove(plain)) < NON_TEXT_MINIMUM, (
        "plain Fusion already meets 3:1 here, so this measurement may be at the wrong pixel"
    )
    assert _ratio(image, *_handle_and_groove(bar)) >= NON_TEXT_MINIMUM


@pytest.mark.parametrize("orientation", _BARS.values(), ids=_BARS.keys())
def test_the_handle_drawn_covers_the_whole_of_fusion_s_handle(
    orientation: Qt.Orientation, application: QApplication
) -> None:
    """Every pixel of Fusion's handle along the bar's middle is drawn in the new handle's colour.

    Fusion's handle is found as the run of pixels around its centre that
    differ from the groove. The run is looked for from one pixel before the
    groove to one pixel after it, because Fusion's handle reaches one pixel
    past each end of its own rectangle. A handle drawn short or out of place
    leaves part of Fusion's showing.
    """

    def along_bar(bar: QScrollBar) -> list[QPoint]:
        option = QStyleOptionSlider()
        bar.initStyleOption(option)
        groove = bar.style().subControlRect(
            QStyle.ComplexControl.CC_ScrollBar, option, QStyle.SubControl.SC_ScrollBarGroove, bar
        )
        middle = bar.rect().center()
        origin = bar.geometry().topLeft()

        if orientation == Qt.Orientation.Vertical:
            span = range(groove.top() - 1, groove.bottom() + 2)

            return [origin + QPoint(middle.x(), y) for y in span]

        span = range(groove.left() - 1, groove.right() + 2)

        return [origin + QPoint(x, middle.y()) for x in span]

    plain = _bar(orientation)
    plain_image = _drawn(plain, _fusion(), application)
    plain_centre, plain_groove = _handle_and_groove(plain)
    groove_colour = plain_image.pixelColor(plain_groove)
    points = along_bar(plain)
    first = last = points.index(plain_centre)

    while first > 0 and plain_image.pixelColor(points[first - 1]) != groove_colour:
        first -= 1

    while last < len(points) - 1 and plain_image.pixelColor(points[last + 1]) != groove_colour:
        last += 1

    fusion_handle = points[first : last + 1]
    assert len(fusion_handle) > 2, "no handle was found along the bar, so nothing is measured"

    bar = _bar(orientation)
    image = _drawn(bar, InterfaceStyle(), application)
    centre, _ = _handle_and_groove(bar)
    shift = bar.geometry().topLeft() - plain.geometry().topLeft()
    colours = {image.pixelColor(point + shift).name().upper() for point in fusion_handle}

    assert colours == {image.pixelColor(centre).name().upper()}


def _handle_drawn(
    state: QStyle.StateFlag, active: QStyle.SubControl
) -> tuple[QImage, QPoint, QPoint]:
    """Draw a vertical scroll bar in a state.

    Return the image, the centre of the handle and a pixel of the groove.
    """

    bar = _bar(Qt.Orientation.Vertical)
    style = InterfaceStyle()
    bar.setStyle(style)
    option = QStyleOptionSlider()
    bar.initStyleOption(option)
    # `QScrollBar` asks for every part when it paints itself, as here.
    option.subControls = QStyle.SubControl.SC_All
    option.state |= state
    option.activeSubControls = active
    image = QImage(bar.size(), QImage.Format.Format_RGB32)
    image.fill(QColor(PANEL))
    painter = QPainter(image)
    style.drawComplexControl(QStyle.ComplexControl.CC_ScrollBar, option, painter, bar)
    painter.end()

    return image, *_handle_and_groove(bar)


@pytest.mark.parametrize(
    "state",
    [QStyle.StateFlag.State_MouseOver, QStyle.StateFlag.State_Sunken],
    ids=["hovered", "dragged"],
)
def test_a_handle_under_the_pointer_or_dragged_turns_ink(
    state: QStyle.StateFlag, application: QApplication
) -> None:
    """The handle turns INK under the pointer and while dragged, and stays above 3:1."""

    image, handle, groove = _handle_drawn(state, QStyle.SubControl.SC_ScrollBarSlider)

    assert image.pixelColor(handle).name().upper() == INK.upper()
    assert _ratio(image, handle, groove) >= NON_TEXT_MINIMUM


def test_a_handle_stays_as_at_rest_while_the_pointer_is_over_the_groove(
    application: QApplication,
) -> None:
    """The handle keeps its resting colour, which is not INK, while the pointer is off it."""

    resting, handle, _ = _handle_drawn(QStyle.StateFlag.State_None, QStyle.SubControl.SC_None)
    elsewhere, _, _ = _handle_drawn(
        QStyle.StateFlag.State_MouseOver, QStyle.SubControl.SC_ScrollBarAddPage
    )

    assert resting.pixelColor(handle).name().upper() != INK.upper()
    assert elsewhere.pixelColor(handle) == resting.pixelColor(handle)


def test_the_pixels_past_a_handle_s_ends_keep_their_resting_colour_under_the_pointer(
    application: QApplication,
) -> None:
    """The rows that Fusion's handle reaches past the ends of its own rectangle stay as at rest.

    The bar repaints only the handle's own rectangle when the pointer moves on
    or off the handle, so a colour that changed past its ends would be left
    behind.
    """

    resting, centre, groove = _handle_drawn(QStyle.StateFlag.State_None, QStyle.SubControl.SC_None)
    hovered, _, _ = _handle_drawn(
        QStyle.StateFlag.State_MouseOver, QStyle.SubControl.SC_ScrollBarSlider
    )
    bar = _bar(Qt.Orientation.Vertical)
    bar.setStyle(InterfaceStyle())
    option = QStyleOptionSlider()
    bar.initStyleOption(option)
    handle = bar.style().subControlRect(
        QStyle.ComplexControl.CC_ScrollBar, option, QStyle.SubControl.SC_ScrollBarSlider, bar
    )
    for past in (QPoint(centre.x(), handle.top() - 1), QPoint(centre.x(), handle.bottom() + 1)):
        assert resting.pixelColor(past) == resting.pixelColor(centre), (
            "the style draws nothing past the handle's end, so this measures the groove"
        )
        assert resting.pixelColor(past) != resting.pixelColor(groove)
        assert hovered.pixelColor(past) == resting.pixelColor(past)


def _scroll_box(style: QStyle) -> FittedScroll:
    """Return a box of 30 rows, too short to show them all, so its vertical scroll bar shows.

    `QWidget.setStyle` reaches no child widget, so the style is set on the
    scroll bar too, which then fills its handle in `MUTED`.
    """

    box = FittedScroll([QLabel(f"Row {number}") for number in range(30)], 60, "Rows")
    box.setFixedSize(160, 120)
    box.verticalScrollBar().setStyle(style)

    return box


def _ring_band(box: QWidget) -> list[QPoint]:
    """Return every pixel of the page that a ring `FOCUS_RING_WIDTH` px wide inside `box` covers."""

    edge = box.geometry()
    inner = edge.adjusted(FOCUS_RING_WIDTH, FOCUS_RING_WIDTH, -FOCUS_RING_WIDTH, -FOCUS_RING_WIDTH)

    return [
        QPoint(x, y)
        for x in range(edge.left(), edge.right() + 1)
        for y in range(edge.top(), edge.bottom() + 1)
        if not inner.contains(x, y)
    ]


def _least_change_under_the_ring(application: QApplication, *, bar_at_edge: bool) -> float:
    """Return the least change of any pixel under a scroll box's ring as the focus arrives.

    `bar_at_edge` puts the scroll bar back against the box's edge, where Qt
    places it and where it stood before `PL-W5J2`.
    """

    images = []
    boxes = []

    for focused in (False, True):
        style = InterfaceStyle()
        box = _scroll_box(style)

        if bar_at_edge:
            holder = box.verticalScrollBar().parentWidget()
            assert holder is not None and holder.layout() is not None
            holder.layout().setContentsMargins(0, 0, 0, 0)

        images.append(_drawn(box, style, application, focused=focused, by_keyboard=focused))
        boxes.append(box)

    unfocused, focused_image = images
    assert boxes[0].geometry() == boxes[1].geometry(), "the two pages differ, so no pixel compares"
    assert boxes[1].verticalScrollBar().isVisible(), "the bar is hidden, so the ring crosses none"

    return min(_change(unfocused, point, focused_image, point) for point in _ring_band(boxes[1]))


def test_a_scroll_box_s_ring_changes_every_pixel_it_covers_by_3_to_1(
    application: QApplication,
) -> None:
    """Each pixel under a scroll box's focus ring changes by 3:1, so the ring crosses no handle.

    The ring runs along the box's outer edge. Where it crossed the scroll
    bar's handle, which the style fills in `MUTED`, the focus changed those
    pixels by only 2.3:1, and the handle turns `INK` under the pointer, so
    that stretch of the ring vanished (`PL-W5J2`). WCAG 2.2 SC 2.4.13 asks
    3:1 of the change. The guard puts the bar back at the box's edge and
    finds a pixel that changes by less.
    """

    assert _least_change_under_the_ring(application, bar_at_edge=True) < NON_TEXT_MINIMUM, (
        "the ring changes every pixel by 3:1 even over a bar at the edge, so it crosses no handle"
    )
    assert _least_change_under_the_ring(application, bar_at_edge=False) >= NON_TEXT_MINIMUM


def _disabled_check_box() -> QWidget:
    return _check_box(Qt.CheckState.Checked)()


def _vertical_bar() -> QWidget:
    return _bar(Qt.Orientation.Vertical)


_DISABLED = {
    "entry": _entry,
    "spin box": _spin_box,
    "double spin box": _double_spin_box,
    "date field": _date_field,
    "check box": _disabled_check_box,
    "scroll bar": _vertical_bar,
}


@pytest.mark.parametrize("build", _DISABLED.values(), ids=_DISABLED.keys())
def test_a_disabled_control_is_drawn_as_fusion_draws_it(
    build: Callable[[], QWidget], application: QApplication
) -> None:
    """A disabled control keeps Fusion's own drawing, because SC 1.4.11 exempts it.

    It is compared, pixel by pixel, with the same control drawn by plain
    Fusion.
    """

    ours, plain = build(), build()

    for control in (ours, plain):
        control.setEnabled(False)

    image = _drawn(ours, InterfaceStyle(), application)
    plain_image = _drawn(plain, _fusion(), application)

    assert image.copy(ours.geometry()) == plain_image.copy(plain.geometry())


@pytest.fixture
def restored_style(application: QApplication) -> Iterator[QApplication]:
    """Yield the application, then give it back the style and the palette it had.

    Every test module in this tree shares one `QApplication`, so a style left
    behind would draw every test that runs after this one. A platform style
    is restored by its name, because the application deletes a style it
    replaces.
    """

    style = application.style()
    # `InterfaceStyle` has no name, so it is put back as a new one.
    interface = isinstance(style, InterfaceStyle)
    style_name = style.name()
    palette = QPalette(application.palette())

    yield application

    application.setStyle(InterfaceStyle() if interface else style_name)
    application.setPalette(palette)


@pytest.mark.parametrize(
    ("platform_style", "replaced"),
    [("Fusion", True), ("Windows", False)],
    ids=["fusion", "windows"],
)
def test_the_style_is_installed_only_over_fusion(
    platform_style: str, replaced: bool, restored_style: QApplication
) -> None:
    """Only Fusion is replaced, because any other platform style draws these edges itself."""

    restored_style.setStyle(platform_style)
    install_interface_style(restored_style)

    assert isinstance(restored_style.style(), InterfaceStyle) is replaced

    if not replaced:
        assert restored_style.style().name().casefold() == platform_style.casefold()
