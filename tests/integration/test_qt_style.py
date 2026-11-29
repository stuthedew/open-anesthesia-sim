"""Four control edges that Qt's Fusion style draws below 3:1, and how `InterfaceStyle` fixes them.

WCAG 2.2 SC 1.4.11 asks 3:1 of the visual information that identifies a
control, against the colours beside it. Fusion, the platform style on Linux and
in CI, derives four such edges from the declared palette at 1.1 to 2.0:1: a
scroll bar's handle against its groove, and the edge of a check box, an entry
and a spin box against the panel. `InterfaceStyle` draws over each one.

Each test measures the pixels as drawn, with `contrast_check.contrast_ratio`,
which computes WCAG 2.2's contrast ratio. The expected 3:1 is the criterion's
own figure, so no expected value is read from the code under test.

**Every measurement carries a guard.** The same control, drawn by plain Fusion,
measures below 3:1 at the same pixels. Without the guard, a measurement taken
at the wrong pixel, such as two pixels of the panel, could pass while
measuring nothing.
"""

from collections.abc import Callable, Iterator

import contrast_check
import pytest
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPalette
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDoubleSpinBox,
    QLineEdit,
    QPushButton,
    QScrollBar,
    QSpinBox,
    QStyle,
    QStyleFactory,
    QStyleOptionButton,
    QStyleOptionSlider,
    QVBoxLayout,
    QWidget,
)

from anesthesia_sim.app.qt_style import FUSION_STYLE_NAME, InterfaceStyle, install_interface_style
from anesthesia_sim.app.qt_widgets import declare_interface_colours
from anesthesia_sim.app.theme import INK, PANEL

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
    control: QWidget, style: QStyle, application: QApplication, *, focused: bool = False
) -> QImage:
    """Draw `control` in `style` on a panel, and return the panel's pixels.

    The control is laid out on a page whose colours are the interface's, as
    every panel's are. A button beside it holds the focus, unless `focused`
    asks for the control to hold it.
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
    (control if focused else sink).setFocus(Qt.FocusReason.MouseFocusReason)
    application.processEvents()
    _PAGES.append(page)
    image = page.grab().toImage()
    assert image.devicePixelRatio() == 1, "the pixel arithmetic below assumes one pixel a point"

    return image


def _ratio(image: QImage, first: QPoint, second: QPoint) -> float:
    return contrast_check.contrast_ratio(
        image.pixelColor(first).name().upper(), image.pixelColor(second).name().upper()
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


def test_a_check_box_clicked_into_focus_keeps_an_edge_at_3_to_1(application: QApplication) -> None:
    """A check box given the focus by the pointer keeps the edge at 3:1.

    Fusion shows the focus on a check box only when it arrived from the
    keyboard. A box that a click focused would otherwise fall back to
    Fusion's faint edge.
    """

    box = QCheckBox("Fat")
    image = _drawn(box, InterfaceStyle(), application, focused=True)

    assert box.hasFocus(), "the box never took the focus, so this measures the resting state"
    assert _ratio(image, *_box_edge(box)) >= NON_TEXT_MINIMUM


def test_a_focused_or_disabled_field_is_drawn_as_fusion_draws_it(application: QApplication) -> None:
    """A field with the focus, and a disabled field, keep Fusion's own drawing.

    Fusion marks a focused entry in the highlight colour, and SC 1.4.11
    exempts a disabled one. In both, the style must change nothing, so each is
    compared with the same entry drawn by plain Fusion.
    """

    for focused, enabled in ((True, True), (False, False)):
        ours, plain = QLineEdit("1.8"), QLineEdit("1.8")

        for entry in (ours, plain):
            entry.setEnabled(enabled)

        image = _drawn(ours, InterfaceStyle(), application, focused=focused)
        plain_image = _drawn(plain, _fusion(), application, focused=focused)

        assert image.copy(ours.geometry()) == plain_image.copy(plain.geometry()), (
            f"focused={focused}, enabled={enabled}: the style changed a state it leaves to Fusion"
        )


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


@pytest.mark.parametrize(
    "state",
    [QStyle.StateFlag.State_MouseOver, QStyle.StateFlag.State_Sunken],
    ids=["hovered", "dragged"],
)
def test_a_handle_under_the_pointer_or_dragged_turns_ink(
    state: QStyle.StateFlag, application: QApplication
) -> None:
    """The handle turns INK under the pointer and while dragged, and stays above 3:1."""

    bar = _bar(Qt.Orientation.Vertical)
    style = InterfaceStyle()
    bar.setStyle(style)
    option = QStyleOptionSlider()
    bar.initStyleOption(option)
    # `QScrollBar` asks for every part when it paints itself, as here.
    option.subControls = QStyle.SubControl.SC_All
    option.state |= state
    option.activeSubControls = QStyle.SubControl.SC_ScrollBarSlider
    image = QImage(bar.size(), QImage.Format.Format_RGB32)
    image.fill(QColor(PANEL))
    painter = QPainter(image)
    style.drawComplexControl(QStyle.ComplexControl.CC_ScrollBar, option, painter, bar)
    painter.end()
    handle, groove = _handle_and_groove(bar)

    assert image.pixelColor(handle).name().upper() == INK.upper()
    assert _ratio(image, handle, groove) >= NON_TEXT_MINIMUM


@pytest.fixture
def restored_style(application: QApplication) -> Iterator[QApplication]:
    """Yield the application, then give it back Fusion and the palette it had.

    Every test module in this tree shares one `QApplication`, so a style left
    behind would draw every test that runs after this one.
    """

    palette = QPalette(application.palette())

    yield application

    application.setStyle(_fusion())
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
