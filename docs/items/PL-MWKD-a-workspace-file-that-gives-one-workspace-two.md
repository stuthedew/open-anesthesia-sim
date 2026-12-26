---
id: PL-MWKD
title: A Workspace file that gives one Workspace two windows loads as valid, then stops every run when that Workspace is opened
priority: P2
effort: S
status: done
classes: defect
feature: implicit-state-machines
touches: src/anesthesia_sim/layout/model.py, src/anesthesia_sim/layout/workspace.py, src/anesthesia_sim/app/area_layout.py, tests/unit/test_layout_store.py, tests/unit/test_layout_workspace.py, tests/integration/test_layout_adapter.py
deferred-from: v0.8.0 - found on 2026-12-26 by the search for implicit state machines; not safety or science, and connected to no entry on this gate's list, so it does not refill the gate
added: 2026-12-26
closed: 2026-12-26
pr: 2499
payoff: a Workspace file that cannot be drawn is refused with a notice and stops no run
tests: tests/unit/test_layout_store.py::test_a_file_that_gives_a_workspace_two_windows_is_set_aside_with_a_notice, tests/unit/test_layout_workspace.py::test_a_workspace_whose_layout_this_build_cannot_draw_is_refused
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

**Built, 2026-12-26, with one change to the design.** The rule is in the `Workspace` type (`layout/model.py`, `require_one_window`), and not only in the reader, so no Workspace that this version cannot draw can exist. Built at high effort, with the fixes after the review at xhigh. One independent review at xhigh effort.

**Design step 2 was not built, and review finding 2 asked for it again.** `AreaLayout.load` draws a frame before it returns, and that frame asks the kept set which runs the current Workspace shows. Drawn before the set is kept, the frame would show the runs that the old Workspace is pinned to. The only layout that `load` refuses before it changes anything is one with a second window, and the type now makes that impossible. A failure later in `load` leaves the Areas half changed, so neither order would leave the old Workspace whole.

**Review finding 1:** `require_one_window` now says that the version which removes the rule must raise the file's format number. Otherwise an older version would set a file with a second window aside as damaged.

**Documents checked.** `docs/ARCHITECTURE.md` and `ROADMAP.md`, at every line about windows. `ROADMAP.md` says that the file format can hold several windows and that nothing creates a second one, which is still true.
