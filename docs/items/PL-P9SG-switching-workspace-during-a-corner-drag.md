---
id: PL-P9SG
title: Switching Workspace during a corner drag crashes the app or leaves a stray line across the chart
status: untriaged
feature: implicit-state-machines
touches: src/anesthesia_sim/app/area_layout.py, tests/integration/test_layout_adapter.py
added: 2026-12-26
---

**Problem.** Switching Workspace during a corner drag crashes the app or leaves a stray line across the chart

**What happens.** Drag an Area's corner to split it, and press Ctrl+Page Up or Ctrl+Page Down before letting go.

1. Where the new Workspace has no Area with the same number, the process ends with a segmentation fault and the running case is lost. Starting in Induction's fifth Area and switching to Default did this on every try.
2. Where it has one, the line that previewed the split stays painted over the new Workspace. It crosses the Concentrations chart as a solid vertical line, which looks like a mark at a simulated time. Letting go, Escape and resizing the window do not clear it. A click on an Area's corner does.

**Cause.** `AreaLayout._build` clears `_hovered`, `_border_drag`, `_keyed` and `_at_minimum` when the layout is replaced, but not `_corner_drag` and `preview`. In the first case the overlay then asks for an Area that is not there while its painter is open.

**Why it matters.** The first case loses the user's work. The second puts a mark on a clinical chart that means nothing.

**Done when.** Replacing the layout ends every drag, and tests switch Workspace during a split, a join and a swap, in both directions. One value that says which drag is going on would make the list in `_build` unnecessary.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), with the real dashboard on Qt's offscreen platform under the Fusion style. It was not tried on a Mac.
