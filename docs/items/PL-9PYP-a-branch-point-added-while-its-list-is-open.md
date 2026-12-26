---
id: PL-9PYP
title: A branch point added while its list is open moves the highlighted choice to the first one
priority: P2
effort: S
status: ready
classes: defect
feature: implicit-state-machines
touches: src/anesthesia_sim/app/qt_widgets.py, tests/integration/test_qt_widgets.py
deferred-from: v0.8.0 - found on 2026-12-26 by the search for implicit state machines; not safety or science, and connected to no entry on this gate's list, so it does not refill the gate
added: 2026-12-26
payoff: a user branches at the moment they highlighted
---

**Problem.** A branch point added while its list is open moves the highlighted choice to the first one

**What happens.** Open the list of points to branch at while the run plays, and highlight 1 min. When the run reaches a mark, the new point is added and the highlight goes back to 0 s. Return then selects 0 s.

**Cause.** `ForkPanel.set_offer` empties and refills the selector whenever the points change, even while its list is open.

**Why it matters.** The user can take the branch from another moment than the one they chose. The selector shows 0 s before the branch is taken, so it can be noticed.

**Design, 2026-12-26: a small fix.** While the list is open, leave the selector as it is, and write the new points when it closes. The points offered are only added to while a run plays, so every entry in the open list is still valid, and nothing moves under the pointer. `set_offer` keeps the offer it last received, returns early for the selector while its list is visible, and is applied again when the list hides. An offer that is withdrawn still closes the list and hides the panel at once.

**Done when.** A point added while the list is open changes neither the entries nor the highlight, appears once the list has closed, and Return takes the point that was highlighted. A test does each, and another withdraws the offer while the list is open.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), with the real dashboard on Qt's offscreen platform under the Fusion style. It was not tried on a Mac.
