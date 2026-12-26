---
id: PL-9PYP
title: A branch point added while its list is open moves the highlighted choice to the first one
priority: P2
effort: S
status: done
classes: defect
feature: implicit-state-machines
touches: src/anesthesia_sim/app/qt_widgets.py, tests/integration/test_qt_widgets.py
deferred-from: v0.8.0 - found on 2026-12-26 by the search for implicit state machines; not safety or science, and connected to no entry on this gate's list, so it does not refill the gate
added: 2026-12-26
closed: 2026-12-26
pr: 2497
payoff: a user branches at the moment they highlighted
tests: tests/integration/test_qt_widgets.py::test_a_branch_point_added_while_the_list_is_open_waits_until_it_closes, tests/integration/test_qt_widgets.py::test_an_offer_withdrawn_while_the_list_is_open_closes_it_at_once, tests/integration/test_qt_widgets.py::test_a_branch_point_that_is_gone_closes_the_open_list
---

**Problem.** A branch point added while its list is open moves the highlighted choice to the first one

**What happens.** Open the list of points to branch at while the run plays, and highlight 1 min. When the run reaches a mark, the new point is added and the highlight goes back to 0 s. Return then selects 0 s.

**Cause.** `ForkPanel.set_offer` empties and refills the selector whenever the points change, even while its list is open.

**Why it matters.** The user can take the branch from another moment than the one they chose. The selector shows 0 s before the branch is taken, so it can be noticed.

**Design, 2026-12-26: a small fix.** While the list is open, leave the selector as it is, and write the new points when it closes. The points offered are only added to while a run plays, so every entry in the open list is still valid, and nothing moves under the pointer. `set_offer` keeps the offer it last received, returns early for the selector while its list is visible, and is applied again when the list hides. An offer that is withdrawn still closes the list and hides the panel at once.

**Done when.** A point added while the list is open changes neither the entries nor the highlight, appears once the list has closed, and Return takes the point that was highlighted. A test does each, and another withdraws the offer while the list is open.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), with the real dashboard on Qt's offscreen platform under the Fusion style. It was not tried on a Mac.

**Built 2026-12-26.** As designed. `ForkPanel` keeps an offer that arrives while its list is open and writes it when the list closes. An offer that is withdrawn, or that no longer holds one of the points in the list, closes the list at once.

**Changed after the review, at `xhigh`.** The one blind review found that a mouse wheel over the selector still changed the branch point without focus. That is an older fault, which other selectors shared, so it has its own item, `PL-Q6XK`, built in the same pull request.

**Effort.** The build ran at `high`, because the thread was started at that level, and ended at `xhigh`.

**Documents checked.** The lines that `tools/doc_check.py candidates` lists for the change, in `docs/ARCHITECTURE.md` and `docs/INTERFACE.md`. They say where each widget is built and how it is drawn, which has not changed. Neither says what an open list of branch points does.
