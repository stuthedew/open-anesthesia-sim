---
id: PL-8LP8
title: A refused tab name, a refused price and a waiting scroll position outlast or lose what they belong to
status: untriaged
feature: implicit-state-machines
touches: src/anesthesia_sim/app/workspace_tabs.py, src/anesthesia_sim/app/qt_agent_price.py, src/anesthesia_sim/app/area_layout.py, tests/integration/test_workspace_tabs.py, tests/integration/test_agent_cost_view.py
added: 2026-12-26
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

**Done when.** Each of the five is fixed or judged not worth fixing, with a test for each fix.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), with the real dashboard on Qt's offscreen platform under the Fusion style. It was not tried on a Mac.
