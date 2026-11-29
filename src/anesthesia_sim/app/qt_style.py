"""The application's Qt style: Fusion, with four control edges drawn at 3:1.

Under Qt's Fusion style, which is the platform style on Linux, four edges are
derived from the declared palette by Fusion's own formulas. Each one measured
1.1 to 2.0:1 against what is beside it, below the 3:1 that WCAG 2.2 SC 1.4.11
asks of a control's edge (`PL-NVT4`, which holds the measurements).

1. A scroll bar's handle against its groove.
2. A check box's box against the panel.
3. An entry's border against the panel.
4. A spin box's border against the panel.

`InterfaceStyle` lets Fusion draw each control in full and then draws over
that one edge, with the same geometry Fusion used. So every state Fusion draws
is kept, such as a check box's tick or a partly checked box. The edge takes
`MUTED`, the edge colour of the interface's own selectors
(`selector_stylesheet`). The handle takes `INK` under the pointer and while it
is dragged, as an outlined button does when pressed.

Two states keep Fusion's own edge. A disabled control is one, because SC
1.4.11 exempts an inactive component and the disabled group of the palette
stays the host's (`PL-05M4`). The focus is the other: an entry or a spin box
with the focus, and a check box given the focus from the keyboard, keep the
edge Fusion draws in the highlight colour.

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
    QProxyStyle,
    QStyle,
    QStyleFactory,
    QStyleOption,
    QStyleOptionComplex,
    QWidget,
)

from anesthesia_sim.app.theme import CONTROL_BORDER_WIDTH, INK, MUTED

#: The name Qt gives its Fusion style, compared without regard to case.
FUSION_STYLE_NAME: Final = "fusion"

#: The corner radius Fusion gives an entry's and a spin box's border, in px.
#: It is Fusion's own (`qfusionstyle.cpp`, `PE_FrameLineEdit` and
#: `CC_SpinBox`, Qt 6.12), repeated so the edge drawn over it lands on the
#: same pixels.
_FUSION_FIELD_RADIUS: Final = 2.0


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
        """Draw one primitive as Fusion does, then redraw an entry's or a check box's edge."""

        super().drawPrimitive(element, option, painter, widget)

        if element == QStyle.PrimitiveElement.PE_FrameLineEdit and _edge_is_ours(option):
            _draw_field_edge(painter, option.rect)

        elif element == QStyle.PrimitiveElement.PE_IndicatorCheckBox and _edge_is_ours(
            option, focus_shown_from_keyboard_only=True
        ):
            _draw_box_edge(painter, QRectF(option.rect.adjusted(0, 0, -1, -1)))

    def drawComplexControl(
        self,
        control: QStyle.ComplexControl,
        option: QStyleOptionComplex,
        painter: QPainter,
        widget: QWidget | None = None,
    ) -> None:
        """Draw one complex control as Fusion does, then redraw a spin box's or a handle's edge."""

        super().drawComplexControl(control, option, painter, widget)

        if control == QStyle.ComplexControl.CC_SpinBox:
            framed = isinstance(widget, QAbstractSpinBox) and widget.hasFrame()

            if framed and _edge_is_ours(option):
                # Fusion leaves a pixel above and below a spin box's frame.
                _draw_field_edge(painter, option.rect.adjusted(0, 1, 0, -1))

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
        # Fusion's handle reaches one pixel back along the bar, over the groove.
        drawn = handle.adjusted(
            -1 if horizontal else 0,
            0 if horizontal else -1,
            0 if horizontal else -1,
            -1 if horizontal else 0,
        )
        colour = QColor(INK if on_handle and pointed else MUTED)

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.translate(0.5, 0.5)
        painter.setPen(QPen(colour, CONTROL_BORDER_WIDTH))
        painter.setBrush(colour)
        painter.drawRect(drawn)
        painter.restore()


def install_interface_style(application: QApplication) -> None:
    """Install `InterfaceStyle` on `application` when its style is Fusion.

    Any other style is left in place, because the platform then draws these
    controls itself (the module docstring). Call it before the first widget
    is built, so that every widget is drawn in this style from the start.
    """

    if application.style().name().casefold() == FUSION_STYLE_NAME:
        application.setStyle(InterfaceStyle())


def _edge_is_ours(option: QStyleOption, *, focus_shown_from_keyboard_only: bool = False) -> bool:
    """Return whether this module draws the control's edge, rather than Fusion.

    Fusion marks an entry or a spin box with the focus in its highlight colour
    whichever way the focus arrived. It marks a check box only when the focus
    arrived from the keyboard, so a check box clicked into focus keeps a faint
    edge unless this module draws it. `focus_shown_from_keyboard_only` selects
    the second rule.
    """

    enabled = bool(option.state & QStyle.StateFlag.State_Enabled)
    focus_shown = bool(option.state & QStyle.StateFlag.State_HasFocus)

    if focus_shown_from_keyboard_only:
        focus_shown = focus_shown and bool(
            option.state & QStyle.StateFlag.State_KeyboardFocusChange
        )

    return enabled and not focus_shown


def _draw_field_edge(painter: QPainter, rect: QRect) -> None:
    """Draw an entry's or a spin box's border over Fusion's, in `MUTED`."""

    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.translate(0.5, 0.5)
    painter.setPen(QPen(QColor(MUTED), CONTROL_BORDER_WIDTH))
    painter.setBrush(QColor(0, 0, 0, 0))
    painter.drawRoundedRect(
        QRectF(rect.adjusted(0, 0, -1, -1)), _FUSION_FIELD_RADIUS, _FUSION_FIELD_RADIUS
    )
    painter.restore()


def _draw_box_edge(painter: QPainter, rect: QRectF) -> None:
    """Draw a check box's edge over Fusion's, in `MUTED`, on the half-pixel grid Fusion draws on."""

    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.translate(0.5, 0.5)
    painter.setPen(QPen(QColor(MUTED), CONTROL_BORDER_WIDTH))
    painter.setBrush(QColor(0, 0, 0, 0))
    painter.drawRect(rect)
    painter.restore()
