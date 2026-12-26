---
id: PL-MWKD
title: A Workspace file that gives one Workspace two windows loads as valid, then stops every run when that Workspace is opened
status: untriaged
feature: implicit-state-machines
touches: src/anesthesia_sim/layout/store.py, src/anesthesia_sim/app/area_layout.py, src/anesthesia_sim/app/simulation_view.py, tests/unit/test_layout_store.py
added: 2026-12-26
---

**Problem.** A Workspace file that gives one Workspace two windows loads as valid, then stops every run when that Workspace is opened

**What happens.** This version of the app draws one window. A file edited by hand to give Induction two windows loads without a notice. A click on Induction's tab then halts every run with a failure. The Workspaces now say that Induction is open while Default's Areas are still drawn, and "Save as default" writes Default's layout under Induction's name. If the Workspace with two windows is the active one, the app does not open.

**Cause.** The number of windows is checked when a layout is drawn and not when the file is read. `SimulationView._change_workspaces` changes which Workspace is current before the drawing can refuse it.

**Why it matters.** The user loses the running case and then the saved layout. It takes a file edited by hand, or one from a later version that keeps the same format number.

**Done when.** A file with a layout this version cannot draw is refused when it is read, as other invalid files are, and a layout that cannot be drawn leaves the current Workspace as it was. A test covers both.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), with the real dashboard on Qt's offscreen platform under the Fusion style. It was not tried on a Mac.
