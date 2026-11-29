"""A heading that stays in view while any part of its section is, as a View scrolls in its Area.

An Area scrolls a View that is taller than it (`ViewScroll` in
`app/area_layout.py`). A heading that says whose values the rows under it
show, such as the run that a schematic's tensions belong to, could then scroll
out of view while those rows stay in view. A reader would see values with
nothing to say whose they are (`PL-3NGZ`). A `PinnedHeadingSection` keeps its
heading at the top of the part of the section that is in view. This is how a
list's section headers stay pinned while the list scrolls (Apple, SwiftUI
documentation, "Grouping data with lazy stack views", section "Keep important
information visible", read 2026-11-27).

The heading is drawn over the section's rows, on the panel's colour, so the
part of a row under it is hidden. No row can be seen without the heading,
though a row that stands across the heading's lower edge shows in part. A row
whose cut part could be misread, such as a filled container or a line of
digits, reads `clear_of_heading` and draws only what that part holds whole
(`PL-GWTR`).

Every box that scrolls a section moves the heading again after each scroll,
and after each change of what it can scroll (`pin_on_scroll`). That includes
the dashboard's page, which scrolls every Area in a window too small for
them.

Sections nest. Each Area's header and the row its View keeps above its scroll
box are the heading of a section that holds the View (`AreaFrame` in
`app/area_layout.py`). So while the page carries an Area's top above the
window's edge, the header and the row stand at the top of the Area's part in
view, over the View's top (`PL-DKQ5`). A heading inside the View then stands
under them, because the part of a widget in view leaves out what any heading
around it covers (`in_view`). NUREG-0700 Rev. 3 (U.S. Nuclear Regulatory
Commission, 2020), guideline 1.5-15, p. 1-59, asks for this: "General labels
and row and column labels should remain along the top (or bottom) and left (or
right) edges of the display." So a heading's general label, such as a run's
name, also spans only the part in view while the page is scrolled sideways
(`follows_part_in_view`, `slides_left`). It starts at the left edge of the
part in view, and its words wrap at the right edge of that part, rather than
running on past an edge where they would be cut (`PL-BQB6`). Its column
labels stay over their columns.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QPoint, QRect, Qt, Signal
from PySide6.QtGui import QMoveEvent, QResizeEvent, QShowEvent
from PySide6.QtWidgets import QAbstractScrollArea, QScrollArea, QSizePolicy, QVBoxLayout, QWidget

from anesthesia_sim.app.stylesheets import heading_surface_stylesheet

__all__ = [
    "HeadingScroll",
    "PinnedHeadingSection",
    "in_view",
    "measured_at_drawn_width",
    "pin_headings",
    "pin_on_scroll",
    "scroll_clear_into_view",
]

# How far inside a box's edge, below any heading, a widget that takes the
# keyboard focus is scrolled to. It is the margin Qt's own scroll box keeps
# (`QScrollArea.ensureWidgetVisible`, whose margins default to 50 px).
_FOCUS_MARGIN_PX = 50


def in_view(widget: QWidget) -> QRect:
    """Return the part of `widget` that its ancestors leave in view, in the widget's own pixels.

    Each ancestor clips what it holds to its own rectangle, so a widget inside
    a box that scrolls is in view only where it lies within the box's
    viewport. A `PinnedHeadingSection` around the widget also covers the
    widget's part above its heading's lower edge, unless the widget is in
    that heading. The result leaves that part out, so it is the part a reader
    can see. The result is empty for a widget that is not visible. Only the
    ancestors' geometry is read, which is what Qt reads to clip a widget's
    painting. Each heading's place is worked out from that geometry too, so
    the result does not depend on which heading was moved last.
    """

    if not widget.isVisible():
        return QRect()

    shown = widget.rect()
    ancestor = widget.parentWidget()

    while ancestor is not None and not shown.isEmpty():
        shown = shown.intersected(QRect(widget.mapFrom(ancestor, QPoint(0, 0)), ancestor.size()))

        if isinstance(ancestor, PinnedHeadingSection) and not ancestor.heading.isAncestorOf(widget):
            covered_bottom = ancestor.heading_place().bottom() + 1
            shown.setTop(max(shown.top(), widget.mapFrom(ancestor, QPoint(0, covered_bottom)).y()))

        ancestor = ancestor.parentWidget()

    return shown if shown.height() > 0 and shown.width() > 0 else QRect()


def _columns_in_view(widget: QWidget) -> tuple[int, int] | None:
    """Return the first and last of `widget`'s columns that its ancestors leave in view, or None.

    The columns are in the widget's own pixels. Each ancestor clips what it
    holds to its own width, as `in_view` works out for the rows too. Neither
    the rows nor whether the widget is shown are read, so the result is the
    same for a widget carried out of view above or below, and for one that
    is hidden. It is None where no column is in view.
    """

    first, last = 0, widget.width() - 1
    ancestor = widget.parentWidget()

    while ancestor is not None and first <= last:
        left = widget.mapFrom(ancestor, QPoint(0, 0)).x()
        first = max(first, left)
        last = min(last, left + ancestor.width() - 1)
        ancestor = ancestor.parentWidget()

    return (first, last) if first <= last else None


def measured_at_drawn_width(widget: QWidget) -> None:
    """Let a column measure `widget`'s height at the width it draws it, even below its least width.

    A heading drawn only as wide as the part of its section in view can be
    narrower than the least width of a line in it (`PL-BQB6`). Qt's box
    layout measures an item's height for its width at no less than the
    item's least width (qtbase 6.12, `src/widgets/kernel/qboxlayout.cpp`,
    `QBoxLayout::setGeometry`, read 2026-11-28). So a line drawn narrower
    would be given the height of fewer lines than its words wrap onto, and
    its last lines would be cut off. A widget whose size policy ignores its
    width has no least width in a layout (`qSmartMinSize` in
    `src/widgets/kernel/qlayoutengine.cpp`), so the column measures it at the
    width it gives it. The widget then adds nothing to the least width of the
    widget that holds it.
    """

    widget.setSizePolicy(QSizePolicy.Policy.Ignored, widget.sizePolicy().verticalPolicy())


def pin_headings(root: QWidget) -> None:
    """Move the heading of every `PinnedHeadingSection` under `root` to the top of its part in view.

    A box that scrolls its widget calls this after each scroll and each
    resize, because a scroll moves the widget it holds and leaves each section
    where it is inside that widget. So no section learns of a scroll by
    itself. `ViewScroll` calls it on a resize, and `pin_on_scroll` on a
    scroll or a change of what a box can scroll.
    """

    for section in root.findChildren(PinnedHeadingSection):
        section.pin_heading()


class _PinAfterResize(QObject):
    """Move the headings in the widget a box scrolls after each resize of the box's viewport."""

    def __init__(self, box: QScrollArea) -> None:
        super().__init__(box)
        self._box = box

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # Qt spells this in camelCase.
        if event.type() == QEvent.Type.Resize:
            held = self._box.widget()

            if held is not None:
                pin_headings(held)

        return False


def pin_on_scroll(box: QScrollArea) -> None:
    """Move the headings in the widget `box` scrolls after each scroll, change of range and resize.

    A box moves the widget it holds when its scroll bar moves. Qt connects
    the bar to that move when the box is built, so the move has happened by
    the time this connection runs. A box's range changes when its viewport
    grows or shrinks, which brings part of the widget into view, or takes it
    out, with no scroll at all. A taller window does this to the dashboard's
    page, so a section out of view can come back into view with its heading
    still where it was put while the section was out of view. `ViewScroll`
    and the dashboard's page call this, so a heading follows its Area and the
    page alike.

    The box resizes the widget it holds and sets its bars' ranges first. It
    shows or hides a bar and gives its viewport the new size only later, once
    the event loop runs (qtbase 6.12: `QScrollAreaPrivate::updateScrollBars`
    in `src/widgets/widgets/qscrollarea.cpp`, and in
    `src/widgets/widgets/qabstractscrollarea.cpp` the queued `rangeChanged`
    connections and `layoutChildren`, which resizes the viewport last, read
    2026-11-28). So the headings are moved again after each resize of the
    viewport. Where a scroll bar goes because the page fits, the viewport
    grows by the bar's width, and no section moves or changes size. A heading
    placed for the narrower viewport would otherwise end the bar's width
    short of its section's right edge (`PL-BQB6`).
    """

    def pin() -> None:
        held = box.widget()

        if held is not None:
            pin_headings(held)

    def after_scroll(_: int) -> None:
        pin()

    def after_range(_minimum: int, _maximum: int) -> None:
        pin()

    for bar in (box.verticalScrollBar(), box.horizontalScrollBar()):
        bar.valueChanged.connect(after_scroll)
        bar.rangeChanged.connect(after_range)

    box.viewport().installEventFilter(_PinAfterResize(box))


def scroll_clear_into_view(box: QScrollArea, widget: QWidget, margin: int = 0) -> None:
    """Scroll `box` as little as it takes to show `widget` whole and clear of every heading.

    `widget` is in the widget that `box` scrolls. A heading around `widget`
    stands over the top of the part in view once its section's top has
    scrolled out of view (`PinnedHeadingSection`). So `widget` is scrolled to
    stand at least that heading's height below the box's top, where no
    heading covers it. Qt's `ensureWidgetVisible` would put `widget` at the
    box's top edge, under the headings. Up to `margin` pixels more are kept
    clear on each side, as Qt keeps 50 for a widget that takes the keyboard
    focus, where the box has room for them.
    Where `widget` is already in view and clear, nothing moves. Where it is
    taller than the box can show, its top is shown.
    """

    held = box.widget()

    if held is None or not held.isAncestorOf(widget):
        return

    corner = widget.mapTo(held, QPoint(0, 0))
    covered = 0
    ancestor = widget.parentWidget()

    while ancestor is not None and ancestor is not held:
        if isinstance(ancestor, PinnedHeadingSection) and not ancestor.heading.isAncestorOf(widget):
            covered += ancestor.heading_height()

        ancestor = ancestor.parentWidget()

    viewport = box.viewport().size()

    for bar, start, length, room, lead in (
        (box.horizontalScrollBar(), corner.x(), widget.width(), viewport.width(), 0),
        (box.verticalScrollBar(), corner.y(), widget.height(), viewport.height(), covered),
    ):
        position = bar.value()
        # A box too short for the margins keeps only what room it has left
        # on each side, so the widget is never scrolled out of view for them.
        kept = min(margin, max((room - lead - length) // 2, 0))

        if start + length + kept > position + room:
            position = start + length + kept - room

        if start - lead - kept < position:
            position = start - lead - kept

        bar.setValue(position)


class HeadingScroll(QScrollArea):
    """A scroll box that brings a widget taking the keyboard focus into view clear of the headings.

    Qt's own box scrolls a widget that Tab or Shift+Tab gives the focus to
    until it stands 50 px inside the box's edge. A heading pinned over the top
    of the part in view can be taller than that, so the widget could take the
    focus under it, with its focus ring hidden (`PL-DKQ5`). This box keeps
    the same 50 px below the headings instead (`scroll_clear_into_view`).

    One box can hold another, as the page holds each Area's View. Qt asks the
    box nearest the focused widget first, and that box asks the box around it
    before it scrolls. So the outer box would scroll first, to where the
    widget stood before the inner box moved it. The outermost box therefore
    scrolls every box around the widget, from the innermost out, and the
    boxes inside it leave the scroll to it.
    """

    def focusNextPrevChild(self, next: bool) -> bool:  # Qt spells this in camelCase.
        # The scroll area's base class moves the focus without scrolling, so
        # the scrolls below are the only ones.
        moved = QAbstractScrollArea.focusNextPrevChild(self, next)
        focused = self.focusWidget()

        if moved and focused is not None and _boxes_around(self) == []:
            for box in _boxes_around(focused):
                scroll_clear_into_view(box, focused, _FOCUS_MARGIN_PX)

        return moved


def _boxes_around(widget: QWidget) -> list[HeadingScroll]:
    """Return each `HeadingScroll` that holds `widget`, from the innermost out."""

    boxes: list[HeadingScroll] = []
    holder = widget.parentWidget()

    while holder is not None:
        if isinstance(holder, HeadingScroll):
            boxes.append(holder)

        holder = holder.parentWidget()

    return boxes


class PinnedHeadingSection(QWidget):
    """A column of rows under a heading that stays at the top of the column's part in view.

    The heading is laid over the column, not in it. Above the column is an
    empty space as tall as the heading, with no spacing between the two. So
    with the whole section in view, the heading stands where a heading laid
    above the column would, and the heading's own lower margin is the gap
    between it and the first row. Once the
    section's top has scrolled out of view, the heading stands at the top of
    the part still in view. When that part is shorter than the heading, the
    heading moves up with the section's lower edge. It then never covers the
    section below.

    Args:
        heading: The heading. The section takes it as its child.
        object_name: The heading's object name, which scopes its surface's
            stylesheet to it.
        follows_part_in_view: A line of the heading that holds the
            heading's general label, or None. While part of the section is
            out of view on the left or the right, the line's margin on that
            side grows by that part's width. So the label spans the part in
            view, and its words wrap at that part's right edge. The heading's
            other rows, such as column labels, stay over their columns. The
            line is measured at the width it is drawn
            (`measured_at_drawn_width`), so its margins add nothing to the
            heading's least width.
        slides_left: Whether the whole heading moves right by the width of
            the section's part out of view on the left, and is drawn only as
            wide as the part in view, so every line of it starts at the left
            edge of that part and wraps at its right edge (`PL-BQB6`). A
            heading whose every line is a general label, such as an Area's
            header and pinned row, slides.
        surface_at_home: Whether the heading is drawn on the panel's colour
            while it stands in its own space, above the column and at its left
            end. A heading whose own rows draw their surfaces passes False, so
            it looks the same as a heading laid out above the column until it
            moves over the rows.

    Attributes:
        heading: The heading.
        column: The layout that the section's rows go in, under the
            heading's space. A subclass sets its spacing.
        slid: Emitted once the heading has been placed after a change in
            how wide the section's parts out of view on its left and its right
            are (`widths_out_of_view`). A heading that slides is then drawn at
            another width, so its lines may wrap onto another number of rows
            (`PL-WV2L`).
    """

    slid = Signal()

    def __init__(
        self,
        heading: QWidget,
        object_name: str,
        *,
        follows_part_in_view: QWidget | None = None,
        slides_left: bool = False,
        surface_at_home: bool = True,
    ) -> None:
        super().__init__()
        self.heading = heading
        heading.setParent(self)
        heading.setObjectName(object_name)
        heading.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._surface_at_home = surface_at_home
        self._surface_drawn = surface_at_home
        heading.setStyleSheet(heading_surface_stylesheet(object_name, drawn=surface_at_home))
        self._follows = follows_part_in_view
        self._slides_left = slides_left
        self._own_margins = (0, 0)

        if follows_part_in_view is not None:
            measured_at_drawn_width(follows_part_in_view)
            margins = follows_part_in_view.contentsMargins()
            self._own_margins = (margins.left(), margins.right())

        self._inset = 0
        self._inset_right = 0
        self._room = QWidget()
        self._room.setFixedHeight(heading.sizeHint().height())
        self._room.setMinimumWidth(heading.minimumSizeHint().width())
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self._room)
        self.column = QVBoxLayout()
        self.column.setContentsMargins(0, 0, 0, 0)
        outer.addLayout(self.column)
        # A row of the heading shown, hidden or changed in size changes the
        # heading's height, and only the heading learns of it.
        heading.installEventFilter(self)

    def clear_of_heading(self, row: QWidget) -> QRect:
        """Return the part of `row` that is in view and not under the heading, in `row`'s pixels.

        `row` is a widget in this section's column. The result is empty where
        none of `row` is in view or all of it is under the heading. It is
        `in_view(row)`, which leaves out the part under this heading and
        under every heading around this section.
        """

        return in_view(row)

    def heading_place(self) -> QRect:
        """Return where the heading stands for the part in view, in the section's pixels.

        The heading stands at the top of the part in view, and never lower
        than the section's lower edge allows. Where none of the section is in
        view, it stands in its own space.
        """

        left, width = self._heading_span()
        height = self._height_at(width)
        shown = in_view(self)
        top = 0 if shown.isEmpty() else min(max(shown.top(), 0), max(self.height() - height, 0))

        return QRect(left, top, width, height)

    def heading_height(self) -> int:
        """Return the heading's height at the width it is drawn, in pixels."""

        return self._height_at(self._heading_span()[1])

    def widths_out_of_view(self) -> tuple[int, int]:
        """Return how wide the section's parts out of view on its left and its right are, in pixels.

        They are the widths found when the heading was last placed
        (`pin_heading`). A heading that slides is drawn only as wide as the
        section's width less both. Both are 0 for a heading that neither slides
        nor follows the part in view.
        """

        return self._inset, self._inset_right

    def _heading_span(self) -> tuple[int, int]:
        """Return where the heading starts and how wide it is drawn, in the section's pixels.

        A heading that slides spans the part of the section in view, so a
        control at its right end stays in view with that part. Where the part
        in view is narrower than a line of the heading, the line wraps there
        rather than running past the window's edge or the section's own right
        edge, where it would be cut (`PL-BQB6`).
        """

        if not self._slides_left:
            return 0, self.width()

        return self._inset, max(self.width() - self._inset - self._inset_right, 0)

    def _height_at(self, width: int) -> int:
        """Return the height the heading needs at `width` pixels wide.

        A heading that holds a line that wraps, such as the line under the
        compartment schematic's axis top control, takes more rows in a
        narrower width. Its size hint gives its height at a width Qt picks, so
        a line could be cut off or followed by an empty row (`PL-B3M6`). Any
        other heading's height is its size hint's.
        """

        if self.heading.hasHeightForWidth() and width > 0:
            return self.heading.heightForWidth(width)

        return self.heading.sizeHint().height()

    def _insets(self) -> tuple[int, int]:
        """Return how wide the section's parts out of view are, on its left and on its right.

        Both are 0 for a heading that neither slides nor follows the part in
        view, and while no column of the section is in view. A line read from
        its start names what it labels, and one cut at its start may not, so a
        heading that follows the part in view starts there.

        Only the columns in view count, whether or not the section's rows are
        in view and whether or not it is shown (`_columns_in_view`). A View's
        own scroll can carry a section out of view above or below. If its
        lines then wrapped at another width, its height would change, and the
        rows after it would move by more than the scroll. Its heading would
        also keep that other height while its View is hidden (`PL-BQB6`).
        """

        if self._follows is None and not self._slides_left:
            return 0, 0

        columns = _columns_in_view(self)

        if columns is None:
            return 0, 0

        left, right = columns

        return left, self.width() - 1 - right

    def pin_heading(self) -> None:
        """Place the heading at the top of the section's part in view, over the rows there."""

        insets = self._insets()
        moved = insets != (self._inset, self._inset_right)

        if self._follows is not None and moved:
            margins = self._follows.contentsMargins()
            margins.setLeft(self._own_margins[0] + insets[0])
            margins.setRight(self._own_margins[1] + insets[1])
            self._follows.setContentsMargins(margins)
            # A line with a layout of its own tells the heading of its new
            # height only once that layout is redone, which Qt does only while
            # the line is shown (qtbase 6.12, `QLayout::widgetEvent` in
            # `src/widgets/kernel/qlayout.cpp`, read 2026-11-28). So the
            # heading of a hidden View would keep its old height.
            self._follows.updateGeometry()

        self._inset, self._inset_right = insets

        height = self.heading_height()
        least_width = self.heading.minimumSizeHint().width()

        # The space under the heading holds the section to the heading's
        # height and least width, so the section's layout makes room for a
        # heading that it does not hold.
        if self._room.height() != height:
            self._room.setFixedHeight(height)

        if self._room.minimumWidth() != least_width:
            self._room.setMinimumWidth(least_width)

        place = self.heading_place()
        self.heading.setGeometry(place)

        drawn = self._surface_at_home or place.top() > 0 or self._inset > 0

        if drawn != self._surface_drawn:
            self._surface_drawn = drawn
            self.heading.setStyleSheet(
                heading_surface_stylesheet(self.heading.objectName(), drawn=drawn)
            )

        self.heading.raise_()

        if moved:
            self.slid.emit()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # Qt spells this in camelCase.
        if watched is self.heading and event.type() == QEvent.Type.LayoutRequest:
            self.pin_heading()

        return super().eventFilter(watched, event)

    def resizeEvent(self, event: QResizeEvent) -> None:  # Qt spells this in camelCase.
        super().resizeEvent(event)
        self.pin_heading()

    def moveEvent(self, event: QMoveEvent) -> None:  # Qt spells this in camelCase.
        super().moveEvent(event)
        self.pin_heading()

    def showEvent(self, event: QShowEvent) -> None:  # Qt spells this in camelCase.
        super().showEvent(event)
        self.pin_heading()
