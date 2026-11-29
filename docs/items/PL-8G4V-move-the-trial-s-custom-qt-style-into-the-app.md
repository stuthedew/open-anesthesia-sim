---
id: PL-8G4V
title: Move the trial's custom Qt style into the app with the first control built in it, and delete the trial's two files
priority: P3
effort: M
status: blocked
classes: feature
feature: interface-pass-design-round
touches: src/anesthesia_sim/app/main.py, src/anesthesia_sim/app/qt_style.py, tests/integration/test_qt_style.py, tests/benchmarks/style_trial.py, tests/benchmarks/style_trial_checks.py, tests/integration
blocked-by: PL-MF90
added: 2026-11-11
payoff: the interface pass can move its controls into the chosen style one at a time, each checked against the shipped dashboard
---

**Problem.** `PL-BVC5` (the trial of a custom Qt style against style sheets)
passed on 2026-11-11, so the interface pass builds its controls in a custom
style. The style exists only as `TrialStyle` in
`tests/benchmarks/style_trial.py`, which draws a placeholder push button and
a check box tick. Nothing under `src/` uses it.

**What to do.** Move the style into `src/anesthesia_sim/app/` with the first
control built in it, install it as the application's style in `main()`, and
delete that control's style sheet. Then delete
`tests/benchmarks/style_trial.py` and `tests/benchmarks/style_trial_checks.py`,
and move the checks worth keeping into the suite.

**What the trial found that this item must keep** (`PL-BVC5` has the
measurements).

1. Install the style on the application. Qt's `QWidget::setStyle` page says
   that real applications should avoid a style set on single widgets.
2. Every function the style reimplements in Python is entered for every
   call from every widget. Three functions cost too little to measure, and
   eight cost about 1 ms a frame, of a 55 ms frame with a 200 ms budget.
   The trial's comparison does not resolve a difference smaller than about
   1 ms. Reimplement only the functions a control needs, and run
   `tests/benchmarks/frame_cost.py` after each control moves.
3. A control keeps its style sheet until it moves. With the style installed
   and every sheet kept, each widget that a sheet draws was pixel-identical
   to the shipped dashboard. A scratch script made that comparison, and the
   branch does not hold it. Write it as a test in the suite with the first
   control: the dashboard under the style, against the dashboard without it,
   pixel by pixel outside the controls that have moved.
4. On a Mac the application runs Qt's macOS style today. A style over Fusion
   gives Fusion's look to every control that no style sheet draws, such as a
   scroll bar or a spin box. The owner saw the dashboard this way on
   2026-11-11 under the light and the dark appearance, and it looked the
   same under both.
5. Take every colour from a role of the declared palette. The `Disabled`
   group stays the host's (`PL-05M4`).

6. The trial's check box indicator is a placeholder, like its button, and
   does not move as it is. A style on the application draws every check box
   indicator, so it redrew the six legend check boxes that show and hide the
   chart's traces, whose style sheet sets only the label's colour. The
   trial's indicator reads only whether the box is checked. It draws an
   unavailable box like an available one, and a partly checked box like an
   unchecked one. Its tick is the panel colour on the primary colour, where
   `tools/contrast_check.py` declares the tick as painted from the palette's
   own roles. Leave the indicator to Fusion until `PL-MF90` designs it. When
   it moves, draw every state and update that contrast declaration.

**Order.** The design of the first control comes from `PL-MF90` (choose one
token set and one component set). The trial's five-state button is a
placeholder.

**Checked 2026-11-22.** `tests/benchmarks/style_trial.py` and `tests/benchmarks/style_trial_checks.py` still exist. A search of `src/` finds no `TrialStyle`, no proxy style and no `setStyle` call. `PL-MF90` (one token set and one component set) is `blocked` on `PL-2V6V`.

**Changed 2026-11-29 by `PL-NVT4`** (four control edges below 3:1 under
Fusion). The app now has a style of its own. `InterfaceStyle`, in
`src/anesthesia_sim/app/qt_style.py`, is a `QProxyStyle` over Fusion, and
`main()` installs it on the application before the first widget is built, but
only where the platform's style is already Fusion. It lets Fusion draw each
control and then draws over four edges in `MUTED`: a scroll bar's handle, a
check box's box, and an entry's and a spin box's border. This item builds on
it rather than adding a second style, and keeps three things.

1. Extend `InterfaceStyle` with the first control, rather than installing a
   style beside it.
2. Point 4 above installs the style on a Mac too. Once it does, the four
   edges are the project's there as well, so drop the Fusion-only condition
   in `install_interface_style` at the same time, and keep
   `tests/integration/test_qt_style.py` passing.
3. Point 6 still holds for the indicator's states. The box's edge is now
   `MUTED` over Fusion's indicator, so the indicator `PL-MF90` designs must
   keep an edge of at least 3:1 against the panel.

**Why it matters.** The interface pass builds its controls in a custom style because the trial chose it. Until the style is in the application, no control can move to it.

**Done when.** The application installs the custom style in `main()`. The first control that `PL-MF90` designs is drawn by the style, and its style sheet is gone. A test compares the dashboard under the style with the dashboard without it, pixel by pixel, outside the moved control. The trial's two files are deleted.
