---
id: PL-9PYP
title: A branch point added while its list is open moves the highlighted choice to the first one
status: untriaged
feature: implicit-state-machines
touches: src/anesthesia_sim/app/qt_widgets.py, tests/integration/test_qt_widgets.py
added: 2026-12-26
---

**Problem.** A branch point added while its list is open moves the highlighted choice to the first one

**What happens.** Open the list of points to branch at while the run plays, and highlight 1 min. When the run reaches a mark, the new point is added and the highlight goes back to 0 s. Return then selects 0 s.

**Cause.** `ForkPanel.set_offer` empties and refills the selector whenever the points change, even while its list is open.

**Why it matters.** The user can take the branch from another moment than the one they chose. The selector shows 0 s before the branch is taken, so it can be noticed.

**Done when.** The highlighted point stays highlighted when a point is added, and a test adds one while the list is open.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), with the real dashboard on Qt's offscreen platform under the Fusion style. It was not tried on a Mac.
