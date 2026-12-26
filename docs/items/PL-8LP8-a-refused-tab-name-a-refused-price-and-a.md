---
id: PL-8LP8
title: A refused tab name, a refused price and a waiting scroll position outlast or lose what they belong to
priority: P3
effort: M
status: ready
classes: defect
feature: implicit-state-machines
touches: src/anesthesia_sim/app/workspace_tabs.py, src/anesthesia_sim/app/qt_agent_price.py, tests/integration/test_workspace_tabs.py
deferred-from: v0.8.0 - found on 2026-12-26 by the search for implicit state machines; not safety or science, and connected to no entry on this gate's list, so it does not refill the gate
added: 2026-12-26
payoff: tab names and prices no longer show a refusal that is over, and renaming a tab loses no click
---

**Problem.** A refused tab name, a refused price and a waiting scroll position outlast or lose what they belong to

**What happens.** These are five small faults of one kind.

1. The message that refuses a taken tab name stays on screen after the user switches Workspace.
2. While a tab is being renamed, one click on a tab to its right does nothing, because closing the editor moves that tab before the button is released.
3. A right-click in the name editor closes it, so its menu cannot be used.
4. A price form that refused "12,5" keeps that message after another copy of the form has set 125 and this one shows 125.
5. A View hidden because its pinned run is not open comes back at its top, not where it was scrolled to, when the layout was changed twice meanwhile.

**Cause.** Each keeps a flag or a message whose end depends on an event that does not always come.

**Why it matters.** Each is a nuisance. None shows a wrong simulated value.

**Decided 2026-12-26, one by one.**

1. **The refused tab name: fix.** Clear the message when the current Workspace changes.
2. **The lost click during a rename: fix.** Let the editor keep its place until the mouse button is released. `AfterMouseRelease` in `qt_widgets.py` already does that for another control.
3. **The right-click that closes the editor: fix.** The editor's own menu takes the focus, so losing the focus to a popup must not end the rename (`Qt.FocusReason.PopupFocusReason`).
4. **The price form's message: fix.** Clear it when the price in force changes, because the text it refused is no longer in the form.
5. **The lost scroll position: leave it.** It needs a pinned run that is not open and two layout changes while it is hidden, and it costs one scroll. A fix would keep a position for a View that may never come back.

**Done when.** Faults 1 to 4 are fixed, each with a test that fails before the fix. Fault 5 stays as it is, for the reason above.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), with the real dashboard on Qt's offscreen platform under the Fusion style. It was not tried on a Mac.
