---
id: PL-DV2W
title: A setting preview stays on the charts after its drag has ended, when the Workspace or View changes during the drag
status: untriaged
feature: implicit-state-machines
touches: src/anesthesia_sim/app/run_view.py, src/anesthesia_sim/app/views.py, src/anesthesia_sim/app/qt_widgets.py, tests/integration/simulation_view
added: 2026-12-26
---

**Problem.** A setting preview stays on the charts after its drag has ended, when the Workspace or View changes during the drag

**What happens.** Drag the fresh gas flow handle to 7.8 L/min and press Ctrl+Page Down before letting go. The charts keep drawing "Preview: Fresh gas flow 7.8 L/min, not applied" while the flow in force is 4.0 L/min. The preview stays while the run plays, while other settings are changed with the arrow keys, and after going back to the first Workspace. Dragging or pressing any setting's handle clears it, and so does Reset. Choosing another View for the Area that holds the sliders does the same as the Workspace switch.

**Cause.** `RunView._preview` holds the preview, and only the slider that started it says when it ends (`preview_ended`). The switch deletes that slider in the middle of the drag, so nothing ends the preview.

**The same cause, smaller.** The two dials of one run share the one preview. With the flow handle held, typing 8 in the cardiac output box replaces the flow's preview. Letting go of the flow handle then removes the cardiac output preview while its box still shows 8.

**Why it matters.** The dotted curve predicts a future for a setting that nobody is choosing. `docs/INTERFACE.md`, "A preview of an unapplied setting", says that the preview exists only while the handle is held. The label still says "not applied", and the value applied is right.

**Done when.** The preview ends when the slider that made it is released, hidden or deleted, one slider's preview cannot end another's, and tests hold a handle through a Workspace switch and through a View change.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), with the real dashboard on Qt's offscreen platform under the Fusion style. It was not tried on a Mac.
