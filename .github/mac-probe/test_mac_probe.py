"""Throwaway, on a thread branch only (PL-2Y1L): measure the macOS layout failures.

Removed before the pull request is marked ready.
"""

from collections.abc import Iterator
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint
from PySide6.QtGui import QFontInfo
from PySide6.QtWidgets import QApplication, QScrollArea, QWidget

from tests.conftest import keep_windows_off_screen

keep_windows_off_screen(QWidget)

from tests.integration import test_compartment_schematic_view as schematic_tests  # noqa: E402
from tests.integration.simulation_view import test_simulation_view_page as page  # noqa: E402
from tests.integration.simulation_view.simulation_view_support import (  # noqa: E402
    _concentration,
    _delete_shown_views,
    _settle,
)


@pytest.fixture(scope="module")
def application() -> Iterator[QApplication]:
    existing = QApplication.instance()
    yield existing if isinstance(existing, QApplication) else QApplication([])


def _say(*parts: object) -> None:
    print("PROBE", *parts, flush=True)


def _tree(widget: QWidget, depth: int = 0, limit: int = 4) -> None:
    hint = widget.sizeHint()
    least = widget.minimumSizeHint()
    _say(
        "  " * depth + type(widget).__name__,
        widget.objectName(),
        f"geo={widget.geometry().x()},{widget.geometry().y()},{widget.width()}x{widget.height()}",
        f"hint={hint.width()}x{hint.height()}",
        f"least={least.width()}x{least.height()}",
        f"minH={widget.minimumHeight()}",
        "visible" if widget.isVisible() else "hidden",
    )
    if depth >= limit:
        return
    for child in widget.findChildren(QWidget, options=pytest.importorskip("PySide6.QtCore").Qt.FindChildOption.FindDirectChildrenOnly):
        if child.isVisible():
            _tree(child, depth + 1, limit)


def test_font(application: QApplication) -> None:
    font = application.font()
    _say("platform", application.platformName(), "style", application.style().name())
    _say("font", font.family(), QFontInfo(font).family(), font.pointSizeF(), QFontInfo(font).pixelSize())


def test_concentration_half(application: QApplication) -> None:
    view = page._shipped_view_at(application, "Default", 1366, 768)
    areas = view.layout_container
    (area,) = (a for a in areas.model.areas() if a.view == page.CONCENTRATION_CHART)
    frame = areas.frame(area.id)
    chart_view = _concentration(view)
    _say("frame", frame.width(), frame.height(), "chart", chart_view.chart.width(), chart_view.chart.height())
    _tree(frame, limit=5)
    _delete_shown_views(application)


@pytest.mark.parametrize("workspace", ["Default", "Induction", "Maintenance"])
def test_right_column_widths(application: QApplication, workspace: str) -> None:
    view = page._shipped_view_at(application, workspace, 1920, 1080)
    areas = view.layout_container
    for area in areas.model.areas():
        frame = areas.frame(area.id)
        corner = frame.mapTo(view, QPoint(0, 0))
        scroll = frame.view_scroll
        content = None if scroll is None else scroll.widget()
        least = None if content is None else content.minimumSizeHint()
        _say(
            workspace, area.view, f"x={corner.x()} y={corner.y()} w={frame.width()} h={frame.height()}",
            "content-least", None if least is None else (least.width(), least.height()),
            "content-minW", None if content is None else content.minimumWidth(),
        )
    _delete_shown_views(application)


def test_halted_induction(application: QApplication, monkeypatch: pytest.MonkeyPatch) -> None:
    view = page._shipped_view_at(application, "Induction", 1440, 900)
    found0 = page._lesson_widgets(view)
    scroll0 = page._lesson_scroll(view, found0)
    _say("before banner viewport", scroll0.viewport().height(), {n: w.height() for n, w in found0.items()})
    shown = page._show_the_banner(application, view, "halted run", monkeypatch)
    _say("banner closed height", shown.height())
    details = view.runs[0]._failure_details
    details.toggle.click()
    _settle(application)
    view.present(False)
    _settle(application)
    found = page._lesson_widgets(view)
    scroll = page._lesson_scroll(view, found)
    tops = [w.mapTo(scroll.viewport(), QPoint(0, 0)).y() for w in found.values()]
    feet = [t + w.height() for t, w in zip(tops, found.values(), strict=True)]
    _say("banner open height", shown.height(), "toggle", details.toggle.height())
    _say("lesson tops", tops, "feet", feet, "viewport", scroll.viewport().height(), "scroll", scroll.height())
    frame = scroll.parentWidget()
    while frame is not None and type(frame).__name__ != "AreaFrame":
        frame = frame.parentWidget()
    if frame is not None:
        _tree(frame, limit=4)
    _delete_shown_views(application)


@pytest.mark.parametrize("which", ["only", "branch"])
def test_short_schematic_window(application: QApplication, tmp_path: Path, which: str) -> None:
    shown: list = []
    layout = schematic_tests._SCHEMATIC_ONLY if which == "only" else schematic_tests._SCHEMATIC_AND_BRANCH
    store = schematic_tests._RefusingStore(tmp_path)
    short = schematic_tests._paused_dashboard(application, shown, layout, (1366, 420), branched=False, preferences_store=store)
    hint = short.minimumSizeHint()
    _say(which, "asked 1366x420 got", short.width(), short.height(), "least", hint.width(), hint.height(), "minH", short.minimumHeight())
    (too_short,) = short.layout_container.too_small()
    _say(which, "too small at 420", too_short)
    window_height = 420 + too_short.needed.height_px - too_short.available.height_px
    view = schematic_tests._paused_dashboard(application, shown, layout, (1366, window_height), branched=False, preferences_store=store)
    _say(which, "asked", window_height, "got", view.height(), "too small", view.layout_container.too_small())
    for v in shown:
        v.stop_timers()
        v.close()
        v.deleteLater()
    _settle(application)
