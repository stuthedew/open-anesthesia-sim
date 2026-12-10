---
id: PL-R17Y
title: No test proves a dropped branch's widgets leave the dashboard; the trunk-Reset test asserts Python-side state only
priority: P1
effort: S
status: done
classes: defect, safety, test
feature: branch-display-tests
milestone: v0.7.0
touches: tests/integration/simulation_view
added: 2026-09-20
closed: 2026-11-28
pr: 2373
payoff: catches a dropped branch whose chrome stays on screen around a run that no longer exists
tests: tests/integration/simulation_view/test_simulation_view_comparison.py::test_resetting_the_trunk_takes_every_widget_the_branch_placed_off_the_dashboard
---

**Problem.** No test proves a dropped branch's widgets leave the dashboard; the trunk-Reset test asserts Python-side state only

**Found 2026-09-20** by the adversarial review of `#784`, and upheld against
refutation. `PL-VKJW` is what made two runs reachable from a shipped entry
point for the first time, so this is that change's to answer rather than a
pre-existing gap.

**Why it matters.** `SimulationView._remove_run` does real widget work: it stops
the run's timers, disconnects `presentation_requested`, and then calls
`setParent(None)` and `deleteLater()` on each of the eight widgets in
`_RunSlots.placed` and on the `RunView` itself. Its docstring says why that
matters - "the widgets deleted here are ones the view would write on its next
refresh". None of it is asserted.

`test_resetting_the_trunk_ends_the_comparison` is the test that covers the drop.
It checks `len(view.runs) == 1`, that a new `case` was built with no branches,
`view._legend._run_count == 1`, and the surviving run's name and the fork
panel's controls. A dropped branch whose header badge, transport row, notice,
sidebar panels, off-scale line, wash-in line, readouts and parameter section all
stayed parented in their shared layouts would satisfy every one of those
assertions, and the user would see a second run's chrome around a run that no
longer exists.

**The title overstates one clause and the correction matters for whoever takes
it.** That test does assert widget state - `_run_name_text.isHidden()`,
`_fork_panel.take_button.isHidden()`, `lock_text.isHidden()`. What it never
asserts is anything about the *departed* branch's widgets, which is the gap.
Read the item as "no test proves the dropped branch's widgets leave", not as
"the test reads no widgets".

**Verified 2026-09-20** against `src/anesthesia_sim/app/simulation_view.py`'s
`_remove_run` and `_place_run`, and the body of
`test_resetting_the_trunk_ends_the_comparison` in
`tests/integration/simulation_view/`.

**Done when.** A test takes a fork, resets the trunk, and shows the branch's
placed widgets are gone from the shared layouts they were put into - the
splitter sections included, which is `PL-RS3Z`'s half of the same count read
from the other direction.

**Checked 2026-11-22** against `d4e8200`: partly done. `test_dropping_a_branch_takes_its_values_out_of_the_shared_block` (in `tests/integration/simulation_view/test_simulation_view_readouts.py`) now shows that a dropped branch's readings leave the trunk's readout panels. Nothing yet shows that the rest of what `_place_run` puts in `_RunSlots.placed` leaves: the branch's transport row, its notice and its control record. `test_resetting_the_trunk_ends_the_comparison` (now in `test_simulation_view_comparison.py`) still asserts nothing about them. The brief's "eight widgets" and "splitter sections" describe the layout before the Areas of #1592. The branch's setting controls now live in the parameter-controls View, outside `_RunSlots`.

**Reclassified 2026-11-28.** From `test` at P2 to `defect, safety, test` at P1, under `PL-W0WC`'s rule that a known gap in expected test coverage is a defect. `CLAUDE.md`'s safety-critical standard counts stale state on screen as a safety failure, and no test checks that a dropped comparison run's transport row, notice and control record leave the dashboard. Its readings are checked, as the paragraph of 2026-11-22 says. If the rest stayed, a user could read a dropped run's settings and notices as current. It joined v0.7.0's frozen list on 2026-11-28 and is not deferred, because only a test that reads the dashboard can show that the hazard is not live (`ROADMAP.md`).

**Checked 2026-11-28.** Still applies at `54657c6e`. `SimulationView._remove_run` still stops the run's timers, disconnects it, and deletes each placed panel and the run's view, and neither `test_resetting_the_trunk_ends_the_comparison` in `tests/integration/simulation_view/test_simulation_view_comparison.py` nor `test_dropping_a_branch_takes_its_values_out_of_the_shared_block` in `test_simulation_view_readouts.py` asserts anything about the dropped run's transport row, notice or control record.

**Done 2026-11-28.** `test_resetting_the_trunk_takes_every_widget_the_branch_placed_off_the_dashboard`, in `tests/integration/simulation_view/test_simulation_view_comparison.py`, takes a fork and resets the trunk. It compares every layout of the dashboard before the fork, after it, and after the Reset.

1. Outside the Areas, the fork changes eleven layouts: the transport, readout and record columns, the column the run's notice goes in, and each of the seven readout panels. The eleven widgets it adds there are exactly the ones `_RunSlots.placed` lists for removal.
2. After the Reset, those eleven layouts hold what they held before the fork. Each of the eleven widgets has been deleted, and so has the branch's `RunView`.
3. Inside the Areas, the fork built the branch's dials in the parameter controls View, its schematic, its accounting panel, its cost panel and its labels, and the test checks that the first four are among them. After the Reset, each of these widgets has been deleted. The one widget the fork added there that survives is a too-small notice. The fork made the Area that holds the Parameters View build it, and it was hidden again by the time the test read the layouts. An Area builds that notice the first time it is too small for its View and keeps it, hidden, while the View fits (`AreaFrame.show_too_small`). So the Area keeps it after the Reset, still hidden.
4. No visible text names the dropped run.

The hazard is not live, because the test passes on the code as it is. It fails when either of two faults is put into `src/anesthesia_sim/app/simulation_view.py` by a scratch script, which restores the file afterwards:

- With `_remove_run` leaving the first widget it was given in place, the test fails where it compares the eleven layouts with their state before the fork.
- With `_place_run` leaving its last widget off the list for removal, the test fails: "the dashboard did not list for removal every widget it placed for the branch".

Both faults also fail a test written for another purpose. `test_a_run_refused_for_a_missing_unconditional_value_leaves_no_widgets` catches the first, through the path that removes a refused run. `test_dropping_a_branch_takes_its_values_out_of_the_shared_block` catches the second, because the widget left off is the last reading in the trunk's panels, which that test counts. Neither of those tests reads the transport row, the notice or the control record of a dropped branch, and neither reads the Areas.

Documents checked against the change: `docs/INTERFACE.md` § "Discarding a run, and the questions that guard it", which says that the trunk's Reset discards every branch, `docs/ARCHITECTURE.md`'s paragraph "One comparison at a time, and Reset is the way out", which says that resetting the trunk takes every branch off the dashboard, and `docs/VERIFICATION.md`. None needed a change.
