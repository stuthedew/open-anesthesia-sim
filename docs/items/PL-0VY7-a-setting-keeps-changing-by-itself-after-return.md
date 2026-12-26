---
id: PL-0VY7
title: A setting keeps changing by itself after Return is pressed during a press on a slider's track
priority: P1
effort: L
status: ready
classes: defect, safety
feature: implicit-state-machines
touches: src/anesthesia_sim/app/qt_widgets.py, docs/INTERFACE.md, tests/integration/test_qt_widgets.py, tests/integration/simulation_view
added: 2026-12-26
payoff: a drug or flow setting changes only while the user is changing it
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
