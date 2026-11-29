---
name: run-the-app
description: Launch, drive and screenshot this repository's Qt interface in a session with no display. Use when asked to run, start, see or screenshot the app, to check how a change looks in the real interface, or to show the owner annotated screenshots of each option in a question about the interface.
---

# run-the-app

A container session has no display and needs none. Under Qt's `offscreen`
platform the real widgets are built, laid out and painted into memory,
`QWidget.grab()` writes the result to a PNG, and the `Read` tool opens the PNG
as an image. Everything below is that one route, and every command in it was
run as written on 2026-10-01 (`PL-CQRL`). The first was run again on
2026-11-21 with its one-second steps, through `.venv/bin/python`, and on
2026-11-29 with `style_application` (`PL-NVT4`).

## See the dashboard in a given state

```bash
mkdir -p out && QT_QPA_PLATFORM=offscreen uv run python - <<'EOF'
from PySide6.QtWidgets import QApplication, QPushButton
from anesthesia_sim.app.controller import BranchedCase, SimulationController
from anesthesia_sim.app.main import style_application
from anesthesia_sim.app.simulation_view import SimulationView
from anesthesia_sim.core.simulation_step import SIMULATION_STEP_S

SIMULATED_S = 120
WIDTH_PX, HEIGHT_PX = 1600, 2400

app = QApplication([])
style_application(app)
case = BranchedCase(SimulationController())
view = SimulationView((case.trunk,), case=case)
view.resize(WIDTH_PX, HEIGHT_PX)
view.show()
app.processEvents()
view.present(False)

next(b for b in view.findChildren(QPushButton) if b.text() == "Start").click()
controller = case.trunk
for _ in range(SIMULATED_S // SIMULATION_STEP_S):
    controller.advance()

view.present(False)
app.processEvents()
print(view.grab().save("out/dashboard.png"))
EOF
```

It prints `True` and writes `out/dashboard.png`, the whole page from the title
to the disclaimer; open it with `Read`. A fresh container takes about ten
seconds, most of it `uv` building the environment. At a height of 1000 the
grab is the top of the scroll area only.

What each step is for, so the command can be changed without breaking it:

- **`style_application` and `BranchedCase` are what `main()` does**,
  in `src/anesthesia_sim/app/main.py`. Leave them out and the picture is not
  what ships: built without `case=`, the view hides its Branch section.
- **The first `processEvents()` lets the layout settle**, because the first
  frame reads the plot's laid-out width.
- **Start is pressed through its button**, so the view's own slot runs, as it
  does for a user.
- **`advance` moves the model and nothing else. The view draws only when
  `present(False)` is called** - in the running app a render timer calls it,
  and no timer runs here. Grab without the second `present(False)` and the PNG
  is the frame drawn before Start: `0s`, `Paused`, flat traces, and no error.
  That is what the instruction this skill replaced produced, on 2026-10-01.
- **The last `processEvents()` paints what `present` assembled**;
  `tests/benchmarks/frame_cost.py` says why that is a stage of its own.

**Before reading anything off the image, check it is the frame you asked
for**: the Simulated time readout must show the time you advanced to.

## Driving it further

- **A control change mid-run** is what the `dashboard` fixture in
  `tests/integration/test_qt_rendering.py` does: advance, call
  `controller.begin_control_adjustment()`, set the control through the
  controller, advance again. Copy it rather than reconstructing it; it is the
  tested form.
- **A state you only need to look at** goes through the controller, which has
  no widget to find.
- **An interaction you are checking** goes through the widget, found with
  `view.findChildren(<type>)` and driven by its own API, so the signal the view
  connects is the one that fires. A setter fires only the programmatic signals:
  `QComboBox.setCurrentIndex` fires `currentIndexChanged`, which the view
  connects, but `QSlider.setValue` fires `valueChanged` and not
  `sliderPressed`, which a setting panel in `qt_widgets.py` connects to mark an
  adjustment's start - emit `sliderPressed` yourself first when that start is
  part of what you are checking. Then `present(False)` and `processEvents()`
  before the grab, as above.

## Compare interface approaches for the owner

A question to the owner about different approaches to the interface carries one
screenshot per option, of one concrete run, annotated where the options differ
(project owner, 2026-10-19, `PL-KYTY`). `.claude/rules/instruction-writing.md`
rule 10 says what else such a question holds. This is how to make the
screenshots.

1. **Pick one concrete run that shows the difference**, and use it for every
   option. On `#1650` that was 8% sevoflurane for 10 minutes, then 0% for 25,
   because its circuit trace leaves the chart early and comes back. Use the
   same run, simulated time, window size and controls for every capture, so
   that the option is the only thing that changes.
2. **Render each option from code, not from memory.** Render a built option
   from the branch, and the current behaviour from `origin/main` in a
   worktree. An option nobody has built can be a quick patch or a
   monkeypatch in the render script. Call it a mock-up in the reply.
3. **Box and label the part that differs** with Qt's painter. The project has
   no Pillow. The function below draws a red box round a widget of the view
   and a label above it, on the grab. Pass the widget whose look changes
   between the options, found with `view.findChildren(<type>)`. Run it after
   the render in § "See the dashboard in a given state", in the same script.

```python
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QWidget

from anesthesia_sim.app.qt_chart import ConcentrationChart


def annotate(image, view: QWidget, widget: QWidget, label: str) -> None:
    """Draw a labelled box round `widget` on `image`, a grab of `view`."""
    box = QRect(widget.mapTo(view, QPoint(0, 0)), widget.size()).adjusted(-4, -4, 4, 4)
    painter = QPainter(image)
    painter.setPen(QPen(QColor("#d62728"), 4))
    painter.drawRect(box)
    font = QFont()
    font.setPointSize(16)
    font.setBold(True)
    painter.setFont(font)
    text = painter.fontMetrics().boundingRect(label).adjusted(-8, -4, 8, 4)
    text.moveBottomLeft(box.topLeft() + QPoint(0, -4))
    if text.top() < 0:
        text.moveTopLeft(box.topLeft() + QPoint(4, 4))
    painter.fillRect(text, QColor("#d62728"))
    painter.setPen(QColor("white"))
    painter.drawText(text, Qt.AlignmentFlag.AlignCenter, label)
    painter.end()


image = view.grab()
chart = next(c for c in view.findChildren(ConcentrationChart) if c.isVisible())
annotate(image, view, chart, "A: the note is gone here")
print(image.save("out/1-whole-run-chart.png"))
```

It prints `True`. Run as written on 2026-10-19, it boxed the Default
Workspace's concentration chart at 120 s. Where the difference is small
on a full page, save `image.copy(<box widened by a margin>)` as well, so
that it can be seen at the size a chat shows. The label names what the owner
should look at, in the reply's words: "A: the note is gone here", not the
widget's class.

4. **Number the files in the order the reply describes them**, such as
   `1-whole-run-chart.png` and `2-15-minute-chart-as-built.png`, and open each
   one with `Read` before sending it. In a Projects thread, copy them under
   `/mnt/project-files/<release>/<item>-screens/` and list each one in the
   reply's `attached_outputs`, because a file in `out/` reaches nobody. The
   reply then says, for each picture in turn, what the user sees in it.

## What an offscreen frame cannot settle

- **Type metrics.** The container draws with its fallback sans-serif font, not
  the font the project owner's machine draws with, so wrapping, clipping and
  widths measured here are indicative rather than final; `PL-Z4K6` measured on
  the offscreen font and said so.
- **Timing.** No event loop runs, so neither playback cadence nor the render
  timer is exercised. `tests/benchmarks/frame_cost.py` measures frame cost,
  and on this container's software rasteriser only relatively.
- **The window.** `main()`'s maximised window and its initial geometry are not
  exercised; the view is grabbed at the size you set.
- **The real entry point.** `xvfb-run` is installed, but `uv run
  anesthesia-sim` under it aborts at startup: Qt's `xcb` plugin needs
  `libxcb-cursor0` and other xcb libraries this container lacks (measured
  2026-10-01). Installing them would open that route; nothing here needs it.

## Keep the look as a test where it matters

A screenshot is a look, not a guarantee. A presentation change that has to
stay right lands with an assertion in `tests/integration/test_qt_rendering.py`,
which renders the real dashboard headless and asserts over pixels and laid-out
geometry. Images go in `out/`, which `.gitignore` covers, so a grab cannot
reach a commit (`PL-CNJ1`); delete it whenever.
