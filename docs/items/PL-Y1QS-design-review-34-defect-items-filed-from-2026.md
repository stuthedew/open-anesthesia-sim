---
id: PL-Y1QS
title: Design review: 34 defect items filed from 2026-10-15 to 2026-12-09 name the interface's widget module, qt_widgets.py (5,791 lines), 12 of them with the dashboard frame; find the design cause or record that there is none
priority: P2
effort: M
status: ready
classes: planning
feature: hotspot-review
touches: src/anesthesia_sim/app/qt_widgets.py
added: 2026-12-10
filed-pr: 2430
payoff: the interface's widget module either loses the design cause that keeps collecting defects, or the review records that there is none
---

**Problem.** The v0.7.0 release cut, on 2026-12-10, counted 34 items classed defect, safety or science, filed from 2026-10-15 to 2026-12-09, whose touches name `src/anesthesia_sim/app/qt_widgets.py`. The file has 5,791 lines, and 12 of those items also name `src/anesthesia_sim/app/dashboard_frame.py`. `PL-DZHD` reviewed the controller, the dashboard frame, the simulation view and the run view, and `PL-Y2CB` the Area layout module. No review covers the widget module.

**Why it matters.** A declared file is an item's scope, not proof that the fault lay there, so the count is a lead. But a file that keeps collecting defects is often one whose design makes them easy to write, and a design cause fixed once removes the next ones.

**Done when.** The review names the design cause, with a plan filed as items, or records that the items share no cause, with the evidence, as `PL-DZHD` did.

**One cause found 2026-12-26 by building `PL-0VY7`.** The setting slider and its box kept what the user was doing in seven separate flags, which could contradict each other, and Qt's own `isSliderDown` stood in for an eighth fact that it does not hold. `PL-DV2W`, `PL-0VY7` and `PL-QYCN` all came from that. Each is now one named value: `_SettingSlider.hold` and `ParameterSlider._open_entry`. The review should ask how many of the 34 items were about those flags, and whether another widget in the file still keeps its state that way.
