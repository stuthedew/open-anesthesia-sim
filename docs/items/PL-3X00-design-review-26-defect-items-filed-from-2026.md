---
id: PL-3X00
title: Design review: 26 defect items filed from 2026-10-29 to 2026-12-23 name the interface's views module, views.py (2,126 lines), 11 of them with the Area layout module; find the design cause or record that there is none
priority: P2
effort: M
status: ready
classes: planning
feature: hotspot-review
touches: src/anesthesia_sim/app/views.py
added: 2026-12-24
filed-pr: 2439
payoff: the interface's views module either loses the design cause that keeps collecting defects, or the review records that there is none
---

**Problem.** The v0.7.3 release cut, on 2026-12-24, counted 26 items classed defect, safety or science, filed from 2026-10-29 to 2026-12-23, whose touches name `src/anesthesia_sim/app/views.py`. The file has 2,126 lines, and 11 of those items also name `src/anesthesia_sim/app/area_layout.py`. `PL-DZHD` reviewed the controller, the dashboard frame, the simulation view and the run view, `PL-Y2CB` reviewed the Area layout module, and `PL-Y1QS` is open for the widget module. No review covers the views module.

**Why it matters.** A declared file is an item's scope, not proof that the fault lay there, so the count is a lead. But a file that keeps collecting defects is often one whose design makes them easy to write, and a design cause fixed once removes the next ones.

**Done when.** The review names the design cause, with a plan filed as items, or records that the items share no cause, with the evidence, as `PL-DZHD` did.
