"""The dashboard's leaf widgets, which show what `dashboard_frame` gives them.

These are the Qt widgets for everything on the dashboard that is not a plot:
a readout panel and the row of panels, a setting slider, the notice banner,
the new-case confirmation and the window's opening geometry. Each widget is
written from a `dashboard_frame` value, such as a `Readout`, a
`SettingReadout` or a `NewCaseQuestion`. A widget reads nothing from the
simulation, formats no modeled value and never chooses between two strings. So
every claim a user sees stays where `tests/unit/test_dashboard_frame.py`
can test it without a display (`PL-25KS`, decision D2). What a widget does
own is layout arithmetic: how wide a panel must be, how many columns a row
gets at a given width, and where the window opens.

**A readout value never wraps away from its unit** (`PL-3355`). Each of a
panel's four lines is a `QLabel` without word wrap. The panel reserves its
width once, from the font-metric advance of the widest string its column
can show. So no window width can put "0.13" on one line and "%" on the
next. The reservation is measured rather than declared. The Flet build used
a fixed guess at the clock's width, `theme.ELAPSED_VALUE_WIDTH`, and that
guess was retired with the port (`PL-25KS`).

**A slider position is a printed value** (`PL-25KS`, decision D4). The four
sliders are integer `QSlider`s. One step of a slider is the control's
display resolution, and a position is decoded through
`dashboard_frame.slider_value`. So the number applied to the model is
exactly the number beside the thumb.

**A row that has to wrap wraps here.** Qt ships no wrapping row. The Flet
build wrapped its legend rows (`ft.Row(wrap=True)`). Laid out without
wrapping, each of those rows became one unbreakable line of six checkboxes.
Those lines held the chart column to 1220 px and pushed the sidebar off a
1400 px window.
`FlowLayout` follows the shape of Qt's documented Flow Layout example, and
`qt_chart` lays out every legend row in one.

**Every color comes from `app/theme.py`** (decision D10, `PL-Y4YX`). A
color reaches a widget through a stylesheet that `app/stylesheets.py`
composes from the theme name. So the palette that `tools/contrast_check.py`
checks is the palette drawn. A color for a palette role that no stylesheet
can reach is declared on the palette instead, by
`declare_interface_colours`.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from enum import Enum
from functools import partial
from math import ceil
from typing import Final

from PySide6 import QtGui
from PySide6.QtCore import (
    QElapsedTimer,
    QEvent,
    QMargins,
    QModelIndex,
    QObject,
    QPoint,
    QPointF,
    QRect,
    QRectF,
    QSignalBlocker,
    QSize,
    QStringListModel,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QAccessible,
    QAccessibleAnnouncementEvent,
    QAccessibleEvent,
    QAccessibleValueInterface,
    QColor,
    QFocusEvent,
    QFont,
    QFontMetrics,
    QGuiApplication,
    QHideEvent,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QPalette,
    QPen,
    QPolygon,
    QResizeEvent,
    QTextLayout,
    QTextOption,
    QWheelEvent,
)
from PySide6.QtWidgets import (
    QAbstractScrollArea,
    QAccessibleWidget,
    QApplication,
    QBoxLayout,
    QComboBox,
    QCompleter,
    QDateEdit,
    QDialog,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLayoutItem,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QSlider,
    QSpacerItem,
    QSpinBox,
    QStyle,
    QStyleOptionComboBox,
    QStyleOptionFrame,
    QStyleOptionSlider,
    QVBoxLayout,
    QWidget,
    QWidgetItem,
)
from shiboken6 import isValid

from anesthesia_sim.app.bookmarks import MacTarget, TimeBookmark
from anesthesia_sim.app.branch_controls import FORK_POINT_KIND, FORK_POINT_LABEL, TAKE_FORK_LABEL
from anesthesia_sim.app.chart_frame import trace_style
from anesthesia_sim.app.control_record import ControlInput
from anesthesia_sim.app.dashboard_frame import (
    ADD_MARK_LABEL,
    COMPARTMENT_FIELD_LABEL,
    COPY_FAILURE_DETAILS_LABEL,
    DEFAULT_MAXIMUM_TARGET_MAC,
    HEIGHT_FIELD_LABEL,
    HIDE_FAILURE_DETAILS_LABEL,
    INSTANT_ENTRY_SUFFIX,
    INSTANT_FIELD_LABEL,
    MARK_NAME_FIELD_LABEL,
    MARK_NAME_PLACEHOLDER,
    NOTE_BUTTON_TEXT,
    OPEN_SETTING_ENTRY_HINT,
    REMOVE_MARK_LABEL,
    REMOVED_MARK_TEMPLATE,
    SHOW_FAILURE_DETAILS_LABEL,
    TARGET_FORM_HEADING,
    TARGET_MARK_KIND,
    TIME_FORM_HEADING,
    TIME_MARK_KIND,
    UNDO_REMOVAL_LABEL,
    UNDO_REMOVAL_NAME_TEMPLATE,
    BookmarkPanel,
    ForkOffer,
    ForkPoint,
    MarkListing,
    NewCaseQuestion,
    Readout,
    SettingReadout,
    control_name,
    height_entry_maximum_mac,
    readout_columns,
    readout_row_width,
    report_fault_text,
    setting_value_text,
    slider_position,
    slider_value,
    spoken_reading,
    typed_setting_hint,
    typed_setting_nearest_positions,
    typed_setting_note,
    typed_setting_position,
    typed_setting_refusal,
    typed_setting_step_text,
    typed_setting_text,
    typed_setting_too_long_note,
    typed_setting_unapplied,
    widest_fork_point_label,
)
from anesthesia_sim.app.formatting import (
    MAC_DISPLAY_DECIMALS,
    MAC_DISPLAY_RESOLUTION_MAC,
    MAC_UNIT_SUFFIX,
    format_elapsed,
)
from anesthesia_sim.app.pinned_heading import HeadingScroll, PinnedHeadingSection
from anesthesia_sim.app.run_series import COMPARTMENT_QUANTITIES
from anesthesia_sim.app.stylesheets import (
    clear_scroll_area_stylesheet,
    entry_note_stylesheet,
    filled_button_stylesheet,
    foreground_stylesheet,
    note_button_stylesheet,
    outlined_button_stylesheet,
    panel_stylesheet,
    selector_stylesheet,
    slider_stylesheet,
)
from anesthesia_sim.app.theme import (
    BOOKMARK_ROW_SPACING,
    BOOKMARK_SECTION_SPACING,
    CONTROL_BORDER_WIDTH,
    CONTROL_ROW_SPACING,
    ENTRY_NOTE_WIDTH,
    FOCUS_RING_GAP,
    FOCUS_RING_WIDTH,
    INK,
    MARK_ROW_BULLET,
    MARK_ROW_BULLET_SPACING,
    MARK_ROW_SPACING,
    MENU_ARROW_SIZE,
    METRIC_NAME_SIZE,
    METRIC_QUALIFIER_SIZE,
    METRIC_SECONDARY_VALUE_SIZE,
    METRIC_VALUE_SIZE,
    MUTED,
    NEW_CASE_DIALOG_SPACING,
    NEW_CASE_DIALOG_WIDTH,
    NOTE_BUTTON_SIDE,
    PANEL,
    PANEL_PADDING,
    PANEL_RADIUS,
    PARAMETER_QUALIFIER_SIZE,
    PARAMETER_SLIDER_LEAST_LENGTH,
    PRIMARY,
    VIEW_ROW_SPACING,
    WARNING,
)
from anesthesia_sim.core.concentration import MacMultiple
from anesthesia_sim.core.supported_ranges import MAXIMUM_ELAPSED_SIMULATION_TIME_S, CaseInstant

# The fraction of the screen's available area that the window's normal geometry
# takes (`PL-005`). The window opens maximized (`PL-Z4K6`), so the normal
# geometry is what a user gets back on un-maximizing. It is a fraction rather
# than a size, so the same rule gives a window that is fully visible on every
# display. It is never full screen, because full screen hides the window
# controls on some platforms.
WINDOW_SCREEN_FRACTION: Final = 0.8


def styled_label(
    text: str,
    *,
    color: str,
    size_px: int | None = None,
    bold: bool = False,
    italic: bool = False,
    wrap: bool = False,
) -> QLabel:
    """A label in one of the theme's colors, at one of its sizes.

    Args:
        text: What the label says.
        color: The value of a `theme.py` color name. It is applied to the
            label through `foreground_stylesheet`, never as a literal.
        size_px: The theme's pixel size for this line, or None for the
            application default.
        bold: Whether the text is bold.
        italic: Whether the text is italic.
        wrap: Whether the text may break across lines. Off by default,
            because a value that wraps loses its unit (`PL-3355`). A label
            that wraps is a `NumberKeptWithUnitLabel`.

    Returns:
        The label.
    """

    label = NumberKeptWithUnitLabel(text) if wrap else QLabel(text)
    style_label(label, color=color, size_px=size_px, bold=bold, italic=italic, wrap=wrap)

    return label


def style_label(
    label: QLabel,
    *,
    color: str,
    size_px: int | None = None,
    bold: bool = False,
    italic: bool = False,
    wrap: bool = False,
) -> None:
    """Give a label one of the theme's colors and sizes, as `styled_label` does.

    Use this for a class that is itself a label, which `styled_label` cannot
    build. The arguments are the same as `styled_label`'s.

    Raises:
        TypeError: `wrap` is true and `label` is not a
            `NumberKeptWithUnitLabel`, so a line could end with a number
            whose unit starts the next line (`PL-9RXB`).
    """

    if wrap and not isinstance(label, NumberKeptWithUnitLabel):
        raise TypeError(
            f"A {type(label).__name__} cannot wrap its words. Build a label whose words "
            "wrap as a NumberKeptWithUnitLabel, which keeps each number on the line of "
            "the word after it."
        )

    label.setStyleSheet(foreground_stylesheet(color))
    label.setWordWrap(wrap)
    font = QFont(label.font())

    if size_px is not None:
        font.setPixelSize(size_px)

    font.setBold(bold)
    font.setItalic(italic)
    label.setFont(font)


def _advance_px(label: QLabel, text: str) -> int:
    """How wide `text` is in `label`'s font, in logical pixels."""

    return QFontMetrics(label.font()).horizontalAdvance(text)


def _fix_width_to_entry(selector: QComboBox, entry: str) -> None:
    """Fix `selector`'s width so that `entry` fits whole in its text field.

    The width is the entry's advance, its drawn width in the selector's
    font, plus whatever the style draws around the text field: the frame,
    the padding and the arrow. The code asks the style for that margin
    around a field exactly as wide as the entry. So the width stays correct
    in whatever font face and size the selector is drawn in (`PL-NC0D`).

    Args:
        selector: The selector, with its stylesheet already set.
        entry: The widest entry it must show whole.
    """

    selector.ensurePolished()
    entry_px = selector.fontMetrics().horizontalAdvance(entry)
    option = QStyleOptionComboBox()
    selector.initStyleOption(option)
    option.rect = QRect(0, 0, entry_px, selector.sizeHint().height())
    field = selector.style().subControlRect(
        QStyle.ComplexControl.CC_ComboBox, option, QStyle.SubControl.SC_ComboBoxEditField, selector
    )
    selector.setFixedWidth(entry_px + entry_px - field.width())


#: The palette roles this interface declares, and the `app/theme.py` color
#: declared for each. `Base` and `Text` paint an entry's fill and the text
#: typed into it, a list's rows, and a check box's indicator and its tick.
#: `Button` and `ButtonText` paint a spin box's steppers and their arrows.
#: `PlaceholderText` paints the word shown where no name has been typed yet.
#: `Highlight` and `HighlightedText` paint a selected row. `Window` and
#: `WindowText` paint the surface a dialog draws, and anything on it that
#: declares no color of its own.
_DECLARED_ROLES: Final = (
    (QPalette.ColorRole.Window, PANEL),
    (QPalette.ColorRole.WindowText, INK),
    (QPalette.ColorRole.Base, PANEL),
    (QPalette.ColorRole.AlternateBase, PANEL),
    (QPalette.ColorRole.Text, INK),
    (QPalette.ColorRole.Button, PANEL),
    (QPalette.ColorRole.ButtonText, INK),
    (QPalette.ColorRole.PlaceholderText, MUTED),
    (QPalette.ColorRole.Highlight, PRIMARY),
    (QPalette.ColorRole.HighlightedText, PANEL),
)


def declare_interface_colours(widget: QWidget) -> None:
    """Draw one widget's palette-painted parts in this interface's colors.

    This interface declares the colors of every surface it draws, such as a
    panel, a badge, a button or a slider. A widget that declares nothing
    paints from Qt's palette instead, and that palette follows the *host
    appearance* rather than this interface. The transport buttons' labels had
    that defect (`PL-DHBX`). The controls this function covers are the ones
    that no stylesheet reaches. An entry's fill, a spin box's stepper, a
    list's rows and its scroll bar, a check box's indicator and a dialog's own
    surface are each painted from a palette role. So under a dark host
    appearance they were drawn near-black inside a light dialog (`PL-RKRY`,
    `PL-7W9N`).

    **A palette rather than a stylesheet, measured rather than assumed.**
    Styling `QAbstractSpinBox` with `setStyleSheet` moves the widget onto
    `QStyleSheetStyle`. That style rendered both spin boxes without their
    up/down steppers, and the stepper is the only way to change the value
    with a mouse. A styled `QCheckBox::indicator` loses its tick entirely
    unless an image is supplied for it, which would make the drawn state and
    the hidden state look identical. Declaring the roles keeps every native
    sub-control and only recolours it. `popup_stylesheet` is the one place
    where the opposite choice applies, and its docstring says why.

    **The `Disabled` color group is left exactly as the platform supplied
    it.** That is what makes this function allowed at all.
    `.claude/rules/ui-color.md` requires a disabled color to be the
    platform's, with one declared exception: `transport_button_stylesheet`'s
    MUTED label. `tools/contrast_check.py` refuses a second exception. This
    function writes only the `Active` and `Inactive` groups, starting from
    the widget's own palette. So nothing in this interface chooses a disabled
    color that no contrast requirement measures. `test_dark_appearance.py`
    tests this. Nothing this function is applied to is disabled today. The
    controls that are disabled elsewhere are the agent selector, the three
    transport buttons, some menu entries, and the fork panel's point
    selector, take button and here button. The agent selector and the fork
    panel's three controls are each hidden by the same expression that
    disables them.

    The colors come from `app/theme.py`, and the contrast of every pair they
    make is already measured. `tools/contrast_check.py` checks INK on PANEL
    for the text a user types and the rows of a list, MUTED on PANEL for
    the placeholder, and PANEL on PRIMARY for a selected row.

    Args:
        widget: The widget to declare colors for. Its own palette is the
            starting point. So a role this interface does not name keeps
            whatever color it already resolved to, and the `Disabled` group
            keeps all of its colors.
    """

    widget.setPalette(_with_declared_roles(widget.palette()))


def declare_application_colours(application: QApplication) -> None:
    """Draw the chrome that no stylesheet or widget palette reaches in this interface's colors.

    `declare_interface_colours` declares the colors of one widget. This
    function declares the palette that every widget falls back to. Qt's
    application palette follows the *host appearance*. So on a machine set to
    Dark, the parts of the window that this interface never names were drawn
    dark around a light interface. Declaring the light palette here is the
    project owner's decision (`PL-KRZW`, 2026-09-20, ratified). It was chosen
    over leaving the host appearance alone, and over adding a second palette
    for dark support. A second palette would mean re-measuring all 27
    contrast requirements and re-picking the six trace colors against dark
    surfaces. The light theme is the one declared because of the contrast
    checks. Every requirement in `tools/contrast_check.py` is measured on the
    light theme's own surfaces: PANEL, BACKGROUND, the three agent fills and
    the one filled button. An interface that drew any other surface would be
    measured against surfaces that are not on screen.

    **A palette rather than `styleHints().setColorScheme`.** Qt 6.8 documents
    its color scheme as a hint, and says that "overriding the color scheme is
    not supported on all platforms". On 2026-09-20 the hint was observed being
    ignored outright: `styleHints().colorScheme()` still reported `Unknown`
    after it was set. So nothing may depend on it. An application palette
    always takes effect, at any depth. It is also the only thing that reaches
    a widget below an ancestor that has a stylesheet. A stylesheet makes every
    widget beneath it take its colors from the *application* palette rather
    than from the styled widget. That is why a list's scroll bar and three
    selector popups could not be reached from the widget containing them
    (`PL-0NVN`).

    **The light color scheme is requested as well** (`PL-YZ9L`). The palette
    does not reach how macOS draws each letter. Qt draws a glyph with a black
    fill unless the host's color scheme is Dark, and with a white fill when
    it is, and macOS thickens the strokes by the fill color
    (`QCoreTextFontEngine::imageForGlyph`, Qt 6.11). So under Dark, the
    interface's dark lettering on its light surfaces was drawn heavier than
    under Light. On macOS, `setColorScheme(Light)` sets the application's
    appearance to Aqua (`QCocoaTheme::requestColorScheme`, Qt 6.10), so Qt
    then draws the letters as it does under Light. The request is made
    before the palette is set, because Qt rereads the system palette when the
    scheme changes. On a platform that ignores the request, the palette still
    applies.

    **What it covers, measured.** Under the dark host palette that
    `tests/integration/test_dark_appearance.py` supplies, the scroll bar of
    the page's scroll area went from 94.3% of its pixels darker than mid-gray
    to 0%.

    **What it does not cover, and why that follows the rule rather than
    leaving a gap.** The `Disabled` color group is left exactly as the
    platform supplied it, for the reason `declare_interface_colours` gives.
    So a disabled control with no color of its own keeps drawing the
    platform's colors. On a platform that honors the light request above,
    those are its light palette's; on one that ignores it, they follow the
    host appearance. Declaring a disabled color is a decision under
    `.claude/rules/ui-color.md`, not a style choice. This interface declares
    exactly one, and it is measured.

    **The per-widget declarations stay.** This function does not make them
    redundant. Tests build a view without `main()` ever running, and a view
    could be embedded the same way. `test_dark_appearance.py` asserts that a
    widget's own declaration survives a *hostile* application palette. That
    test would fail if the only declaration were the global one.

    Args:
        application: The application to declare colors for. Call this
            immediately after the application is constructed and before any
            widget exists, so that nothing is built under the host's palette.
            The application's current palette is the starting point. So the
            `Disabled` group and every role not named here keep what the
            platform supplied.
    """

    application.styleHints().setColorScheme(Qt.ColorScheme.Light)
    application.setPalette(_with_declared_roles(application.palette()))


def _with_declared_roles(existing: QPalette) -> QPalette:
    """Return a copy of `existing` with this interface's colors in its live groups.

    This function is the one place that enforces the rule that only the
    `Active` and `Inactive` groups are written. So the widget declaration and
    the application declaration cannot drift apart on that rule. Both of
    their docstrings say why the `Disabled` group keeps the platform's colors.

    Args:
        existing: The palette to start from. Every role that `_DECLARED_ROLES`
            does not name keeps the color it already resolved to.

    Returns:
        The copy. `existing` is not modified.
    """

    palette = QPalette(existing)

    for role, color in _DECLARED_ROLES:
        for group in (QPalette.ColorGroup.Active, QPalette.ColorGroup.Inactive):
            palette.setColor(group, role, QColor(color))

    return palette


def _clauses(words: str) -> list[str]:
    """Return `words` cut after each word that ends in a comma or a semicolon."""

    clauses = [""]

    for word in words.split(" "):
        clauses[-1] = f"{clauses[-1]} {word}" if clauses[-1] else word

        if word.endswith((",", ";")):
            clauses.append("")

    return [clause for clause in clauses if clause]


def clause_lines(words: str, metrics: QFontMetrics, width: int) -> list[str]:
    """Return `words` as lines that each fit in `width` px, broken only after a clause.

    A clause ends at a word that ends in a comma or a semicolon. A clause
    wider than `width` on its own still takes one line, because a break
    inside it could part a value from its unit.

    Args:
        words: The words on one line.
        metrics: The metrics of the font that the words are drawn in.
        width: The width each line should fit in, in px.

    Returns:
        The lines, in order.
    """

    lines: list[str] = []

    for clause in _clauses(words):
        if lines and metrics.horizontalAdvance(f"{lines[-1]} {clause}") <= width:
            lines[-1] = f"{lines[-1]} {clause}"
        else:
            lines.append(clause)

    return lines


class ClauseWrappingLabel(QLabel):
    """Words that keep to one line where there is room, and break only after a clause.

    The words break only at a space after a comma or a semicolon. So a value
    keeps its unit, and a range keeps both its edges, on one line: the
    MAC-awake entry never ends a line on "0.58–" or between "±1" and "SD".
    Qt's own word wrap breaks at any space, and it also wraps at a width it
    guesses, even in a row wide enough for one line. This label asks for its
    one-line width instead. A `FlowLayout` row gives an entry narrower than
    that its own width and the height its lines need there, and the label
    breaks only as many clauses onto new lines as that width needs.

    `text()` returns the words as broken at the current width. `words()`
    returns them on one line, and the dashboard's walk over what is on
    screen reads that, so a narrow View states the same text as a wide one.

    Args:
        text: The words on one line.
        color: The value of a `theme.py` color name, for the words.
    """

    def __init__(self, text: str, *, color: str) -> None:
        super().__init__(text)
        self._words = text
        self.setStyleSheet(foreground_stylesheet(color))

    def setText(self, text: str) -> None:  # Qt spells this in camelCase.
        # A chart View rewrites its legend on every frame. Unchanged words
        # leave the layout alone, as `QLabel.setText` does.
        if text == self._words:
            return

        self._words = text
        super().setText(self._lines_at(self.width() - self._extra_px()))
        self.updateGeometry()

    def words(self) -> str:
        """The words on one line, as the entry states them wherever it is laid out."""

        return self._words

    def _lines_at(self, width: int) -> str:
        """Return the words with a line break after each clause that does not fit in `width`."""

        return "\n".join(clause_lines(self._words, self.fontMetrics(), width))

    def _extra_px(self) -> int:
        margins = self.contentsMargins()

        return margins.left() + margins.right() + 2 * self.margin()

    def _height_of(self, text: str) -> int:
        margins = self.contentsMargins()
        rows = text.count("\n") + 1

        return (
            rows * self.fontMetrics().lineSpacing()
            + margins.top()
            + margins.bottom()
            + 2 * self.margin()
        )

    def hasHeightForWidth(self) -> bool:  # Qt spells this in camelCase.
        return True

    def heightForWidth(self, width: int) -> int:  # Qt spells this in camelCase.
        return self._height_of(self._lines_at(width - self._extra_px()))

    def sizeHint(self) -> QSize:  # Qt spells this in camelCase.
        # One pixel more than the text's advance, so the layout's rounding
        # cannot leave the words a fraction too narrow and break them.
        width = self.fontMetrics().horizontalAdvance(self._words) + 1 + self._extra_px()

        return QSize(width, self._height_of(self._words))

    def minimumSizeHint(self) -> QSize:  # Qt spells this in camelCase.
        # The height is one line's. A layout widens an item's size hint to its
        # minimum, so the height of the narrowest layout here would be
        # reserved at every width. The height at a given width is
        # `heightForWidth`'s.
        metrics = self.fontMetrics()
        widest = max(metrics.horizontalAdvance(clause) for clause in _clauses(self._words))

        return QSize(widest + 1 + self._extra_px(), self._height_of(self._words))

    def resizeEvent(self, event: QResizeEvent) -> None:  # Qt spells this in camelCase.
        super().resizeEvent(event)
        lines = self._lines_at(self.width() - self._extra_px())

        if lines != self.text():
            super().setText(lines)


#: A number that is a whole word: digits, with a point or a comma between
#: groups of them, and no letter, digit, point or comma just before them.
_WHOLE_NUMBER: Final = r"(?<![\w.,])\d+(?:[.,]\d+)*"
#: The first character of the next word, which is not a dash, because a dash
#: is not a unit.
_NEXT_WORD_NOT_A_DASH: Final = r"(?=[^\s\-\N{EN DASH}\N{EM DASH}])"
# regex: a number, the spaces after it and the first character of the next
# word, in free prose, which no parser reads. String methods cannot test the
# characters on each side of the spaces.
#: The spaces between a number and the word after it, such as the one in
#: "1 atm" or in "20 °C".
_SPACES_AFTER_A_NUMBER: Final = re.compile(f"{_WHOLE_NUMBER}( +){_NEXT_WORD_NOT_A_DASH}")
# regex: as `_SPACES_AFTER_A_NUMBER`, in the words one line of rich text shows.
#: The spaces and line breaks between a number and the word after it in rich
#: text, which draws each run of them as one space.
_SPACES_AFTER_A_NUMBER_IN_RICH_TEXT: Final = re.compile(
    f"{_WHOLE_NUMBER}([ \t\n\r\f]+){_NEXT_WORD_NOT_A_DASH}"
)
#: The tags that rich text draws inside a line, such as the "<b>" of "<b>3</b>
#: ×MAC". A number and its unit can lie on each side of one. Any other tag,
#: such as "<br>" or "<p>", may start a new line.
_TAGS_INSIDE_A_LINE: Final = frozenset(
    {
        "a",
        "b",
        "big",
        "code",
        "em",
        "font",
        "i",
        "s",
        "small",
        "span",
        "strong",
        "sub",
        "sup",
        "tt",
        "u",
    }
)


def number_kept_with_its_unit(text: str) -> str:
    """Return `text` with each space between a number and the next word made a no-break space.

    A line that wraps then never ends in a number whose unit starts the next
    line. A user who stops at the end of "Tensions are in % of 1" could
    take "% of 1" for the unit, with "atm." on the line below (`PL-BQB6`).
    Google's developer documentation style guide, "Units of measurement",
    read 2026-11-28: "For most units of measurement, when you specify a
    number with the unit, use a nonbreaking space between the number and the
    unit." Qt's word wrap breaks no line at a no-break space. A space after a
    number that no unit follows, as in "between 1 and 2", becomes one too,
    which only keeps the two words on one line. A line break after a number
    stays, because the text asks for a new line there.

    Two kinds of space after digits stay ordinary. One follows digits that end a
    longer word, such as the commit "g4561b965" in a build's version, which
    are not a number. The other comes before a dash, which is not a unit.
    The build line "Version 0.6.24+g4561b965 — Sevoflurane model" therefore
    reads the same whether its commit, or its release number, ends in a
    digit or a letter.
    """

    return _SPACES_AFTER_A_NUMBER.sub(
        lambda spaced: spaced[0].replace(" ", "\N{NO-BREAK SPACE}"), text
    )


def rich_text_number_kept_with_its_unit(text: str) -> str:
    """Return rich `text` with each number kept on the line of the next word.

    This is `number_kept_with_its_unit` for text that Qt draws as rich text,
    such as "F<sub>A</sub>". Rich text draws each run of spaces and line
    breaks as one space, so the run after a number becomes one no-break
    space. A number and the next word that a tag drawn inside a line divides,
    as the "</b>" divides "<b>3</b> ×MAC", are joined too. No join is made
    across any other tag, such as "<br>", which may start a new line. A tag
    itself never changes, because a no-break space inside one, as in
    "<a href='page 2 b'>", would change what the tag says.

    Rich text writes a "<" that is not a tag as "&lt;", so each "<" opens a
    tag and the next ">" closes it.
    """

    first, *tagged = text.split("<")
    tags: list[str] = []
    stretches = [list(first)]

    for piece in tagged:
        tag, closing, words = piece.partition(">")
        tags.append(f"<{tag}{closing}")
        stretches.append(list(words))

    # Each character of the words that one line can hold, as the stretch of
    # words between two tags that it is in and its place in that stretch.
    line: list[tuple[int, int]] = []

    for index, stretch in enumerate(stretches):
        line += [(index, place) for place in range(len(stretch))]

        if index == len(tags) or _tag_name(tags[index]) not in _TAGS_INSIDE_A_LINE:
            _keep_numbers_on_their_line(stretches, line)
            line = []

    return "".join(stretches[0]) + "".join(
        tag + "".join(stretch) for tag, stretch in zip(tags, stretches[1:], strict=True)
    )


def _tag_name(tag: str) -> str:
    """Return the name of a rich-text tag in lower case, such as "b" for "</B>", or "" for none."""

    inside = tag.strip("</>").split(maxsplit=1)

    return inside[0].lower() if inside else ""


def _keep_numbers_on_their_line(stretches: list[list[str]], line: list[tuple[int, int]]) -> None:
    """Make the spaces after each number on `line` one no-break space, in `stretches`.

    Args:
        stretches: The characters of each stretch of words between two tags.
            Each space after a number is changed in place: the first becomes
            a no-break space and the rest become empty.
        line: Where each character that one line can hold is, as the index
            of its stretch and its place in that stretch.
    """

    shown = "".join(stretches[index][place] for index, place in line)

    for spaced in _SPACES_AFTER_A_NUMBER_IN_RICH_TEXT.finditer(shown):
        (index, place), *rest = line[spaced.start(1) : spaced.end(1)]
        stretches[index][place] = "\N{NO-BREAK SPACE}"

        for index, place in rest:
            stretches[index][place] = ""


def breakable_words(text: str) -> list[str]:
    """Return the words of `text` between the places where Qt may break a line.

    Those places are an ordinary space and a line break. A no-break space
    joins the words on each side of it into one word, as Qt's word wrap
    treats them. Python's `str.split` with no argument would split there too,
    so a label that measured its widest word with it would take "1 atm" for
    two words.
    """

    return [word for word in text.replace("\n", " ").split(" ") if word]


def ordinary_spaces(text: str) -> str:
    """Return `text` with each no-break space written as an ordinary space.

    A `NumberKeptWithUnitLabel` holds a no-break space after each number, and
    a user sees the same words either way. So the label's text is compared
    with the words it was given through this, as `label_control` does.
    """

    return text.replace("\N{NO-BREAK SPACE}", " ")


def wrapped_lines(text: str, font: QFont, width: int) -> list[str]:
    """Return the lines that `text` takes when it is drawn `width` px wide in `font`.

    Each line break in `text` starts a new line. Between them, the words
    break where Qt's own word wrap breaks them, so a label drawn with these
    lines breaks where a word-wrapped `QLabel` does. A word wider than
    `width` takes a line of its own. Qt draws such a word past the label's
    edge, where it is cut. Here it is cut at `width` and ends in an
    ellipsis, so a user sees that it goes on (`PL-BQB6`). Microsoft's
    "Typography in Windows", section "Clipping and ellipses", read 2026-11-28:
    "When the amount of text extends beyond the space available, we
    recommend clipping the text and inserting ellipses".

    Where `width` leaves a word no room even for the ellipsis, the result is
    no lines at all. Otherwise the words short enough to fit would be drawn
    alone, and they could read as something else, such as "1, at" with "Run"
    and "10m" gone.

    Args:
        text: The words, with a line break wherever a new line must start.
        font: The font that the words are drawn in.
        width: The width each line must fit in, in px.

    Returns:
        The lines, in order, or no lines where a word has no room for an
        ellipsis.
    """

    metrics = QFontMetrics(font)
    option = QTextOption()
    option.setWrapMode(QTextOption.WrapMode.WordWrap)
    lines: list[str] = []

    for part in text.split("\n"):
        layout = QTextLayout(part, font)
        layout.setTextOption(option)
        layout.beginLayout()
        line = layout.createLine()

        while line.isValid():
            line.setLineWidth(max(width, 0))
            line = layout.createLine()

        layout.endLayout()

        for index in range(layout.lineCount()):
            laid = layout.lineAt(index)
            words = part[laid.textStart() : laid.textStart() + laid.textLength()].rstrip()

            if metrics.horizontalAdvance(words) > width:
                elided = metrics.elidedText(words, Qt.TextElideMode.ElideRight, max(width, 0))

                # Qt returns no text where not even the ellipsis fits.
                if not elided:
                    return []

                words = elided

            lines.append(words)

    return lines


class NumberKeptWithUnitLabel(QLabel):
    """A label whose lines never end with a number whose unit starts the next line.

    A word-wrapped `QLabel` can end a line with "3" and start the next with
    "×MAC", and a user who stops at the line's end reads a bare number.
    This label joins each number to the word after it with a no-break space
    as its text is set (`number_kept_with_its_unit`). Every label whose
    words wrap is one of these, and `style_label` refuses to wrap any other
    (`PL-9RXB`). Text that Qt draws as rich text, such as "F<sub>A</sub>",
    keeps its tags as they are (`rich_text_number_kept_with_its_unit`).

    Args:
        text: What the label says.
        parent: The widget the label is drawn in.
    """

    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setText(text)

    def setText(self, text: str) -> None:  # Qt spells this in camelCase.
        super().setText(self._kept(text))

    def _kept(self, text: str) -> str:
        """Return `text` with each number kept on the line of the next word, as Qt will draw it."""

        rich = self.textFormat() == Qt.TextFormat.RichText or (
            self.textFormat() == Qt.TextFormat.AutoText and QtGui.Qt.mightBeRichText(text)
        )

        if rich:
            return rich_text_number_kept_with_its_unit(text)

        return number_kept_with_its_unit(text)


class OneLineWhereRoomLabel(NumberKeptWithUnitLabel):
    """Words on one line where the row has room, wrapped between words where it has not.

    Qt's own word wrap guesses a width of its own for a label's size hint, so
    a label in a row asks for that width even where the row has room for the
    whole text. It then breaks onto two lines in a wide window too. This
    label asks for its one-line width instead, and keeps Qt's word wrap for a
    row that gives it less. Its least width is its longest word, so a long
    text cannot hold the row it sits in at the text's full length
    (`PL-92XM`). A line break in the text starts a new line at every width.

    The label can still be drawn narrower than its longest word. An Area's
    header and pinned row are drawn only as wide as the part of the Area in
    view while the page scrolls sideways (`PL-BQB6`). Qt would draw that word
    past the label's edge, where it is cut. This label cuts it at the edge
    and ends it in an ellipsis instead (`wrapped_lines`), so a user sees
    that the word goes on. A number stays on the line of the word after it,
    so a unit is never read apart from its number
    (`NumberKeptWithUnitLabel`).

    Args:
        text: The words on one line, or on several where each line break
            starts a new one.
    """

    def __init__(self, text: str) -> None:
        super().__init__(text)
        self.setWordWrap(True)

    def _extra_px(self) -> int:
        margins = self.contentsMargins()

        return margins.left() + margins.right() + 2 * self.margin()

    def _widest_word_px(self) -> int:
        metrics = self.fontMetrics()

        return max(metrics.horizontalAdvance(word) for word in breakable_words(self.text()) or [""])

    def sizeHint(self) -> QSize:  # Qt spells this in camelCase.
        # One pixel more than the widest line's advance, so the layout's
        # rounding cannot leave the words a fraction too narrow and break them.
        metrics = self.fontMetrics()
        widest = max(metrics.horizontalAdvance(line) for line in self.text().split("\n"))
        width = widest + 1 + self._extra_px()

        return QSize(width, self.heightForWidth(width))

    def minimumSizeHint(self) -> QSize:  # Qt spells this in camelCase.
        width = self._widest_word_px() + 1 + self._extra_px()

        return QSize(width, self.heightForWidth(self.sizeHint().width()))

    def paintEvent(self, event: QPaintEvent) -> None:  # Qt spells this in camelCase.
        drawn = self.contentsRect().adjusted(
            self.margin(), self.margin(), -self.margin(), -self.margin()
        )

        # Where every word fits, Qt's own drawing breaks the words at the
        # same places as `wrapped_lines`, and it is left to draw them.
        if self._widest_word_px() <= drawn.width():
            super().paintEvent(event)
            return

        painter = QPainter(self)
        self.style().drawItemText(
            painter,
            drawn,
            self.alignment().value,
            self.palette(),
            self.isEnabled(),
            "\n".join(wrapped_lines(self.text(), self.font(), drawn.width())),
            self.foregroundRole(),
        )
        painter.end()


def wrapping_label(
    text: str, *, color: str, size_px: int | None = None, bold: bool = False, italic: bool = False
) -> OneLineWhereRoomLabel:
    """A label in one of the theme's colors and sizes, on one line where it has room.

    Where it has less room, its words wrap between words, and a word wider
    than the label ends in an ellipsis (`OneLineWhereRoomLabel`). Use it for
    a line that a user must be able to read whole at any width, such as a
    line of an Area's header or of its View's pinned row (`PL-BQB6`). The
    arguments are `styled_label`'s, without `wrap`.
    """

    label = OneLineWhereRoomLabel(text)
    style_label(label, color=color, size_px=size_px, bold=bold, italic=italic, wrap=True)

    return label


class LinesHeldLabel(NumberKeptWithUnitLabel):
    """Words that wrap between words, and keep the height their lines need at their width.

    A word-wrapped `QLabel` reports its height for a width, and a layout that
    reads it gives the label that height where the room allows. Where the
    room runs short, the layout counts the label at one line, and squeezes
    its later lines out of sight. This label takes the height its lines need
    at the width it was last given as its least height instead. A column of
    such labels above a list that scrolls then asks for enough height to
    show every line of them, and the list gives up its height first
    (`PL-HF1B`).

    The label reports no height for a width of its own. Reporting one would
    make the layout above it count its minimum as its full height, which
    for a column holding a scrolling list is the whole list's height.

    Args:
        text: The words, which wrap between words.
    """

    def __init__(self, text: str) -> None:
        super().__init__(text)
        self.setWordWrap(True)

    def hasHeightForWidth(self) -> bool:  # Qt spells this in camelCase.
        return False

    def _lines_height(self) -> int:
        """Return the height that the label's lines need at the width it has now."""

        return super().heightForWidth(self.width())

    def sizeHint(self) -> QSize:  # Qt spells this in camelCase.
        return QSize(super().sizeHint().width(), self._lines_height())

    def minimumSizeHint(self) -> QSize:  # Qt spells this in camelCase.
        return QSize(super().minimumSizeHint().width(), self._lines_height())

    def setText(self, text: str) -> None:  # Qt spells this in camelCase.
        super().setText(text)
        # The new words may need another number of lines at this width.
        self.updateGeometry()

    def resizeEvent(self, event: QResizeEvent) -> None:  # Qt spells this in camelCase.
        old_width = event.oldSize().width()
        super().resizeEvent(event)

        # The lines the words need change with the width, and only then.
        if event.size().width() != old_width:
            self.updateGeometry()


class FlowLayout(QLayout):
    """A row of items that wraps onto further lines when the width runs out.

    It follows the shape of Qt's documented Flow Layout example. Items are
    laid out left to right in the order they were added. Each line is as tall
    as its tallest item, and an item that would overrun the right edge starts
    the next line. The layout reports its height for a given width, so the
    column above it makes the row taller as the row narrows. The layout
    expands in neither direction. Its minimum size is just large enough to
    hold any one of its items, so no item is ever laid out outside it. The
    legend rows use this layout so that six compartment entries on one line
    cannot hold the whole chart column to their combined width (`PL-25KS`).
    An item wider than the row whose height depends on its width, such as
    words that wrap, is given the row's width and the height it needs at
    that width (`PL-K4CZ`).

    The row's size hint is its size with every item on one line. Qt's
    example returns its minimum size instead. A row inside another row is
    then placed whole wherever the outer row has room for that one line, and
    wraps only where the outer row gives it less (`PL-BQB6`).

    An item stands at the top of its line, unless its alignment, set with
    `setAlignment`, centers it on the line. A stretch, added with
    `add_stretch`, takes the free space of the line it ends up on, so the
    items after it on that line stand at the line's right end. The CSS
    Flexible Box Layout Module Level 1 (W3C Candidate Recommendation Draft,
    14 October 2025, https://www.w3.org/TR/css-flexbox-1/, read 2026-11-28),
    § 8.1, gives an auto margin the same part: "any positive free space is
    distributed to auto margins". An
    item that wraps onto a line of its own after a stretch starts at the
    left edge, as § 9.3 starts each line with the first item that did not
    fit on the line before it.

    A widget given to `withhold_where_narrower` is hidden while the row is
    narrower than a part of it that cannot be drawn narrower, such as a
    control of fixed width. It shows again once the row is wide enough. A
    control cut at the row's edge could show a number without its unit, such
    as "4.5" of "4.5 ×MAC" (`PL-BMBB`). Apple's Human Interface Guidelines,
    "Toolbars", read 2026-12-07, move a toolbar's items out of the bar "when
    items no longer fit". The row emits `withholding` with the widget just
    before it hides it, so a holder can first move the keyboard focus out of
    it, and `restored` once the widget shows again.
    """

    withholding = Signal(QWidget)
    restored = Signal(QWidget)

    def __init__(
        self, *, horizontal_spacing: int, vertical_spacing: int, parent: QWidget | None = None
    ) -> None:
        """Build an empty row.

        Args:
            horizontal_spacing: The gap between neighbors on one line. A
                stretch adds no gap of its own.
            vertical_spacing: The gap between lines.
            parent: The widget this layout manages, if it is the top layout.
        """

        super().__init__(parent)
        self._items: list[QLayoutItem] = []
        self._horizontal_spacing = horizontal_spacing
        self._vertical_spacing = vertical_spacing
        # Each widget hidden where the row is narrower than its part that
        # must be drawn whole, with that part (`withhold_where_narrower`).
        self._whole_parts: dict[QWidget, QWidget] = {}
        # The widgets of `_whole_parts` that this row has hidden.
        self._withheld: set[QWidget] = set()
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item: QLayoutItem) -> None:  # Qt spells this in camelCase.
        self._items.append(item)

    def withhold_where_narrower(self, widget: QWidget, whole: QWidget) -> None:
        """Hide `widget`, an item of this row, while the row is narrower than `whole`.

        `whole` is `widget` or a widget inside it that cannot be drawn
        narrower than its least width, such as a control of fixed width.
        Hiding `widget` whole hides with it a label that names `whole`.
        """

        self._whole_parts[widget] = whole
        # A hidden widget keeps its sizes, so the row can still ask for room
        # to show it and measure whether it fits.
        policy = widget.sizePolicy()
        policy.setRetainSizeWhenHidden(True)
        widget.setSizePolicy(policy)

    def _too_narrow_for(self, widget: QWidget | None, width: int) -> bool:
        """Whether a row `width` px wide withholds `widget`."""

        whole = self._whole_parts.get(widget) if widget is not None else None

        if whole is None:
            return False

        return width < max(whole.minimumWidth(), whole.minimumSizeHint().width())

    def add_stretch(self) -> None:
        """Add a stretch, which takes the free space of its line, as `QBoxLayout.addStretch` does.

        A stretch adds no gap of its own.
        """

        self.addItem(QSpacerItem(0, 0, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum))

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int) -> QLayoutItem | None:  # Qt spells this in camelCase.
        if 0 <= index < len(self._items):
            return self._items[index]

        return None

    def takeAt(self, index: int) -> QLayoutItem | None:  # Qt spells this in camelCase.
        if 0 <= index < len(self._items):
            item = self._items.pop(index)

            if (widget := item.widget()) is not None:
                self._whole_parts.pop(widget, None)
                self._withheld.discard(widget)

            return item

        return None

    def expandingDirections(self) -> Qt.Orientation:  # Qt spells this in camelCase.
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:  # Qt spells this in camelCase.
        return True

    def heightForWidth(self, width: int) -> int:  # Qt spells this in camelCase.
        return self._lay_out(QRect(0, 0, width, 0), apply=False)

    def setGeometry(self, rect: QRect) -> None:  # Qt spells this in camelCase.
        super().setGeometry(rect)
        self._lay_out(rect, apply=True)

    def sizeHint(self) -> QSize:  # Qt spells this in camelCase.
        sizes = [item.sizeHint() for item in self._laid_items() if item.spacerItem() is None]
        gaps = self._horizontal_spacing * max(len(sizes) - 1, 0)
        margins = self.contentsMargins()

        return QSize(
            sum(size.width() for size in sizes) + gaps + margins.left() + margins.right(),
            max((size.height() for size in sizes), default=0) + margins.top() + margins.bottom(),
        )

    def minimumSize(self) -> QSize:  # Qt spells this in camelCase.
        size = QSize()

        for item in self._laid_items():
            # A widget withheld where the row is narrow adds nothing to the
            # row's least width.
            if item.widget() not in self._whole_parts:
                size = size.expandedTo(item.minimumSize())

        margins = self.contentsMargins()

        return size + QSize(margins.left() + margins.right(), margins.top() + margins.bottom())

    def _laid_items(self) -> list[QLayoutItem]:
        """Return the items this row actually places: every item except a hidden widget.

        A hidden widget is not on screen. Reserving its width would leave a
        gap in the row, and could push the entries after it onto another line
        for no reason. Qt's own layouts skip a hidden widget. This row is
        hand-written, so it has to skip one explicitly. Rows whose entries
        appear and disappear depend on this. An example is the chart legend's
        per-run entries, which are hidden while only one run is drawn.

        A widget that this row hid because the row was too narrow for it
        (`withhold_where_narrower`) is still one of the row's items.
        """

        return [
            item
            for item in self._items
            if (widget := item.widget()) is None
            or not widget.isHidden()
            or widget in self._withheld
        ]

    def _lines(self, width: int) -> list[list[tuple[QLayoutItem, QSize]]]:
        """Return the items on each line of a row `width` px wide, with the size each is given.

        A line holds at least one item that is not a stretch. A stretch stays
        on the line of the item before it.
        """

        lines: list[list[tuple[QLayoutItem, QSize]]] = []
        current: list[tuple[QLayoutItem, QSize]] = []
        used = 0

        for item in self._laid_items():
            if self._too_narrow_for(item.widget(), width):
                continue

            if item.spacerItem() is not None:
                current.append((item, QSize(0, 0)))
                continue

            size = item.sizeHint()

            # An item wider than the row, whose height depends on its width,
            # takes the row's width and the height it needs there. A legend
            # entry whose words wrap is such an item, and it would otherwise
            # run past the right edge.
            if size.width() > width and item.hasHeightForWidth():
                size = QSize(width, item.heightForWidth(width))

            placed = any(entry.spacerItem() is None for entry, _ in current)
            start = used + self._horizontal_spacing if placed else 0

            if placed and start + size.width() > width:
                lines.append(current)
                current = []
                start = 0

            current.append((item, size))
            used = start + size.width()

        if any(entry.spacerItem() is None for entry, _ in current):
            lines.append(current)

        return lines

    def _lay_out(self, rect: QRect, *, apply: bool) -> int:
        """Place the items inside `rect`, or only measure, and return the height used."""

        margins = self.contentsMargins()
        inner = rect.adjusted(margins.left(), margins.top(), -margins.right(), -margins.bottom())
        y = inner.y()

        if apply:
            self._withhold(max(inner.width(), 0))

        # A row narrower than its margins has no room, which is a width of 0.
        for number, line in enumerate(self._lines(max(inner.width(), 0))):
            if number:
                y += self._vertical_spacing

            height = max(size.height() for _, size in line)

            if apply:
                self._place(line, inner, y, height)

            y += height

        return y - rect.y() + margins.bottom()

    def _withhold(self, width: int) -> None:
        """Hide each widget that a row `width` px wide withholds, and show again each that fits.

        A widget that someone else hid before the row withheld it is left
        hidden. While the row withholds a widget, the row decides whether it
        shows: a widget shown again by someone else while the row is too
        narrow is hidden again, so it is never drawn cut.
        """

        for widget in self._whole_parts:
            if not isValid(widget):
                continue

            if self._too_narrow_for(widget, width):
                if not widget.isHidden():
                    self.withholding.emit(widget)
                    self._withheld.add(widget)
                    widget.hide()
            elif widget in self._withheld:
                self._withheld.discard(widget)
                widget.show()
                self.restored.emit(widget)

    def _place(
        self, line: list[tuple[QLayoutItem, QSize]], inner: QRect, top: int, height: int
    ) -> None:
        """Give each item of one line its place, `height` px tall from `top`, inside `inner`."""

        sized = [size for item, size in line if item.spacerItem() is None]
        used = sum(size.width() for size in sized) + self._horizontal_spacing * (len(sized) - 1)
        free = max(inner.width() - used, 0)
        stretches = sum(1 for item, _ in line if item.spacerItem() is not None)
        stretched = 0
        x = inner.x()
        placed = False

        for item, size in line:
            if item.spacerItem() is not None:
                # The line's free space is shared out among its stretches, the
                # last of them taking what the rounding leaves.
                share = free * (stretched + 1) // stretches - free * stretched // stretches
                stretched += 1
                x += share
                continue

            if placed:
                x += self._horizontal_spacing

            vertical = item.alignment() & Qt.AlignmentFlag.AlignVertical_Mask
            y = top

            if vertical & Qt.AlignmentFlag.AlignVCenter:
                y = top + (height - size.height()) // 2

            item.setGeometry(QRect(QPoint(x, y), size))
            x += size.width()
            placed = True


class MetricPanel(QFrame):
    """One readout: its name, its gloss, its value and its second unit.

    The panel always has four lines, so every panel in the row has the same
    shape. A panel with no gloss (the short qualifier line under the name)
    draws `EMPTY_METRIC_QUALIFIER`, and one with no second unit draws
    `EMPTY_METRIC_SECONDARY_VALUE`. So every reading sits on one baseline
    (`PL-8M05`). The gloss is smaller than the name, and the second unit is
    smaller than the value, because each is the weaker claim of its pair
    (`theme.METRIC_QUALIFIER_SIZE`, `theme.METRIC_SECONDARY_VALUE_SIZE`).

    The panel reserves its minimum width when it is built. The width is the
    widest string each line can show, measured in that line's font, plus the
    panel's padding (`PL-3355`). No line wraps. So a layout that offers less
    than the reservation clips the panel's edge rather than moving a unit
    onto its own line. The clock is the one value whose string changes length
    every tick. The reservation also stops the clock from shifting its panel
    as parts of the time, such as the hours, appear and fall away.

    The value and the second unit form the panel's *reading*, which is one
    widget under the name and the gloss. While two runs are compared, the
    second run's reading joins the first run's panel instead of appearing in
    a second panel of its own. So the readout block grows by a few lines
    rather than by a second row (`docs/INTERFACE.md` § "Minimum displayed
    outputs", `PL-F2YS`). Each reading then names its run on a line above its
    value.

    **Each reading is named for assistive technology** (`PL-N5JB`). A screen
    reader can reach the value or the second line on its own, away from the
    name above it, so each carries an accessible name built by
    `spoken_reading`: the panel's name, whether it is modeled, the run while
    runs are compared, and the line itself. The names are rewritten whenever
    a line or the run name changes.

    Attributes:
        name_label: The modeled quantity, in the model's own terms.
        qualifier_label: What a clinician would compare it against.
        reading: The run name, the value and the second unit, in one widget
            that `add_reading` can give to another run's panel.
        run_name_label: The run the reading belongs to, hidden while no
            name is set.
        value_label: The reading with its unit. It never wraps.
        secondary_label: The reading in its second unit. It never wraps.
        minimum_value_width_px: The width reserved for the panel: the
            widest of the four lines' advances plus the padding on both
            sides.
    """

    def __init__(
        self,
        readout: Readout,
        *,
        widest_value: str,
        widest_secondary: str,
        parent: QWidget | None = None,
    ) -> None:
        """Build the panel and reserve its width.

        Args:
            readout: The four lines as drawn this tick.
            widest_value: The widest string the value line can show, from
                `dashboard_frame.WIDEST_READOUT_VALUE`.
            widest_secondary: The widest string the second-unit line can
                show, from `dashboard_frame.WIDEST_READOUT_SECONDARY`.
            parent: The Qt parent.
        """

        super().__init__(parent)
        self.setObjectName("metricPanel")
        self.setStyleSheet(panel_stylesheet(self.objectName()))
        self.name_label = styled_label(readout.name, color=MUTED, size_px=METRIC_NAME_SIZE)
        self.qualifier_label = styled_label(
            readout.qualifier, color=MUTED, size_px=METRIC_QUALIFIER_SIZE, italic=True
        )
        self.value_label = styled_label(
            readout.value, color=INK, size_px=METRIC_VALUE_SIZE, bold=True
        )
        self.secondary_label = styled_label(
            readout.secondary, color=MUTED, size_px=METRIC_SECONDARY_VALUE_SIZE
        )
        self.run_name_label = styled_label("", color=INK, size_px=METRIC_QUALIFIER_SIZE, bold=True)
        self.run_name_label.setHidden(True)
        self._readout = readout
        self._run_name: str | None = None
        self._name_readings()

        value_advance = _advance_px(self.value_label, widest_value)
        secondary_advance = _advance_px(self.secondary_label, widest_secondary)
        self.value_label.setMinimumWidth(value_advance)
        self.secondary_label.setMinimumWidth(secondary_advance)
        self.minimum_value_width_px = (
            max(
                value_advance,
                secondary_advance,
                _advance_px(self.name_label, readout.name),
                _advance_px(self.qualifier_label, readout.qualifier),
            )
            + 2 * PANEL_PADDING
        )
        self.setMinimumWidth(self.minimum_value_width_px)

        self.reading = QWidget()
        reading_column = QVBoxLayout(self.reading)
        reading_column.setContentsMargins(0, 0, 0, 0)
        reading_column.setSpacing(0)

        for label in (self.run_name_label, self.value_label, self.secondary_label):
            reading_column.addWidget(label)

        self._column = QVBoxLayout(self)
        self._column.setContentsMargins(PANEL_PADDING, PANEL_PADDING, PANEL_PADDING, PANEL_PADDING)
        self._column.setSpacing(0)

        for widget in (self.name_label, self.qualifier_label, self.reading):
            self._column.addWidget(widget)

    def set_run_name(self, name: str | None) -> None:
        """Name the run this panel's own reading belongs to, or show no name.

        Args:
            name: The run's name from `dashboard_frame.run_label`, or `None`
                for a lone run. A lone run needs no name, because there is no
                other run to tell it apart from.
        """

        self.run_name_label.setText(name or "")
        self.run_name_label.setHidden(name is None)
        self._run_name = name
        self._name_readings()

    def add_reading(self, reading: QWidget) -> None:
        """Show another run's reading of the same quantity under this one's.

        The reading is still the other run's widget, and that run's view
        writes it. The reading leaves this panel when it is deleted.

        Args:
            reading: The other panel's `reading`.
        """

        self._column.addWidget(reading)

    def set_readout(self, readout: Readout) -> None:
        """Write the four lines from this tick's readout.

        Args:
            readout: The four lines as drawn this tick.
        """

        self.name_label.setText(readout.name)
        self.qualifier_label.setText(readout.qualifier)
        self.value_label.setText(readout.value)
        self.secondary_label.setText(readout.secondary)
        self._readout = readout
        self._name_readings()

    def _name_readings(self) -> None:
        """Write the value's and the second line's accessible names from the lines they show.

        Qt tells assistive technology of each name that changes
        (`QWidget::setAccessibleName`), so a screen reader reading a panel
        hears the new value. The readouts are rewritten on every frame, so a
        name is written only where it changed.
        """

        for label, reading in (
            (self.value_label, self._readout.value),
            (self.secondary_label, self._readout.secondary),
        ):
            spoken = spoken_reading(self._readout, reading, self._run_name)

            if label.accessibleName() != spoken:
                label.setAccessibleName(spoken)


class ReadoutRow(QWidget):
    """The readout panels in a grid whose column count follows the row's width.

    The row reflows rather than squeezing a panel (`PL-8M05`). At each
    resize, `dashboard_frame.readout_columns` returns how many panels fit the
    new width, given the row's own measured reservations and the grid's own
    spacing between them. The grid is then laid out again with that many
    columns. Every column gets equal stretch and a minimum width, so no panel
    gets more of the row than its neighbors and none is laid out outside the
    row. Each column's minimum width is the widest reservation among the
    panels in it. So the clock's wide elapsed form does not cost the six
    compartment columns its width, and seven columns fit across a
    laptop-wide row. The widths at which the count steps down therefore come
    from the rendering font rather than from a recorded table of pixel
    widths.

    The row's own minimum width is one column's width, which is the widest
    panel's reservation, rather than the grid's minimum. A row held at its
    seven-column minimum by a scroll area or a splitter could never receive
    the narrower resize that tells it to reflow. Each panel keeps its own
    reservation, so no value wraps at any column count (`PL-3355`).

    Attributes:
        panels: One `MetricPanel` per readout, in row order.
        panel_minimum_widths_px: Each panel's own reservation, in row
            order, so that whether a column count fits a given width can be
            checked against them.
        panel_minimum_width_px: The widest of those, which is the row's own
            minimum width.
    """

    def __init__(
        self,
        readouts: Sequence[Readout],
        *,
        reservations: Sequence[tuple[str, str]],
        parent: QWidget | None = None,
    ) -> None:
        """Build one panel per readout and lay them out for the current width.

        Args:
            readouts: The panels' lines as drawn this tick, in row order.
            reservations: For each panel, the widest value and the widest
                second line its column can show, from
                `dashboard_frame.READOUT_RESERVATIONS`.
            parent: The Qt parent.

        Raises:
            ValueError: If there is not one reservation per readout, since a
                panel with no reservation could wrap its value.
        """

        super().__init__(parent)

        if len(reservations) != len(readouts):
            raise ValueError(
                f"{len(readouts)} readouts were given {len(reservations)} width reservations"
            )

        self.panels = tuple(
            MetricPanel(readout, widest_value=value, widest_secondary=secondary)
            for readout, (value, secondary) in zip(readouts, reservations, strict=True)
        )
        self.panel_minimum_widths_px = tuple(panel.minimum_value_width_px for panel in self.panels)
        self.panel_minimum_width_px = max(self.panel_minimum_widths_px)
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)
        self.setMinimumWidth(self.panel_minimum_width_px)
        self._columns = 0
        self._lay_out(self._columns_for(self.width()))

    def columns(self) -> int:
        """How many panels stand side by side at the row's current width."""

        return self._columns

    def set_readouts(self, readouts: Sequence[Readout]) -> None:
        """Write every panel from this tick's readouts.

        Args:
            readouts: One `Readout` per panel, in row order.

        Raises:
            ValueError: If `readouts` does not hold one readout per panel.
                A row written from the wrong count would leave a panel
                showing the previous tick beside six panels showing this one.
        """

        if len(readouts) != len(self.panels):
            raise ValueError(
                f"the readout row holds {len(self.panels)} panels and was given "
                f"{len(readouts)} readouts"
            )

        for panel, readout in zip(self.panels, readouts, strict=True):
            panel.set_readout(readout)

    def set_run_name(self, name: str | None) -> None:
        """Name the run every panel's own reading belongs to, or show no name.

        Args:
            name: The run's name from `dashboard_frame.run_label`, or `None`
                for a lone run.
        """

        for panel in self.panels:
            panel.set_run_name(name)

    def add_readings(self, other: ReadoutRow) -> tuple[QWidget, ...]:
        """Show another run's readings in this row's panels, and hide its row.

        This is how two runs share one readout block. Each panel shows both
        runs' values under one name, and each value names its run. So a
        second run adds three lines to the block rather than a second row of
        seven panels (`PL-F2YS`).

        Args:
            other: The second run's row. It is hidden, because its panels no
                longer contain their readings.

        Returns:
            The readings that were moved, in row order. Deleting them takes
            them out of this row's panels again.

        Raises:
            ValueError: If the rows do not name the same quantities in the
                same order, which would put a value under another quantity's
                name.
        """

        names = tuple(panel.name_label.text() for panel in self.panels)
        compared_names = tuple(panel.name_label.text() for panel in other.panels)

        if compared_names != names:
            raise ValueError(
                f"a row naming {', '.join(names)} cannot show the readings of a row "
                f"naming {', '.join(compared_names)}"
            )

        for panel, compared in zip(self.panels, other.panels, strict=True):
            panel.add_reading(compared.reading)

        other.setHidden(True)

        return tuple(compared.reading for compared in other.panels)

    def minimumSizeHint(self) -> QSize:  # Qt spells this in camelCase.
        """Return a size one column wide, and as tall as the grid at its current column count."""

        return QSize(self.panel_minimum_width_px, super().minimumSizeHint().height())

    def resizeEvent(self, event: QResizeEvent) -> None:  # Qt spells this in camelCase.
        super().resizeEvent(event)
        columns = self._columns_for(event.size().width())

        if columns != self._columns:
            self._lay_out(columns)

    def width_for(self, columns: int) -> int:
        """The narrowest row width that fits the panels `columns` across, at their reservations."""

        return ceil(
            readout_row_width(columns, self.panel_minimum_widths_px, self._grid.horizontalSpacing())
        )

    def _columns_for(self, width_px: int) -> int:
        """The largest allowed column count whose panels fit `width_px` at their reservations."""

        return readout_columns(
            width_px, self.panel_minimum_widths_px, self._grid.horizontalSpacing()
        )

    def _lay_out(self, columns: int) -> None:
        """Seat the panels `columns` across, every column with equal stretch.

        A column's minimum width is the widest reservation among the panels
        in it. The stretch is equal, so any width beyond the minimums is
        shared equally, and the columns are equal in width wherever there is
        room.
        """

        while self._grid.takeAt(0) is not None:
            pass

        for index, panel in enumerate(self.panels):
            self._grid.addWidget(panel, index // columns, index % columns)

        for column in range(max(columns, self._columns)):
            in_use = column < columns
            self._grid.setColumnStretch(column, 1 if in_use else 0)
            self._grid.setColumnMinimumWidth(
                column, max(self.panel_minimum_widths_px[column::columns]) if in_use else 0
            )

        self._columns = columns


class DialInput(Enum):
    """Whether a dial's value is followed at once by a frame of its own, or needs one.

    A value set by a key, the wheel or a click on the track needs a frame.
    The dashboard draws it at once unless it drew a frame for an input less
    than `INPUT_FRAME_INTERVAL_MS` ago, and draws it at the end of that
    interval otherwise (`SimulationView.present_input`, `PL-2WVC`). The value at which
    a previewed thumb is released needs none, because the end of the preview
    draws a frame at once right after it (`PL-5B1N`).

    Members:
        STEP: A value set by a key press, a wheel event or a click on the
            track, alone or as one of a burst.
        RELEASE: The value at which a previewed thumb was released.
    """

    STEP = "a key, the wheel or a click on the track"
    RELEASE = "a released thumb"


#: How often a held setting slider looks whether it is still being held, in
#: milliseconds. It is the time between two steps that Qt repeats for a press
#: held on the track (`QAbstractSlider::setRepeatAction` in qtbase 6.11), so at
#: most one step follows a release that the slider did not see.
_HOLD_CHECK_MS: Final = 50


@dataclass(frozen=True, slots=True)
class _TrackHold:
    """A mouse button held on a setting slider's track, where Qt may repeat the press's step.

    Attributes:
        button: The mouse button that is held. The hold ends when this button
            is released, whatever other button is down by then.
    """

    button: Qt.MouseButton


@dataclass(frozen=True, slots=True)
class _HandleHold:
    """A setting slider's handle held by the pointer, or held down by the program.

    Attributes:
        button: The mouse button that holds the handle, or `NoButton` where
            the program does.
        grab_offset: The distance in pixels from the handle's left edge to
            the point where the pointer took it, or None where Qt measures
            the drag itself.
        previewed: Whether this hold has asked for a preview, which then
            ends with the hold.
    """

    button: Qt.MouseButton
    grab_offset: int | None = None
    previewed: bool = False


@dataclass(frozen=True, slots=True)
class _CanceledHold:
    """A hold that the program ended before the user let go of the button (`cancel_hold`).

    It lasts until the button's release. Until then, the rest of the gesture
    moves nothing.

    Attributes:
        button: The mouse button that is still down.
    """

    button: Qt.MouseButton


class _SettingSlider(QSlider):
    """A horizontal slider on which a press on the track is one input, and one on the handle a grab.

    Each platform's style says which mouse buttons move the handle straight
    to the pointer when pressed on the track (`SH_Slider_AbsoluteSetButtons`).
    On macOS that is the left button. Under Qt's Fusion style it is the middle
    button, and a left click on the track steps one page instead. The slider
    keeps each platform's own convention (project owner, 2026-11-22,
    ratified, `PL-57LD`).

    Qt's `QSlider.mousePressEvent` handles such a press in two parts. It
    applies the value at the pointer, and then it marks the handle as held,
    which emits `sliderPressed`. `ParameterSlider` starts a preview of an
    unapplied value on `sliderPressed`. So without this class, a click on the
    track applied a value and then drew it labeled "not applied". A press on
    the handle off its center also moved the handle to the pointer, and so
    applied a value before any drag.

    This class handles the two cases apart. A press on the track applies the
    value at the pointer, as one input, and `jumping` is true while it does
    so, so that no preview starts. A press on the handle applies nothing. The
    handle stays where it was, and the press then reports `sliderPressed` as
    a grab of the handle does under any style.

    Qt measures the drag that follows from where the handle would have jumped
    to, and keeps that distance where this class cannot reach it. Left to
    Qt, the first movement of the drag, even one pixel, would bring the
    handle's center under the pointer and change the setting by up to half
    the handle's width. So this class measures that drag itself, from where
    the pointer pressed the handle, and the handle moves only as far as the
    pointer does.

    **Each input on the slider is announced before it changes the value**
    (`PL-0T2H`, `PL-PXTT`). A mouse press, a key press and a wheel notch each
    emit `input_started` first, so that the run records each as an adjustment
    of its own (`docs/INTERFACE.md` § "The control-input timeline"). A held
    key repeats its press, and Qt marks each repeat as such
    (`QKeyEvent.isAutoRepeat`). A repeat announces nothing, so the whole hold
    is one adjustment, and the earlier marks on the chart are not pushed off
    by one held key. A trackpad swipe is announced only where it begins, for
    the same reason.

    **A key press, a wheel turn or a second mouse button while the handle is
    held does nothing** (`PL-M3H5`). Qt's slider applies a key step at once
    even while the handle is down, and the chart would still label the held
    value "not applied" until the release. So while a pointer holds the
    handle, the drag is the one input, as a drag-and-drop library keeps
    standard keys from acting during a mouse drag (react-beautiful-dnd,
    docs/sensors/mouse.md, read 2026-11-23). A key whose press was ignored
    stays ignored while it is held, and a trackpad swipe that began during the
    hold stays ignored until it ends. Otherwise a key held past the release
    would repeat into the run with no announcement, and its steps would be
    counted as part of the drag.

    **`hold` says what a held mouse button is doing to the slider**
    (`PL-0VY7`). It is one value, so no two parts of the slider can disagree
    about it. `isSliderDown` cannot stand in for it, because Qt returns False
    from it while the button is held on the track.

    **A hold can be canceled** (`cancel_hold`, `PL-HPD0`). The handle goes
    back to the value the slider holds, a step that Qt was repeating stops,
    the rest of the gesture moves nothing, and its release applies nothing.

    **A hold ends with the button that began it, whatever else is down or
    open** (`PL-0VY7`). Another button that is pressed or released meanwhile
    does nothing. A menu or a question can be opened with the keyboard while
    the button is down. Qt then gives the menu the pointer's events, and the
    window behind a question gets none, so the slider would never see the
    release. A preview would stay on the charts, and a step that Qt repeats on
    the track would go on for good. So while the pointer holds the slider, the
    slider looks every `_HOLD_CHECK_MS` whether something has taken the
    pointer, and whether the button is still down (`hold_lost`).

    **Assistive technology is told the setting, not the position**
    (`PL-9QY5`). The slider's position is a count of display steps, such as
    180 for 1.80% sevoflurane, and Qt's own accessible slider reports that
    count. `_SettingSliderAccessible` reports the value the position stands
    for instead, in the setting's own unit.

    Attributes:
        hold: What the held mouse button is doing, or None while no button is
            held on the slider.
        jumping: True only while a press on the track moves the handle to
            the pointer.
        control: The setting this slider sets, which words its value for
            assistive technology.
        decimals: The setting's display resolution, as in
            `SettingReadout.decimals`.
        input_started: Emitted at the start of each input, before the value
            it applies arrives.
        entry_requested: Emitted when Return or Enter is pressed on the
            slider while its handle is not held. It asks for the box in which
            the setting is typed (`ParameterSlider.open_entry`, `PL-LS34`),
            and applies nothing.
        hold_lost: Emitted when the pointer's hold on the slider is over and
            the slider has not seen the release, or can no longer see it.
    """

    input_started = Signal()
    entry_requested = Signal()
    hold_lost = Signal()

    def __init__(self, control: ControlInput, decimals: int) -> None:
        """Build the slider for one setting.

        Args:
            control: The setting this slider sets.
            decimals: The setting's display resolution.
        """

        super().__init__(Qt.Orientation.Horizontal)
        _install_setting_slider_accessibility()
        self.jumping = False
        self.control = control
        self.decimals = decimals
        self.hold: _TrackHold | _HandleHold | _CanceledHold | None = None
        self._ignored_keys: set[int] = set()
        self._ignoring_swipe = False
        # Qt emits `sliderPressed` whatever took the handle: a press on it, a
        # press on the track that moved it to the pointer, or the program. So
        # the hold is recorded there. This connection is the signal's first, so
        # every other listener finds the hold recorded.
        self.sliderPressed.connect(self._record_handle_hold)
        self._hold_check = QTimer(self, interval=_HOLD_CHECK_MS)
        self._hold_check.timeout.connect(self._check_the_hold)

    def setting(self) -> float:
        """Return the setting that the slider's value stands for, in the setting's unit."""

        return slider_value(self.value(), self.decimals)

    def apply_from_assistive_technology(self, setting: float) -> None:
        """Apply a setting that assistive technology asks for, as one input, like a key press.

        A screen reader's own command to set a slider's value arrives here
        in the setting's unit. It is announced first, as each input is, and
        it is ignored while a pointer holds the handle, as a key press is
        (`PL-M3H5`). A setting outside the slider's range is taken as its
        nearest end. A value that is not a finite number is ignored, so no
        adjustment is announced that no value follows.

        Args:
            setting: The setting asked for, in the setting's unit.
        """

        if self.handle_held or not math.isfinite(setting):
            return

        lowest = slider_value(self.minimum(), self.decimals)
        highest = slider_value(self.maximum(), self.decimals)
        position = slider_position(min(max(setting, lowest), highest), self.decimals)
        self.input_started.emit()
        self.setValue(position)

    @property
    def handle_held(self) -> bool:
        """Whether the pointer or the program holds the handle."""

        return isinstance(self.hold, _HandleHold)

    def _record_handle_hold(self) -> None:
        if not self.handle_held:
            self.hold = _HandleHold(
                self.hold.button if self.hold is not None else Qt.MouseButton.NoButton
            )

    def _check_the_hold(self) -> None:
        """Let go of the slider if the pointer has left it, or would release it unseen."""

        if self.hold is None:
            self._hold_check.stop()
            return

        question = QApplication.activeModalWidget()
        blocked = question is not None and not question.isAncestorOf(self)

        if not QGuiApplication.mouseButtons() & self.hold.button:
            self._end_a_lost_hold()
        elif blocked or QApplication.activePopupWidget() is not None:
            self._report_a_lost_hold()

    def _report_a_lost_hold(self) -> None:
        """Say that the hold is lost, and cancel it where no listener has."""

        if not isinstance(self.hold, _CanceledHold):
            self.hold_lost.emit()
            self.cancel_hold()

    def _end_a_lost_hold(self) -> None:
        """Cancel a hold whose release the slider did not see, and end it for Qt's slider too.

        Qt's slider keeps its own record of the part that is pressed, and
        clears it only at a release. Left set, it would let a later drag with
        the right button move the handle and set the value.
        """

        self._report_a_lost_hold()
        self._release_canceled_hold(
            QMouseEvent(
                QEvent.Type.MouseButtonRelease,
                QPointF(),
                QPointF(),
                Qt.MouseButton.LeftButton,
                Qt.MouseButton.NoButton,
                Qt.KeyboardModifier.NoModifier,
            )
        )

    def _release_canceled_hold(self, release: QMouseEvent) -> None:
        """End a canceled hold, applying nothing.

        Args:
            release: The release that Qt's slider sees. Its signals are
                blocked, so it only stops counting the handle as pressed.
        """

        self.hold = None

        with QSignalBlocker(self):
            super().mouseReleaseEvent(release)

    def note_preview(self) -> None:
        """Record that the hold on the handle has asked for a preview."""

        if isinstance(self.hold, _HandleHold):
            self.hold = replace(self.hold, previewed=True)

    def end_hold(self) -> bool:
        """Record that nothing is held any more, and return whether the hold owes a preview's end.

        The card calls this when Qt says that the handle was released, before
        it applies the released value, so that the frame drawn for that value
        already finds the handle free.
        """

        previewed = isinstance(self.hold, _HandleHold) and self.hold.previewed
        self.hold = None

        return previewed

    def cancel_hold(self) -> bool:
        """End a hold on the handle or the track, and return whether it owes a preview's end.

        The handle goes back to the value the slider holds, and no signal is
        emitted, so nothing is applied. A step that Qt was repeating on the
        track stops (`PL-0VY7`). Until the mouse button is released, a move of
        the pointer moves nothing, and the release applies nothing. A handle
        that the program holds has no release to wait for, so it is free at
        once. A slider that nothing holds is left as it is.

        Each platform ends a pointer gesture in this way when something takes
        it away. Android's `MotionEvent.ACTION_CANCEL` says "You should not
        perform any action that you normally would as a result of this
        gesture", and `PL-HPD0` lists the other sources.

        Returns:
            True where the hold had asked for a preview. The caller then ends
            it, unless the run already has.
        """

        if self.hold is None or isinstance(self.hold, _CanceledHold):
            return False

        previewed = isinstance(self.hold, _HandleHold) and self.hold.previewed
        button = self.hold.button
        self.hold = None if button == Qt.MouseButton.NoButton else _CanceledHold(button)
        self.setRepeatAction(QSlider.SliderAction.SliderNoAction)

        with QSignalBlocker(self):
            self.setSliderPosition(self.value())
            self.setSliderDown(False)

        return previewed

    def keyPressEvent(self, event: QKeyEvent) -> None:  # Qt spells this in camelCase.
        if self.handle_held:
            self._ignored_keys.add(event.key())
            event.accept()
            return

        if event.isAutoRepeat() and event.key() in self._ignored_keys:
            event.accept()
            return

        self._ignored_keys.discard(event.key())

        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            # Qt's slider takes no action on Return, so the key is free to
            # open the box, as Return opens a Blender number field for typing.
            if not event.isAutoRepeat():
                self.entry_requested.emit()

            event.accept()
            return

        if not event.isAutoRepeat():
            self.input_started.emit()

        super().keyPressEvent(event)

    def keyReleaseEvent(self, event: QKeyEvent) -> None:  # Qt spells this in camelCase.
        if not event.isAutoRepeat():
            self._ignored_keys.discard(event.key())

        super().keyReleaseEvent(event)

    def wheelEvent(self, event: QWheelEvent) -> None:  # Qt spells this in camelCase.
        # A mouse wheel sends each notch as an event with no scroll phase. A
        # trackpad swipe sends one event that begins the gesture and then many
        # small ones, its momentum included, so it is announced only where it
        # begins and is one adjustment however far it moves the value.
        starts = event.phase() in (Qt.ScrollPhase.NoScrollPhase, Qt.ScrollPhase.ScrollBegin)

        if starts:
            self._ignoring_swipe = False

        if self.handle_held or self._ignoring_swipe:
            self._ignoring_swipe = event.phase() not in (
                Qt.ScrollPhase.NoScrollPhase,
                Qt.ScrollPhase.ScrollEnd,
            )
            event.accept()
            return

        if starts:
            self.input_started.emit()

        super().wheelEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # Qt spells this in camelCase.
        if event.buttons() != event.button():
            # Another button is already down, so this press is ignored.
            event.accept()
            return

        if self.hold is not None:
            # No button was down, so the hold before is over, and its release
            # never arrived.
            self._end_a_lost_hold()

        self._hold_check.start()
        self.input_started.emit()
        button = event.button().value
        moves_to_pointer = self.style().styleHint(
            QStyle.StyleHint.SH_Slider_AbsoluteSetButtons, None, self
        )

        if button & moves_to_pointer != button:
            self._press_as_qt_does(event)
            return

        options = QStyleOptionSlider()
        self.initStyleOption(options)
        pressed = self.style().hitTestComplexControl(
            QStyle.ComplexControl.CC_Slider, options, event.position().toPoint(), self
        )

        if pressed != QStyle.SubControl.SC_SliderHandle:
            self.jumping = True

            try:
                self._press_as_qt_does(event)
            finally:
                self.jumping = False

            return

        held = self.value()
        handle = self._handle_rect()

        with QSignalBlocker(self):
            super().mousePressEvent(event)
            self.setValue(held)

        if self.isSliderDown():
            self.hold = _HandleHold(event.button(), event.position().toPoint().x() - handle.x())
            self.sliderPressed.emit()

    def _press_as_qt_does(self, event: QMouseEvent) -> None:
        """Let Qt handle a press, and record the hold it began.

        The press counts as a hold on the track until Qt says that the handle
        is down (`sliderPressed`). Qt refuses a press with a button that does
        nothing to a slider, so no hold begins there. Qt sets its repeat after
        the first step has been applied, so the repeat is stopped here where
        applying that step canceled the hold.
        """

        self.hold = _TrackHold(event.button())
        super().mousePressEvent(event)

        if not event.isAccepted():
            self.hold = None
        elif isinstance(self.hold, _CanceledHold):
            self.setRepeatAction(QSlider.SliderAction.SliderNoAction)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # Qt spells this in camelCase.
        if isinstance(self.hold, _CanceledHold):
            event.accept()
            return

        if not isinstance(self.hold, _HandleHold) or self.hold.grab_offset is None:
            super().mouseMoveEvent(event)
            return

        options = QStyleOptionSlider()
        self.initStyleOption(options)
        groove = self.style().subControlRect(
            QStyle.ComplexControl.CC_Slider, options, QStyle.SubControl.SC_SliderGroove, self
        )
        handle_width = self._handle_rect().width()
        span = groove.width() - handle_width
        handle_left = event.position().toPoint().x() - self.hold.grab_offset - groove.x()
        self.setSliderPosition(
            QStyle.sliderValueFromPosition(
                self.minimum(), self.maximum(), handle_left, span, options.upsideDown
            )
        )
        event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # Qt spells this in camelCase.
        if self.hold is None or event.button() != self.hold.button:
            # Another button than the one that holds the slider was let go.
            event.accept()
            return

        self._hold_check.stop()
        # Qt's slider ignores a release while another button is down, so it is
        # told of none.
        release = QMouseEvent(
            event.type(),
            event.position(),
            event.globalPosition(),
            event.button(),
            Qt.MouseButton.NoButton,
            event.modifiers(),
        )
        event.accept()

        if isinstance(self.hold, _CanceledHold):
            self._release_canceled_hold(release)
            return

        super().mouseReleaseEvent(release)
        self.hold = None

    def _handle_rect(self) -> QRect:
        """Return the handle's rectangle, in this slider's pixels, as the style draws it."""

        options = QStyleOptionSlider()
        self.initStyleOption(options)

        return self.style().subControlRect(
            QStyle.ComplexControl.CC_Slider, options, QStyle.SubControl.SC_SliderHandle, self
        )


class _SettingSliderValue(QAccessibleValueInterface):
    """Tell assistive technology a setting slider's value in the setting's unit, never its position.

    Each platform's bridge reads a different part of a slider's accessible
    interface, as Qt 6.10's source shows (read 2026-11-23). On macOS,
    VoiceOver's value is `currentValue` turned into text, and a value it sets
    arrives as a number (`qcocoaaccessibility.mm`, `getValueAttribute`;
    `qcocoaaccessibilityelement.mm`, `accessibilitySetValue`). On Linux,
    AT-SPI reads and sets `currentValue`, its bounds and its step as numbers
    (`atspiadaptor.cpp`, `AtSpiAdaptor::valueInterface`). On Windows, UI
    Automation reads the value pattern's text from `text(QAccessible.Text.Value)`
    and the range from the numbers (`qwindowsuiavalueprovider.cpp`,
    `qwindowsuiarangevalueprovider.cpp`).

    So the numbers here are in the setting's unit, and
    `_SettingSliderAccessible` gives the readout's own text as the value
    text. The value text then carries the unit where a platform reads it, as
    the slider pattern's `aria-valuetext` does where a number alone is not
    understandable (W3C WAI-ARIA Authoring Practices, Slider Pattern, read
    2026-11-23). macOS reads only the number, so `ParameterSlider` puts the
    unit in the slider's accessible name as well.

    This is an object of its own, not a second base class of
    `_SettingSliderAccessible`. A Python class with two wrapped Qt bases holds
    two C++ objects, and Qt's `interface_cast` then received the widget
    interface's address where it asked for the value interface's. A platform
    bridge calling `currentValue` through that address would have called
    another method of the widget interface (measured 2026-11-23, PySide6 6.12).
    """

    def __init__(self, slider: _SettingSlider) -> None:
        """Describe one setting slider's value.

        Args:
            slider: The slider described.
        """

        super().__init__()
        self._slider = slider

    def currentValue(self) -> float:  # Qt spells this in camelCase.
        """Return the setting in force at the slider, in the setting's unit."""

        return self._slider.setting()

    def setCurrentValue(self, value: object) -> None:  # Qt spells this in camelCase.
        """Apply a setting that assistive technology asks for, in the setting's unit."""

        if isinstance(value, int | float):
            self._slider.apply_from_assistive_technology(float(value))

    def minimumValue(self) -> float:  # Qt spells this in camelCase.
        """Return the slider's lowest setting, in the setting's unit."""

        return slider_value(self._slider.minimum(), self._slider.decimals)

    def maximumValue(self) -> float:  # Qt spells this in camelCase.
        """Return the slider's highest setting, in the setting's unit."""

        return slider_value(self._slider.maximum(), self._slider.decimals)

    def minimumStepSize(self) -> float:  # Qt spells this in camelCase.
        """Return one step of the slider, in the setting's unit."""

        return slider_value(1, self._slider.decimals)


class _SettingSliderAccessible(QAccessibleWidget):
    """Describe a setting slider to assistive technology, with its value in the setting's unit.

    The value is `_SettingSliderValue`, and the value text is the text the
    readout beside the slider prints, from `setting_value_text`.
    """

    def __init__(self, slider: _SettingSlider) -> None:
        """Describe one setting slider.

        Args:
            slider: The slider described.
        """

        super().__init__(slider, QAccessible.Role.Slider)
        self._slider = slider
        self._value = _SettingSliderValue(slider)

    # PySide6's stub types the C++ `void *` result as `int`. The binding turns
    # a returned wrapper into its C++ object's address, which Qt then casts to
    # the value interface. A number returned here crashed the process.
    def interface_cast(self, interface: QAccessible.InterfaceType) -> object:  # type: ignore[override]
        """Return the value object's address for `ValueInterface`, and Qt's result otherwise."""

        if interface is QAccessible.InterfaceType.ValueInterface:
            return self._value

        return QAccessibleWidget.interface_cast(self, interface)

    def text(self, kind: QAccessible.Text) -> str:
        """Return the setting as its readout prints it, or Qt's own text for anything else."""

        if kind is QAccessible.Text.Value:
            return setting_value_text(self._slider.control, self._slider.setting())

        return QAccessibleWidget.text(self, kind)


def _setting_slider_accessible(key: str, widget: QObject) -> _SettingSliderAccessible | None:
    """Return the accessible interface for a setting slider, and nothing for any other object.

    Qt asks each installed factory for an object's interface, once per class
    name from the object's own class up to `QObject`, and keeps the first
    interface returned. Returning `None` leaves every other object to Qt.

    Args:
        key: The class name Qt is asking about.
        widget: The object Qt is describing.

    Returns:
        The setting slider's interface, or `None`.
    """

    if isinstance(widget, _SettingSlider):
        return _SettingSliderAccessible(widget)

    return None


# Whether `_setting_slider_accessible` is installed. Qt keeps one list of
# factories for the process, so one installation serves every slider.
_accessibility_installed = False


def _install_setting_slider_accessibility() -> None:
    """Install `_setting_slider_accessible` the first time a setting slider is built.

    PySide6 installs a factory only once a `QApplication` exists, and a
    widget cannot be built before one, so the first slider is the earliest
    point that is always late enough. A probe on 2026-11-23 under PySide6
    6.12 found a factory installed before the `QApplication` never called.
    """

    global _accessibility_installed

    if _accessibility_installed:
        return

    QAccessible.installFactory(_setting_slider_accessible)
    _accessibility_installed = True


class _SettingEntry(QLineEdit):
    """The box under a setting's slider, in which the setting can be typed (`PL-LS34`).

    `ParameterSlider` says what the box's text does. This class reports the
    three things that a `QLineEdit` has no signal for: Escape, the focus
    leaving the box, and the box being hidden by the program rather than by
    the window system. It also remembers the text, the selection and the
    cursor that the box last held, so that `put_back` can restore them after
    an entry the box refuses (`PL-YXBZ`).

    Args:
        escape: Called on Escape. It returns whether it used the key. A key it
            did not use goes on to the box's parents, as Qt passes on any key
            a widget does not take.
        left: Called with the reason each time the focus leaves the box.
        hidden: Called when the box, or a widget that holds it, is hidden.
            A window that the window system minimizes is not reported,
            because the box is shown again as it was.
    """

    def __init__(
        self,
        *,
        escape: Callable[[], bool],
        left: Callable[[Qt.FocusReason], None],
        hidden: Callable[[], None],
    ) -> None:
        super().__init__()
        self._escape = escape
        self._left = left
        self._hidden = hidden
        # The text, selection anchor and cursor that `put_back` restores.
        self._kept = ("", 0, 0)
        # A move of the cursor or the selection within the kept text is kept
        # as it happens. A change of the text is kept only by `keep`, once the
        # box's owner has accepted it.
        self.cursorPositionChanged.connect(self._keep_unless_text_changed)
        self.selectionChanged.connect(self._keep_unless_text_changed)

    def show_text(self, text: str) -> None:
        """Write the program's own text into the box, without a signal, and keep it."""

        with QSignalBlocker(self):
            self.setText(text)

        self.keep()

    def keep(self) -> None:
        """Remember the box's text, selection and cursor as they are now, for `put_back`."""

        cursor = self.cursorPosition()
        anchor = cursor

        if self.hasSelectedText():
            start = self.selectionStart()
            anchor = self.selectionEnd() if cursor == start else start

        self._kept = (self.text(), anchor, cursor)

    def put_back(self) -> None:
        """Restore the text, selection and cursor last kept, without a signal.

        The box's undo history is cleared, as by any `setText`.
        """

        text, anchor, cursor = self._kept

        with QSignalBlocker(self):
            self.setText(text)
            self.setSelection(anchor, cursor - anchor)

    def _keep_unless_text_changed(self) -> None:
        if self.text() == self._kept[0]:
            self.keep()

    def fit_to(self, widest: str) -> None:
        """Let the box grow no wider than it needs to show `widest` and one more digit.

        The width is worked out as `QLineEdit.sizeHint` works out its own, for
        this text rather than for 17 characters, so the platform's frame and
        margins are counted.
        """

        margins = self.textMargins()
        text_px = self.fontMetrics().horizontalAdvance(f"{widest}0")
        # `QLineEditPrivate::horizontalMargin`, which Qt adds on each side of
        # the text and does not expose.
        inner_px = text_px + margins.left() + margins.right() + 2 * 2
        option = QStyleOptionFrame()
        self.initStyleOption(option)
        size = self.style().sizeFromContents(
            QStyle.ContentsType.CT_LineEdit, option, QSize(inner_px, self.sizeHint().height()), self
        )
        self.setMaximumWidth(size.width())

    def keyPressEvent(self, event: QKeyEvent) -> None:  # Qt spells this in camelCase.
        if event.key() == Qt.Key.Key_Escape and self._escape():
            event.accept()
            return

        super().keyPressEvent(event)

    def focusOutEvent(self, event: QFocusEvent) -> None:  # Qt spells this in camelCase.
        super().focusOutEvent(event)
        self._left(event.reason())

    def hideEvent(self, event: QHideEvent) -> None:  # Qt spells this in camelCase.
        super().hideEvent(event)

        if not event.spontaneous():
            self._hidden()


class _PressWatch(QObject):
    """Reports each mouse press in a window while it watches, with the widget pressed.

    A setting's box applies its typed value at a click anywhere outside it,
    as Blender's number field does (`ParameterSlider`, `PL-LS34`). A click on
    a control that takes no focus moves no focus, which is how a button and a
    slider behave on macOS. So the box cannot learn of that click from its
    focus, and this watch reports it instead. It watches the window rather
    than the application, so that it reads the few events sent to the window
    and not every event the application handles. A window receives a press
    before the widget under the pointer does, and before Qt moves the focus,
    so the box answers the press before any focus leaves it.

    Args:
        box: The widget whose own presses are not reported.
        pressed: Called with the widget under the pointer, or None where the
            press is on no widget of this application.
    """

    def __init__(self, box: QWidget, pressed: Callable[[QWidget | None], None]) -> None:
        super().__init__(box)
        self._box = box
        self._pressed = pressed
        self._window: QObject | None = None

    def watch(self, watching: bool) -> None:
        """Start or stop watching the window that holds the box."""

        window = self._box.window().windowHandle() if watching else None

        if window is self._window:
            return

        if self._window is not None and isValid(self._window):
            self._window.removeEventFilter(self)

        self._window = window

        if window is not None:
            window.installEventFilter(self)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # Qt spells this in camelCase.
        if event.type() == QEvent.Type.MouseButtonPress and isinstance(event, QMouseEvent):
            target = QApplication.widgetAt(event.globalPosition().toPoint())

            if target is None or not (target is self._box or self._box.isAncestorOf(target)):
                self._pressed(target)

        return False


class AfterMouseRelease(QObject):
    """Calls back once the mouse button held down now is released and its release is handled.

    A setting's box reports text it drops at the press of a click outside it
    (`ParameterSlider`), and the run's banner then opens above the Areas and
    moves them down. Shown at the press, the banner would move the button
    under the pointer before the release, so the click would miss it or land
    on what moved there instead. It would also be cleared at once by a click
    that applies something, such as Start (`RunView._apply_setting`). So the
    run waits for this callback. It watches the whole application rather than
    one window, because a press can open a pop-up that receives the release.
    A key press ends the wait too, so a release that never arrives, such as
    one lost to another application, does not hold the report back for good.

    Args:
        parent: The object whose lifetime bounds the wait.
        done: Called once the release has been handled.
    """

    def __init__(self, parent: QObject, done: Callable[[], None]) -> None:
        super().__init__(parent)
        self._done = done
        self._waiting = False

    def wait(self) -> None:
        """Call `done` after the next mouse release or key press, once that event is handled."""

        application = QApplication.instance()

        if self._waiting or application is None:
            return

        self._waiting = True
        application.installEventFilter(self)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # Qt spells this in camelCase.
        if self._waiting and event.type() in (QEvent.Type.MouseButtonRelease, QEvent.Type.KeyPress):
            self._waiting = False
            application = QApplication.instance()

            if application is not None:
                application.removeEventFilter(self)

            QTimer.singleShot(0, self, self._done)

        return False


class EntryNote(QFrame):
    """A note shown below a box, drawn over what lies under it, so it takes no room in any layout.

    A setting's box shows one when Return is pressed on text that is not one
    of the slider's steps (`ParameterSlider`, `PL-KCQX`). Microsoft's Windows
    guidelines show such a note as a balloon below the box: "Use balloons for
    non-critical, single-point user input problems detected while in a text
    box", because "Balloons don't require available screen space or the
    dynamic layout that is required to display in-place messages", and
    "Display balloons below their owner control" ("Error messages" and
    "Balloons", learn.microsoft.com, read 2026-11-29). A line in the card's
    layout pushed the plots below out of their Areas.

    The note is a child of the box's window, placed by hand and raised above
    the window's other children, so it is drawn whole even where the box's
    Area is short. It lets every mouse event through to what lies under it.
    It follows the box when the page moves under it, such as when a run's
    banner opens above the Areas, and hides when the box or a widget around
    it hides. A wheel turn, a mouse press or a resize of the window hides it,
    because each can scroll the box out of view or move it under the pointer.
    Its owner hides it too, when the text changes or the box closes. The text
    is plain text, so typed text that looks like a tag, such as "<b>6.5", is
    shown as it was typed.

    Attributes:
        label: The note's text.
        dismissed: Emitted when a note that was showing hides.
        placed: Emitted each time the note is placed beside its box.
    """

    dismissed = Signal()
    placed = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("entryNote")
        self.setStyleSheet(entry_note_stylesheet(self.objectName()))
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.label = styled_label("", color=INK, wrap=True)
        self.label.setTextFormat(Qt.TextFormat.PlainText)
        column = QVBoxLayout(self)
        column.setContentsMargins(PANEL_PADDING, PANEL_PADDING, PANEL_PADDING, PANEL_PADDING)
        column.addWidget(self.label)
        self._anchor: QWidget | None = None
        self._watched: tuple[QObject, ...] = ()
        self.setHidden(True)

    def show_below(self, anchor: QWidget, text: str) -> None:
        """Show `text` below `anchor`, inside the window, over what lies there.

        The note is `ENTRY_NOTE_WIDTH` wide, or wider where one word of
        `text` is longer than that, such as a long run of typed digits, so
        that the word is not cut off. It is never wider than the window, and a
        word wider than the window is cut off at the window's edge. The note
        keeps to the window: it is moved left where it would pass the window's
        right edge, and it is shown above `anchor` where there is no room
        below.
        """

        window = anchor.window()

        if self.parentWidget() is not window:
            self.setParent(window)

        self.label.setText(text)
        self._anchor = anchor
        self._place()
        self.setHidden(False)
        self.raise_()
        ancestors: list[QObject] = []
        widget: QWidget | None = anchor

        while widget is not None and widget is not window:
            ancestors.append(widget)
            widget = widget.parentWidget()

        handle = window.windowHandle()
        self._watch((*ancestors, *(() if handle is None else (handle,))))

    def hide_note(self) -> None:
        """Hide the note, clear its text, stop watching, and say so if it was showing.

        The text is cleared so that a hidden note holds no refusal that is
        no longer true.
        """

        showing = not self.isHidden()
        self.setHidden(True)
        self.label.clear()
        self._anchor = None
        self._watch(())

        if showing:
            self.dismissed.emit()

    def _place(self) -> None:
        """Size the note for its text and put it below its box, or above where there is no room."""

        anchor = self._anchor

        if anchor is None:
            return

        window = anchor.window()
        width = min(max(ENTRY_NOTE_WIDTH, self.minimumSizeHint().width()), window.width())
        self.setFixedWidth(width)
        self.setFixedHeight(self.heightForWidth(width))
        top_left = anchor.mapTo(window, QPoint(0, 0))
        below = top_left.y() + anchor.height()
        room_below = below + self.height() <= window.height()
        y = below if room_below else max(0, top_left.y() - self.height())
        x = max(0, min(top_left.x(), window.width() - width))
        self.move(x, y)
        self.placed.emit()

    def _watch(self, watched: tuple[QObject, ...]) -> None:
        for old in self._watched:
            if isValid(old):
                old.removeEventFilter(self)

        self._watched = watched

        for new in watched:
            new.installEventFilter(self)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # Qt spells this in camelCase.
        if isinstance(watched, QWidget):
            if event.type() == QEvent.Type.Hide:
                self.hide_note()
            elif event.type() in (QEvent.Type.Move, QEvent.Type.Resize):
                self._place()
        elif event.type() in (QEvent.Type.Wheel, QEvent.Type.MouseButtonPress, QEvent.Type.Resize):
            self.hide_note()

        return False


class NoteButton(QPushButton):
    """A round "i" button that shows a short line of text under its row, and hides it again.

    The line is supplementary text that a user opens when they want it, such
    as the name of the agent's ISO 5360 color (`RunView`, `PL-029`). A tooltip
    cannot carry it alone, because a tooltip opens only on hover and so never
    opens on a touch screen. Nielsen Norman Group's "Tooltip Guidelines"
    (Kendrick, 2019) name the touch alternative: text that a touch or a click
    on an "i" icon opens.

    The button is a disclosure button, as the W3C ARIA Authoring Practices
    Guide describes one. A click, a tap, Space or Enter shows the line, and
    the same again hides it. Qt's push button answers Enter only in a dialog,
    so this class answers Enter itself. It ignores the repeats that a held
    Enter sends, as Qt ignores them for Space, so a held key cannot open and
    close the line over and over. The button is checkable, so a screen reader
    is told whether the line is showing. A screen reader also reads the line
    when the line opens (`announce`).

    The owner lays the line out under the button's row, so the line moves what
    lies below it rather than covering it. `docs/INTERFACE.md` § "No required
    value may be covered" forbids a floating note over a run's values, and
    those lie under the transport row.

    The button is `NOTE_BUTTON_SIDE` px square, the 24 px target that WCAG 2.2
    SC 2.5.8 asks for. It draws a `FocusRing` while it has the keyboard focus.

    Attributes:
        note: The line that the button shows and hides, hidden at first. The
            button's owner places it in a layout.
        focus_ring: The ring drawn while the button has the keyboard focus.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(NOTE_BUTTON_TEXT, parent)
        self.setCheckable(True)
        self.setFixedSize(NOTE_BUTTON_SIDE, NOTE_BUTTON_SIDE)
        self.setStyleSheet(note_button_stylesheet())
        self.focus_ring = FocusRing(self, radius=NOTE_BUTTON_SIDE // 2, inset=CONTROL_BORDER_WIDTH)
        # The line does not wrap. A label that wraps makes every layout that
        # holds it trade height for width, even while it is hidden, and that
        # moved where the dashboard's Areas settle at a given window size
        # (measured 2026-12-10). The line is shorter than the row of controls
        # above it, so it has room on one line.
        self.note = styled_label("", color=INK)
        self.note.setHidden(True)
        self.toggled.connect(self._show_note)

    def set_note(self, text: str) -> None:
        """Set the line's text. A line that is showing shows the new text at once.

        Args:
            text: The line, in plain text.
        """

        self.note.setText(text)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # Qt spells this in camelCase.
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if not event.isAutoRepeat():
                self.click()

            event.accept()
        else:
            super().keyPressEvent(event)

    def _show_note(self, shown: bool) -> None:
        """Show the line when the button is checked, and hide it when it is not."""

        self.note.setHidden(not shown)

        if shown:
            announce(self, self.note.text(), interrupt=False)


@dataclass(frozen=True, slots=True)
class _OpenEntry:
    """What a setting's open box holds beyond its text.

    Closing the box drops the whole value, so nothing of one entry is left
    for the next (`PL-QYCN`).

    Attributes:
        edited: Whether the box holds text the user typed, and not the
            setting in force.
        previewed: The slider position whose preview the text draws, or None
            where it draws none.
        nearest: The slider positions nearest a refused number, which the
            list beside the note offers. It is empty where there are none.
    """

    edited: bool = False
    previewed: int | None = None
    nearest: tuple[int, ...] = ()


class ParameterSlider(QWidget):
    """One setting: its name, its gloss, the value in force and an integer slider under it.

    The slider spans `slider_position(minimum)` to `slider_position(maximum)`
    in steps of one count. One count is the control's display resolution, so
    the value the slider emits and the value printed above it are the same
    number (`PL-25KS`, decision D4). The value label shows the settings in
    force. `set_setting` writes it from the snapshot that a frame was drawn
    from. On a halt that no frame follows, it writes the label from the
    controller's own settings instead (`PL-85LJ`). So after a refused
    setting, or a drag that halted the run, the control shows what the
    simulation is actually running at.

    The value has a row of its own above the slider, so the slider takes the
    card's whole width, and a printed value that gains or loses a digit
    never moves the slider under the pointer. The slider is never shorter than
    `PARAMETER_SLIDER_LEAST_LENGTH`, so the card's least width holds it
    (`PL-V4Q8`). The name and its gloss break between words when the card is
    narrow, so a long name such as "Sevoflurane vaporizer" does not set the
    card's least width. The value and its unit never break (`PL-D5J4`).

    **A pointer drag applies on release, and previews until then**
    (`PL-5B1N`, project owner, 2026-09-27, ratified). While the thumb is held,
    the run keeps its current setting. The slider reports where the thumb
    stands through `preview_moved`, so the chart can draw the trajectory that
    setting would give. Releasing the thumb applies the value once, through
    `value_changed`, and then ends the preview through `preview_ended`. In
    that order, the frame drawn at the release shows the run under its new
    setting and no preview. So the value applied at the release is marked
    `DialInput.RELEASE`, and its frame is the one that ends the preview. A
    release ends a preview only where one started. A left click on the track
    under macOS moves the handle to the pointer and marks it held, but starts
    no preview, so its release draws no second frame. Qt itself would apply the value only after
    `sliderReleased`, so `_on_thumb_released` applies it first. A key press,
    a wheel step or a click on the groove is one discrete input, so it
    applies at once and previews nothing. Qt's slider tracking is switched
    off to give exactly that split. With tracking off, `valueChanged` fires
    on release for a drag and at once for every other input.

    A click on the groove steps one count under Fusion and moves the handle
    to the pointer on macOS, as each platform's style says. Either way it
    applies at once and draws no preview. Under Fusion, holding the button
    there repeats the step, and each step applies. On macOS, where the
    handle has moved to the pointer, moving the pointer with the button
    still down is a drag, and it previews as one (`_SettingSlider`,
    `PL-57LD`).

    **A value typed in the box in the slider's place previews until it is
    applied** (`PL-LS34`). So a user who works from the keyboard, or who
    cannot drag, can see what a change would do before making it, as WCAG 2.2
    SC 2.1.1 and SC 2.5.7 ask. The box is hidden until it is asked for, so it
    takes no room on the card. Return on the slider, or a click on the value
    above it, opens it in the slider's place, as a click or Return turns a
    Blender number field into a text field where it stands (Blender manual,
    "Input Fields", read 2026-11-28 and 2026-11-29). It opens with
    the setting in force selected and has the focus. It closes once its
    value is applied or dropped, and the focus then goes back to the slider
    if the box had it. The box shows the setting in force until the
    user types in it. While it holds one of the slider's steps
    (`typed_setting_position`) that differs from the setting in force, the
    box reports that value through `preview_moved`, as a held thumb does.
    The value above the slider stays the setting in force. Return applies the
    typed value once, and so does a click anywhere outside the box or a Tab
    out of it, as Blender's number field applies its value at a click
    outside it. The applied value is marked `DialInput.RELEASE` where it was
    previewed, and the preview then ends. Escape drops the typed value: the
    preview ends and nothing is applied. While the box holds text that is not
    a step, it draws no preview and shows nothing more. Return then applies
    nothing, keeps the text selected in the open box, and shows a note below
    the box over what lies there, which names what is wrong with the text and
    the range and step (`EntryNote`). A click outside or a Tab drops the text
    and emits `entry_refused`, so the run's banner says the setting did not
    change (`PL-KCQX`). A typed value also ends when the program moves the
    focus or hides the box, such as when the Area has no room for it, and
    when the run starts over (`cancel_hold`). The window losing the focus to
    another application ends nothing, because the focus comes back to the
    box.

    Attributes:
        slider: The integer slider.
        name_label: The setting's name.
        qualifier_label: The gloss under the name, hidden where the setting
            has none. No spacer keeps the line open, because the four
            controls have unequal heights by design (`SettingReadout`).
        value_label: The setting as the snapshot prints it.
        secondary_label: The setting in its second unit, beside the value
            and shown only where the setting has one, which is the delivered
            dial's MAC multiple.
        entry: The box in which the setting can be typed.
        entry_row: The row that holds the box and its unit. It is hidden
            until the box is opened, and the slider is hidden while it shows.
        entry_unit_label: The setting's unit, beside the box.
        entry_note: The note below the box, shown over what lies under it
            after Return on text that is not a step (`EntryNote`).
        adjustment_started: Emitted at the start of each input on the
            slider, so the run can mark one adjustment before the values
            arrive: a press, a key press that is not a held key's repeat, or
            a wheel notch. It is also emitted just before a typed value is
            applied.
        value_changed: Emitted with the decoded value when the user
            applies one, and whether a frame follows it (`DialInput`): on
            releasing a dragged thumb, at once for a key, a wheel step or
            a click on the groove, and when a typed value is applied.
            `set_setting` never emits it.
        preview_moved: Emitted with the decoded value at the held thumb's
            position, when the thumb is pressed and each time it moves. A
            press on the groove emits it only once the held thumb moves. It
            is also emitted each time the box comes to hold a step that
            differs from the setting in force.
        preview_ended: Emitted when a held thumb that started a preview is
            released, after `value_changed` has applied the value. It is
            also emitted when the program lets go of the thumb, which applies
            nothing (`let_go`), and when the box's preview ends, after any
            value the box applies.
        entry_refused: Emitted with the banner's first half after the box
            has dropped what it held. That is a refusal
            (`typed_setting_refusal`) when the box held text that is not a
            step, and a step not applied (`typed_setting_unapplied`) when the
            program closed the box while it held a step other than the
            setting in force.
    """

    adjustment_started = Signal()
    value_changed = Signal(float, object)
    preview_moved = Signal(float)
    preview_ended = Signal()
    entry_refused = Signal(str)

    def __init__(self, setting: SettingReadout, parent: QWidget | None = None) -> None:
        """Build the control and write it from `setting`.

        Args:
            setting: The control as drawn this tick.
            parent: The Qt parent.
        """

        super().__init__(parent)
        self.setObjectName("parameterPanel")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(panel_stylesheet(self.objectName()))
        # True only while `_on_thumb_released` applies the released value.
        self._releasing = False
        # The setting's name and unit, and the run's name while runs are
        # compared, which `_write_accessible_name` puts together.
        self._setting_name = (setting.name, setting.unit)
        self._run_name: str | None = None
        self.name_label = styled_label(setting.name, color=INK, bold=True, wrap=True)
        self.qualifier_label = styled_label(
            setting.qualifier, color=MUTED, size_px=PARAMETER_QUALIFIER_SIZE, italic=True, wrap=True
        )
        self.slider = _SettingSlider(setting.control, setting.decimals)
        self.slider.setSingleStep(1)
        self.slider.setPageStep(1)
        self.slider.setTracking(False)
        self.slider.setStyleSheet(slider_stylesheet())
        self.slider.setMinimumWidth(PARAMETER_SLIDER_LEAST_LENGTH)
        FocusRing(self.slider)
        self.value_label = styled_label(setting.value_text, color=INK)
        self.secondary_label = styled_label(
            setting.secondary, color=MUTED, size_px=METRIC_SECONDARY_VALUE_SIZE
        )
        # The setting as this tick wrote it, which the box reads its range and
        # the setting in force from.
        self._setting = setting
        self._open_entry: _OpenEntry | None = None
        self.entry = _SettingEntry(
            escape=self._on_entry_escape, left=self._on_entry_left, hidden=self._on_entry_hidden
        )
        # An entry field paints its fill and its text from the palette, which
        # follows the host's appearance unless the field declares this
        # interface's colors (`PL-R51H`).
        declare_interface_colours(self.entry)
        self.entry_unit_label = styled_label(setting.unit, color=INK)
        self.entry_note = EntryNote()
        # The words of the steps in `_OpenEntry.nearest`, as the list shows them.
        self._nearest_texts = QStringListModel(self)
        self.nearest_steps = QCompleter(self._nearest_texts, self)
        self.nearest_steps.setCompletionMode(QCompleter.CompletionMode.UnfilteredPopupCompletion)
        self.nearest_steps.setWidget(self.entry)
        # Qt builds the list and the completer deletes it. A list built here
        # would be a window that Python made, which the test run deletes as
        # well at its end, and the second deletion crashes it (`PL-CW51`).
        nearest_list = self.nearest_steps.popup()
        assert nearest_list is not None, "a completer builds its list when asked for it"
        self.nearest_list = nearest_list
        # A list paints its rows from the palette (`declare_interface_colours`).
        declare_interface_colours(self.nearest_list)
        # Installed after the completer's own filter, so it sees a key first.
        self.nearest_list.installEventFilter(self)
        self._presses = _PressWatch(self.entry, self._on_press_outside_entry)

        column = QVBoxLayout(self)
        column.setContentsMargins(PANEL_PADDING, PANEL_PADDING, PANEL_PADDING, PANEL_PADDING)
        column.addWidget(self.name_label)
        column.addWidget(self.qualifier_label)
        row = QHBoxLayout()
        row.addWidget(self.value_label)
        row.addWidget(self.secondary_label)
        row.addStretch(1)
        column.addLayout(row)
        column.addWidget(self.slider)
        self.entry_row = QWidget()
        entry_row = QHBoxLayout(self.entry_row)
        entry_row.setContentsMargins(0, 0, 0, 0)
        entry_row.addWidget(self.entry)
        entry_row.addWidget(self.entry_unit_label)
        entry_row.addStretch(1)
        self.entry_row.setHidden(True)
        column.addWidget(self.entry_row)
        self.value_label.installEventFilter(self)
        self.entry.installEventFilter(self)

        self.slider.input_started.connect(self._on_slider_input_started)
        self.slider.entry_requested.connect(self.open_entry)
        self.slider.hold_lost.connect(self.let_go)
        # A screen reader that sets the box's text, through UI Automation or
        # the macOS accessibility interface, writes it with setText, which
        # emits textChanged and not textEdited. So every change counts as the
        # user's except the box's own writes, which block the signal.
        self.entry.textChanged.connect(self._on_entry_edited)
        self.entry.returnPressed.connect(self._on_entry_return)
        # The box's hint is the note's text while the note shows, so it is
        # written again whenever the note hides, whatever hid it.
        self.entry_note.dismissed.connect(self._name_entry)
        # The list belongs to the note, so whatever hides the note hides it.
        self.entry_note.dismissed.connect(self.nearest_list.hide)
        # The list keeps beside the note when the note follows its box.
        self.entry_note.placed.connect(self._keep_nearest_list_beside_note)
        self.nearest_steps.activated.connect(self._on_nearest_step_selected)
        application = QApplication.instance()

        if isinstance(application, QApplication):
            application.focusChanged.connect(self._on_focus_moved_past_list)
        # The note's parent is the window, which outlives this card.
        self.destroyed.connect(self.entry_note.deleteLater)
        self.slider.sliderPressed.connect(self._on_thumb_pressed)
        self.slider.sliderMoved.connect(self._on_thumb_moved)
        self.slider.sliderReleased.connect(self._on_thumb_released)
        self.slider.valueChanged.connect(self._on_slider_moved)
        self.set_setting(setting)

    def name_run(self, run_name: str | None) -> None:
        """Name the run in the slider's accessible name while runs are compared.

        Each compared run has a row of the same four sliders. A screen reader
        that moves from one row to the next would otherwise hear two sliders
        with the same name, and could not tell which run a change goes to.

        Args:
            run_name: What the run is called while a second run is drawn, or
                None for a lone run, which is not named.
        """

        self._run_name = run_name
        self._write_accessible_name()

    def _write_accessible_name(self) -> None:
        # macOS reads a slider's value as a bare number, so the name carries
        # the unit (`_SettingSliderAccessible`).
        name, unit = self._setting_name
        subject = name if self._run_name is None else f"{name} for {self._run_name}"
        name_control(self.slider, f"{subject}, {unit}", OPEN_SETTING_ENTRY_HINT)
        self._name_entry()

    def _name_entry(self) -> None:
        """Name the box for its setting, with the values it takes, or the note, as its hint.

        A screen reader hears the range and the step from the moment the box
        opens, and the note below the box while it shows (`PL-KCQX`).
        `name_control` puts the hint where each platform's screen reader reads
        it after the name, so VoiceOver on macOS still hears the setting.
        """

        name, unit = self._setting_name
        subject = name if self._run_name is None else f"{name} for {self._run_name}"
        # The note keeps each number on its unit's line with a no-break space,
        # and the screen reader is given the same words with plain spaces.
        hint = (
            typed_setting_hint(self._setting)
            if self.entry_note.isHidden()
            else ordinary_spaces(self.entry_note.label.text())
        )
        name_control(self.entry, f"{subject}, enter a value in {unit}", hint)

    def set_setting(self, setting: SettingReadout) -> None:
        """Write the range, position and text from this tick's setting.

        The slider's signals are blocked while it is written. So a value that
        came *from* the snapshot is never sent back to the run as a new
        setting, which would record a control change the user did not make.

        The position is not written while the thumb is held. The run keeps its
        setting during a drag, so writing it would pull the thumb back from
        under the pointer on every frame. The value above the slider is still
        written, and it shows the setting in force. For the same reason, the
        box is not written while it holds text the user typed.

        Args:
            setting: The control as drawn this tick.
        """

        self._setting = setting
        self.slider.decimals = setting.decimals
        self.name_label.setText(setting.name)
        self._setting_name = (setting.name, setting.unit)
        self._write_accessible_name()
        self.qualifier_label.setText(setting.qualifier)
        self.qualifier_label.setHidden(not setting.qualifier)

        with QSignalBlocker(self.slider):
            self.slider.setRange(
                slider_position(setting.minimum, setting.decimals),
                slider_position(setting.maximum, setting.decimals),
            )
            if not self.slider.handle_held:
                self.slider.setValue(slider_position(setting.value, setting.decimals))

        self.value_label.setText(setting.value_text)
        self.secondary_label.setText(setting.secondary)
        self.secondary_label.setHidden(not setting.secondary)
        self.entry_unit_label.setText(setting.unit)
        self.entry.fit_to(
            max(
                (
                    typed_setting_text(self.slider.minimum(), setting.decimals),
                    typed_setting_text(self.slider.maximum(), setting.decimals),
                ),
                key=len,
            )
        )

        if self._open_entry is None or not self._open_entry.edited:
            self._show_setting_in_entry()

    def value(self) -> float:
        """The value the slider's position stands for, in the setting's unit."""

        return self.slider.setting()

    def cancel_hold(self) -> None:
        """Let go of a held slider without applying anything, and end its preview without a signal.

        The View calls this when the run starts over, by a Reset or an agent
        change, while the thumb or the groove is held (`PL-HPD0`, `PL-0VY7`).
        The run's view has already dropped the preview, so `preview_ended` is
        not emitted. Neither is `value_changed`, so nothing more is applied to
        the new run. A slider that is not held is left as it is. A value typed
        in the box is dropped in the same way: the box shows the setting in
        force, and nothing is applied or emitted.
        """

        self.slider.cancel_hold()
        self._drop_entry(emit=False)

    def let_go(self) -> None:
        """Let go of a held slider without applying anything, and end the preview it drew.

        The dashboard calls this before it replaces the Areas, because the
        slider may be deleted or hidden with its View, and would then never
        see the mouse button released (`PL-DV2W`). The slider asks for it too
        when it will not see the release (`hold_lost`). The run goes on, so
        `preview_ended` is emitted for a preview the thumb had started. A
        slider that is not held is left as it is, and so is an open box, which
        ends when the focus leaves it (`_on_entry_left`).
        """

        if self.slider.cancel_hold():
            self.preview_ended.emit()

    def open_entry(self) -> None:
        """Open the box in the slider's place, with the setting in force selected and the focus.

        A box already open keeps what it holds. Nothing opens while a mouse
        button is held on the slider. Opening the box hides the slider, and Qt
        then sends the button's release elsewhere, so the step that a press on
        the track repeats would go on after the user let go (`PL-0VY7`).
        """

        if self.slider.hold is not None:
            return

        if self._open_entry is None:
            self._open_entry = _OpenEntry()
            self._show_setting_in_entry()
            self.entry_row.setHidden(False)
            self._presses.watch(True)

        self.entry.setFocus(Qt.FocusReason.OtherFocusReason)
        self.entry.selectAll()
        self.entry.keep()
        # The box takes the slider's place, as a Blender number field turns
        # into a text field where it stands. So opening it makes the card
        # almost no taller, and no Workspace's lesson is pushed out of its
        # Area. The slider is hidden only once the box has the focus, so the
        # focus never passes to another control on the way.
        self.slider.setHidden(True)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # Qt spells this in camelCase.
        """Open the box at a click on the value above the slider, and handle the list's keys.

        The list of the nearest steps hands Return and Escape to the box
        before it handles them itself (`QCompleter` in qtbase 6.11.2, read
        2026-12-07). Return in the box would show the note again and read
        the refusal out to a screen reader just before the selected step
        applied, and Escape would close the box and drop what the user typed.
        So the card handles both keys in the list. Return applies the step
        selected, or closes the list where none is. Escape closes only the
        list, as in a combo box, where Escape in its list closes the list and
        returns the focus to the box ("Combobox Pattern", Listbox Popup
        Keyboard Interaction, read 2026-12-07). The Down Arrow in the box
        opens the list again while the note offers its steps, because in a
        combo box the Down Arrow "moves focus into the popup" wherever the
        popup is available, onto its first element (the same page, Combobox
        Keyboard Interaction).

        While the list is open it takes every mouse press, so a click outside
        the list and the box reaches the list first, and the window's press
        watch never sees it. Such a click leaves the box as any click outside
        it does. Qt then closes the list. Under Windows it also passes the
        click on to the widget under the pointer, and under macOS and X11 it
        does not (`ReplayMousePressOutsidePopup` in qtbase 6.11.2, read
        2026-12-07). Either way the typed value was applied or dropped first.
        """

        if watched is self.nearest_list:
            if event.type() == QEvent.Type.KeyPress and isinstance(event, QKeyEvent):
                if event.key() == Qt.Key.Key_Escape:
                    self.nearest_list.hide()
                    return True

                if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                    selected = self.nearest_list.currentIndex()
                    self.nearest_list.hide()

                    if selected.isValid():
                        self._on_nearest_step_selected(str(selected.data()))

                    return True

            if (
                event.type() == QEvent.Type.MouseButtonPress
                and isinstance(event, QMouseEvent)
                and not self.nearest_list.rect().contains(event.position().toPoint())
            ):
                target = QApplication.widgetAt(event.globalPosition().toPoint())

                if target is None or not (target is self.entry or self.entry.isAncestorOf(target)):
                    self._on_press_outside_entry(target)

            return False

        if (
            watched is self.entry
            and event.type() == QEvent.Type.KeyPress
            and isinstance(event, QKeyEvent)
            and event.key() == Qt.Key.Key_Down
            and event.modifiers() == Qt.KeyboardModifier.NoModifier
            and self._open_entry is not None
            and self._open_entry.nearest
            and not self.entry_note.isHidden()
            and not self.nearest_list.isVisible()
        ):
            self._place_nearest_list()
            self.nearest_list.setCurrentIndex(self.nearest_list.model().index(0, 0))
            return True

        if (
            watched is self.value_label
            and event.type() == QEvent.Type.MouseButtonRelease
            and isinstance(event, QMouseEvent)
            and event.button() == Qt.MouseButton.LeftButton
        ):
            self.open_entry()

        return False

    def _on_slider_moved(self, position: int) -> None:
        dial_input = DialInput.RELEASE if self._releasing else DialInput.STEP
        self.value_changed.emit(slider_value(position, self.slider.decimals), dial_input)

    def _on_slider_input_started(self) -> None:
        """Drop a value typed in the box, then announce the slider's input.

        The slider is about to set this setting itself, so a typed value that
        it would replace is dropped rather than applied first.
        """

        self._drop_entry(emit=True)
        self.adjustment_started.emit()

    def _in_force_position(self) -> int:
        """The slider position of the setting in force, as this tick wrote it."""

        return slider_position(self._setting.value, self._setting.decimals)

    def _show_setting_in_entry(self) -> None:
        """Write the setting in force into the box, where it differs from the box's text."""

        text = typed_setting_text(self._in_force_position(), self._setting.decimals)

        if self.entry.text() != text:
            self.entry.show_text(text)

    def _on_entry_edited(self, text: str) -> None:
        """Preview a typed step that differs from the setting in force, and hide the note.

        Text that is not a step draws no preview and shows nothing while it is
        typed. It is judged at Return, or as the user leaves the box, because
        text on its way to a step, such as "." on the way to ".5", would
        otherwise be refused at every keystroke (`PL-KCQX`).

        A change that would leave the box holding more characters than it
        takes is refused at once, and the box puts back what it held. A
        `QValidator` would refuse a key or a paste, but not every write by a
        screen reader, and the box's text changes by every route. So the
        limit is enforced here, on each change, and a note below the box says
        why nothing was entered (`typed_setting_too_long_note`, `PL-YXBZ`).
        The box never cuts the text to the limit, because the cut text could
        be a different step from the number entered.
        """

        if self._open_entry is None:
            return

        too_long = typed_setting_too_long_note(text, self._setting)

        if too_long is not None:
            self.entry.put_back()
            self._refuse_entry(too_long, ())
            return

        self.entry.keep()
        self._open_entry = replace(self._open_entry, edited=True)
        self._presses.watch(True)
        position = typed_setting_position(text, self._setting)

        self.entry_note.hide_note()

        if position is None or position == self._in_force_position():
            self._end_entry_preview()
        elif position != self._open_entry.previewed:
            # Typing 6.5 passes through 6, which is a step too, so each new
            # step previews and a keystroke that leaves the step alone does not.
            self._open_entry = replace(self._open_entry, previewed=position)
            self.preview_moved.emit(slider_value(position, self._setting.decimals))

    def _on_entry_return(self) -> None:
        """Apply the typed step, or show a note below the box that says why the text is not one.

        The text stays in the box, selected, so the user can correct it, as
        Microsoft's Windows guidelines ask of a refused entry ("Error messages",
        read 2026-11-29). The note is read out to a screen reader.
        """

        if self._open_entry is None or not self._open_entry.edited:
            self._drop_entry(emit=True)
            return

        note = typed_setting_note(self.entry.text(), self._setting)

        if note is not None:
            self.entry.selectAll()
            self._refuse_entry(
                note, typed_setting_nearest_positions(self.entry.text(), self._setting)
            )
            return

        self._apply_entry()

    def _refuse_entry(self, note: str, nearest: tuple[int, ...]) -> None:
        """Show `note` below the open box, and list the steps in `nearest` for the user to select.

        Every refusal replaces the steps of the one before it, so the list
        never offers the steps of an earlier entry (`PL-QYCN`). Where
        `nearest` is empty, no list opens.

        The list opens beside the box and its note (`_place_nearest_list`).
        It is the list of an editable combo box, as the W3C's
        ARIA Authoring Practices Guide describes one ("Combobox Pattern",
        https://www.w3.org/WAI/ARIA/apg/patterns/combobox/, read 2026-12-07).
        The Down Arrow moves into the list, Return selects a step, Escape
        closes the list, and a click selects a step. No step is selected
        when the list opens, so a second Return on the same text selects
        nothing and closes the list. Nothing applies until the user
        selects a step (`_on_nearest_step_selected`, `PL-C33C`). The focus
        stays in the box while the list is open, and the list is a window of
        its own, so a click in it is not a click outside the box.

        Args:
            note: Why the text was refused.
            nearest: The slider positions to offer, which
                `typed_setting_nearest_positions` returns for a typed number.
        """

        if self._open_entry is None:
            return

        self._open_entry = replace(self._open_entry, nearest=nearest)
        self._nearest_texts.setStringList(
            [typed_setting_step_text(position, self._setting) for position in nearest]
        )
        self._show_entry_note(note)

        if not nearest:
            self.nearest_list.hide()
            return

        self._place_nearest_list()
        self.nearest_list.setCurrentIndex(QModelIndex())

    def _place_nearest_list(self) -> None:
        """Show the list beside the box and its note together, so that it covers neither.

        Qt puts the list below the region it is given, or above it where the
        screen has no room below, so the region is the box and the note
        together, whichever side of the box the note stands on. Qt lays the
        list over the region's last row of pixels, or its first where the list
        goes above (`QCompleterPrivate::showPopup` in qtbase 6.11.2, read
        2026-12-07), so the region is given one row taller at each edge. The
        step selected stays selected.
        """

        note = self.entry_note
        window = self.entry.window()
        box_and_note = (
            self.entry.rect()
            .united(QRect(self.entry.mapFrom(window, note.pos()), note.size()))
            .adjusted(0, -1, 0, 1)
        )
        selected = self.nearest_list.currentIndex()
        self.nearest_steps.complete(box_and_note)
        self.nearest_list.setCurrentIndex(selected)

    def _keep_nearest_list_beside_note(self) -> None:
        """Move an open list with the note, as the note follows its box when the page moves."""

        if self.nearest_list.isVisible():
            self._place_nearest_list()

    def _on_focus_moved_past_list(self, old: QWidget | None, new: QWidget | None) -> None:
        """Leave the box when the focus moves out of it while the list of nearest steps is open.

        While a pop-up is open, Qt moves the focus without telling the widget
        that loses it, so the box would stay open, with its list, while the
        user worked elsewhere. A move of the focus made around the list, such
        as a screen reader's, then leaves the box as a Tab does.
        """

        if (
            isValid(self)
            and old is self.entry
            and new is not None
            and new is not self.nearest_list
            and self.nearest_list.isVisible()
        ):
            self.nearest_list.hide()
            self._leave_entry()

    def _on_nearest_step_selected(self, selected: str) -> None:
        """Put the selected step in the box and apply it, as Return does on a step."""

        offered = self._nearest_texts.stringList()

        if self._open_entry is None or selected not in offered:
            return

        position = self._open_entry.nearest[offered.index(selected)]
        text = typed_setting_text(position, self._setting.decimals)

        with QSignalBlocker(self.entry):
            self.entry.setText(text)

        self._apply_entry()

    def _show_entry_note(self, note: str) -> None:
        """Show `note` below the box, as the box's hint, and read it out to a screen reader."""

        self.entry_note.show_below(self.entry, note)
        self._name_entry()
        announce(self.entry_note.label, ordinary_spaces(note), interrupt=True)

    def _on_entry_escape(self) -> bool:
        """Close the box and drop any typed value, and say whether the box was open."""

        if self._open_entry is None:
            return False

        self._drop_entry(emit=True)

        return True

    def _on_entry_left(self, reason: Qt.FocusReason) -> None:
        """Apply or drop the typed value as the focus leaves the box.

        A Tab, a click that the press watch did not see, or a label's shortcut
        leaves the box as a click outside it does. The window losing the focus
        to another application, or to one of this application's pop-up menus,
        leaves the typed value as it is, because the focus comes back to the
        box. Qt gives any other move one reason, whether the program or a
        screen reader made it (`PL-XMJ8`), so `_end_entry_out_of_reach`
        decides it once control returns to the event loop, unless the focus is
        back in the box by then. An Area that grows to hold the box hides its
        View for a moment while it lays itself out, and gives the focus back
        when it shows the View again (`AreaFrame`, `PL-WV2L`). That must not
        end what the user is typing.

        A card being deleted does nothing. Its list of the nearest steps takes
        the box as its focus proxy, so Qt takes the focus out of the box as it
        deletes the list, after it has started deleting the card.
        """

        if (
            not isValid(self)
            or self._open_entry is None
            or reason in (Qt.FocusReason.ActiveWindowFocusReason, Qt.FocusReason.PopupFocusReason)
        ):
            return

        moved_by_the_user = reason in (
            Qt.FocusReason.TabFocusReason,
            Qt.FocusReason.BacktabFocusReason,
            Qt.FocusReason.MouseFocusReason,
            Qt.FocusReason.ShortcutFocusReason,
        )

        if moved_by_the_user and self.entry.isVisible():
            self._leave_entry()
        else:
            QTimer.singleShot(0, self, self._end_entry_unless_focused)

    def _on_entry_hidden(self) -> None:
        """End the typed entry if the box is still hidden once control returns to the event loop.

        A box hidden for a moment while its Area lays itself out keeps the
        typed value (`_on_entry_left`). `_end_entry_out_of_reach` decides a
        box that stays hidden.
        """

        if self._open_entry is not None:
            QTimer.singleShot(0, self, self._end_entry_unless_shown)

    def _end_entry_unless_focused(self) -> None:
        """End the typed entry unless the focus is back in the box."""

        if self._open_entry is not None and not self.entry.hasFocus():
            self._end_entry_out_of_reach()

    def _end_entry_unless_shown(self) -> None:
        """End the typed entry unless the box is shown again."""

        if self._open_entry is not None and not self.entry.isVisible():
            self._end_entry_out_of_reach()

    def _end_entry_out_of_reach(self) -> None:
        """End a typed entry that the focus or the window left, by where the box is now.

        A Workspace switch takes the old layout out of the window, with every
        View in it (`AreaLayout.load`, `AreaLayout._build`). The box's window
        is then that old layout, which is not shown. The user left the box by switching,
        so the entry ends as at a click on the Workspace's tab: a typed step
        applies, and other text is dropped and reported (`PL-YX5Q`).

        A box still shown in a shown window was left by the user, so it ends
        as at a Tab. The one move of the focus by the program out of a shown
        box is an Area's, and the Area hides the box in the same call
        (`AreaFrame._move_focus_out_of`). Any other such move is a screen
        reader's, or one the user asked for through a menu. A test lists every
        place that moves the focus, so a new one is checked against this
        (`test_every_move_of_the_focus_by_the_program_is_one_the_user_asked_for`).
        Qt's own spin box,
        GTK's spin button and the HTML standard's change event each end an
        entry when it loses the focus, whatever moved it (`PL-XMJ8`).

        A box hidden where it stands, such as when its Area becomes too small
        for its View after a sideways scroll or a resize of the window, has
        not been left by the user. So nothing is applied that the user did not
        confirm. The typed value is dropped, and the run's banner says what
        was lost (`_drop_entry_and_report`).
        """

        if self.window().isVisible() and not self.entry.isVisible():
            self._drop_entry_and_report()
        else:
            self._leave_entry()

    def _drop_entry_and_report(self) -> None:
        """Drop the typed value, and report through `entry_refused` what the user loses.

        Text that is not a step is reported as refused (`PL-KCQX`). A typed
        step reaches here only when the program closed the box, because a
        route the user takes applies it (`_leave_entry`). It is reported as
        not applied, so the user is not left believing it is in force
        (`PL-69MQ`). A step equal to the setting in force loses nothing, and
        is not reported.
        """

        edited = self._open_entry is not None and self._open_entry.edited
        report = self._entry_report() if edited else None
        self._drop_entry(emit=True)

        if report is not None:
            self.entry_refused.emit(report)

    def _entry_report(self) -> str | None:
        """Return the banner's text for what the box holds, or None if dropping it loses nothing."""

        text = self.entry.text()
        refusal = typed_setting_refusal(text, self._setting)

        if refusal is not None:
            return refusal

        position = typed_setting_position(text, self._setting)

        if position is None or position == self._in_force_position():
            return None

        return typed_setting_unapplied(position, self._setting)

    def _on_press_outside_entry(self, target: QWidget | None) -> None:
        """Apply or drop the typed value at a mouse press outside the box, wherever it lands."""

        self._leave_entry()

    def _leave_entry(self) -> None:
        """Apply the typed step as the user leaves the box, or drop and report other text.

        Dropped text is reported through `entry_refused`, so the run's banner
        says that the setting did not change, as Blender reports a typed
        number it cannot read in its report banner (`PL-KCQX`).
        """

        if self._open_entry is None:
            return

        if not self._open_entry.edited:
            self._drop_entry(emit=True)
            return

        if typed_setting_refusal(self.entry.text(), self._setting) is None:
            self._apply_entry()
            return

        self._drop_entry_and_report()

    def _apply_entry(self) -> None:
        """Apply the typed step once, unless it is the setting in force, then end its preview."""

        position = typed_setting_position(self.entry.text(), self._setting)

        if position is None or self._open_entry is None:
            return

        previewing = self._open_entry.previewed is not None
        self._end_entry()

        if position != self._in_force_position():
            self.adjustment_started.emit()

            with QSignalBlocker(self.slider):
                self.slider.setValue(position)

            dial_input = DialInput.RELEASE if previewing else DialInput.STEP
            self.value_changed.emit(slider_value(position, self._setting.decimals), dial_input)

        if previewing:
            self.preview_ended.emit()

    def _drop_entry(self, *, emit: bool) -> None:
        """Drop the typed value: show the setting in force, and end its preview.

        Args:
            emit: Whether to emit `preview_ended` for a preview the box drew.
                False where the run has already dropped the preview, as on a
                start-over.
        """

        if self._open_entry is None:
            return

        previewing = self._open_entry.previewed is not None
        self._end_entry()

        if previewing and emit:
            self.preview_ended.emit()

    def _end_entry(self) -> None:
        """Close the box, holding no typed value, and give the slider the focus if the box had it.

        The state is cleared before the focus moves and the box hides, so the
        box does not read its own closing as the user leaving it.
        """

        self._open_entry = None
        self._nearest_texts.setStringList([])
        self._presses.watch(False)
        self._show_setting_in_entry()
        self.slider.setHidden(False)

        if self.entry.hasFocus():
            self.slider.setFocus(Qt.FocusReason.OtherFocusReason)

        self.entry_note.hide_note()
        self.entry_row.setHidden(True)
        self._name_entry()

    def _end_entry_preview(self) -> None:
        """End the box's preview, where it drew one, and keep the typed text."""

        if self._open_entry is not None and self._open_entry.previewed is not None:
            self._open_entry = replace(self._open_entry, previewed=None)
            self.preview_ended.emit()

    def _on_thumb_pressed(self) -> None:
        """Start a preview where the handle stands, unless the press was on the groove.

        A press on the groove has already applied its value, so a preview
        would label an applied value "not applied" (`PL-57LD`).
        """

        if self.slider.jumping:
            return

        self.slider.note_preview()
        self.preview_moved.emit(slider_value(self.slider.sliderPosition(), self.slider.decimals))

    def _on_thumb_moved(self, position: int) -> None:
        self.slider.note_preview()
        self.preview_moved.emit(slider_value(position, self.slider.decimals))

    def _on_thumb_released(self) -> None:
        """Apply where the thumb was released, then end the preview.

        `QAbstractSlider.setSliderDown` emits `sliderReleased` before it moves
        the value to the thumb's position. Setting the value here applies it
        first, and Qt then finds nothing left to move.
        """

        position = self.slider.sliderPosition()
        previewing = self.slider.end_hold()

        if position != self.slider.value():
            self._releasing = previewing

            try:
                self.slider.setValue(position)
            finally:
                self._releasing = False

        if previewing:
            self.preview_ended.emit()


class NoticeLabel(NumberKeptWithUnitLabel):
    """The banner above a run's values: a stopped run or a refused setting, or nothing.

    The banner is word-wrapped and bold. It is drawn in `theme.WARNING`, the
    one warning color this interface has, unless the caller names another
    color for a banner that reports no fault. It is hidden rather than blank
    when there is nothing to say, so an empty line never takes up the space a
    warning would.

    A new banner is also announced to assistive technology, because a screen
    reader says nothing when a label's text changes. WCAG 2.2 SC 4.1.3
    (Status Messages) asks that such a message reach a screen reader without
    taking the focus (`PL-J7Z5`). A banner in the warning color, a failure
    or a refused request, interrupts what is being read, because it asks the
    user to act. Any other banner, such as the
    countdown to the supported run length or the stop there, waits until
    speech pauses. Qt asks that the interrupting kind be used only where the
    interruption is imperative (`QAccessible.AnnouncementPoliteness`).

    The banner is announced once control returns to the event loop, as it
    stands then. So a banner written twice in one action is read once. A halt
    writes its banner before its frame is drawn and again from the frame, and
    only the second is read. Banners that change in one action in the same
    window are read as one announcement (`announce`), so a halt of every run
    reads each run's banner rather than only the last (`PL-MP92`).

    A label in a View that the dashboard builds again on each Workspace
    switch, or holds in two Areas at once, is built with `announces` False.
    The notice it shows belongs to the dashboard, which announces it once,
    when it is made (`SimulationView`). A label that announced it would read
    a standing refusal again in each new copy (`PL-J7Z5`).

    Args:
        parent: The widget the label is drawn in.
        announces: Whether the label announces each new banner itself.
    """

    def __init__(self, parent: QWidget | None = None, *, announces: bool = True) -> None:
        super().__init__("", parent)
        self._announces = announces
        self.setWordWrap(True)
        # A banner can quote what the user typed, such as a refused setting's
        # text, so it is never read as rich text: "<b>6.5" shows as typed.
        self.setTextFormat(Qt.TextFormat.PlainText)
        font = QFont(self.font())
        font.setBold(True)
        self.setFont(font)
        self._notice: str | None = None
        self._color: str | None = None
        # The topic of the banner on screen, and of the one last announced.
        # Each is None while the banner is hidden.
        self._topic: str | None = None
        self._announced_topic: str | None = None
        self.set_notice(None)

    def set_notice(
        self, text: str | None, color: str = WARNING, *, topic: str | None = None
    ) -> None:
        """Show `text` in `color`, or hide the banner when there is none, and announce a new one.

        Args:
            text: The banner this tick, such as `dashboard_frame.notice`'s
                result.
            color: A theme color. `theme.WARNING` unless the banner reports
                no fault, such as a stop at the supported run length.
            topic: What the banner is about, where its text changes while its
                topic does not, as `dashboard_frame.Notice.topic` gives it.
                The banner is announced when its topic changes. It is the
                text itself by default.
        """

        # A stylesheet write restyles the label, so it is made only when the
        # color changes rather than on every frame.
        if color != self._color:
            self.setStyleSheet(foreground_stylesheet(color))
            self._color = color

        self._notice = text
        self._topic = None if text is None else text if topic is None else topic
        self.setText(text if text is not None else "")
        self.setHidden(text is None)

        if self._announces and self._topic != self._announced_topic:
            _announcements_of(self).add(self, self, self._take_announcement)

    def notice(self) -> str | None:
        """The banner's text, or None while it is hidden."""

        return self._notice

    def _take_announcement(self) -> tuple[str, bool] | None:
        """Return the banner on screen and whether it interrupts, if its topic is new.

        It returns None while the banner is hidden, or while its topic is the
        one last announced. Either way the topic on screen becomes the one
        last announced.
        """

        announcement = (
            (self._notice, self._color == WARNING)
            if self._notice is not None and self._topic != self._announced_topic
            else None
        )
        self._announced_topic = self._topic

        return announcement


#: A request for one announcement: it returns the message and whether it
#: interrupts, or None when there is nothing to read by then.
_AnnouncementRequest = Callable[[], tuple[str, bool] | None]


class _WindowAnnouncements(QObject):
    """The announcements one window asks for before control returns to the event loop.

    They are sent as one announcement. WAI-ARIA 1.2's definition of `aria-live`
    says that a screen reader given an assertive update "could potentially clear
    the speech queue of previous updates", and that it "MAY choose to clear
    queued changes when an assertive change occurs". So two announcements sent
    in one action can leave a screen-reader user hearing only the second. When
    every run halts at once, that was each compared run's halt but the last
    (`PL-MP92`). The one announcement interrupts what is being read if any of
    the messages in it does, and it repeats no message. The messages that
    interrupt come first, so the ones that ask the user to act are heard even
    if a later announcement cuts this one short. Within each group, the messages
    keep the order they were asked for. Each message but the last ends with a
    full stop, so a screen reader pauses between two messages.

    Each request is read when the announcement is sent, so a banner written twice
    in one action is read as the action leaves it. A request from a widget that
    has been deleted by then is dropped. The object is a child of its window, so
    a window that is closed and deleted takes its unsent requests with it, and two
    windows never share one.

    Args:
        window: The window whose announcements this sends.
    """

    def __init__(self, window: QWidget) -> None:
        super().__init__(window)
        self._requests: dict[object, tuple[QWidget, _AnnouncementRequest]] = {}
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(0)
        self._timer.timeout.connect(self._send)

    def add(self, key: object, source: QWidget, request: _AnnouncementRequest) -> None:
        """Ask for `request` to be read with the window's other announcements.

        Args:
            key: What the request is for. A second request under the same key
                before the announcement is sent keeps the first one's place.
            source: The widget that shows the message.
            request: Returns the message and whether it interrupts, or None.
        """

        self._requests.setdefault(key, (source, request))
        self._timer.start()

    def _send(self) -> None:
        """Send every request that still has a message, as one announcement."""

        requests, self._requests = self._requests, {}
        readings: dict[str, tuple[QWidget, bool]] = {}

        for source, request in requests.values():
            if not isValid(source):
                continue

            reading = request()

            if reading is None:
                continue

            message, interrupts = reading
            earlier = readings.get(message)

            if earlier is None:
                readings[message] = (source, interrupts)
            elif interrupts:
                readings[message] = (earlier[0], True)

        if not readings:
            return

        # sorted() keeps the order asked for among messages with the same key.
        ordered = sorted(readings.items(), key=lambda reading: not reading[1][1])
        messages = [_ended_as_sentence(message) for message, _ in ordered[:-1]]
        messages.append(ordered[-1][0])
        source, interrupt = ordered[0][1]
        _send_announcement(source, " ".join(messages), interrupt=interrupt)


#: The marks that end a sentence, after which a screen reader pauses.
_SENTENCE_ENDS: Final = (".", "!", "?")


def _ended_as_sentence(message: str) -> str:
    """Return `message` with a full stop added where it ends with no mark that ends a sentence.

    Some messages are shown without one, such as "Select an instant to branch
    at". Read before another message in one announcement, such a message would
    run into the next with no pause (`PL-MP92`).
    """

    return message if message.endswith(_SENTENCE_ENDS) else f"{message}."


def _announcements_of(widget: QWidget) -> _WindowAnnouncements:
    """Return the announcements of `widget`'s window, made the first time they are asked for."""

    window = widget.window()
    announcements = window.findChild(
        _WindowAnnouncements, "", Qt.FindChildOption.FindDirectChildrenOnly
    )

    return _WindowAnnouncements(window) if announcements is None else announcements


def announce(source: QWidget, message: str, *, interrupt: bool) -> None:
    """Ask assistive technology to read `message` once control returns to the event loop.

    The focus does not move. Every announcement that `source`'s window asks for
    in the same action is read as one (`_WindowAnnouncements`, `PL-MP92`).

    Args:
        source: The widget that shows the message.
        message: What to read, which is the text the widget shows.
        interrupt: True to interrupt what is being read, for a message that
            asks the user to act. False to wait until speech pauses.
    """

    _announcements_of(source).add(object(), source, lambda: (message, interrupt))


def _send_announcement(source: QWidget, message: str, *, interrupt: bool) -> None:
    """Ask assistive technology to read `message` now, without moving the focus.

    Qt passes the request to each platform's screen reader interface: AT-SPI
    on Linux, UI Automation on Windows and the accessibility notifications on
    macOS. It does nothing where no screen reader is running.
    """

    announcement = QAccessibleAnnouncementEvent(source, message)
    announcement.setPoliteness(
        QAccessible.AnnouncementPoliteness.Assertive
        if interrupt
        else QAccessible.AnnouncementPoliteness.Polite
    )
    QAccessible.updateAccessibility(announcement)


class _LinkLine(NumberKeptWithUnitLabel):
    """A wrapped line of text with one link in it, which one press of Tab reaches.

    Under Qt's own behavior a line that holds a link takes the keyboard focus
    first, with no mark, and only a second press of Tab moves to the link. A
    user who has pressed Tab once cannot see where the focus is, and Enter does
    nothing (WCAG 2.2 SC 2.4.7). This line moves the focus on to its link at
    once, and Qt then draws a dotted outline around the link, in the line's own
    color. The line must hold a link whenever it can take the focus.
    """

    def focusInEvent(self, event: QFocusEvent) -> None:  # Qt spells this in camelCase.
        super().focusInEvent(event)

        # Qt keeps the outline while the window itself is left and come back to,
        # so the link still has the focus then.
        if not self.hasSelectedText():
            # `QLabel` moves to its next or previous link here before it
            # gives the focus to another widget.
            super().focusNextPrevChild(event.reason() != Qt.FocusReason.BacktabFocusReason)


class FailureDetails(QWidget):
    """The details under a failed run's banner, for a report of the fault, and nothing otherwise.

    The banner gives the user plain words. The details, the build, the
    exception's own message and the failure log's path, are written for a
    developer, so they stay behind "Show details" until asked for. "Copy
    details" puts them on the clipboard, and the line under them links the
    project's issue page (`dashboard_frame.failure_details`,
    `dashboard_frame.report_fault_text`, `PL-XWCH`). The widget is hidden while
    the run has not failed, and folds the details away again when a new
    failure's details replace them.

    Attributes:
        toggle: The button that shows or hides the details.
        details_text: The details, selectable so that part of them can be copied.
        copy_button: The button that copies the details to the clipboard.
        report_text: The line that says how to report the fault.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.toggle = QPushButton(SHOW_FAILURE_DETAILS_LABEL)
        self.toggle.setStyleSheet(outlined_button_stylesheet())
        self.toggle.setCheckable(True)
        self.details_text = styled_label("", color=INK, wrap=True)
        self.details_text.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
            | Qt.TextInteractionFlag.TextSelectableByKeyboard
        )
        self.copy_button = QPushButton(COPY_FAILURE_DETAILS_LABEL)
        self.copy_button.setStyleSheet(outlined_button_stylesheet())
        self.report_text = _LinkLine()
        style_label(self.report_text, color=INK, wrap=True)
        self.report_text.setTextFormat(Qt.TextFormat.RichText)
        self.report_text.setOpenExternalLinks(True)
        # A label lets only the mouse follow a link by default, so the link is
        # also put in the tab order and followed with Enter (WCAG 2.2 SC 2.1.1).
        self.report_text.setTextInteractionFlags(
            Qt.TextInteractionFlag.LinksAccessibleByMouse
            | Qt.TextInteractionFlag.LinksAccessibleByKeyboard
        )
        self._details: str | None = None
        self._run_name: str | None = None

        buttons = QHBoxLayout()
        buttons.setContentsMargins(0, 0, 0, 0)
        buttons.addWidget(self.toggle)
        buttons.addWidget(self.copy_button)
        buttons.addStretch(1)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.addLayout(buttons)
        column.addWidget(self.details_text)
        column.addWidget(self.report_text)

        self.toggle.toggled.connect(self._show_details)
        self.copy_button.clicked.connect(self.copy_details)
        self.set_details(None, None, run_name=None)

    def set_details(
        self, details: str | None, issues_url: str | None, *, run_name: str | None
    ) -> None:
        """Show the details of a failure, or hide the widget when the run has not failed.

        The link to the issue page is drawn in the line's own `INK`, and Qt
        underlines it, so the host appearance does not choose its color.

        Args:
            details: `dashboard_frame.failure_details`'s result this tick.
            issues_url: The project's issue page, or None where the build kept
                no metadata (`app_metadata.APP_ISSUES_URL`).
            run_name: What the run is called while a second run is drawn, or
                None. A screen reader then names the run in each button's
                name, because two runs' buttons read alike.
        """

        report = report_fault_text(issues_url, link_colour=INK)

        if details != self._details:
            # New details are folded away, so a user who opened one failure's
            # details does not read them as the next failure's.
            self.toggle.setChecked(False)

        self._details = details
        self._run_name = run_name
        self.copy_button.setAccessibleName(self._named(COPY_FAILURE_DETAILS_LABEL))
        self.details_text.setText(details or "")
        self.report_text.setText(report)
        # Without an issue page the line holds no link, so Tab passes over it.
        self.report_text.setFocusPolicy(
            Qt.FocusPolicy.NoFocus if issues_url is None else Qt.FocusPolicy.TabFocus
        )
        self.setHidden(details is None)
        self._show_details(self.toggle.isChecked())

    def details(self) -> str | None:
        """The details this widget holds, or None while the run has not failed."""

        return self._details

    def shown(self) -> bool:
        """Whether the details are open: the run has failed, and the user chose to show them."""

        return self._details is not None and self.toggle.isChecked()

    def copy_details(self) -> None:
        """Put the details on the clipboard, as plain text."""

        if self._details is not None:
            QApplication.clipboard().setText(self._details)

    def _named(self, label: str) -> str:
        return label if self._run_name is None else f"{label} for {self._run_name}"

    def _show_details(self, shown: bool) -> None:
        label = HIDE_FAILURE_DETAILS_LABEL if shown else SHOW_FAILURE_DETAILS_LABEL
        self.toggle.setText(label)
        self.toggle.setAccessibleName(self._named(label))
        self.details_text.setHidden(not shown)
        self.copy_button.setHidden(not shown)
        self.report_text.setHidden(not shown)


def lay_out_question(
    dialog: QDialog, title: str, body: Sequence[QLabel], action_label: str, keep_label: str
) -> tuple[QLabel, QPushButton, QPushButton]:
    """Build a modal question that asks before something is discarded or changed.

    `NewCaseDialog` and `WorkspaceQuestionDialog` are both laid out this way.
    The title comes first. The `body` labels follow it, each at the dialog's fixed width.
    The two buttons come last, with the destructive button first and the safe button last.
    The action button is outlined and is never the default. The keep button is filled
    and is the default. So pressing Return keeps everything as it was. Pressing Escape
    or closing the dialog does the same. The action button's `clicked` signal runs
    `accept()`, and the keep button's `clicked` signal runs `reject()`.

    Args:
        dialog: The dialog to build. This function calls `declare_interface_colours`
            on it, which declares the dialog's surface.
        title: The question, shown as the window title and as the first label.
        body: The statements under the title, in reading order.
        action_label: The destructive action's text.
        keep_label: The safe action's text.

    Returns:
        The title label, the action button and the keep button.
    """

    dialog.setModal(True)
    dialog.setWindowTitle(title)
    declare_interface_colours(dialog)
    title_label = styled_label(title, color=INK, bold=True, wrap=True)
    action_button = QPushButton(action_label)
    action_button.setAutoDefault(False)
    action_button.setDefault(False)
    action_button.setStyleSheet(outlined_button_stylesheet())
    keep_button = QPushButton(keep_label)
    keep_button.setDefault(True)
    keep_button.setStyleSheet(filled_button_stylesheet())

    column = QVBoxLayout(dialog)
    column.setSpacing(NEW_CASE_DIALOG_SPACING)
    column.addWidget(title_label)

    for label in body:
        label.setFixedWidth(NEW_CASE_DIALOG_WIDTH)
        column.addWidget(label)

    actions = QHBoxLayout()
    actions.addStretch(1)
    actions.addWidget(action_button)
    actions.addWidget(keep_button)
    column.addLayout(actions)

    action_button.clicked.connect(dialog.accept)
    keep_button.clicked.connect(dialog.reject)
    return title_label, action_button, keep_button


class NewCaseDialog(QDialog):
    """The confirmation asked before a recorded run is discarded for a new agent.

    The destructive button comes first and the safe button last. The discard
    button is drawn first and outlined, and the keep button is drawn last and
    filled. Only the keep button is the default. So the press a user makes
    without reading, either Return or the trailing action, keeps their case.
    Escape or closing the dialog does the same. `accept()` therefore means
    "discard and start the new case", and `reject()` means "keep". The run
    connects to `finished` and checks which result arrived. The dialog is
    modal, so the user cannot reach the run's controls while a question
    about that run is open. It is shown with `open()` and never with
    `exec()`, so a test can call `accept()` and `reject()` itself.

    The surface is `theme.PANEL`, set explicitly rather than left to the
    platform. So the title's INK, the discard line's WARNING and the
    carry-over line's MUTED are drawn on the surface that
    `tools/contrast_check.py` measures them against (`PL-R3KB`). Since
    `PL-RKRY`, the surface is declared as a palette rather than as a
    one-rule stylesheet. A stylesheet on a dialog stops everything inside it
    from inheriting the dialog's own colors. So a control added here later
    would paint in the host appearance's colors, however this surface was
    set.

    Attributes:
        title_label: Names the agent the user would start.
        body_labels: The three statements, in the order a user meets
            them: the opening line in INK, then the discard warning in bold
            WARNING, then the carry-over line in MUTED.
        discard_button: The destructive action; `clicked` runs `accept()`.
        keep_button: The safe action and the default; `clicked` runs
            `reject()`.
    """

    def __init__(self, question: NewCaseQuestion, parent: QWidget | None = None) -> None:
        """Build the dialog from one question.

        Args:
            question: `dashboard_frame.new_case_question`'s text.
            parent: The window the dialog is modal to.
        """

        super().__init__(parent)
        opening, discard_warning, carry_over = question.body
        self.body_labels = (
            styled_label(opening, color=INK, wrap=True),
            styled_label(discard_warning, color=WARNING, bold=True, wrap=True),
            styled_label(carry_over, color=MUTED, wrap=True),
        )
        self.title_label, self.discard_button, self.keep_button = lay_out_question(
            self, question.title, self.body_labels, question.discard_label, question.keep_label
        )

    def show_question(self, question: NewCaseQuestion) -> None:
        """Rewrite every line of the question from the runs as they stand now.

        The question names how much work starting over discards. The run
        view rewrites the question on each refresh, so the figure the user
        decides on matches the work as it stands now (`PL-WM5P`). Every run holds
        while the dialog is open (`RunView.hold_while`, `PL-TPBH`), so the
        figure no longer changes. The rewrite is kept as a guard against a
        later path that moves a run under an open question.

        Args:
            question: The text of `dashboard_frame.new_case_question` or
                `dashboard_frame.trunk_reset_question`, for the runs as they
                stand now.
        """

        self.title_label.setText(question.title)

        for label, line in zip(self.body_labels, question.body, strict=True):
            label.setText(line)

        self.discard_button.setText(question.discard_label)
        self.keep_button.setText(question.keep_label)


class MarkRow(QWidget):
    """One mark's row: a bullet, the row's text wrapping under itself, and a Remove button.

    The bullet has a column of its own because a row can wrap. A wrapped row's
    continuation can be a whole clause that names a run, such as
    `Run 2 reached`. If the continuation started at the same margin as every
    row, it would look like a row of its own (`PL-FPY2`). Here a continuation
    starts under the text, to the right of the column where the next row's
    bullet sits. A standing is the clause that says whether a run has reached
    a mark. So a user can tell which mark a standing belongs to from its
    position rather than from its wording.

    The Remove button is on the row it removes, so a press removes the mark
    the user is looking at and no other (`PL-G1JM`). Its accessible name
    adds the row's text, so a screen reader names the mark the button
    removes.

    Attributes:
        bullet_label: Where the row starts.
        text_label: The row itself.
        remove_button: Removes this row's mark from every run.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.bullet_label = styled_label(
            MARK_ROW_BULLET, color=MUTED, size_px=METRIC_QUALIFIER_SIZE
        )
        self.text_label = styled_label("", color=MUTED, size_px=METRIC_QUALIFIER_SIZE, wrap=True)
        self.remove_button = QPushButton(REMOVE_MARK_LABEL)
        self.remove_button.setStyleSheet(outlined_button_stylesheet())
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(MARK_ROW_BULLET_SPACING)
        row.addWidget(self.bullet_label, 0, Qt.AlignmentFlag.AlignTop)
        row.addWidget(self.text_label, 1)
        row.addWidget(self.remove_button, 0, Qt.AlignmentFlag.AlignTop)

    def set_text(self, text: str) -> None:
        """Write the row's text, and name the mark in its Remove button's accessible name."""

        self.text_label.setText(text)
        self.remove_button.setAccessibleName(f"{REMOVE_MARK_LABEL} {text}")


#: The object name of each mark list's heading, which scopes its surface's stylesheet.
_MARK_LIST_HEADING_NAME: Final = "markListHeading"


class MarkList(PinnedHeadingSection):
    """One bookmark collection: a heading, a row for each mark, and why a removal was refused.

    The bookmarks panel uses two of these rather than one widget holding both
    collections. The two collections are listed apart (`PL-LPLD`), and a
    widget that knew there were exactly two could not be placed anywhere a
    third kind was wanted. This widget is given a `MarkListing` and decides
    nothing. Whether it draws the rows or the empty line is settled in
    `dashboard_frame.MarkListing.empty_line`, where a test can check it
    without a display.

    The heading stays at the top of the list's part in view while the Area
    scrolls (`PinnedHeadingSection`). A MAC target's row has the same
    compartment name and the same unit as that compartment's readout, so the
    heading "MAC targets" is what tells a reader that the height was asked
    for rather than computed. In the Default Workspace at 1366 by 768 the
    Bookmarks Area scrolls, and a heading laid out above the rows scrolled out
    of view while the rows stayed in view (`PL-3QSX`).

    Each mark is a `MarkRow` of its own rather than a line in one label, so a
    user can tell a row that wraps apart from the row below it
    (`PL-FPY2`). The rows are rewritten in place each tick, and are only
    added or removed when the number of marks changes. Each row carries the
    button that removes it, so the list is shown once and no row has to be
    selected first (`PL-G1JM`).

    After a removal, the mark below moves up into the pressed row, under the
    pointer. So a press of any Remove button in this list within the
    platform's double-click interval of the last removal is ignored, and a
    double-click removes one mark rather than two. A press after that
    interval is a press of the mark the row then shows. The Undo button keeps
    the same interval, because after an undo the button can offer the
    removal before it, in the same place.

    Under the rows, a line names the mark last removed from this list, with
    an Undo button that puts it back (`PL-5GX4`). The line has no time
    limit. It stays until the marks change in some other way, so a user
    who notices a mistake late can still undo it.

    Attributes:
        remove_requested: Emitted with a row's position in the list when its
            Remove button is pressed.
        undo_requested: Emitted when the Undo button is pressed.
        heading_label: The collection's name.
        empty_label: The line that stands in for the rows when the collection
            is empty.
        rows: One `MarkRow` per mark, in the order they were added.
        undo_label: Names the mark that the Undo button puts back.
        undo_button: Puts the mark back.
        remove_notice: Why the last removal from this list was refused,
            hidden when there is nothing to say.
    """

    remove_requested = Signal(int)
    undo_requested = Signal()

    def __init__(self) -> None:
        heading_label = styled_label("", color=INK, bold=True)
        heading = QWidget()
        heading_rows = QVBoxLayout(heading)
        # The lower margin is the gap above the first row while nothing has
        # scrolled, and keeps a row that scrolls under the heading clear of
        # its words.
        heading_rows.setContentsMargins(0, 0, 0, BOOKMARK_ROW_SPACING)
        heading_rows.addWidget(heading_label)
        super().__init__(heading, _MARK_LIST_HEADING_NAME)
        self.heading_label = heading_label
        self.empty_label = styled_label("", color=MUTED, size_px=METRIC_QUALIFIER_SIZE, wrap=True)
        self.rows: list[MarkRow] = []
        self.undo_label = styled_label("", color=MUTED, size_px=METRIC_QUALIFIER_SIZE, wrap=True)
        self.undo_button = QPushButton(UNDO_REMOVAL_LABEL)
        self.undo_button.setStyleSheet(outlined_button_stylesheet())
        self.undo_button.clicked.connect(self._ask_to_undo)
        self.remove_notice = NoticeLabel(announces=False)
        # When this list last asked for a removal or an undo, so that the
        # second press of a double-click is not taken for a press of the next
        # mark or of the next undo.
        self._last_press = QElapsedTimer()
        self._rows_column = QVBoxLayout()
        self._rows_column.setContentsMargins(0, 0, 0, 0)
        self._rows_column.setSpacing(MARK_ROW_SPACING)
        self._undo_row = QWidget()
        undo_row = QHBoxLayout(self._undo_row)
        undo_row.setContentsMargins(0, 0, 0, 0)
        undo_row.setSpacing(MARK_ROW_BULLET_SPACING)
        undo_row.addWidget(self.undo_label, 1)
        undo_row.addWidget(self.undo_button, 0, Qt.AlignmentFlag.AlignTop)
        self._undo_row.setHidden(True)
        self.undo_button.setDisabled(True)
        self.column.setSpacing(BOOKMARK_ROW_SPACING)
        self.column.addWidget(self.empty_label)
        self.column.addLayout(self._rows_column)
        self.column.addWidget(self._undo_row)
        self.column.addWidget(self.remove_notice)

    def set_listing(self, listing: MarkListing) -> None:
        """Draw `listing`, both its heading and its rows.

        Args:
            listing: One of `dashboard_frame.bookmark_panel`'s two listings.
        """

        self.heading_label.setText(listing.heading)
        self.empty_label.setText(listing.empty_line or "")
        self.empty_label.setHidden(listing.empty_line is None)

        while len(self.rows) < len(listing.rows):
            row = MarkRow(self)
            row.remove_button.clicked.connect(partial(self._ask_to_remove, len(self.rows)))
            self._rows_column.addWidget(row)
            self.rows.append(row)

        while len(self.rows) > len(listing.rows):
            row = self.rows.pop()
            self._rows_column.removeWidget(row)
            row.hide()
            row.deleteLater()

        for row, text in zip(self.rows, listing.rows, strict=True):
            row.set_text(text)

    def remove_buttons(self) -> list[QPushButton]:
        """Return each row's Remove button, from the first row to the last."""

        return [row.remove_button for row in self.rows]

    def set_undo(self, mark_text: str | None) -> None:
        """Offer to put back the mark that `mark_text` names, or offer nothing where it is None.

        The button is disabled by the same expression that hides it, as every
        control on this dashboard is (`tools/agent_identity_check.py`).
        """

        offered = mark_text is not None
        self.undo_label.setText(REMOVED_MARK_TEMPLATE.format(mark=mark_text) if offered else "")
        self.undo_button.setAccessibleName(
            UNDO_REMOVAL_NAME_TEMPLATE.format(mark=mark_text) if offered else UNDO_REMOVAL_LABEL
        )
        self.undo_button.setDisabled(not offered)
        self._undo_row.setHidden(not offered)

    def _ask_to_remove(self, row: int, *_: object) -> None:
        """Ask for the mark in `row` to be removed, unless this list just asked for something."""

        if self._pressed_just_now():
            return

        self.remove_requested.emit(row)

    def _ask_to_undo(self, *_: object) -> None:
        """Ask for the last removal to be undone, unless this list just asked for something."""

        if self._pressed_just_now():
            return

        self.undo_requested.emit()

    def _pressed_just_now(self) -> bool:
        """Whether this list took a press within the double-click interval, else note this one."""

        if (
            self._last_press.isValid()
            and self._last_press.elapsed() < QApplication.doubleClickInterval()
        ):
            return True

        self._last_press.start()

        return False

    def text(self) -> str:
        """What the collection draws under its heading, one row to a line.

        Returns:
            The rows' text joined by newlines, or the empty line when there
            are no rows.
        """

        if self.rows:
            return "\n".join(row.text_label.text() for row in self.rows)

        return self.empty_label.text()


class BookmarksPanel(QWidget):
    """The case's two collections of marks, and below them the forms that add marks.

    Each Area that holds a `views.BookmarksView` shows its own copy of this
    panel (`PL-9YPR`). The two lists come first, so an Area too short for the
    whole panel shows what is marked before it shows the forms. Each mark is
    listed once, with its Remove button on its row (`PL-G1JM`). The forms are
    in the same View rather than in a window of their own, so no window opens
    over the readouts when a user edits a mark (`PL-CHX0`).

    Attributes:
        times: The marked instants, with each run's standing on each.
        targets: The marked heights, with each run's standing on each.
        editor: The forms in which the user adds marks. The view connects
            their buttons.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.times = MarkList()
        self.targets = MarkList()
        self.editor = MarkEditor()
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(BOOKMARK_SECTION_SPACING)
        column.addWidget(self.times)
        column.addWidget(self.targets)
        column.addWidget(self.editor)

    def set_panel(self, panel: BookmarkPanel) -> None:
        """Draw both collections from one tick's result.

        Each list that a halt withdrew is shown again.

        Args:
            panel: `dashboard_frame.bookmark_panel`'s result this tick.
        """

        self.times.set_listing(panel.times)
        self.targets.set_listing(panel.targets)
        self.times.show()
        self.targets.show()

    def withdraw(self) -> None:
        """Hide every list of marks, because the halt could not work out their standings.

        A mark's standing says whether the run has reached it. The halt path calls this
        method when restating the panel raised an exception
        (`SimulationView._restate_bookmark_panel`). The rows on screen come from the last
        frame. On a failed run, a row that still shows a mark as still to come is a stale
        claim. The halt restates the panel to remove that claim (`PL-YHR3`). Each row's
        Remove button is hidden with its row, so the user cannot remove a mark through a
        row they cannot see (`PL-F5KT`). The forms stay on screen. The next call to
        `set_panel` shows every list again.
        """

        self.times.hide()
        self.targets.hide()

    def show_undo(self, undo: MarkUndo | None) -> None:
        """Offer to undo the last removal under the list it came from, and nothing under the other.

        Args:
            undo: The removal that an Undo would reverse, or None where there
                is none to offer.
        """

        for button, listed in (
            (MarkButton.REMOVE_TIME, self.times),
            (MarkButton.REMOVE_TARGET, self.targets),
        ):
            listed.set_undo(undo.mark_text if undo is not None and undo.button is button else None)

    def show_refusal(self, refusal: MarkRefusal | None) -> None:
        """Show why the last edit was refused under the list or form it came from. Clear the others.

        Args:
            refusal: The last refusal, or None where the last edit was accepted.
        """

        for button, notice in (
            (MarkButton.ADD_TIME, self.editor.add_time_notice),
            (MarkButton.REMOVE_TIME, self.times.remove_notice),
            (MarkButton.ADD_TARGET, self.editor.add_target_notice),
            (MarkButton.REMOVE_TARGET, self.targets.remove_notice),
        ):
            notice.set_notice(
                refusal.text if refusal is not None and refusal.button is button else None
            )


class ForkPanel(QWidget):
    """Where a user takes a branch: which point to open it at, and the two buttons.

    The dashboard builds the panel, as it builds the marks, and no `RunView`
    does. Each Area that holds a `views.BranchView` shows its own copy
    (`PL-9YPR`). The points the panel offers belong to the *case*: the
    trunk's keyframes and the marks the trunk has passed. A control copied
    into each displayed run would give a branch a control that can only
    refuse (`docs/ARCHITECTURE.md` § "Where new code belongs").

    The panel decides nothing. A function settles which points are offered,
    how they are rendered and whether the control is shown at all, so a test
    can check them without a display (`dashboard_frame.fork_offer`). This
    class writes that function's result into widgets.

    **The panel keeps the `ForkPoint`s it was given, in the selector's order,
    and returns one of them** (`selected_point`). So the caller acts on the
    point it was handed, either a keyframe's `CaseInstant` or a mark itself.
    It does not act on the string a user sees, or on a value read back out
    of Qt. The selected point is found in the list by `ForkPoint` equality,
    never by `findData`, for two reasons.
    First, Qt holds a `float` subclass as an opaque Python object, and
    `findData` matches that object only by identity. So an equal
    `CaseInstant` built anew is not found (measured 2026-10-04, PySide6,
    `PL-CN5S`). Second, a control event and a mark can stand at the same
    instant, and no lookup by number could tell them apart. Each entry still
    carries its instant as a plain-`float` `userData`. That is how code
    outside the panel reads the selector, as when a test finds an entry by
    its instant. Nothing in this class acts on it.

    **The panel refuses in the same way the transport refuses** (`PL-61WW`).
    It calls `setDisabled` beside `setHidden` with the same operand, and
    shows the reason where the control was. So a control that cannot be used
    is not drawn at all, and a user is never left guessing what a
    grayed-out button needed.

    **A lock and a refusal get two different lines, because they are two
    different things.** A lock is a mode the user can leave, and it is
    written as an ordinary caption where the control was. A refusal is the
    case rejecting what was asked for, and it is a `NoticeLabel` like every
    other refusal on this dashboard. Writing the lock in the notice's color
    would spend this interface's one alarm color on a state that is working
    as intended.

    **Two controls offer three kinds of branch point, because the points
    have two lifetimes** (`PL-TYWQ`, `PL-Y2SL`). The selector's entries are
    the recorded control events and the marks the trunk has passed. They
    stay until the case itself changes. The here button's instant is the one
    the paused trunk is standing on, and it is gone once the trunk starts.
    So the here button has a row of its own below the selector. It takes no
    instant from this panel at all. `BranchedCase.fork_here` forks where the
    trunk stands, so a press has no instant that it could name wrongly.

    Attributes:
        point_selector: The points a branch may be opened at: the recorded
            control events and the marks the trunk has passed.
        take_button: Takes the branch; `clicked` is connected by the view.
        here_button: Takes the branch where the trunk is paused, and is on
            screen only while `dashboard_frame.fork_offer` offers that.
            `clicked` is connected by the view.
        lock_text: Why the control is not offered, shown where the control
            was.
        pin_text: Shown above the controls while the Workspace is pinned to
            one run, saying that a branch taken here will not be drawn in it
            (`PL-RXR8`).
        notice: Why the last requested branch was refused.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.point_selector = SelectorComboBox()
        self.point_selector.setStyleSheet(selector_stylesheet())
        # The selector has a fixed width because its entries grow as the trunk runs. A
        # selector that widened as it filled would move the button beside it under the
        # user's pointer. The width is measured from the widest entry in the selector's
        # own font, because an entry cut short would lose the words that say it is a mark
        # (`PL-NC0D`).
        _fix_width_to_entry(
            self.point_selector,
            widest_fork_point_label(self.point_selector.fontMetrics().horizontalAdvance),
        )
        self.take_button = QPushButton(TAKE_FORK_LABEL)
        self.take_button.setStyleSheet(outlined_button_stylesheet())
        # This button has the same outline as the button above, because it is
        # the same kind of act on the same case. It differs in two ways: it
        # carries its instant in its own label, and it is only sometimes on
        # screen.
        self.here_button = QPushButton("")
        self.here_button.setStyleSheet(outlined_button_stylesheet())
        self.here_button.setDisabled(True)
        self.here_button.setHidden(True)
        self.lock_text = styled_label("", color=MUTED, wrap=True)
        self.lock_text.setHidden(True)
        self.pin_text = styled_label("", color=MUTED, wrap=True)
        self.pin_text.setHidden(True)
        self.notice = NoticeLabel(self, announces=False)
        self._point_label = styled_label(FORK_POINT_LABEL, color=MUTED)
        label_control(
            self._point_label, self.point_selector, control_name(FORK_POINT_LABEL, FORK_POINT_KIND)
        )
        # The points behind the selector's entries, one per entry, in the
        # selector's order. `selected_point` returns one of them, and
        # `set_offer` rebuilds the entries when a new offer differs from them.
        self._offered: tuple[ForkPoint, ...] = ()
        # The newest offer and selected point that arrived while the
        # selector's list was open, or None where the selector shows them.
        self._offer_waiting: tuple[ForkOffer, ForkPoint | None] | None = None
        self.point_selector.view().installEventFilter(self)

        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(BOOKMARK_ROW_SPACING)
        # The panel has no heading of its own: the Area header above it says
        # "Branch", and so does the button (`PL-8LMY`). The pin's notice comes
        # first, so it is read before either button is pressed (`PL-RXR8`).
        column.addWidget(self.pin_text)
        controls = QHBoxLayout()
        controls.setSpacing(CONTROL_ROW_SPACING)
        controls.addWidget(self._point_label)
        controls.addWidget(self.point_selector)
        controls.addWidget(self.take_button)
        controls.addWidget(self.lock_text)
        controls.addStretch(1)
        column.addLayout(controls)
        # The refusal sits directly under the selector's row and above the here
        # button. A review (`PL-9YPR`) found it below the fold of a short Area
        # when it was the panel's last row, so a refused press changed nothing
        # a user could see.
        column.addWidget(self.notice)
        here_row = QHBoxLayout()
        here_row.setSpacing(CONTROL_ROW_SPACING)
        here_row.addWidget(self.here_button)
        here_row.addStretch(1)
        column.addLayout(here_row)

    def selected_point(self) -> ForkPoint | None:
        """Return the point currently selected, or None while nothing is selected.

        The result is the `ForkPoint` the panel was given. It is looked up by
        the selector's index in the points the panel keeps, rather than
        rebuilt from what Qt holds. So a mark comes back as the mark, and a
        keyframe comes back as the `CaseInstant` it was offered as (see this
        class's docstring).
        """

        index = self.point_selector.currentIndex()

        return None if index < 0 else self._offered[index]

    def set_offer(self, offer: ForkOffer, selected: ForkPoint | None) -> None:
        """Draw one tick's offer, with `selected` as the selected point.

        The dashboard owns the selection and passes it with every offer
        (`dashboard_frame.kept_fork_selection`). Every copy of the panel then
        shows the same point, and a copy that is built later shows the point
        the user chose (`PL-9YPR`). Where the offer does not hold
        `selected`, and where `selected` is None, nothing is selected. So
        `selected_point` returns None, and a press is refused with a notice
        that says so (`PL-J12Z`). Qt selects the first entry whenever an
        emptied selector is refilled, which is why the index is set on every
        call.

        The entries are rebuilt only when they have changed. A running trunk
        adds an entry at every setting change and at every mark its clock
        reaches, and a selector rebuilt every frame would close under a
        user's click. Both the rebuild and the index are written under a
        `QSignalBlocker`, so that the dashboard writing the control is not
        mistaken for a user operating it.

        **While the selector's list is open, its entries and its highlight
        stay as they are** (`PL-9PYP`). A rebuild would move the highlight to
        the first entry, and Return would then take a branch point the user
        did not choose. Every point in the open list is still offered, because
        a running trunk only adds points, so the offer waits until the list
        closes. An offer that no longer holds one of the list's points closes
        the list, and so does one that is withdrawn.

        **The here button is shown or hidden as a whole, never emptied in
        place.** The button carries its instant in its own label, so there is
        no selection for a user to lose, as there is with the selector. In
        a frame in which the trunk is running, the button is taken off the
        panel. A live button is never left labeled with an instant that has
        passed. The button is disabled by the same expression that hides it,
        which is the pairing `tools/agent_identity_check.py` requires of
        every control on this dashboard.

        Args:
            offer: `dashboard_frame.fork_offer`'s result this tick.
            selected: The point to show as selected, or None for no point.
        """

        # An offer of no points is withdrawn like a locked one. It comes only
        # from a trunk whose frame failed, and a live button over an empty
        # selector could only fail (`PL-T2Q2`).
        withdrawn = offer.locked or not offer.points
        list_open = self.point_selector.view().isVisible()

        if list_open and (withdrawn or not set(self._offered) <= set(offer.points)):
            self.point_selector.hidePopup()
            list_open = False

        if list_open:
            self._offer_waiting = (offer, selected)
        else:
            self._offer_waiting = None
            self._write_points(offer.points, selected)

        self.point_selector.setDisabled(withdrawn)
        self.point_selector.setHidden(withdrawn)
        self.take_button.setDisabled(withdrawn)
        self.take_button.setHidden(withdrawn)
        self._point_label.setHidden(withdrawn)
        # The label is written before the button is shown, so the button is
        # never on screen for a frame with an instant the trunk has already left.
        self.here_button.setText(offer.here_label)
        self.here_button.setDisabled(not offer.here_offered)
        self.here_button.setHidden(not offer.here_offered)
        self.lock_text.setText(offer.lock_reason)
        self.lock_text.setHidden(not offer.locked)
        self.pin_text.setText(offer.pinned_notice)
        self.pin_text.setHidden(not offer.pinned_notice)
        self.notice.set_notice(offer.refusal)

    def _write_points(self, points: tuple[ForkPoint, ...], selected: ForkPoint | None) -> None:
        """Fill the selector with `points` where they changed, and select `selected`."""

        with QSignalBlocker(self.point_selector):
            if points != self._offered:
                self.point_selector.clear()

                for point in points:
                    self.point_selector.addItem(point.label, userData=float(point.instant_s))

                self._offered = points

            self.point_selector.setCurrentIndex(
                points.index(selected) if selected in points else -1
            )

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # Qt spells this in camelCase.
        """Write a waiting offer once the selector's list has closed.

        Qt hides the list before it reads which entry the user chose, so the
        offer is written once control returns to the event loop. A choice made
        there reaches the dashboard first, whose own offer then replaces the
        waiting one.
        """

        if event.type() == QEvent.Type.Hide and self._offer_waiting is not None:
            QTimer.singleShot(0, self, self._write_waiting_offer)

        return False

    def _write_waiting_offer(self) -> None:
        if self._offer_waiting is not None:
            self.set_offer(*self._offer_waiting)


def _form_grid(*rows: tuple[QWidget | None, ...]) -> QGridLayout:
    """Lay out a form on a grid, with its rows in the order they are given.

    Each row lists the widget in each of its columns, from left to right, with
    None for an empty cell. The same widget listed in neighboring columns of
    one row spans those columns. So each widget's row and column come from its
    position in the arguments, and the code that builds a form writes no row or
    column number.

    Args:
        rows: The form's rows, from top to bottom.

    Returns:
        The grid, with every widget placed.
    """

    grid = QGridLayout()

    for row, cells in enumerate(rows):
        column = 0

        while column < len(cells):
            widget = cells[column]
            span = 1

            while column + span < len(cells) and cells[column + span] is widget:
                span += 1

            if widget is not None:
                grid.addWidget(widget, row, column, 1, span)

            column += span

    return grid


class MarkButton(Enum):
    """Which edit of the marks a button asks for, so its refusal is shown beside it.

    An Add button belongs to one of the two forms. A Remove button sits on
    each listed mark, and a refusal of a removal is shown under its list.
    """

    ADD_TIME = "add time"
    REMOVE_TIME = "remove time"
    ADD_TARGET = "add target"
    REMOVE_TARGET = "remove target"


@dataclass(frozen=True, slots=True)
class MarkRefusal:
    """Why an edit of the marks was refused, and the button that asked for it.

    Attributes:
        button: The button the user pressed. The refusal is shown under it.
        text: What the refusal says.
    """

    button: MarkButton
    text: str


@dataclass(frozen=True, slots=True)
class MarkUndo:
    """The removal that the Undo button would reverse, and the list it was removed from.

    Attributes:
        button: The Remove button's kind, `REMOVE_TIME` or `REMOVE_TARGET`,
            which names the list the Undo is offered under.
        mark_text: The removed mark's own words (`dashboard_frame.stated_mark`).
    """

    button: MarkButton
    mark_text: str


@dataclass(frozen=True, slots=True)
class MarkEntry:
    """What the user has entered in the marks editor's two forms.

    The dashboard keeps the last entry and writes it into every copy of the
    editor (`MarkEditor.set_entry`). So two Areas that show the Bookmarks View
    show the same entry. A copy built after a switch of Workspace shows the
    entry that the user left there (`PL-CHX0`).

    Attributes:
        instant_s: The instant to mark, in whole seconds.
        time_name: The text of the time bookmark's name field.
        compartment_row: The selected row of the compartment selector.
        height_mac: The height, in multiples of the running agent's 1 MAC.
        target_name: The text of the target's name field.
    """

    instant_s: int
    time_name: str
    compartment_row: int
    height_mac: float
    target_name: str

    def time_bookmark(self) -> TimeBookmark:
        """The time bookmark that the instant and the name describe.

        Raises:
            SimulationConfigurationError: If `CaseInstant` refuses the
                instant, or `TimeBookmark` refuses the name. The editor's
                instant control has the same range, so an instant typed there
                is never refused.
        """

        return TimeBookmark(CaseInstant(self.instant_s), _entered_name(self.time_name))

    def mac_target(self) -> MacTarget:
        """The MAC target that the compartment, the height and the name describe.

        The compartment row counts in `COMPARTMENT_QUANTITIES`, the order in
        which the editor lists the compartments.

        Raises:
            ValueError: If the compartment row selects no compartment.
            SimulationConfigurationError: If `MacTarget` refuses the height
                or the name.
        """

        if not 0 <= self.compartment_row < len(COMPARTMENT_QUANTITIES):
            raise ValueError(
                f"the compartment row {self.compartment_row} selects none of the "
                f"{len(COMPARTMENT_QUANTITIES)} compartments that a target can mark"
            )

        return MacTarget(
            COMPARTMENT_QUANTITIES[self.compartment_row],
            MacMultiple(self.height_mac),
            _entered_name(self.target_name),
        )

    def without_names(self) -> MarkEntry:
        """This entry with both name fields emptied, as they are after a mark is added.

        The instant, the compartment and the height are kept. Adding a second
        mark near the first is the common case. A name is emptied because
        reusing it would give two marks the same name.
        """

        return replace(self, time_name="", target_name="")

    def held_within(self, reachable_height_mac: float) -> MarkEntry:
        """This entry as the editor holds it under the height bound.

        The height is held within the bound, as the height control holds it.
        So a copy built later shows what the copies on screen show
        (`PL-CHX0`).
        """

        return replace(
            self,
            height_mac=round(
                min(max(self.height_mac, MAC_DISPLAY_RESOLUTION_MAC), reachable_height_mac),
                MAC_DISPLAY_DECIMALS,
            ),
        )


def _entered_name(text: str) -> str | None:
    """What a name field says, or `None` where the user left it empty.

    An empty field means "list it under its own value" rather than "name it
    nothing". `bookmarks.TimeBookmark` refuses a blank string in order to
    keep that distinction.
    """

    entered = text.strip()

    return entered or None


class MarkEditor(QWidget):
    """The two forms in which the user adds both kinds of mark.

    The editor sits in the Bookmarks View, below the two lists of marks. Each
    row of those lists carries the button that removes its mark
    (`MarkList`), so the editor holds no list of its own and each mark is
    listed once (`PL-G1JM`). Each Area that shows that View holds its own copy
    (`BookmarksPanel`). The editor opens no window. A window could cover the
    readouts that `docs/INTERFACE.md` § "Minimum displayed outputs" requires
    while a run plays, and on Wayland the application can neither place a
    window nor find out where the user has dragged it. An Area cannot cover
    those readouts, because the layout keeps them in a region outside every
    Area (`PL-CHX0`).

    One editor serves both kinds of mark. The reference simulator uses that
    shape, and `PL-LPLD` was scoped on it. Both forms are visible at once,
    and each has its own Add button, on the row of the last field it reads.
    A tab or a kind selector would turn the choice of which kind is being
    added into a mode. The two collections also have different fields, not
    the same fields under a different kind, so a shared form would have
    nothing in common to hold. Each Add button shows its own refusal directly
    under its form, so the refusal is in sight of the button that was
    pressed.

    **Each input control declares its own colors, as a palette**
    (`PL-RKRY`). Their fills and the spin boxes' steppers paint from palette
    roles. The View that holds the editor declares its surface with a
    stylesheet, and a stylesheet on a parent makes the controls under it take
    the application palette rather than the parent's. So each control
    declares the roles itself (`declare_interface_colours`).

    **The height a target may be set to is bounded by the running agent.**
    The bound is here rather than on `MacTarget`, because it belongs to the
    agent rather than to the mark. No compartment can exceed the delivered
    concentration, and the vaporizer's own maximum bounds the delivered
    concentration. So no run of this agent could ever cross a target above
    `max_delivered_concentration_percent / agent_mac_percent`. Refusing such
    a target in the control follows `.claude/rules/expert-review.md`'s
    preference for an interface that prevents an error over one that reports
    it afterwards. The bound moves with the agent, because the two values it
    is computed from do.

    Attributes:
        entry_edited: Emitted when a field changes, unless `set_entry` wrote
            the change. The dashboard connects it and writes the new entry
            into every other copy of the editor.
        instant_spin: The instant to mark, in seconds.
        instant_preview: That instant in the compound form the clock uses, so
            that no user has to convert between the entry and the display.
        time_label_edit: The optional name for a time bookmark.
        add_time_button: Adds the time bookmark. The view connects its
            `clicked` signal.
        add_time_notice: Why the last press of `add_time_button` was
            refused, hidden when there is nothing to say.
        compartment_combo: The compartment whose value a target is compared
            against.
        height_spin: The height, in multiples of the running agent's 1 MAC.
        target_label_edit: The optional name for a target.
        add_target_button: Adds the target.
        add_target_notice: Why the last press of `add_target_button` was
            refused.
    """

    entry_edited = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self.instant_spin = QSpinBox()
        self.instant_spin.setRange(0, MAXIMUM_ELAPSED_SIMULATION_TIME_S)
        self.instant_spin.setSuffix(INSTANT_ENTRY_SUFFIX)
        self.instant_preview = styled_label(
            format_elapsed(0), color=MUTED, size_px=METRIC_QUALIFIER_SIZE
        )
        self.instant_spin.valueChanged.connect(self._refresh_instant_preview)
        self.time_label_edit = QLineEdit()
        self.time_label_edit.setPlaceholderText(MARK_NAME_PLACEHOLDER)
        self.add_time_button = QPushButton(ADD_MARK_LABEL)
        self.add_time_notice = NoticeLabel(announces=False)

        self.compartment_combo = SelectorComboBox()
        self.compartment_combo.setStyleSheet(selector_stylesheet())

        for quantity in COMPARTMENT_QUANTITIES:
            self.compartment_combo.addItem(trace_style(quantity).label, userData=quantity.value)

        self.height_spin = QDoubleSpinBox()
        self.height_spin.setDecimals(MAC_DISPLAY_DECIMALS)
        self.height_spin.setSingleStep(MAC_DISPLAY_RESOLUTION_MAC)
        self.height_spin.setSuffix(MAC_UNIT_SUFFIX)
        self.target_label_edit = QLineEdit()
        self.target_label_edit.setPlaceholderText(MARK_NAME_PLACEHOLDER)
        self.add_target_button = QPushButton(ADD_MARK_LABEL)
        self.add_target_notice = NoticeLabel(announces=False)

        for field in (self.instant_spin, self.height_spin):
            wheel_only_with_focus(field)

        for control in (
            self.instant_spin,
            self.time_label_edit,
            self.height_spin,
            self.target_label_edit,
        ):
            declare_interface_colours(control)

        for button in (self.add_time_button, self.add_target_button):
            button.setStyleSheet(outlined_button_stylesheet())

        self.instant_spin.valueChanged.connect(self.entry_edited)
        self.time_label_edit.textChanged.connect(self.entry_edited)
        self.compartment_combo.currentIndexChanged.connect(self.entry_edited)
        self.height_spin.valueChanged.connect(self.entry_edited)
        self.target_label_edit.textChanged.connect(self.entry_edited)

        self._build_layout()
        self.set_reachable_height(DEFAULT_MAXIMUM_TARGET_MAC)

    def _build_layout(self) -> None:
        """Lay out the two forms one above the other, each Add button beside its name field."""

        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(BOOKMARK_SECTION_SPACING)

        times_heading = styled_label(TIME_FORM_HEADING, color=INK, bold=True)
        instant_name = styled_label(INSTANT_FIELD_LABEL, color=MUTED)
        time_label_name = styled_label(MARK_NAME_FIELD_LABEL, color=MUTED)
        times_form = _form_grid(
            (times_heading, times_heading, times_heading),
            (instant_name, self.instant_spin, self.instant_preview),
            (time_label_name, self.time_label_edit, self.add_time_button),
            (self.add_time_notice, self.add_time_notice, self.add_time_notice),
        )

        targets_heading = styled_label(TARGET_FORM_HEADING, color=INK, bold=True)
        compartment_name = styled_label(COMPARTMENT_FIELD_LABEL, color=MUTED)
        height_name = styled_label(HEIGHT_FIELD_LABEL, color=MUTED)
        target_label_name = styled_label(MARK_NAME_FIELD_LABEL, color=MUTED)
        targets_form = _form_grid(
            (targets_heading, targets_heading, targets_heading),
            (compartment_name, self.compartment_combo, self.compartment_combo),
            (height_name, self.height_spin, None),
            (target_label_name, self.target_label_edit, self.add_target_button),
            (self.add_target_notice, self.add_target_notice, self.add_target_notice),
        )

        # Both forms have a "Name" field and an "Add" button, so each is named
        # with its form's kind of mark as well (`control_name`).
        time_name = control_name(MARK_NAME_FIELD_LABEL, TIME_MARK_KIND)
        target_name = control_name(MARK_NAME_FIELD_LABEL, TARGET_MARK_KIND)

        for label, control, name in (
            (instant_name, self.instant_spin, None),
            (time_label_name, self.time_label_edit, time_name),
            (compartment_name, self.compartment_combo, None),
            (height_name, self.height_spin, None),
            (target_label_name, self.target_label_edit, target_name),
        ):
            label_control(label, control, name)

        self.add_time_button.setAccessibleName(control_name(ADD_MARK_LABEL, TIME_MARK_KIND))
        self.add_target_button.setAccessibleName(control_name(ADD_MARK_LABEL, TARGET_MARK_KIND))

        # Both forms give their field names the width of the widest name, so
        # the fields of the two forms start at one edge and read as one column.
        names_width = max(
            name.sizeHint().width()
            for name in (instant_name, time_label_name, compartment_name, height_name)
        )

        for form in (times_form, targets_form):
            # The field names keep the width they need, and the fields take
            # the rest. A wide Area then widens the fields rather than the gap
            # between a name and its field, or the Add button.
            form.setColumnMinimumWidth(0, names_width)
            form.setColumnStretch(1, 1)
            column.addLayout(form)

    def _refresh_instant_preview(self, seconds: int) -> None:
        """Restate the entered instant in the form the clock and the axis use."""

        self.instant_preview.setText(format_elapsed(seconds))

    def set_reachable_height(self, maximum_mac: float) -> None:
        """Bound the height control at what the running agent can actually reach.

        Args:
            maximum_mac: The agent's maximum delivered concentration as a
                multiple of its own 1 MAC. The upper bound is this value
                rounded down to the control's resolution, so the control
                never offers a height that the agent cannot reach. The lower
                bound is one count of the displayed resolution, because every
                run is already at a target of zero before it begins.
        """

        self.height_spin.setRange(MAC_DISPLAY_RESOLUTION_MAC, height_entry_maximum_mac(maximum_mac))

    def entry(self) -> MarkEntry:
        """Return what the two forms hold now."""

        return MarkEntry(
            instant_s=self.instant_spin.value(),
            time_name=self.time_label_edit.text(),
            compartment_row=self.compartment_combo.currentIndex(),
            height_mac=self.height_spin.value(),
            target_name=self.target_label_edit.text(),
        )

    def set_entry(self, entry: MarkEntry) -> None:
        """Write `entry` into the two forms without emitting `entry_edited`.

        The dashboard calls this method to copy what the user entered in one
        copy of the editor into the others. Each field's signals are blocked,
        so that the copy is not mistaken for the user editing this one. The
        height control keeps its own range, so a height above the running
        agent's reach is held at that reach, as a typed one is.

        Args:
            entry: The entry to show.
        """

        fields: tuple[QWidget, ...] = (
            self.instant_spin,
            self.time_label_edit,
            self.compartment_combo,
            self.height_spin,
            self.target_label_edit,
        )
        blockers = [QSignalBlocker(field) for field in fields]
        self.instant_spin.setValue(entry.instant_s)
        self.time_label_edit.setText(entry.time_name)
        self.compartment_combo.setCurrentIndex(entry.compartment_row)
        self.height_spin.setValue(entry.height_mac)
        self.target_label_edit.setText(entry.target_name)

        for blocker in blockers:
            blocker.unblock()

        self._refresh_instant_preview(self.instant_spin.value())

    def entered_time_bookmark(self) -> TimeBookmark:
        """The time bookmark the form currently describes (`MarkEntry.time_bookmark`).

        Raises:
            SimulationConfigurationError: As `MarkEntry.time_bookmark` raises it.
        """

        return self.entry().time_bookmark()

    def entered_mac_target(self) -> MacTarget:
        """The MAC target the form currently describes (`MarkEntry.mac_target`).

        Raises:
            SimulationConfigurationError: As `MarkEntry.mac_target` raises it.
        """

        return self.entry().mac_target()

    def clear_entry(self) -> None:
        """Empty the two name fields, for a mark that has just been added.

        The instant, compartment and height are left as they are. Adding a
        second mark near the first is the common case, and a control that
        reset itself would make the second entry take longer than the first.
        A name is cleared because reusing it would give two marks the same
        name.
        """

        self.time_label_edit.clear()
        self.target_label_edit.clear()


def initial_window_geometry(available: QRect, minimum: QSize, fraction: float) -> QRect:
    """The normal geometry: a fraction of the available screen, centered, never below its minimum.

    The geometry is sized from the screen rather than from a pixel count, so
    the window is fully visible on every display and never full screen
    (`PL-005`). The window opens maximized over this geometry (`PL-Z4K6`). So
    this geometry is what a user gets back on un-maximizing, not the size
    first drawn. A minimum wider or taller than the fraction wins, because a
    window that cannot show its own content is worse than one that overhangs
    the screen. The window is still centered on the available area.

    Args:
        available: The screen's available geometry, which is what is left
            after the platform's own bars.
        minimum: The window's minimum size, from its own size hint.
        fraction: How much of `available`'s width and height to take,
            above zero and at most one.

    Returns:
        The window's normal frame geometry.

    Raises:
        ValueError: If `fraction` is not above zero and at most one. A
            window cannot open at zero size or at a size larger than the
            screen.
    """

    if not 0.0 < fraction <= 1.0:
        raise ValueError(
            f"a window opens on a fraction of the screen above zero and at most one, "
            f"not {fraction!r}"
        )

    width = max(round(available.width() * fraction), minimum.width())
    height = max(round(available.height() * fraction), minimum.height())
    left = available.x() + (available.width() - width) // 2
    top = available.y() + (available.height() - height) // 2

    return QRect(left, top, width, height)


class DescribedGraphic(QWidget):
    """A widget that draws a picture of values, and gives a screen reader a text alternative for it.

    Qt describes a plain widget as a client area, which VoiceOver on macOS
    passes over, and nothing a widget paints reaches assistive technology. So
    each such widget reports the role of a graphic, which AT-SPI, UI
    Automation and macOS each report as an image, with a short name and a long
    description. That pair is the text alternative that WCAG 2.2 SC 1.1.1 asks
    of a chart or a diagram (`PL-T9RB`, `PL-R1M6`). A subclass writes both from
    what it last drew, in `graphic_name` and `graphic_description`, and both
    are read when a screen reader asks for them.

    A screen reader that keeps the texts it has read, as the AT-SPI client
    library on Linux does, reads them again only when told that they changed.
    So a subclass calls `report_text_changes` once at the end of its own
    `__init__`, and again after each draw.

    Two Areas that show the same kind of View show two copies of its picture,
    and a name that says only what the picture shows would be the same for
    both. So while another Area shows the same kind of View, the name a
    screen reader is given adds the name of the Area that holds the picture
    (`name_among_copies`, `PL-XV64`).
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        _install_graphic_accessibility()
        # The name and description last reported, or None before the first.
        self._reported_texts: tuple[str, str] | None = None
        # The name of the Area that holds the picture while another Area shows
        # a copy of it, or None.
        self._area: str | None = None

    def graphic_name(self) -> str:
        """Return the short text alternative, which says what the picture shows.

        Raises:
            NotImplementedError: The subclass does not define its name.
        """

        raise NotImplementedError

    def graphic_description(self) -> str:
        """Return the long text alternative, which gives the values the picture shows.

        Raises:
            NotImplementedError: The subclass does not define its description.
        """

        raise NotImplementedError

    def accessible_name(self) -> str:
        """Return what a screen reader calls the picture, adding its Area's name while copied."""

        return control_name(self.graphic_name(), self._area)

    def accessible_description(self) -> str:
        """Return the long description a screen reader is given, opening with the name on macOS.

        VoiceOver reads the description in place of the name
        (`description_is_read_as_the_name`). The name carries what a value
        line does not: the window and whether it is held, and the Area's name
        while another Area shows a copy. So on macOS the description opens
        with the name and a full stop, and elsewhere it is the subclass's
        description alone (`PL-26K2`).
        """

        if description_is_read_as_the_name():
            return f"{self.accessible_name()}.\n{self.graphic_description()}"

        return self.graphic_description()

    def name_among_copies(self, area: str | None) -> None:
        """Add `area` to the picture's name, such as "Concentrations 2", or remove it when None.

        `area` is the name of the Area that holds the picture while another
        Area shows the same kind of View (`AreaName.among_copies`).
        """

        if area != self._area:
            self._area = area
            self.report_text_changes()

    def report_text_changes(self) -> None:
        """Tell assistive technology that the name or the description changed, if either did.

        Qt sends these events for its own widgets when their text changes, as
        `QLabel.setText` does. The first call only records the texts, because
        it comes before any screen reader can have read them.
        """

        texts = (self.accessible_name(), self.accessible_description())
        events = (QAccessible.Event.NameChanged, QAccessible.Event.DescriptionChanged)

        if self._reported_texts is not None:
            for event, before, now in zip(events, self._reported_texts, texts, strict=True):
                if now != before:
                    QAccessible.updateAccessibility(QAccessibleEvent(self, event))

        self._reported_texts = texts


class _DescribedGraphicAccessible(QAccessibleWidget):
    """Describe a `DescribedGraphic` to a screen reader as an image with its text alternative."""

    def __init__(self, graphic: DescribedGraphic) -> None:
        super().__init__(graphic, QAccessible.Role.Graphic)
        self._graphic = graphic

    def text(self, kind: QAccessible.Text) -> str:
        """Return the graphic's name or long description, or Qt's own text for anything else."""

        if kind is QAccessible.Text.Name:
            return self._graphic.accessible_name()

        if kind is QAccessible.Text.Description:
            return self._graphic.accessible_description()

        return QAccessibleWidget.text(self, kind)


def _described_graphic_accessible(key: str, widget: QObject) -> _DescribedGraphicAccessible | None:
    """Return the accessible interface for a `DescribedGraphic`, and nothing for any other object.

    Qt asks each installed factory as `_setting_slider_accessible` describes,
    and keeps the first interface returned.
    """

    if isinstance(widget, DescribedGraphic):
        return _DescribedGraphicAccessible(widget)

    return None


# Whether `_described_graphic_accessible` is installed. Qt keeps one list of
# factories for the process, so one installation serves every graphic.
_graphic_accessibility_installed = False


def _install_graphic_accessibility() -> None:
    """Install `_described_graphic_accessible` the first time a graphic is built.

    PySide6 installs a factory only once a `QApplication` exists, as
    `_install_setting_slider_accessibility` records, and a widget cannot be
    built before one.
    """

    global _graphic_accessibility_installed

    if _graphic_accessibility_installed:
        return

    QAccessible.installFactory(_described_graphic_accessible)
    _graphic_accessibility_installed = True


class FocusRing(QWidget):
    """Draws a ring inside a control's edge while the control has the keyboard focus.

    Under Qt's Fusion style a slider, a combo box drawn by a style sheet, a
    scroll area and a list look the same with and without the focus. A
    `:focus` rule in a slider's or a selector's style sheet changed no pixel
    (`PL-63FQ`). So a keyboard user could not see which control the arrow keys
    would move, which WCAG 2.2 SC 2.4.7 (Focus Visible, Level AA) forbids.

    The ring is a child widget that covers the control, lets the pointer
    through and never takes the focus. So the control keeps its class, its
    style sheet and its size, and nothing moves when the ring appears. The
    ring is `FOCUS_RING_WIDTH` px wide.

    On a scroll box the ring runs along the box's outer edge, where the
    scroll bars lie. So the ring draws each scroll bar that far inside the
    edge, and never crosses one (`keep_scroll_bars_clear_of_ring`).

    The ring shows only when the focus came from the keyboard, which is when
    Qt sets `WA_KeyboardFocusChange` on the window. Fusion applies the same
    rule to the mark it draws on a button or a check box. A click that moves
    the focus clears the attribute, so a click on a blank part of the page,
    which gives the page's scroll area the focus, draws no ring round the
    whole page. A click on the control that already has the focus leaves the
    ring, as Fusion leaves its own mark.

    Args:
        control: The control to mark. The ring becomes its child.
        color: The ring's color, a `theme.py` color. None draws it in the
            text color that the control's style sheet sets, which the agent
            selector needs because its text color follows the running agent.
        radius: The corner radius of the control's edge, in px.
        inset: The width of the control's own edge, in px. The ring is drawn
            inside that edge. So every pixel of the ring changes from the
            control's fill to the ring's color. WCAG 2.2 SC 2.4.13 (Level
            AAA) asks for that change to be at least 3:1 over an area as
            large as a 2 px perimeter.
    """

    def __init__(
        self, control: QWidget, colour: str | None = INK, radius: int = 0, inset: int = 0
    ) -> None:
        super().__init__(control)
        self._control = control
        self._colour = colour
        self._radius = radius
        self._inset = inset
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setGeometry(control.rect())
        control.installEventFilter(self)

        if isinstance(control, QAbstractScrollArea):
            keep_scroll_bars_clear_of_ring(control)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        kind = event.type()

        if kind == QEvent.Type.Resize:
            self.setGeometry(self._control.rect())
        elif kind in (QEvent.Type.FocusIn, QEvent.Type.FocusOut):
            # A scroll bar or a viewport that the control adds later is
            # stacked above the ring, so the ring is raised whenever it may
            # be drawn.
            self.raise_()
            self.update()

        return False

    def showing(self) -> bool:
        """Return whether the ring is drawn: the control has the focus, and the keyboard gave it."""

        window = self._control.window()

        return self._control.hasFocus() and window.testAttribute(
            Qt.WidgetAttribute.WA_KeyboardFocusChange
        )

    def colour(self) -> QColor:
        """Return the color the ring is drawn in now."""

        if self._colour is None:
            return self._control.palette().color(QPalette.ColorRole.ButtonText)

        return QColor(self._colour)

    def paintEvent(self, event: QPaintEvent) -> None:
        if not self.showing():
            return

        painter = QPainter(self)
        paint_focus_ring(painter, QRectF(self.rect()), self.colour(), self._radius, self._inset)
        painter.end()


def keep_scroll_bars_clear_of_ring(box: QAbstractScrollArea) -> None:
    """Draw a scroll box's scroll bars `FOCUS_RING_WIDTH` px inside its outer edge.

    A box's focus ring runs along its outer edge, over the band where Qt draws
    the scroll bars. Where the ring crossed a vertical bar's handle, which
    `qt_style.InterfaceStyle` fills in `MUTED`, the focus changed those pixels
    by only 2.3:1. While the pointer was on the handle, the handle turned
    `INK` and that stretch of the ring vanished into it (`PL-W5J2`). WCAG 2.2
    SC 2.4.13 asks the pixels of the ring to change by 3:1 or more, and its
    Understanding document places the smallest ring that counts against the
    component's outer edge.

    Qt holds each bar in a container at the box's edge, and the container's
    layout places the bar. Its margins keep the band clear on the bar's outer
    sides, so each bar is that much narrower and shorter. Every pixel the ring
    covers is then the box's own surface while the box has no focus.

    Raises:
        RuntimeError: Qt placed a scroll bar in no container with a layout,
            so the ring would still cross it.
    """

    band = FOCUS_RING_WIDTH

    for bar, outer in (
        (box.verticalScrollBar(), QMargins(0, band, band, band)),
        (box.horizontalScrollBar(), QMargins(band, 0, band, band)),
    ):
        holder = bar.parentWidget()
        holder_layout = None if holder is None else holder.layout()

        if holder_layout is None:
            raise RuntimeError(
                f"Qt placed a scroll bar of {type(box).__name__} in no container with a "
                "layout, so its focus ring would cross the bar"
            )

        holder_layout.setContentsMargins(outer)


def paint_focus_ring(
    painter: QPainter, outline: QRectF, colour: QColor, radius: float, inset: float
) -> None:
    """Paint the interface's focus ring inside a control's edge.

    `outline` is the control's outer edge in the painter's coordinates,
    `radius` is the corner radius of that edge and `inset` is its width, all
    in px. The ring is `FOCUS_RING_WIDTH` px wide and lies wholly inside the
    edge. `FocusRing` paints it over a control. `qt_style.InterfaceStyle`
    paints it in an entry, a spin box and a date field, and round a check
    box's label (`PL-NVT4`).
    """

    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, radius > 0)
    pen = QPen(colour)
    pen.setWidth(FOCUS_RING_WIDTH)
    pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    # A pen is centered on its path, so the path runs half the pen's width
    # inside the control's edge, and the whole ring lies inside that edge.
    ring_inset = inset + FOCUS_RING_WIDTH / 2
    ring_radius = max(radius - inset, 0)
    ring = outline.adjusted(ring_inset, ring_inset, -ring_inset, -ring_inset)
    painter.drawRoundedRect(ring, ring_radius, ring_radius)
    painter.restore()


class SelectorComboBox(QComboBox):
    """A combo box that draws the arrow marking its list in its own text color.

    `selector_stylesheet` and `agent_selector_stylesheet` stop the platform
    style drawing the drop-down button, whose edge showed through the rounded
    frame (`PL-9389`). A style sheet cannot draw an arrow without an image
    file, so this class paints one into the space the sheet leaves for it. The
    arrow is a triangle `MENU_ARROW_SIZE` px wide, the size of the View
    chooser's, in the color the style sheet gives the text. So it is
    the running agent's foreground on the agent selector. It is drawn without
    smoothing, so each of its pixels is the text color.

    The selector also carries a `FocusRing`, in that same text color, inside
    its edge.

    A mouse wheel changes the selector only once it has focus
    (`wheel_only_with_focus`). Without that, a user who scrolls past a
    selector would change the branch point, the chart's time base or a unit
    without meaning to (`PL-Q6XK`).

    Attributes:
        focus_ring: The ring drawn while the selector has the keyboard focus.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        wheel_only_with_focus(self)
        self.focus_ring = FocusRing(
            self, colour=None, radius=PANEL_RADIUS, inset=CONTROL_BORDER_WIDTH
        )

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        option = QStyleOptionComboBox()
        self.initStyleOption(option)
        button = self.style().subControlRect(
            QStyle.ComplexControl.CC_ComboBox, option, QStyle.SubControl.SC_ComboBoxArrow, self
        )
        half_width = MENU_ARROW_SIZE // 2
        left = button.center().x() - half_width + 1
        top = button.center().y() - half_width // 2
        painter = QPainter(self)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self.palette().color(QPalette.ColorRole.ButtonText))
        painter.drawPolygon(
            QPolygon(
                [
                    QPoint(left, top),
                    QPoint(left + MENU_ARROW_SIZE, top),
                    QPoint(left + half_width, top + half_width),
                ]
            )
        )
        painter.end()


class _WheelOnlyWithFocus(QObject):
    """An event filter that hands a wheel event to the widget's parent while the widget lacks focus.

    `wheel_only_with_focus` installs one on each widget it is given.
    """

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if (
            event.type() is QEvent.Type.Wheel
            and isinstance(watched, QWidget)
            and not watched.hasFocus()
        ):
            # Ignoring the event makes Qt offer it to each parent in turn, so
            # the scroll area that holds the widget scrolls instead.
            event.ignore()
            return True

        return False


def wheel_only_with_focus(widget: QWidget) -> None:
    """Make `widget` change its value on a mouse wheel only once it has focus.

    Qt's combo box, spin boxes and date field change their value on a wheel
    event even without focus. The Areas sit in a page that scrolls, and a View
    taller than its Area scrolls inside it. So a user scrolling past such a
    control would change its value without meaning to, and often without seeing
    the change (`PL-B396`, `PL-8FSN`, `PL-CHX0`). Once the control has this
    filter, a wheel over it scrolls whatever holds it. A click or the keyboard
    gives the control focus, and the wheel then works as usual.

    The focus policy becomes `StrongFocus`. A spin box's default policy,
    `WheelFocus`, would give the control focus on the first wheel event and
    so let that event change it.
    """

    widget.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    widget.installEventFilter(_WheelOnlyWithFocus(widget))


def description_is_read_as_the_name() -> bool:
    """Return whether the screen reader here reads a widget's description in place of its name.

    It is true on macOS alone. Qt 6.12's macOS bridge hands a widget's
    accessible description to VoiceOver as the element's label and its name as
    the element's title (`qcocoaaccessibilityelement.mm` at tag v6.12.0 of
    `qt/qtbase`). Apple's "Accessibility Programming Guide for OS X" says a
    screen reader asks a button for its label, which defaults to the title,
    and Qt's open bug report QTBUG-140871 records VoiceOver reading a
    description in place of the name, on macOS only. The Windows and Linux
    bridges hand the name over as the name, and the description as a
    description read after it (`PL-26K2`).
    """

    return QApplication.platformName() == "cocoa"


def name_control(control: QWidget, name: str, hint: str = "") -> None:
    """Give a control its name for a screen reader, and a hint of how to use it where it has one.

    On Windows and Linux, the hint is the control's description, which a
    screen reader reads after the name. Where there is no hint, Qt describes
    the control by its tool tip, or an entry field by its placeholder. On
    macOS, VoiceOver reads the description in place of the name
    (`description_is_read_as_the_name`). So there, a control that has a hint,
    a tool tip or a placeholder is described by its name, and the hint goes in
    the help text, which the macOS bridge hands to VoiceOver as the element's
    help (`PL-26K2`). A control with none of the three keeps no description on
    macOS, as before. A help text also shows as a "What's This?" box when the
    user presses Shift+F1 on the focused control, which Qt does for any
    widget that has one.

    Set a control's tool tip and placeholder before naming it, because this
    reads them. This writes the control's name, description and help text, so
    it replaces any written before. Only a text that differs is written, so a
    name written again on each frame sends a screen reader no change.

    Args:
        control: The control to name.
        name: What a screen reader calls the control.
        hint: What the control does or how to use it, such as "The arrow keys
            move it.", or "" where the name says enough.
    """

    if description_is_read_as_the_name():
        placeholder = control.placeholderText() if isinstance(control, QLineEdit) else ""
        stands_in = bool(hint or control.toolTip() or placeholder)
        description, help_text = (name if stands_in else ""), hint
    else:
        description, help_text = hint, ""

    if control.accessibleName() != name:
        control.setAccessibleName(name)

    if control.accessibleDescription() != description:
        control.setAccessibleDescription(description)

    if control.whatsThis() != help_text:
        control.setWhatsThis(help_text)


def label_control(label: QLabel, control: QWidget, name: str | None = None) -> None:
    """Make `label` the label that assistive technology gives `control`, and name the control.

    The label becomes the control's buddy. Qt reports a buddy to each
    platform's accessibility interface as the control's label. On Linux and
    macOS, Qt names a selector by the entry it shows and takes what the
    selector is for from that label alone (`QAccessibleComboBox::text` in Qt
    6.12). So a selector with no buddy reaches a screen reader there as, for
    example, "Sevoflurane" and never as "Agent" (`PL-RK9Z`). Windows names a
    selector by its accessible name, so the control is given one as well. A
    spin box or an entry field takes the name on every platform.

    A `name` is given to the label as well as to the control, while the label
    still shows its own text. Qt reports a label by its accessible name where
    it has one. So on Linux and macOS a selector is said to be for "Playback,
    Run 2" and not for "Playback" alone (`PL-YSFX`). A caller whose name
    changes calls this again with the new name. Only a name that differs is
    written, so a name written again on each frame sends a screen reader no
    change.

    Args:
        label: The label shown beside the control.
        control: The control the label names.
        name: The name for a screen reader, where the label's text alone does
            not say which control it is, such as one of two fields called
            "Name" (`dashboard_frame.control_name`). It is the label's text by
            default.

    Raises:
        ValueError: `name` does not start with the label's text. A name that
            starts with the label shown is what WCAG 2.2's Understanding
            document for SC 2.5.3 (Label in Name) calls best practice, and it
            lets a user of speech input say the label they see. A no-break
            space counts as an ordinary space here, because the words on
            each side of it are the same words (`NumberKeptWithUnitLabel`).
    """

    shown = ordinary_spaces(label.text())

    if name is not None and not ordinary_spaces(name).startswith(shown):
        raise ValueError(
            f"The name {name!r} for a screen reader does not start with the label "
            f"shown beside its control, {shown!r}. Start the name with the "
            "label, as dashboard_frame.control_name does."
        )

    label.setBuddy(control)
    spoken = label.text() if name is None else name
    # On macOS an entry field's placeholder, such as "Optional", becomes its
    # hint, because its description must be its name there (`name_control`).
    # Elsewhere Qt reads the placeholder as the description itself, so a
    # placeholder changed later is still the one read.
    hint = (
        control.placeholderText()
        if description_is_read_as_the_name() and isinstance(control, QLineEdit)
        else ""
    )
    name_control(control, spoken, hint)

    if label.accessibleName() != ("" if name is None else name):
        label.setAccessibleName("" if name is None else name)


class FocusedDateEdit(QDateEdit):
    """A date field that a mouse wheel changes only once it has focus (`wheel_only_with_focus`).

    Without it, a wheel over the price form would step the date of a price,
    and the form would then keep that date as one the user chose
    (`PL-8FSN`).
    """

    def __init__(self) -> None:
        super().__init__()
        wheel_only_with_focus(self)


class FittedScroll(HeadingScroll):
    """Holds rows that a user reads in order, and scrolls them where its space is too short.

    The box asks for the height that the rows need at the width the box has,
    and takes no more. Where its space is shorter than the rows, it is
    squeezed until `least_height_px` of the rows show, and the user scrolls
    the rows inside the box. A chart View's key, which holds the lines that
    qualify its plot and its legend, is one such box (`PL-CBYS`). Each run's
    list of control changes is another (`PL-HF1B`).

    The box takes the keyboard focus so that the keyboard can scroll it, so
    it carries a name for a screen reader to say when it has the focus
    (`PL-RK9Z`). It is a `HeadingScroll`, so that a row taking the focus is
    scrolled into view in this box and in every box around it in turn.

    The rows sit `ROWS_CLEARANCE_PX` inside the box's edge on every side. So
    the box's focus ring, which runs along that edge, covers no row and keeps
    `FOCUS_RING_GAP` px clear of the text (`PL-VBFS`). Add the box to its
    column with `add_to`, so that its rows, not its edge, line up with the
    column's other rows.

    Args:
        rows: The rows, in the order they are read.
        least_height_px: The height of the rows that the box keeps in view
            however short its space is. The clear band round the rows is
            added to it.
        name: What a screen reader calls the box, such as the heading shown
            above it.
    """

    #: How far inside the box's edge the rows sit on every side, in px: the
    #: focus ring's width and the clear space beside it.
    ROWS_CLEARANCE_PX: Final = FOCUS_RING_WIDTH + FOCUS_RING_GAP

    def __init__(self, rows: Sequence[QWidget], least_height_px: int, name: str) -> None:
        super().__init__()
        self.setAccessibleName(name)
        self._body = QWidget()
        column = QVBoxLayout(self._body)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(VIEW_ROW_SPACING)

        for row in rows:
            column.addWidget(row)

        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        clear = self.ROWS_CLEARANCE_PX
        self.setViewportMargins(clear, clear, clear, clear)
        self.setMinimumHeight(least_height_px + 2 * clear)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        # The box paints nothing of its own, so the panel it sits on shows
        # behind the rows. `setWidget` would otherwise fill the rows'
        # background from the palette.
        self.setStyleSheet(clear_scroll_area_stylesheet())
        self.viewport().setAutoFillBackground(False)
        self.setWidget(self._body)
        self._body.setAutoFillBackground(False)
        FocusRing(self)

    def minimumSizeHint(self) -> QSize:  # Qt spells this in camelCase.
        """The widest row's least width with the scroll bar beside it, and the box's least height.

        The box never scrolls sideways, so a box narrower than its widest row
        would cut that row off at the right. A `QScrollArea`'s own least width
        counts only its scroll bar, so the layout around the box would
        otherwise leave out every row in it (`PL-CBYS`).
        """

        least = super().minimumSizeHint()
        width = (
            self._body.minimumSizeHint().width()
            + self.verticalScrollBar().sizeHint().width()
            + 2 * self.ROWS_CLEARANCE_PX
        )

        return QSize(max(least.width(), width), least.height())

    def sizeHint(self) -> QSize:  # Qt spells this in camelCase.
        """The rows' width and the height they need at the width they have, with the clear band."""

        hint = self._body.sizeHint()
        height = self._body.heightForWidth(self.viewport().width())
        clear = 2 * self.ROWS_CLEARANCE_PX

        return QSize(hint.width() + clear, (hint.height() if height < 0 else height) + clear)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        # The height that the rows need depends on the box's width.
        self.updateGeometry()

    def add_to(self, column: QBoxLayout) -> None:
        """Add the box to the end of `column`, reaching past its place there on every side.

        The box reaches `ROWS_CLEARANCE_PX` past its place on the left and on
        the right, so the column lines up the box's rows with its other rows.
        It reaches the same distance up and down where the column's gap
        between rows allows it and still leaves `FOCUS_RING_GAP` px clear of
        the next row, and less where the gap is narrower. So the box takes
        about as much of the column's height as its rows, and its focus ring
        lies in the column's margins and gaps, outside the rows. A CSS outline
        is drawn the same way: it takes up no space, so it does not move the
        content that the page lines up (MDN, "outline", read 2026-12-05).
        AppKit's alignment rectangle does the same for a view that draws round
        its content (Apple, `NSView.alignmentRectInsets`, read 2026-12-05).

        Raises:
            ValueError: One of `column`'s margins is narrower than the
                distance the box reaches past its place on that side, so the
                box's edge, where its ring is drawn, would be cut off.
        """

        margins = column.contentsMargins()
        across = self.ROWS_CLEARANCE_PX
        down = max(min(across, column.spacing() - FOCUS_RING_GAP), 0)
        sides = {
            "left": (margins.left(), across),
            "right": (margins.right(), across),
            "top": (margins.top(), down),
            "bottom": (margins.bottom(), down),
        }
        short = [
            f"{side} ({reach_px} px past a {margin_px} px margin)"
            for side, (margin_px, reach_px) in sides.items()
            if margin_px < reach_px
        ]

        if short:
            sides_text = short[0] if len(short) == 1 else f"{', '.join(short[:-1])} and {short[-1]}"
            raise ValueError(
                f"the box {self.accessibleName()!r} reaches past its place by more than its "
                f"column's margin on the {sides_text}, so its focus ring would be cut off"
            )

        column.addWidget(self)
        index = column.indexOf(self)
        column.takeAt(index)
        column.insertItem(index, _OverhangingItem(self, across, down))


class _OverhangingItem(QWidgetItem):
    """Lays out a widget larger than the place the layout gives it.

    The layout sizes the place from the widget's own sizes less the
    overhang, then gives the widget that place with `across_px` added on
    the left and on the right, and `down_px` above and below.
    """

    def __init__(self, widget: QWidget, across_px: int, down_px: int) -> None:
        super().__init__(widget)
        self._across_px = across_px
        self._down_px = down_px

    def _smaller(self, size: QSize) -> QSize:
        return QSize(
            max(size.width() - 2 * self._across_px, 0), max(size.height() - 2 * self._down_px, 0)
        )

    def sizeHint(self) -> QSize:  # Qt spells this in camelCase.
        return self._smaller(super().sizeHint())

    def minimumSize(self) -> QSize:  # Qt spells this in camelCase.
        return self._smaller(super().minimumSize())

    def maximumSize(self) -> QSize:  # Qt spells this in camelCase.
        return self._smaller(super().maximumSize())

    def heightForWidth(self, width: int) -> int:  # Qt spells this in camelCase.
        height = super().heightForWidth(width + 2 * self._across_px)

        return height if height < 0 else max(height - 2 * self._down_px, 0)

    def minimumHeightForWidth(self, width: int) -> int:  # Qt spells this in camelCase.
        height = super().minimumHeightForWidth(width + 2 * self._across_px)

        return height if height < 0 else max(height - 2 * self._down_px, 0)

    def setGeometry(self, rect: QRect) -> None:  # Qt spells this in camelCase.
        # The widget is placed directly, bounded by its own largest size.
        # `QWidgetItem.setGeometry` would bound it by this item's smaller one.
        widget = self.widget()

        if widget is None or self.isEmpty():
            return

        across, down = self._across_px, self._down_px
        place = rect.adjusted(-across, -down, across, down)
        place.setSize(place.size().boundedTo(super().maximumSize()))
        widget.setGeometry(place)

    def geometry(self) -> QRect:
        across, down = self._across_px, self._down_px

        return super().geometry().adjusted(across, down, -across, -down)
