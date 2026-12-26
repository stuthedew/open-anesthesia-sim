---
id: PL-DV2W
title: A setting preview stays on the charts after its drag has ended, when the Workspace or View changes during the drag
priority: P1
effort: M
status: done
classes: defect, safety
feature: implicit-state-machines
milestone: v0.7.7
touches: src/anesthesia_sim/app/run_view.py, src/anesthesia_sim/app/run_surfaces.py, src/anesthesia_sim/app/views.py, src/anesthesia_sim/app/view_contract.py, src/anesthesia_sim/app/simulation_view.py, src/anesthesia_sim/app/qt_widgets.py, src/anesthesia_sim/app/area_layout.py, docs/INTERFACE.md, tests/integration
added: 2026-12-26
closed: 2026-12-26
pr: 2466
payoff: a user never sees a predicted curve for a setting that nobody is choosing
tests: tests/integration/simulation_view/test_simulation_view_controls.py::test_a_thumb_held_when_the_areas_are_replaced_is_let_go_and_leaves_no_preview, tests/integration/simulation_view/test_simulation_view_controls.py::test_letting_go_of_one_dial_keeps_the_preview_of_the_value_typed_for_another, tests/integration/simulation_view/test_simulation_view_controls.py::test_a_typed_value_that_ends_gives_the_charts_back_to_the_handle_still_held, tests/integration/simulation_view/test_simulation_view_refusals.py::test_a_refused_preview_s_notice_ends_only_with_the_dial_it_names, tests/integration/test_workspace_tabs.py::test_a_dial_held_on_a_pinned_branch_that_is_dropped_leaves_the_case_running, tests/integration/test_workspace_tabs.py::test_a_border_keeps_its_line_when_the_workspace_becomes_an_unchanged_copy, tests/integration/simulation_view/test_simulation_view_controls.py::test_a_thumb_held_in_a_second_controls_view_on_a_second_run_is_let_go, tests/integration/simulation_view/test_simulation_view_refusals.py::test_a_preview_shown_again_on_changed_data_is_refused_and_stops_no_run, tests/integration/simulation_view/test_simulation_view_refusals.py::test_a_preview_held_while_another_dial_is_set_on_changed_data_stops_no_run
---

**Problem.** A setting preview stays on the charts after its drag has ended, when the Workspace or View changes during the drag

**What happens.** Drag the fresh gas flow handle to 7.8 L/min and press Ctrl+Page Down before letting go. The charts keep drawing "Preview: Fresh gas flow 7.8 L/min, not applied" while the flow in force is 4.0 L/min. The preview stays while the run plays, while other settings are changed with the arrow keys, and after going back to the first Workspace. Dragging or pressing any setting's handle clears it, and so does Reset. Choosing another View for the Area that holds the sliders does the same as the Workspace switch.

**Cause.** `RunView._preview` holds the preview, and only the slider that started it says when it ends (`preview_ended`). The switch deletes that slider in the middle of the drag, so nothing ends the preview.

**The same cause, smaller.** The two dials of one run share the one preview. With the flow handle held, typing 8 in the cardiac output box replaces the flow's preview. Letting go of the flow handle then removes the cardiac output preview while its box still shows 8.

**Why it matters.** The dotted curve predicts a future for a setting that nobody is choosing. `docs/INTERFACE.md`, "A preview of an unapplied setting", says that the preview exists only while the handle is held. The label still says "not applied", and the value applied is right.

**Design, 2026-12-26.** The preview is a value that belongs to one gesture, so it must end when the gesture ends, whatever ends it. Myers (1990, "A New Model for Handling Input", ACM Transactions on Information Systems 8(3):289-320, read in full) describes every direct manipulation as one small state machine that owns its interim feedback. The program can abort it at any time, and an abort restores what was there before (sections 6.1.1 and 6.1.2, Figure 13). W3C Pointer Events 3 (https://www.w3.org/TR/pointerevents3/, section 9.5) has the browser end the capture when the element that holds the pointer is removed from the page. `PL-HPD0` already decided that a gesture whose target is taken away applies nothing.

1. **The preview names its control.** `ParameterSlider.preview_ended` reaches `RunView` through `run_surfaces.py`, `views.py` and `simulation_view.py` without saying which dial it is about. Pass the `ControlInput` along the whole route, as `preview_requested` already does. `RunView.end_preview` drops the preview, or the notice of a refused one, only when it belongs to that control.
2. **A held handle is let go before the Areas are replaced.** `AreaLayout` has three routes that replace what it draws: `load`, `_apply` and `set_model`. Give them one shared first step that runs before `_model` is written, and that says the Areas are about to change. On it, the dashboard cancels every held handle in the dials that are drawn, and drops the preview each had shown. Nothing is applied. `PL-P9SG` uses the same step to end the layout's own drag.
3. **Do not end it from the dial's hide event.** This was tried on 2026-12-26 by patching the classes in a script. Hiding happens in the middle of the rebuild, the end of the preview draws a frame, and the frame asks for an Area that is not placed yet. A change of View then stopped every run with `KeyError: 2`. Leaving the frame to the next tick failed in the same way. With step 2 in place of it, a Workspace switch and a View change both left no preview and no failure.
4. **Leave the box for typing as it is.** It already ends when the focus leaves it. In the same trial, a typed 7.8 L/min was applied by a Workspace switch, as a click outside the box applies it.

**Build order.** First of the three slider items. `PL-0VY7` and `PL-QYCN` follow it in the same files. Build `PL-P9SG` before or with it, because step 2 is shared.

**Done when.** A preview ends only for the control that made it, and tests hold a handle with the mouse through a Workspace switch, through a View change and while another dial's box is typed in. Each finds no preview left on any chart, no failed run, the setting in force unchanged and, in the last, the other dial's preview still drawn.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), with the real dashboard on Qt's offscreen platform under the Fusion style. It was not tried on a Mac.

**Built 2026-12-26.** As designed, in these steps:

1. `preview_ended` carries its `ControlInput` from `ParameterControls` through `ViewRequests.preview_end` to `RunView.end_preview`, which drops the preview, or the notice of a refused one, only for that control. The notice is now a `_RefusedPreview`, held under its control as a preview is.
2. `AreaLayout.end_gestures` is the shared first step. It replaces `end_drag` and `_end_drag_and_resize`, which `PL-P9SG` added, and emits `gestures_ended` while the Areas are still whole. `load`, `_apply`, `set_model` and `SimulationView._change_workspaces` call it first. On the signal, the dashboard calls `ParameterSlider.let_go` for every dial that is drawn, which applies nothing and ends a preview that the handle had started.
3. The box for typing is left as it was.

**Changed after the blind review, which found four problems.** Three were real and are fixed.

1. One preview for each control, where the design kept one for the run. With one, moving the held flow handle after typing a cardiac output replaced the typed value's preview, and the release then left the box holding 8 with no preview. `RunView._previews` holds each control's preview, and the charts draw the newest. When it ends, they draw the other again.
2. A Workspace pinned to a branch keeps the branch's dials after a Reset has dropped the branch. Letting go of one of them asked for a change to a run that was gone, which halted the trunk. `SimulationView._handle_case_restarted` now cancels every hold on a dropped run's dials.
3. A switch to an unchanged copy of the Workspace keeps the drawn Areas and the focus, but the line that marks the focused border went out. `end_gestures` now ends that border's resize and leaves its line lit.

The fourth asked for a banner when a change of the Areas lets go of a handle, because the user may believe that the value was applied. It is declined. `PL-HPD0` settled that a gesture whose target is taken away applies nothing, and the handle goes back to the setting in force and the preview disappears at that moment. A start-over behaves in the same way and shows no banner.

**Changed after two adversarial reviews.** Two agents at `xhigh` tried to break the fix by driving the app, each without the other's findings or the build's conclusions. Neither found a wrong value or a preview left behind by a change of the Areas. What they did find:

1. A preview that is shown again was not checked again. If a data file had changed since the drag began, building that preview in the frame raised `PreviewOfAnotherCase`, which halted every run. `main` could already do this when an arrow key set another dial during a drag. `RunView._recheck_shown_preview` now checks the shown preview before each frame, and the banner states the refusal.
2. The tests held only the flow dial of the first run in the first setting controls View. One now holds another dial of a second run in a second View.
3. Two docstrings and one sentence of `docs/INTERFACE.md` said more than the code does: that a preview's end always follows an applied value, and that any change of the Areas lets go of a handle. Moving a border does not. All three are corrected.
4. Two faults that `main` also has are left to `PL-0VY7`, whose hold value covers them: a press held on the track of a dial whose branch is dropped, and a question or menu opened with the keyboard during a hold, which takes the button's release. Each is recorded there.
5. Two Views that show the same dial share its one preview. That is `PL-KNS1`, filed for its own decision.

**Shown to fail without the fix.** The new tests were run with `src/` as it is on `main` at `4ea1ad56`: `uv run pytest -q tests/integration/simulation_view/test_simulation_view_controls.py tests/integration/simulation_view/test_simulation_view_refusals.py -k "held_when_the_areas or letting_go_of_one_dial or ends_only_with_the_dial"`. All 6 failed. The four that replace the Areas under a held handle found the flow's preview, "Preview: Fresh gas flow 8.8 L/min, not applied", still drawn. The one that types in another dial's box found no cardiac output preview.

The tests added after the blind review were run with `src/` as it was when the review read it. All four failed: `test_letting_go_of_one_dial_keeps_the_preview_of_the_value_typed_for_another`, with its new second move, and `test_a_typed_value_that_ends_gives_the_charts_back_to_the_handle_still_held` found no preview, `test_a_dial_held_on_a_pinned_branch_that_is_dropped_leaves_the_case_running` found the trunk halted with "a View asked for a change to Run 2, which this dashboard does not hold", and `test_a_border_keeps_its_line_when_the_workspace_becomes_an_unchanged_copy` found the line out.

The tests added after the adversarial reviews were run with `src/` at `f805abb4`, which those reviews read. The three cases of `test_a_preview_shown_again_on_changed_data_is_refused_and_stops_no_run`, and `test_a_preview_held_while_another_dial_is_set_on_changed_data_stops_no_run`, all found the run halted. `test_a_thumb_held_in_a_second_controls_view_on_a_second_run_is_let_go` passed there, because it closes a gap in the tests and not in the code.

**Effort.** The build ran at `high`, because the thread was started at that level. The blind review and the adversarial reviews ran at `xhigh`.

**Documents checked.** `docs/INTERFACE.md` § "A preview of an unapplied setting" now says that a change of the Areas lets go of the handle, and that a handle ends only its own control's preview. `docs/VERIFICATION.md`'s hazard table, `docs/ARCHITECTURE.md`, `docs/interface-provenance.md` and `ROADMAP.md`, at each line that `tools/doc_check.py candidates` listed for the branch, needed no change.
