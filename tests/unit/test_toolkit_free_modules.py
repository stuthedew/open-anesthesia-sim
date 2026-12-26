"""Tests that the interface modules that draw nothing load without Qt.

`docs/ARCHITECTURE.md` § "Data flow" says that the modules that decide what the
interface shows can be tested with no toolkit loaded. A module can load Qt
through another module that it imports, so these tests import each one instead
of reading its import statements.
"""

import json
import subprocess
import sys
from pathlib import Path

import anesthesia_sim.app

_APP_DIRECTORY = Path(anesthesia_sim.app.__file__).parent

#: The modules under `app/` that need Qt, because they draw with it or because
#: they import a module that does.
_MODULES_THAT_NEED_QT = {
    "area_layout",
    "main",
    "pinned_heading",
    "qt_agent_cost",
    "qt_agent_price",
    "qt_chart",
    "qt_schematic",
    "qt_style",
    "qt_widgets",
    "run_surfaces",
    "run_view",
    "simulation_view",
    "view_contract",
    "view_registry",
    "views",
    "workspace_tabs",
}

#: A program that makes every import of PySide6 or pyqtgraph fail. It then
#: imports each module it is given and prints the names of those that failed for
#: that reason. Any other import error stops it.
_IMPORT_WITHOUT_QT = """
import importlib, json, sys

toolkit = ("PySide6", "pyqtgraph")
for package in toolkit:
    sys.modules[package] = None
need_qt = []
for name in sys.argv[1:]:
    try:
        importlib.import_module(f"anesthesia_sim.app.{name}")
    except ModuleNotFoundError as error:
        if (error.name or "").split(".")[0] not in toolkit:
            raise
        need_qt.append(name)
print(json.dumps(need_qt))
"""


def test_only_the_modules_that_draw_need_qt() -> None:
    """Every other module under `app/` can be imported where Qt cannot.

    The imports run in a new Python process, because other tests in this one may
    have loaded Qt already.
    """
    names = sorted(
        ".".join(path.relative_to(_APP_DIRECTORY).with_suffix("").parts)
        for path in _APP_DIRECTORY.rglob("*.py")
        if path.name != "__init__.py"
    )
    result = subprocess.run(
        [sys.executable, "-c", _IMPORT_WITHOUT_QT, *names],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr

    need_qt = set(json.loads(result.stdout))

    assert need_qt - _MODULES_THAT_NEED_QT == set(), (
        "these modules need Qt and are not in _MODULES_THAT_NEED_QT; add a module that "
        "draws, and move the drawing code out of one that decides what the interface shows"
    )
    assert _MODULES_THAT_NEED_QT - need_qt == set(), (
        "these modules no longer need Qt; remove them from _MODULES_THAT_NEED_QT"
    )
