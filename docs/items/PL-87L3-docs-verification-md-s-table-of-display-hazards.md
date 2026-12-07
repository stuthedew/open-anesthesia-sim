---
id: PL-87L3
title: docs/VERIFICATION.md's table of display hazards has no row for a typed setting that a setting's box drops, which PL-KCQX, PL-YX5Q and PL-69MQ each handle
status: untriaged
feature: presentation-safety
added: 2026-12-05
filed-pr: 2393
---

**Problem.** `docs/VERIFICATION.md`'s table of display hazards has a row for reading a dragged setting's preview as part of the run, but none for a setting the user typed and believes is in force when the box dropped it or the run refused it. `PL-KCQX` (text that is not a step), `PL-YX5Q` (a keyboard Workspace switch) and `PL-69MQ` (a box the program hides) each guard against that hazard, and their tests are named only in `docs/INTERFACE.md`'s note for developers. A row would give the hazard, the guard (`docs/INTERFACE.md` § "A preview of an unapplied setting", items 4 to 6) and the tests that hold it.

**How it was found.** The doc sweep of `PL-69MQ`, 2026-12-05.
