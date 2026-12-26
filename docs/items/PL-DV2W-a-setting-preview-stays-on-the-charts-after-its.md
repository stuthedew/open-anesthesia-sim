---
id: PL-DV2W
title: A setting preview stays on the charts after its drag has ended, when the Workspace or View changes during the drag
priority: P1
effort: M
status: ready
classes: defect, safety
feature: implicit-state-machines
touches: src/anesthesia_sim/app/run_view.py, src/anesthesia_sim/app/run_surfaces.py, src/anesthesia_sim/app/views.py, src/anesthesia_sim/app/simulation_view.py, src/anesthesia_sim/app/qt_widgets.py, src/anesthesia_sim/app/area_layout.py, docs/INTERFACE.md, tests/integration/simulation_view
added: 2026-12-26
payoff: a user never sees a predicted curve for a setting that nobody is choosing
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
