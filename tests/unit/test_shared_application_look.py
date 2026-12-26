"""`tests/conftest.py` fails a module that leaves the shared `QApplication` drawn differently.

The conftest's module docstring says why (`PL-X54B`). Each test here changes
the application only inside a fixture that puts it back, so that this module
passes the check that it tests.
"""

import importlib.util
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType

import pytest
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

from anesthesia_sim.app.main import style_application
from anesthesia_sim.app.qt_style import FUSION_STYLE_NAME

CONFTEST = Path(__file__).parents[1] / "conftest.py"


def _conftest() -> ModuleType:
    """Return the conftest loaded under its own name, because every conftest is `conftest`."""

    spec = importlib.util.spec_from_file_location("tests_conftest", CONFTEST)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CONFTEST_MODULE = _conftest()


@pytest.fixture
def fusion() -> Iterator[QApplication]:
    """Yield the application in Fusion, then give it back the style and palette it had."""

    existing = QApplication.instance()
    application = existing if isinstance(existing, QApplication) else QApplication([])
    style = application.style().name()
    palette = QPalette(application.palette())
    application.setStyle(FUSION_STYLE_NAME)

    yield application

    application.setStyle(style)
    application.setPalette(palette)


def test_an_unchanged_application_is_accepted(fusion: QApplication) -> None:
    look = CONFTEST_MODULE.application_look()

    assert look.style == FUSION_STYLE_NAME
    assert CONFTEST_MODULE.look_left_behind(look, CONFTEST_MODULE.application_look()) is None
    assert CONFTEST_MODULE.look_left_behind(None, look) is None
    assert CONFTEST_MODULE.look_left_behind(None, None) is None


def test_the_interface_s_own_style_left_behind_is_refused(fusion: QApplication) -> None:
    """The style is refused whether or not an application was running before the module.

    The frame-cost harness did the second in `PL-X54B`: it started the
    application and styled it.
    """

    before = CONFTEST_MODULE.application_look()
    style_application(fusion)
    after = CONFTEST_MODULE.application_look()

    assert CONFTEST_MODULE.look_left_behind(before, after) == "the style '' in place of 'fusion'"
    assert CONFTEST_MODULE.look_left_behind(None, after) == "a style that Qt does not supply"


def test_a_palette_left_behind_is_refused(fusion: QApplication) -> None:
    before = CONFTEST_MODULE.application_look()
    palette = QPalette(fusion.palette())
    window = palette.color(QPalette.ColorRole.Window)
    palette.setColor(QPalette.ColorRole.Window, QColor(255 - window.red(), 0, 0))
    fusion.setPalette(palette)

    assert (
        CONFTEST_MODULE.look_left_behind(before, CONFTEST_MODULE.application_look())
        == "a different palette"
    )
