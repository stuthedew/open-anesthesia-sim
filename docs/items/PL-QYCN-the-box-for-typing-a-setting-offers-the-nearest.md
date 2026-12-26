---
id: PL-QYCN
title: The box for typing a setting offers the nearest steps of an earlier entry
priority: P2
effort: S
status: done
classes: defect
feature: implicit-state-machines
milestone: v0.7.7
touches: src/anesthesia_sim/app/qt_widgets.py, tests/integration/test_qt_widgets.py
blocked-by: PL-0VY7
deferred-from: v0.8.0 - found on 2026-12-26 by the search for implicit state machines; not safety or science, and connected to no entry on this gate's list, so it does not refill the gate
added: 2026-12-26
closed: 2026-12-26
pr: 2479
payoff: the steps offered after a refused value are always near the value typed
tests: tests/integration/test_qt_widgets.py::test_a_refusal_with_no_steps_to_offer_offers_none_of_an_earlier_entry, tests/integration/test_qt_widgets.py::test_an_entry_refused_for_its_length_closes_a_list_that_is_still_open
---

**Problem.** The box for typing a setting offers the nearest steps of an earlier entry

**What happens.** A typed value between two steps is refused, and the box offers the nearest steps in a list. That list is kept after the box closes. When a later entry is refused for another reason, such as too many characters, Down opens the old list. In the run, 6.55 was refused, then 9.0 was typed, 40 pasted digits were refused, and Down and Return applied 6.5 L/min. After a change from sevoflurane to isoflurane, whose vaporizer stops at 5%, the list offered 8.00%. Choosing that applied nothing, and left 8.00 in the box.

**Cause.** `ParameterSlider._nearest_positions` is written when a value is refused and never cleared, and Down opens the list whenever it holds something and any note is showing.

**Why it matters.** A user can set a value that has nothing to do with what they typed. They do see the value they choose.

**Design, 2026-12-26.** Folded into the rebuild in `PL-0VY7`. The nearest steps become part of the value that is the open box, so they are written again at each refusal, empty where there is nothing to offer, and are gone when the box closes. Build it in the same pull request and close both.

**Done when.** The list is emptied when the box opens and when a refusal has no steps to offer, and a test covers both routes above.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), with the real dashboard on Qt's offscreen platform under the Fusion style. It was not tried on a Mac.

**Built 2026-12-26 with `PL-0VY7`.** The nearest steps are part of the value that is the open box (`_OpenEntry.nearest`). Each refusal writes them again, empty where it has none to offer, and closing the box drops them. `test_a_refusal_with_no_steps_to_offer_offers_none_of_an_earlier_entry` covers both routes above, and `test_an_entry_refused_for_its_length_closes_a_list_that_is_still_open` a list that is open at the time. All three cases failed on the code before the change.
