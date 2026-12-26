---
id: PL-DMLZ
title: Pressing Save as default twice with nothing changed loses the default saved before it
priority: P2
effort: S
status: ready
classes: defect
feature: implicit-state-machines
touches: src/anesthesia_sim/layout/store.py, tests/unit/test_layout_store.py, docs/ARCHITECTURE.md
deferred-from: v0.8.0 - found on 2026-12-26 by the reviews of PL-ZHY6 and PL-MTBY; not safety or science, and connected to no entry on this gate's list, so it does not refill the gate
added: 2026-12-26
filed-pr: 2498
payoff: saving the same Workspaces twice keeps the default saved before them
---

**Problem.** Pressing "Save as default" twice with nothing changed loses the default saved before it.

**What happens.** Each save first copies the current Workspace file to `workspaces.json.previous`. The second save has nothing new to write, but it still makes the copy. Both files then hold the same layouts, and the default from before the first save is gone.

**Why it matters.** The previous file is what the next launch shows when the current file is damaged or missing, and it is the user's only way back to the layouts they had before. No simulated value is in the file.

**Design, 2026-12-26: a small fix.** `WorkspaceStore.save` in `src/anesthesia_sim/layout/store.py` makes the copy only when the current file differs from what is being saved. The same comparison already decides that such a save is not refused (`PL-MTBY`).

**Done when.** Two saves with nothing changed between them leave `workspaces.json.previous` holding the default from before the first, and a test in `tests/unit/test_layout_store.py` checks it.

**How it was found.** The independent reviews of `PL-ZHY6` and `PL-MTBY` on 2026-12-26. The fault is older than both.

**Generator check.** One instance. The preferences file keeps no previous version, so no other store can lose one this way.
