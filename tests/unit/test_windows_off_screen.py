"""`tests/conftest.py` keeps each test window off the screen under macOS's own platform (`PL-2Y1L`).

The conftest's module docstring says why the macOS job needs this. These tests
apply the helper to a subclass of `QWidget` made for them, so the class that
every other test in the worker shows is left as it was. They render under the
`offscreen` platform that `tests/conftest.py` selects, where the attribute is
set as it would be under `cocoa`.
"""

import importlib.util
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QWidget

CONFTEST = Path(__file__).parents[1] / "conftest.py"


def _conftest() -> ModuleType:
    """Return the conftest loaded under its own name, because every conftest is `conftest`."""

    spec = importlib.util.spec_from_file_location("tests_conftest", CONFTEST)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CONFTEST_MODULE = _conftest()


@pytest.fixture(scope="module")
def application() -> Iterator[QApplication]:
    existing = QApplication.instance()

    yield existing if isinstance(existing, QApplication) else QApplication([])


def _kept_off_screen_class() -> type[QWidget]:
    """Return a new subclass of `QWidget` whose `show` keeps a window off the screen."""

    class KeptOffScreen(QWidget):
        pass

    CONFTEST_MODULE.keep_windows_off_screen(KeptOffScreen)
    return KeptOffScreen


def test_a_window_is_marked_off_screen_and_keeps_the_size_it_asked_for(
    application: QApplication,
) -> None:
    """A shown window carries the attribute and is laid out at the size its test gave it."""

    window = _kept_off_screen_class()()
    window.resize(1366, 768)
    window.show()
    application.processEvents()

    assert window.testAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    assert window.isVisible()
    assert (window.width(), window.height()) == (1366, 768)
    window.deleteLater()


def test_a_widget_inside_a_window_is_shown_as_before(application: QApplication) -> None:
    """Only a window is marked, so a child widget shown inside one is drawn on its parent."""

    kept = _kept_off_screen_class()
    parent = QWidget()
    child = kept(parent)
    parent.show()
    child.show()
    application.processEvents()

    assert not child.testAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    assert child.isVisible()
    parent.deleteLater()


def test_a_second_call_wraps_show_once(application: QApplication) -> None:
    """Applying the helper again leaves the class's `show` as the first call made it."""

    kept = _kept_off_screen_class()
    wrapped = kept.show
    CONFTEST_MODULE.keep_windows_off_screen(kept)

    assert kept.show is wrapped
