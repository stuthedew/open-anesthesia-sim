---
id: PL-69MQ
title: A typed step in a setting's box is dropped with no word when the box's Area becomes too small for its View, where a Workspace switch now applies it
priority: P1
effort: S
status: ready
classes: defect, safety
feature: presentation-safety
touches: src/anesthesia_sim/app/qt_widgets.py, src/anesthesia_sim/app/dashboard_frame.py, docs/INTERFACE.md, ROADMAP.md, tests/integration/test_qt_widgets.py
added: 2026-12-05
filed-pr: 2393
payoff: a typed setting is never lost without a word when its box's Area becomes too small
---

**Problem.** A user types a step in a setting's box, such as 6.5 in the flow box, and then scrolls the page sideways or resizes the window until the box's Area is too small for its View. The Area hides the View in place (`AreaFrame.show_too_small`), and `ParameterSlider._end_entry_out_of_reach` drops the typed step with no word, because the user did not leave the box. When the Area has room again, the slider shows the setting in force, and a user who looked away could believe that 6.5 L/min was set. Text that is not a step is reported in the run's banner on the same route. A step is not.

`PL-YX5Q` kept this rule from `main` on purpose. Applying the step instead would commit a value the user had not confirmed: they may only have been looking at its preview, or may have been part of the way through typing, such as "1" on the way to "10". Both blind review passes of `PL-YX5Q` made that finding against a version that applied it.

**Reach.** A probe for `PL-YX5Q` on 2026-12-05 found no shipped Workspace in which a resize or a sideways scroll hides the flow card, because the window is at least 1141 px wide. A layout the user arranges can reach it.

**What to decide at triage.** Two routes keep the step from going silently: report the dropped step in the banner, or keep the entry open while its View is hidden, so that the box comes back with the typed text when the Area has room. Research how Blender and the platform guides treat a field that the layout hides while the user types, before choosing.

**Why it matters.** It is the hazard `PL-YX5Q` fixed for a keyboard Workspace switch: a typed step goes without a word, and a user can move on believing a setting is in force that the run never received. `PL-KCQX` already reports text that is not a step on this route, so only a typed step is silent.

**Done when.** A typed step in a box that the program hides in place is not lost without a word. Either the run's banner reports it, or the box keeps it until its Area has room again. Nothing is applied that the user did not confirm. A test shows it, and `docs/INTERFACE.md` § "A preview of an unapplied setting", item 6, says so.

**Generator check.** The fact misread is that a typed value the program drops is reported to the user. `PL-KCQX` misread it for text that is not a step, and this item for a typed step. Two items are fewer than the three a generator needs, and no head names the fact (`bin/docket generators --misread`, read 2026-12-05). Every route the program takes now ends in `ParameterSlider._drop_entry_and_report` (`PL-YX5Q`), so a fix there covers each of them.

**How it was found.** The blind review of `PL-YX5Q`, 2026-12-05.
