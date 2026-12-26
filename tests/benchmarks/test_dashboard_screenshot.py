"""The screenshot module still draws the interface that ships, at the time it was asked for.

`.claude/skills/run-the-app/SKILL.md` sends each session that needs an image
of the interface to `dashboard_screenshot.py`. A wrong image looks like a
right one: the script it replaced once showed a run at 0 s after 120 s, with
no error (`PL-CQRL`). So these tests read back what the image shows.

The module styles the whole application, and Qt allows one application for
each process. The rendering therefore runs in a process of its own, so that
no other test is drawn in its style (`PL-X54B`).
"""

import json
import subprocess
import sys
from pathlib import Path

import pytest
from dashboard_screenshot import ANNOTATION_COLOR, advance

from anesthesia_sim.app.controller import SimulationController
from anesthesia_sim.app.dashboard_frame import USE_DISCLAIMER_TEXT
from anesthesia_sim.app.formatting import format_elapsed

_HERE = Path(__file__).parent
_SECONDS = 120

#: Renders a run, boxes its Start button, and prints what the page shows.
_RENDER = f"""
import json, sys
from pathlib import Path
from PySide6.QtCore import QPoint, QRect
from PySide6.QtWidgets import QLabel, QPushButton
import dashboard_screenshot as screenshot

case, view = screenshot.shipped_dashboard({_SECONDS})
image = view.grab()
button = next(b for b in view.findChildren(QPushButton) if b.text() == "Branch")
hidden = next(b for b in view.findChildren(QPushButton) if not b.isVisible())


# Whether the whole of `widget` lies inside the image.
def in_image(widget):
    corner = widget.mapTo(view, QPoint(0, 0))
    return widget.isVisible() and view.rect().contains(QRect(corner, widget.size()))


try:
    screenshot.annotate(image, view, hidden, "")
    refused_hidden = False
except ValueError:
    refused_hidden = True
corner = button.mapTo(view, QPoint(0, 0)) - QPoint(4, 4)
before = image.toImage().pixelColor(corner).name()
screenshot.annotate(image, view, button, "A: branch from this instant")
screenshot.save(image, Path(sys.argv[1]))
print(json.dumps({{
    "elapsed_s": case.trunk.snapshot().elapsed_s,
    "labels": [label.text() for label in view.findChildren(QLabel) if in_image(label)],
    "branch_shown": in_image(button),
    "refused_hidden": refused_hidden,
    "before": before,
    "after": image.toImage().pixelColor(corner).name(),
}}))
"""


def test_the_image_shows_the_shipped_interface_at_the_time_asked_for(tmp_path: Path) -> None:
    """The clock, the Branch section and the box are in the image, and so is the page's end."""

    path = tmp_path / "new-folder" / "dashboard.png"
    done = subprocess.run(
        [sys.executable, "-c", _RENDER, str(path)],
        cwd=_HERE,
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    shown = json.loads(done.stdout.splitlines()[-1])

    assert shown["elapsed_s"] == _SECONDS
    assert format_elapsed(_SECONDS) in shown["labels"]
    assert USE_DISCLAIMER_TEXT in shown["labels"]
    assert shown["branch_shown"]
    assert shown["refused_hidden"]
    assert shown["before"] != ANNOTATION_COLOR
    assert shown["after"] == ANNOTATION_COLOR
    assert path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")


@pytest.mark.parametrize("seconds", [-1, 0.5])
def test_a_time_that_is_not_a_whole_number_of_steps_is_refused(seconds: float) -> None:
    """The run would otherwise stop short of the time the caller believes the image shows."""

    with pytest.raises(ValueError, match="not a whole number"):
        advance(SimulationController(), seconds)


def test_a_run_that_stops_short_is_refused() -> None:
    """A paused run takes no step, and an image of it would show the time before `advance`."""

    controller = SimulationController()
    with pytest.raises(RuntimeError, match="the run moved 0 s from 0 s, not 120 s"):
        advance(controller, 120)

    controller.start()
    advance(controller, 120)
    assert controller.snapshot().elapsed_s == 120
