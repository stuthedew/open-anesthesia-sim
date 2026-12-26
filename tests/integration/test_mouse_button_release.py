"""`tests/conftest.py` sees a mouse button that a test leaves held.

Its `_mouse_button_released` fixture fails the test that leaves one. These tests
check what the fixture reads, under the `offscreen` platform that the conftest
selects.
"""

import importlib.util
from pathlib import Path
from types import ModuleType

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

CONFTEST = Path(__file__).parents[1] / "conftest.py"


def _conftest() -> ModuleType:
    """Return the conftest loaded under its own name, because every conftest is `conftest`."""

    spec = importlib.util.spec_from_file_location("tests_conftest", CONFTEST)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_a_button_is_held_from_its_press_to_its_release() -> None:
    application = QApplication.instance() or QApplication([])
    conftest = _conftest()
    window = QWidget()
    window.show()
    application.processEvents()
    assert conftest.mouse_button_held() is False

    QTest.mousePress(window, Qt.MouseButton.LeftButton)
    held = conftest.mouse_button_held()
    QTest.mouseRelease(window, Qt.MouseButton.LeftButton)

    assert held is True
    assert conftest.mouse_button_held() is False
