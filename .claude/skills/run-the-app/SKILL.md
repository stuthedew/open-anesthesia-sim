---
name: run-the-app
description: Launch, drive and screenshot this repository's Qt interface in a session with no display. Use when asked to run, start, see or screenshot the app, to check how a change looks in the real interface, or to show the owner annotated screenshots of each option in a question about the interface.
---

# run-the-app

A container session has no display and needs none. Under Qt's `offscreen`
platform the real widgets are built, laid out and painted into memory,
`QWidget.grab()` returns the result as an image, and the `Read` tool opens the
saved PNG. `tests/benchmarks/dashboard_screenshot.py` does this with the
functions that `main()` calls, and its test checks that the clock, the Branch
section and the end of the page are in the image.

## See the dashboard in a given state

For the default case after some simulated time, from the repository root:

```bash
uv run python tests/benchmarks/dashboard_screenshot.py --seconds 120
```

It writes `out/dashboard.png`, the whole page from the title to the
disclaimer; open it with `Read`. `--size 1600x1000` shows only the top of the
page, and `--out` names another file.

For anything else, write a script that imports the module's functions:

```bash
PYTHONPATH=tests/benchmarks uv run python - <<'EOF'
from pathlib import Path

from anesthesia_sim.core.concentration import Percent
from dashboard_screenshot import advance, redraw, save, shipped_dashboard

case, view = shipped_dashboard(300)
case.trunk.begin_control_adjustment()
case.trunk.set_delivered_concentration_percent(Percent(4.0))
advance(case.trunk, 180)
redraw(view)
save(view.grab(), Path("out/after-the-change.png"))
EOF
```

**Call `redraw(view)` after the last change and before the grab.** `advance`
moves the model and draws nothing, so without `redraw` the image is the frame
drawn before the change, with no error (`PL-CQRL`).

**Before reading anything off the image, check it is the frame you asked
for**: the Simulated time readout must show the time you advanced to.

## Driving it further

- **A state you only need to look at** goes through the controller, which has
  no widget to find.
- **An interaction you are checking** goes through the widget, found with
  `view.findChildren(<type>)` and driven by its own API, so the signal the view
  connects is the one that fires. A setter fires only the programmatic signals:
  `QComboBox.setCurrentIndex` fires `currentIndexChanged`, which the view
  connects, but `QSlider.setValue` fires `valueChanged` and not
  `sliderPressed`, which a setting panel in `qt_widgets.py` connects to mark an
  adjustment's start - emit `sliderPressed` yourself first when that start is
  part of what you are checking. Then call `redraw(view)` before the grab.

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
3. **Box and label the part that differs** with `annotate` from
   `dashboard_screenshot.py`, called on the grab before it is saved:
   `annotate(image, view, widget, "A: the note is gone here")`. Pass the widget
   whose look changes between the options, the one that `isVisible()` among
   `view.findChildren(<type>)`. The label names what the owner should look at,
   in the reply's words, not the widget's class. Where the difference is small
   on a full page, save `image.copy(<box widened by a margin>)` as well, so
   that it can be seen at the size a chat shows.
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
- **The real entry point.** `uv run anesthesia-sim` under `xvfb-run` aborts at
  startup, because Qt's `xcb` plugin needs libraries this container lacks
  (measured 2026-10-01). Nothing here needs it.

## Keep the look as a test where it matters

A screenshot is a look, not a guarantee. A presentation change that has to
stay right lands with an assertion in `tests/integration/test_qt_rendering.py`,
which renders the real dashboard headless and asserts over pixels and laid-out
geometry. Images go in `out/`, which `.gitignore` covers, so a grab cannot
reach a commit (`PL-CNJ1`); delete it whenever.
