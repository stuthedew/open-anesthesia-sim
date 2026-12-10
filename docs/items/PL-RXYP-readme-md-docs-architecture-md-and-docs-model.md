---
id: PL-RXYP
title: README.md, docs/ARCHITECTURE.md and docs/MODEL.md describe five things the interface no longer does: a bookmark editor window, one share bar for the whole run, a window that never scrolls at 1366 by 768 even with a branch open, the bookmarks placed in every shipped Workspace, and an exhausted total in the cost view
priority: P2
effort: S
status: done
classes: defect
feature: schematic
milestone: v0.7.0
touches: README.md, docs/ARCHITECTURE.md, docs/MODEL.md
added: 2026-12-10
closed: 2026-12-10
pr: 2428
payoff: the README, the architecture guide and the model specification describe the interface that ships in v0.7.0
verify: grep -qF 'The delivered total, in the cost view' docs/MODEL.md
---

**Problem.** The check of v0.7.0's definition of done on 2026-12-10 found five passages that describe the interface as it no longer is:

1. `README.md` said the bookmarks View "opens the editor that adds and removes" marks. Marks are added with the View's own form and removed with each row's Remove button (`PL-CHX0`, `PL-G1JM`).
2. `README.md` said "One bar shows each compartment's share of all the agent in the run". There is a bar under each container's label, all six on one scale, and each share is of the agent the six containers hold at that instant (`PL-8PL4`).
3. `README.md` said the window does not scroll on a 1366 by 768 screen. That holds with one run. With a branch open in Maintenance at that size, the tabs and the Areas scroll, which `test_each_area_s_header_is_as_wide_as_its_area_after_the_page_s_scroll_bar_goes` relies on.
4. `docs/ARCHITECTURE.md` said "the shipped Workspaces place the bookmarks before the branch control". Only Default and Induction show either View.
5. `docs/MODEL.md` § "Precision" listed "The delivered or exhausted total, in the cost view". The cost View shows only the delivered total, as `docs/INTERFACE.md` says.

The check also found that the README's cost View bullet did not say that no shipped Workspace includes it, and that neither the schematic's nor the cost View's bullet named the condition the amounts are stated at.

**Why it matters.** v0.7.0's definition of done requires that `docs/MODEL.md`, `docs/ARCHITECTURE.md` and `README.md` describe the interface that exists. A user who reads that the share is of all the agent in the run can misread what the bar shows.

**Done when.** Each passage says what the code does.

**Fixed 2026-12-10.** Each of the five passages now matches the code, read against `src/anesthesia_sim/data/workspaces/*.json`, `simulation_view.py` (the page that scrolls holds the tabs and the Areas, between the always-shown region and the disclaimer) and `dashboard_frame.py` (`ADD_MARK_LABEL`, `REMOVE_MARK_LABEL`). The README's schematic bullet now names 20 °C and 1 atm and says why an amount held in the body reads high, and its cost bullet says no shipped Workspace includes the View. Files checked: `README.md`, `docs/ARCHITECTURE.md`, `docs/MODEL.md`.

**Generator check.** A one-off: these passages went stale as `PL-CHX0`, `PL-8PL4` and `PL-9YPR` changed the interface. Each close-out's doc sweep should have caught its own, and the definition-of-done check caught them before the cut.
