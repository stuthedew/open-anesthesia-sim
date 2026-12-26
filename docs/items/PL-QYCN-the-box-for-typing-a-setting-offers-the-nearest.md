---
id: PL-QYCN
title: The box for typing a setting offers the nearest steps of an earlier entry
status: untriaged
feature: implicit-state-machines
touches: src/anesthesia_sim/app/qt_widgets.py, tests/integration/test_qt_widgets.py
added: 2026-12-26
---

**Problem.** The box for typing a setting offers the nearest steps of an earlier entry

**What happens.** A typed value between two steps is refused, and the box offers the nearest steps in a list. That list is kept after the box closes. When a later entry is refused for another reason, such as too many characters, Down opens the old list. In the run, 6.55 was refused, then 9.0 was typed, 40 pasted digits were refused, and Down and Return applied 6.5 L/min. After a change from sevoflurane to isoflurane, whose vaporizer stops at 5%, the list offered 8.00%. Choosing that applied nothing, and left 8.00 in the box.

**Cause.** `ParameterSlider._nearest_positions` is written when a value is refused and never cleared, and Down opens the list whenever it holds something and any note is showing.

**Why it matters.** A user can set a value that has nothing to do with what they typed. They do see the value they choose.

**Done when.** The list is emptied when the box opens and when a refusal has no steps to offer, and a test covers both routes above.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), with the real dashboard on Qt's offscreen platform under the Fusion style. It was not tried on a Mac.
