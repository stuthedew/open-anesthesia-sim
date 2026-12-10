---
id: PL-3YND
title: AreaLayout._fits lays out the whole tree with apportion twice per Area on every bisection step of a stopped border drag, about 9 ms a pointer move at 6 Areas and 56 ms at 20 (blind review of PL-501T); the start layout depends only on the drag's start and could be laid out once per drag
priority: P3
effort: S
status: done
classes: perf
feature: interface-areas
milestone: v0.7.0
touches: src/anesthesia_sim/app/area_layout.py, tests/integration/test_layout_adapter.py
deferred-from: v0.7.0 - a new problem: the repeated start layout came in with #2169 (718862f7, 2026-11-16, PL-501T), which cleared a frozen entry after the freeze
added: 2026-11-16
closed: 2026-12-10
pr: 2426
payoff: A border drag in a Workspace of many Areas keeps up with the pointer, because each move lays out the tree about half as often.
tests: tests/integration/test_layout_adapter.py::test_a_stopped_drag_among_twenty_areas_lays_out_each_area_s_start_once
---

**Problem.** AreaLayout._fits lays out the whole tree with apportion twice per Area on every bisection step of a stopped border drag, about 9 ms a pointer move at 6 Areas and 56 ms at 20 (blind review of PL-501T); the start layout depends only on the drag's start and could be laid out once per drag

**Checked 2026-11-22**, at `d4e8200c`. The cost is still there. In `AreaLayout._fits` in `app/area_layout.py`, the loop over `moved.areas()` calls `drawn(start, area.id)` for every Area, and `drawn` runs `apportion` over the whole tree each time. The start layout depends only on where the drag began, yet it is laid out again on every bisection step of every pointer move. The check came in with #2169 (718862f7, 2026-11-16, `PL-501T`).

**Why it matters.** A stopped border drag runs this check on each pointer move. The blind review of `PL-501T` measured about 9 ms a move at 6 Areas and 56 ms at 20. At 20 Areas that is enough to make the drag lag visibly behind the pointer. About half of it is the start layout repeated. No value a user reads changes.

**Done when.** The start layout of a border drag is laid out once for the drag rather than once per Area on each bisection step, and a test shows that a drag stops at the same place as before.

**Checked 2026-12-10**, at `b9ca3128`. The brief still holds, with one correction. Each Area's size in the start layout depends on the drag's start, and also on the Areas' bounds (`Fit.bounds`), their floors and the widget's size. A settle after each pointer move can change the bounds, because a whole View's need is measured at the width the Area is drawn (`PL-744F`). So the start sizes are laid out once for each pointer move and each keyboard step, not once for the whole drag. Reusing them across moves would need a test of every one of those inputs before each reuse, to save one more layout per Area per move out of the 21 candidates a stopped move tries.

**Done 2026-12-10.** `AreaLayout._fits` became `AreaLayout._fit_check(start)`, which returns the check that `_farthest` applies to each candidate. The check lays out each Area's size in `start`, and its least size at that width, the first time a candidate needs them, and reads them again for every later candidate. A new check is made for each call of `_farthest`, so nothing is kept from one pointer move to the next.

Measured in this container with a scratch script, kept in the project's shared notes for v0.7.0 outside the repository, on a drag held past its stop for ten moves. A grid of 6 Areas at 1200 by 800 px went from 180 calls of `apportion` a move to 96. The search for the stop went from about 9.7 ms a move to 6.1, and the whole move, the settle included, from about 12.5 ms to 8.7. A grid of 20 Areas at 1600 by 1000 px went from 480 calls to 260, the search from about 44.6 ms to 27.7, and the whole move from about 51.8 ms to 34.1. Each time is the mean of four runs of ten moves, with the old and the new code run in turn.

The drags stop at the same place. A second scratch script, kept beside the first, recorded the whole layout model and every handle's WARNING state after each of 1,285 moves: mouse drags with and without Shift along a row and down a column, and keyboard steps, in five layouts of 6 and 20 Areas, some with Areas too small for their View at the start. The records from the code before and after the change are byte for byte the same. The new test `test_a_stopped_drag_among_twenty_areas_lays_out_each_area_s_start_once` fails on the code before the change, where one move laid out Areas 1 and 2 of the start 21 times each and the others 8 times each.

**Docs checked 2026-12-10.** No user-visible behaviour changed, so no specification changes. Checked: `docs/INTERFACE.md` (the border drag and keyboard step sections, and lines 3225, 3295, 3344, 3565, 4876, 8065 and 8138 that name the changed files), `docs/ARCHITECTURE.md` (lines 134, 1158 and 1499), `docs/interface-provenance.md` (the paragraphs that `tools/doc_check.py candidates` listed), `.claude/rules/ui-areas.md`, and `ROADMAP.md` line 1206, which names `_fits` in `PL-501T`'s title in a frozen list and stays as written. The one finding not fixed here, the cost a stopped drag still has, is `PL-GX8Z`.

**Generator check.** A one-off. The work it repeats is a value that depends only on the drag's start, recomputed inside a loop. No head's `misread:` line states that fact, and no other open item repeats it.
