---
id: PL-9QPJ
title: Design review: 42 defect items filed from 2026-10-31 to 2026-12-25 name the interface's Area layout module or simulation view, 7 of them both; check whether the 2026-12-07 reviews missed a design cause
priority: P2
effort: M
status: ready
classes: planning
feature: hotspot-review
touches: src/anesthesia_sim/app/area_layout.py, src/anesthesia_sim/app/simulation_view.py
added: 2026-12-26
filed-pr: 2468
payoff: the Area layout and simulation view either lose a design cause the earlier reviews missed, or the review records that there is none
---

**Problem.** The v0.7.6 release cut, on 2026-12-26, counted the items classed defect, safety or science, filed from 2026-10-31 to 2026-12-25, by the source files their `touches` name. 25 name `src/anesthesia_sim/app/area_layout.py` (4,151 lines) and 24 name `src/anesthesia_sim/app/simulation_view.py` (3,131 lines). 7 name both, so they are 42 items in all. Two reviews that closed on 2026-12-07 cover these files: `PL-Y2CB` for the first and `PL-DZHD` for the second. The cut asks for a new review because at least three more items have named each file since.

**Which items are new.** 3 name the Area layout module: `PL-DV2W`, `PL-MWKD` and `PL-P9SG`. The same 3 and `PL-TFLW` name the simulation view. All four were found by one search, the one for implicit state machines (`PL-Q370`), and were filed on 2026-12-26. That search has already named a cause for each, and each item holds its design. So this review starts from one question: do those four share a design change that their own items do not make?

**Why it matters.** A declared file is an item's scope, not proof that the fault lay there, so the count is a lead. But a file that keeps collecting defects is often one whose design makes them easy to write, and a design cause fixed once removes the next ones.

**Done when.** The review names the design cause, with a plan filed as items, or records that the items share no cause beyond what `PL-Q370`'s items already fix, with the evidence, as `PL-Y2CB` did.
