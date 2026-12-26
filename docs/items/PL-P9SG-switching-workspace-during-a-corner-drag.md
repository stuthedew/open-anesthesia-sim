---
id: PL-P9SG
title: Switching Workspace during a corner drag crashes the app or leaves a stray line across the chart
priority: P1
effort: M
status: ready
classes: defect, safety
feature: implicit-state-machines
touches: src/anesthesia_sim/app/area_layout.py, tests/integration/test_layout_adapter.py
added: 2026-12-26
payoff: switching Workspace in the middle of a drag no longer crashes the app or leaves a line on a chart
---

**Problem.** Switching Workspace during a corner drag crashes the app or leaves a stray line across the chart

**What happens.** Drag an Area's corner to split it, and press Ctrl+Page Up or Ctrl+Page Down before letting go.

1. Where the new Workspace has no Area with the same number, the process ends with a segmentation fault and the running case is lost. Starting in Induction's fifth Area and switching to Default did this on every try.
2. Where it has one, the line that previewed the split stays painted over the new Workspace. It crosses the Concentrations chart as a solid vertical line, which looks like a mark at a simulated time. Letting go, Escape and resizing the window do not clear it. A click on an Area's corner does.

**Cause.** `AreaLayout._build` clears `_hovered`, `_border_drag`, `_keyed` and `_at_minimum` when the layout is replaced, but not `_corner_drag` and `preview`. In the first case the overlay then asks for an Area that is not there while its painter is open.

**Why it matters.** The first case loses the user's work. The second puts a mark on a clinical chart that means nothing.

**Design, 2026-12-26: one value for the drag, ended in one place.** Rebuild this one. A meaningless combination was reached, with a crash, and the list in `_build` has to be extended by hand for every new flag, which is how the corner drag was missed. React's guide "Choosing the State Structure" (https://react.dev/learn/choosing-the-state-structure) says to group state that changes together and to use one variable where two can contradict. Myers (1990, ACM Transactions on Information Systems 8(3):289-320, read in full) gives the rest: one interaction runs at a time, it owns its preview, and the program can abort it at any moment, which removes the preview.

1. **`AreaLayout` holds one pointer drag:** none, a border drag, or a corner drag. `_BorderDrag` exists and gains whether the border is stopped. A new `_CornerDrag` holds the Area, where the press was, whether it swaps, and its preview. Both are frozen, and each move replaces the value. `_border_drag`, `_corner_drag` and the writable `preview` go. The overlay reads the preview from the drag.
2. **The border with the keyboard focus stays a value of its own** (`_KeyedBorder`), because the focus does not depend on the pointer. It gains whether the border is stopped, so `_at_minimum` goes. `_hovered` stays, for the same reason.
3. **One method ends whatever is going on** and repaints the overlay. The three routes that replace the layout (`load`, `_apply` and `set_model`) call it before they write `_model`. Tried on 2026-12-26 by patching the class in a script: the switch from Induction's fifth Area to Default ended in a segmentation fault without it. With it the app went on and no line was left. `PL-DV2W` needs the same step for a held dial.
4. **A move or a release that arrives after the drag has ended does nothing**, as after Escape today.

**Build order.** First, because `PL-DV2W` uses its step 3. `PL-VJD2` (Maximize Area) adds another route that replaces the layout, so this should land before it.

**Done when.** The layout holds one value for the pointer drag and one for the keyboard's border, `_build` names no drag, and tests switch Workspace during a split, a join, a swap and a border drag, in both directions, between Workspaces with and without an Area of the same number. Each finds no crash and no preview, and a later release changes nothing.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), with the real dashboard on Qt's offscreen platform under the Fusion style. It was not tried on a Mac.
