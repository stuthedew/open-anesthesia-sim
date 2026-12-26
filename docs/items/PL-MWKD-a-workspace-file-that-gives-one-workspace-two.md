---
id: PL-MWKD
title: A Workspace file that gives one Workspace two windows loads as valid, then stops every run when that Workspace is opened
priority: P2
effort: S
status: ready
classes: defect
feature: implicit-state-machines
touches: src/anesthesia_sim/layout/serialization.py, src/anesthesia_sim/layout/store.py, src/anesthesia_sim/app/area_layout.py, src/anesthesia_sim/app/simulation_view.py, tests/unit, tests/integration/test_layout_adapter.py
deferred-from: v0.8.0 - found on 2026-12-26 by the search for implicit state machines; not safety or science, and connected to no entry on this gate's list, so it does not refill the gate
added: 2026-12-26
payoff: a Workspace file that cannot be drawn is refused with a notice and stops no run
---

**Problem.** A Workspace file that gives one Workspace two windows loads as valid, then stops every run when that Workspace is opened

**What happens.** This version of the app draws one window. A file edited by hand to give Induction two windows loads without a notice. A click on Induction's tab then halts every run with a failure. The Workspaces now say that Induction is open while Default's Areas are still drawn, and "Save as default" writes Default's layout under Induction's name. If the Workspace with two windows is the active one, the app does not open.

**Cause.** The number of windows is checked when a layout is drawn and not when the file is read. `SimulationView._change_workspaces` changes which Workspace is current before the drawing can refuse it.

**Why it matters.** The user loses the running case and then the saved layout. It takes a file edited by hand, or one from a later version that keeps the same format number.

**Design, 2026-12-26: refuse the file where it is read.** `.claude/rules/core-domain.md` names the pattern this repository uses, "Parse, don't validate": check once, at the way in. The rule that this version draws one window lives in `area_layout._drawable`, which runs only when a layout is drawn.

1. **Move the rule to `layout/`**, beside the format reader, and have the reader refuse a layout with more than one window. The file is then set aside with a notice, as any invalid file is. `AreaLayout` calls the same function, so there is one copy. The day a second window is built, the rule goes from one place.
2. **`SimulationView._change_workspaces` draws the new layout first and then keeps the new set.** A layout that cannot be drawn then leaves the current Workspace as it was. That is the order in `PL-SZ8Y`, for the same reason.

**Done when.** A file with a layout this version cannot draw is refused when it is read, as other invalid files are, and a layout that cannot be drawn leaves the current Workspace as it was. A test covers both.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), with the real dashboard on Qt's offscreen platform under the Fusion style. It was not tried on a Mac.
