"""The application's Qt style: Fusion, with four control edges drawn at 3:1.

Under Qt's Fusion style, which is the platform style on Linux, four edges are
derived from the declared palette by Fusion's own formulas. Each one measured
1.1 to 2.0:1 against what is beside it, below the 3:1 that WCAG 2.2 SC 1.4.11
asks of a control's edge (`PL-NVT4`, which holds the measurements).

1. A scroll bar's handle against its groove.
2. A check box's box against the panel.
3. An entry's border against the panel. A date field with a calendar is
   drawn as an entry with an arrow, and its border is an entry's.
4. A spin box's border against the panel.

`InterfaceStyle` lets Fusion draw each control in full and then draws over
that one edge, with the same geometry Fusion used. So every state Fusion draws
is kept, such as a check box's tick or a partly checked box. The edge takes
`MUTED`, the edge colour of the interface's own selectors
(`selector_stylesheet`). The handle takes `INK` under the pointer and while it
is dragged, as Start, Pause and Reset do when pressed
(`transport_button_stylesheet`).

**The focus is drawn as the interface's focus ring.** Fusion marks the focus
by drawing the edge in a dark shade of the highlight colour. Against a `MUTED`
edge that shade measures only 1.6:1, so the mark would barely change. So a
control that Fusion marks gets the ring that every other control in the
interface shows, from `paint_focus_ring`: `theme.FOCUS_RING_WIDTH` px wide,
in `INK`. An entry, a spin box and a date field show it whenever they have
the focus, as Fusion marks them. Their ring covers the edge and the pixel
inside it, because a spin box's text box covers everything further in. A
check box shows the ring round its label when the focus came from the
keyboard, as Fusion marks it, because a ring inside the box would cross the
tick. A check box with no label keeps Fusion's frame, which Fusion draws
inside the box.

A disabled control keeps Fusion's own drawing, because SC 1.4.11 exempts an
inactive component and the disabled group of the palette stays the host's
(`PL-05M4`).

**Installed only over Fusion.** On macOS and Windows the platform style draws
these controls itself, and SC 1.4.11 does not bind a component whose look the
platform decides. `install_interface_style` therefore leaves any other style
in place. `PL-8G4V` will extend this style when the interface's own controls
move into it.
"""

from typing import Final

from PySide6.QtCore import QRect, QRectF
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QApplication,
    QCheckBox,
    QProxyStyle,
    QStyle,
    QStyleFactory,
    QStyleOption,
    QStyleOptionComboBox,
    QStyleOptionComplex,
    QWidget,
)

from anesthesia_sim.app.qt_widgets import paint_focus_ring
from anesthesia_sim.app.theme import CONTROL_BORDER_WIDTH, INK, MUTED

#: The name Qt gives its Fusion style, compared without regard to case.
FUSION_STYLE_NAME: Final = "fusion"

#: The corner radius Fusion gives an entry's and a spin box's border, in px.
#: It is Fusion's own (`qfusionstyle.cpp`, `PE_FrameLineEdit` and
#: `CC_SpinBox`, Qt 6.12), repeated so the edge drawn over it lands on the
#: same pixels.
_FUSION_FIELD_RADIUS: Final = 2.0

#: How far Fusion moves its painter before it draws a one-pixel edge, in px,
#: so that the line falls on whole pixels rather than across two. It is
#: Fusion's own `translate(0.5, 0.5)` (`qfusionstyle.cpp`, Qt 6.12), repeated
#: for the same reason as the radius.
_FUSION_EDGE_OFFSET: Final = 0.5


class InterfaceStyle(QProxyStyle):
    """Fusion, with the four control edges drawn in the interface's edge colour.

    The module docstring lists the four edges and the states left to Fusion.
    """

    def __init__(self) -> None:
        super().__init__(QStyleFactory.create(FUSION_STYLE_NAME))

    def drawPrimitive(
        self,
        element: QStyle.PrimitiveElement,
        option: QStyleOption,
        painter: QPainter,
        widget: QWidget | None = None,
    ) -> None:
        """Draw one primitive as Fusion does, then redraw an entry's or a check box's edge.

        A check box's focus frame, which Fusion draws round its label, is
        drawn as the interface's focus ring instead.
        """

        if element == QStyle.PrimitiveElement.PE_FrameFocusRect and _is_labelled_box(widget):
            # Fusion draws this frame only while the focus shows, which for a
            # check box is when the keyboard gave it.
            if _is_enabled(option) and _keyboard_gave_focus(option):
                paint_focus_ring(painter, QRectF(option.rect), QColor(INK), 0, 0)
                return

        super().drawPrimitive(element, option, painter, widget)

        if element == QStyle.PrimitiveElement.PE_FrameLineEdit and _is_enabled(option):
            _draw_field_edge(painter, option.rect, focused=_has_focus(option))

        elif element == QStyle.PrimitiveElement.PE_IndicatorCheckBox and _is_enabled(option):
            _draw_box_edge(painter, QRectF(option.rect.adjusted(0, 0, -1, -1)))

    def drawComplexControl(
        self,
        control: QStyle.ComplexControl,
        option: QStyleOptionComplex,
        painter: QPainter,
        widget: QWidget | None = None,
    ) -> None:
        """Draw one complex control as Fusion does, then redraw its edge.

        A spin box's border, a date field's border and a scroll bar's handle
        are redrawn. A focused date field is drawn by Fusion as at rest, and
        then gets the focus ring.
        """

        if control == QStyle.ComplexControl.CC_ComboBox and _is_date_field(option):
            assert isinstance(option, QStyleOptionComboBox)
            # Fusion marks a date field that the keyboard focused with a line
            # in the highlight colour beside its arrow, as well as at its
            # edge. The ring drawn below replaces both, so Fusion draws the
            # field without the focus.
            at_rest = QStyleOptionComboBox(option)
            at_rest.state &= ~QStyle.StateFlag.State_HasFocus
            super().drawComplexControl(control, at_rest, painter, widget)
        else:
            super().drawComplexControl(control, option, painter, widget)

        if control == QStyle.ComplexControl.CC_SpinBox:
            framed = isinstance(widget, QAbstractSpinBox) and widget.hasFrame()

            if framed and _is_enabled(option):
                # Fusion leaves a pixel above and below a spin box's frame.
                _draw_field_edge(
                    painter, option.rect.adjusted(0, 1, 0, -1), focused=_has_focus(option)
                )

        elif control == QStyle.ComplexControl.CC_ComboBox:
            # Fusion draws a date field's arrow as a button over the right of
            # the border, in its own faint edge, so the whole border is drawn
            # again.
            if _is_date_field(option) and _is_enabled(option):
                _draw_field_edge(painter, option.rect, focused=_has_focus(option))

        elif control == QStyle.ComplexControl.CC_ScrollBar:
            self._draw_handle(option, painter, widget)

    def _draw_handle(
        self, option: QStyleOptionComplex, painter: QPainter, widget: QWidget | None
    ) -> None:
        """Fill a scroll bar's handle over Fusion's, on the rectangle Fusion drew it on.

        A scroll bar drawn for no widget keeps Fusion's handle. Every scroll
        bar this interface shows is a `QScrollBar` widget, which passes itself.
        """

        enabled = bool(option.state & QStyle.StateFlag.State_Enabled)
        shown = bool(option.subControls & QStyle.SubControl.SC_ScrollBarSlider)

        if widget is None or not (enabled and shown):
            return

        handle = self.subControlRect(
            QStyle.ComplexControl.CC_ScrollBar, option, QStyle.SubControl.SC_ScrollBarSlider, widget
        )

        if handle.isEmpty():
            return

        on_handle = bool(option.activeSubControls & QStyle.SubControl.SC_ScrollBarSlider)
        pointed = bool(
            option.state & (QStyle.StateFlag.State_MouseOver | QStyle.StateFlag.State_Sunken)
        )
        horizontal = bool(option.state & QStyle.StateFlag.State_Horizontal)
        # A rectangle drawn with a one-pixel pen covers one more pixel each
        # way than its width and height. Fusion's handle reaches one pixel
        # past each end of the handle's own rectangle, along the bar, and
        # `drawn` covers those pixels too. `own` covers the handle's own
        # rectangle and no more.
        drawn = handle.adjusted(
            -1 if horizontal else 0,
            0 if horizontal else -1,
            0 if horizontal else -1,
            -1 if horizontal else 0,
        )
        own = handle.adjusted(0, 0, -1, -1)

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.translate(_FUSION_EDGE_OFFSET, _FUSION_EDGE_OFFSET)
        _fill(painter, drawn, QColor(MUTED))

        # The bar repaints only the handle's own rectangle when the pointer
        # moves on or off the handle, so the pixels past its ends keep
        # `MUTED` in every state. In `INK` they would be left behind as a
        # stale line.
        if on_handle and pointed:
            _fill(painter, own, QColor(INK))

        painter.restore()


def install_interface_style(application: QApplication) -> None:
    """Install `InterfaceStyle` on `application` when its style is Fusion.

    Any other style is left in place, because the platform then draws these
    controls itself (the module docstring). Call it before the first widget
    is built, so that every widget is drawn in this style from the start.
    """

    if application.style().name().casefold() == FUSION_STYLE_NAME:
        application.setStyle(InterfaceStyle())


def _is_enabled(option: QStyleOption) -> bool:
    return bool(option.state & QStyle.StateFlag.State_Enabled)


def _is_labelled_box(widget: QWidget | None) -> bool:
    """Return whether `widget` is a check box with a label, round which Fusion frames the focus.

    For a check box with no text and no icon, Fusion frames the focus inside
    the box, where a ring would cross the tick, so Fusion's own frame stays.
    The interface builds no such check box.
    """

    return isinstance(widget, QCheckBox) and bool(widget.text() or not widget.icon().isNull())


def _fill(painter: QPainter, rect: QRect, colour: QColor) -> None:
    painter.setPen(QPen(colour, CONTROL_BORDER_WIDTH))
    painter.setBrush(colour)
    painter.drawRect(rect)


def _is_date_field(option: QStyleOptionComplex) -> bool:
    """Return whether a combo box's option is a date field with a calendar.

    Qt draws such a field as an editable combo box with a frame. The
    interface builds no other editable combo box.
    """

    return isinstance(option, QStyleOptionComboBox) and option.editable and option.frame


def _has_focus(option: QStyleOption) -> bool:
    """Return whether the control has the focus, which Fusion marks on an entry however it came."""

    return bool(option.state & QStyle.StateFlag.State_HasFocus)


def _keyboard_gave_focus(option: QStyleOption) -> bool:
    """Return whether the keyboard gave the control the focus, which Fusion marks on a check box."""

    return _has_focus(option) and bool(option.state & QStyle.StateFlag.State_KeyboardFocusChange)


def _draw_field_edge(painter: QPainter, rect: QRect, *, focused: bool) -> None:
    """Draw an entry's or a spin box's border over Fusion's, in `MUTED`.

    With `focused`, the focus ring is drawn over the border and the pixel
    inside it, where Fusion drew its own mark.
    """

    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.translate(_FUSION_EDGE_OFFSET, _FUSION_EDGE_OFFSET)
    painter.setPen(QPen(QColor(MUTED), CONTROL_BORDER_WIDTH))
    painter.setBrush(QColor(0, 0, 0, 0))
    painter.drawRoundedRect(
        QRectF(rect.adjusted(0, 0, -1, -1)), _FUSION_FIELD_RADIUS, _FUSION_FIELD_RADIUS
    )
    painter.restore()

    if focused:
        paint_focus_ring(painter, QRectF(rect), QColor(INK), _FUSION_FIELD_RADIUS, 0)


def _draw_box_edge(painter: QPainter, rect: QRectF) -> None:
    """Draw a check box's edge over Fusion's, in `MUTED`, on the half-pixel grid Fusion draws on."""

    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.translate(_FUSION_EDGE_OFFSET, _FUSION_EDGE_OFFSET)
    painter.setPen(QPen(QColor(MUTED), CONTROL_BORDER_WIDTH))
    painter.setBrush(QColor(0, 0, 0, 0))
    painter.drawRect(rect)
    painter.restore()
