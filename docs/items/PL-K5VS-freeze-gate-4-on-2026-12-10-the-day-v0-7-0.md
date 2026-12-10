---
id: PL-K5VS
title: Freeze Gate 4 on 2026-12-10, the day v0.7.0 shipped, and record v0.8.0's frozen debt list in its section
priority: P2
effort: S
status: done
classes: housekeeping
feature: debt-gate
milestone: v0.7.1
touches: ROADMAP.md, docs/items
added: 2026-12-10
closed: 2026-12-10
pr: 2432
payoff: Gate 4's list is recorded on the day the cadence says, so v0.8.0's implementation starts only after the debt present at v0.7.0's release has cleared or been deferred with a reason
verify: grep -qF '**Frozen 2026-12-10, the day v0.7.0 shipped**' ROADMAP.md
---

**Problem.** Freeze Gate 4 on 2026-12-10, the day v0.7.0 shipped, and record v0.8.0's frozen debt list in its section

**Why now.** `ROADMAP.md` § "The cadence" freezes a milestone's gate on the later of the day it is scoped and the day the milestone before it ships. v0.8.0 was scoped on 2026-11-27 (`PL-8NDZ`), and v0.7.0 shipped on 2026-12-10 (`PL-P21M`, `#2430`), so Gate 4 freezes on 2026-12-10. The coordinator asked for the freeze in the release thread as its own pull request once the tag was on origin, citing the project owner's message.

**Done when.** v0.8.0's section lists Gate 4's entries in two groups under § "Debt gate: the frozen list", dated, with the store's commit named; timeline row 10 says it is frozen; and a staleness-sweep item under `gate-staleness-sweep` is filed for beat 3.

**Generator check.** None: a gate freeze is a scheduled beat of the cadence, not a defect, so no cause produced it.

**What was done.** `bin/docket gate --feature patient-model` at `e24b519` listed 24 open debt items. The 10 that v0.8.0's Required scope names make the first group, and the other 14 the second, each written as `- ID (size) title` in id order. All 15 entries Gate 3 left open are among the 24. v0.8.0's Required scope named its items as bare ids, which the tools do not read as a declaration, so each slot now says `(queue item ...)`, the form `roadmap._declared_ids` reads; without it the documentation check refused every first-group entry. `bin/docket check` then asked a home for three entries: `PL-B4P7` and `PL-WZVZ` wait on `PL-TBMK` and `PL-4TWW`, and `PL-VGVV` waits on a date. All three are deferred from v0.8.0 with the hazard's state at `e24b519` (one machine profile in `MACHINE_DATA_FILENAMES`, no machine choice in `app/`). Nine captures were untriaged at the freeze and are named in the section as joining under the presence rule once triaged. `PL-KJP0` is the staleness sweep, and `PL-GZ8R` records two schematic layout tests that failed once on the release pull request. `bin/docket wave` now reads 24 entries: 11 this gate can clear, 10 the milestone clears itself and 3 deferred.
