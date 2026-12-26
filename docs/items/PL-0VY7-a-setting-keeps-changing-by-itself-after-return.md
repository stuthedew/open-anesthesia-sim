---
id: PL-0VY7
title: A setting keeps changing by itself after Return is pressed during a press on a slider's track
priority: P1
effort: L
status: done
classes: defect, safety
feature: implicit-state-machines
milestone: v0.7.7
touches: src/anesthesia_sim/app/qt_widgets.py, docs/INTERFACE.md, tests/integration/test_qt_widgets.py, tests/integration/test_workspace_tabs.py, tests/integration/simulation_view
added: 2026-12-26
closed: 2026-12-26
pr: 2479
payoff: a drug or flow setting changes only while the user is changing it
tests: tests/integration/test_qt_widgets.py::test_return_during_a_press_on_the_track_opens_no_box_and_the_steps_end_at_the_release, tests/integration/test_qt_widgets.py::test_a_press_on_the_track_that_the_program_interrupts_takes_no_more_steps, tests/integration/test_qt_widgets.py::test_the_steps_end_with_the_button_that_began_them_while_another_is_down, tests/integration/test_qt_widgets.py::test_a_press_that_follows_a_lost_release_ends_the_earlier_preview, tests/integration/test_qt_widgets.py::test_a_right_drag_after_a_lost_release_sets_nothing, tests/integration/test_qt_widgets.py::test_a_press_whose_first_step_cancels_the_hold_repeats_nothing, tests/integration/test_qt_widgets.py::test_return_opens_the_box_after_a_handle_the_program_held_is_let_go, tests/integration/simulation_view/test_simulation_view_controls.py::test_a_press_held_on_the_track_when_the_run_starts_over_sets_nothing_on_the_new_run, tests/integration/simulation_view/test_simulation_view_controls.py::test_a_slider_whose_release_went_to_a_question_or_a_menu_is_let_go, tests/integration/test_workspace_tabs.py::test_a_press_held_on_a_dropped_branch_s_dial_stops_stepping_and_leaves_the_case_running
---

**Problem.** A setting keeps changing by itself after Return is pressed during a press on a slider's track

**What happens.** Press the track of a setting slider, not its handle, and hold the button. Press Return, let go of the button, then press Escape. The setting goes on climbing with no button down. In the run, the vaporizer went from 1.80% to 2.99% in 9 s. After a press at the far right end it was still climbing at 7.13%, 33 s after Reset. Each step is applied to the run.

**Cause.** `ParameterSlider.open_entry` refuses to open the box for typing only while `isSliderDown()` is true, which is while the handle is held. Under Fusion, a held track press moves the setting on a repeating timer and leaves `isSliderDown()` false. So the box opens and hides the slider, Qt never gives the hidden slider the button's release, and the timer runs on.

**Why it matters.** The run's drug or flow setting changes although nobody is asking for it. The value shown is the true one, so no number is wrong, but the simulated case is no longer the one the user set.

**Related.** `PL-HPD0` ended a held handle at a Reset and left a held track press as it was. `test_return_while_the_handle_is_held_opens_no_box` covers only the handle.

**Limits.** On macOS a click on the track is expected to take hold of the handle, so `open_entry` would refuse. That comes from reading the code.

**Design, 2026-12-26: rebuild the slider's and the box's flags as two named values.** This is the machine most worth rebuilding in the search under `PL-Q370`. Three faults come from it (this item, `PL-DV2W` and `PL-QYCN`), and eleven commits have changed it, most of them to fix a fault. Chatzigeorgiou and Manakos (2013, doi:10.1007/s11334-013-0205-z, read in full) rank code of this kind as urgent when it has changed before, and found that it rarely goes away by itself. React's guide "Choosing the State Structure" (https://react.dev/learn/choosing-the-state-structure) gives the shape: replace booleans that can contradict each other with one variable that names the state. Prechelt and others (2001, IEEE Transactions on Software Engineering 27(12):1134-1144, read in full) found that 13 of 15 professionals adding a function to a program built from flags and if-sequences made errors, and none did with a structured version. On another task in that program the structured version led to more errors, and in other programs it was slower to change where its flexibility was not needed. So use plain named values here, and no class for each state.

1. **The slider holds one value, its hold.** It is none, a hold on the track, a hold on the handle (with where the pointer took it, and whether it has shown a preview), or a canceled hold. It replaces `_grab_offset`, `_hold_cancelled` and `ParameterSlider._previewing`. A press writes it once, from what Qt did with the press, and the release clears it. After the press, code asks this value and not `isSliderDown()`, which is false while the track is held.
2. **The card holds one value, its open box, or none.** It carries whether the user has typed, the step it previews, and the nearest steps to offer. It replaces `_entry_open`, `_entry_edited`, `_entry_preview` and `_nearest_positions`. Closing the box drops all of them together, which is `PL-QYCN`'s fix.
3. **The box opens only when the slider has no hold.** `open_entry` returns while there is one of any kind. So Return during a press on the track does nothing, as Return during a hold on the handle already does (`PL-M3H5`: the press is the one input). Tried on 2026-12-26 by patching the classes in a script: the flow stayed at 4.1 L/min after the release, where it climbed to 6.4 L/min in 1.5 s without the patch.
4. **A start-over ends a hold on the track too.** `cancel_hold` returns early unless the handle is held, so a track press goes on stepping the new run. Letting go of any hold makes the rule one sentence. Qt's repeat is stopped with `setRepeatAction(SliderNoAction)`. This replaces the case that `PL-HPD0` left as it was.
5. **Leave these alone.** `_ignored_keys` and `_ignoring_swipe` outlive the gesture on purpose (`PL-M3H5`). `jumping` and `_releasing` are true only inside one call.

**Behaviour that must not change:** a drag previews while held and applies once on release (`PL-5B1N`, ratified by the owner), and the rules in `PL-57LD`, `PL-M3H5`, `PL-HPD0`, `PL-LS34`, `PL-KCQX`, `PL-YX5Q`, `PL-XMJ8`, `PL-69MQ` and `PL-C33C`. Their tests stay as they are and must pass unedited.

**Related.** `PL-Y1QS` asks for the cause behind the many faults filed against `qt_widgets.py`. This is one cause, so give that item what this build finds.

**Done when.** The slider's hold and the open box are each one named value, none of the seven replaced flags remains, and tests cover: Return during a track press opens no box and the setting stops at the release; a Reset and an agent change during a track press stop the stepping; and both routes in `PL-QYCN`. The existing tests of the slider, the box and the preview pass unedited.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), with the real dashboard on Qt's offscreen platform under the Fusion style. It was not tried on a Mac.

**Two more cases to cover, found 2026-12-26 by the adversarial reviews of `PL-DV2W`.** Both are on `main` too.

1. A press held on the track goes on stepping after a Reset has dropped the branch it belongs to, where the Workspace is pinned to that branch. The next step asks for a change to a run that is gone, which halts the trunk. `cancel_holds` reaches the dial, but `cancel_hold` ends a hold on the handle alone until step 4 is built.
2. A question or a menu opened with the keyboard during a hold takes the mouse button's release. The slider never gets it, so the handle stays held, and the preview stays on the charts after the question is closed.

**Built 2026-12-26.** As designed, with what the building added:

1. `_SettingSlider.hold` is `_TrackHold`, `_HandleHold`, `_CanceledHold` or None. It replaces `_grab_offset`, `_hold_cancelled` and `ParameterSlider._previewing`.
2. `ParameterSlider._open_entry` is an `_OpenEntry` or None. It replaces `_entry_open`, `_entry_edited`, `_entry_preview` and `_nearest_positions`, which closes `PL-QYCN`: each refusal writes the nearest steps again, and closing the box drops them.
3. The box opens only while the slider has no hold, and `cancel_hold` ends a hold on the track and Qt's repeat with it.
4. Both cases above are covered. While the pointer holds a slider, `_SettingSlider._check_the_hold` looks every 50 ms whether the button is still down and whether a menu or a question is open, and lets go if either says that the hold is over. The check is a timer because no event tells the slider: Qt sends no widget the release that it withholds from a window blocked by a question.

**Changed after the reviews, all at `xhigh`.** Two blind reviews and one adversarial review read the first version. Fixed:

1. The hold names the mouse button that began it, and ends with that button. The first version asked whether any button was down, so the steps went on while a second button was held. `main` did the same.
2. The slider is let go when a menu or a question opens. The first version waited for the button to come up, looked every 100 ms, and so could apply one or two more steps, or miss the release where another press followed at once.
3. A hold whose release was lost also ends for Qt's own slider, which keeps a record of the pressed handle. Without that, a later drag with the right button set a value with no preview.
4. A second press that comes before the slider has noticed the lost release ends the first hold's preview. The first version left it on the charts, which `main` did not.
5. A first step that cancels its own hold no longer starts Qt's repeat, and a handle that the program held is free at once when it is let go.
6. Two tests pressed the slider and not the window, so Qt recorded no button as down. They press the window now. A test covers a right click during a drag, which nothing protected before.

Not changed, with the reasons:

1. No banner says that a drag was dropped when a question took the pointer. `PL-DV2W` declined the same request: a gesture that is taken away applies nothing, and the handle and the preview go back at that moment.
2. An arrow key or a wheel notch during a press on the track still applies its step. The user asked for that step, and `PL-M3H5` covers a held handle alone.
3. A release that the window system never reports leaves the slider held until the next press on it, as before.

**Shown to fail without the fix.** Each new test was run with `src/` as `PL-DV2W` left it: `uv run pytest -q tests/integration/simulation_view/test_simulation_view_controls.py tests/integration/test_qt_widgets.py tests/integration/test_workspace_tabs.py`. Every one failed. The press held on the track at a Reset found the new run's flow changed, the one on a dropped branch's dial found the trunk halted, and the one with a second button down found 4.5 L/min where 4.1 was due. The tests that read `_SettingSlider.hold` failed because it did not exist. Five of the six tests added after the reviews also failed on the version that the reviews read. The sixth, the right click during a drag, passed there, because it closes a gap in the tests.

**Effort.** The build ran at `high`, because the thread was started at that level. The reviews ran at `xhigh`.

**Documents checked.** `docs/INTERFACE.md`'s paragraph on a click away from the handle, and the one that says where each rule is built, now state when the steps end. The other lines that `tools/doc_check.py candidates` listed, in `docs/ARCHITECTURE.md`, `docs/INTERFACE.md`, `ROADMAP.md` and `.claude/`, name the changed files only to say where a rule lives, and needed no change. `PL-Y1QS`, which asks for the cause behind the many faults in this file, has a dated paragraph on what this build found.
