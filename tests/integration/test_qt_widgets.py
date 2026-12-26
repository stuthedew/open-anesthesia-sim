"""These tests run the dashboard's leaf widgets without a display, using real controllers.

`app/qt_widgets.py` updates Qt widgets to match `dashboard_frame` values and makes no
decisions of its own. These tests check the few behaviors that belong to the widgets
themselves:

- that a readout's value cannot wrap onto a different line from its unit (`PL-3355`)
- that a slider's position is exactly the printed value (`PL-25KS`, D4)
- that a value written into a slider from a snapshot is never reported back as a change
- that the new-case dialog's default choice keeps the current case
- which cell of the marks editor each field sits in, the order in which Tab visits them, and
  how an entry and a refusal are written into it
- where the window opens (`PL-005`)
- that a selector draws its own arrow and none of the platform's button (`PL-9389`)
- that the "i" button shows and hides its line in the layout, by pointer, touch and keys (`PL-029`)

The widgets render on Qt's `offscreen` platform, which `tests/conftest.py` selects.
"""

import ast
import dataclasses
import math
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Final

import pytest
import shiboken6
from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QSize, Qt
from PySide6.QtGui import (
    QAccessible,
    QAccessibleActionInterface,
    QColor,
    QFocusEvent,
    QFont,
    QFontMetrics,
    QKeyEvent,
    QMouseEvent,
    QPalette,
    QWheelEvent,
)
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QAbstractItemView,
    QAccessibleWidget,
    QApplication,
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QScrollArea,
    QStyle,
    QStyleFactory,
    QStyleOptionComboBox,
    QVBoxLayout,
    QWidget,
)

from anesthesia_sim.app import qt_widgets
from anesthesia_sim.app.control_record import ControlInput
from anesthesia_sim.app.controller import SimulationController
from anesthesia_sim.app.dashboard_frame import (
    COMPARTMENT_FIELD_LABEL,
    EMPTY_METRIC_QUALIFIER,
    EMPTY_METRIC_SECONDARY_VALUE,
    HEIGHT_FIELD_LABEL,
    INSTANT_FIELD_LABEL,
    MARK_NAME_FIELD_LABEL,
    READOUT_PANELS,
    READOUT_RESERVATIONS,
    READOUT_ROW_LADDER,
    TARGET_FORM_HEADING,
    TIME_FORM_HEADING,
    WIDEST_READOUT_SECONDARY,
    WIDEST_READOUT_VALUE,
    ForkOffer,
    ForkPoint,
    Readout,
    SettingReadout,
    fork_offer,
    new_case_question,
    readout_columns,
    readouts,
    setting_readouts,
    setting_value_text,
    slider_position,
    slider_value,
)
from anesthesia_sim.app.formatting import format_flow, format_percent
from anesthesia_sim.app.playback import SUPPORTED_PLAYBACK_RATES
from anesthesia_sim.app.qt_widgets import (
    WINDOW_SCREEN_FRACTION,
    AfterMouseRelease,
    BookmarksPanel,
    DialInput,
    FittedScroll,
    FlowLayout,
    ForkPanel,
    MarkButton,
    MarkEditor,
    MarkEntry,
    MarkRefusal,
    MetricPanel,
    NewCaseDialog,
    NoteButton,
    NoticeLabel,
    NumberKeptWithUnitLabel,
    ParameterSlider,
    ReadoutRow,
    SelectorComboBox,
    announce,
    initial_window_geometry,
    number_kept_with_its_unit,
    style_label,
    styled_label,
    wrapped_lines,
    wrapping_label,
)
from anesthesia_sim.app.stylesheets import (
    agent_selector_stylesheet,
    selector_stylesheet,
    transport_button_stylesheet,
)
from anesthesia_sim.app.theme import (
    ACCENT,
    AGENT_COLOR_SCHEMES,
    ENTRY_NOTE_WIDTH,
    INK,
    MENU_ARROW_SIZE,
    MUTED,
    NOTE_BUTTON_SIDE,
    PANEL,
    PANEL_RADIUS,
    PARAMETER_SLIDER_LEAST_LENGTH,
    WARNING,
)
from anesthesia_sim.core.concentration import Percent, fraction_from_percent
from anesthesia_sim.core.supported_ranges import CaseInstant
from tests.integration.announcement_support import (
    ASSERTIVE,
    POLITE,
    Announcement,
    record_announcements,
)


@pytest.fixture(scope="module")
def application() -> Iterator[QApplication]:
    existing = QApplication.instance()

    yield existing if isinstance(existing, QApplication) else QApplication([])


@pytest.fixture(autouse=True)
def _close_the_windows_each_test_shows(application: QApplication) -> Iterator[None]:
    """Close and delete each window that a test here leaves shown.

    A later test in the same run counts the windows on screen
    (`test_dials_built_again_after_a_halt_follow_the_parameters_chooser` in
    `tests/integration/test_layout_keyboard.py`). It failed whenever a test
    here that shows a window, such as one built by `_TypingCard`, ran first.

    A pop-up, such as a box's list of the nearest steps, is only hidden. Its
    owner deletes it, and deleting it here as well crashed the run.
    """

    before = {shiboken6.getCppPointer(widget)[0] for widget in QApplication.topLevelWidgets()}

    yield

    for widget in QApplication.topLevelWidgets():
        if shiboken6.getCppPointer(widget)[0] not in before and widget.isVisible():
            if widget.windowType() == Qt.WindowType.Popup:
                widget.hide()
            else:
                widget.close()
                widget.deleteLater()

    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    application.processEvents()


def _clock_readout(value: str) -> Readout:
    return Readout(
        "Simulated time", EMPTY_METRIC_QUALIFIER, value, WIDEST_READOUT_SECONDARY, READOUT_PANELS[0]
    )


def _panel(readout: Readout) -> MetricPanel:
    return MetricPanel(
        readout, widest_value=WIDEST_READOUT_VALUE, widest_secondary=WIDEST_READOUT_SECONDARY
    )


def _row(application: QApplication, width: int) -> ReadoutRow:
    snapshot = SimulationController().snapshot()
    row = ReadoutRow(
        readouts(snapshot, SUPPORTED_PLAYBACK_RATES[0]), reservations=READOUT_RESERVATIONS
    )
    row.resize(width, 400)
    row.show()
    application.processEvents()

    return row


def _grid(row: ReadoutRow) -> QGridLayout:
    grid = row.layout()
    assert isinstance(grid, QGridLayout)

    return grid


def _cells(row: ReadoutRow) -> list[tuple[int, int]]:
    """Return the cell where each panel sits, in panel order.

    Every panel occupies exactly one cell.
    """

    grid = _grid(row)
    occupied: dict[QWidget, list[tuple[int, int]]] = {}

    for row_index in range(grid.rowCount()):
        for column in range(grid.columnCount()):
            item = grid.itemAtPosition(row_index, column)
            widget = None if item is None else item.widget()

            if widget is not None:
                occupied.setdefault(widget, []).append((row_index, column))

    cells = [occupied[panel] for panel in row.panels]
    assert all(len(found) == 1 for found in cells), "a readout given more than one cell"

    return [found[0] for found in cells]


def _width_for(row: ReadoutRow, columns: int) -> int:
    """Return the narrowest row width for `columns` panels at their reservations and spacing."""

    return row.width_for(columns)


def _resize(application: QApplication, row: ReadoutRow, width: int) -> None:
    row.resize(width, 400)
    application.processEvents()


def _one_line_height(like: QLabel) -> int:
    """Return the height of a one-line label in `like`'s font, from a label that cannot wrap."""

    reference = QLabel("0s")
    reference.setFont(like.font())

    return reference.sizeHint().height()


def _printed_value(setting: SettingReadout, value: float) -> float:
    """Return the number that the readout beside the slider prints for `value`, parsed back."""

    if setting.control is ControlInput.DELIVERED:
        return float(format_percent(fraction_from_percent(Percent(value))).rstrip("%"))

    return float(format_flow(value).split(" ")[0])


# ---------------------------------------------------------------- readouts


def test_no_metric_value_wraps_away_from_its_unit(application: QApplication) -> None:
    """A value label never breaks a line, however little width the layout offers (`PL-3355`)."""

    container = QWidget()
    panel = _panel(_clock_readout(WIDEST_READOUT_VALUE))
    panel.setParent(container)
    container.resize(1000, 200)
    container.show()
    application.processEvents()
    advance = QFontMetrics(panel.value_label.font()).horizontalAdvance(WIDEST_READOUT_VALUE)

    panel.setGeometry(0, 0, advance // 2, 200)
    application.processEvents()

    assert panel.value_label.wordWrap() is False
    assert panel.secondary_label.wordWrap() is False
    assert not panel.value_label.hasHeightForWidth()
    assert panel.value_label.sizeHint().height() == _one_line_height(panel.value_label)
    assert panel.value_label.heightForWidth(advance // 2) == _one_line_height(panel.value_label)
    assert panel.value_label.width() >= advance
    assert panel.minimum_value_width_px >= advance
    assert panel.minimumWidth() == panel.minimum_value_width_px


def test_every_readout_reserves_a_qualifier_line_and_an_equal_column(
    application: QApplication,
) -> None:
    """The row is scanned across, so no panel may differ in shape from its neighbors (`PL-8M05`).

    Every panel draws all four lines, at the sizes that rank them. Where a
    panel has no gloss or no second unit, it draws a spacer in that line.
    The widest rung of the ladder seats every readout side by side in equal
    columns, so an eighth panel cannot silently split the row.
    """

    row = _row(application, 2000)

    assert len(row.panels) == len(
        readouts(SimulationController().snapshot(), SUPPORTED_PLAYBACK_RATES[0])
    )

    for panel in row.panels:
        assert panel.name_label.text(), "a readout with no name"
        assert panel.qualifier_label.text(), "a readout that does not hold its gloss line open"
        assert panel.value_label.text(), "a readout with no value"
        assert panel.secondary_label.text(), (
            "a readout that does not hold its second-unit line open"
        )
        assert panel.qualifier_label.font().pixelSize() < panel.name_label.font().pixelSize()
        assert panel.secondary_label.font().pixelSize() < panel.value_label.font().pixelSize()

    assert row.columns() == READOUT_ROW_LADDER[0] == len(row.panels)
    assert [cell[0] for cell in _cells(row)] == [0] * len(row.panels)
    grid = _grid(row)
    assert {grid.columnStretch(column) for column in range(row.columns())} == {1}
    assert [grid.columnMinimumWidth(column) for column in range(row.columns())] == list(
        row.panel_minimum_widths_px
    )
    assert row.panel_minimum_widths_px[0] == max(row.panel_minimum_widths_px), (
        "the clock's column carries the widest reservation"
    )


def test_an_empty_gloss_line_is_as_tall_as_a_filled_one(application: QApplication) -> None:
    """A panel with no gloss or no second unit keeps both lines open, so the row keeps one baseline.

    The two spacer lines hold a no-break space. An empty string would give a
    shorter line in most fonts, which CI measured as 15 px against 16 px for
    the second-unit line (`PL-P55M`). So this test measures the labels
    instead of trusting the character. A panel built with both lines empty
    must be as tall, line by line, as a panel in the row with both filled
    (`PL-8M05`).
    """

    row = _row(application, 2000)
    filled = next(
        panel
        for panel in row.panels
        if panel.qualifier_label.text() and panel.secondary_label.text()
    )
    empty = _panel(
        Readout(
            "Simulated time",
            EMPTY_METRIC_QUALIFIER,
            "0s",
            EMPTY_METRIC_SECONDARY_VALUE,
            READOUT_PANELS[0],
        )
    )

    assert empty.qualifier_label.text() == EMPTY_METRIC_QUALIFIER
    assert empty.secondary_label.text() == EMPTY_METRIC_SECONDARY_VALUE
    assert empty.qualifier_label.sizeHint().height() == filled.qualifier_label.sizeHint().height()
    assert empty.secondary_label.sizeHint().height() == filled.secondary_label.sizeHint().height()
    assert empty.qualifier_label.sizeHint().height() > 0
    assert empty.secondary_label.sizeHint().height() > 0
    assert empty.sizeHint().height() == filled.sizeHint().height()


def test_the_clock_reserves_its_width_so_the_panel_cannot_move(application: QApplication) -> None:
    """The one value whose string changes length cannot shift its panel as it ticks."""

    panel = _panel(_clock_readout("0s"))
    reserved = (
        panel.minimumWidth(),
        panel.minimumSizeHint().width(),
        panel.value_label.minimumWidth(),
    )

    panel.set_readout(_clock_readout(WIDEST_READOUT_VALUE))

    assert panel.value_label.text() == WIDEST_READOUT_VALUE
    assert (
        panel.minimumWidth(),
        panel.minimumSizeHint().width(),
        panel.value_label.minimumWidth(),
    ) == reserved
    assert reserved[2] >= QFontMetrics(panel.value_label.font()).horizontalAdvance(
        WIDEST_READOUT_VALUE
    )


def test_the_readout_row_reflows_where_its_panels_stop_fitting(application: QApplication) -> None:
    """The row steps down the ladder at the width that its own reservation sets (`PL-8M05`).

    At the narrowest width that seats seven panels of the measured
    reservation, with the grid's spacing between them, the row is seven
    across. One pixel narrower, it is four across. At every step, no panel
    is laid outside the row. The test reads the widths from the row rather
    than writing them here, so it still passes on any font and at any
    display scale.
    """

    row = _row(application, 2000)
    seven, four, two = (_width_for(row, columns) for columns in (7, 4, 2))
    spacing = _grid(row).horizontalSpacing()

    assert spacing >= 0
    assert row.panel_minimum_width_px > 0
    assert (seven - 1 - four) > 0, "the four-across rung does not fit inside the seven-across width"

    for width, columns in (
        (seven, 7),
        (seven - 1, 4),
        (four, 4),
        (four - 1, 2),
        (two, 2),
        (two - 1, 1),
        (row.width_for(1), 1),
    ):
        _resize(application, row, width)

        assert row.width() == width
        assert row.columns() == columns
        assert columns == readout_columns(width, row.panel_minimum_widths_px, spacing)
        assert max(cell[1] for cell in _cells(row)) == columns - 1
        assert _cells(row) == [
            (index // columns, index % columns) for index in range(len(row.panels))
        ]

        for panel, reservation in zip(row.panels, row.panel_minimum_widths_px, strict=True):
            geometry = panel.geometry()

            assert geometry.width() >= reservation
            assert geometry.x() + geometry.width() <= row.width(), (
                f"a panel laid outside the row at {width} px, {columns} across"
            )


def test_a_squeezed_fitted_scroll_box_keeps_its_least_height_of_rows_in_view(
    application: QApplication,
) -> None:
    """A box squeezed as short as it goes still shows its least height of rows.

    The rows sit inside a clear band that keeps them off the box's focus
    ring (`PL-VBFS`). The band is added to the box's least height, so it
    takes nothing from the rows that a chart's key or a run's record keeps
    in view.
    """

    least_px = 30
    holder = QWidget()
    column = QVBoxLayout(holder)
    column.setContentsMargins(14, 14, 14, 14)
    column.setSpacing(6)
    box = FittedScroll([QLabel(f"Row {number}") for number in range(30)], least_px, "Rows")
    box.add_to(column)
    filler = QWidget()
    filler.setMinimumHeight(500)
    column.addWidget(filler)
    holder.resize(240, 120)
    holder.show()
    application.processEvents()

    assert box.height() == box.minimumHeight(), "the box was not squeezed, so nothing is measured"
    assert box.viewport().height() == least_px


def test_a_narrowed_readout_row_reflows_rather_than_widening_its_scroll_area(
    application: QApplication,
) -> None:
    """The row's minimum width is one column's, so a container can narrow it and it steps down.

    If the row reported its seven-column minimum, a scroll area could never
    narrow it, because a scroll area widens its page to the widest minimum
    and scrolls. The readout row would then never reflow, and the page would
    overhang every window narrower than seven panels. Every panel keeps its
    own reservation, so no value wraps at the narrower count (`PL-3355`).
    """

    row = _row(application, 2000)
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setWidget(row)
    scroll.resize(900, 400)
    scroll.show()
    application.processEvents()
    spacing = _grid(row).horizontalSpacing()

    assert row.minimumSizeHint().width() == row.panel_minimum_width_px
    assert row.minimumSize().width() == row.panel_minimum_width_px
    assert row.width() == scroll.viewport().width()
    assert scroll.horizontalScrollBar().maximum() == 0
    assert not scroll.horizontalScrollBar().isVisible()
    assert row.columns() == readout_columns(row.width(), row.panel_minimum_widths_px, spacing)
    assert 1 < row.columns() < len(row.panels)
    assert row.columns() == 4

    for panel in row.panels:
        geometry = panel.geometry()

        assert geometry.width() >= panel.minimum_value_width_px
        assert geometry.x() + geometry.width() <= row.width()

    scroll.close()


def test_a_flow_layout_wraps_at_its_width_and_lays_nothing_outside_it(
    application: QApplication,
) -> None:
    """The shape of Qt's Flow Layout example: left to right, then the next line."""

    host = QWidget()
    flow = FlowLayout(horizontal_spacing=16, vertical_spacing=6, parent=host)
    labels = [QLabel(f"entry {index} " * 3) for index in range(6)]

    for label in labels:
        flow.addWidget(label)

    widest = max(label.sizeHint().width() for label in labels)
    one_line = max(label.sizeHint().height() for label in labels)
    two_per_line = 2 * widest + 16 + 4

    assert flow.count() == len(labels)
    assert flow.minimumSize().width() == widest
    assert flow.minimumSize().height() == one_line
    # The size hint is the row with every entry on one line (`PL-BQB6`).
    assert flow.sizeHint() == QSize(
        sum(label.sizeHint().width() for label in labels) + 16 * (len(labels) - 1), one_line
    )
    assert flow.hasHeightForWidth()
    assert flow.expandingDirections() == Qt.Orientation(0)
    assert flow.heightForWidth(10_000) == one_line
    assert flow.heightForWidth(two_per_line) == 3 * one_line + 2 * 6

    host.resize(two_per_line, flow.heightForWidth(two_per_line))
    host.show()
    application.processEvents()
    lines = sorted({label.geometry().y() for label in labels})

    assert len(lines) == 3
    assert [label.geometry().y() for label in labels] == [
        lines[0],
        lines[0],
        lines[1],
        lines[1],
        lines[2],
        lines[2],
    ]

    for label in labels:
        assert label.geometry().x() >= 0
        assert label.geometry().right() < two_per_line

    assert flow.takeAt(0) is not None
    assert flow.count() == len(labels) - 1
    assert flow.itemAt(len(labels)) is None
    assert flow.takeAt(len(labels)) is None
    host.close()


class _OneLineLabel(QLabel):
    """Words that wrap, and that ask for the width of one line."""

    def sizeHint(self) -> QSize:  # Qt spells this in camelCase.
        width = self.fontMetrics().horizontalAdvance(self.text()) + 1

        return QSize(width, self.heightForWidth(width))


def test_a_flow_layout_gives_an_item_wider_than_the_row_the_row_s_width(
    application: QApplication,
) -> None:
    """`PL-K4CZ`: words wider than the row wrap inside it, rather than running past its edge.

    The MAC-awake legend entry is such an item. It keeps to one line in a
    wide row and wraps in a narrow one.
    """

    host = QWidget()
    flow = FlowLayout(horizontal_spacing=16, vertical_spacing=6, parent=host)
    label = _OneLineLabel("a band of words that is wider than the row it sits in " * 2)
    label.setWordWrap(True)
    flow.addWidget(label)
    one_line = label.sizeHint()
    narrow = one_line.width() // 3

    assert flow.heightForWidth(one_line.width()) == one_line.height()
    assert flow.heightForWidth(narrow) == label.heightForWidth(narrow)
    assert flow.heightForWidth(narrow) > one_line.height()

    host.resize(narrow, flow.heightForWidth(narrow))
    host.show()
    application.processEvents()

    assert label.geometry().x() == 0
    assert label.geometry().width() == narrow
    assert label.geometry().height() == label.heightForWidth(narrow)
    host.close()


def test_a_flow_layout_s_stretch_puts_the_items_after_it_at_the_line_s_right_end(
    application: QApplication,
) -> None:
    """`PL-BQB6`: a control after a stretch stands at the right end, and wraps to the left.

    An Area's pinned row holds its label, a stretch and a control. Where the
    row has room for both, the control stands at the row's right end, as it
    did in a box layout. Where it has not, the control starts the next line
    at the left edge.
    """

    host = QWidget()
    flow = FlowLayout(horizontal_spacing=8, vertical_spacing=6, parent=host)
    first, last = QLabel("first"), QLabel("last")
    flow.addWidget(first)
    flow.add_stretch()
    flow.addWidget(last)
    together = first.sizeHint().width() + 8 + last.sizeHint().width()
    wide = together + 50

    assert flow.sizeHint().width() == together
    assert flow.heightForWidth(wide) == first.sizeHint().height()

    host.resize(wide, flow.heightForWidth(wide))
    host.show()
    application.processEvents()

    assert (first.geometry().x(), first.geometry().y()) == (0, 0)
    assert last.geometry().right() == wide - 1
    assert last.geometry().y() == 0

    narrow = together - 1
    host.resize(narrow, flow.heightForWidth(narrow))
    application.processEvents()

    assert last.geometry().x() == 0
    assert last.geometry().y() == first.sizeHint().height() + 6
    host.close()


def test_a_flow_layout_centres_an_item_on_its_line_where_its_alignment_says_so(
    application: QApplication,
) -> None:
    """`PL-BQB6`: the run's name stands level with the View chooser's title in an Area's header."""

    host = QWidget()
    flow = FlowLayout(horizontal_spacing=8, vertical_spacing=0, parent=host)
    tall = QWidget()
    tall.setFixedSize(40, 31)
    beside, under = QLabel("centred"), QLabel("at the top")
    flow.addWidget(tall)
    flow.addWidget(beside)
    flow.addWidget(under)
    flow.setAlignment(beside, Qt.AlignmentFlag.AlignVCenter)
    host.resize(1000, flow.heightForWidth(1000))
    host.show()
    application.processEvents()

    assert beside.geometry().y() == (31 - beside.sizeHint().height()) // 2
    assert under.geometry().y() == 0
    host.close()


def test_a_flow_layout_hides_a_widget_it_withholds_while_the_row_is_too_narrow_for_it(
    application: QApplication,
) -> None:
    """`PL-BMBB`: a row narrower than a control of fixed width hides it rather than cutting it.

    The item holds a label and a control 120 px wide, as the schematic's
    axis top does. The row hides the item, label and all, while it is
    narrower than the control, says so before it hides it, and shows it again
    once the row is wide enough. A widget that someone else hid stays hidden,
    and one shown again by someone else while the row is too narrow is hidden
    again.
    """

    host = QWidget()
    flow = FlowLayout(horizontal_spacing=8, vertical_spacing=6, parent=host)
    words, item, other = QLabel("words"), QWidget(), QLabel("hidden elsewhere")
    pair = QVBoxLayout(item)
    pair.setContentsMargins(0, 0, 0, 0)
    pair.addWidget(QLabel("Axis top"))
    control = QPushButton("4.5 ×MAC")
    control.setFixedWidth(120)
    pair.addWidget(control)
    flow.addWidget(words)
    flow.addWidget(item)
    flow.addWidget(other)
    flow.withhold_where_narrower(item, control)
    flow.withhold_where_narrower(other, other)
    other.hide()
    withheld: list[QWidget] = []
    restored: list[QWidget] = []
    flow.withholding.connect(lambda widget: withheld.append(widget))
    flow.restored.connect(lambda widget: restored.append(widget))

    # A withheld widget adds nothing to the row's least width, so the row can
    # be drawn narrower than the control.
    assert flow.minimumSize().width() == words.minimumSizeHint().width()
    assert flow.heightForWidth(119) == words.sizeHint().height()

    host.resize(119, 100)
    host.show()
    application.processEvents()

    assert (withheld, restored) == ([item], [])
    assert item.isHidden() and not control.isVisible()
    assert other.isHidden()

    # Shown again by its owner while the row is still too narrow, the item is
    # hidden again rather than drawn cut.
    item.show()
    host.resize(118, 100)
    application.processEvents()

    assert item.isHidden()

    host.resize(200, 100)
    application.processEvents()

    assert restored == [item]
    assert control.isVisible() and control.geometry().width() == 120
    assert other.isHidden()

    taken = flow.takeAt(flow.indexOf(item))
    assert taken is not None and taken.widget() is item
    host.resize(119, 100)
    application.processEvents()

    assert withheld == [item, item]
    host.close()


def test_wrapped_lines_break_between_words_and_end_a_word_too_wide_in_an_ellipsis(
    application: QApplication,
) -> None:
    """`PL-BQB6`: a word wider than the line is cut at the line's width and ends in an ellipsis.

    The expected lines are worked out from the font's own measures, and the
    cut word from Qt's own elision of that word at that width.
    """

    font = QFont(application.font())
    metrics = QFontMetrics(font)
    two_words = metrics.horizontalAdvance("alpha beta") + 1
    narrow = metrics.horizontalAdvance("measurements") // 2
    cut = metrics.elidedText("measurements", Qt.TextElideMode.ElideRight, narrow)

    # The premise: the cut word keeps some letters and ends in an ellipsis.
    assert len(cut) > 1
    assert cut.endswith("\N{HORIZONTAL ELLIPSIS}")
    assert metrics.horizontalAdvance("not") <= narrow

    assert wrapped_lines("alpha beta gamma", font, two_words) == ["alpha beta", "gamma"]
    assert wrapped_lines("alpha beta gamma", font, 10_000) == ["alpha beta gamma"]
    assert wrapped_lines("alpha\nbeta", font, 10_000) == ["alpha", "beta"]
    assert wrapped_lines("not measurements", font, narrow) == ["not", cut]


def test_a_wrapping_label_never_ends_a_line_with_a_number_whose_unit_starts_the_next(
    application: QApplication,
) -> None:
    """`PL-BQB6`: "1 atm." stays on one line, whatever width the label is given.

    The compartment schematic's pinned row says "Tensions are in % of 1
    atm." Wrapped between any two words, some width ends a line with "% of
    1", which a user could take for the unit. Each width from the label's
    one line down to its widest word is tried.
    """

    text = "Tensions are in % of 1 atm."
    label = wrapping_label(text, color=MUTED)
    metrics = QFontMetrics(label.font())
    one_line = metrics.horizontalAdvance(text)
    unit = metrics.horizontalAdvance("1\N{NO-BREAK SPACE}atm.")

    # The premise: some width breaks the words of the plain text after "1".
    assert any(
        line.endswith("1")
        for width in range(unit, one_line)
        for line in wrapped_lines(text, label.font(), width)
    )
    # A label counts "1 atm" as one word in its least width, which "atm"
    # alone would be narrower than.
    short = wrapping_label("of 1 atm", color=MUTED)
    assert short.minimumSizeHint().width() > metrics.horizontalAdvance("1\N{NO-BREAK SPACE}atm")

    for width in range(unit, one_line + 1):
        lines = wrapped_lines(label.text(), label.font(), width)
        assert not any(line.endswith("1") for line in lines[:-1]), (width, lines)


def test_a_space_is_kept_only_between_a_whole_number_and_a_word_that_is_not_a_dash() -> None:
    """`PL-BQB6`: the build line reads the same whatever its commit's last character.

    The build line names the commit, such as "g4561b965". Kept with the next
    word wherever it ended in a digit, the line's wording changed from one
    commit to the next, and the approved wording list failed on every commit
    whose name ended in a digit. A dash follows the release number at a
    release, so the space before a dash stays ordinary too.
    """

    kept = "\N{NO-BREAK SPACE}"
    written = {
        "vapor at 20 °C and 1 atm.": f"vapor at 20{kept}°C and 1{kept}atm.",
        "the numbers 1.5, 3 or 4.5 ×MAC": f"the numbers 1.5, 3{kept}or 4.5{kept}×MAC",
        "a price of 2,000 per litre": f"a price of 2,000{kept}per litre",
        "Version 0.6.24+g4561b965 — Sevoflurane model": (
            "Version 0.6.24+g4561b965 — Sevoflurane model"
        ),
        "Version 0.6.24+g4561b96a — Sevoflurane model": (
            "Version 0.6.24+g4561b96a — Sevoflurane model"
        ),
        "Version 0.7.0 — Sevoflurane model": "Version 0.7.0 — Sevoflurane model",
        "Run 1 – Run 2": "Run 1 – Run 2",
    }

    assert {text: number_kept_with_its_unit(text) for text in written} == written


def test_a_label_that_wraps_keeps_each_number_with_the_next_word_as_its_text_is_set(
    application: QApplication,
) -> None:
    """`PL-9RXB`: the chart's notice about a refused top no longer breaks between "3" and "×MAC".

    A label whose words wrap keeps each number with the next word when it is
    built and each time its text is set. In rich text, such as the wash-in
    View's "F<sub>A</sub>", the words between the tags change and the tags
    do not.
    """

    kept = "\N{NO-BREAK SPACE}"
    label = styled_label("so every chart shows 3 ×MAC", color=MUTED, wrap=True)

    assert isinstance(label, NumberKeptWithUnitLabel)
    assert label.text() == f"so every chart shows 3{kept}×MAC"

    label.setText("vapor at 20 °C and 1 atm")

    assert label.text() == f"vapor at 20{kept}°C and 1{kept}atm"

    label.setText("F<sub>A</sub> at 2 min, <a href='page 2 b'>page 2 of 3</a>")

    assert label.text() == (f"F<sub>A</sub> at 2{kept}min, <a href='page 2 b'>page 2{kept}of 3</a>")

    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setText("1 < 2 atm")

    assert label.text() == f"1{kept}< 2{kept}atm"


def test_rich_text_keeps_a_number_with_a_unit_across_a_tag_and_a_run_of_spaces(
    application: QApplication,
) -> None:
    """`PL-9RXB`: no line breaks after a number at a tag drawn inside a line or at a run of spaces.

    Rich text draws "<b>3</b> ×MAC" with an ordinary space after the "</b>",
    and draws a run of spaces and line breaks as one space. Each was a place
    where a line could end with "3" and the next start with "×MAC". A tag
    that may start a new line, such as "<br>", is not joined across, and a
    number inside a tag's own words is left alone.
    """

    kept = "\N{NO-BREAK SPACE}"
    label = styled_label("", color=MUTED, wrap=True)
    label.setTextFormat(Qt.TextFormat.RichText)
    written = {
        "<b>3</b> ×MAC": f"<b>3</b>{kept}×MAC",
        "3 <i>×MAC</i>": f"3{kept}<i>×MAC</i>",
        "3 </b> <i>×MAC</i>": f"3{kept}</b><i>×MAC</i>",
        "shows 3\n  ×MAC": f"shows 3{kept}×MAC",
        "3 <br>×MAC and 3<br> min": "3 <br>×MAC and 3<br> min",
        "<font size=3 color='red'>x</font> 4 — y": "<font size=3 color='red'>x</font> 4 — y",
        "x<b>3</b> min": "x<b>3</b> min",
    }

    shown = {}

    for text in written:
        label.setText(text)
        shown[text] = label.text()

    assert shown == written

    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setText("shows 3  ×MAC\n3\n×MAC")

    assert label.text() == f"shows 3{kept}{kept}×MAC\n3\n×MAC"


def test_a_plain_label_is_refused_word_wrap(application: QApplication) -> None:
    """`PL-9RXB`: only a label that keeps each number with the next word may wrap its words."""

    plain = QLabel("Tensions are in % of 1 atm.")

    with pytest.raises(TypeError) as refused:
        style_label(plain, color=MUTED, wrap=True)

    assert str(refused.value) == (
        "A QLabel cannot wrap its words. Build a label whose words wrap as a "
        "NumberKeptWithUnitLabel, which keeps each number on the line of the word after it."
    )
    assert not plain.wordWrap()


def test_wrapped_lines_are_none_where_a_word_has_no_room_even_for_an_ellipsis(
    application: QApplication,
) -> None:
    """`PL-BQB6`: a line too narrow for an ellipsis draws none of its words.

    Below the ellipsis's width, Qt's elision of a long word is empty. The
    short words alone would then be drawn without any sign of the words
    left out, so "Run 1, at 10m" could read as "1, at". The widths are
    worked out from the font's own measures and Qt's own elision.
    """

    font = QFont(application.font())
    metrics = QFontMetrics(font)
    ellipsis = metrics.horizontalAdvance("\N{HORIZONTAL ELLIPSIS}")
    too_narrow = ellipsis - 1
    wide_enough = metrics.horizontalAdvance("1, at") + 1

    # The premises: Qt gives no text for "Run" below the ellipsis's width, a
    # short word still fits there, and the ellipsis fits in the wider line.
    assert metrics.elidedText("Run", Qt.TextElideMode.ElideRight, too_narrow) == ""
    assert metrics.horizontalAdvance("1,") <= too_narrow
    assert metrics.elidedText("Run", Qt.TextElideMode.ElideRight, wide_enough) != ""

    assert wrapped_lines("Run 1, at", font, too_narrow) == []
    assert wrapped_lines("Run 1, at", font, 0) == []
    assert wrapped_lines("Run 1, at", font, wide_enough) == ["Run", "1, at"]


def test_a_wrapping_label_narrower_than_its_longest_word_ends_that_word_in_an_ellipsis(
    application: QApplication,
) -> None:
    """`PL-BQB6`: the label draws what a plain label showing the cut word draws.

    Qt draws a word wider than a label past the label's edge, where it is cut
    with nothing to show that it goes on. The reference is a label that is
    given Qt's own elision of the word as its text.
    """

    label = wrapping_label("measurements", color=MUTED)
    metrics = QFontMetrics(label.font())
    narrow = metrics.horizontalAdvance("measurements") // 2
    reference = styled_label(
        metrics.elidedText("measurements", Qt.TextElideMode.ElideRight, narrow), color=MUTED
    )
    reference.setFont(label.font())

    assert label.minimumSizeHint().width() > narrow

    for widget in (label, reference):
        widget.resize(narrow, label.heightForWidth(narrow))
        widget.show()

    application.processEvents()

    assert label.grab().toImage() == reference.grab().toImage()

    # Where the label is as wide as its word, Qt draws the whole word.
    whole = styled_label("measurements", color=MUTED)
    whole.setFont(label.font())

    for widget in (label, whole):
        widget.resize(label.sizeHint())

    application.processEvents()

    assert label.grab().toImage() == whole.grab().toImage()

    for widget in (label, reference, whole):
        widget.close()


def test_a_readout_row_refuses_the_wrong_number_of_readouts(application: QApplication) -> None:
    row = _row(application, 1400)

    with pytest.raises(ValueError, match="7 panels and was given 1 readouts"):
        row.set_readouts([_clock_readout("0s")])


def test_a_readout_row_refuses_readings_of_other_quantities(application: QApplication) -> None:
    """A value shown under another quantity's name is the wrong value (`PL-F2YS`)."""

    row = _row(application, 1400)
    snapshot = SimulationController().snapshot()
    shorter = ReadoutRow(
        readouts(snapshot, SUPPORTED_PLAYBACK_RATES[0])[:6], reservations=READOUT_RESERVATIONS[:6]
    )
    reordered = ReadoutRow(
        readouts(snapshot, SUPPORTED_PLAYBACK_RATES[0])[::-1],
        reservations=READOUT_RESERVATIONS[::-1],
    )

    for other in (shorter, reordered):
        with pytest.raises(ValueError, match="cannot show the readings of a row"):
            row.add_readings(other)

    assert all(len(panel.findChildren(QLabel)) == 5 for panel in row.panels)


def test_a_readout_row_carries_a_second_row_s_readings_under_one_name_each(
    application: QApplication,
) -> None:
    """Each panel gains the other run's value, its second unit and its run's name.

    The other row is hidden. Deleting the returned readings leaves each panel
    with its own five labels again, as dropping a branch does.
    """

    row = _row(application, 1400)
    other = _row(application, 1400)

    readings = row.add_readings(other)
    row.set_run_name("Run 1")
    other.set_run_name("Run 2")
    application.processEvents()

    assert other.isHidden()
    assert len(readings) == len(row.panels) == 7

    for panel, compared, reading in zip(row.panels, other.panels, readings, strict=True):
        assert reading is compared.reading
        assert panel.isAncestorOf(compared.value_label)
        assert panel.isAncestorOf(compared.secondary_label)
        assert panel.run_name_label.text() == "Run 1"
        assert compared.run_name_label.text() == "Run 2"
        assert compared.run_name_label.isVisibleTo(panel)
        assert compared.run_name_label.y() < compared.value_label.y()

    for reading in readings:
        reading.setParent(None)
        reading.deleteLater()

    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    assert all(len(panel.findChildren(QLabel)) == 5 for panel in row.panels)


def test_a_lone_run_s_panel_shows_no_run_name(application: QApplication) -> None:
    row = _row(application, 1400)
    row.set_run_name("Run 1")
    row.set_run_name(None)

    assert all(panel.run_name_label.isHidden() for panel in row.panels)


# ----------------------------------------------------------------- sliders


def _settings() -> tuple[SettingReadout, ...]:
    return setting_readouts(SimulationController().snapshot())


def test_the_value_applied_to_the_model_is_exactly_the_value_printed_above_the_slider(
    application: QApplication,
) -> None:
    """A slider position and the readout above it are one number (`PL-25KS`, D4)."""

    for setting in _settings():
        control = ParameterSlider(setting)
        emitted: list[float] = []
        control.value_changed.connect(lambda value, _input, emitted=emitted: emitted.append(value))
        minimum, maximum = control.slider.minimum(), control.slider.maximum()
        positions = sorted(
            {minimum, maximum, *range(minimum, maximum + 1, max(1, (maximum - minimum) // 40))}
        )

        for position in positions:
            emitted.clear()
            control.slider.setValue(position)

            if position == slider_position(setting.value, setting.decimals):
                continue

            assert emitted == [slider_value(position, setting.decimals)], setting.control
            assert control.value() == emitted[0]
            assert _printed_value(setting, control.value()) == control.value(), setting.control


def test_a_narrow_setting_card_keeps_its_slider_long_enough_to_drag(
    application: QApplication,
) -> None:
    """`PL-V4Q8`: no card is laid out narrow enough to shorten its slider below the least length.

    A slider spread over its whole range in a few dozen pixels moves several
    steps for each pixel the pointer moves. Each card's least width must hold
    a slider of `PARAMETER_SLIDER_LEAST_LENGTH`, so the layout that places the
    card never gives the slider less.
    """

    for setting in _settings():
        control = ParameterSlider(setting)
        control.show()
        control.resize(control.minimumSizeHint())
        application.processEvents()

        assert control.slider.width() >= PARAMETER_SLIDER_LEAST_LENGTH, setting.control


def test_the_slider_steps_at_the_display_resolution(application: QApplication) -> None:
    for setting in _settings():
        control = ParameterSlider(setting)

        assert control.slider.minimum() == slider_position(setting.minimum, setting.decimals)
        assert control.slider.maximum() == slider_position(setting.maximum, setting.decimals)
        assert control.slider.singleStep() == 1
        assert control.slider.pageStep() == 1
        assert control.slider.value() == slider_position(setting.value, setting.decimals)
        assert control.value_label.text() == setting.value_text


def test_driving_a_slider_from_the_snapshot_emits_no_change(application: QApplication) -> None:
    """A value written from the snapshot must never be applied back to it as a change."""

    fresh_gas_flow, delivered, *_ = _settings()
    control = ParameterSlider(delivered)
    emitted: list[float] = []
    control.value_changed.connect(lambda value, _input: emitted.append(value))
    started: list[None] = []
    control.adjustment_started.connect(lambda: started.append(None))
    moved = SettingReadout(
        control=delivered.control,
        name="Isoflurane vaporizer",
        qualifier=delivered.qualifier,
        unit=delivered.unit,
        decimals=delivered.decimals,
        minimum=delivered.minimum,
        maximum=delivered.maximum * 2.0,
        value=delivered.value * 1.5,
        value_text="changed",
        secondary="changed again",
    )

    control.set_setting(moved)
    control.set_setting(fresh_gas_flow)

    assert emitted == []
    assert started == []
    assert control.slider.maximum() == slider_position(
        fresh_gas_flow.maximum, fresh_gas_flow.decimals
    )
    assert control.value() == fresh_gas_flow.value
    assert control.name_label.text() == fresh_gas_flow.name
    assert control.value_label.text() == fresh_gas_flow.value_text


def _wheel_event(slider: QWidget, phase: Qt.ScrollPhase) -> QWheelEvent:
    """One wheel event of one notch, 120 units, upward, at the slider's center."""

    centre = QPointF(slider.width() / 2, slider.height() / 2)

    return QWheelEvent(
        centre,
        slider.mapToGlobal(centre),
        QPoint(),
        QPoint(0, 120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        phase,
        False,
    )


def _key_event(*, repeat: bool) -> QKeyEvent:
    """A Right-arrow press, marked as a held key's repeat or not."""

    return QKeyEvent(
        QEvent.Type.KeyPress, Qt.Key.Key_Right, Qt.KeyboardModifier.NoModifier, "", repeat
    )


def test_each_input_on_a_slider_declares_one_adjustment(application: QApplication) -> None:
    """A press, a key press, a wheel notch and the start of a swipe each declare an adjustment.

    A held key's repeats and a swipe's later events declare none.

    `docs/INTERFACE.md` § "The control-input timeline" makes each input an
    adjustment of its own, and a held key or a swipe one input (`PL-0T2H`,
    `PL-PXTT`).
    """

    control = ParameterSlider(_settings()[0])
    control.resize(400, control.sizeHint().height())
    slider = control.slider
    started: list[str] = []
    inputs = (
        ("press", lambda: QTest.mouseClick(slider, Qt.MouseButton.LeftButton)),
        ("key", lambda: QApplication.sendEvent(slider, _key_event(repeat=False))),
        ("repeat", lambda: QApplication.sendEvent(slider, _key_event(repeat=True))),
        (
            "notch",
            lambda: QApplication.sendEvent(
                slider, _wheel_event(slider, Qt.ScrollPhase.NoScrollPhase)
            ),
        ),
        (
            "swipe begins",
            lambda: QApplication.sendEvent(
                slider, _wheel_event(slider, Qt.ScrollPhase.ScrollBegin)
            ),
        ),
        (
            "swipe moves",
            lambda: QApplication.sendEvent(
                slider, _wheel_event(slider, Qt.ScrollPhase.ScrollUpdate)
            ),
        ),
        (
            "swipe coasts",
            lambda: QApplication.sendEvent(
                slider, _wheel_event(slider, Qt.ScrollPhase.ScrollMomentum)
            ),
        ),
    )

    for name, send in inputs:
        control.adjustment_started.connect(lambda name=name: started.append(name))
        send()
        control.adjustment_started.disconnect()

    assert started == ["press", "key", "notch", "swipe begins"]


def test_a_dragged_thumb_previews_until_release_and_then_applies_once(
    application: QApplication,
) -> None:
    """A pointer drag previews where the thumb stands and applies on release (`PL-5B1N`).

    The value is applied before the preview ends. So the frame drawn when the
    preview ends shows the run under the released setting, and never the old
    setting with the preview gone.
    """

    setting = _settings()[0]
    control = ParameterSlider(setting)
    events: list[tuple[str, float | None]] = []
    control.preview_moved.connect(lambda value: events.append(("preview", value)))
    control.preview_ended.connect(lambda: events.append(("ended", control.value())))
    control.value_changed.connect(
        lambda value, dial_input: events.append((f"applied on {dial_input.value}", value))
    )
    start = slider_position(setting.value, setting.decimals)

    control.slider.setSliderDown(True)
    control.slider.setSliderPosition(start + 5)
    control.slider.setSliderPosition(start + 10)

    held = [
        ("preview", setting.value),
        ("preview", slider_value(start + 5, setting.decimals)),
        ("preview", slider_value(start + 10, setting.decimals)),
    ]
    assert events == held

    control.slider.setSliderDown(False)

    assert events == [
        *held,
        ("applied on a released thumb", slider_value(start + 10, setting.decimals)),
        ("ended", slider_value(start + 10, setting.decimals)),
    ]


def test_a_released_thumb_back_where_it_started_applies_nothing(application: QApplication) -> None:
    setting = _settings()[0]
    control = ParameterSlider(setting)
    applied: list[float] = []
    ended: list[None] = []
    control.value_changed.connect(lambda value, _input: applied.append(value))
    control.preview_ended.connect(lambda: ended.append(None))
    start = slider_position(setting.value, setting.decimals)

    control.slider.setSliderDown(True)
    control.slider.setSliderPosition(start + 5)
    control.slider.setSliderPosition(start)
    control.slider.setSliderDown(False)

    assert ended == [None]
    assert applied == []


def test_a_key_step_applies_at_once_and_previews_nothing(application: QApplication) -> None:
    setting = _settings()[0]
    control = ParameterSlider(setting)
    previewed: list[float] = []
    applied: list[tuple[float, DialInput]] = []
    control.preview_moved.connect(previewed.append)
    control.value_changed.connect(lambda value, dial_input: applied.append((value, dial_input)))
    start = slider_position(setting.value, setting.decimals)

    QTest.keyClick(control.slider, Qt.Key.Key_Right)

    assert applied == [(slider_value(start + 1, setting.decimals), DialInput.STEP)]
    assert previewed == []


# The flow card the typed box's tests use: 0.2 to 15.0 L/min in steps of 0.1,
# with 4.0 L/min in force. It is built here rather than read from a run, so the
# values the tests expect do not come from the code under test.
_TYPED_FLOW = SettingReadout(
    control=ControlInput.FRESH_GAS_FLOW,
    name="Fresh gas flow",
    qualifier="common gas outlet",
    unit="L/min",
    decimals=1,
    minimum=0.2,
    maximum=15.0,
    value=4.0,
    value_text="4.0 L/min",
    secondary="",
)


# What the run's banner opens with when the program closes the test card's box
# while it holds 6.5 L/min, written out here rather than built from the template.
_FLOW_NOT_APPLIED = (
    "Setting not applied — the fresh gas flow box closed while it held 6.5 L/min, "
    "so the fresh gas flow is still at 4.0 L/min"
)


class _TypingCard:
    """A flow card shown in a window beside a button that takes no focus, and its signals.

    The button stands for a control that a click moves no focus to, as a
    button or a slider on macOS is. Each signal is recorded in order:
    ("started",), ("preview", value), ("applied", value, input), ("ended",)
    and ("refused", banner).
    """

    def __init__(self, application: QApplication) -> None:
        self.window = QWidget()
        row = QHBoxLayout(self.window)
        self.card = ParameterSlider(_TYPED_FLOW)
        self.elsewhere = QPushButton("Elsewhere")
        self.elsewhere.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.focusable = QPushButton("Next")
        self.focusable.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        row.addWidget(self.card)
        row.addWidget(self.elsewhere)
        row.addWidget(self.focusable)
        self.signals: list[tuple[object, ...]] = []
        self.card.adjustment_started.connect(lambda: self.signals.append(("started",)))
        self.card.preview_moved.connect(lambda value: self.signals.append(("preview", value)))
        self.card.preview_ended.connect(lambda: self.signals.append(("ended",)))
        self.card.value_changed.connect(
            lambda value, dial_input: self.signals.append(("applied", value, dial_input))
        )
        self.card.entry_refused.connect(lambda refusal: self.signals.append(("refused", refusal)))
        self.window.show()
        self.window.activateWindow()
        QTest.qWaitForWindowActive(self.window)
        self._application = application

    def open(self) -> None:
        """Give the slider the focus and press Return on it, which opens the box."""

        self.card.slider.setFocus(Qt.FocusReason.TabFocusReason)
        QTest.keyClick(self.card.slider, Qt.Key.Key_Return)

    def type(self, text: str) -> None:
        """Open the box, which selects what it holds, and type `text` over it key by key."""

        self.open()
        QTest.keyClicks(self.card.entry, text)

    def enter(self, text: str) -> None:
        """Replace what the box holds with `text` in one edit, as a paste does, opening it first."""

        if not self.card.entry.isVisible():
            self.open()

        self.card.entry.selectAll()
        self.card.entry.insert(text)

    def click(self, widget: QWidget) -> None:
        """Click the middle of `widget`, through the window as the window system does.

        A click sent to the widget itself would bypass the window, where the
        box watches for a press outside it.
        """

        centre = widget.mapTo(self.window, widget.rect().center())
        QTest.mouseClick(
            self.window.windowHandle(),
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
            centre,
        )

    def click_elsewhere(self) -> None:
        """Click the button that takes no focus."""

        self.click(self.elsewhere)

    def settle(self) -> None:
        """Let control return to the event loop, where a dropped value is decided."""

        for _ in range(2):
            self._application.processEvents()


def test_return_on_the_slider_opens_the_box_with_the_setting_in_force_selected(
    application: QApplication,
) -> None:
    """The box is hidden until it is asked for, so it takes no room on the card (`PL-LS34`).

    Return on the slider opens it, as Return opens a Blender number field for
    typing, and applies nothing. The box opens holding the setting in force,
    selected, so the first key typed replaces it. Return on the box, before
    anything is typed, closes it and gives the focus back to the slider.
    """

    typing = _TypingCard(application)

    assert not typing.card.entry.isVisible()

    typing.open()

    assert typing.card.entry.isVisible()
    assert QApplication.focusWidget() is typing.card.entry
    assert typing.card.entry.selectedText() == "4.0"

    QTest.keyClick(typing.card.entry, Qt.Key.Key_Return)

    assert not typing.card.entry.isVisible()
    assert QApplication.focusWidget() is typing.card.slider
    assert typing.signals == []


def test_a_click_on_the_value_above_the_slider_opens_the_box(application: QApplication) -> None:
    """A user who cannot drag opens the box with one click, as on a Blender number field."""

    typing = _TypingCard(application)
    typing.click(typing.card.value_label)

    assert typing.card.entry.isVisible()
    assert QApplication.focusWidget() is typing.card.entry
    assert typing.signals == []


def test_a_typed_step_previews_until_return_and_then_applies_once(
    application: QApplication,
) -> None:
    """`PL-LS34`: a keyboard user sees a setting's preview before applying it.

    Typing 6.5 previews 6 L/min at the first key and 6.5 L/min at the third,
    and applies nothing. The value above the slider still shows the setting in
    force. Return applies 6.5 L/min once, marked as the end of a preview, so
    the frame that ends the preview shows the run under the new setting, as a
    drag's release does. The box then closes and the slider has the focus.
    """

    typing = _TypingCard(application)
    typing.type("6.5")

    assert typing.signals == [("preview", 6.0), ("preview", 6.5)]
    assert typing.card.value_label.text() == "4.0 L/min"

    QTest.keyClick(typing.card.entry, Qt.Key.Key_Return)

    assert typing.signals == [
        ("preview", 6.0),
        ("preview", 6.5),
        ("started",),
        ("applied", 6.5, DialInput.RELEASE),
        ("ended",),
    ]
    assert not typing.card.entry.isVisible()
    assert QApplication.focusWidget() is typing.card.slider


def test_escape_drops_a_typed_value_and_closes_the_box(application: QApplication) -> None:
    typing = _TypingCard(application)
    typing.enter("6.5")
    QTest.keyClick(typing.card.entry, Qt.Key.Key_Escape)

    assert typing.signals == [("preview", 6.5), ("ended",)]
    assert not typing.card.entry.isVisible()
    assert QApplication.focusWidget() is typing.card.slider

    typing.open()

    assert typing.card.entry.text() == "4.0"


#: The values the flow box takes, as a screen reader hears them while the box is
#: open, and as the note and the banner end. Transcribed from the wording the
#: project owner approved for `PL-LS34` on 2026-11-29.
_FLOW_STEPS = "Enter 0.2 L/min to 15.0 L/min, in steps of 0.1 L/min"


@pytest.mark.parametrize(
    ("text", "note"),
    [
        (
            "6.55",
            f'"6.55" falls between two steps. {_FLOW_STEPS}. '
            "Or select the nearest step from the list: 6.5 L/min or 6.6 L/min.",
        ),
        (
            "15.1",
            f'"15.1" is outside the range. {_FLOW_STEPS}. '
            "Or select the nearest step from the list: 15.0 L/min.",
        ),
        (
            "0.1",
            f'"0.1" is outside the range. {_FLOW_STEPS}. '
            "Or select the nearest step from the list: 0.2 L/min.",
        ),
        ("6,5", f'"6,5" is not a number. Use digits, with a point for decimals. {_FLOW_STEPS}.'),
        (
            "6 L/min",
            f'"6 L/min" is not a number. Use digits, with a point for decimals. {_FLOW_STEPS}.',
        ),
        ("", f"The box is empty. {_FLOW_STEPS}."),
    ],
)
def test_text_that_is_not_one_of_the_slider_s_steps_shows_a_note_only_at_return(
    application: QApplication, text: str, note: str
) -> None:
    """`PL-KCQX`: text that is not a step ends any preview, and Return shows why below the box.

    The box first previews 6.5 L/min, so the test also shows that a step
    followed by text that is not one ends the preview. While the text is
    typed, nothing more shows, and a screen reader hears the range and the
    step as the box's hint. Return then applies nothing, keeps the box open
    with the text selected, so the user can correct it, and shows the note
    below the box. The note names what is wrong with the text, then the range
    and the step. A screen reader hears the note as the box's hint. Changing
    the text hides it.
    """

    typing = _TypingCard(application)
    typing.enter("6.5")
    typing.enter(text)

    assert typing.signals == [("preview", 6.5), ("ended",)]
    assert not typing.card.entry_note.isVisible()
    assert typing.card.entry.accessibleDescription() == f"{_FLOW_STEPS}."

    QTest.keyClick(typing.card.entry, Qt.Key.Key_Return)

    assert typing.signals == [("preview", 6.5), ("ended",)]
    assert typing.card.entry.isVisible()
    assert typing.card.entry.text() == text
    assert typing.card.entry.selectedText() == text
    assert typing.card.entry_note.isVisible()
    # The note keeps each number on the line of its unit with a no-break
    # space (`NumberKeptWithUnitLabel`), so its text is read with plain spaces.
    assert typing.card.entry_note.label.text().replace("\N{NO-BREAK SPACE}", " ") == note
    assert typing.card.entry.accessibleDescription() == note

    QTest.keyClick(typing.card.entry, Qt.Key.Key_End)
    QTest.keyClicks(typing.card.entry, "0")

    assert not typing.card.entry_note.isVisible()
    assert typing.card.entry.accessibleDescription() == f"{_FLOW_STEPS}."


def _offered_steps(card: ParameterSlider) -> list[str]:
    """The steps the list below the note offers, in order, or none where it is closed."""

    view = card.nearest_list

    if not view.isVisible():
        return []

    model = view.model()

    return [model.index(row, 0).data() for row in range(model.rowCount())]


@pytest.mark.parametrize(
    ("text", "offered"),
    [
        ("6.55", ["6.5 L/min", "6.6 L/min"]),
        ("15.1", ["15.0 L/min"]),
        ("0.1", ["0.2 L/min"]),
        ("6,5", []),
        ("", []),
    ],
)
def test_return_on_a_number_that_is_not_a_step_lists_the_nearest_steps_and_applies_nothing(
    application: QApplication, text: str, offered: list[str]
) -> None:
    """`PL-C33C`: the list opens with nothing selected, below the note, and applies nothing.

    Text that is not a number, or an empty box, gets no list, because a step
    offered for it would be a guess at what the user meant. The expected
    steps are the flow's 0.1 L/min steps on either side of 6.55, and the ends
    of its 0.2 to 15.0 L/min range.
    """

    typing = _TypingCard(application)
    typing.enter(text)
    QTest.keyClick(typing.card.entry, Qt.Key.Key_Return)

    assert _offered_steps(typing.card) == offered
    assert typing.signals == []
    assert typing.card.entry.isVisible()
    assert typing.card.entry.hasFocus()

    if offered:
        view = typing.card.nearest_list
        note = typing.card.entry_note

        assert not view.currentIndex().isValid()
        assert view.mapToGlobal(QPoint(0, 0)).y() >= note.mapToGlobal(QPoint(0, note.height())).y()


@pytest.mark.parametrize(("downs", "applied"), [(1, 6.5), (2, 6.6)])
def test_a_step_selected_from_the_list_with_the_keyboard_applies_that_step_once(
    application: QApplication, monkeypatch: pytest.MonkeyPatch, downs: int, applied: float
) -> None:
    """`PL-C33C`: the Down Arrow moves into the list and Return applies the step it reaches.

    The keys go to the list, which takes the keyboard while it is open, as
    they do in the running application. The step applies once, as a typed
    step does at Return, and the box closes. The refusal of "6.55" is not
    read out again: before the card handled Return in the list, the box
    received that Return first and read the refusal out to a screen reader
    just after the step had applied.
    """

    typing = _TypingCard(application)
    typing.enter("6.55")
    QTest.keyClick(typing.card.entry, Qt.Key.Key_Return)
    typing.settle()
    recorded = record_announcements(monkeypatch)
    view = typing.card.nearest_list

    for _ in range(downs):
        QTest.keyClick(view, Qt.Key.Key_Down)

    QTest.keyClick(view, Qt.Key.Key_Return)
    typing.settle()

    assert typing.signals == [("started",), ("applied", applied, DialInput.STEP)]
    assert not typing.card.entry.isVisible()
    assert not view.isVisible()
    assert not typing.card.entry_note.isVisible()
    assert [a.message for a in recorded if '"6.55"' in a.message] == []


def test_a_step_clicked_in_the_list_applies_that_step_once(application: QApplication) -> None:
    """`PL-C33C`: a click in the list is not a click outside the box, so only the step applies."""

    typing = _TypingCard(application)
    typing.enter("6.55")
    QTest.keyClick(typing.card.entry, Qt.Key.Key_Return)
    view = typing.card.nearest_list
    second = view.visualRect(view.model().index(1, 0)).center()
    QTest.mouseClick(
        view.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, second
    )
    typing.settle()

    assert typing.signals == [("started",), ("applied", 6.6, DialInput.STEP)]
    assert not typing.card.entry.isVisible()


def test_return_in_the_list_with_no_step_selected_closes_it_and_applies_nothing(
    application: QApplication,
) -> None:
    """`PL-C33C`: a second Return on the same text selects nothing, so nothing applies.

    The note stays, so the user still reads why the text was not applied.
    """

    typing = _TypingCard(application)
    typing.enter("6.55")
    typing.settle()
    QTest.keyClick(typing.card.entry, Qt.Key.Key_Return)
    QTest.keyClick(typing.card.nearest_list, Qt.Key.Key_Return)
    typing.settle()

    assert typing.signals == []
    assert typing.card.entry.text() == "6.55"
    assert typing.card.entry.hasFocus()
    assert typing.card.entry_note.isVisible()
    assert not typing.card.nearest_list.isVisible()


def test_escape_closes_the_list_and_keeps_the_box_open_with_its_text(
    application: QApplication,
) -> None:
    """`PL-C33C`: Escape in the list closes only the list, as in a combo box's list."""

    typing = _TypingCard(application)
    typing.enter("6.55")
    QTest.keyClick(typing.card.entry, Qt.Key.Key_Return)
    QTest.keyClick(typing.card.nearest_list, Qt.Key.Key_Escape)

    assert typing.signals == []
    assert not typing.card.nearest_list.isVisible()
    assert typing.card.entry.isVisible()
    assert typing.card.entry.text() == "6.55"
    assert typing.card.entry.hasFocus()


def test_the_down_arrow_in_the_box_opens_the_list_again_on_its_first_step(
    application: QApplication,
) -> None:
    """`PL-C33C`: the note still offers its steps after Escape, so the Down Arrow reaches them.

    In a combo box the Down Arrow moves into the list wherever the list is
    available, onto its first entry ("Combobox Pattern", W3C ARIA Authoring
    Practices Guide). Return then applies that step.
    """

    typing = _TypingCard(application)
    typing.enter("6.55")
    typing.settle()
    QTest.keyClick(typing.card.entry, Qt.Key.Key_Return)
    view = typing.card.nearest_list
    QTest.keyClick(view, Qt.Key.Key_Escape)
    QTest.keyClick(typing.card.entry, Qt.Key.Key_Down)

    assert view.isVisible()
    assert view.currentIndex().row() == 0
    assert typing.signals == []

    QTest.keyClick(view, Qt.Key.Key_Return)
    typing.settle()

    assert typing.signals == [("started",), ("applied", 6.5, DialInput.STEP)]


def test_the_down_arrow_in_the_box_opens_no_list_once_the_text_changes(
    application: QApplication,
) -> None:
    """`PL-C33C`: a key typed after Return hides the note, and with it the steps it offered."""

    typing = _TypingCard(application)
    typing.enter("6.55")
    typing.settle()
    QTest.keyClick(typing.card.entry, Qt.Key.Key_Return)
    QTest.keyClick(typing.card.nearest_list, Qt.Key.Key_Escape)
    QTest.keyClick(typing.card.entry, Qt.Key.Key_End)
    QTest.keyClick(typing.card.entry, Qt.Key.Key_1)
    QTest.keyClick(typing.card.entry, Qt.Key.Key_Down)

    assert not typing.card.nearest_list.isVisible()
    assert typing.card.entry.text() == "6.551"


def test_the_list_follows_the_note_when_the_widgets_around_the_box_move(
    application: QApplication,
) -> None:
    """`PL-C33C`: the list stays below the note when the page moves the box, as the note does.

    The window's margins grow, which moves the card as a run's banner opening
    above the Areas does (`test_the_note_follows_its_box_when_the_widgets_around_the_box_move`).
    """

    typing = _TypingCard(application)
    typing.window.resize(700, 800)
    typing.enter("6.55")
    typing.settle()
    QTest.keyClick(typing.card.entry, Qt.Key.Key_Return)
    typing.settle()
    view = typing.card.nearest_list
    note = typing.card.entry_note
    shown_at = view.mapToGlobal(QPoint(0, 0))
    layout = typing.window.layout()
    assert layout is not None
    margins = layout.contentsMargins()
    layout.setContentsMargins(
        margins.left() + 40, margins.top() + 60, margins.right(), margins.bottom()
    )
    typing.settle()

    box = typing.card.entry
    box_and_note = QRect(box.mapToGlobal(QPoint(0, 0)), box.size()).united(
        QRect(note.mapToGlobal(QPoint(0, 0)), note.size())
    )
    list_at = QRect(view.mapToGlobal(QPoint(0, 0)), view.size())

    assert view.isVisible()
    assert list_at.topLeft() != shown_at
    # Below the note, or above the box where the screen has no room below:
    # beside them either way, and over neither.
    assert not list_at.intersects(box_and_note)
    assert list_at.left() == box_and_note.left()


def test_a_focus_move_past_the_open_list_leaves_the_box_as_a_tab_does(
    application: QApplication,
) -> None:
    """`PL-C33C`: a move of the focus that bypasses the list still closes the box and reports.

    While the list is open, Qt moves the focus without telling the box that
    lost it. Before the card watched for that move, a Tab sent straight to the
    box left the box and its list open, with no notice, while the focus sat on
    the next control.
    """

    typing = _TypingCard(application)
    typing.enter("6.55")
    typing.settle()
    QTest.keyClick(typing.card.entry, Qt.Key.Key_Return)
    QTest.keyClick(typing.card.entry, Qt.Key.Key_Tab)
    typing.settle()

    assert not typing.card.nearest_list.isVisible()
    assert not typing.card.entry.isVisible()
    assert [signal[0] for signal in typing.signals] == ["refused"]
    assert '"6.55"' in typing.signals[0][1]


def test_typing_in_the_box_closes_the_list_with_the_note(application: QApplication) -> None:
    """`PL-C33C`: the list offers steps for the text it was opened on, so a new key closes it."""

    typing = _TypingCard(application)
    typing.enter("6.55")
    QTest.keyClick(typing.card.entry, Qt.Key.Key_Return)
    QTest.keyClick(typing.card.nearest_list, Qt.Key.Key_5)
    typing.settle()

    # Return selected the text, so the key types over it.
    assert typing.card.entry.text() == "5"
    assert not typing.card.entry_note.isVisible()
    assert not typing.card.nearest_list.isVisible()
    # 5 L/min is a step, so the box previews it as it does any typed step.
    assert typing.signals == [("preview", 5.0)]


def test_the_note_below_the_box_takes_no_room_on_the_card_and_stands_below_the_box(
    application: QApplication,
) -> None:
    """`PL-KCQX`: the note is drawn over what lies under the box, so the card does not grow.

    A line under the box in the card's layout pushed the plots below the
    card out of their Areas. The note is shown below its box, as Microsoft's
    Windows guidelines show a balloon, inside the window, and over the window's
    other widgets. It lets a click through to what lies under it, and a
    wheel turn hides it. A screen reader then hears the range and the step as
    the box's hint again.
    """

    typing = _TypingCard(application)
    typing.window.resize(700, 700)
    typing.enter("6.55")
    typing.settle()
    height_typing = typing.card.height()
    hint_typing = typing.card.sizeHint().height()
    QTest.keyClick(typing.card.entry, Qt.Key.Key_Return)
    typing.settle()
    note = typing.card.entry_note

    assert note.isVisible()
    assert (typing.card.height(), typing.card.sizeHint().height()) == (height_typing, hint_typing)
    assert note.parentWidget() is typing.window
    below_box = typing.card.entry.mapTo(typing.window, QPoint(0, typing.card.entry.height()))
    assert note.geometry().top() == below_box.y()
    assert typing.window.rect().contains(note.geometry())
    # Qt draws a parent's child widgets in the order of its children, so the
    # last one is drawn over the rest.
    assert [child for child in typing.window.children() if isinstance(child, QWidget)][-1] is note
    assert note.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    QTest.mouseMove(typing.window.windowHandle(), note.geometry().center())
    wheel = QWheelEvent(
        QPointF(note.geometry().center()),
        QPointF(typing.window.mapToGlobal(note.geometry().center())),
        QPoint(0, 0),
        QPoint(0, -120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    QApplication.sendEvent(typing.window.windowHandle(), wheel)

    assert not note.isVisible()
    assert typing.card.entry.isVisible()
    assert typing.card.entry.text() == "6.55"
    assert typing.card.entry.accessibleDescription() == f"{_FLOW_STEPS}."


def test_the_note_keeps_a_long_word_whole_and_keeps_inside_the_window(
    application: QApplication,
) -> None:
    """`PL-KCQX`: a note holding a run of 40 digits shows it whole, and stays in the window.

    A wrapped line breaks only between words, so a quoted value wider than the
    note's usual width was cut off at its right edge. The note now widens to
    its longest word. A setting's box no longer takes 40 characters
    (`PL-YXBZ`), so the note is given the 40 digits directly here, because it
    must still keep any word whole. At the window's least size there is no
    room for the note below the box or to the right of the box's left edge,
    so the note stands above the box and moves left to keep inside the
    window.
    """

    typing = _TypingCard(application)
    typing.window.resize(700, 600)
    typing.open()
    typing.settle()
    note = typing.card.entry_note
    note.show_below(typing.card.entry, f'"{"1234567890" * 4}" is outside the range.')
    typing.settle()

    assert note.isVisible()
    assert note.label.width() >= note.label.minimumSizeHint().width()
    assert note.width() > ENTRY_NOTE_WIDTH
    assert typing.window.rect().contains(note.geometry())

    typing.window.resize(typing.window.minimumSizeHint())
    typing.settle()
    typing.enter("6.55")
    QTest.keyClick(typing.card.entry, Qt.Key.Key_Return)
    typing.settle()
    box = typing.card.entry.mapTo(typing.window, QPoint(0, 0))

    assert note.isVisible()
    assert note.geometry().bottom() < box.y()
    assert note.geometry().left() < box.x()
    assert typing.window.rect().contains(note.geometry())


def test_the_note_follows_its_box_when_the_widgets_around_the_box_move(
    application: QApplication,
) -> None:
    """`PL-KCQX`: the note stays below its box when the page moves the box.

    A run's banner opening above the Areas moves every card down while a note
    shows. Here the window's margins grow instead, which moves the card down
    and to the right in the same way.
    """

    typing = _TypingCard(application)
    typing.window.resize(700, 800)
    typing.enter("6.55")
    # The window's resize reaches it on the next pass of the event loop, and
    # a resize of the window hides the note, so it is let through first.
    typing.settle()
    QTest.keyClick(typing.card.entry, Qt.Key.Key_Return)
    typing.settle()
    note = typing.card.entry_note
    shown_at = note.geometry().topLeft()
    layout = typing.window.layout()
    assert layout is not None
    margins = layout.contentsMargins()
    layout.setContentsMargins(
        margins.left() + 40, margins.top() + 60, margins.right(), margins.bottom()
    )
    typing.settle()
    below_box = typing.card.entry.mapTo(typing.window, QPoint(0, typing.card.entry.height()))

    assert below_box != shown_at
    assert note.isVisible()
    assert note.geometry().topLeft() == below_box


def test_typed_text_that_looks_like_a_tag_is_quoted_as_typed_in_the_note_and_the_banner(
    application: QApplication,
) -> None:
    """`PL-KCQX`: "<b>6.5" is quoted with its tag, not drawn as a bold 6.5.

    A Qt label left to guess the format of its text draws text that starts
    with a tag as rich text, so the note and the banner would hide the very
    characters that made the text wrong. Both are plain text instead.
    """

    typing = _TypingCard(application)
    typing.enter("<b>6.5")
    QTest.keyClick(typing.card.entry, Qt.Key.Key_Return)
    note = typing.card.entry_note.label

    assert note.textFormat() == Qt.TextFormat.PlainText
    assert note.text().startswith('"<b>6.5" is not a number.')

    typing.click_elsewhere()
    ((_, refusal),) = typing.signals
    banner = NoticeLabel()
    banner.set_notice(str(refusal))

    assert str(refusal).startswith('Setting refused — the fresh gas flow box held "<b>6.5"')
    assert banner.textFormat() == Qt.TextFormat.PlainText


# 6.5 L/min written with 32 characters, the most a setting's box takes, so
# that one more character is too many (`PL-YXBZ`).
_FULL_BOX = "6.5" + "0" * 29


def _key_past_the_limit(typing: _TypingCard) -> None:
    QTest.keyClick(typing.card.entry, Qt.Key.Key_End)
    QTest.keyClick(typing.card.entry, Qt.Key.Key_0)


def _paste_past_the_limit(typing: _TypingCard) -> None:
    clipboard = QApplication.clipboard()
    clipboard.setText("9" * 400)
    typing.card.entry.selectAll()
    typing.card.entry.paste()


def _screen_reader_value_past_the_limit(typing: _TypingCard) -> None:
    node = QAccessible.queryAccessibleInterface(typing.card.entry)
    assert node is not None
    node.setText(QAccessible.Text.Value, "7" * 60)


def _screen_reader_insertion_past_the_limit(typing: _TypingCard) -> None:
    node = QAccessible.queryAccessibleInterface(typing.card.entry)
    assert node is not None
    editable = node.editableTextInterface()
    assert editable is not None
    editable.insertText(len(_FULL_BOX), "0")


def _set_text_past_the_limit(typing: _TypingCard) -> None:
    typing.card.entry.setText("1" * 40)


@pytest.mark.parametrize(
    ("enter_too_much", "length"),
    [
        (_key_past_the_limit, 33),
        (_paste_past_the_limit, 400),
        (_screen_reader_value_past_the_limit, 60),
        (_screen_reader_insertion_past_the_limit, 33),
        (_set_text_past_the_limit, 40),
    ],
    ids=["key", "paste", "screen reader value", "screen reader insertion", "setText"],
)
def test_an_entry_that_would_fill_the_box_past_32_characters_puts_nothing_in_it(
    application: QApplication,
    monkeypatch: pytest.MonkeyPatch,
    enter_too_much: Callable[[_TypingCard], None],
    length: int,
) -> None:
    """`PL-YXBZ`: the box keeps what it held, and a note says why, with the limit.

    A run of digits that the note or the run's banner quoted whole could widen
    the window past the screen's edge. So the box takes at most 32
    characters. An entry that would pass that limit is refused whole, and
    never cut to the limit, because a cut number can be a different step.
    Each route by which text reaches the box is tried: a key, a paste, and the
    three ways a screen reader writes. Before the fix, each one put the text
    in the box. A `QValidator` would refuse the key and the paste but let the
    screen reader's insertion through, and Return would then do nothing. The
    step the box held still applies at Return. The note is read out to a
    screen reader once control returns to the
    event loop, as every announcement is (`qt_widgets.announce`).
    """

    note = (
        f"Nothing was entered, because the box would have held {length} characters "
        f"and it takes at most 32. {_FLOW_STEPS}."
    )
    typing = _TypingCard(application)
    typing.enter(_FULL_BOX)
    typing.settle()
    recorded = record_announcements(monkeypatch)

    enter_too_much(typing)
    typing.settle()

    assert typing.card.entry.text() == _FULL_BOX
    assert typing.signals == [("preview", 6.5)]
    assert typing.card.entry_note.isVisible()
    assert typing.card.entry_note.label.text().replace("\N{NO-BREAK SPACE}", " ") == note
    assert typing.card.entry.accessibleDescription() == note
    assert recorded == [Announcement(note, ASSERTIVE)]

    QTest.keyClick(typing.card.entry, Qt.Key.Key_Return)

    assert typing.signals == [
        ("preview", 6.5),
        ("started",),
        ("applied", 6.5, DialInput.RELEASE),
        ("ended",),
    ]


def test_a_refused_entry_leaves_the_selection_and_the_cursor_where_they_were(
    application: QApplication,
) -> None:
    """`PL-YXBZ`: an entry the box refuses changes nothing in the box, the cursor included.

    A paste into the middle of "6.5" leaves the cursor where the paste was
    made, and a paste over the whole text leaves the whole text selected, so
    the user can carry on as if the refused entry had not been made. The
    next key the user types is taken as usual, and hides the note.
    """

    typing = _TypingCard(application)
    typing.enter("6.5")
    QApplication.clipboard().setText("9" * 400)
    typing.card.entry.setCursorPosition(1)
    typing.card.entry.paste()

    assert typing.card.entry.text() == "6.5"
    assert typing.card.entry.cursorPosition() == 1
    assert not typing.card.entry.hasSelectedText()
    assert typing.card.entry_note.isVisible()

    typing.card.entry.selectAll()
    typing.card.entry.paste()

    assert typing.card.entry.text() == "6.5"
    assert typing.card.entry.selectedText() == "6.5"

    QTest.keyClicks(typing.card.entry, "7")

    assert typing.card.entry.text() == "7"
    assert not typing.card.entry_note.isVisible()


def test_a_wait_for_the_mouse_release_calls_back_once_the_release_or_a_key_press_is_handled(
    application: QApplication,
) -> None:
    """`PL-KCQX`: the run's banner for dropped text waits for the click that dropped it to end.

    A key press ends the wait too, so a release lost to another application
    does not hold the banner back. Each wait calls back once. That the click
    still lands on what was under the pointer at the press is shown with a
    click on Start (`test_simulation_view_controls.py`).
    """

    window = QWidget()
    window.resize(200, 100)
    window.show()
    QTest.qWaitForWindowExposed(window)
    calls: list[str] = []
    waiting = AfterMouseRelease(window, lambda: calls.append("done"))
    handle = window.windowHandle()

    waiting.wait()
    QTest.mousePress(
        handle, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(5, 5)
    )
    application.processEvents()

    assert calls == []

    QTest.mouseRelease(
        handle, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(5, 5)
    )
    application.processEvents()

    assert calls == ["done"]

    waiting.wait()
    QTest.keyClick(window, Qt.Key.Key_A)
    application.processEvents()

    assert calls == ["done", "done"]

    QTest.mouseClick(
        handle, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(5, 5)
    )
    application.processEvents()

    assert calls == ["done", "done"]


def test_a_click_outside_the_box_applies_the_typed_value_even_where_it_moves_no_focus(
    application: QApplication,
) -> None:
    """A click anywhere outside the box applies a typed step, as Blender's number field does.

    The button takes no focus, so only the window's own record of the press
    tells the box about the click. The third value is not a step, so the
    click drops it, after Return has shown the note, and the card reports the
    refusal for the run's banner (`PL-KCQX`). Return also opened the list of
    the nearest steps, which takes that click first, so the click reaches the
    box through the list (`PL-C33C`). Each click closes the box and hides the
    note.
    """

    typing = _TypingCard(application)
    typing.enter("6.5")
    typing.click_elsewhere()
    typing.enter("7")
    typing.click_elsewhere()
    typing.enter("6.55")
    QTest.keyClick(typing.card.entry, Qt.Key.Key_Return)
    typing.click_elsewhere()

    assert typing.signals == [
        ("preview", 6.5),
        ("started",),
        ("applied", 6.5, DialInput.RELEASE),
        ("ended",),
        ("preview", 7.0),
        ("started",),
        ("applied", 7.0, DialInput.RELEASE),
        ("ended",),
        (
            "refused",
            'Setting refused — the fresh gas flow box held "6.55", which falls between two '
            f"steps. {_FLOW_STEPS}",
        ),
    ]
    assert not typing.card.entry.isVisible()
    assert not typing.card.entry_note.isVisible()


@pytest.mark.parametrize("key", [Qt.Key.Key_Tab, Qt.Key.Key_Backtab])
def test_a_tab_out_of_the_box_with_text_that_is_not_a_step_drops_it_and_reports_it(
    application: QApplication, key: Qt.Key
) -> None:
    """`PL-KCQX`: leaving the box with "6,5" applies nothing and says so for the banner.

    Before the fix the box dropped the text with no word, so a user who
    typed a decimal comma could move on believing 6.5 L/min was set.
    """

    typing = _TypingCard(application)
    typing.enter("6,5")
    QTest.keyClick(typing.card.entry, key)

    assert typing.signals == [
        (
            "refused",
            'Setting refused — the fresh gas flow box held "6,5", which is not a number. '
            f"Use digits, with a point for decimals. {_FLOW_STEPS}",
        )
    ]
    assert not typing.card.entry.isVisible()

    typing.open()

    assert typing.card.entry.text() == "4.0"


def test_escape_and_a_start_over_drop_text_that_is_not_a_step_without_a_refusal(
    application: QApplication,
) -> None:
    """Escape is the user's own way to drop the text, and a start-over drops it for a new run.

    Neither reports a refusal, because neither is the user leaving the box
    believing the text applied.
    """

    typing = _TypingCard(application)
    typing.enter("6,5")
    QTest.keyClick(typing.card.entry, Qt.Key.Key_Return)
    QTest.keyClick(typing.card.entry, Qt.Key.Key_Escape)
    typing.enter("6,5")
    typing.card.cancel_hold()

    assert typing.signals == []
    assert not typing.card.entry.isVisible()
    assert not typing.card.entry_note.isVisible()


def test_a_tab_out_of_the_box_applies_the_typed_value_whichever_way_it_goes(
    application: QApplication,
) -> None:
    """A Tab forward and a Tab back each apply the typed step and close the box.

    The box stands in the slider's place, so a Tab back from it passes over
    the hidden slider to the control before it. In this window that is the
    last button, because the focus wraps round. The slider shows again.
    """

    typing = _TypingCard(application)
    typing.enter("6.5")
    QTest.keyClick(typing.card.entry, Qt.Key.Key_Tab)
    tabbed_to = QApplication.focusWidget()
    typing.enter("7")
    QTest.keyClick(typing.card.entry, Qt.Key.Key_Backtab)

    assert typing.signals == [
        ("preview", 6.5),
        ("started",),
        ("applied", 6.5, DialInput.RELEASE),
        ("ended",),
        ("preview", 7.0),
        ("started",),
        ("applied", 7.0, DialInput.RELEASE),
        ("ended",),
    ]
    assert tabbed_to is typing.focusable
    assert QApplication.focusWidget() is typing.focusable
    assert (typing.card.slider.isVisible(), typing.card.entry.isVisible()) == (True, False)


def test_the_box_takes_the_slider_s_place_while_it_is_open(application: QApplication) -> None:
    """The box stands where the slider was, as a Blender number field turns into a text field.

    So the card grows by no more than the box is taller than the slider, and
    the value in force stays in view above it. The slider comes back, with
    the focus, once the box closes.
    """

    typing = _TypingCard(application)
    card = typing.card
    column = card.layout()
    assert column is not None
    closed_height = card.sizeHint().height()

    typing.open()
    typing.settle()
    open_height = card.sizeHint().height()

    assert (card.slider.isVisible(), card.entry.isVisible(), card.value_label.isVisible()) == (
        False,
        True,
        True,
    )
    assert column.indexOf(card.entry_row) == column.indexOf(card.slider) + 1
    assert open_height - closed_height <= (
        card.entry_row.sizeHint().height() - card.slider.sizeHint().height()
    )

    QTest.keyClick(card.entry, Qt.Key.Key_Escape)

    assert (card.slider.isVisible(), card.entry.isVisible()) == (True, False)
    assert card.slider.hasFocus()


def test_return_while_the_handle_is_held_opens_no_box(application: QApplication) -> None:
    """While a pointer holds the handle, the drag is the one input (`PL-M3H5`)."""

    typing = _TypingCard(application)
    slider = typing.card.slider
    slider.setFocus(Qt.FocusReason.TabFocusReason)
    slider.setSliderDown(True)
    QTest.keyClick(slider, Qt.Key.Key_Return)
    slider.setSliderDown(False)

    assert not typing.card.entry.isVisible()


def _press_the_track(typing: _TypingCard) -> QPoint:
    """Press the flow slider's track at its right end under Fusion, and return the point pressed.

    Under Fusion a left press on the track takes one step, and then repeats
    it while the button is held. The press goes to the window, as a platform
    sends it, so that Qt decides which widget gets the release.
    """

    slider = typing.card.slider
    fusion = QStyleFactory.create("Fusion")
    fusion.setParent(slider)
    slider.setStyle(fusion)
    slider.setFocus(Qt.FocusReason.TabFocusReason)
    at = slider.mapTo(typing.window, QPoint(slider.width() - 3, slider.height() // 2))
    QTest.mousePress(
        typing.window.windowHandle(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at
    )

    return at


def _release(typing: _TypingCard, at: QPoint) -> None:
    QTest.mouseRelease(
        typing.window.windowHandle(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at
    )


#: Longer than the 500 ms Qt waits before it repeats a step on a slider's
#: track, and than the 50 ms between repeats
#: (`QAbstractSlider::setRepeatAction` in qtbase 6.11).
_PAST_A_REPEAT_MS: Final = 700


def test_return_during_a_press_on_the_track_opens_no_box_and_the_steps_end_at_the_release(
    application: QApplication,
) -> None:
    """`PL-0VY7`: a setting changes only while the button is held on the slider's track.

    Before the fix, Return opened the box and hid the slider. Qt sends a
    hidden slider no release, so the flow went on climbing after the button
    was let go, and each step was applied to the run.
    """

    typing = _TypingCard(application)
    at = _press_the_track(typing)
    QTest.keyClick(typing.window.windowHandle(), Qt.Key.Key_Return)
    opened = typing.card.entry.isVisible()
    QTest.qWait(_PAST_A_REPEAT_MS)
    while_held = typing.card.value()
    _release(typing, at)
    QTest.keyClick(typing.window.windowHandle(), Qt.Key.Key_Escape)
    after_release = typing.card.value()
    QTest.qWait(_PAST_A_REPEAT_MS)

    assert opened is False
    assert while_held > 4.1, "the step must repeat while the button is held"
    assert typing.card.value() == after_release

    typing.open()

    assert typing.card.entry.isVisible()


@pytest.mark.parametrize(
    "interrupt",
    [ParameterSlider.cancel_hold, ParameterSlider.let_go],
    ids=["the run starts over", "the Areas change"],
)
def test_a_press_on_the_track_that_the_program_interrupts_takes_no_more_steps(
    application: QApplication, interrupt: Callable[[ParameterSlider], None]
) -> None:
    """`PL-0VY7`: the step stops repeating when the program ends the press.

    The button is still down when that happens, and the slider takes input
    again once it is released. Before the fix, only a hold on the handle could
    be ended, so the steps went on.
    """

    typing = _TypingCard(application)
    at = _press_the_track(typing)
    interrupt(typing.card)
    typing.settle()
    interrupted = list(typing.signals)
    QTest.qWait(_PAST_A_REPEAT_MS)
    held_on = list(typing.signals)
    _release(typing, at)
    QTest.qWait(_PAST_A_REPEAT_MS)

    assert [signal[0] for signal in interrupted] == ["started", "applied"]
    assert held_on == interrupted
    assert typing.signals == interrupted

    typing.open()

    assert typing.card.entry.isVisible()


def test_a_press_with_a_button_that_does_nothing_to_a_slider_still_lets_return_open_the_box(
    application: QApplication,
) -> None:
    """A right press is not a hold, because Qt's slider refuses it."""

    typing = _TypingCard(application)
    slider = typing.card.slider
    at = QPoint(slider.width() - 3, slider.height() // 2)
    right, none = Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier
    QTest.mousePress(slider, right, none, at)
    held = slider.hold
    typing.open()
    # The button is released before any assertion, so that a failure here
    # leaves no button held for the tests that follow.
    QTest.mouseRelease(slider, right, none, at)

    assert held is None
    assert typing.card.entry.isVisible()


_LEFT, _RIGHT = Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton
_NO_KEY: Final = Qt.KeyboardModifier.NoModifier


def test_the_steps_end_with_the_button_that_began_them_while_another_is_down(
    application: QApplication,
) -> None:
    """`PL-0VY7`: Fusion's repeat stops at the left button's release, with the right still down."""

    typing = _TypingCard(application)
    window = typing.window.windowHandle()
    at = _press_the_track(typing)
    QTest.mousePress(window, _RIGHT, _NO_KEY, at)
    QTest.mouseRelease(window, _LEFT, _NO_KEY, at)
    at_release = typing.card.value()
    QTest.qWait(_PAST_A_REPEAT_MS)
    later = typing.card.value()
    QTest.mouseRelease(window, _RIGHT, _NO_KEY, at)

    assert later == at_release
    assert typing.card.slider.hold is None


def _hold_the_handle(typing: _TypingCard) -> QPoint:
    """Press the flow slider's handle, drag it to the right, and return where the pointer is."""

    slider = typing.card.slider
    fusion = QStyleFactory.create("Fusion")
    fusion.setParent(slider)
    slider.setStyle(fusion)
    window = typing.window.windowHandle()
    at = slider.mapTo(typing.window, slider._handle_rect().center())
    QTest.mousePress(window, _LEFT, _NO_KEY, at)
    at += QPoint(20, 0)
    QTest.mouseMove(window, at)

    return at


def _previewing(typing: _TypingCard) -> bool:
    """Whether the card has asked for a preview that it has not yet ended."""

    previews = [signal[0] for signal in typing.signals if signal[0] in ("preview", "ended")]

    return bool(previews) and previews[-1] == "preview"


def test_a_right_click_during_a_drag_leaves_the_drag_as_it_is(application: QApplication) -> None:
    """The handle stays held, and the left button's release then applies the dragged value."""

    typing = _TypingCard(application)
    window = typing.window.windowHandle()
    before = typing.card.value()
    at = _hold_the_handle(typing)
    QTest.mouseClick(window, _RIGHT, _NO_KEY, at)
    held = (typing.card.slider.handle_held, _previewing(typing))
    QTest.mouseRelease(window, _LEFT, _NO_KEY, at)

    assert held == (True, True)
    assert typing.card.value() > before
    assert not _previewing(typing)


def _lose_the_release(typing: _TypingCard, at: QPoint) -> None:
    """Release the button over an open menu, which takes the release, and close the menu."""

    menu = QMenu(typing.window)
    menu.addAction("An entry")
    menu.popup(typing.window.mapToGlobal(QPoint(0, 0)))
    QTest.mouseRelease(typing.window.windowHandle(), _LEFT, _NO_KEY, at)
    menu.close()


def test_a_press_that_follows_a_lost_release_ends_the_earlier_preview(
    application: QApplication,
) -> None:
    """`PL-0VY7`: a second press can come before the slider has noticed that the first is over."""

    typing = _TypingCard(application)
    window = typing.window.windowHandle()
    at = _hold_the_handle(typing)
    _lose_the_release(typing, at)
    still_held = typing.card.slider.handle_held
    QTest.mousePress(window, _LEFT, _NO_KEY, at)
    QTest.mouseRelease(window, _LEFT, _NO_KEY, at)

    assert still_held, "the second press must come before the check of the hold"
    assert not _previewing(typing)
    assert typing.card.slider.hold is None


def test_a_right_drag_after_a_lost_release_sets_nothing(application: QApplication) -> None:
    """`PL-0VY7`: Qt's slider no longer counts the handle as pressed once the hold is let go."""

    typing = _TypingCard(application)
    window = typing.window.windowHandle()
    before = typing.card.value()
    _lose_the_release(typing, _hold_the_handle(typing))
    QTest.qWait(200)
    let_go = (typing.card.slider.hold, _previewing(typing), typing.card.value())
    slider = typing.card.slider
    at = slider.mapTo(typing.window, slider._handle_rect().center())
    QTest.mousePress(window, _RIGHT, _NO_KEY, at)
    QTest.mouseMove(window, at + QPoint(12, 0))
    QTest.mouseRelease(window, _RIGHT, _NO_KEY, at + QPoint(12, 0))

    assert let_go == (None, False, before)
    assert typing.card.value() == before


def test_a_press_whose_first_step_cancels_the_hold_repeats_nothing(
    application: QApplication,
) -> None:
    """`PL-0VY7`: Qt starts its repeat after the step, so the cancel has to outlast the step."""

    typing = _TypingCard(application)
    typing.card.value_changed.connect(lambda *_: typing.card.let_go())
    at = _press_the_track(typing)
    stepped = typing.card.value()
    QTest.qWait(_PAST_A_REPEAT_MS)
    later = typing.card.value()
    _release(typing, at)

    assert later == stepped


def test_return_opens_the_box_after_a_handle_the_program_held_is_let_go(
    application: QApplication,
) -> None:
    """No button's release is coming for such a hold, so nothing is left to wait for."""

    typing = _TypingCard(application)
    typing.card.slider.setSliderDown(True)
    typing.card.let_go()
    typing.open()

    assert typing.card.slider.hold is None
    assert typing.card.entry.isVisible()


@pytest.mark.parametrize("dropped_by", ["another entry", "a new run"])
def test_a_refusal_with_no_steps_to_offer_offers_none_of_an_earlier_entry(
    application: QApplication, dropped_by: str
) -> None:
    """`PL-QYCN`: the Down Arrow never lists the steps nearest a number typed before.

    "8.55" is refused, and the list offers the two steps beside it. The user
    then types 9.0 instead, or the run starts over on a setting that stops at
    5. A paste of 40 digits is then refused with a note that offers nothing.
    Before the fix, the Down Arrow opened the earlier list, and Return
    applied 8.5 L/min.
    """

    typing = _TypingCard(application)
    typing.enter("8.55")
    QTest.keyClick(typing.card.entry, Qt.Key.Key_Return)
    assert _offered_steps(typing.card) == ["8.5 L/min", "8.6 L/min"]
    QTest.keyClick(typing.card.nearest_list, Qt.Key.Key_Escape)

    if dropped_by == "another entry":
        typing.enter("9.0")
    else:
        typing.card.cancel_hold()
        typing.card.set_setting(dataclasses.replace(_TYPED_FLOW, maximum=5.0))

    before = list(typing.signals)
    typing.enter("1" * 40)
    noted = typing.card.entry_note.isVisible()
    QTest.keyClick(typing.card.entry, Qt.Key.Key_Down)

    assert noted
    assert not typing.card.nearest_list.isVisible()
    assert _offered_steps(typing.card) == []
    assert typing.signals == before


def test_an_entry_refused_for_its_length_closes_a_list_that_is_still_open(
    application: QApplication,
) -> None:
    """`PL-QYCN`: a screen reader can write in the box while the list of nearest steps is open."""

    typing = _TypingCard(application)
    typing.enter("6.55")
    QTest.keyClick(typing.card.entry, Qt.Key.Key_Return)
    was_open = typing.card.nearest_list.isVisible()
    typing.card.entry.setText("1" * 40)

    assert was_open
    assert not typing.card.nearest_list.isVisible()
    assert _offered_steps(typing.card) == []


def test_a_box_hidden_for_a_moment_keeps_the_typed_value_and_one_left_hidden_drops_it(
    application: QApplication,
) -> None:
    """An Area that grows to hold the box hides its View for a moment.

    The Area gives the focus back when it shows the View again (`PL-WV2L`),
    and that must not drop what the user is typing. A box that stays hidden
    where it stands, as when its Area becomes too small for its View, has not
    been left by the user, so it drops the typed value once control returns
    to the event loop and applies nothing (`PL-YX5Q`). The run's banner then
    says that the step was not applied (`PL-69MQ`).
    """

    typing = _TypingCard(application)
    typing.enter("6.5")
    typing.focusable.setFocus(Qt.FocusReason.OtherFocusReason)
    typing.card.hide()
    typing.card.show()
    typing.card.entry.setFocus(Qt.FocusReason.OtherFocusReason)
    typing.settle()

    assert typing.signals == [("preview", 6.5)]
    assert typing.card.entry.text() == "6.5"

    typing.card.hide()
    typing.settle()
    typing.card.show()

    assert typing.signals == [("preview", 6.5), ("ended",), ("refused", _FLOW_NOT_APPLIED)]
    assert not typing.card.entry.isVisible()


def test_a_move_of_the_focus_by_the_program_that_does_not_come_back_applies_nothing(
    application: QApplication,
) -> None:
    """`PL-YX5Q`: a typed step applies only where the user left the box.

    An Area moves the focus out of a View that it hides for lack of room, and
    hides the View in the same call (`AreaFrame._move_focus_out_of`). A
    sideways scroll of the page can do that while the user is still typing,
    such as "1" on the way to "10", so the move drops the typed value rather
    than applying it. The run's banner says that the step was not applied
    (`PL-69MQ`).
    """

    typing = _TypingCard(application)
    typing.enter("6.5")
    typing.focusable.setFocus(Qt.FocusReason.OtherFocusReason)
    typing.card.hide()
    typing.settle()
    typing.card.show()

    assert typing.signals == [("preview", 6.5), ("ended",), ("refused", _FLOW_NOT_APPLIED)]
    assert not typing.card.entry.isVisible()


def _move_the_focus_as_a_screen_reader_does(widget: QWidget) -> None:
    """Give `widget` the focus through its accessible focus action, as VoiceOver and UIA do.

    A screen reader that moves the keyboard focus calls this action, and Qt
    reports the move with `Qt.OtherFocusReason`, as it does a move by the
    program (`QAccessibleWidget::doAction` in qtbase 6.11.2, `PL-XMJ8`).
    """

    interface = QAccessible.queryAccessibleInterface(widget)
    assert interface is not None
    actions = interface.actionInterface()
    assert actions is not None
    actions.doAction(QAccessibleActionInterface.setFocusAction())
    assert widget.hasFocus()


def test_a_screen_reader_that_moves_the_focus_out_of_the_box_applies_the_typed_step_once(
    application: QApplication,
) -> None:
    """`PL-XMJ8`: a screen reader's move out of a shown box leaves it as a Tab does.

    Qt gives a screen reader's move the reason it gives a move by the
    program. Before the fix the box therefore dropped 6.5 and the banner
    said it was not applied, where a Tab would have applied it.
    """

    typing = _TypingCard(application)
    typing.enter("6.5")
    _move_the_focus_as_a_screen_reader_does(typing.focusable)
    typing.settle()

    assert typing.signals == [
        ("preview", 6.5),
        ("started",),
        ("applied", 6.5, DialInput.RELEASE),
        ("ended",),
    ]
    assert not typing.card.entry.isVisible()
    assert typing.focusable.hasFocus()


def test_a_screen_reader_that_moves_the_focus_out_of_the_box_reports_text_that_is_not_a_step(
    application: QApplication,
) -> None:
    """`PL-XMJ8`: text that is not a step is dropped and reported, as at a Tab."""

    typing = _TypingCard(application)
    typing.enter("6,5")
    _move_the_focus_as_a_screen_reader_does(typing.focusable)
    typing.settle()

    assert typing.signals == [
        (
            "refused",
            'Setting refused — the fresh gas flow box held "6,5", which is not a number. '
            f"Use digits, with a point for decimals. {_FLOW_STEPS}",
        )
    ]
    assert not typing.card.entry.isVisible()


# Every place in the interface that moves the keyboard focus itself, by module
# and function, with the number of calls. A setting's box that loses the focus
# while it stays shown applies its typed step, because Qt gives a screen
# reader's move and a move by the program the same reason (`PL-XMJ8`). So no
# move by the program may take the focus out of a shown box unless the user
# asked for it. Each entry says why it cannot.
_PROGRAM_FOCUS_MOVES = {
    # The user chose a menu entry, which closed the box before this runs.
    ("area_layout.py", "perform"): 1,
    ("area_layout.py", "focus_border"): 1,
    # The Area is about to hide its View, box and all. The box drops the
    # typed value (test_a_typed_flow_whose_area_hides_its_view_is_dropped_and_reported).
    ("area_layout.py", "_move_focus_out_of"): 1,
    # Runs only while the View chooser has the focus.
    ("area_layout.py", "_give_focus_back"): 1,
    # The user pressed a border or a corner with the mouse.
    ("area_layout.py", "mousePressEvent"): 2,
    # The user pressed the offer to discard a price.
    ("qt_agent_price.py", "_ask"): 1,
    # The box itself takes the focus when it opens, or gives it to its slider
    # as it closes.
    ("qt_widgets.py", "open_entry"): 1,
    ("qt_widgets.py", "_end_entry"): 1,
    # Once, when the dashboard is first shown, before any box can be open.
    ("simulation_view.py", "_focus_first_control"): 1,
    # Runs only while one of the plot's own buttons has the focus.
    ("views.py", "_show_steps"): 1,
    # The user renamed a Workspace or moved between its tabs.
    ("workspace_tabs.py", "rename"): 1,
    ("workspace_tabs.py", "finish_rename"): 1,
    ("workspace_tabs.py", "cancel_rename"): 1,
    ("workspace_tabs.py", "focus_beside"): 1,
}


def test_every_move_of_the_focus_by_the_program_is_one_the_user_asked_for() -> None:
    """`PL-XMJ8`: a new place that moves the focus must be checked against a typed step.

    A box applies its typed step when the focus leaves it while it stays
    shown. A move by the program that runs with no action of the user's, such
    as one on a timer, would apply a value still being typed: "1" on the way
    to "10". This test fails on a call to `setFocus` that is not in
    `_PROGRAM_FOCUS_MOVES`, so that whoever adds one decides whether it can do
    that.
    """

    app = Path(qt_widgets.__file__).parent
    found: dict[tuple[str, str], int] = {}

    for module in sorted(app.glob("*.py")):
        tree = ast.parse(module.read_text(encoding="utf-8"))

        for function in ast.walk(tree):
            if not isinstance(function, ast.FunctionDef | ast.AsyncFunctionDef):
                continue

            calls = sum(
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "setFocus"
                for node in ast.walk(function)
            )

            if calls:
                key = (module.name, function.name)
                found[key] = found.get(key, 0) + calls

    assert found == _PROGRAM_FOCUS_MOVES


def test_a_box_the_program_closes_on_the_setting_in_force_reports_nothing(
    application: QApplication,
) -> None:
    """`PL-69MQ`: dropping the setting in force loses nothing, so the banner says nothing.

    The test card's flow is 4.0 L/min, and "4.00" is that step.
    """

    typing = _TypingCard(application)
    typing.enter("4.00")
    typing.card.hide()
    typing.settle()

    assert ("refused",) not in [signal[:1] for signal in typing.signals]
    assert not typing.card.entry.isVisible()


def test_a_box_taken_out_of_its_window_applies_the_typed_step_once(
    application: QApplication,
) -> None:
    """`PL-YX5Q`: a box taken out of its window, as at a Workspace switch, applies the typed step.

    A Workspace switch takes the old layout out of the window, with the box
    in it (`AreaLayout._build`). The user left the box by switching, so the
    typed step applies, as at a click on the Workspace's tab. Before the fix
    the box dropped it with no word, so the user could believe 6.5 L/min was
    set.
    """

    typing = _TypingCard(application)
    typing.enter("6.5")
    typing.card.setParent(None)
    typing.settle()

    assert typing.signals == [
        ("preview", 6.5),
        ("started",),
        ("applied", 6.5, DialInput.RELEASE),
        ("ended",),
    ]
    assert not typing.card.entry.isVisible()


def test_a_label_s_shortcut_out_of_the_box_applies_the_typed_step_once(
    application: QApplication,
) -> None:
    """`PL-YX5Q`: a label's shortcut is the user's move, so it leaves the box as a Tab does."""

    typing = _TypingCard(application)
    typing.enter("6.5")
    typing.focusable.setFocus(Qt.FocusReason.ShortcutFocusReason)

    assert typing.signals == [
        ("preview", 6.5),
        ("started",),
        ("applied", 6.5, DialInput.RELEASE),
        ("ended",),
    ]
    assert not typing.card.entry.isVisible()
    assert typing.focusable.hasFocus()


def test_the_window_losing_the_focus_to_another_application_keeps_the_typed_value(
    application: QApplication,
) -> None:
    typing = _TypingCard(application)
    typing.enter("6.5")
    QApplication.sendEvent(
        typing.card.entry, QFocusEvent(QEvent.Type.FocusOut, Qt.FocusReason.ActiveWindowFocusReason)
    )
    typing.settle()

    assert typing.signals == [("preview", 6.5)]
    assert typing.card.entry.isVisible()
    assert typing.card.entry.text() == "6.5"


def test_a_start_over_drops_a_typed_value_and_emits_nothing(application: QApplication) -> None:
    """On a Reset or an agent change the run has dropped the preview already (`PL-HPD0`)."""

    typing = _TypingCard(application)
    typing.enter("6.5")
    typing.card.cancel_hold()

    assert typing.signals == [("preview", 6.5)]
    assert not typing.card.entry.isVisible()


def test_a_frame_drawn_while_the_box_holds_typed_text_leaves_the_text(
    application: QApplication,
) -> None:
    """A frame writes the setting in force into the box only while the box holds no typed text."""

    typing = _TypingCard(application)
    typing.enter("6.5")
    at_five = dataclasses.replace(_TYPED_FLOW, value=5.0, value_text="5.0 L/min")
    typing.card.set_setting(at_five)

    assert typing.card.entry.text() == "6.5"
    assert typing.card.value_label.text() == "5.0 L/min"

    QTest.keyClick(typing.card.entry, Qt.Key.Key_Escape)
    typing.open()

    assert typing.card.entry.text() == "5.0"


def test_a_typed_value_equal_to_the_setting_in_force_draws_no_preview_and_applies_nothing(
    application: QApplication,
) -> None:
    typing = _TypingCard(application)
    typing.enter("4.00")
    QTest.keyClick(typing.card.entry, Qt.Key.Key_Return)

    assert typing.signals == []
    assert not typing.card.entry.isVisible()


def test_assistive_technology_hears_the_box_as_its_setting_with_the_unit(
    application: QApplication,
) -> None:
    """The box is named for its setting, and the slider says which key opens the box."""

    card = ParameterSlider(_TYPED_FLOW)

    assert card.entry.accessibleName() == "Fresh gas flow, enter a value in L/min"
    assert card.slider.accessibleDescription() == "Press Return to enter a value."

    card.name_run("Run 2")

    assert card.entry.accessibleName() == "Fresh gas flow for Run 2, enter a value in L/min"


def test_a_value_a_screen_reader_writes_in_the_box_previews_and_return_applies_it(
    application: QApplication,
) -> None:
    """A screen reader's write to the box counts as typing it.

    UI Automation and the macOS accessibility interface set an entry field's
    text through Qt's accessible interface, which writes it with
    `QLineEdit.setText`. Before the fix, the box ignored that write: no
    preview was drawn and Return closed the box and applied nothing.
    """

    typing = _TypingCard(application)
    typing.open()
    node = QAccessible.queryAccessibleInterface(typing.card.entry)
    assert node is not None

    node.setText(QAccessible.Text.Value, "6.5")

    assert typing.signals == [("preview", 6.5)]

    QTest.keyClick(typing.card.entry, Qt.Key.Key_Return)

    assert typing.signals == [
        ("preview", 6.5),
        ("started",),
        ("applied", 6.5, DialInput.RELEASE),
        ("ended",),
    ]


def test_on_macos_voiceover_hears_the_slider_and_the_box_by_their_names_and_the_hints_after(
    application: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    """On macOS each hint is the help text, so VoiceOver still reads the setting's name.

    VoiceOver reads a description in place of the name on macOS
    (`qt_widgets.description_is_read_as_the_name`). Before the fix, a Mac user
    heard the flow slider as "Press Return to enter a value." and the box,
    while its text was not a step, as the range line alone, neither naming
    the setting. The box's hint is the range and the step whenever the box is
    open (`PL-KCQX`).
    """

    monkeypatch.setattr(qt_widgets, "description_is_read_as_the_name", lambda: True)
    typing = _TypingCard(application)
    slider_name = "Fresh gas flow, L/min"
    box_name = "Fresh gas flow, enter a value in L/min"

    assert typing.card.slider.accessibleName() == slider_name
    assert typing.card.slider.accessibleDescription() == slider_name
    assert typing.card.slider.whatsThis() == "Press Return to enter a value."

    typing.enter("6.55")

    assert typing.card.entry.accessibleName() == box_name
    assert typing.card.entry.accessibleDescription() == box_name
    assert typing.card.entry.whatsThis() == (
        "Enter 0.2 L/min to 15.0 L/min, in steps of 0.1 L/min."
    )

    QTest.keyClick(typing.card.entry, Qt.Key.Key_Escape)
    typing.open()

    assert typing.card.entry.accessibleDescription() == box_name
    assert typing.card.entry.whatsThis() == (
        "Enter 0.2 L/min to 15.0 L/min, in steps of 0.1 L/min."
    )


def test_a_key_or_wheel_while_the_thumb_is_held_applies_nothing(application: QApplication) -> None:
    """A held thumb is the only input, so the chart never calls an applied value "not applied".

    Before `PL-M3H5`, a Right key press while the handle was held applied the
    next step at once, while the preview still labeled the held value "not
    applied" until release.
    """

    setting = _settings()[0]
    control = ParameterSlider(setting)
    events: list[tuple[str, float | None]] = []
    control.preview_moved.connect(lambda value: events.append(("preview", value)))
    control.preview_ended.connect(lambda: events.append(("ended", None)))
    control.value_changed.connect(
        lambda value, dial_input: events.append((f"applied on {dial_input.value}", value))
    )
    start = slider_position(setting.value, setting.decimals)
    control.slider.setSliderDown(True)
    control.slider.setSliderPosition(start + 5)
    held = list(events)

    QTest.keyClick(control.slider, Qt.Key.Key_Right)
    control.slider.wheelEvent(_wheel_event(control.slider, Qt.ScrollPhase.NoScrollPhase))

    assert events == held
    assert control.slider.sliderPosition() == start + 5

    control.slider.setSliderDown(False)

    assert events == [
        *held,
        ("applied on a released thumb", slider_value(start + 5, setting.decimals)),
        ("ended", None),
    ]


def test_a_key_or_swipe_begun_while_the_thumb_was_held_stays_ignored_after_the_release(
    application: QApplication,
) -> None:
    """A key held through the release, or a swipe begun during the hold, adds nothing to the drag.

    Their later events are a held key's repeats and a swipe's updates, which
    announce no adjustment of their own. So if they applied after the release,
    their steps would be counted as part of the drag. A fresh press of the key
    after the release is an adjustment of its own, as usual.
    """

    setting = _settings()[0]
    control = ParameterSlider(setting)
    events: list[tuple[str, float | None]] = []
    control.slider.input_started.connect(lambda: events.append(("input", None)))
    control.value_changed.connect(
        lambda value, dial_input: events.append((f"applied on {dial_input.value}", value))
    )
    start = slider_position(setting.value, setting.decimals)
    control.slider.setSliderDown(True)
    control.slider.setSliderPosition(start + 5)
    control.slider.keyPressEvent(_key_event(repeat=False))
    control.slider.keyPressEvent(_key_event(repeat=True))
    control.slider.wheelEvent(_wheel_event(control.slider, Qt.ScrollPhase.ScrollBegin))
    control.slider.setSliderDown(False)
    released = slider_value(start + 5, setting.decimals)

    assert events == [("applied on a released thumb", released)]

    control.slider.keyPressEvent(_key_event(repeat=True))
    control.slider.wheelEvent(_wheel_event(control.slider, Qt.ScrollPhase.ScrollUpdate))
    control.slider.wheelEvent(_wheel_event(control.slider, Qt.ScrollPhase.ScrollMomentum))
    control.slider.wheelEvent(_wheel_event(control.slider, Qt.ScrollPhase.ScrollEnd))

    assert events == [("applied on a released thumb", released)]
    assert control.slider.sliderPosition() == start + 5

    control.slider.keyPressEvent(_key_event(repeat=False))

    assert events == [
        ("applied on a released thumb", released),
        ("input", None),
        (
            "applied on a key, the wheel or a click on the track",
            slider_value(start + 6, setting.decimals),
        ),
    ]


def test_a_second_mouse_button_while_the_thumb_is_held_does_nothing(
    application: QApplication,
) -> None:
    """A middle press during a left drag starts no input and leaves the drag as it was.

    Under Qt's Fusion style the middle button moves the handle to the pointer.
    Handled as a fresh press, it would announce an adjustment and restart the
    preview at the value in force, labeled "not applied".
    """

    setting = _settings()[0]
    control = ParameterSlider(setting)
    events: list[tuple[str, float | None]] = []
    control.slider.input_started.connect(lambda: events.append(("input", None)))
    control.preview_moved.connect(lambda value: events.append(("preview", value)))
    start = slider_position(setting.value, setting.decimals)
    control.slider.setSliderDown(True)
    control.slider.setSliderPosition(start + 5)
    held = list(events)
    centre = QPointF(control.slider.width() / 2, control.slider.height() / 2)
    both = Qt.MouseButton.LeftButton | Qt.MouseButton.MiddleButton

    control.slider.mousePressEvent(
        QMouseEvent(
            QEvent.Type.MouseButtonPress,
            centre,
            control.slider.mapToGlobal(centre),
            Qt.MouseButton.MiddleButton,
            both,
            Qt.KeyboardModifier.NoModifier,
        )
    )
    control.slider.mouseReleaseEvent(
        QMouseEvent(
            QEvent.Type.MouseButtonRelease,
            centre,
            control.slider.mapToGlobal(centre),
            Qt.MouseButton.MiddleButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
    )

    assert events == held
    assert control.slider.isSliderDown()
    assert control.slider.sliderPosition() == start + 5


def test_assistive_technology_hears_each_slider_as_its_setting_with_the_unit(
    application: QApplication,
) -> None:
    """A screen reader hears the setting and its value with the unit, never a step count.

    Before `PL-9QY5`, Qt's own accessible slider reported the position, such
    as 180 for 1.80% sevoflurane, and no name. macOS reads the value as a bare
    number, so the name carries the unit, and the numbers are in the
    setting's unit, not in steps.
    """

    for setting in _settings():
        control = ParameterSlider(setting)
        interface = QAccessible.queryAccessibleInterface(control.slider)
        values = interface.valueInterface()

        assert interface.role() is QAccessible.Role.Slider, setting.control
        assert interface.text(QAccessible.Text.Name) == f"{setting.name}, {setting.unit}"
        assert interface.text(QAccessible.Text.Value) == setting.value_text
        assert interface.text(QAccessible.Text.Value) == control.value_label.text()
        assert values is not None, setting.control
        # Qt casts the address that the interface gives for the value
        # interface, so it must be the address of an object that is one, and
        # only one. The widget interface's address there would send a
        # platform's call for the value to another method.
        assert not isinstance(values, QAccessibleWidget), setting.control
        assert len(shiboken6.getCppPointer(values)) == 1, setting.control
        assert values.currentValue() == setting.value, setting.control
        assert values.minimumValue() == setting.minimum, setting.control
        assert values.maximumValue() == setting.maximum, setting.control
        assert values.minimumStepSize() == slider_value(1, setting.decimals), setting.control

        start = control.slider.value()
        QTest.keyClick(control.slider, Qt.Key.Key_Left)
        stepped = slider_value(start - 1, setting.decimals)

        assert values.currentValue() == stepped, setting.control
        assert interface.text(QAccessible.Text.Value) == setting_value_text(
            setting.control, stepped
        )
        assert str(start - 1) not in interface.text(QAccessible.Text.Value), setting.control


def test_a_value_set_by_assistive_technology_applies_once_in_the_setting_s_unit(
    application: QApplication,
) -> None:
    """A screen reader's own command to set a value is one input, like a key press (`PL-9QY5`).

    It arrives in the setting's unit, is announced as one adjustment before
    it applies, and is ignored while a pointer holds the handle (`PL-M3H5`).
    A value beyond the range applies as the nearest end. One that is not a
    finite number is ignored, so no adjustment starts that no value ends.
    """

    setting = _settings()[1]
    control = ParameterSlider(setting)
    events: list[tuple[str, float | None]] = []
    control.adjustment_started.connect(lambda: events.append(("started", None)))
    control.value_changed.connect(lambda value, _input: events.append(("applied", value)))
    values = QAccessible.queryAccessibleInterface(control.slider).valueInterface()
    asked = slider_value(slider_position(setting.value, setting.decimals) + 7, setting.decimals)

    values.setCurrentValue(asked)

    assert events == [("started", None), ("applied", asked)]
    assert control.value() == asked

    events.clear()
    values.setCurrentValue(math.nan)
    values.setCurrentValue(math.inf)

    assert events == []
    assert control.value() == asked

    values.setCurrentValue(setting.maximum * 1e300)

    assert events == [("started", None), ("applied", setting.maximum)]
    assert control.value() == setting.maximum

    events.clear()
    control.slider.setSliderDown(True)
    values.setCurrentValue(setting.minimum)

    assert events == []
    assert control.value() == setting.maximum


def test_a_frame_written_during_a_drag_leaves_the_thumb_under_the_pointer(
    application: QApplication,
) -> None:
    """The run keeps its setting during a drag, so writing it must not pull the thumb back."""

    setting = _settings()[0]
    control = ParameterSlider(setting)
    start = slider_position(setting.value, setting.decimals)
    control.slider.setSliderDown(True)
    control.slider.setSliderPosition(start + 10)

    control.set_setting(setting)

    assert control.slider.sliderPosition() == start + 10
    assert control.value_label.text() == setting.value_text


def test_the_delivered_dial_shows_its_mac_line_and_the_flow_controls_do_not(
    application: QApplication,
) -> None:
    for setting in _settings():
        control = ParameterSlider(setting)
        control.show()
        application.processEvents()

        if setting.control is ControlInput.DELIVERED:
            assert setting.secondary
            assert not control.secondary_label.isHidden()
            assert control.secondary_label.text() == setting.secondary
        else:
            assert setting.secondary == ""
            assert control.secondary_label.isHidden()

        assert control.qualifier_label.text() == setting.qualifier
        assert control.qualifier_label.isHidden() == (setting.qualifier == "")
        assert control.qualifier_label.font().italic()
        assert control.name_label.font().bold()


def test_the_slider_active_track_is_the_accent(application: QApplication) -> None:
    """The filled track is drawn in `ACCENT`, the color `PL-W8DQ` measures for it."""

    control = ParameterSlider(_settings()[0])
    control.resize(400, 120)
    control.show()
    application.processEvents()
    image = control.slider.grab().toImage()
    accent_columns = {
        x
        for x in range(image.width())
        for y in range(image.height())
        if image.pixelColor(x, y).name().upper() == ACCENT
    }

    assert accent_columns
    assert min(accent_columns) < image.width() // 4
    assert max(accent_columns) < image.width()


# ------------------------------------------------------ the transport buttons


def _under_a_dark_host(button: QPushButton) -> QPushButton:
    """Give one button the palette that a dark host appearance supplies.

    The palette is set on the widget rather than on the application, so that
    it cannot leak into the other tests that share the module-scoped
    `QApplication`. The values stand in for what macOS supplies in Dark
    appearance, where `PL-DHBX` was reported: a near-white `ButtonText` over
    a dark `Button`.
    """

    palette = QPalette(button.palette())
    palette.setColor(QPalette.ColorRole.ButtonText, QColor("#FFFFFF"))
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, QColor("#FFFFFF"))
    palette.setColor(QPalette.ColorRole.Button, QColor("#323232"))
    button.setPalette(palette)

    return button


def _channel_distance(one: str, other: str) -> int:
    """Return the largest per-channel difference between two colors, from 0 to 255."""

    first, second = QColor(one), QColor(other)

    return max(
        abs(first.red() - second.red()),
        abs(first.green() - second.green()),
        abs(first.blue() - second.blue()),
    )


def _transport_button(enabled: bool) -> QPushButton:
    """Return one transport button in the state under test."""

    button = QPushButton("Pause")
    button.setEnabled(enabled)

    return button


def _drawn(button: QPushButton, application: QApplication) -> list[str]:
    """Return every pixel of a rendered button as an upper-case hex color name."""

    button.resize(90, 30)
    button.show()
    application.processEvents()
    image = button.grab().toImage()

    return [
        image.pixelColor(x, y).name().upper()
        for y in range(image.height())
        for x in range(image.width())
    ]


@pytest.mark.parametrize(
    ("enabled", "expected"), [(True, INK), (False, MUTED)], ids=["usable", "unavailable"]
)
def test_a_transport_button_draws_the_theme_rather_than_the_host_palette(
    application: QApplication, enabled: bool, expected: str
) -> None:
    """Start, Pause and Reset keep their own colors under a dark host appearance.

    This is the regression test for `PL-DHBX`, in both states, because the
    defect arrived twice. The buttons set no foreground at all, so they took
    Qt's palette `ButtonText`. That is the host appearance's value, not this
    interface's. So the buttons became illegible under macOS Dark, while every
    surface around them stayed in this light theme. The first fix declared
    `:enabled` only. The project owner's screenshots then showed that the
    *unavailable* button was still missing: Start while running, and Pause
    while paused. So this test pins both states.

    The bare button is rendered beside each one, so that the test cannot pass
    vacuously. If the platform plugin ignored the palette, both renderings
    would agree, and the second assertion would fail.
    """

    bare = _drawn(_under_a_dark_host(_transport_button(enabled)), application)
    declared = _transport_button(enabled)
    declared.setStyleSheet(transport_button_stylesheet())
    drawn = _drawn(_under_a_dark_host(declared), application)

    assert max(set(drawn), key=drawn.count) == PANEL.upper()
    assert max(set(bare), key=bare.count) != PANEL.upper()

    # The glyphs are antialiased, so no pixel need match the declared color
    # exactly. The test therefore finds the declared color nearest to the
    # label's darkest pixel. It must be the theme's, never the palette's white.
    darkest = min(drawn, key=lambda name: QColor(name).lightness())
    other = MUTED if expected == INK else INK

    assert _channel_distance(darkest, expected) < _channel_distance(darkest, "#FFFFFF")
    assert _channel_distance(darkest, expected) < _channel_distance(darkest, other)


# ------------------------------------------------------------ the selectors


def _arrow_space_colours(selector: SelectorComboBox, application: QApplication) -> list[str]:
    """Return the color of each pixel in the space a selector's style sheet leaves for its arrow.

    The rows within `PANEL_RADIUS` of the top and bottom edges are left out,
    because the frame's rounded corners reach into the space there.
    """

    selector.addItem("0s")
    selector.setFixedWidth(160)
    selector.show()
    application.processEvents()
    option = QStyleOptionComboBox()
    selector.initStyleOption(option)
    space = selector.style().subControlRect(
        QStyle.ComplexControl.CC_ComboBox, option, QStyle.SubControl.SC_ComboBoxArrow, selector
    )
    image = selector.grab().toImage()

    assert space.width() >= MENU_ARROW_SIZE, space

    return [
        image.pixelColor(x, y).name().upper()
        for x in range(space.left(), space.right() + 1)
        for y in range(PANEL_RADIUS, selector.height() - PANEL_RADIUS)
    ]


@pytest.mark.parametrize("agent_id", [None, *AGENT_COLOR_SCHEMES])
def test_a_selector_draws_its_own_arrow_and_none_of_the_platform_s_button(
    application: QApplication, agent_id: str | None
) -> None:
    """The arrow space holds the selector's fill and its text color, and nothing else (`PL-9389`).

    Before the fix, the platform style drew its drop-down button there, inside
    the style sheet's rounded frame. Its edge and shadow showed as a bracket,
    in grays that are neither the fill nor the text color. The selector for a
    reading uses the interface's pair, and the agent selector uses each
    agent's ISO 5360 pair. The fill and text colors are taken from
    `app/theme.py`, not read back from the widget.
    """

    selector = SelectorComboBox()

    if agent_id is None:
        selector.setStyleSheet(selector_stylesheet())
        fill, text = PANEL, INK
    else:
        scheme = AGENT_COLOR_SCHEMES[agent_id]
        selector.setStyleSheet(agent_selector_stylesheet(scheme))
        fill, text = scheme.fill, scheme.foreground

    colours = _arrow_space_colours(selector, application)

    assert set(colours) == {fill.upper(), text.upper()}, sorted(set(colours))


# ------------------------------------------------------------ the notice


def test_the_notice_hides_when_there_is_nothing_to_say(application: QApplication) -> None:
    notice = NoticeLabel()

    assert notice.isHidden()
    assert notice.notice() is None
    assert notice.wordWrap()
    assert notice.font().bold()
    assert WARNING in notice.styleSheet()

    notice.set_notice("Setting refused")

    assert not notice.isHidden()
    assert notice.text() == notice.notice() == "Setting refused"

    notice.set_notice(None)

    assert notice.isHidden()
    assert notice.text() == ""
    assert notice.notice() is None


def test_each_new_banner_is_read_out_once_and_a_warning_interrupts(
    application: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A screen reader says nothing when a label's text changes, so each new banner is announced.

    WCAG 2.2 SC 4.1.3 (Status Messages) asks that a status message reach a
    screen reader without taking the focus (`PL-J7Z5`). A warning, such as a
    refused setting, interrupts what is being read. A muted banner, such as the
    stop at the supported run length, waits until speech pauses. A banner that
    is drawn again unchanged on the next frame is not read again. A countdown
    whose time left changes every second keeps one topic, so it is read once.
    A banner that goes away and comes back is new again. Each frame here is
    one write followed by a return to the event loop, as each tick of the
    dashboard is.
    """

    notice = NoticeLabel()
    recorded = record_announcements(monkeypatch)
    countdown = "This run stops in {remaining} of simulated time."
    frames: list[tuple[str | None, str, str | None]] = [
        ("Setting refused — too high.", WARNING, None),
        ("Setting refused — too high.", WARNING, None),
        ("Simulation stopped — supported run length reached.", MUTED, None),
        ("This run stops in 5s of simulated time.", MUTED, countdown),
        ("This run stops in 4s of simulated time.", MUTED, countdown),
        (None, WARNING, None),
        ("Setting refused — too high.", WARNING, None),
    ]

    for text, color, topic in frames:
        notice.set_notice(text, color, topic=topic)
        application.processEvents()

    assert recorded == [
        Announcement("Setting refused — too high.", ASSERTIVE),
        Announcement("Simulation stopped — supported run length reached.", POLITE),
        Announcement("This run stops in 5s of simulated time.", POLITE),
        Announcement("Setting refused — too high.", ASSERTIVE),
    ]


def test_a_banner_written_twice_in_one_action_is_read_once_as_it_ends(
    application: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A banner written twice in one action is read once, as the action leaves it.

    A halt writes its banner before its frame and again from the frame. Two
    announcements in a row would have the second interrupt the first, so the
    user would hear the start of a banner that no longer stands. A banner
    shown and hidden again within one action is not read at all.
    """

    notice = NoticeLabel()
    recorded = record_announcements(monkeypatch)

    notice.set_notice("Simulation stopped — no frame could be drawn.")
    notice.set_notice("Simulation stopped — the values shown are the last completed step.")
    application.processEvents()
    notice.set_notice("Setting refused — too high.")
    notice.set_notice(None)
    application.processEvents()

    assert recorded == [
        Announcement(
            "Simulation stopped — the values shown are the last completed step.", ASSERTIVE
        )
    ]


def test_banners_that_change_in_one_action_in_one_window_are_read_as_one_announcement(
    application: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every banner that one window changes in one action is read, in one announcement.

    WAI-ARIA 1.2's definition of `aria-live` says that a screen reader "MAY choose to clear
    queued changes when an assertive change occurs". So one announcement per
    banner could leave a screen-reader user hearing only the last banner, as
    happened with each compared run's halt but the last (`PL-MP92`). The
    announcement interrupts when any banner in it does, and waits until speech
    pauses when none does. The banners that interrupt are read first, so the
    one that asks the user to act is heard even if a later announcement cuts
    this one short, and the others follow in the order they changed. A banner
    that is hidden or unchanged adds nothing.
    """

    window = QWidget()
    first, second, third = (NoticeLabel(window) for _ in range(3))
    recorded = record_announcements(monkeypatch)

    second.set_notice("Simulation stopped — supported run length reached.", MUTED)
    first.set_notice("Setting refused — too high.")
    third.set_notice("This run stops in 5s of simulated time.", MUTED)
    application.processEvents()

    assert recorded == [
        Announcement(
            "Setting refused — too high. Simulation stopped — supported run length reached. "
            "This run stops in 5s of simulated time.",
            ASSERTIVE,
        )
    ]

    recorded.clear()
    first.set_notice("This run stops in 4s of simulated time.", MUTED)
    second.set_notice("Simulation stopped — supported run length reached.", MUTED)
    third.set_notice(None)
    application.processEvents()

    assert recorded == [Announcement("This run stops in 4s of simulated time.", POLITE)]


def test_a_message_asked_for_twice_in_one_action_is_read_once(
    application: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A message that two widgets of one window ask for in one action is read once.

    A message asked for directly, as the dashboard asks for a refused branch,
    is read with the window's banners, in the order each was asked for.
    """

    window = QWidget()
    labels = [NoticeLabel(window) for _ in range(3)]
    recorded = record_announcements(monkeypatch)

    labels[0].set_notice("Setting refused — too high.")
    announce(window, "A branch cannot be taken here.", interrupt=False)
    labels[1].set_notice("Setting refused — too high.")
    labels[2].set_notice("Setting refused — too high.")
    application.processEvents()

    assert recorded == [
        Announcement("Setting refused — too high. A branch cannot be taken here.", ASSERTIVE)
    ]


def test_each_message_read_before_another_in_one_announcement_ends_a_sentence(
    application: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A message shown with no full stop is given one where another message follows it.

    A screen reader pauses at the end of a sentence. "Select an instant to
    branch at" is shown with no full stop, so read before a halt in one
    announcement it would run into the halt with no pause. A message read
    alone is read as it is shown. A message asked for first without
    interrupting and again with it is read once, among the messages that
    interrupt.
    """

    window = QWidget()
    recorded = record_announcements(monkeypatch)

    announce(window, "Select an instant to branch at", interrupt=False)
    announce(window, "Run 1: Simulation stopped — no frame could be drawn", interrupt=True)
    announce(window, "Select an instant to branch at", interrupt=True)
    announce(window, "Run 2: Simulation stopped — no frame could be drawn", interrupt=True)
    application.processEvents()
    announce(window, "Select an instant to branch at", interrupt=False)
    application.processEvents()

    assert recorded == [
        Announcement(
            "Select an instant to branch at. "
            "Run 1: Simulation stopped — no frame could be drawn. "
            "Run 2: Simulation stopped — no frame could be drawn",
            ASSERTIVE,
        ),
        Announcement("Select an instant to branch at", POLITE),
    ]


def test_a_banner_whose_label_is_deleted_before_the_action_ends_is_not_read(
    application: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A label deleted before control returns to the event loop adds nothing to the announcement.

    The banners of the labels that are still shown are read as usual.
    """

    window = QWidget()
    kept, deleted, also_kept = (NoticeLabel(window) for _ in range(3))
    recorded = record_announcements(monkeypatch)

    kept.set_notice("Setting refused — too high.")
    deleted.set_notice("Simulation stopped — supported run length reached.", MUTED)
    also_kept.set_notice("This run stops in 5s of simulated time.", MUTED)
    shiboken6.delete(deleted)
    application.processEvents()

    assert recorded == [
        Announcement(
            "Setting refused — too high. This run stops in 5s of simulated time.", ASSERTIVE
        )
    ]


def test_each_window_reads_its_own_announcements(
    application: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two windows that each change a banner in one action make two announcements.

    Each keeps its own politeness, so a muted banner in one window is not
    made to interrupt by a warning in the other.
    """

    windows = [QWidget() for _ in range(3)]
    labels = [NoticeLabel(window) for window in windows]
    recorded = record_announcements(monkeypatch)

    labels[0].set_notice("Setting refused — too high.")
    labels[1].set_notice("Simulation stopped — supported run length reached.", MUTED)
    labels[2].set_notice("This run stops in 5s of simulated time.", MUTED)
    application.processEvents()

    assert sorted(recorded, key=lambda announcement: announcement.message) == [
        Announcement("Setting refused — too high.", ASSERTIVE),
        Announcement("Simulation stopped — supported run length reached.", POLITE),
        Announcement("This run stops in 5s of simulated time.", POLITE),
    ]


# ------------------------------------------------------------- the dialog


def _dialog() -> NewCaseDialog:
    snapshot = SimulationController().snapshot()

    return NewCaseDialog(new_case_question(snapshot, "Isoflurane", 0))


def test_the_new_case_dialogs_default_button_is_the_one_that_keeps_the_case(
    application: QApplication,
) -> None:
    """The safe button is the default, and Escape keeps the case.

    The destructive button comes first and is outlined. The safe button comes
    last and is filled.
    """

    dialog = _dialog()
    question = new_case_question(SimulationController().snapshot(), "Isoflurane", 0)
    finished: list[int] = []
    dialog.finished.connect(finished.append)

    assert dialog.isModal()
    assert dialog.discard_button.text() == question.discard_label
    assert dialog.keep_button.text() == question.keep_label
    assert dialog.title_label.text() == question.title
    # Each line keeps its numbers on the line of the word after them with a
    # no-break space (`NumberKeptWithUnitLabel`), which this test does not check.
    assert (
        tuple(label.text().replace("\N{NO-BREAK SPACE}", " ") for label in dialog.body_labels)
        == question.body
    )
    assert INK in dialog.title_label.styleSheet() and dialog.title_label.font().bold()
    assert INK in dialog.body_labels[0].styleSheet()
    assert WARNING in dialog.body_labels[1].styleSheet() and dialog.body_labels[1].font().bold()
    assert MUTED in dialog.body_labels[2].styleSheet()
    assert dialog.keep_button.isDefault()
    assert not dialog.discard_button.isDefault()
    assert not dialog.discard_button.autoDefault()

    dialog.open()
    application.processEvents()
    QTest.keyClick(dialog, Qt.Key.Key_Escape)
    application.processEvents()

    assert finished == [int(QDialog.DialogCode.Rejected)]

    by_return = _dialog()
    by_return.open()
    application.processEvents()
    QTest.keyClick(by_return, Qt.Key.Key_Return)
    application.processEvents()

    assert by_return.result() == int(QDialog.DialogCode.Rejected)

    by_discard = _dialog()
    by_discard.open()
    application.processEvents()
    by_discard.discard_button.click()
    application.processEvents()

    assert by_discard.result() == int(QDialog.DialogCode.Accepted)


def test_the_discard_button_is_drawn_before_the_keep_button(application: QApplication) -> None:
    dialog = _dialog()
    dialog.show()
    application.processEvents()

    assert dialog.discard_button.geometry().right() < dialog.keep_button.geometry().left()
    assert dialog.discard_button.geometry().top() == dialog.keep_button.geometry().top()


# ----------------------------------------------------- the marks editor


def _form(editor: MarkEditor, index: int) -> QGridLayout:
    """Return the editor's form at this index in its column: 0 for times, 1 for targets."""

    column = editor.layout()
    item = None if column is None else column.itemAt(index)
    form = None if item is None else item.layout()
    assert isinstance(form, QGridLayout)

    return form


def _form_cells(editor: MarkEditor, form: QGridLayout) -> dict[str, tuple[int, ...]]:
    """Return the cell that each widget of one form spans, keyed by the widget's name.

    A cell is the widget's row and column and the number of rows and columns it
    spans. A widget is named by the editor attribute that holds it. No attribute
    holds a heading or the label that shows a field's name, so each of those is
    named by its text. A widget placed in the grid twice fails the test.
    """

    attributes = {id(value): name for name, value in vars(editor).items()}
    cells: dict[str, tuple[int, ...]] = {}

    for index in range(form.count()):
        item = form.itemAt(index)
        widget = None if item is None else item.widget()
        name = attributes.get(id(widget))

        if name is None:
            assert isinstance(widget, QLabel)
            name = widget.text()

        assert name not in cells, f"{name} is placed in the form twice"
        position = form.getItemPosition(index)
        assert isinstance(position, tuple)
        cells[name] = position

    return cells


def test_the_marks_editor_seats_each_field_in_its_cell(application: QApplication) -> None:
    """Each widget of both forms sits in the cell written here.

    Before `PL-4X5B`, the editor's code set each widget's row and column by
    number. The fields keep the cells transcribed from those numbers, so the
    test does not read them from the grid code that it checks. That code places
    a widget by where it is written in its form, and a widget written in two or
    three neighboring columns spans them.

    `PL-G1JM` took the lists and their Remove buttons out of the forms, so
    the marks are listed once, above the forms, each with its own Remove
    button. Each Add button sits beside the name field, the last field of its
    form, which saves a row in a short Area. Each Add button's refusal is the
    row directly under it, so that it is on screen next to the button that
    was pressed.
    """

    editor = MarkEditor()

    assert _form_cells(editor, _form(editor, 0)) == {
        TIME_FORM_HEADING: (0, 0, 1, 3),
        INSTANT_FIELD_LABEL: (1, 0, 1, 1),
        "instant_spin": (1, 1, 1, 1),
        "instant_preview": (1, 2, 1, 1),
        MARK_NAME_FIELD_LABEL: (2, 0, 1, 1),
        "time_label_edit": (2, 1, 1, 1),
        "add_time_button": (2, 2, 1, 1),
        "add_time_notice": (3, 0, 1, 3),
    }
    assert _form_cells(editor, _form(editor, 1)) == {
        TARGET_FORM_HEADING: (0, 0, 1, 3),
        COMPARTMENT_FIELD_LABEL: (1, 0, 1, 1),
        "compartment_combo": (1, 1, 1, 2),
        HEIGHT_FIELD_LABEL: (2, 0, 1, 1),
        "height_spin": (2, 1, 1, 1),
        MARK_NAME_FIELD_LABEL: (3, 0, 1, 1),
        "target_label_edit": (3, 1, 1, 1),
        "add_target_button": (3, 2, 1, 1),
        "add_target_notice": (4, 0, 1, 3),
    }


def test_the_marks_editor_tabs_through_its_controls_from_top_to_bottom(
    application: QApplication,
) -> None:
    """The Tab key visits the editor's controls in the order a user reads them.

    A keyboard user fills in the editor with Tab alone. WCAG 2.2 SC 2.4.3, Focus
    Order, asks for a focus order that "preserves meaning and operability". For the
    editor's two forms, that is the order in which they are read, from top to bottom.
    Qt's default Tab order is the order in which widgets were added to the editor.
    In this editor, the grid code adds them. So a grid that added its rows in any
    other order would fail here, even if every cell were correct.
    """

    editor = MarkEditor()
    attributes = {id(value): name for name, value in vars(editor).items()}
    visited: list[str] = []
    widget = editor.nextInFocusChain()

    # Qt's focus chain is a ring, so the walk ends back at the editor itself. The limit
    # on the loop makes a chain that never closes fail the test instead of hanging it.
    for _ in range(len(editor.findChildren(QWidget)) + 1):
        if widget is editor:
            break

        name = attributes.get(id(widget))

        if name is not None and widget.focusPolicy() & Qt.FocusPolicy.TabFocus:
            visited.append(name)

        widget = widget.nextInFocusChain()
    else:
        pytest.fail("the editor's focus chain never came back to the editor")

    assert visited == [
        "instant_spin",
        "time_label_edit",
        "add_time_button",
        "compartment_combo",
        "height_spin",
        "target_label_edit",
        "add_target_button",
    ]


def test_an_entry_written_into_the_editor_is_the_entry_it_returns_and_is_not_reported(
    application: QApplication,
) -> None:
    """`set_entry` fills every field, and does not report the write as an edit.

    The dashboard copies what a user entered in one copy of the editor into
    the others with `set_entry` (`PL-CHX0`). If that write emitted
    `entry_edited`, each copy would answer it by writing every other copy in
    turn. The entry is built here, not read from an editor, so the test does
    not check `entry` against itself.
    """

    editor = MarkEditor()
    edited: list[bool] = []
    editor.entry_edited.connect(lambda: edited.append(True))
    entry = MarkEntry(
        instant_s=1800, time_name="incision", compartment_row=3, height_mac=1.25, target_name="deep"
    )

    editor.set_entry(entry)

    assert editor.entry() == entry
    assert editor.instant_preview.text() == "30m"
    assert edited == []

    editor.time_label_edit.setText("closure")

    assert edited == [True]


def test_a_refusal_shows_under_the_button_that_was_pressed_and_clears_the_others(
    application: QApplication,
) -> None:
    """Each refusal shows in one place, and the next one replaces it.

    The four kinds of button share one refusal at a time, as the editor's
    single notice did before `PL-CHX0`. An Add button's refusal is shown under
    it, and a Remove button's under the list that holds its row, so that each
    is in view of the button that was pressed (`PL-G1JM`).
    """

    panel = BookmarksPanel()
    notices = {
        MarkButton.ADD_TIME: panel.editor.add_time_notice,
        MarkButton.REMOVE_TIME: panel.times.remove_notice,
        MarkButton.ADD_TARGET: panel.editor.add_target_notice,
        MarkButton.REMOVE_TARGET: panel.targets.remove_notice,
    }

    for pressed in MarkButton:
        panel.show_refusal(MarkRefusal(pressed, f"refused by {pressed.value}"))

        assert {button: notice.notice() for button, notice in notices.items()} == {
            button: f"refused by {pressed.value}" if button is pressed else None
            for button in MarkButton
        }

    panel.show_refusal(None)

    assert [notice.isHidden() for notice in notices.values()] == [True] * 4


def test_each_add_button_is_drawn_beside_its_name_field_and_above_its_refusal(
    application: QApplication,
) -> None:
    """On screen, each Add button is on its name field's row, and its refusal is below both.

    The cells above say where the grid places each widget. This test checks the
    drawn geometry, so a field drawn over its button also fails (`PL-CHX0`).
    """

    editor = MarkEditor()
    editor.resize(400, 900)
    editor.show()
    application.processEvents()

    try:
        for name, add, notice in (
            (editor.time_label_edit, editor.add_time_button, editor.add_time_notice),
            (editor.target_label_edit, editor.add_target_button, editor.add_target_notice),
        ):
            notice.set_notice("refused")
            application.processEvents()

            assert name.geometry().right() < add.geometry().left()
            assert add.geometry().top() <= name.geometry().center().y() <= add.geometry().bottom()
            assert max(name.geometry().bottom(), add.geometry().bottom()) < notice.geometry().top()
    finally:
        editor.close()


def _wheel_down(widget: QWidget) -> None:
    """Turn the mouse wheel one notch towards the user over `widget`'s center.

    The event enters through the window, as a real wheel's does. Qt offers an
    ignored wheel event to the widget's parents only when it came from the
    window system, so an event sent straight to the widget could not show
    whether the page scrolls.
    """

    window = widget.window().windowHandle()
    assert window is not None
    centre = widget.mapTo(widget.window(), widget.rect().center())
    QTest.wheelEvent(window, QPointF(centre), QPoint(0, -120))


def test_a_mouse_wheel_over_an_unfocused_field_scrolls_the_area_and_changes_no_mark(
    application: QApplication,
) -> None:
    """A wheel notch over the instant, the compartment or the height scrolls past it.

    The editor sits in an Area that scrolls. Qt's combo box and spin boxes
    change their value on a wheel event even without focus. A user scrolling
    past them would then change the instant, the compartment or the height
    without seeing it, in every copy of the editor, and the next Add would mark
    a value the user did not choose. So each of the three takes the wheel only
    once a click or the keyboard has given it focus, as the agent cost View's
    selectors do (`PL-B396`, `PL-8FSN`). The expected values are the ones
    written into the editor here, not read back from it.
    """

    editor = MarkEditor()
    editor.set_entry(
        MarkEntry(instant_s=600, time_name="", compartment_row=2, height_mac=1.0, target_name="")
    )
    scroll = QScrollArea()
    scroll.setWidget(editor)
    scroll.setWidgetResizable(True)
    scroll.resize(400, 120)
    scroll.show()
    application.processEvents()
    bar = scroll.verticalScrollBar()
    entered = editor.entry()
    # Showing the window gives its first control focus. The name field takes
    # it here, so that none of the three fields under test has it.
    editor.time_label_edit.setFocus()
    application.processEvents()

    try:
        for field in (editor.instant_spin, editor.compartment_combo, editor.height_spin):
            # The box starts from the top for each field, with no margin
            # round it. Otherwise the scroll left by the field before can put
            # the box at its end, and the forms are short since `PL-G1JM`.
            bar.setValue(0)
            scroll.ensureWidgetVisible(field, 0, 0)
            application.processEvents()
            before = bar.value()

            assert field.hasFocus() is False

            _wheel_down(field)
            application.processEvents()

            assert (
                editor.instant_spin.value(),
                editor.compartment_combo.currentIndex(),
                editor.height_spin.value(),
            ) == (600, 2, 1.0)
            assert bar.value() > before
            assert field.focusPolicy() == Qt.FocusPolicy.StrongFocus
    finally:
        scroll.close()

    assert editor.entry() == entered


# ------------------------------------------------------------- the window


def test_the_startup_window_is_sized_from_the_screen_and_centred() -> None:
    """The normal geometry: a fraction of the screen, centered, never below the minimum (`PL-005`).

    The window opens maximized over this geometry (`PL-Z4K6`). So these cases
    check what a user gets back on un-maximizing the window. The launcher
    test in `tests/unit/test_bootstrap.py` checks the state the window opens in.
    """

    assert 0.0 < WINDOW_SCREEN_FRACTION <= 1.0

    assert initial_window_geometry(QRect(0, 0, 2000, 1000), QSize(100, 100), 0.8) == QRect(
        200, 100, 1600, 800
    )
    assert initial_window_geometry(QRect(50, 30, 1000, 600), QSize(100, 100), 0.5) == QRect(
        300, 180, 500, 300
    )
    assert initial_window_geometry(QRect(0, 0, 1000, 600), QSize(100, 100), 1.0) == QRect(
        0, 0, 1000, 600
    )
    # A minimum wider than the fraction wins, on that axis only. The window
    # stays centered on the available area even where it overhangs that area.
    assert initial_window_geometry(QRect(0, 0, 1000, 600), QSize(900, 100), 0.5) == QRect(
        50, 150, 900, 300
    )
    assert initial_window_geometry(QRect(0, 0, 1000, 600), QSize(900, 700), 0.5) == QRect(
        50, -50, 900, 700
    )

    for fraction in (0.0, -0.1, 1.5):
        with pytest.raises(ValueError, match="fraction of the screen"):
            initial_window_geometry(QRect(0, 0, 1000, 600), QSize(100, 100), fraction)


# ------------------------------------------------------------- the label


def test_a_styled_label_carries_its_colour_size_and_wrap(application: QApplication) -> None:
    label = styled_label("Fat", color=MUTED, size_px=14, bold=True, italic=True, wrap=True)

    assert label.text() == "Fat"
    assert label.styleSheet() == f"color: {MUTED};"
    assert label.font().pixelSize() == 14
    assert label.font().bold() and label.font().italic()
    assert label.wordWrap()
    assert not styled_label("Fat", color=INK).wordWrap()


# ---------------------------------------------------------- the note button

_NOTE = (
    "Yellow is the color that ISO 5360:2016 assigns to sevoflurane, "
    "as on its vaporizers and bottles."
)


class _NoteWindow:
    """A note button in a window, laid out as on the transport row, with a value under its line."""

    def __init__(self) -> None:
        self.window = QWidget()
        column = QVBoxLayout(self.window)
        row = QHBoxLayout()
        self.button = NoteButton(self.window)
        self.button.set_note(_NOTE)
        self.value = QLabel("1.80%")
        row.addWidget(self.button)
        row.addStretch(1)
        column.addLayout(row)
        column.addWidget(self.button.note)
        column.addWidget(self.value)
        self.window.show()
        self.window.activateWindow()
        QTest.qWaitForWindowActive(self.window)

    def click(self) -> None:
        """Click the middle of the button, through the window as the window system does."""

        centre = self.button.mapTo(self.window, self.button.rect().center())
        QTest.mouseClick(
            self.window.windowHandle(),
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
            centre,
        )
        QApplication.processEvents()

    def note_text(self) -> str:
        """The line's text with plain spaces, as a user reads it."""

        return self.button.note.text().replace("\N{NO-BREAK SPACE}", " ")


def _box(widget: QWidget, window: QWidget) -> QRect:
    """Return `widget`'s rectangle in `window`'s coordinates."""

    return QRect(widget.mapTo(window, QPoint(0, 0)), widget.size())


def test_a_click_on_the_note_button_shows_its_line_under_the_row_and_a_second_click_hides_it(
    application: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`PL-029`: the line opens on a click or a tap, in the layout, and the same press hides it.

    The line moves the value under it down rather than covering it,
    because a run's values lie under its transport row. The button is
    checked while the line shows, so a screen reader is told that it is,
    and the line is read when it opens, without moving the focus.
    """

    shown = _NoteWindow()
    announcements = record_announcements(monkeypatch)
    note = shown.button.note
    value_top = shown.value.y()

    assert note.isHidden()

    shown.click()

    state = QAccessible.queryAccessibleInterface(shown.button).state()
    assert note.isVisible()
    assert shown.note_text() == _NOTE
    assert note.y() >= _box(shown.button, shown.window).bottom()
    assert not _box(note, shown.window).intersects(_box(shown.value, shown.window))
    assert shown.value.y() > value_top
    assert state.checkable and state.checked
    assert announcements == [Announcement(note.text(), POLITE)]

    shown.click()

    assert note.isHidden()
    assert not QAccessible.queryAccessibleInterface(shown.button).state().checked
    assert len(announcements) == 1, "hiding the line announces nothing"


def test_space_and_enter_toggle_the_line_and_a_held_enter_toggles_it_once(
    application: QApplication,
) -> None:
    """`PL-029`: the W3C ARIA Authoring Practices Guide's disclosure keys show and hide the line.

    Qt's push button answers Enter only in a dialog, so the button answers it
    itself. A held key sends repeats, and the button ignores them, as Qt
    ignores them for Space.
    """

    shown = _NoteWindow()
    shown.button.setFocus(Qt.FocusReason.TabFocusReason)
    note = shown.button.note

    QTest.keyClick(shown.button, Qt.Key.Key_Space)

    assert note.isVisible()

    QTest.keyClick(shown.button, Qt.Key.Key_Space)

    assert note.isHidden()

    QTest.keyClick(shown.button, Qt.Key.Key_Return)

    assert note.isVisible()

    QTest.keyClick(shown.button, Qt.Key.Key_Enter)

    assert note.isHidden()

    QTest.keyPress(shown.button, Qt.Key.Key_Return)
    for _ in range(3):
        repeat = QKeyEvent(
            QEvent.Type.KeyPress, Qt.Key.Key_Return, Qt.KeyboardModifier.NoModifier, "\r", True
        )
        QApplication.sendEvent(shown.button, repeat)
    QTest.keyRelease(shown.button, Qt.Key.Key_Return)

    assert note.isVisible(), "a held Enter opens the line once"
    assert shown.button.hasFocus()


def test_a_new_note_replaces_the_text_of_a_line_already_shown(application: QApplication) -> None:
    """`PL-029`: a line written while it shows is shown at once, and writing one opens nothing."""

    shown = _NoteWindow()
    shown.click()
    purple = _NOTE.replace("Yellow", "Purple").replace("sevoflurane", "isoflurane")
    shown.button.set_note(purple)

    assert shown.button.note.isVisible()
    assert shown.note_text() == purple

    shown.click()
    shown.button.set_note(_NOTE)

    assert shown.button.note.isHidden(), "a new line does not open a closed one"
    assert shown.note_text() == _NOTE


def test_the_note_button_is_the_24_px_target_wcag_asks_for(application: QApplication) -> None:
    """`PL-029`: WCAG 2.2 SC 2.5.8 asks for a pointer target of at least 24 by 24 CSS px.

    The button meets it on its own size, so no spacing around it is needed.
    """

    shown = _NoteWindow()
    button = shown.button

    assert NOTE_BUTTON_SIDE >= 24
    assert button.size() == QSize(NOTE_BUTTON_SIDE, NOTE_BUTTON_SIDE)
    assert button.text() == "i"
    assert button.isCheckable()
    assert button.focusPolicy() & Qt.FocusPolicy.TabFocus


# ----------------------------------------------- the branch points, with their list open


def _branch_offer(*instants_s: int) -> ForkOffer:
    """The offer of a running trunk whose keyframes stand at `instants_s`."""

    return fork_offer(
        tuple(CaseInstant(instant) for instant in instants_s), marks=(), comparing=None, here=None
    )


class _BranchChoice:
    """A branch panel in a window, offering 0 s, 1 min and 2 min, with 0 s selected.

    `choose` stands for the dashboard, which keeps the selected point and
    hands it back with its next offer.
    """

    def __init__(self) -> None:
        self.panel = ForkPanel()
        self.offer = _branch_offer(0, 60, 120)
        self.selected: ForkPoint | None = self.offer.points[0]
        self.panel.set_offer(self.offer, self.selected)
        self.panel.point_selector.currentIndexChanged.connect(self.choose)
        self.panel.show()
        QTest.qWaitForWindowExposed(self.panel)

    def choose(self) -> None:
        self.selected = self.panel.selected_point()
        self.tick()

    def tick(self) -> None:
        """Hand the panel the current offer, as each of the dashboard's ticks does."""

        self.panel.set_offer(self.offer, self.selected)

    def open_list_at(self, row: int) -> QAbstractItemView:
        """Open the selector's list and move its highlight to `row` with the Down Arrow."""

        self.panel.point_selector.showPopup()
        view = self.panel.point_selector.view()

        for _ in range(row):
            QTest.keyClick(view, Qt.Key.Key_Down)

        return view

    def entries(self) -> list[str]:
        selector = self.panel.point_selector

        return [selector.itemText(index) for index in range(selector.count())]


def test_a_mouse_wheel_over_the_branch_point_selector_keeps_the_point_until_it_has_the_focus(
    application: QApplication,
) -> None:
    """`PL-Q6XK`: a user who scrolls past the selector does not change where a branch opens."""

    choice = _BranchChoice()
    choice.panel.take_button.setFocus()
    application.processEvents()
    assert choice.panel.point_selector.hasFocus() is False

    _wheel_down(choice.panel.point_selector)
    application.processEvents()

    assert choice.selected == choice.offer.points[0]
    assert choice.panel.selected_point() == choice.offer.points[0]


def test_a_branch_point_added_while_the_list_is_open_waits_until_it_closes(
    application: QApplication,
) -> None:
    """`PL-9PYP`: Return takes the point that was highlighted, although a point was added since.

    Before the fix, the added point rebuilt the open list and put the
    highlight back on 0 s, and Return then took 0 s.
    """

    choice = _BranchChoice()
    view = choice.open_list_at(1)
    highlighted = view.currentIndex().data()
    choice.offer = _branch_offer(0, 60, 120, 180)
    choice.tick()
    choice.tick()
    while_open = (choice.entries(), view.currentIndex().data(), view.isVisible())
    QTest.keyClick(view, Qt.Key.Key_Return)
    application.processEvents()

    assert highlighted == "1m"
    assert while_open == (["0s", "1m", "2m"], "1m", True)
    assert choice.selected == choice.offer.points[1]
    assert choice.panel.selected_point() == choice.offer.points[1]
    assert choice.entries() == ["0s", "1m", "2m", "3m"]


def test_a_list_closed_without_a_choice_shows_the_added_branch_point_and_keeps_the_selection(
    application: QApplication,
) -> None:
    """`PL-9PYP`: the waiting offer is written when the list closes, without another tick.

    A run that pauses while the list is open may owe no further frame.
    """

    choice = _BranchChoice()
    view = choice.open_list_at(1)
    choice.offer = _branch_offer(0, 60, 120, 180)
    choice.tick()
    QTest.keyClick(view, Qt.Key.Key_Escape)
    application.processEvents()

    assert not view.isVisible()
    assert choice.entries() == ["0s", "1m", "2m", "3m"]
    assert choice.panel.selected_point() == choice.offer.points[0]


def test_an_offer_withdrawn_while_the_list_is_open_closes_it_at_once(
    application: QApplication,
) -> None:
    """`PL-9PYP`: a list of points that no branch can be taken from does not stay on screen."""

    choice = _BranchChoice()
    view = choice.open_list_at(1)
    choice.offer = _branch_offer()
    choice.selected = None
    choice.tick()

    assert not view.isVisible()
    assert choice.panel.point_selector.isHidden()
    assert choice.panel.selected_point() is None
    application.processEvents()
    assert choice.entries() == []


def test_a_branch_point_that_is_gone_closes_the_open_list(application: QApplication) -> None:
    """`PL-9PYP`: a list never keeps offering a point that the case has dropped."""

    choice = _BranchChoice()
    view = choice.open_list_at(1)
    choice.offer = _branch_offer(0, 60)
    choice.tick()

    assert not view.isVisible()
    assert choice.entries() == ["0s", "1m"]
    assert choice.panel.selected_point() == choice.offer.points[0]
