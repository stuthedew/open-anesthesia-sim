"""`tests/conftest.py` sees a mouse button that a test leaves held.

Its `_mouse_button_released` fixture fails the test that leaves one. These tests
check what the fixture reads and that it fails such a test, under the
`offscreen` platform that the conftest selects.
"""

import importlib.util
import os
import shutil
import subprocess
import sys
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


def test_the_fixture_fails_the_test_that_leaves_a_button_held_and_not_the_next(
    tmp_path: Path,
) -> None:
    """The first of two tests leaves the button held, and only that one fails."""

    shutil.copy(CONFTEST, tmp_path / "conftest.py")
    (tmp_path / "test_two.py").write_text(
        "from PySide6.QtCore import Qt\n"
        "from PySide6.QtTest import QTest\n"
        "from PySide6.QtWidgets import QApplication, QWidget\n"
        "application = QApplication([])\n"
        "window = QWidget()\n"
        "def test_leaves_it_held():\n"
        "    window.show()\n"
        "    QTest.mousePress(window, Qt.MouseButton.LeftButton)\n"
        "def test_starts_with_it_held():\n"
        "    pass\n"
    )

    run = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "no:randomly", "."],
        cwd=tmp_path,
        env={**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)},
        capture_output=True,
        text=True,
        check=False,
    )

    assert run.returncode == 1, run.stdout + run.stderr
    assert "ERROR test_two.py::test_leaves_it_held" in run.stdout
    assert "2 passed, 1 error" in run.stdout
