---
id: PL-87L3
title: docs/VERIFICATION.md's table of display hazards has no row for a typed setting that a setting's box drops, which PL-KCQX, PL-YX5Q and PL-69MQ each handle
priority: P2
effort: S
status: done
classes: defect, docs
feature: presentation-safety
milestone: v0.7.0
touches: docs/VERIFICATION.md
deferred-from: v0.7.0 - captured after the freeze, and not safety or science
added: 2026-12-05
closed: 2026-12-07
pr: 2398
filed-pr: 2393
payoff: a developer changing the setting boxes finds the hazard of a dropped typed setting and the tests that guard it in the hazard table
verify: grep -qF 'believing a setting typed in a setting' docs/VERIFICATION.md
---

**Problem.** `docs/VERIFICATION.md`'s table of display hazards has a row for reading a dragged setting's preview as part of the run, but none for a setting the user typed and believes is in force when the box dropped it or the run refused it. `PL-KCQX` (text that is not a step), `PL-YX5Q` (a keyboard Workspace switch) and `PL-69MQ` (a box the program hides) each guard against that hazard, and their tests are named only in `docs/INTERFACE.md`'s note for developers. A row would give the hazard, the guard (`docs/INTERFACE.md` § "A preview of an unapplied setting", items 4 to 6) and the tests that hold it.

**Why it matters.** The table is where a developer changing the model or its tests looks for what stops a user being misled, and which tests hold it. A hazard missing from it is a hazard a later change can weaken with no test named to stop it. A setting the user believes is in force when it is not changes what they conclude from every value drawn after it.

**Done when.** `docs/VERIFICATION.md`'s table has a row for a typed setting the user believes applied when the box dropped it or the run refused it. The row names the guard in `docs/INTERFACE.md` § "A preview of an unapplied setting" and the tests that hold each route: text that is not a step, a Workspace switch from the keyboard, a box the program hides, and a box the focus leaves.

**Generator check.** One-off. The fact is which display hazards the interface guards. `docs/INTERFACE.md` gained the guards in three pull requests and the table was not revisited, and no head's `misread:` names the table (`bin/docket generators --misread`, read 2026-12-07).

**How it was found.** The doc sweep of `PL-69MQ`, 2026-12-05.

**Docs checked 2026-12-07.** `docs/VERIFICATION.md`'s hazard table, whose new row names the eight tests that hold it, and `docs/INTERFACE.md` § "A preview of an unapplied setting", item 6, which the row points at.
