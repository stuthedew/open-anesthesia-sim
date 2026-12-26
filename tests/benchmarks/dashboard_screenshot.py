"""Render the interface as it ships to a PNG, in a session with no display.

`main()` composes the interface from four parts: the styled application, a case
that holds one run, the view of that case, and a timer that redraws the view.
`shipped_dashboard` builds the first three with the functions that `main()`
calls, and `redraw` does what the timer does, so an image shows what a user
would see when they first open the program. A session wrote
these steps by hand before this module existed. One such script left the redraw
out, and its image showed the run at 0 s after it had advanced 120 s, with no
error (`PL-CQRL`).

Run it from the repository root to see the default case after some simulated
time:

    uv run python tests/benchmarks/dashboard_screenshot.py --seconds 120

To show anything else, such as a setting changed partway through a run, import
the functions from a script. `.claude/skills/run-the-app/SKILL.md` has an
example. `readme_screenshot.py` renders the image in `README.md` with them.
"""

from __future__ import annotations

import argparse
import os
import tempfile
from pathlib import Path

# The platform is chosen when the application is built, so it is set before any import of Qt.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QPushButton, QWidget

from anesthesia_sim.app.controller import BranchedCase, SimulationController
from anesthesia_sim.app.main import open_dashboard, style_application
from anesthesia_sim.app.simulation_view import SimulationView
from anesthesia_sim.core.simulation_step import SIMULATION_STEP_S

#: A page this tall shows everything from the title to the disclaimer. A
#: shorter one is cut off where the page would scroll.
DEFAULT_SIZE_PX = (1600, 2400)

#: Where the command writes its image. Git ignores the folder.
DEFAULT_PATH = Path("out/dashboard.png")

#: The red of the box and the label that `annotate` draws.
ANNOTATION_COLOR = "#d62728"


def advance(controller: SimulationController, seconds: float) -> None:
    """Move the run on by `seconds` of simulated time, and draw nothing.

    Raises:
        ValueError: `seconds` is negative or is not a whole number of steps.
        RuntimeError: the run took fewer steps than that. A paused run takes
            none, and a running one stops at a bookmark, at a MAC target and
            at the longest run the simulator supports. An image of the run
            would show an earlier time than the one asked for.
    """

    steps, remainder = divmod(seconds, SIMULATION_STEP_S)
    if steps < 0 or remainder:
        raise ValueError(
            f"a run advances in steps of {SIMULATION_STEP_S} s, and {seconds} s is not a "
            "whole number of them"
        )

    start_s = controller.snapshot().elapsed_s
    for _ in range(int(steps)):
        controller.advance()

    moved_s = controller.snapshot().elapsed_s - start_s
    if moved_s != seconds:
        raise RuntimeError(
            f"the run moved {moved_s} s from {start_s} s, not {seconds} s: it is paused, or it "
            "stopped at a bookmark, a MAC target or the longest supported run"
        )


def redraw(view: SimulationView) -> None:
    """Draw the state the case has reached, as the interface's timer would, and paint it."""

    view.present(False)
    QApplication.processEvents()


def shipped_dashboard(
    seconds: float = 0, size_px: tuple[int, int] = DEFAULT_SIZE_PX
) -> tuple[BranchedCase, SimulationView]:
    """Show the interface over a new case, and run the case for `seconds` if that is not zero.

    The case is started through the Start button, as a user starts it. With
    `seconds` at zero it is not started, so a later `advance` is refused until
    `case.trunk.start()`. The view is shown and laid out before it is first
    drawn, because the first frame reads the width that the chart was given.

    The Workspaces and preferences come from an empty folder, so the image
    never holds what the person at this computer has saved.
    """

    existing = QApplication.instance()
    application = existing if isinstance(existing, QApplication) else QApplication([])
    style_application(application)
    case = BranchedCase(SimulationController())
    view = open_dashboard(case, tempfile.mkdtemp(prefix="dashboard-screenshot-"), {})
    view.resize(*size_px)
    view.show()
    application.processEvents()
    view.present(False)

    if seconds:
        next(b for b in view.findChildren(QPushButton) if b.text() == "Start").click()
        advance(case.trunk, seconds)

    redraw(view)

    return case, view


def annotate(image: QPixmap, view: QWidget, widget: QWidget, label: str) -> None:
    """Draw a red box round `widget` on `image`, a grab of `view`, with `label` above it.

    Raises:
        ValueError: `widget` is not a part of `view` that is on screen. Each
            Workspace holds its own widgets, so a search of the view also
            finds the hidden ones, and a box round one would mark an unrelated
            part of the image.
    """

    if not (view.isAncestorOf(widget) and widget.isVisible()):
        raise ValueError(f"{widget!r} is not on screen in the view, so there is nothing to box")

    box = QRect(widget.mapTo(view, QPoint(0, 0)), widget.size()).adjusted(-4, -4, 4, 4)
    painter = QPainter(image)
    painter.setPen(QPen(QColor(ANNOTATION_COLOR), 4))
    painter.drawRect(box)

    font = QFont()
    font.setPointSize(16)
    font.setBold(True)
    painter.setFont(font)
    text = painter.fontMetrics().boundingRect(label).adjusted(-8, -4, 8, 4)
    text.moveBottomLeft(box.topLeft() + QPoint(0, -4))
    if text.top() < 0:
        text.moveTopLeft(box.topLeft() + QPoint(4, 4))
    painter.fillRect(text, QColor(ANNOTATION_COLOR))
    painter.setPen(QColor("white"))
    painter.drawText(text, Qt.AlignmentFlag.AlignCenter, label)
    painter.end()


def save(image: QPixmap, path: Path) -> None:
    """Write `image` to `path` as a PNG, and print the path.

    Raises:
        OSError: the image could not be written.
    """

    path.parent.mkdir(parents=True, exist_ok=True)
    if not image.save(str(path), "PNG"):
        raise OSError(f"could not write the image to {path}")

    print(f"wrote {path}")


def _size(text: str) -> tuple[int, int]:
    width, _, height = text.partition("x")

    return int(width), int(height)


def main() -> None:
    """Render the default case after the time that the command line gives."""

    parser = argparse.ArgumentParser(description="Screenshot the interface in the default case.")
    parser.add_argument("--seconds", type=float, default=120, help="simulated time to run for")
    parser.add_argument(
        "--size", type=_size, default=DEFAULT_SIZE_PX, help="window size in pixels, as 1600x2400"
    )
    parser.add_argument("--out", type=Path, default=DEFAULT_PATH, help="the PNG to write")
    arguments = parser.parse_args()

    _, view = shipped_dashboard(arguments.seconds, arguments.size)
    save(view.grab(), arguments.out)


if __name__ == "__main__":
    main()
