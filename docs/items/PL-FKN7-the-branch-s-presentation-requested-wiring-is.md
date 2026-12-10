---
id: PL-FKN7
title: The branch's presentation_requested wiring is untested: every branch test reads the controller, none reads the display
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
payoff: puts the only path a run's state reaches the display by under test, so a branch that freezes on screen while its controller advances is caught
tests: tests/integration/simulation_view/test_simulation_view_comparison.py::test_a_branch_paused_after_it_ran_is_drawn_at_its_new_instant_at_once, tests/integration/simulation_view/test_simulation_view_comparison.py::test_a_key_press_on_a_branchs_dial_draws_its_control_mark_at_once, tests/integration/simulation_view/test_simulation_view_comparison.py::test_a_dropped_branch_can_no_longer_make_the_dashboard_draw
---

**Problem.** The branch's presentation_requested wiring is untested: every branch test reads the controller, none reads the display

**Found 2026-09-20** by the adversarial review of `#784`, and upheld against
refutation. `PL-VKJW` is what made two runs reachable from a shipped entry
point for the first time, so this is that change's to answer rather than a
pre-existing gap.

**Why it matters.** `RunView.presentation_requested` is the one path by which a
run's own state changes reach the display: `run_view.py` emits it from six
places, `SimulationView._place_run` connects it to `self.present`, and
`_remove_run` disconnects it. `grep -rc presentation_requested tests/` returns
nothing - the symbol does not occur anywhere under `tests/` - so every one of
those seven edges is unheld.

The consequence is specific to a branch rather than general. A run the dashboard
was built over gets its redraws through the construction path as well, so a
broken connection there would surface elsewhere; a branch placed an hour later
has only `_place_run`'s connect. A branch whose signal never reached `present`
would sit visibly frozen while its controller advanced correctly, and every
existing branch test - which reads `view.runs[n].controller` and
`view.runs[n].snapshot()` - would pass.

**Verified 2026-09-20**: `grep -rn presentation_requested src/anesthesia_sim/app`
gives eight occurrences across `run_view.py` and `simulation_view.py`;
`grep -rn presentation_requested tests/` gives none.

**Done when.** A test drives a run's `presentation_requested` and shows it
reaching `SimulationView.present`, and the disconnect in `_remove_run` is held
too - so a removed run's signal cannot write on widgets that have been deleted.

**Checked 2026-11-22** against `d4e8200`: still applies. `SimulationView._place_run` still connects `presentation_requested` (`src/anesthesia_sim/app/simulation_view.py` line 860), and the run's removal still disconnects it (line 1115). `run_view.py` emits the signal from eight places. `grep -rn presentation_requested tests/` still finds nothing.

**Reclassified 2026-11-28.** From `test` at P2 to `defect, safety, test` at P1, under `PL-W0WC`'s rule that a known gap in expected test coverage is a defect. `CLAUDE.md`'s safety-critical standard asks for a test of the path from a calculation to the displayed value, and no test follows a compared run's change to the screen. If that path broke, a user could read a stale value for a run that has changed. It joined v0.7.0's frozen list on 2026-11-28 and is not deferred, because only a test that reads the display can show that the hazard is not live (`ROADMAP.md`).

**Checked 2026-11-28.** Still applies at `54657c6e`. `presentation_requested` occurs nowhere under `tests/`. `src/anesthesia_sim/app/run_view.py` now emits it from ten places, up from the six this brief counts, and `SimulationView` still connects it in `_place_run` and disconnects it in `_remove_run`.

**Done 2026-11-28.** Three tests in `tests/integration/simulation_view/test_simulation_view_comparison.py` follow a compared run's requests for a frame to the screen.

1. `test_a_branch_paused_after_it_ran_is_drawn_at_its_new_instant_at_once` plays a branch for ten steps and presses its Pause. The press draws one frame. That frame draws the branch's curve to 70 s, and the branch's readouts match those of a run built directly and played to 70 s.
2. `test_a_key_press_on_a_branchs_dial_draws_its_control_mark_at_once` steps the branch's fresh gas flow dial with a key press. The press draws one frame, which marks the change on the branch's curve at 70 s and not on the trunk's.
3. `test_a_dropped_branch_can_no_longer_make_the_dashboard_draw` drops a branch with the trunk's Reset, then fires both of its signals before Qt deletes it. No frame is drawn and none is left owed.

The hazard is not live, because all three pass on the code as it is. Each test fails when the fault it guards is put into `src/anesthesia_sim/app/simulation_view.py` by a scratch script, which restores the file afterwards:

- With `presentation_requested` connected for the first run only, the Pause test fails: "the branch's Pause drew no frame".
- With `input_presentation_requested` connected for the first run only, the key-press test fails: "the step of the branch's dial drew no frame".
- With the two disconnects in `_remove_run` deleted, the dropped-branch test fails: "the dropped branch made the dashboard draw".

The same faults were run against the rest of `tests/integration/simulation_view/`. Tests written for other purposes already failed under the first two: `test_hidden_notice_banners_take_no_height[two runs]` under the first, and `test_only_the_compared_run_whose_thumb_is_held_previews_and_its_label_names_it` under the second. No test failed without the disconnects, so before this item nothing held them.

**Two consequences in the brief are narrower than it says.** A branch whose signal never reached `present` would not stay frozen. With `presentation_requested` connected for the first run only, the Pause press drew nothing and the chart still ended at 60 s, and the next call of the render tick drew the branch at 70 s. Since `PL-X7D5` (#1483) the render tick draws whenever a run's record differs from the one its view last wrote (`RunView.owes_a_frame`), and it fires every 0.2 s (`RENDER_INTERVAL_S`). So the connection is what draws a discrete action at the press, as `PL-R2YM` requires, rather than what keeps a branch from freezing. The disconnect does not stop a write on a deleted widget. `present` draws from the dashboard's run set, which no longer holds the dropped branch. What the disconnect stops is a run that has left the dashboard making it draw.

Documents checked against the change: `docs/INTERFACE.md` § "Discarding a run, and the questions that guard it", `docs/ARCHITECTURE.md`'s account of how a frame is drawn and how a halt draws the Views, and `docs/VERIFICATION.md`. None names this wiring or needed a change.
