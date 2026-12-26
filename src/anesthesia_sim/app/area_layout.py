"""Build the splitter widget tree from the layout model.

This is the only module that builds splitters. `PL-C842` made the layout's
source of truth a pure-Python value, `layout.model.LayoutModel`, because
`QSplitter.saveState()` records no View identity. This module is the other
half of that decision. It builds one `QSplitter` for each split in the model
and puts each Area's View into it. It is the only module that imports
`QSplitter`, and `tools/import_boundary_check.py` rejects that import anywhere
else (`PL-L8RN`). So no View can see a splitter, save a splitter's state or
store its own geometry.

**A drag changes the model, and the widgets follow the model.** When a user
drags a handle, Qt reports the new position as a fraction of the one splitter
that was dragged. This module turns that fraction into a position in the
window and asks `LayoutModel.resize()` for the layout that results. It then
lays every splitter out again from that layout. `LayoutModel.borders()` gives
the handles that are joined to the dragged one, and `resize()` moves all of
them (`PL-5HSG`). So the other handles on the dragged border's line move with
the dragged handle. When the model rejects a drag, the splitter goes back to
the position that the model holds.

**A window resize keeps each split's fractions.** Each splitter lays its
children out from the model again whenever it is resized, so rounding to whole
pixels cannot carry the layout away from the model over many resizes.

**Every Area has a header, and the header holds the View chooser**
(`PL-TH35` Q11, `PL-MS34`, `PL-50PZ`). The container draws the header, not
the View, so every View gets the same header. The header is one row of text
on the panel surface, with a 1px rule beneath it. Its first control is the
chooser. The chooser is a flat menu button that shows the Area's View by its
registry title. Its menu lists every registered kind in registry order, with
the current kind checked (`PL-RBXL`). Choosing an entry calls
`LayoutModel.set_view` for that Area and draws the result. The menu takes its
list from the registry and not from the Workspace. So any registered kind,
including the agent accounting, can be brought into any Area of any layout.
That is what `docs/INTERFACE.md` § "Values that must stay reachable" means by
reachable.

**Each Area's View kind is looked up in the View registry, and its View is
built by the entry's factory** (`PL-R1WQ`, `PL-TH35`). The factory is called
with a `ViewContext`. The context holds two things: how the View asks for a
change to shared state, and the state that this layout kept for that Area and
kind. So every registered kind can be drawn in any Area, and two Areas that
name one kind each get their own View. This module is the only caller of the
View contract's members (`app/view_contract.py`). It hands every View each
frame's `ViewTick`, with the frame for the window that View asks for. It asks
each View which window it draws and the plot width that its frame must be
sampled for. It saves a View's state when the user replaces that View
through the chooser. When that kind returns to that Area, its View is built
from the saved state. A View that the layout still draws in the same Area
keeps its instance across a rebuild. An Area whose kind is not registered
draws a notice instead of a View, and no factory is called for it. An Area
whose factory raises, or returns something that is not a View, draws a notice
that names the error, and the other Areas are built as usual. The
missing-kind notice names the saved kind, says what became of it, and tells
the user to choose a View from the chooser above it. Where the View was
renamed, the notice also offers a button that shows the View under its new
tag. The button is there because a renamed tag is never mapped silently
(`PL-R1WQ` Q3). The notice shows no value from any run. The model keeps the
kind, so the Area's neighbors draw as usual and a later save writes back the
kind that was read. The notice uses the look that `PL-DB5G` set: a bold title
in `WARNING` over a body in `INK`, on the panel surface, with no fill, border
or icon.

**Every Area has a menu, which a right-click on its header opens** (`PL-2KXB`,
`PL-R5G4`). The menu holds the operations on the Area's place: a split left
and right or top and bottom, a join with each neighbor, a swap with every
other Area, and Close Area, which gives the Area's place to a neighbor. The
menu works out each entry by asking the model for the layout that the entry
would make. When the model or the Area's size rejects an entry, the menu shows
it disabled, with the reason beside it. So a join that the layout cannot make
is visibly unavailable, and is never approximated.

**A user also splits, joins and swaps by dragging** (`PL-30L5`, `PL-RQT1`,
`PL-R5G4`). Each corner of an Area is a 16 px zone with a cross cursor, and these
drags start there. A corner drag that stays inside its Area previews a split,
with the cut running through the pointer. A corner drag into a neighbor
previews a join. With Ctrl held at the press, a corner drag into any other Area
previews a swap, as in Blender. The preview is drawn over the Areas, and nothing
changes until the user releases the drag. A border drag lays the Areas out
again as it moves. It stops where an Area beside the moved line reaches its
minimum size, and the stop is drawn in the `WARNING` color. Holding Shift
moves the dragged border alone, and Escape undoes any drag.

**No View is shown in less room than its minimum size, and a View taller
than its Area scrolls inside it** (`PL-K285`, `PL-CBYS`). A View's minimum
height is the one its registry entry declares. Its minimum width is the larger
of the declared width and the least width Qt would hold the View widget to, so
no View is scrolled sideways. An Area needs that size plus its header.
`settle`, in `layout/sizing.py`, works out each Area's size from this widget's
size. Each Area's frame is held at the size it was given, so a border drag
stops before a neighbor gets less than it needs. An Area shows its View in a
scroll box (`ViewScroll`). Where the View's content is taller than the Area,
the user scrolls the View up and down inside the Area. This widget's minimum
size hint is the sum of every Area's need. So a host that can grow, as the
dashboard's scrolling page does, always shows every View. The needs are small,
so the page grows past its window only where the window is too small for
them. Where the host cannot grow, the Areas that the latest change moved or
gave a different View give way first. The Areas that it left in place with
the same View give way last. An Area that gives way shrinks to its header and
shows the size its View needs beside the size it has. It stays that way until
a later change can give it the size it needs.

**What is not here.** The Workspace tab strip is `app/workspace_tabs.py`. Only
the main window is drawn, because v0.6.0 opens only one window (`ROADMAP.md`
§ "Completed: v0.6.0 - the layout is the reader's", "Explicitly out of scope
for v0.6.0").
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass, replace
from enum import Enum
from functools import partial
from typing import Final, cast

from PySide6.QtCore import QEvent, QObject, QPoint, QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QContextMenuEvent,
    QEnterEvent,
    QFocusEvent,
    QFont,
    QFontMetrics,
    QKeyEvent,
    QMouseEvent,
    QMoveEvent,
    QPainter,
    QPaintEvent,
    QPalette,
    QPen,
    QResizeEvent,
    QShowEvent,
)
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QMenu,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QSplitterHandle,
    QStyle,
    QStyleOptionToolButton,
    QStylePainter,
    QToolButton,
    QVBoxLayout,
    QWidget,
)
from shiboken6 import isValid

from anesthesia_sim.app.chart_time_base import ChartWindow
from anesthesia_sim.app.compartment_selection import CompartmentSelection
from anesthesia_sim.app.dashboard_frame import control_name
from anesthesia_sim.app.pinned_heading import (
    HeadingScroll,
    PinnedHeadingSection,
    pin_headings,
    pin_on_scroll,
)
from anesthesia_sim.app.qt_widgets import (
    FlowLayout,
    FocusRing,
    name_control,
    styled_label,
    wrapped_lines,
    wrapping_label,
)
from anesthesia_sim.app.run_presentation import RunPresentation, ShownFrame, ValuesStanding
from anesthesia_sim.app.stylesheets import (
    foreground_stylesheet,
    menu_stylesheet,
    outlined_button_stylesheet,
    panel_stylesheet,
    view_chooser_stylesheet,
)
from anesthesia_sim.app.theme import (
    AREA_CLOSING_TINT_ALPHA,
    AREA_CORNER_ZONE,
    AREA_GRIP_STROKE_LENGTH,
    AREA_GRIP_STROKE_WIDTH,
    AREA_GRIP_STROKES,
    AREA_HANDLE_LINE_WIDTH,
    AREA_HANDLE_WIDTH,
    AREA_KEYBOARD_STEP,
    AREA_PREVIEW_LINE_WIDTH,
    CONTROL_BORDER_WIDTH,
    GRIDLINE,
    INK,
    MENU_ARROW_ROOM,
    METRIC_NAME_SIZE,
    MUTED,
    PANEL_PADDING,
    PRIMARY,
    VIEW_CHOOSER_PADDING_LEFT,
    VIEW_CHOOSER_PADDING_Y,
    VIEW_HEADING_SPACING,
    WARNING,
)
from anesthesia_sim.app.view_contract import (
    AreaName,
    CasePresentation,
    PreferencesInForce,
    SavedState,
    View,
    ViewContext,
    ViewRequests,
    ViewScope,
    ViewTick,
)
from anesthesia_sim.app.view_registry import (
    MISSING_VIEW_TITLE,
    REGISTERED,
    RETIRED_TAGS,
    UNBUILT_VIEW_TITLE,
    RegisteredView,
    RetiredTag,
    at_sentence_start,
    missing_view_text,
    pinned_run_absent_text,
    pinned_run_absent_title,
    rename_offer_text,
    too_small_short_text,
    too_small_text,
    too_small_title,
    unbuilt_view_text,
)
from anesthesia_sim.layout.exceptions import LayoutRefused
from anesthesia_sim.layout.model import (
    BORDER_ALIGNMENT_TOLERANCE,
    MAIN_WINDOW,
    Handle,
    LayoutModel,
    Neighbour,
    Rectangle,
    Side,
)
from anesthesia_sim.layout.sizing import (
    Fit,
    Floor,
    PixelSize,
    TooSmall,
    apportion,
    border_range,
    border_share,
    drawn_bounds,
    largest_height,
    minimum_extent,
    pixel_sizes,
    settle,
)
from anesthesia_sim.layout.tree import Area, AreaId, Node, Orientation, ViewKind, areas_in

__all__ = [
    "AREA_MENU_LABEL",
    "CLOSE_AREA_LABEL",
    "JOIN_WITH_LABEL",
    "RESIZE_LABEL",
    "SPLIT_SIDE_BY_SIDE_LABEL",
    "SPLIT_STACKED_LABEL",
    "SWAP_WITH_LABEL",
    "AreaBorder",
    "AreaFrame",
    "AreaLayout",
    "AreaMenu",
    "AreaNotice",
    "AreaOperation",
    "JoinPreview",
    "SplitPreview",
    "SwapPreview",
    "ViewChooser",
    "ViewScroll",
]

# The height of the rule under an Area's header.
_HEADER_RULE_PX: Final = 1

# The object name of the part of an Area that holds its header, the rule under
# it and its View's pinned row, which scopes that part's surface's stylesheet.
_AREA_CHROME_NAME: Final = "areaChrome"

# The space at each end of an Area's header row, before the chooser and after
# the last control. It is as wide as a corner's drag zone, so the zone never
# takes the first click meant for a header control (`PL-30L5` Q1).
_HEADER_MARGIN_PX: Final = AREA_CORNER_ZONE

# The Area menu and its entries (`PL-MS34` Q2, `PL-2KXB`). The wording is a
# placeholder until the visual pass, planned-milestone item 33. A split's label
# names where the two halves lie, because users take "horizontal" and
# "vertical" in both senses.
AREA_MENU_LABEL: Final = "Area"
SPLIT_SIDE_BY_SIDE_LABEL: Final = "Split left and right"
SPLIT_STACKED_LABEL: Final = "Split top and bottom"
JOIN_WITH_LABEL: Final = "Join with"
SWAP_WITH_LABEL: Final = "Swap with"
CLOSE_AREA_LABEL: Final = "Close Area"
RESIZE_LABEL: Final = "Resize"

# How the "Resize" submenu names each border of the Area (`PL-M352`). The
# wording is a placeholder, as above.
_BORDER_WORDS: Final = {
    Side.LEFT: "Left border",
    Side.ABOVE: "Top border",
    Side.RIGHT: "Right border",
    Side.BELOW: "Bottom border",
}

# Where a split made from the menu falls: halfway across the Area.
_MENU_SPLIT_AT: Final = 0.5

# How a neighbor's side is said in a menu entry.
_SIDE_WORDS: Final = {
    Side.LEFT: "on the left",
    Side.ABOVE: "above",
    Side.RIGHT: "on the right",
    Side.BELOW: "below",
}

# Why an operation is unavailable, shown beside its entry. A refusal names no
# Area id, since a user never sees one.
_ONLY_AREA_TEXT: Final = "Not available: this is the only Area."
_NO_WHOLE_EDGE_TEXT: Final = (
    "Not available: the two Areas do not share a whole edge, so together they would not "
    "make a rectangle."
)
_NOT_EXPRESSIBLE_TEXT: Final = "Not available: the layout cannot be divided that way."
_NOTHING_TAKES_ITS_PLACE_TEXT: Final = (
    "Not available: no Area beside this one shares a whole edge with it, so none can take "
    "its place."
)
_TOO_SMALL_TO_SPLIT_TEXT: Final = (
    "Not available: each half would be too small to hold its header and a notice."
)


@dataclass(frozen=True, slots=True)
class AreaOperation:
    """One entry of an Area's menu: what it is called, and the layout it would make.

    The layout is worked out by asking the model for it, which is how the
    model says whether an operation is available (`layout/model.py`). Where
    the model or the Area's size refuses it, `result` is None and `refusal`
    says why in the user's words.

    Attributes:
        label: The entry's text.
        group: The submenu holding the entry, `JOIN_WITH_LABEL` or
            `SWAP_WITH_LABEL`, or None for the menu itself.
        result: The layout that choosing the entry would make, or None if the
            entry is unavailable.
        refusal: Why the entry is unavailable, or "" if it is available.
        focus: The Area whose View chooser takes the keyboard focus once the
            layout is drawn, or None to leave the focus to Qt. A split names
            the Area it makes, because it rebuilds the Area whose chooser held
            the focus (`PL-24SN`).
    """

    label: str
    group: str | None
    result: LayoutModel | None
    refusal: str = ""
    focus: AreaId | None = None

    @property
    def available(self) -> bool:
        return self.result is not None


@dataclass(frozen=True, slots=True)
class AreaBorder:
    """One entry of an Area menu's "Resize" submenu, holding a border of the Area and its name.

    Choosing the entry gives the border the keyboard focus. The arrow keys
    then move the border, as `_AreaHandle` describes (`PL-M352`).

    Attributes:
        label: The entry's text, which names the side of the Area.
        handle: The border, identified by its place in the layout that was drawn
            when the menu opened.
    """

    label: str
    handle: Handle


@dataclass(frozen=True, slots=True)
class SplitPreview:
    """The preview of a corner drag inside its own Area: where the cut falls, and its layout.

    Attributes:
        area_id: The Area being split.
        orientation: `ROW` for a cut into left and right, `COLUMN` for top
            and bottom.
        at: Where the cut falls, as a fraction of the Area across the cut.
        result: The layout that releasing the drag would make, or None if a
            part would be too small to hold its header. In that case the line
            is drawn in WARNING, and releasing the drag changes nothing.
    """

    area_id: AreaId
    orientation: Orientation
    at: float
    result: LayoutModel | None


@dataclass(frozen=True, slots=True)
class JoinPreview:
    """The preview of a corner drag into a neighbor: which Area keeps its View, which closes.

    Attributes:
        keep: The Area the drag started in, which takes the other's place.
        remove: The Area under the pointer, which closes.
        result: The layout that releasing the drag would make, or None if the
            two Areas cannot be joined. In that case, releasing the drag
            changes nothing.
    """

    keep: AreaId
    remove: AreaId
    result: LayoutModel | None


@dataclass(frozen=True, slots=True)
class SwapPreview:
    """The two Areas that change places when a corner drag with Ctrl held ends in another Area.

    Blender swaps the contents of two Areas when Ctrl is held during a corner drag
    (Blender Manual, "Areas", section "Swapping Contents", read 2026-10-19), and
    `PL-R5G4` adopted the gesture. The two Areas need not be side by side.

    Attributes:
        start: The Area the drag started in.
        other: The Area under the pointer.
        result: The layout that releasing the drag would make, or None if the
            model rejects the swap. In that case, releasing changes nothing.
    """

    start: AreaId
    other: AreaId
    result: LayoutModel | None


# A row lays its children out left to right, which Qt calls horizontal, and a
# column stacks them, which Qt calls vertical (`layout/tree.py` says why the
# model does not use Qt's words).
_QT_ORIENTATION: Final = {
    Orientation.ROW: Qt.Orientation.Horizontal,
    Orientation.COLUMN: Qt.Orientation.Vertical,
}


class AreaLayout(QWidget):
    """The main window's Areas, laid out in splitters built from a `LayoutModel`.

    Attributes:
        layout_changed: Emitted with the new `LayoutModel` after a user's
            drag has changed it. `set_model` does not emit it, because the
            caller already holds the layout it passed.
        views_changed: Emitted once the Areas are built again, after a View
            is chosen or a layout of another shape is set. A newly built View
            has drawn nothing yet, so the caller draws a frame at once rather
            than leave its Area blank until the next tick.
        gestures_ended: Emitted by `end_gestures`, before the Areas are
            replaced. A View may hold a gesture of its own, such as a held
            dial, and the View may be deleted before the mouse button is
            released, so the caller ends that gesture now.

    Args:
        model: The layout to draw.
        requests: What every View uses to ask the dashboard to change shared
            state. Each View receives it in its `ViewContext`.
        parent: The Qt parent.
        registered: The View kinds this build can draw, in the order each
            Area's chooser lists them. A test passes a registry of its own.
        retired: The tags that no View uses any more. The failure notice
            uses this table. A test passes a table of its own.
        states: The saved state to build each View from, keyed by its Area
            and its kind, in the form a Workspace keeps it. By default, no
            View has saved state.

    A View factory that raises, or that returns something other than a
    `QWidget` that satisfies `View`, leaves its Area showing a notice that
    names the error. Every other Area is built as usual.

    Raises:
        TypeError: `model` is not a `LayoutModel`.
        ValueError: `model` holds more than one window.
    """

    layout_changed = Signal(object)
    views_changed = Signal()
    gestures_ended = Signal()

    def __init__(
        self,
        model: LayoutModel,
        requests: ViewRequests,
        parent: QWidget | None = None,
        *,
        registered: Mapping[str, RegisteredView] = REGISTERED,
        retired: Mapping[str, RetiredTag] = RETIRED_TAGS,
        states: Mapping[AreaId, Mapping[ViewKind, SavedState]] | None = None,
    ) -> None:
        # Refuse an undrawable layout before any widget exists, so the refusal
        # needs no QApplication and leaves nothing half-built behind it.
        drawable = _drawable(model)
        super().__init__(parent)
        self._requests = requests
        self._registered = registered
        self._retired = retired
        self._column = QVBoxLayout(self)
        self._column.setContentsMargins(0, 0, 0, 0)
        self._model = drawable
        self._previous_views: dict[AreaId, tuple[ViewKind, View]] = {}
        self._root: QWidget | None = None
        # Each Area's View, with the kind it was built for, in reading order.
        self._views: dict[AreaId, tuple[ViewKind, View]] = {}
        # The state of each View the user replaced, by its Area and kind.
        self._saved: dict[tuple[AreaId, ViewKind], SavedState] = _flattened(states or {})
        self._notices: list[AreaNotice] = []
        # This notice is never shown. Each `Floor` that `_floor` returns lays out the
        # too-small notice in this hidden copy, to measure how tall the notice is at the
        # width at which an Area is drawn.
        self._notice_probe = AreaNotice("", "")
        self._frames: dict[AreaId, AreaFrame] = {}
        # Each Area's name for a screen reader, as the last build worked it out.
        self._names: dict[AreaId, AreaName] = {}
        self._splitters: dict[tuple[int, ...], _AreaSplitter] = {}
        self._hovered: _AreaHandle | None = None
        # The drag that the pointer has in progress, or None. It is one value,
        # because the pointer drags one thing at a time.
        self._drag: _BorderDrag | _CornerDrag | None = None
        # The border that has the keyboard focus, and the layout it had then.
        # The focus does not depend on the pointer, so this is a value of its own.
        self._keyed: _KeyedBorder | None = None
        self._overlay = _LayoutOverlay(self)
        # What the last settle decided: each Area's size, and which Areas are
        # too small for their View (`layout/sizing.py`).
        self._fit: Fit | None = None
        self._drawn: frozenset[AreaId] = frozenset()
        # The pinned run's name, and whether it is absent (`show_pin`).
        self._pin: tuple[str | None, bool] = (None, False)
        # Whether a halted run's failure details are open (`show_run_details`).
        self._run_details_shown = False
        self._settling = False
        self._least: PixelSize | None = None
        # Each Area's need as of the last settle, measured at its least width. When
        # a frame's need changes, the Areas settle again.
        self._needs: dict[AreaId, PixelSize] = {}
        # The layout from which the last settle read each Area's width, and each
        # Area's need measured at that width (`_narrowed`). A frame whose needs at
        # those widths differ from these makes the Areas settle again.
        self._width_fit: Fit | None = None
        self._narrowed_needs: dict[AreaId, PixelSize] = {}
        # Each Area's legible need as of the last settle (`_legible_need`), and the
        # Areas whose box was too short for it, with the Areas `_fit` holds below
        # their need, in reading order (`too_small`).
        self._legible_needs: dict[AreaId, PixelSize | None] = {}
        self._too_small: tuple[TooSmall, ...] = ()
        # Each Area's header height as of the last settle, at the width it is
        # drawn (`_header_height`), and whether a check of the Areas' room is
        # due once every heading has been placed after a sideways scroll
        # (`_heading_slid`).
        self._header_heights: dict[AreaId, int] = {}
        self._slide_due = False
        # Each Area's floor as of the last settle, which `_fit_check` measures at a dragged width.
        self._floors: dict[AreaId, Floor] = {}
        self._build(frozenset())

    @property
    def model(self) -> LayoutModel:
        """The layout drawn now, after every drag the user has made."""

        return self._model

    @property
    def preview(self) -> SplitPreview | JoinPreview | SwapPreview | None:
        """What releasing the corner drag in progress would do, or None if there is nothing to show.

        The drag holds its own preview, so a preview cannot outlast its drag.
        """

        return self._drag.preview if isinstance(self._drag, _CornerDrag) else None

    def views(self) -> tuple[QWidget, ...]:
        """Every View drawn now, in the reading order of the Areas that show them."""

        return tuple(_widget(view) for _, view in self._views.values())

    def focus_order(self, focusable: Sequence[QWidget]) -> list[QWidget]:
        """Return the widgets of `focusable` inside the Areas, in the order Tab reaches them.

        Each Area comes in reading order. Its View chooser comes first, then
        the controls inside the Area in the order `focusable` lists them. The
        Area borders and any other widget of the Areas come last, so that a
        user who tabs to an Area reaches its View's controls next
        (`PL-B45W`). The caller passes the window's focusable widgets in the
        order the widget tree holds them. A widget outside the Areas is left
        out.
        """

        inside = [widget for widget in focusable if self.isAncestorOf(widget)]
        ordered: list[QWidget] = []

        for area in areas_in(self._model.windows[MAIN_WINDOW].tree):
            frame = self._frames.get(area.id)

            if frame is None:
                continue

            ordered.append(frame.chooser)
            ordered.extend(
                widget
                for widget in inside
                if widget is not frame.chooser and frame.isAncestorOf(widget)
            )

        return ordered + [widget for widget in inside if widget not in ordered]

    def refresh(
        self,
        frames: Mapping[ChartWindow, ShownFrame],
        runs: tuple[RunPresentation, ...],
        selection: CompartmentSelection,
        preferences: PreferencesInForce,
        case: CasePresentation,
        *,
        only: ViewScope | None = None,
    ) -> None:
        """Hand every View one tick, or each View of one scope, in the reading order of the Areas.

        Each View is handed the frame for the window it asked for. On a tick
        that drew, every frame is drawn. On a tick that drew none, each is
        kept or withheld (`run_presentation.shown_without_a_frame`).

        A View that raises on a tick that drew stops the tick there. The
        caller halts every run, and the halt hands every View a tick that
        draws no frame. A View that raises on a tick that drew no frame does
        not stop the tick. On a halt that tick is the only thing that tells a
        View which runs are left and what each one shows. If it stopped at
        the first View that raised, each View after it would go on showing a
        run that was removed, or the settings from before the halt
        (`PL-RF2S`).

        Args:
            frames: The tick's frame for each window that `frame_requests`
                returned.
            runs: As `ViewTick` carries them.
            selection: As `ViewTick` carries it.
            preferences: As `ViewTick` carries them.
            case: As `ViewTick` carries it.
            only: The scope of the Views to hand the tick to, or None for
                every View. The dashboard names `ViewScope.CASE` while the
                Workspace is pinned to a run that is not open, and when only
                the case's panels changed (`PL-1D3Z`).

        Raises:
            KeyError: A View asks for a window that `frames` does not hold.
            Exception: Whatever a View raises while it is handed the tick.
                On a tick that drew, the Views after it are handed nothing,
                and the caller halts every run. On a tick that drew no frame,
                every View is handed the tick and the Areas are settled, and
                then the first exception is raised.
        """

        drew = any(shown.standing is ValuesStanding.DRAWN for shown in frames.values())
        first_error: Exception | None = None

        for _, view in tuple(self._views.values()):
            if only is not None and view.scope is not only:
                continue

            request = view.frame_request()
            frame = None if request is None else frames[request.window]

            try:
                view.refresh(ViewTick(frame, runs, selection, preferences, case))
            except Exception as raised:
                if drew:
                    raise

                first_error = first_error or raised

        self.follow_needs()

        if first_error is not None:
            raise first_error

    def follow_needs(self) -> None:
        """Settle the Areas again if what was just drawn changed the size a View needs.

        `refresh` calls this method once the Views have drawn. After `refresh`, a
        host may write widgets of its own, and those writes can change the room
        that the Areas have. That host calls this method again once it has
        written, as the dashboard does after it writes each run's own panel.

        A View can build, show or hide widgets while it draws. The setting
        controls build each run's dials on their first tick, and a chart
        shows and hides its per-run lines. These changes post layout requests.
        Qt updates a widget's minimum size only when it handles those requests.
        Left alone, Qt would handle them on the next passes of the event loop. So
        this method handles the requests first (`_handle_layout_requests`). When
        it then reads the size that each View needs, it reads what those passes
        would read.

        If the size that a View needs, the height in which it shows its
        smallest part whole (`_legible_need`) or the height of an Area's
        header (`_header_height`) changed, this method settles the Areas again
        and tells the host that this widget's size hint changed. As a result, the
        splitters have the sizes that the next pass would give them
        as soon as the frame is drawn (`PL-4L8B`). A host that sized this widget
        from its earlier hint also lays it out again (`PL-PHPZ`). This method
        then handles the requests that follow too, so the page and every View in
        it have their final sizes before the caller sees the frame (`PL-MXMG`).
        """

        _handle_layout_requests()
        needs = {area_id: self._need(area_id) for area_id in self._frames}
        legible = {area_id: self._legible_need(area_id) for area_id in self._frames}
        headers = {area_id: self._header_height(area_id) for area_id in self._frames}

        if (
            needs == self._needs
            and legible == self._legible_needs
            and headers == self._header_heights
            and (
                self._width_fit is None
                or self._narrowed(self._width_fit, needs) == self._narrowed_needs
            )
        ):
            return

        self._settle(self._drawn)
        self.updateGeometry()
        _handle_layout_requests()

    def _heading_slid(self) -> None:
        """Check the Areas' room again once every heading has been placed after a sideways scroll.

        While the page is scrolled sideways, an Area's header and pinned row
        are drawn only as wide as the part of the Area in view. Their lines can
        then wrap onto more rows, which leaves the View's box shorter
        (`PL-WV2L`). One scroll places the heading of every Area on the page,
        and each heading that slid calls this method. So the check waits until
        the event loop runs again, and then runs once for all of them.
        """

        if not self._slide_due:
            self._slide_due = True
            QTimer.singleShot(0, self, self._after_slide)

    def _after_slide(self) -> None:
        """Settle the Areas again if a heading that slid changed the room a View has."""

        self._slide_due = False
        self.follow_needs()

    @property
    def owes_a_frame(self) -> bool:
        """Whether any View needs a frame although nothing in the runs changed."""

        return any(view.owes_a_frame for _, view in self._views.values())

    def frame_requests(self) -> dict[ChartWindow, float]:
        """Map each window that a View asks for to the width of the widest plot showing it.

        The caller assembles one frame for each window, sampled at that width.
        A chord is the straight line between two neighboring drawn columns.
        Sampling at the widest plot's width means that no plot draws a chord
        wider than a pixel (`PL-GS3R`). Because Views at the same window share
        one frame, they also draw the same instants (`PL-9LNF`). The result is
        empty when no View draws a frame.
        """

        widths: dict[ChartWindow, float] = {}

        for _, view in self._views.values():
            request = view.frame_request()

            if request is not None:
                widths[request.window] = max(widths.get(request.window, 0.0), request.width_px)

        return widths

    def painted_strings(self) -> tuple[tuple[QWidget, str], ...]:
        """The text every View paints without a label or a button, in reading order.

        Each string comes with the View that paints it, so that a caller can
        ask whether the user can see that View now.
        """

        return tuple(
            (_widget(view), text)
            for _, view in self._views.values()
            for text in view.painted_strings()
        )

    def frame(self, area_id: AreaId) -> AreaFrame:
        """Return the widget that draws the Area `area_id`, with its header and its View or notice.

        Raises:
            KeyError: the layout drawn now holds no Area `area_id`.
        """

        return self._frames[area_id]

    def choose_view(self, area_id: AreaId, view: ViewKind) -> None:
        """Show `view` in the Area `area_id`, as its chooser does when the user picks it.

        Choosing the kind the Area already shows changes nothing. Otherwise
        the model's `set_view` gives the new layout, the widgets are built
        from it, and `layout_changed` is emitted with it.

        Raises:
            TypeError: `area_id` is not an `AreaId`, or `view` not a `ViewKind`.
            NotInLayout: the layout drawn now holds no Area `area_id`.
        """

        self._apply(self._model.set_view(area_id, view))

    def operations(self, area_id: AreaId) -> tuple[AreaOperation, ...]:
        """Return the entries of the Area `area_id`'s menu, each with the layout it would make.

        The entries come in this order: the two splits, a join with each neighbor, a swap with
        every other Area, and Close Area. A split falls halfway across the
        Area, and the new half shows the same kind of View, built from a copy of
        the source View's state. "Join with" lists every
        Area whose edge meets this one, and the Area keeps its View and takes
        the other's place. A neighbor that does not share a whole edge with
        it is listed and unavailable, so a join the layout cannot make is
        shown as unavailable rather than left out. "Close Area" gives the
        Area's place to the first neighbor, in the order `neighbours` gives,
        that shares a whole edge with it. Each refused entry says why.

        Raises:
            TypeError: `area_id` is not an `AreaId`.
            NotInLayout: the layout drawn now holds no Area `area_id`.
        """

        model = self._model
        model.area(area_id)
        # Each other Area is named as the screen reader hears it, so two Areas
        # that show one kind of View are told apart here too (`PL-XV64`).
        names = _area_names(model.windows[MAIN_WINDOW].tree, self._title_of)
        entries = [
            self._split_operation(area_id, Orientation.ROW, SPLIT_SIDE_BY_SIDE_LABEL),
            self._split_operation(area_id, Orientation.COLUMN, SPLIT_STACKED_LABEL),
        ]
        neighbours = model.neighbours(area_id)

        for neighbour in neighbours:
            label = f"{names[neighbour.area_id].text}, {_SIDE_WORDS[neighbour.side]}"
            entries.append(
                _attempt(label, JOIN_WITH_LABEL, partial(model.join, area_id, neighbour.area_id))
                if neighbour.whole_edge
                else AreaOperation(label, JOIN_WITH_LABEL, None, _NO_WHOLE_EDGE_TEXT)
            )

        own = model.rectangle(area_id)

        for area in model.areas():
            if area.id == area_id:
                continue

            label = f"{names[area.id].text}, {_relative_place(own, model.rectangle(area.id))}"
            entries.append(_attempt(label, SWAP_WITH_LABEL, partial(model.swap, area_id, area.id)))

        entries.append(self._close_operation(area_id, neighbours))

        return tuple(entries)

    def perform(self, operation: AreaOperation) -> None:
        """Draw the layout that an available menu entry makes, as choosing the entry does.

        Raises:
            ValueError: `operation` is unavailable.
        """

        if operation.result is None:
            raise ValueError(f"{operation.label!r} is unavailable: {operation.refusal}")

        self._apply(operation.result)

        if operation.focus is not None:
            self._frames[operation.focus].chooser.setFocus(Qt.FocusReason.OtherFocusReason)

    def borders(self, area_id: AreaId) -> tuple[AreaBorder, ...]:
        """Return one "Resize" submenu entry for each border of the Area `area_id`.

        A side that lies along the window's edge has no border, so that side
        has no entry. The entries are in the order left, top, right, bottom
        (`LayoutModel.edges`).

        Raises:
            TypeError: `area_id` is not an `AreaId`.
            NotInLayout: the layout currently drawn has no Area `area_id`.
        """

        return tuple(
            AreaBorder(_BORDER_WORDS[side], handle) for side, handle in self._model.edges(area_id)
        )

    def focus_border(self, handle: Handle) -> None:
        """Give the border `handle` the keyboard focus, so that the arrow keys move it.

        Choosing a "Resize" entry calls this method. While the border has the
        focus, its line is drawn as it is when the pointer is over it.

        Raises:
            KeyError: `handle` is not a border of the layout currently drawn.
        """

        self._handle_widget(handle).setFocus(Qt.FocusReason.OtherFocusReason)

    def _handle_widget(self, handle: Handle) -> _AreaHandle:
        """The widget that draws the border `handle`.

        Raises:
            KeyError: `handle` is not a border of the layout drawn now.
        """

        splitter = self._splitters.get(handle.path) if handle.window == MAIN_WINDOW else None

        if splitter is None or not 0 <= handle.index < splitter.count() - 1:
            raise KeyError(f"the layout drawn now has no border {handle}")

        widget = splitter.handle(handle.index + 1)
        assert isinstance(widget, _AreaHandle), "every handle of an Area splitter is an _AreaHandle"

        return widget

    def _apply(self, moved: LayoutModel) -> None:
        """Draw `moved` and emit `layout_changed`, unless `moved` is the layout drawn now."""

        if moved == self._model:
            return

        self._end_before_replacing()
        self._copy_split_state(moved)
        kept = self._unmoved(moved)
        self._model = moved
        self._build(kept)
        self.layout_changed.emit(moved)

    def _unmoved(self, moved: LayoutModel) -> frozenset[AreaId]:
        """Return the Areas drawn now that `moved` leaves in the same place with the same View.

        When the new layout cannot give every Area its View's size, `settle`
        shrinks these Areas to their smallest size last. So an Area that the
        user did not touch keeps its View (`PL-K285`).
        """

        held = {area.id: area.view for area in moved.areas()}

        return frozenset(
            area_id
            for area_id in self._drawn
            if held.get(area_id) == self._model.area(area_id).view
            and _same_place(self._model.rectangle(area_id), moved.rectangle(area_id))
        )

    def _copy_split_state(self, moved: LayoutModel) -> None:
        """Give each Area that a split makes in `moved` a copy of its source View's state.

        `PL-TH35` Q10 has the new half of a split start from the settings of
        the View it was cut from, so a user who splits a chart gets two
        identical charts. `LayoutModel.split` gives the new Area the part
        after the cut and the same kind of View, so in reading order it comes
        straight after the Area it was cut from.
        """

        held = {area.id for area in self._model.areas()}
        areas = moved.areas()

        for source, area in zip(areas, areas[1:], strict=False):
            if area.id in held or source.id not in held or source.view != area.view:
                continue

            shown = self._views.get(source.id)

            if shown is not None and shown[0] == area.view:
                self._saved[(area.id, area.view)] = shown[1].save_state()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._overlay.setGeometry(self.rect())
        self._settle(self._drawn)

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        # Until this widget is shown, its size is not the size it is drawn at.
        # So this is the first point at which it decides which Areas are too
        # small.
        self._settle(self._drawn)

    def minimum_extent(self) -> PixelSize:
        """Return the least size at which every Area shows its View.

        Each Area is counted at the larger of its View's need and its floor,
        since an Area is never drawn below its floor (`PL-C9XP`). This size is
        the widget's minimum size hint, so a host that can grow never gives the
        widget less (`PL-K285` Q2). A host that cannot grow gives the widget
        what it can, and each Area that does not fit shows that it is too
        small.
        """

        least = self._least
        assert least is not None, "every build settles the Areas"

        return least

    def minimumSizeHint(self) -> QSize:
        least = self.minimum_extent()

        return QSize(least.width_px, least.height_px)

    def too_small(self) -> tuple[TooSmall, ...]:
        """The Areas too small for their View now, in reading order, with the size each needs.

        An Area is too small where the layout holds it below its need, and also
        where its box is too short for its View's legible height
        (`_legible_need`). Each size includes the Area's header.
        """

        assert self._fit is not None, "every build settles the Areas"

        return self._too_small

    def corner_pressed(self, area_id: AreaId, at: QPoint, *, swap: bool = False) -> None:
        """Start a corner drag of the Area `area_id`, pressed at the screen position `at`.

        When `swap` is true, as it is when Ctrl was held at the press, the drag
        swaps the Area with the one it is released over, rather than splitting or
        joining.
        """

        self._drag = _CornerDrag(area_id, at, swap)
        self._overlay.update()

    def corner_moved(self, at: QPoint) -> None:
        """Preview what releasing the corner drag at the screen position `at` would do.

        A move that arrives when no corner drag is in progress changes nothing.
        One can arrive after Escape or a Workspace switch has ended the drag,
        because the mouse button is still held.
        """

        if isinstance(self._drag, _CornerDrag):
            self._drag = replace(self._drag, preview=self._preview_at(self._drag, at))
            self._overlay.update()

    def corner_released(self, at: QPoint) -> None:
        """Make the change that the corner drag previews at `at`, if that change can be made.

        A release that arrives when no corner drag is in progress changes nothing.
        """

        if not isinstance(self._drag, _CornerDrag):
            return

        preview = self._preview_at(self._drag, at)
        self.corner_cancelled()

        if preview is not None and preview.result is not None:
            self._apply(preview.result)

    def corner_cancelled(self) -> None:
        """End a corner drag with nothing changed, as Escape does."""

        if isinstance(self._drag, _CornerDrag):
            self._drag = None
            self._overlay.update()

    def end_gestures(self) -> None:
        """End the pointer's drag, the keyboard's resize and any gesture inside a View.

        The layout stays as it is drawn now. Every method that replaces the
        layout calls this first (`_end_before_replacing`), and so does the
        dashboard when the user switches Workspace, so that a gesture begun in
        one Workspace never goes on in another. `gestures_ended` tells the
        dashboard to end the gestures inside the Views while the Areas are
        still whole, because ending one draws a frame (`PL-DV2W`).

        A border that has the keyboard focus keeps it, and stays lit, because
        a switch to an unchanged copy of the Workspace keeps the drawn Areas.
        Only its resize ends: Escape then returns to the layout as it is now.
        """

        if self._keyed is not None:
            self._keyed = _KeyedBorder(self._keyed.handle, self._model)

        self._drag = None
        self._overlay.update()
        self._relight()
        self.gestures_ended.emit()

    def _end_before_replacing(self) -> None:
        """End every gesture before the layout is replaced, and forget the border with the focus.

        A drag names an Area or a border of the layout it started in, and so
        does the border with the focus. The new layout may hold neither. A
        drag that went on would draw its preview over Areas it says nothing
        about, or ask for an Area that is not there while the overlay is being
        painted, which ends the process (`PL-P9SG`).
        """

        self._keyed = None
        self.end_gestures()

    def frame_rect(self, area_id: AreaId) -> QRect:
        """Where the Area `area_id` is drawn, in this widget's coordinates."""

        frame = self._frames[area_id]

        return QRect(frame.mapTo(self, QPoint(0, 0)), frame.size())

    def _preview_at(
        self, drag: _CornerDrag, at: QPoint
    ) -> SplitPreview | JoinPreview | SwapPreview | None:
        """Return the preview of the corner drag `drag` if it were released at `at`.

        When the pointer is inside the drag's own Area, the drag splits it. The cut
        passes through the pointer, across the direction in which the pointer has
        moved further, so a sideways drag cuts the Area into left and right parts.
        Nothing is previewed until the pointer has moved the platform's drag
        distance. When the pointer is in another Area, the drag joins that Area
        into this one, and this one keeps its View. When `drag.swap` is true, a drag
        into another Area swaps the two instead, and a drag inside its own Area
        does nothing. Anywhere else, nothing is previewed.
        """

        area_id = drag.area_id
        local = self.mapFromGlobal(at)
        own = self.frame_rect(area_id)

        if drag.swap:
            for other in self._frames:
                if other != area_id and self.frame_rect(other).contains(local):
                    result = _attempt("", None, partial(self._model.swap, area_id, other)).result

                    return SwapPreview(area_id, other, result)

            return None

        if own.contains(local):
            moved = at - drag.pressed

            if max(abs(moved.x()), abs(moved.y())) < QApplication.startDragDistance():
                return None

            if abs(moved.x()) >= abs(moved.y()):
                return self._split_preview(
                    area_id, Orientation.ROW, local.x() - own.left(), own.width()
                )

            return self._split_preview(
                area_id, Orientation.COLUMN, local.y() - own.top(), own.height()
            )

        for other in self._frames:
            if other != area_id and self.frame_rect(other).contains(local):
                result = _attempt("", None, partial(self._model.join, area_id, other)).result

                return JoinPreview(area_id, other, result)

        return None

    def _split_preview(
        self, area_id: AreaId, orientation: Orientation, offset_px: int, extent_px: int
    ) -> SplitPreview:
        """Return the preview of a cut `offset_px` into an Area that is `extent_px` long.

        The preview's result is None if either part would be too small, or if
        the model refuses the split.
        """

        at = offset_px / extent_px if extent_px > 0 else 0.0
        parts = (offset_px, extent_px - offset_px - AREA_HANDLE_WIDTH)

        try:
            split, new_id = self._model.split(area_id, orientation, at)
        except LayoutRefused:
            return SplitPreview(area_id, orientation, at, None)

        held = self._parts_hold_the_floor(split, area_id, new_id, orientation, parts)

        return SplitPreview(area_id, orientation, at, split if held else None)

    def _title_of(self, view: ViewKind) -> str:
        """Name a kind of View by its registry title, or by its tag if no entry has it."""

        entry = self._registered.get(view)

        return view if entry is None else entry.title

    def _split_operation(
        self, area_id: AreaId, orientation: Orientation, label: str
    ) -> AreaOperation:
        """Return the menu entry that splits the Area halfway across.

        The entry is unavailable if either half could not hold the Area's floor at the
        width at which that half would be drawn (`_parts_hold_the_floor`). Each half's
        size is the one that `pixel_sizes` gives for the split, which is the size that the
        split's splitter draws.
        """

        frame = self._frames[area_id]
        along = frame.width() if orientation is Orientation.ROW else frame.height()
        halves = pixel_sizes(
            (_MENU_SPLIT_AT, 1 - _MENU_SPLIT_AT), max(along - AREA_HANDLE_WIDTH, 0)
        )

        try:
            split, new_id = self._model.split(area_id, orientation, _MENU_SPLIT_AT)
        except LayoutRefused:
            return AreaOperation(label, None, None, _NOT_EXPRESSIBLE_TEXT)

        if not self._parts_hold_the_floor(split, area_id, new_id, orientation, halves):
            return AreaOperation(label, None, None, _TOO_SMALL_TO_SPLIT_TEXT)

        return AreaOperation(label, None, split, focus=new_id)

    def _parts_hold_the_floor(
        self,
        split: LayoutModel,
        area_id: AreaId,
        new_id: AreaId,
        orientation: Orientation,
        parts_px: tuple[int, ...],
    ) -> bool:
        """Return whether each part of a cut of the Area `area_id` could hold the Area's floor.

        `split` is this layout with the Area cut in two, and `new_id` names the new part.
        `parts_px` holds each part's length along the axis that the cut divides, as the cut
        leaves it. Every part would show the View that the Area shows now, so each part has
        the same need and floor as the Area. A part's floor is measured at the width at which
        the part would be drawn (`Floor.fits_in`).

        A part's length on the other axis comes from laying out `split` with `settle` at this
        widget's size, not from the Area's frame. An Area can be drawn wider than its share
        of its split because its View needs that width. Once its parts are too small for the
        View, they show the too-small notice instead and are no longer given that width. So
        a part can be narrower than the Area, and its notice may then need more lines
        (`PL-16BG`). A stacked part of a wide Area keeps the Area's width, so its notice wraps
        at that width rather than at the floor's own width (`PL-7DXG`).
        """

        tree = split.windows[MAIN_WINDOW].tree
        needs = dict(self._needs)
        floors = {each: self._floor(each) for each in self._frames}
        needs[new_id], floors[new_id] = needs[area_id], floors[area_id]
        extent = PixelSize(max(self.width(), 0), max(self.height(), 0))
        fit = settle(tree, extent, AREA_HANDLE_WIDTH, needs, floors, self._drawn - {area_id})
        laid_out = fit.apportionment.areas
        across = min(laid_out[part].across(orientation) for part in (area_id, new_id))

        for along in parts_px:
            if along < 0:
                return False

            part = (
                PixelSize(along, across)
                if orientation is Orientation.ROW
                else PixelSize(across, along)
            )

            if not floors[area_id].fits_in(part):
                return False

        return True

    def _close_operation(self, area_id: AreaId, neighbours: tuple[Neighbour, ...]) -> AreaOperation:
        """Return the Close Area entry, which gives the Area's place to a neighbor.

        The neighbor is the first one that shares a whole edge with the Area
        and can take its place.
        """

        if len(self._model.areas()) == 1:
            return AreaOperation(CLOSE_AREA_LABEL, None, None, _ONLY_AREA_TEXT)

        for neighbour in neighbours:
            if neighbour.whole_edge:
                taken = _attempt(
                    CLOSE_AREA_LABEL, None, partial(self._model.join, neighbour.area_id, area_id)
                )

                if taken.available:
                    return taken

        return AreaOperation(CLOSE_AREA_LABEL, None, None, _NOTHING_TAKES_ITS_PLACE_TEXT)

    def set_model(self, model: LayoutModel) -> None:
        """Draw `model` in place of the layout drawn now.

        Where `model` holds the same splits and the same Areas in the same
        places, only the sizes change, and every View stays where it is.
        Otherwise the splitters are built again. An Area that still shows the
        same kind keeps its View, moved into the new splitters. Any other
        View's state is saved under its Area and kind, and the View is
        deleted. Each failure notice is built again with the splitters.

        Raises:
            TypeError: `model` is not a `LayoutModel`.
            ValueError: `model` holds more than one window.
        """

        model = _drawable(model)
        self._end_before_replacing()
        same_shape = _shape(model.windows[MAIN_WINDOW].tree) == _shape(
            self._model.windows[MAIN_WINDOW].tree
        )
        kept = self._unmoved(model)
        self._model = model

        if same_shape:
            self._settle(kept)
            self._relight()
        else:
            self._build(kept)

    def show_pin(self, run_name: str | None, *, absent: bool) -> None:
        """Name the Workspace's pinned run on every Area of the runs, and say whether it is absent.

        A pinned run is absent while it is not open. The pin is kept across
        rebuilds, so an Area made by a split shows it too. An Area whose View
        shows the case is given no pin at all: its View shows the whole case
        whatever the pin, so its header names no run and no notice covers it
        (`PL-1D3Z`). See `AreaFrame.show_pin`.
        """

        if self._pin == (run_name, absent):
            return

        self._pin = (run_name, absent)
        self._show_pin_on_every_area()

    def show_run_details(self, shown: bool) -> None:
        """Say on every Area whether a halted run's failure details are open above the Areas.

        The open details take height from the Areas, so a too-small notice then
        names hiding them as a way to make room (`too_small_text`). The state is
        kept across rebuilds, so an Area made by a split states it too.
        """

        self._run_details_shown = shown

        for frame in self._frames.values():
            frame.show_run_details(shown)

    def _show_pin_on_every_area(self) -> None:
        """Write the pin into each Area's frame, as its View's scope allows (`show_pin`)."""

        run_name, absent = self._pin

        for area_id, frame in self._frames.items():
            drawn = self._views.get(area_id)

            if drawn is not None and drawn[1].scope is ViewScope.CASE:
                frame.show_pin(None, absent=False)
            else:
                frame.show_pin(run_name, absent=absent)

    def view_states(self) -> dict[AreaId, dict[ViewKind, SavedState]]:
        """Return each View's state, keyed by its Area and kind, as a Workspace keeps it.

        The result holds the state of every View drawn now. It also holds the
        kept state of each View that the user replaced with another, in an
        Area that the layout still holds. So when the user leaves a Workspace
        and comes back to it, each View shows as it was left (`PL-2KXB`).
        """

        held = {area.id for area in self._model.areas()}
        states: dict[AreaId, dict[ViewKind, SavedState]] = {}

        for (area_id, kind), state in self._saved.items():
            if area_id in held:
                states.setdefault(area_id, {})[kind] = state

        for area_id, (kind, view) in self._views.items():
            states.setdefault(area_id, {})[kind] = view.save_state()

        return states

    def load(
        self, model: LayoutModel, states: Mapping[AreaId, Mapping[ViewKind, SavedState]]
    ) -> None:
        """Draw another Workspace from `model`, and build every View again from `states`.

        No View drawn now is carried over, even where the new layout has an
        Area with the same id showing the same kind of View. Each Workspace
        keeps its Views' state separately, so switching to a Workspace and back
        shows what that Workspace held.

        Raises:
            TypeError: `model` is not a `LayoutModel`.
            ValueError: `model` holds more than one window.
        """

        model = _drawable(model)
        self._end_before_replacing()
        self._model = model
        self._saved = _flattened(states)
        # The Views are deleted with the splitters that `_build` replaces, and
        # their state is not saved.
        self._views = {}
        self._build(frozenset())

    def _build(self, kept: AbstractSet[AreaId]) -> None:
        """Build the splitters for the model and put each Area's View in its place.

        `kept` names the Areas that `settle` shrinks last when the new layout
        cannot give every Area its View's size.
        """

        previous_root = self._root
        self._previous_views = self._views
        previous_notices = self._notices
        self._views = {}
        self._notices = []
        self._frames = {}
        self._splitters = {}
        # The border under the pointer is a handle of the splitters being replaced.
        self._hovered = None
        tree = self._model.windows[MAIN_WINDOW].tree
        self._names = _area_names(tree, self._title_of)
        root = self._widget_for(tree, ())

        for area_id, (kind, view) in self._previous_views.items():
            if not any(view is kept for _, kept in self._views.values()):
                self._saved[(area_id, kind)] = view.save_state()
                widget = _widget(view)
                widget.setParent(None)
                widget.deleteLater()

        self._previous_views = {}

        for notice in previous_notices:
            notice.setParent(None)
            notice.deleteLater()

        if previous_root is not None:
            # The root is an Area's frame or a splitter, never a View, so it is
            # always deleted. Every kept View that it held has already moved.
            self._column.removeWidget(previous_root)
            previous_root.setParent(None)
            previous_root.deleteLater()

        self._column.addWidget(root)
        self._root = root

        self._show_pin_on_every_area()

        self._settle(kept)
        self._overlay.raise_()
        self.views_changed.emit()

    def _widget_for(self, node: Node, path: tuple[int, ...]) -> QWidget:
        """Build the widget that draws `node`: a frame for an Area, or a splitter for a split."""

        if isinstance(node, Area):
            chooser = ViewChooser(node, self._registered, self.choose_view)
            menu = AreaMenu(
                node.id,
                self.operations,
                self.perform,
                borders=self.borders,
                focus_border=self.focus_border,
            )
            name = self._names[node.id]
            frame = AreaFrame(
                node.id, chooser, self._content_for(node), name=name, menu=menu, drags=self
            )
            frame.body.slid.connect(self._heading_slid)
            frame.show_run_details(self._run_details_shown)
            self._frames[node.id] = frame
            drawn = self._views.get(node.id)

            if drawn is not None:
                drawn[1].name_controls(name)

            return frame

        splitter = _AreaSplitter(self, path, _QT_ORIENTATION[node.orientation])
        self._splitters[path] = splitter

        for index, child in enumerate(node.children):
            splitter.addWidget(self._widget_for(child, path + (index,)))

        # Qt keeps a handle before every child and hides the first one, so the
        # handle at `index` is the border after the child before it. That
        # child is the pane whose size the border sets, which the W3C's
        # "Window Splitter" pattern calls the primary pane and names the
        # border after. The name says which side of the pane the border lies
        # on, so a border after a pane of two Areas is not taken for the
        # border between them (`PL-XV64`).
        for index in range(1, splitter.count()):
            pane = _listed(
                [self._names[area.id].text for area in areas_in(node.children[index - 1])]
            )
            place = f"{_BORDER_PLACE_WORDS[node.orientation]} {pane}"
            name_control(
                splitter.handle(index),
                control_name(_BORDER_ACCESSIBLE_NAME, place),
                _BORDER_ACCESSIBLE_DESCRIPTION,
            )

        return splitter

    def _content_for(self, area: Area) -> QWidget:
        """Return what `area` shows under its header: its View, or a notice that says why not."""

        if area.view not in self._registered:
            offer = rename_offer_text(area.view, self._registered, self._retired)
            notice = AreaNotice(
                MISSING_VIEW_TITLE,
                missing_view_text(area.view, self._registered, self._retired),
                offer_label=offer,
            )

            if notice.offer_button is not None:
                successor = self._retired[area.view].successor
                assert successor is not None, "an offer is made only for a renamed tag"
                notice.offer_button.clicked.connect(partial(self.choose_view, area.id, successor))

            return self._notice(notice)

        kept = self._previous_views.get(area.id)

        if kept is not None and kept[0] == area.view:
            view = kept[1]
        else:
            context = ViewContext(self._requests, self._saved.get((area.id, area.view)))

            try:
                view = _checked_view(area.view, self._registered[area.view].factory(context))
            except Exception as error:
                # The failure stays in this Area, and the other Areas are still
                # built. If the error were raised out of the chooser's menu, it
                # would be lost, and the layout would be left half built.
                return self._notice(
                    AreaNotice(
                        UNBUILT_VIEW_TITLE, unbuilt_view_text(area.view, error, self._registered)
                    )
                )

        self._views[area.id] = (area.view, view)

        return _widget(view)

    def _notice(self, notice: AreaNotice) -> AreaNotice:
        self._notices.append(notice)

        return notice

    def _settle(self, kept: AbstractSet[AreaId]) -> None:
        """Decide which Areas can be given their View's size, and lay out every splitter.

        `settle` in `layout/sizing.py` makes the decision at this widget's current size, so
        the sizes drawn are the ones that `settle` worked out (`PL-K285`). Each Area's frame
        is held at the bound that `settle` gave it, so the frame is never drawn smaller than
        that bound. An Area's need is the smallest size at which its View can be drawn. An
        Area that draws its View is held at the larger of its need and its floor. An Area
        that is too small for its View is held at its floor (`_floor`), measured at the width
        at which `settle` draws the Area. In place of the View, that Area shows a statement
        of the size its View needs.

        Before this widget is shown, its size is not yet the size at which it will be drawn.
        So until the widget is shown, every Area keeps its View and is held at its need.

        When the Areas' bounds add up to a new minimum size for this widget, this method
        reports that size to the host through `minimumSizeHint`. Each Area is counted at the
        larger of its View's need and its floor (`drawn_bounds`). That is the size at which
        `settle` holds an Area that draws its View. A host that can grow, such as the
        dashboard's scrolling page, then gives this widget room for every View. A need is
        only the least room in which a View is shown, so the page grows past its window only
        where the window is too small for that (`PL-CBYS`).
        """

        if self._settling:
            return

        self._settling = True

        try:
            tree = self._model.windows[MAIN_WINDOW].tree
            needs = {area_id: self._need(area_id) for area_id in self._frames}
            self._needs = needs
            floors = {area_id: self._floor(area_id) for area_id in self._frames}
            extent = PixelSize(max(self.width(), 0), max(self.height(), 0))

            # A whole View needs fewer lines of wrapped text at the width it is
            # drawn than at its least width (`PL-744F`). So the widths are read
            # first, from a layout at this widget's width that is tall enough
            # for every need, so that no Area gives up its View for want of
            # height. Each need is then measured at its Area's width there, and
            # the Areas are laid out at this widget's size with those needs.
            # A need's width does not depend on the width it is measured at, so
            # that layout keeps the same widths wherever the height is enough.
            # Where it does not keep them, the needs at the least width stand,
            # as they did before the narrowed needs were measured.
            tall = PixelSize(
                extent.width_px,
                max(
                    extent.height_px,
                    minimum_extent(tree, AREA_HANDLE_WIDTH, drawn_bounds(needs, floors)).height_px,
                ),
            )
            width_fit = self._laid_out(tree, tall, needs, floors, kept)
            narrowed = self._narrowed(width_fit, needs)
            self._width_fit = width_fit
            self._narrowed_needs = narrowed
            fit: Fit | None = None

            if narrowed != needs:
                narrowed_floors = {
                    area_id: self._floor(area_id, width_fit.apportionment.areas[area_id].width_px)
                    for area_id in self._frames
                }
                refit = self._laid_out(tree, extent, narrowed, narrowed_floors, kept)

                if _widths(refit) == _widths(width_fit):
                    needs, floors, fit = narrowed, narrowed_floors, refit

            if fit is None:
                fit = (
                    width_fit
                    if tall == extent
                    else self._laid_out(tree, extent, needs, floors, kept)
                )

            self._floors = floors
            least = minimum_extent(tree, AREA_HANDLE_WIDTH, drawn_bounds(needs, floors))
            self._fit = fit
            self._drawn = fit.drawn
            self._legible_needs = {area_id: self._legible_need(area_id) for area_id in self._frames}
            self._header_heights = {
                area_id: self._header_height(area_id) for area_id in self._frames
            }
            held_below = {entry.area_id: entry for entry in fit.too_small}
            too_small: list[TooSmall] = []

            for area_id, frame in self._frames.items():
                bound = fit.bounds[area_id]
                frame.setMinimumSize(bound.width_px, bound.height_px)
                shown = self._views.get(area_id)
                legible = self._legible_needs[area_id]
                available = fit.apportionment.areas[area_id]
                chrome = self._header_heights[area_id]

                if shown is None:
                    frame.show_view()
                elif area_id in held_below:
                    too_small.append(held_below[area_id])
                    frame.show_too_small(
                        self._registered[shown[0]].title,
                        self._view_need(area_id),
                        border_can_enlarge=True,
                    )
                elif legible is not None and available.height_px - chrome < legible.height_px:
                    # The layout gives this Area its need, but its box cannot show
                    # the View's smallest part whole (`PL-GWTR`). The Area is not
                    # held taller. That would grow a page that scrolls, and the
                    # page could then carry another View's title out of the
                    # window (`PL-DKQ5`).
                    needed = PixelSize(legible.width_px, legible.height_px + chrome)
                    too_small.append(TooSmall(area_id, needed, available))
                    reach = largest_height(
                        tree, area_id, extent.height_px, AREA_HANDLE_WIDTH, fit.bounds
                    )
                    frame.show_too_small(
                        self._registered[shown[0]].title,
                        legible,
                        border_can_enlarge=reach >= needed.height_px,
                    )
                else:
                    frame.show_view()

            self._too_small = tuple(too_small)

            for splitter in self._splitters.values():
                self._lay_out(splitter)

            if least != self._least:
                self._least = least
                self.updateGeometry()
        finally:
            self._settling = False

    def _laid_out(
        self,
        tree: Node,
        extent: PixelSize,
        needs: Mapping[AreaId, PixelSize],
        floors: Mapping[AreaId, Floor],
        kept: AbstractSet[AreaId],
    ) -> Fit:
        """Lay out `tree` at `extent` with these needs and floors.

        Once this widget is shown, `settle` decides which Areas draw their View.
        Before that, every Area keeps its View and is held at its need, because
        the widget's size is not yet the size at which it will be drawn.
        """

        if self.isVisible():
            return settle(tree, extent, AREA_HANDLE_WIDTH, needs, floors, kept)

        held = drawn_bounds(needs, floors)
        laid_out = apportion(tree, extent, AREA_HANDLE_WIDTH, held)

        return Fit(laid_out, held, frozenset(held), ())

    def _narrowed(self, fit: Fit, needs: Mapping[AreaId, PixelSize]) -> dict[AreaId, PixelSize]:
        """Return each Area's need measured at the width that `fit` draws the Area.

        Only a whole View's need depends on that width (`_view_need`). An Area
        that `fit` draws narrower than its least width, or that is not in
        `fit`, keeps its need from `needs`.
        """

        areas = fit.apportionment.areas

        return {
            area_id: (
                self._need(area_id, areas[area_id].width_px)
                if area_id in areas and areas[area_id].width_px >= need.width_px
                else need
            )
            for area_id, need in needs.items()
        }

    def _need(self, area_id: AreaId, drawn_width_px: int | None = None) -> PixelSize:
        """Return the least size at which the Area `area_id` draws its View, header included.

        With `drawn_width_px`, a whole View's height is measured at that width
        rather than at the Area's least width (`_view_need`). An Area that
        shows a notice in place of a View needs only `_structural_minimum`, the
        smallest size that holds its header and one line of the notice.
        """

        frame = self._frames[area_id]

        if area_id not in self._views:
            return PixelSize(*_structural_minimum(frame))

        view = self._view_need(area_id, drawn_width_px)
        # The header is measured at the width the Area is drawn, or at its
        # least width, where the header's words take the most lines.
        width = view.width_px if drawn_width_px is None else max(drawn_width_px, view.width_px)

        return PixelSize(view.width_px, view.height_px + _chrome_height(frame, width))

    def _floor(self, area_id: AreaId, drawn_width_px: int | None = None) -> Floor:
        """Return the size at which the Area `area_id` is held while it is too small for its View.

        This size is the Area's floor. Its width is the width from `_structural_minimum`. Its
        height is enough for the header, the too-small notice's title and the notice's short
        statement of two sizes. Those are the size the View needs and the size the Area has.
        The notice's text is wrapped at the width at which the Area is drawn
        (`PL-Y65Q` route B, `PL-9Z74`). So the floor is defined only for a given width, and
        each caller names the width it means (`Floor.at`, `PL-16BG`). The height is never
        more than the View's need. The notice's advice sentence is shown only where the Area
        has room for it. An Area that has no View shows another notice instead, such as the
        one for an unknown View kind. That Area is held at `_structural_minimum` at every
        width.
        """

        frame = self._frames[area_id]
        width, height = _structural_minimum(frame)
        shown = self._views.get(area_id)

        if shown is None:
            return Floor.fixed(PixelSize(width, height))

        # The probe measures the short statement with the View's need given as both the
        # needed size and the available size. At its floor, the Area has less room than its
        # View needs, so this statement is as wide as the one the Area will show.
        needed = self._view_need(area_id, drawn_width_px)
        title = too_small_title(self._registered[shown[0]].title)
        statement = too_small_short_text(needed, needed)
        need_height = self._need(area_id, drawn_width_px).height_px
        probe = self._notice_probe
        measured: dict[int, int] = {}

        def height_at(drawn_width_px: int) -> int:
            if drawn_width_px not in measured:
                probe.title_label.setText(title)
                probe.body_label.setText(statement)
                notice = _chrome_height(frame, drawn_width_px) + probe.heightForWidth(
                    drawn_width_px
                )
                # An Area that has its View's need is drawn and shows no notice, so the
                # notice never raises the floor above the need.
                measured[drawn_width_px] = max(height, min(notice, need_height))

            return measured[drawn_width_px]

        return Floor(width, height_at)

    def _legible_need(self, area_id: AreaId) -> PixelSize | None:
        """Return the least size below the header at which the View in `area_id` shows whole.

        A View that declares a `legible_height` (`legible_height`) can show its
        smallest part whole only in a box at least that tall. The result is
        None where the View declares none. The size is the
        View's need widened to that box and the row the View keeps above it. An
        Area drawn shorter shows the too-small notice in place of the View,
        though the layout does not hold the Area at this size (`PL-GWTR`). The
        result is None for an Area with no View too. The row is measured at the
        width it is drawn (`_heading_width`, `PL-WV2L`).
        """

        shown = self._views.get(area_id)

        if shown is None:
            return None

        height = legible_height(_widget(shown[1]))

        if height is None:
            return None

        frame = self._frames[area_id]
        need = self._view_need(area_id)
        width = _heading_width(frame, self._drawn_width(area_id))
        row = 0 if frame.pinned_row is None else _row_height(frame.pinned_row, width)

        return PixelSize(need.width_px, max(need.height_px, row + height))

    def _drawn_width(self, area_id: AreaId) -> int:
        """Return how wide the last settle draws the Area `area_id`, in pixels.

        A row that wraps is measured at this width, as `_floor` and `_narrowed`
        measure theirs, and not at the width the frame had before a resize
        reached the splitters.
        """

        drawn = None if self._fit is None else self._fit.apportionment.areas.get(area_id)

        return self._frames[area_id].width() if drawn is None else drawn.width_px

    def _header_height(self, area_id: AreaId) -> int:
        """Return how tall the Area's header and the rule under it are drawn, in pixels.

        The header is measured at the width it is drawn (`_heading_width`).
        """

        frame = self._frames[area_id]

        return _chrome_height(frame, _heading_width(frame, self._drawn_width(area_id)))

    def _view_need(self, area_id: AreaId, drawn_width_px: int | None = None) -> PixelSize:
        """Return the least size at which the View in `area_id` is shown, below the Area's header.

        Its height is the minimum height that the View's registry entry
        declares (`app/view_registry.py`). An Area with that height shows its
        View, and the user scrolls the View up and down where its content is
        taller than the Area (`ViewScroll`). Where the entry carries `whole`,
        the height is instead the larger of that minimum and the least height
        of the View's content, so the View never scrolls up and down
        (`PL-D5J4`). That height counts every line of a label that wraps, as
        `ViewScroll` does when it sizes the View, at the Area's least width,
        where a wrapped label takes the most lines. With `drawn_width_px`, it is
        measured at that width instead, where the width is at least the least
        width. A whole View never scrolls up and down, so its Area shows no
        scroll bar, and the View is drawn as wide as its Area. `_settle` passes
        the width that its first layout drew the Area, so the need depends only
        on this widget's size and not on the last layout. Its width is the
        larger of the declared minimum width and the least width Qt would hold
        the View's widget to, with room beside the View for the scroll bar. So
        a View is never scrolled sideways, and a row of controls is never cut
        off at the Area's edge.
        """

        kind, view = self._views[area_id]
        entry = self._registered[kind]
        declared = entry.minimum
        widget = _widget(view)
        content_width, _ = _least_size(widget)
        scroll = self._frames[area_id].view_scroll
        assert scroll is not None, "an Area that holds a View holds it in a scroll box"
        height = declared.height_px

        if entry.whole:
            least_width = max(declared.width_px, content_width)
            # The room a scroll bar would take is left out of the drawn width.
            # Measured at the full width, a View one line taller than the
            # measure, as when Qt shows the bar before the View is fitted,
            # loses that room to the bar, wraps one line more and stays
            # scrolled (`PL-744F`).
            room_width = 0 if drawn_width_px is None else drawn_width_px - scroll.bar_width()
            measured_width = max(least_width, room_width)
            height = max(height, _least_height_at(widget, measured_width))

        return PixelSize(max(declared.width_px, content_width + scroll.bar_width()), height)

    def _lay_out(self, splitter: _AreaSplitter) -> None:
        """Give `splitter`'s children the sizes that the last settle worked out for its split."""

        if self._splitters.get(splitter.path) is not splitter:
            # The last rebuild replaced this splitter, and it is being resized
            # while it waits to be deleted.
            return

        sizes = None if self._fit is None else self._fit.apportionment.splits.get(splitter.path)

        if sizes is None:
            # The splitters are being built and nothing is settled yet.
            split = self._model.split_at(splitter.path)
            available = _drawable_px(splitter)
            sizes = pixel_sizes(split.sizes, max(available, len(split.sizes)))

        splitter.setSizes(list(sizes))

    def border_pressed(self, handle: _AreaHandle, offset_px: int, *, alone: bool) -> None:
        """Start a drag of the border that `handle` draws, pressed `offset_px` into its width.

        The drag keeps the layout it started from, so every move is worked
        out from that layout and Escape can return to it. When `alone` is
        true, the user held Shift, and only this border moves, not the rest
        of its line (`LayoutModel.resize`).
        """

        self._drag = _BorderDrag(self._handle_of(handle), alone, self._model, offset_px)
        # A drag ends any keyboard resize, so Escape after the drag cannot go
        # back past it to the layout drawn when the border took the focus.
        self._keyed = None
        self._relight()

    def border_moved(self, handle: _AreaHandle, at: QPoint) -> None:
        """Move the dragged border toward the screen position `at`, and lay the Areas out again.

        `PL-RQT1` Q3 decided this behavior. The Areas follow the pointer live. The
        border goes no further than the place where an Area beside a moved
        line reaches the least size it can be drawn at. Past that place the
        border stops and its line turns WARNING. A move the model refuses
        stops the same way. A move that arrives when no border drag is in
        progress changes nothing.
        """

        drag = self._drag

        if not isinstance(drag, _BorderDrag):
            return

        reach = self._position_at(handle, drag, at)

        if reach is None:
            return

        # The border's line turns WARNING in two cases (`PL-XX18`). In the first, the model
        # or `_fit_check` stops the border. In the second, the pointer is past the farthest place
        # at which the border can be drawn. A drag into an Area held at its need is the
        # second case. The border does not move, so `_farthest` alone would not report that
        # the border stopped.
        moved, stopped = self._farthest(drag, reach.position)
        self._drag = replace(drag, stopped=stopped or reach.stopped)
        self._resized(moved)

    def border_released(self) -> None:
        """End the border drag where it is."""

        if isinstance(self._drag, _BorderDrag):
            self._drag = None
            self._relight()

    def border_cancelled(self) -> None:
        """End the border drag and return to the layout it started from, as Escape does."""

        drag = self._drag

        if not isinstance(drag, _BorderDrag):
            return

        self._drag = None
        self._resized(drag.start)

    def border_focused(self, handle: _AreaHandle) -> None:
        """Start a keyboard resize of the border that `handle` draws, from the layout drawn now.

        Escape returns the layout to the one drawn now, as Escape does during
        a drag (`border_restored`).
        """

        self._keyed = _KeyedBorder(self._handle_of(handle), self._model)
        self._relight()

    def border_unfocused(self, handle: _AreaHandle) -> None:
        """End the keyboard resize of the border that `handle` draws, and leave the layout as is."""

        keyed = self._keyed

        if keyed is not None and keyed.handle == self._handle_of(handle):
            self._keyed = None
            self._relight()

    def border_stepped(self, handle: _AreaHandle, steps: int, *, alone: bool) -> None:
        """Move the border that `handle` draws by `steps` keyboard steps, and lay out the Areas.

        A step is `AREA_KEYBOARD_STEP` pixels. A negative count moves the border
        left or up. The border stops where a drag would stop. That is where an
        Area beside a moved line reaches its minimum drawable size, or where the
        model refuses the move. The border's line is then drawn in WARNING. When
        `alone` is true, the user held Shift. Then only this border moves, not
        the rest of its line, as in a drag with Shift.
        """

        address = self._handle_of(handle)
        keyed = self._keyed

        if keyed is None or keyed.handle != address:
            keyed = _KeyedBorder(address, self._model)

        self._keyed = keyed = replace(keyed, alone=alone)
        # A keyboard step starts from where the border is drawn, as a drag does.
        # The drawn border can differ from the model's position while an Area is
        # held wider than its share so that its View fits. A step from the model's
        # position would then move nothing on screen until it caught up with the
        # drawn border (`PL-4L8B`). `_drawn_position` turns the step's pixels into a
        # fraction of the window, as it does for a drag's pointer (`PL-97WX`).
        drawn = sum(handle.owner.sizes()[: address.index + 1])
        reached = self._drawn_position(
            handle.owner, self._model, address, drawn + steps * AREA_KEYBOARD_STEP
        )

        if reached is None:
            return

        if not reached.moves:
            # The border is already as far as it can be drawn that way, because
            # an Area beside it is held at its need. So it stops, and nothing in
            # the layout changes.
            self._keyed = replace(keyed, stopped=reached.stopped)
            self._relight()

            return

        step = _BorderDrag(address, alone, self._model, 0)
        moved, stopped = self._farthest(step, reached.position)
        self._keyed = replace(keyed, stopped=stopped or reached.stopped)
        self._resized(moved)

    def border_restored(self, handle: _AreaHandle) -> None:
        """Return the layout to the one drawn when the border that `handle` draws took the focus."""

        keyed = self._keyed

        if keyed is None or keyed.handle != self._handle_of(handle):
            return

        self._keyed = _KeyedBorder(keyed.handle, keyed.start)
        self._resized(keyed.start)

    def _resized(self, moved: LayoutModel) -> None:
        """Give the splitters the sizes in `moved`, and emit `layout_changed` if `moved` is new.

        A drag changes only sizes, so the splitters are kept and set again
        rather than rebuilt.
        """

        changed = moved != self._model
        self._model = moved
        self._settle(self._drawn)
        self._relight()

        if changed:
            self.layout_changed.emit(moved)

    def _handle_of(self, handle: _AreaHandle) -> Handle:
        """Return the model's address of the border that `handle` draws.

        Qt numbers a splitter's handles from 1, and each handle sits before the
        child of the same index. `Handle.index` counts the gaps between the
        children from 0.
        """

        splitter = handle.owner
        index = next(
            index for index in range(1, splitter.count()) if splitter.handle(index) is handle
        )

        return Handle(MAIN_WINDOW, splitter.path, index - 1)

    def _position_at(
        self, handle: _AreaHandle, drag: _BorderDrag, at: QPoint
    ) -> _BorderReach | None:
        """Return where in the window the dragged border lies with the pointer at screen point `at`.

        The splitter places a handle's leading edge after the children before it
        and after the handles between those children. So the border is to be drawn
        at that edge's offset minus the width of those handles. `_drawn_position`
        turns that offset into a place in the window. Where the border is already
        drawn at the pointer, or as near to it as it can be drawn, the result is
        where the drag started. The result is None when the split has no pixels to
        share.
        """

        splitter = handle.owner
        index = drag.handle.index + 1
        local = splitter.mapFromGlobal(at)
        horizontal = splitter.orientation() == Qt.Orientation.Horizontal
        edge = (local.x() if horizontal else local.y()) - drag.offset_px
        offset = edge - splitter.handleWidth() * (index - 1)
        return self._drawn_position(splitter, drag.start, drag.handle, offset)

    def _drawn_position(
        self, splitter: _AreaSplitter, start: LayoutModel, address: Handle, offset_px: int
    ) -> _BorderReach | None:
        """Return where in the window `address` lies once it is drawn `offset_px` along its split.

        `offset_px` counts the pixels of the children before the border. `border_share`
        turns it into a share of the split, using the sizes that the splitter draws. Those
        sizes hold a child at its bound wherever its fraction would make it smaller than
        that bound (`PL-97WX`). The split's span in the model then turns the share into a
        fraction of the window. A drag and a keyboard step both move a border through this
        one mapping.

        The result contains three things: the position, whether the border moves from where
        `start` draws it, and whether the border is stopped short of `offset_px`. The border
        does not move when it is already drawn at `offset_px`, or as near to it as it can
        be drawn. The position is then the one in `start`. So a press, or a nudge toward an
        Area held at its need, changes no fraction.

        In two cases Qt draws each child at its least size, whatever the fractions say. The
        first case is where the split's children need more pixels than the split has
        (`border_range`). The second case is where an enclosing split is too small for its
        children. Qt then draws this split at a length other than the one that the
        apportionment gave it. In both cases the border does not move at all. So a press or
        a drag in a window smaller than the Areas' floors leaves the stored fractions as
        they were (`PL-MH5T`). In both cases the border is also reported as stopped
        wherever `offset_px` is not where Qt draws it.

        The result is None when the split has no pixels to share.
        """

        fit = self._fit
        drawn = None if fit is None else fit.apportionment.splits.get(splitter.path)

        if fit is None or drawn is None or sum(drawn) <= 0:
            return None

        split = start.split_at(splitter.path)
        bounds = tuple(
            minimum_extent(child, AREA_HANDLE_WIDTH, fit.bounds).along(split.orientation)
            for child in split.children
        )
        limits = border_range(split.sizes, address.index, bounds, sum(drawn))

        # Where an enclosing split is too small for its children, Qt draws this split at a
        # length other than the one that the apportionment gave it. The enclosing split
        # takes the missing pixels from its largest child first. Each Area's frame is still
        # held at its least size, so the frames overlap, and no frame moves when the
        # fractions change.
        if limits is None or _drawable_px(splitter) != sum(drawn):
            # The handle is drawn where Qt's own layout of the split put it.
            here = sum(splitter.sizes()[: address.index + 1])

            return _BorderReach(start.position(address), False, offset_px != here)

        stopped = not limits[0] <= offset_px <= limits[1]
        share = border_share(split.sizes, address.index, bounds, sum(drawn), offset_px)

        if share is None:
            return _BorderReach(start.position(address), False, stopped)

        low, high = start.span(address)

        return _BorderReach(low + (high - low) * share, True, stopped)

    def _farthest(self, drag: _BorderDrag, position: float) -> tuple[LayoutModel, bool]:
        """Return the layout with the border as near `position` as it goes, and whether it stopped.

        The border moves to `position` when the model allows it and every
        Area still fits (`_fit_check`). Otherwise the place where it stops lies
        between where the drag started and `position`, and is found by
        halving that interval `_BORDER_BISECTIONS` times. Every candidate is
        worked out from the layout the drag started from, so a drag's result
        depends only on where the pointer is, not on the path it took.
        """

        fits = self._fit_check(drag.start)

        def attempt(at: float) -> LayoutModel | None:
            try:
                moved = drag.start.resize(drag.handle, at, alone=drag.alone)
            except LayoutRefused:
                return None

            return moved if fits(moved) else None

        reached = attempt(position)

        if reached is not None:
            return reached, False

        near, far = drag.start.position(drag.handle), position
        best = drag.start

        for _ in range(_BORDER_BISECTIONS):
            middle = (near + far) / 2
            candidate = attempt(middle)

            if candidate is None:
                far = middle
            else:
                near, best = middle, candidate

        return best, True

    def _fit_check(self, start: LayoutModel) -> Callable[[LayoutModel], bool]:
        """Return a check of whether each Area of a layout moved from `start` is drawn large enough.

        The check returns True when no Area of the moved layout would be drawn smaller
        than its least size. Each Area's size is read from `apportion`, which lays out the
        splitters, at this widget's size. So the handles of every split are counted, nested
        ones included, and so is a neighbor that is held wider than its share (`PL-501T`).
        Every other Area is held at the bound it was given when the Areas were last settled
        (`Fit.bounds`), as the splitters hold it. The Area being measured is given no bound
        of its own. If it were, `apportion` would hold it at its least size whatever its
        fraction, and the stored border would no longer match the drawn one. So the
        size measured is the one that the Area's fraction gives it, and the drag stops
        where that size reaches the least size.

        For an Area that draws its View, the least size is its bound (`Fit.bounds`). For an
        Area that is too small for its View, the least size is its floor, measured at the
        width that the drag would give the Area (`Floor.at`). Such an Area shows a notice
        in place of its View, and a narrower Area needs a taller floor to fit that notice.
        So a drag stops before it would leave an Area's notice too little room (`PL-16BG`).

        Some Areas are already smaller than their least size when the drag starts, because
        the window is small. Such an Area may stay as it was, but it may not shrink further.

        Every layout given to one check is compared with the same `start`, at the same
        widget size and with the same bounds and floors. So the check lays out each Area's
        size in `start`, and finds its least size at that width, the first time a layout
        needs them. It reads them again for every later layout (`PL-3YND`). For one pointer
        move, a stopped drag gives its check as many as `_BORDER_BISECTIONS` + 1 layouts.
        `_farthest` makes a new check for each pointer move and each keyboard step, because
        a settle between two moves can change the bounds and the floors, and so the sizes
        in `start`.
        """

        fit = self._fit
        assert fit is not None, "every build settles the Areas"
        extent = PixelSize(max(self.width(), 0), max(self.height(), 0))
        # Each Area's size in `start` and its least size at that width, laid out
        # the first time a layout given to `fits` needs them.
        started: dict[AreaId, tuple[tuple[int, int], tuple[int, int]]] = {}

        def drawn(model: LayoutModel, area_id: AreaId) -> tuple[int, int]:
            bounds = dict(fit.bounds)
            bounds[area_id] = PixelSize(0, 0)
            tree = model.windows[MAIN_WINDOW].tree
            size = apportion(tree, extent, AREA_HANDLE_WIDTH, bounds).areas[area_id]

            return size.width_px, size.height_px

        def least(area_id: AreaId, width_px: int) -> tuple[int, int]:
            bound = (
                fit.bounds[area_id] if area_id in fit.drawn else self._floors[area_id].at(width_px)
            )

            return bound.width_px, bound.height_px

        def fits(moved: LayoutModel) -> bool:
            for area in moved.areas():
                now = drawn(moved, area.id)
                least_now = least(area.id, now[0])

                if area.id not in started:
                    then = drawn(start, area.id)
                    started[area.id] = (then, least(area.id, then[0]))

                then, least_then = started[area.id]

                for axis in (0, 1):
                    # An Area that held its least size at the start must still hold it. One
                    # that did not may stay as it was.
                    held = then[axis] >= least_then[axis]
                    allowed = least_now[axis] if held else min(least_now[axis], then[axis])

                    if now[axis] < allowed:
                        return False

            return True

        return fits

    def _hover(self, handle: _AreaHandle | None) -> None:
        """Highlight the handles that a drag of `handle` would move.

        When the pointer has left the handles, `handle` is None and no handle is highlighted.
        """

        self._hovered = handle
        self._relight()

    def _relight(self) -> None:
        """Highlight every handle that a drag moves or would move, and no others.

        During a drag, these are the handles that the drag moves. With Shift,
        that is the dragged handle alone. Without Shift, it is the dragged
        handle's whole line, read from the layout at the start of the drag.
        While the drag is stopped at a minimum size, they are drawn in WARNING.
        With no drag, a border that has the keyboard focus is highlighted in the
        same way. After a step with Shift, it is highlighted alone. Otherwise its
        whole line is highlighted. With neither a drag nor a focused border, the
        highlighted handles are those on the line of the handle under the pointer.
        """

        members: tuple[Handle, ...] = ()
        warning = False
        drag = self._drag
        keyed = self._keyed
        hovered = self._hovered

        if isinstance(drag, _BorderDrag):
            members = (drag.handle,) if drag.alone else drag.start.borders(drag.handle)
            warning = drag.stopped
        elif keyed is not None:
            members = (keyed.handle,) if keyed.alone else self._model.borders(keyed.handle)
            warning = keyed.stopped
        elif hovered is not None and self._splitters.get(hovered.owner.path) is hovered.owner:
            members = self._model.borders(self._handle_of(hovered))

        lit = [self._splitters[member.path].handle(member.index + 1) for member in members]

        for splitter in self._splitters.values():
            for index in range(1, splitter.count()):
                handle = splitter.handle(index)

                if isinstance(handle, _AreaHandle):
                    shown = any(handle is member for member in lit)
                    handle.set_lit(shown, warning=shown and warning)


# What the View chooser does, which a screen reader reads after its name
# (`name_control`).
_VIEW_CHOOSER_HINT: Final = "Choose the View this Area shows"

# The mark that Qt ends a cut word with (`QFontMetrics.elidedText`), which
# `wrapped_lines` draws.
_ELLIPSIS: Final = "\N{HORIZONTAL ELLIPSIS}"


class ViewChooser(QToolButton):
    """The first control in an Area's header. It names the Area's View and lists every View.

    `PL-RBXL` decided its design. It is a flat menu button rather than a combo box,
    because this interface uses combo boxes for settings, and choosing a View
    changes no run. It shows the Area's View by its registry title, or by the
    saved tag if the registry does not hold that kind. Its menu lists every kind
    in `registered`, in registry order, by title, with the current kind
    checked. Nothing in the menu marks the kinds that must stay reachable. The
    registry keeps those kinds, so the menu needs no warning about them.
    Choosing an entry calls `choose`. The menu opens on a click, or on Space
    while the button has the keyboard focus, and the button is in the tab
    order. While the button has the keyboard focus, the Menu key and Shift+F10
    open the Area menu instead, as a right-click on the header does (`PL-R5G4`).

    Where the header gives the chooser less width than its title takes on one
    line, the title wraps between words, and the chooser grows taller for the
    lines (`PL-BQB6`). The chooser then paints the title itself, with each
    line at the left, because the style would center each line on its own.
    Microsoft's "Typography in Windows", read 2026-11-28, says to "Align left
    by default". A word wider than the chooser ends in an ellipsis
    (`wrapped_lines`). Where even the ellipsis has no room beside the menu
    arrow, the arrow gives way to the title, and then the space before the
    title does. So the chooser names its View down to the width at which no
    line of the header can be drawn (`title_lines`).

    Args:
        area: The Area whose header holds this chooser.
        registered: The View kinds the menu lists.
        choose: Called with the Area's id and the kind the user chose.
    """

    def __init__(
        self,
        area: Area,
        registered: Mapping[str, RegisteredView],
        choose: Callable[[AreaId, ViewKind], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("viewChooser")
        current = registered.get(area.view)
        self.setText(area.view if current is None else current.title)
        # The Area names the chooser once it is built (`AreaFrame._name_area`).
        name_control(self, self.text(), _VIEW_CHOOSER_HINT)
        self.setStyleSheet(view_chooser_stylesheet())
        self.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        # A tool button's height is fixed by default. This one grows taller
        # for each line its title wraps onto (`heightForWidth`).
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        font = QFont(self.font())
        font.setPixelSize(METRIC_NAME_SIZE)
        self.setFont(font)

        menu = QMenu(self)
        menu.setStyleSheet(menu_stylesheet())

        for kind, entry in registered.items():
            action = menu.addAction(entry.title)
            action.setCheckable(True)
            action.setChecked(kind == area.view)
            action.triggered.connect(partial(choose, area.id, ViewKind(kind)))

        self.setMenu(menu)

    def _words_width(self, width: int) -> int:
        """Return how wide the title can be beside the arrow in a chooser `width` px wide."""

        return width - (2 * CONTROL_BORDER_WIDTH + VIEW_CHOOSER_PADDING_LEFT + MENU_ARROW_ROOM)

    def _title_place(self, width: int) -> tuple[int, list[str], bool]:
        """Return where the title starts, its lines and whether the arrow is drawn, at `width` px.

        The start is in the chooser's pixels. The title has the room beside
        the arrow where that room shows at least the title's first letter.
        Otherwise the arrow gives way, and then the space before the title,
        because an arrow beside no name says nothing about the View.
        """

        start = CONTROL_BORDER_WIDTH + VIEW_CHOOSER_PADDING_LEFT
        places = (
            (start, self._words_width(width), True),
            (start, width - start - CONTROL_BORDER_WIDTH, False),
            (CONTROL_BORDER_WIDTH, width - 2 * CONTROL_BORDER_WIDTH, False),
        )
        laid = [
            (left, wrapped_lines(self.text(), self.font(), room), arrow)
            for left, room, arrow in places
        ]
        named = [place for place in laid if place[1] and place[1][0] != _ELLIPSIS]

        return next(iter(named), next((place for place in laid if place[1]), laid[-1]))

    def title_lines(self) -> list[str]:
        """Return the lines of the title that the chooser draws at its width now.

        The result is empty where the chooser is too narrow for even an
        ellipsis, so it draws no part of its title.
        """

        return self._title_place(self.width())[1]

    def hasHeightForWidth(self) -> bool:  # Qt spells this in camelCase.
        return True

    def heightForWidth(self, width: int) -> int:  # Qt spells this in camelCase.
        hint = self.sizeHint()

        if width >= hint.width():
            return hint.height()

        extra = max(len(self._title_place(width)[1]) - 1, 0)

        return hint.height() + extra * self.fontMetrics().lineSpacing()

    def paintEvent(self, event: QPaintEvent) -> None:  # Qt spells this in camelCase.
        start, lines, arrow = self._title_place(self.width())

        # Where the title fits on one line beside the arrow, the style draws
        # it, centered as it is at the chooser's full width. So the title does
        # not move as the chooser narrows, until it wraps.
        if arrow and lines == [self.text()]:
            super().paintEvent(event)
            return

        # The style draws the chooser's surface, edge and arrow, and this
        # draws the title's lines from the left of the space for them.
        painter = QStylePainter(self)
        option = QStyleOptionToolButton()
        self.initStyleOption(option)
        option.text = ""

        if not arrow:
            option.features &= ~QStyleOptionToolButton.ToolButtonFeature.HasMenu

        painter.drawComplexControl(QStyle.ComplexControl.CC_ToolButton, option)
        inset = CONTROL_BORDER_WIDTH + VIEW_CHOOSER_PADDING_Y
        words = QRect(start, inset, self.width() - start, self.height() - 2 * inset)
        self.style().drawItemText(
            painter,
            words,
            (Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter).value,
            self.palette(),
            self.isEnabled(),
            "\n".join(lines),
            QPalette.ColorRole.ButtonText,
        )

    def keyPressEvent(self, event: QKeyEvent) -> None:
        shift = event.modifiers() & Qt.KeyboardModifier.ShiftModifier

        if event.key() == Qt.Key.Key_F10 and shift:
            # The header opens the Area menu when it receives a context menu event,
            # and this button passes that event on to it. Qt sends such an event for
            # the Menu key by itself. For Shift+F10 it does not, so this code sends one.
            at = self.rect().bottomLeft()
            keyboard = QContextMenuEvent.Reason.Keyboard
            QApplication.sendEvent(self, QContextMenuEvent(keyboard, at, self.mapToGlobal(at)))
        else:
            super().keyPressEvent(event)


class AreaMenu(QMenu):
    """The menu of layout operations on one Area, opened from the Area's header.

    `PL-2KXB` builds its entries. It holds the two splits, a "Join with" submenu, a
    "Swap with" submenu and Close Area. It works out its entries each time it
    opens, from the layout drawn at that moment. An unavailable entry is still
    shown, but disabled, with the reason as its tooltip. So the user sees an
    operation that the layout cannot make, rather than not finding it at all.

    **The header carries no button for it** (`PL-R5G4`; project owner,
    2026-10-19, ratified, over a button in every header). Blender opens its
    Area operations from a right-click on the header or a border, and its
    headers carry no such button (Blender Manual: "Regions", section
    "Header"; "Areas", section "Area Options"; read 2026-10-19). So a
    right-click anywhere on the header opens this menu. The Menu key and
    Shift+F10 open it while the header's View chooser has the keyboard focus,
    so a keyboard user still reaches every entry (`PL-M352`).

    A "Resize" submenu sits before Close Area. It lists each border of the
    Area. Choosing a border gives it the keyboard focus, so that the arrow keys
    move it (`PL-M352`). An Area that is alone in the window has no border, so
    its menu shows the submenu as unavailable, with the reason.

    Args:
        area_id: The Area whose header opens this menu.
        operations: Returns the Area's entries, as `AreaLayout.operations` does.
        perform: Draws the layout that an available entry produces.
        borders: Returns the Area's borders, as `AreaLayout.borders` does. By
            default the Area has none.
        focus_border: Gives a border the keyboard focus, as
            `AreaLayout.focus_border` does.
    """

    def __init__(
        self,
        area_id: AreaId,
        operations: Callable[[AreaId], tuple[AreaOperation, ...]],
        perform: Callable[[AreaOperation], None],
        parent: QWidget | None = None,
        *,
        borders: Callable[[AreaId], tuple[AreaBorder, ...]] = lambda _: (),
        focus_border: Callable[[Handle], None] = lambda _: None,
    ) -> None:
        super().__init__(AREA_MENU_LABEL, parent)
        self.setObjectName("areaMenu")
        self.area_id = area_id
        self._operations = operations
        self._perform = perform
        self._borders = borders
        self._focus_border = focus_border
        self.setAccessibleDescription("Split, join, swap, resize or close this Area")
        self.setStyleSheet(menu_stylesheet())
        self.setToolTipsVisible(True)
        self.aboutToShow.connect(self.fill)

    def fill(self) -> None:
        """Write the menu's entries from the layout drawn now."""

        # `QMenu.clear` keeps each submenu as a child of the menu, so the
        # submenus built when the menu last opened are deleted here.
        for old in self.findChildren(QMenu, options=Qt.FindChildOption.FindDirectChildrenOnly):
            old.deleteLater()

        self.clear()
        submenus: dict[str, QMenu] = {}

        for operation in self._operations(self.area_id):
            holder: QMenu = self

            if operation.label == CLOSE_AREA_LABEL and operation.group is None:
                self._add_resize()

            if operation.group is not None:
                if operation.group not in submenus:
                    submenu = self.addMenu(operation.group)
                    submenu.setStyleSheet(menu_stylesheet())
                    submenu.setToolTipsVisible(True)
                    submenus[operation.group] = submenu

                holder = submenus[operation.group]

            action = holder.addAction(operation.label)
            action.setEnabled(operation.available)
            action.setToolTip(operation.refusal)
            action.triggered.connect(partial(self._perform, operation))

        for group in (JOIN_WITH_LABEL, SWAP_WITH_LABEL):
            if group not in submenus:
                # When there is no Area to join with or to swap with, the
                # submenu is still shown, disabled, rather than left out.
                empty = self.addMenu(group)
                empty.setEnabled(False)
                empty.menuAction().setToolTip(_ONLY_AREA_TEXT)

    def _add_resize(self) -> None:
        """Add the "Resize" submenu: one entry per border, or the submenu shown unavailable."""

        submenu = self.addMenu(RESIZE_LABEL)
        submenu.setStyleSheet(menu_stylesheet())
        borders = self._borders(self.area_id)

        if not borders:
            submenu.setEnabled(False)
            submenu.menuAction().setToolTip(_ONLY_AREA_TEXT)

        for border in borders:
            action = submenu.addAction(border.label)
            action.triggered.connect(partial(self._focus_border, border.handle))


class AreaFrame(QFrame):
    """Draws one Area as a header, a rule, and its View or a notice filling the rest.

    The header is one row of text, as tall as the chooser it holds. It sits on
    the panel surface, with a 1px `GRIDLINE` rule under it, and `PL-MS34`
    decided this design. The chooser is the header's first control, and empty
    stretching space follows it. While the Workspace is pinned to a run, the
    run's name follows the chooser, because `docs/INTERFACE.md` § "Naming the
    run in a comparison" asks a View to name its run while it is pinned to one
    (`PL-7Z84`). The header never gets shorter than that row. Where the Area,
    or its part in view, is narrower than the row, the run's name moves under
    the chooser, and the words of each wrap between words, so neither is cut
    at the Area's edge (`PL-BQB6`). A right-click anywhere on the header opens
    the Area menu, as a right-click on a header does in Blender (`PL-R5G4`).

    **An Area of a Workspace whose pinned run is not open shows a notice in
    place of its View** (`PL-WV9K` Q6). The View is hidden, not deleted, and
    no other run is shown in its place. When the Area is also too small for its
    View, this notice is shown rather than the too-small one.

    **The header and the View's pinned row stay in view while the page scrolls
    the Area** (`PL-DKQ5`). Together with the rule between them they are the
    heading of a `PinnedHeadingSection` that holds the rest of the Area. While
    the dashboard's page carries the Area's top above the window's edge, they
    stand at the top of the Area's part in view, over the top of the View. While
    the page is scrolled sideways, they span only the part in view, and their
    lines wrap at its right edge (`PL-BQB6`). So the View's name, the pinned
    run and the View's units are on screen, whole, wherever any of the View is.

    **A View sits in a scroll box of its own** (`PL-CBYS`). The box is a
    `ViewScroll`. Where the Area is shorter than the View's content, the
    user scrolls the View inside the Area, and the page does not grow. A
    notice is not put in a scroll box.

    **An Area too small for its View shows a notice in its place** (`PL-K285`,
    `PL-DB5G` Q3). The View is hidden, not deleted, so it keeps its state. It
    is shown again once the Area is large enough for it. The View's pinned row
    stays over the notice wherever the Area has room for both (`_restate`,
    `PL-4XNT`). The notice states the size the View needs and the size the
    Area has below its header. The notice is updated whenever the Area is
    resized, so a user who drags a border sees it disappear as soon as the
    Area is large enough. It shows no value from any run. The same notice is
    shown where the layout gives the Area its need but its box is shorter than
    the View's legible height, in which a scroll would show the View's
    smallest part cut (`legible_height`, `PL-GWTR`). Where no border can give
    the Area that height, as in a page that scrolls, the notice says to make
    the window taller.

    Attributes:
        area_id: The Area this frame draws.
        header: The header row.
        chooser: The View chooser in the header.
        menu: The Area menu that a right-click on the header opens, or None
            where the caller gave none.
        content: The View or the notice under the header.
        view_scroll: The scroll box that holds the View, or None where `content`
            is a notice.
        pinned_row: The row that the View keeps above its scroll box, or None
            where the View declares none (`pinned_row`).
        chrome: The header, the rule under it and the pinned row, which stay
            at the top of the Area's part in view.
        body: The section whose heading is `chrome`, and which holds the View
            or a notice.
        too_small_notice: The notice shown in place of the View while the
            Area is too small for it, or None if the Area has never been too
            small.
        pin_label: The pinned run's name in the header, hidden while the
            Workspace pins no run.
        absent_notice: The notice shown in place of the View while the
            pinned run is not open, or None if that has never happened.
    """

    def __init__(
        self,
        area_id: AreaId,
        chooser: ViewChooser,
        content: QWidget,
        parent: QWidget | None = None,
        *,
        name: AreaName,
        menu: AreaMenu | None = None,
        drags: AreaLayout | None = None,
    ) -> None:
        super().__init__(parent)
        self.area_id = area_id
        self.chooser = chooser
        self.menu = menu
        self.content = content

        self.header = QWidget()
        self.header.setObjectName("areaHeader")
        self.header.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.header.setStyleSheet(panel_stylesheet(self.header.objectName()))
        # The header asks for no width. An Area needs only its View's minimum
        # width, so a narrow Area wraps the header's words rather than being
        # held wider than its View needs. The header grows taller for each
        # line it wraps onto (`PL-BQB6`).
        self.header.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        row = FlowLayout(horizontal_spacing=VIEW_HEADING_SPACING, vertical_spacing=0)
        row.setContentsMargins(_HEADER_MARGIN_PX, 0, _HEADER_MARGIN_PX, 0)
        self.header.setLayout(row)
        row.addWidget(chooser)
        self.pin_label = wrapping_label("", color=INK, size_px=METRIC_NAME_SIZE)
        self.pin_label.hide()
        row.addWidget(self.pin_label)
        # The run's name stands level with the chooser's title while the two
        # share a line.
        row.setAlignment(self.pin_label, Qt.AlignmentFlag.AlignVCenter)

        if menu is not None:
            menu.setParent(self, menu.windowFlags())
            self.header.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            self.header.customContextMenuRequested.connect(self._open_menu)

        rule = QFrame()
        rule.setFrameShape(QFrame.Shape.HLine)
        rule.setFixedHeight(_HEADER_RULE_PX)
        rule.setStyleSheet(foreground_stylesheet(GRIDLINE))

        # The header, the rule and the View's pinned row are the heading of a
        # section that holds the rest. While the page carries the Area's top
        # out of the window, they stand at the top of the Area's part in view,
        # so no value of the View is seen without them (`PL-DKQ5`).
        self.chrome = QWidget()
        chrome_rows = QVBoxLayout(self.chrome)
        chrome_rows.setContentsMargins(0, 0, 0, 0)
        chrome_rows.setSpacing(0)
        chrome_rows.addWidget(self.header)
        chrome_rows.addWidget(rule)
        self.body = PinnedHeadingSection(
            self.chrome, _AREA_CHROME_NAME, slides_left=True, surface_at_home=False
        )
        self._column = self.body.column
        # A sideways scroll changes how much of the Area is in view, so the
        # notices are placed in that part again (`_restate`, `PL-WV2L`).
        self.body.slid.connect(self._restate)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self.body)
        self.view_scroll = None if isinstance(content, AreaNotice) else ViewScroll(content)
        # A row that the View must keep on screen wherever any of the View is,
        # such as the wash-in plot's statement that it is modeled, sits above the
        # scroll box rather than in it (`PL-26BZ`).
        self.pinned_row = None if self.view_scroll is None else pinned_row(content)

        if self.pinned_row is not None:
            chrome_rows.addWidget(self.pinned_row)
            self.pinned_row.show()

        self._column.addWidget(self.view_scroll or content, 1)
        # A View handed back unparented by an earlier layout was hidden when
        # it lost its parent, and a layout does not show it again by itself.
        content.show()
        self.too_small_notice: AreaNotice | None = None
        self._needed: PixelSize | None = None
        # Whether the too-small notice's advice is to drag a border (`show_too_small`).
        self._border_can_enlarge = True
        # Whether the notice's advice starts with hiding a run's failure details.
        self._run_details_shown = False
        self.absent_notice: AreaNotice | None = None
        self._absent = False
        # The widget that had the keyboard focus when the View or its pinned
        # row was hidden, given the focus back when it shows again
        # (`_move_focus_out_of`).
        self._focus_before_hiding: QWidget | None = None

        # A control that the pinned row hides where the Area's part in view
        # is too narrow for it gives the focus to the View chooser first, as
        # a hidden View does, and takes it back when it shows again (`PL-BMBB`).
        if self.pinned_row is not None:
            for row in self.pinned_row.findChildren(FlowLayout):
                row.withholding.connect(self._withholding)
                row.restored.connect(self._restored)

        # A user who moves the focus off the View chooser after a hand-over
        # keeps it where they put it (`_give_focus_back`).
        self.chooser.installEventFilter(self)

        self.corners: tuple[_CornerZone, ...] = ()

        if drags is not None:
            self.corners = tuple(_CornerZone(self, drags, corner) for corner in _Corner)

        self._name_area(name)

    def _name_area(self, name: AreaName) -> None:
        """Name this Area's View chooser, its View's scroll box and its corners with `name`.

        The chooser shows the View's title, and its name adds the Area's
        number where another Area shows the same kind of View, so the name
        still starts with the text shown (`PL-XV64`). The scroll box takes
        the focus so the keyboard can scroll it, so a screen reader names it
        by its Area too (`PL-RK9Z`).
        """

        name_control(self.chooser, name.text, _VIEW_CHOOSER_HINT)

        if self.view_scroll is not None:
            self.view_scroll.setAccessibleName(name.text)

        for zone in self.corners:
            zone.name_for(name)

    def _open_menu(self, at: QPoint) -> None:
        """Open the Area menu at `at`, in the header's coordinates."""

        if self.menu is not None:
            self.menu.popup(self.header.mapToGlobal(at))

    def show_view(self) -> None:
        """Show the View or notice under the header, in place of the too-small notice."""

        self._needed = None

        if self.too_small_notice is not None:
            self.too_small_notice.hide()

        self._set_content_hidden(self._absent)

    def show_too_small(self, title: str, needed: PixelSize, *, border_can_enlarge: bool) -> None:
        """Hide the View, and state that it needs `needed` below the header, more than the Area has.

        Args:
            title: The View's title, as the chooser names it.
            needed: The least size the View is drawn at, below the header.
            border_can_enlarge: Whether moving a border can give the Area
                `needed`. Where it cannot, the notice says to make the window
                taller instead (`too_small_text`).
        """

        notice = self.too_small_notice

        if notice is None:
            notice = AreaNotice(too_small_title(title), "")
            self.too_small_notice = notice
            self._column.addWidget(notice, 1)
        else:
            notice.title_label.setText(too_small_title(title))

        self._needed = needed
        self._border_can_enlarge = border_can_enlarge
        self._set_content_hidden(True)
        notice.setHidden(self._absent)
        self._restate()

    def show_run_details(self, shown: bool) -> None:
        """Say whether a halted run's failure details are open, which the too-small notice names."""

        if shown != self._run_details_shown:
            self._run_details_shown = shown
            self._restate()

    def show_pin(self, run_name: str | None, *, absent: bool) -> None:
        """Show the pinned run's name in the header, and whether the run is absent.

        While the pinned run is absent, a notice takes the place of the View.

        Args:
            run_name: The pinned run's name, or None where the Workspace pins
                no run. A run of an earlier session has a name that starts in
                lower case, so the header writes it as a sentence starts.
            absent: Whether the pinned run is not open. Only a pinned run can
                be absent.
        """

        self.pin_label.setText(at_sentence_start(run_name or ""))
        self.pin_label.setVisible(run_name is not None)
        self._absent = absent and run_name is not None
        notice = self.absent_notice

        if self._absent and run_name is not None:
            if notice is None:
                notice = AreaNotice("", "")
                self.absent_notice = notice
                self._column.addWidget(notice, 1)

            notice.title_label.setText(pinned_run_absent_title(run_name))
            notice.body_label.setText(pinned_run_absent_text(run_name))
            notice.show()
        elif notice is not None:
            notice.hide()

        self._set_content_hidden(self._absent or self._needed is not None)

        if self.too_small_notice is not None:
            self.too_small_notice.setHidden(self._absent or self._needed is None)

        self._restate()

        # The header learns of its new line only once its layout is redone,
        # after the Area may already have been drawn. Placed now, the header
        # is never drawn too short for its lines (`PL-BQB6`).
        self.body.pin_heading()

    def _set_content_hidden(self, hidden: bool) -> None:
        """Hide or show the View or notice under the header, with the scroll box that holds it.

        The View's pinned row is hidden and shown with the View. While the
        too-small notice shows, `_restate` alone decides whether the row stays
        over it, and this method leaves the row as it is. A row hidden and
        shown again at each settle would lose the keyboard focus, because Qt
        moves the focus out of a widget it hides and does not give it back
        (qtbase 6.12, `QWidgetPrivate::hide_helper` in
        `src/widgets/kernel/qwidget.cpp`, read 2026-11-28). A user working the
        row's control would then find their next key going to another control.
        A View that has the focus keeps it in the Area (`_move_focus_out_of`).
        """

        if hidden:
            self._move_focus_out_of((self.content, self.view_scroll))

        self.content.setHidden(hidden)

        if self.view_scroll is not None:
            self.view_scroll.setHidden(hidden)

        if self.pinned_row is not None and (self._needed is None or self._absent):
            self.pinned_row.setHidden(hidden)

        if not hidden:
            self._give_focus_back()

    def _move_focus_out_of(self, widgets: tuple[QWidget | None, ...]) -> None:
        """Give the View chooser the keyboard focus if it is in `widgets`, about to be hidden.

        Qt moves the focus out of a widget it hides to the next widget in the
        focus order (qtbase 6.12, `QWidgetPrivate::hide_helper` in
        `src/widgets/kernel/qwidget.cpp`), and the page then scrolls to show
        that widget. A sideways scroll can show the too-small notice in place
        of the View, so without this the scroll itself would move the focus,
        and could move the page away from where the user scrolled it
        (`PL-WV2L`). The chooser is in the Area's header, which stays in view.
        The widget that had the focus is given it back once it shows again
        (`_give_focus_back`).
        """

        focus = QApplication.focusWidget()

        if focus is None:
            return

        for widget in widgets:
            if widget is not None and (widget is focus or widget.isAncestorOf(focus)):
                self._focus_before_hiding = focus
                self.chooser.setFocus(Qt.FocusReason.OtherFocusReason)
                return

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # Qt spells this in camelCase.
        """Forget where to give the focus back once the user moves it off the chooser.

        The window losing the focus, or a popup such as the chooser's menu
        taking it, is not the user moving it.
        """

        if (
            watched is self.chooser
            and event.type() == QEvent.Type.FocusOut
            and isinstance(event, QFocusEvent)
            and event.reason() not in _FOCUS_KEPT
        ):
            self._focus_before_hiding = None

        return super().eventFilter(watched, event)

    def _withholding(self, widget: QWidget) -> None:
        """Give the View chooser the focus if it is in `widget`, which the pinned row will hide.

        A View kept by a new layout moves to a new Area, whose pinned row is
        the same widget. Only the Area that holds the row now acts.
        """

        if self.isAncestorOf(widget):
            self._move_focus_out_of((widget,))

    def _restored(self, widget: QWidget) -> None:
        """Give the focus back once the pinned row shows `widget` again."""

        if self.isAncestorOf(widget):
            self._give_focus_back()

    def _give_focus_back(self) -> None:
        """Give the keyboard focus back to the widget that `_move_focus_out_of` took it from.

        The focus stays where it is if the user has moved it off the View
        chooser since, or if that widget is gone or still hidden.
        """

        kept = self._focus_before_hiding

        if kept is None or not isValid(kept) or not kept.isVisible():
            return

        self._focus_before_hiding = None

        if self.chooser.hasFocus():
            kept.setFocus(Qt.FocusReason.OtherFocusReason)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._restate()

        for zone in self.corners:
            zone.place()

    def _restate(self) -> None:
        """Write the too-small notice's body from the size the Area has now under its header.

        The View's pinned row stays over the notice wherever the Area has room
        for the row and the whole notice, and is hidden where the Area has not.
        The row holds the View's units and any control it keeps in view, such
        as the schematic's "Axis top" control and the line under it that says
        why a top will not be kept. So a user can still read the line and pick
        another top in an Area that the line has made too small for the
        schematic (`PL-4XNT`). Blender lays out an editor's header regions
        before its main region, gives the main region what remains, and hides
        a header region only where the area cannot hold it
        (`region_rect_recursive` in `source/blender/editors/screen/area.cc`).

        The notice's sentence on how to make room comes before the row. An
        error message should state the error and what the user can do next
        (NUREG-0700 Rev. 3, guideline 2.7.3-1, p. 2-86), and only some rows
        hold a way to make the View fit. An Area held at its floor has room
        for the notice's short statement alone, so the row is hidden there and
        the floor does not grow.

        The header and the row are measured at the width they are drawn, which
        is narrower than the Area while the page is scrolled sideways
        (`_heading_width`, `PL-WV2L`). Each notice's words are kept to the
        part of the Area in view, as the header's are, so the notice can be
        read from its start to its end there (`AreaNotice.span_part_in_view`).
        So this method runs again after each sideways scroll that slides the
        heading.
        """

        left, right = self.body.widths_out_of_view()

        for shown in (self.too_small_notice, self.absent_notice):
            if shown is not None:
                shown.span_part_in_view(left, right)

        notice, needed = self.too_small_notice, self._needed

        if notice is None or needed is None:
            return

        drawn = _heading_width(self, self.width())
        chrome = _chrome_height(self, drawn)
        has = PixelSize(max(self.width(), 0), max(self.height() - chrome, 0))
        room = has.height_px
        row = self.pinned_row
        notice.body_label.setText(
            too_small_text(
                needed,
                has,
                border_can_enlarge=self._border_can_enlarge,
                run_details_shown=self._run_details_shown,
            )
        )

        if row is not None and not self._absent:
            row_height = _row_height(row, drawn)
            fits = row_height + notice.heightForWidth(has.width_px) <= has.height_px

            if not fits:
                self._move_focus_out_of((row,))

            row.setVisible(fits)

            if fits:
                room -= row_height
                self._give_focus_back()

        # Below the room the whole notice needs, the advice sentence gives way
        # to the short statement of the two sizes (`PL-Y65Q` route B).
        if notice.heightForWidth(has.width_px) > room:
            notice.body_label.setText(too_small_short_text(needed, has))

    def enterEvent(self, event: QEnterEvent) -> None:
        super().enterEvent(event)
        self._show_grips(True)

    def leaveEvent(self, event: QEvent) -> None:
        super().leaveEvent(event)
        self._show_grips(False)

    def _show_grips(self, shown: bool) -> None:
        """Draw the corners' grips while the pointer is in this Area, and only then.

        `PL-30L5` Q1 decided this. An Area that the user is handling shows
        that its corners can be dragged, and an Area that the user is only
        reading shows nothing.
        """

        for zone in self.corners:
            zone.set_grip_shown(shown)


def legible_height(view: QWidget) -> int | None:
    """Return the least height of a box in which `view` can show its smallest part whole, or None.

    A View declares it as a `legible_height` method, in pixels. A View whose
    parts could be misread when cut, such as the compartment schematic's
    containers, declares one, so that in a shorter box its Area shows a notice
    rather than parts that a scroll would show cut (`PL-GWTR`). A View that
    declares none, or whose method returns None, is shown in a box of any
    height and scrolls there (`PL-CBYS`).
    """

    declared = getattr(view, "legible_height", None)

    if not callable(declared):
        return None

    height = declared()

    return height if isinstance(height, int) else None


def pinned_row(view: QWidget) -> QWidget | None:
    """Return the row that `view` asks its Area to keep above its scroll box, or None.

    A View declares one as a `pinned_row` attribute holding a widget. The Area
    shows that row outside the box that scrolls the View, so it is on screen
    whenever any part of the View is (`PL-26BZ`).
    """

    row = getattr(view, "pinned_row", None)

    return row if isinstance(row, QWidget) else None


class ViewScroll(HeadingScroll):
    """Holds an Area's View under the header, and scrolls it where the Area is smaller than it.

    The box gives the View all the room the Area has. It never draws the View
    smaller than the View's content needs, which is the least size Qt would
    hold the View's widget to. Where the View's text wraps, that least height
    is measured at the width the View is drawn at. So a View in an Area
    smaller than its content is scrolled, and is never clipped (`PL-CBYS`).

    Qt's own `setWidgetResizable(True)` is not used. It gives a widget whose
    text wraps its preferred height, so a View with room to spare for its plot
    would scroll before it needed to.

    A View kept across a rebuild of the layout keeps its scroll position. The
    new box takes the old box's position and applies it once the box is shown
    at its size. Before then the scroll range is not yet known, and Qt would
    clamp the position to 0.
    """

    def __init__(self, view: QWidget) -> None:
        super().__init__()
        self.setFrameShape(QFrame.Shape.NoFrame)
        # The box paints nothing of its own, so the frame's surface shows
        # round the View as it did before the View was in a box.
        self.viewport().setAutoFillBackground(False)
        previous = view.parentWidget()
        holder = None if previous is None else previous.parentWidget()
        self._kept_position: tuple[int, int] | None = None

        if isinstance(holder, ViewScroll) and holder.widget() is view:
            # A View kept across a rebuild is still in the box of the frame
            # that is being replaced. That box must let go of the View, or it
            # would move the View again when its own scroll bars change.
            self._kept_position = (
                holder.horizontalScrollBar().value(),
                holder.verticalScrollBar().value(),
            )
            holder.takeWidget()

        filled = view.autoFillBackground()
        self.setWidget(view)
        # `setWidget` makes the View fill its background from the palette,
        # which would paint over the corners of a View's rounded panel.
        view.setAutoFillBackground(filled)
        FocusRing(self)
        pin_on_scroll(self)
        self._fit()

    def bar_width(self) -> int:
        """Return the width that the vertical scroll bar takes from the View while it is shown."""

        return self.verticalScrollBar().sizeHint().width()

    def resizeEvent(self, event: QResizeEvent) -> None:
        # Qt delivers the viewport's resizes here, so this also runs when a
        # scroll bar appears and takes room from the View.
        super().resizeEvent(event)
        self._fit()
        self._pin_headings()

    def _pin_headings(self) -> None:
        """Keep each pinned heading in the View at the top of its section's part in view.

        A resize can change which part of the View is in view without moving
        any section in it, so no section learns of it by itself. A scroll, and
        a change of what the box can scroll, are followed through
        `pin_on_scroll` (`app/pinned_heading.py`, `PL-3NGZ`, `PL-H55Q`).
        """

        view = self.widget()

        if view is not None:
            pin_headings(view)

    def event(self, event: QEvent) -> bool:
        handled = super().event(event)

        if event.type() == QEvent.Type.LayoutRequest:
            # The View's content changed size, such as a legend gaining a row.
            self._fit()

        return handled

    def _fit(self) -> None:
        """Size the View to the larger of the room the Area has and the room its content needs."""

        view = self.widget()

        if view is None:
            return

        room = self.viewport().size()
        least_width, _ = _least_size(view)
        width = max(room.width(), least_width)
        view.resize(width, max(room.height(), _least_height_at(view, width)))

        if self._kept_position is not None and self.isVisible():
            # The View's resize above has set the scroll range for this size.
            horizontal, vertical = self._kept_position
            self._kept_position = None
            self.horizontalScrollBar().setValue(horizontal)
            self.verticalScrollBar().setValue(vertical)


class AreaNotice(QFrame):
    """What an Area shows in place of a View it cannot draw: a title and a body, and nothing else.

    `PL-DB5G` decided that every state in which an Area shows no View uses
    the same notice, so a user learns its look once (project owner,
    2026-10-11, ratified). The title is bold, in `WARNING`, and the body is
    regular, in `INK`, both at `METRIC_NAME_SIZE` and wrapped to the Area's
    width. They sit at the top left of the panel surface, inset by
    `PANEL_PADDING`. The notice has no fill color of its own, no border and no
    icon. It never shows a value from a run, since a plausible number in a
    failure state could be mistaken for a value that the View drew. Three
    states are built so far: an unknown View kind, a View whose factory failed,
    and an Area too small for its View (`PL-K285`).

    Args:
        title: The first line.
        body: What happened and what to do.
        parent: The Qt parent.
        offer_label: The label of a button under the body that fixes the
            problem, such as showing a renamed View under its new tag, or None
            for no button.

    Attributes:
        title_label: The title.
        body_label: The body.
        offer_button: The button `offer_label` names, or None.
    """

    def __init__(
        self,
        title: str,
        body: str,
        parent: QWidget | None = None,
        *,
        offer_label: str | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("areaNotice")
        self.setStyleSheet(panel_stylesheet(self.objectName()))
        self.title_label = styled_label(
            title, color=WARNING, size_px=METRIC_NAME_SIZE, bold=True, wrap=True
        )
        self.body_label = styled_label(body, color=INK, size_px=METRIC_NAME_SIZE, wrap=True)
        column = QVBoxLayout(self)
        column.setContentsMargins(PANEL_PADDING, PANEL_PADDING, PANEL_PADDING, PANEL_PADDING)
        column.addWidget(self.title_label)
        column.addWidget(self.body_label)
        self.offer_button: QPushButton | None = None

        if offer_label is not None:
            self.offer_button = QPushButton(offer_label)
            self.offer_button.setStyleSheet(outlined_button_stylesheet())
            column.addWidget(self.offer_button, 0, Qt.AlignmentFlag.AlignLeft)

        column.addStretch(1)
        self._column = column

    def span_part_in_view(self, left_px: int, right_px: int) -> None:
        """Keep the notice's words to the part of its Area in view.

        `left_px` and `right_px` are how wide the Area's parts out of view on
        each side are while the page is scrolled sideways
        (`PinnedHeadingSection.widths_out_of_view`). The notice's margin on
        each side grows by that width, so its words start at the left edge of
        the part in view and wrap at its right edge, as the Area's header does
        (`PL-WV2L`).
        """

        self._column.setContentsMargins(
            PANEL_PADDING + left_px, PANEL_PADDING, PANEL_PADDING + right_px, PANEL_PADDING
        )


# How many times a stopped border drag halves the interval where it stops.
# Twenty halvings place the border to a millionth of its split's span, finer
# than a pixel on any screen.
_BORDER_BISECTIONS: Final = 20

#: The maximum number of rounds in which `_handle_layout_requests` handles the posted
#: layout requests. Each round handles the requests that the round before it posted,
#: which are one level further up or down the widgets. The dashboard needs fewer than ten.
_LAYOUT_REQUEST_ROUNDS: Final = 64


class _LayoutRequestCount(QObject):
    """An application event filter that counts the layout requests handed out while installed."""

    def __init__(self) -> None:
        super().__init__()
        self.count = 0

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.LayoutRequest:
            self.count += 1

        return False


def _handle_layout_requests() -> None:
    """Handle every posted layout request now, and the requests those post, until none is left.

    A layout that handles a request can post the next request, to the widget
    above it or below it. If a request is posted while Qt is handling posted
    requests, Qt keeps it until the next time it handles them. So this function
    repeats until a round handles no requests, or for `_LAYOUT_REQUEST_ROUNDS`
    rounds. The event loop handles any request still left, as it would have
    done without this function.
    """

    application = QApplication.instance()

    if application is None:
        return

    count = _LayoutRequestCount()
    application.installEventFilter(count)

    try:
        for _ in range(_LAYOUT_REQUEST_ROUNDS):
            count.count = 0
            QApplication.sendPostedEvents(None, QEvent.Type.LayoutRequest)

            if count.count == 0:
                return
    finally:
        application.removeEventFilter(count)


# What assistive technology says a border is, and how the keyboard moves it.
# The name is followed by where the border lies against the pane before it,
# as `_widget_for` writes it, such as "Area border, right of Parameters" or
# "Area border, below Concentrations 1" (`PL-XV64`). The words "Area border"
# come first, because Qt reports a border with the role Grip, and that role
# does not say that the border resizes Areas.
_BORDER_ACCESSIBLE_NAME: Final = "Area border"
# Where a border lies against the pane before it, for each way a split divides.
_BORDER_PLACE_WORDS: Final = {Orientation.ROW: "right of", Orientation.COLUMN: "below"}
_BORDER_ACCESSIBLE_DESCRIPTION: Final = (
    "The arrow keys move it. Shift moves it alone. Escape puts it back."
)
# What assistive technology says a corner is, and the keyboard's way to do
# what dragging it does. A press on a corner gives it the focus, so Escape
# can cancel the drag, and a screen reader then names what has the focus
# (`PL-RK9Z`). The name is followed by the Area's name and the corner's
# place, such as "Area corner, Concentrations 2, top left" (`PL-XV64`).
_CORNER_ACCESSIBLE_NAME: Final = "Area corner"
_CORNER_ACCESSIBLE_DESCRIPTION: Final = (
    "Drag it to split or join the Area. "
    f"The {AREA_MENU_LABEL} menu does the same from the keyboard."
)


@dataclass(frozen=True)
class _BorderDrag:
    """A border drag in progress.

    Attributes:
        handle: The border being dragged.
        alone: Whether this border moves without the rest of its line, as it
            does when the user held Shift at the press.
        start: The layout when the drag began.
        offset_px: How far into the border's width the user pressed.
        stopped: Whether the last move asked for a place that the border
            cannot be drawn at. A stopped border's line is drawn in WARNING.
    """

    handle: Handle
    alone: bool
    start: LayoutModel
    offset_px: int
    stopped: bool = False


@dataclass(frozen=True)
class _CornerDrag:
    """A drag of an Area's corner in progress, which splits, joins or swaps on release.

    Attributes:
        area_id: The Area whose corner is being dragged.
        pressed: The screen position at which the user pressed.
        swap: Whether the drag swaps two Areas, as it does when the user held
            Ctrl at the press.
        preview: What releasing the drag now would do, or None if releasing
            it would do nothing.
    """

    area_id: AreaId
    pressed: QPoint
    swap: bool
    preview: SplitPreview | JoinPreview | SwapPreview | None = None


@dataclass(frozen=True)
class _BorderReach:
    """Where a border drag or a keyboard step takes a border, and whether it is stopped.

    Attributes:
        position: Where the border lies in the window, as a fraction of the window.
        moves: Whether the border moves away from where the starting layout draws it.
        stopped: Whether the pointer or the step asks for the border at a place where it
            cannot be drawn. That happens when an Area beside the border would be smaller
            than the least size at which that Area can be drawn. A stopped border's line is
            drawn in WARNING (`PL-RQT1` Q3).
    """

    position: float
    moves: bool
    stopped: bool


@dataclass(frozen=True)
class _KeyedBorder:
    """The state of a border that has the keyboard focus.

    It holds the border, the layout drawn when the border took the focus, and
    how the border last moved. `alone` records whether the last step was taken
    with Shift, so that the highlighted line shows what the next step of the
    same kind moves. `stopped` records whether that step asked for a place
    that the border cannot be drawn at, in which case its line is drawn in
    WARNING.
    """

    handle: Handle
    start: LayoutModel
    alone: bool = False
    stopped: bool = False


class _AreaSplitter(QSplitter):
    """The splitter that draws one split of the model.

    It knows its place in the tree, and nothing else.
    """

    def __init__(self, layout: AreaLayout, path: tuple[int, ...], orientation: Qt.Orientation):
        super().__init__(orientation)
        self.layout_owner = layout
        self.path = path
        # A child dragged to zero size would look like an Area that had
        # vanished, and the model holds no Area of zero size.
        self.setChildrenCollapsible(False)
        self.setHandleWidth(AREA_HANDLE_WIDTH)

    def createHandle(self) -> QSplitterHandle:
        return _AreaHandle(self)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self.layout_owner._lay_out(self)
        self._place_headings()

    def moveEvent(self, event: QMoveEvent) -> None:  # Qt spells this in camelCase.
        super().moveEvent(event)
        self._place_headings()

    def _place_headings(self) -> None:
        """Place each heading in this splitter again for the part of its section now in view.

        While a Workspace is laid out, a splitter can for a moment be narrower
        than an Area it holds. It can then grow or move with the Area keeping
        its size and place inside it, so the Area gets no event of its own.
        Its header would keep the width of the part that was in view before,
        and its lines would wrap at that width (`PL-BQB6`).
        """

        pin_headings(self)


def _drawable_px(splitter: QSplitter) -> int:
    """Return the length in px along `splitter`'s axis that its Areas share.

    That length is the splitter's own length minus the width of its handles.
    """

    horizontal = splitter.orientation() == Qt.Orientation.Horizontal
    extent = splitter.width() if horizontal else splitter.height()

    return extent - splitter.handleWidth() * (splitter.count() - 1)


# The focus reasons that leave a border's focus in place: its window was
# deactivated or activated again, or a popup took the focus and gave it back.
_FOCUS_KEPT = (Qt.FocusReason.ActiveWindowFocusReason, Qt.FocusReason.PopupFocusReason)


class _AreaHandle(QSplitterHandle):
    """A border between Areas that a user can drag.

    `PL-RQT1` decided the look. At rest the handle is a gap that draws
    nothing, so the page shows through between two Areas. The handle draws a
    line only when a drag of it is one move away. When the pointer is over the
    handle, the handle and every other handle on its line show a `PRIMARY`
    line down the middle. They all show it because a drag moves all of them.
    The cursor is the platform's double-headed split arrow. Qt chooses that
    arrow from the handle's orientation.

    A press starts a drag, and `AreaLayout` works out the drag's effect
    (`border_moved`). Holding Shift moves this handle alone. The line turns
    `WARNING` while the drag is stopped at a minimum size. Escape returns the
    layout to where it was when the drag started (`PL-RQT1` Q3).

    **The keyboard can move the handle too** (`PL-M352`). The handle is in the
    tab order, and an Area menu's "Resize" entry gives it the focus. While the
    handle has the focus, its line is drawn as it is when the pointer is over
    it. The arrow keys along the handle's axis move it by one
    `AREA_KEYBOARD_STEP` at a time. Left and Right move a border between Areas
    that sit side by side. Up and Down move a border between stacked Areas.
    This follows the keyboard interaction of the "Window Splitter" pattern in
    the W3C WAI-ARIA Authoring Practices. Shift moves this handle alone, as in
    a drag. The handle stops at a minimum size, as a drag does. Escape returns
    the layout to the one drawn when the handle took the focus. The pattern
    also uses Enter to collapse a pane. This handle does not offer Enter,
    because no Area is ever collapsed to nothing.
    """

    def __init__(self, splitter: _AreaSplitter) -> None:
        super().__init__(splitter.orientation(), splitter)
        self.owner = splitter
        self._lit = False
        self._warning = False
        self._pressed = False
        # Put the handle in the tab order, so the keyboard can reach every
        # border (`PL-M352`).
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        name_control(self, _BORDER_ACCESSIBLE_NAME, _BORDER_ACCESSIBLE_DESCRIPTION)

    @property
    def lit(self) -> bool:
        """Whether the line is drawn, as it is while the pointer is over any handle on its line."""

        return self._lit

    @property
    def warning(self) -> bool:
        """Whether the line is drawn in WARNING, as it is when a drag has stopped at a minimum."""

        return self._warning

    def set_lit(self, lit: bool, *, warning: bool = False) -> None:
        if (lit, warning) != (self._lit, self._warning):
            self._lit, self._warning = lit, warning
            self.update()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        """Start a drag. Qt's own drag is not used, so the model decides where the border stops."""

        if event.button() != Qt.MouseButton.LeftButton:
            super().mousePressEvent(event)
            return

        pressed = event.position().toPoint()
        horizontal = self.orientation() == Qt.Orientation.Horizontal
        self._pressed = True
        self.setFocus(Qt.FocusReason.MouseFocusReason)
        self.owner.layout_owner.border_pressed(
            self,
            pressed.x() if horizontal else pressed.y(),
            alone=bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier),
        )
        event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if not self._pressed:
            super().mouseMoveEvent(event)
            return

        self.owner.layout_owner.border_moved(self, event.globalPosition().toPoint())
        event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if not self._pressed or event.button() != Qt.MouseButton.LeftButton:
            super().mouseReleaseEvent(event)
            return

        self._pressed = False
        self.owner.layout_owner.border_released()
        event.accept()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        layout = self.owner.layout_owner

        if self._pressed and key == Qt.Key.Key_Escape:
            self._pressed = False
            layout.border_cancelled()
            event.accept()
            return

        horizontal = self.orientation() == Qt.Orientation.Horizontal
        back, forward = (
            (Qt.Key.Key_Left, Qt.Key.Key_Right) if horizontal else (Qt.Key.Key_Up, Qt.Key.Key_Down)
        )

        if not self._pressed and key in (back, forward):
            alone = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
            layout.border_stepped(self, -1 if key == back else 1, alone=alone)
            event.accept()
            return

        if not self._pressed and key == Qt.Key.Key_Escape:
            layout.border_restored(self)
            event.accept()
            return

        super().keyPressEvent(event)

    def focusInEvent(self, event: QFocusEvent) -> None:
        super().focusInEvent(event)

        # Focus that comes from a mouse press does not start a keyboard resize,
        # because the press starts a drag of its own. Focus that returns when the
        # window is activated again, or when a popup closes, keeps the keyboard
        # resize that was already under way.
        if event.reason() not in _FOCUS_KEPT and event.reason() != Qt.FocusReason.MouseFocusReason:
            self.owner.layout_owner.border_focused(self)

    def focusOutEvent(self, event: QFocusEvent) -> None:
        super().focusOutEvent(event)

        # The window losing the focus, or a popup taking it, leaves the
        # border's focus in place, so Escape can still restore the layout.
        if event.reason() not in _FOCUS_KEPT:
            self.owner.layout_owner.border_unfocused(self)

    def enterEvent(self, event: QEnterEvent) -> None:
        super().enterEvent(event)
        self.owner.layout_owner._hover(self)

    def leaveEvent(self, event: QEvent) -> None:
        super().leaveEvent(event)
        self.owner.layout_owner._hover(None)

    def paintEvent(self, event: QPaintEvent) -> None:
        if not self._lit:
            return

        rect = self.rect()

        if self.orientation() == Qt.Orientation.Horizontal:
            line = QRect(
                (rect.width() - AREA_HANDLE_LINE_WIDTH) // 2,
                0,
                AREA_HANDLE_LINE_WIDTH,
                rect.height(),
            )
        else:
            line = QRect(
                0,
                (rect.height() - AREA_HANDLE_LINE_WIDTH) // 2,
                rect.width(),
                AREA_HANDLE_LINE_WIDTH,
            )

        painter = QPainter(self)
        painter.fillRect(line, QColor(WARNING if self._warning else PRIMARY))
        painter.end()


class _Corner(Enum):
    """One of an Area's four corners, by which sides of the Area it lies on."""

    TOP_LEFT = (False, False)
    TOP_RIGHT = (True, False)
    BOTTOM_LEFT = (False, True)
    BOTTOM_RIGHT = (True, True)

    @property
    def right(self) -> bool:
        return self.value[0]

    @property
    def bottom(self) -> bool:
        return self.value[1]

    @property
    def place(self) -> str:
        """Where the corner lies, in the words a screen reader says, such as "top left"."""

        return f"{'bottom' if self.bottom else 'top'} {'right' if self.right else 'left'}"


class _CornerZone(QWidget):
    """A corner of an Area that a user drags to split or join it (`PL-30L5` Q1).

    It is a square, `AREA_CORNER_ZONE` px wide, inside the corner and on top of the
    View, and it shows the platform's cross cursor. While the pointer is in its
    Area, it draws a grip of three short strokes in the MUTED color. Otherwise it
    draws nothing. A press starts a drag. `AreaLayout` previews the drag and carries
    out the operation on release, and Escape during the drag cancels it. With Ctrl
    held at the press, the drag swaps two Areas (`PL-R5G4`).
    """

    def __init__(self, frame: AreaFrame, drags: AreaLayout, corner: _Corner) -> None:
        super().__init__(frame)
        self.frame = frame
        self.corner = corner
        self._drags = drags
        self._grip_shown = False
        self.setFixedSize(AREA_CORNER_ZONE, AREA_CORNER_ZONE)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        # The frame names the corner once it is built (`name_for`).
        name_control(self, "", _CORNER_ACCESSIBLE_DESCRIPTION)
        self.place()
        self.raise_()

    @property
    def grip_shown(self) -> bool:
        return self._grip_shown

    def name_for(self, area: AreaName) -> None:
        """Name this corner with its Area's name and its place: "Area corner, Wash-in, top left".

        The four corners of one Area are not the same control, because a
        drag from each joins toward different neighbors, so each says where
        it lies.
        """

        name_control(
            self,
            control_name(_CORNER_ACCESSIBLE_NAME, f"{area.text}, {self.corner.place}"),
            _CORNER_ACCESSIBLE_DESCRIPTION,
        )

    def set_grip_shown(self, shown: bool) -> None:
        if shown != self._grip_shown:
            self._grip_shown = shown
            self.update()

    def place(self) -> None:
        """Move to this zone's corner of the frame."""

        x = self.frame.width() - AREA_CORNER_ZONE if self.corner.right else 0
        y = self.frame.height() - AREA_CORNER_ZONE if self.corner.bottom else 0
        self.move(x, y)
        self.raise_()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.setFocus()
            swap = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
            self._drags.corner_pressed(
                self.frame.area_id, event.globalPosition().toPoint(), swap=swap
            )

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        self._drags.corner_moved(event.globalPosition().toPoint())

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drags.corner_released(event.globalPosition().toPoint())

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self._drags.corner_cancelled()
        else:
            super().keyPressEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        if not self._grip_shown:
            return

        painter = QPainter(self)
        painter.setPen(QPen(QColor(MUTED), AREA_GRIP_STROKE_WIDTH))
        # Draw diagonal strokes across the corner. The stroke nearest the corner
        # is the shortest.
        for step in range(1, AREA_GRIP_STROKES + 1):
            reach = step * AREA_GRIP_STROKE_LENGTH // 2
            start = QPoint(reach, 0)
            end = QPoint(0, reach)

            if self.corner.right:
                start.setX(AREA_CORNER_ZONE - 1 - start.x())
                end.setX(AREA_CORNER_ZONE - 1 - end.x())

            if self.corner.bottom:
                start.setY(AREA_CORNER_ZONE - 1 - start.y())
                end.setY(AREA_CORNER_ZONE - 1 - end.y())

            painter.drawLine(start, end)

        painter.end()


class _LayoutOverlay(QWidget):
    """Draws a corner drag's preview over the Areas until it is released (`PL-30L5` Q2).

    A split draws a line across the Area where the cut will fall, in PRIMARY,
    or in WARNING where a part would be too small to hold its header. A join
    tints in MUTED the Area that will close, and outlines in PRIMARY the Area
    that the two will make. A join the layout cannot make outlines the Area
    under the pointer in WARNING, with no tint. A swap outlines the two Areas
    that change places in PRIMARY, or in WARNING where the swap is refused.
    The overlay takes no mouse events, so the Areas under it work as usual.
    """

    def __init__(self, layout: AreaLayout) -> None:
        super().__init__(layout)
        self._layout = layout
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setGeometry(layout.rect())

    def paintEvent(self, event: QPaintEvent) -> None:
        preview = self._layout.preview

        if preview is None:
            return

        painter = QPainter(self)

        if isinstance(preview, SplitPreview):
            own = self._layout.frame_rect(preview.area_id)
            colour = QColor(PRIMARY if preview.result is not None else WARNING)

            if preview.orientation is Orientation.ROW:
                x = own.left() + round(preview.at * own.width()) - AREA_PREVIEW_LINE_WIDTH // 2
                line = QRect(x, own.top(), AREA_PREVIEW_LINE_WIDTH, own.height())
            else:
                y = own.top() + round(preview.at * own.height()) - AREA_PREVIEW_LINE_WIDTH // 2
                line = QRect(own.left(), y, own.width(), AREA_PREVIEW_LINE_WIDTH)

            painter.fillRect(line, colour)
        elif isinstance(preview, SwapPreview):
            edge = PRIMARY if preview.result is not None else WARNING

            for area_id in (preview.start, preview.other):
                _outline(painter, self._layout.frame_rect(area_id), edge)
        else:
            closing = self._layout.frame_rect(preview.remove)

            if preview.result is None:
                _outline(painter, closing, WARNING)
            else:
                tint = QColor(MUTED)
                tint.setAlphaF(AREA_CLOSING_TINT_ALPHA)
                painter.fillRect(closing, tint)
                _outline(painter, closing.united(self._layout.frame_rect(preview.keep)), PRIMARY)

        painter.end()


def _outline(painter: QPainter, rect: QRect, colour: str) -> None:
    """Draw `rect`'s edge, `AREA_PREVIEW_LINE_WIDTH` thick and inside it, in `colour`."""

    width = AREA_PREVIEW_LINE_WIDTH
    fill = QColor(colour)
    painter.fillRect(QRect(rect.left(), rect.top(), rect.width(), width), fill)
    painter.fillRect(QRect(rect.left(), rect.bottom() - width + 1, rect.width(), width), fill)
    painter.fillRect(QRect(rect.left(), rect.top(), width, rect.height()), fill)
    painter.fillRect(QRect(rect.right() - width + 1, rect.top(), width, rect.height()), fill)


def _checked_view(kind: ViewKind, view: object) -> View:
    """Return `view` once it is checked to be a `QWidget` that satisfies the View contract.

    Raises:
        TypeError: The factory for `kind` returned something else. A View
            that could not be drawn or refreshed would leave its Area showing
            whatever it drew last, or nothing, as if that were current.
    """

    if not isinstance(view, QWidget) or not isinstance(view, View):
        raise TypeError(
            f"the factory for the View kind {kind!r} returned a {type(view).__name__}, which "
            "is not a QWidget that satisfies the View contract"
        )

    return view


def _widget(view: View) -> QWidget:
    """Return `view` typed as the widget it is.

    The cast is safe because `_checked_view` admits only a `QWidget`.
    """

    return cast(QWidget, view)


def _flattened(
    states: Mapping[AreaId, Mapping[ViewKind, SavedState]],
) -> dict[tuple[AreaId, ViewKind], SavedState]:
    """Return a Workspace's View states, keyed by Area and kind, as the adapter keeps them."""

    return {
        (area_id, kind): state for area_id, kinds in states.items() for kind, state in kinds.items()
    }


def _drawable(model: LayoutModel) -> LayoutModel:
    """Return `model` once it is checked to be a layout that this build can draw.

    Raises:
        TypeError: `model` is not a `LayoutModel`.
        ValueError: `model` holds more than one window. An Area in a second
            window would not be drawn at all, so its View would be off the
            screen while the layout says it is shown.
    """

    if not isinstance(model, LayoutModel):
        raise TypeError(f"a layout is a LayoutModel, not {type(model).__name__}")

    if len(model.windows) != 1:
        raise ValueError(
            f"this build draws one window, and the layout holds {len(model.windows)}: taking "
            "an Area into a window of its own is not built yet"
        )

    return model


def _area_names(tree: Node, title: Callable[[ViewKind], str]) -> dict[AreaId, AreaName]:
    """Return each Area's name for a screen reader, keyed by its id (`PL-XV64`).

    An Area is named by the title of its View, which `title` returns for the
    View's kind. Where two or more Areas show the same kind of View, each is
    numbered among them in the order `areas_in` walks the tree: the left or
    upper part of each split, with every Area inside it, before the next part.
    VS Code numbers its editor groups by the same walk of its grid. So the
    numbers follow the layout rather than the Areas' ids, and every split,
    join, swap, close and change of View works them out again.
    """

    areas = tuple(areas_in(tree))
    shown = Counter(area.view for area in areas)
    counted: Counter[ViewKind] = Counter()
    names: dict[AreaId, AreaName] = {}

    for area in areas:
        if shown[area.view] == 1:
            names[area.id] = AreaName(title(area.view))
        else:
            counted[area.view] += 1
            names[area.id] = AreaName(title(area.view), counted[area.view])

    return names


def _listed(names: Sequence[str]) -> str:
    """Join `names` as a list in words: "Parameters and Bookmarks", or "A, B, and C".

    A list of three or more takes a comma before its last "and", as the
    Google developer documentation style guide asks ("Commas", section
    "Serial commas").
    """

    if len(names) <= 2:
        return " and ".join(names)

    return f"{', '.join(names[:-1])}, and {names[-1]}"


def _shape(node: Node) -> tuple[object, ...]:
    """Return what must match for one tree to be drawn by another's splitters: all but the sizes."""

    if isinstance(node, Area):
        return (node.id, node.view)

    return (node.orientation, tuple(_shape(child) for child in node.children))


def _attempt(label: str, group: str | None, operation: Callable[[], LayoutModel]) -> AreaOperation:
    """Return the entry for an operation that the model may refuse, with its layout if accepted."""

    try:
        return AreaOperation(label, group, operation())
    except LayoutRefused:
        return AreaOperation(label, group, None, _NOT_EXPRESSIBLE_TEXT)


def _relative_place(own: Rectangle, other: Rectangle) -> str:
    """Return where `other` lies from `own`, judged from their centers, in a menu entry's words."""

    across = (other.left + other.right) / 2 - (own.left + own.right) / 2
    down = (other.top + other.bottom) / 2 - (own.top + own.bottom) / 2
    words = []

    if down < 0:
        words.append(_SIDE_WORDS[Side.ABOVE])
    elif down > 0:
        words.append(_SIDE_WORDS[Side.BELOW])

    if across < 0:
        words.append(_SIDE_WORDS[Side.LEFT])
    elif across > 0:
        words.append(_SIDE_WORDS[Side.RIGHT])

    return ", ".join(words)


def _widths(fit: Fit) -> dict[AreaId, int]:
    """Return the width that `fit` draws each Area."""

    return {area_id: size.width_px for area_id, size in fit.apportionment.areas.items()}


def _least_size(widget: QWidget) -> tuple[int, int]:
    """The width and height Qt holds `widget` to in a splitter that does not collapse its children.

    That is the widget's minimum size where one is set, and its minimum size
    hint otherwise, on each axis.
    """

    hint = widget.minimumSizeHint()

    return (widget.minimumWidth() or hint.width(), widget.minimumHeight() or hint.height())


def _row_height(row: QWidget, width_px: int) -> int:
    """Return the height that `row` takes when it is drawn `width_px` wide.

    A row that holds a line that wraps, such as the line under the
    compartment schematic's axis top control, takes more rows of text in a
    narrower width (`PL-B3M6`). Any other row's height is its size hint's. A
    layout draws a row no narrower than its least width, but a row whose size
    policy ignores its width has no least width, as an Area's header has not
    (`measured_at_drawn_width` in `app/pinned_heading.py`). So while the page
    scrolls sideways, the header is drawn, and measured here, at the width of
    the Area's part in view, even where that is narrower than its one line
    (`PL-WV2L`).
    """

    if not row.hasHeightForWidth():
        return row.sizeHint().height()

    ignores_width = row.sizePolicy().horizontalPolicy() == QSizePolicy.Policy.Ignored
    least = 0 if ignores_width else row.minimumSizeHint().width()

    return row.heightForWidth(max(width_px, least))


def _least_height_at(widget: QWidget, width_px: int) -> int:
    """Return the least height that holds all of `widget`'s content when it is `width_px` wide.

    A label that wraps takes more lines in a narrower widget, and the widget's
    minimum size hint counts it as one line. So where the widget's layout has
    a height that depends on its width, this is the larger of that height and
    the height `_least_size` reads.
    """

    _, least_height = _least_size(widget)
    layout = widget.layout()

    if layout is not None and layout.hasHeightForWidth():
        least_height = max(least_height, layout.totalMinimumHeightForWidth(width_px))

    return least_height


def _structural_minimum(frame: AreaFrame) -> tuple[int, int]:
    """Return the smallest width and height that hold an Area's header and one line of a notice.

    `PL-30L5` Q2 set this minimum. Below it, half of a split Area could not hold its own
    header row and the first line of `PL-DB5G`'s notice. An Area that shows a View has a
    taller floor, the size at which it is held while it is too small for its View.
    `AreaLayout._floor` works that floor out so that `PL-K285`'s too-small notice fits
    (`PL-Y65Q`). A split is refused where a half would be smaller than that floor. A split
    is allowed where a half is only too small for its View, because the too-small notice
    then tells the user so.
    """

    title_font = QFont(frame.font())
    title_font.setPixelSize(METRIC_NAME_SIZE)
    title_font.setBold(True)
    line = QFontMetrics(title_font).lineSpacing()
    width = frame.chooser.sizeHint().width() + 2 * _HEADER_MARGIN_PX
    return (width, _chrome_height(frame, width) + PANEL_PADDING + line)


def _chrome_height(frame: AreaFrame, width_px: int) -> int:
    """Return how much of an Area's height its header and the rule under it take at `width_px` wide.

    The header's words wrap in an Area narrower than the header's one line,
    so the header takes more lines there (`PL-BQB6`).
    """

    return _row_height(frame.header, width_px) + _HEADER_RULE_PX


def _heading_width(frame: AreaFrame, width_px: int) -> int:
    """Return how wide an Area's header and pinned row are drawn in an Area `width_px` wide.

    While the page is scrolled sideways, they span only the part of the Area
    in view (`PinnedHeadingSection.widths_out_of_view`). Their lines then wrap
    at that part's width and may take more rows than at the Area's width
    (`PL-WV2L`). Only the check of the box against the View's legible height
    reads this width. An Area's need and floor are measured at the Area's
    width, so the size at which the layout holds an Area never depends on
    where the page is scrolled.
    """

    left, right = frame.body.widths_out_of_view()

    return max(width_px - left - right, 0)


def _same_place(first: Rectangle, second: Rectangle) -> bool:
    """Whether two rectangles of an Area are one place, to within the model's rounding."""

    return first.window == second.window and all(
        math.isclose(one, other, abs_tol=BORDER_ALIGNMENT_TOLERANCE)
        for one, other in (
            (first.left, second.left),
            (first.top, second.top),
            (first.right, second.right),
            (first.bottom, second.bottom),
        )
    )
