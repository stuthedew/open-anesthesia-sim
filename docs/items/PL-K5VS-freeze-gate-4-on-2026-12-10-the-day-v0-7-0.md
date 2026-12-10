---
id: PL-K5VS
title: Freeze Gate 4 on 2026-12-10, the day v0.7.0 shipped, and record v0.8.0's frozen debt list in its section
priority: P2
effort: S
status: ready
classes: housekeeping
feature: debt-gate
touches: ROADMAP.md, docs/items
added: 2026-12-10
payoff: Gate 4's list is recorded on the day the cadence says, so v0.8.0's implementation starts only after the debt present at v0.7.0's release has cleared or been deferred with a reason
---

**Problem.** Freeze Gate 4 on 2026-12-10, the day v0.7.0 shipped, and record v0.8.0's frozen debt list in its section

**Why now.** `ROADMAP.md` § "The cadence" freezes a milestone's gate on the later of the day it is scoped and the day the milestone before it ships. v0.8.0 was scoped on 2026-11-27 (`PL-8NDZ`), and v0.7.0 shipped on 2026-12-10 (`PL-P21M`, `#2430`), so Gate 4 freezes on 2026-12-10. The coordinator asked for the freeze in the release thread as its own pull request once the tag was on origin, citing the project owner's message.

**Done when.** v0.8.0's section lists Gate 4's entries in two groups under § "Debt gate: the frozen list", dated, with the store's commit named; timeline row 10 says it is frozen; and a staleness-sweep item under `gate-staleness-sweep` is filed for beat 3.

**Generator check.** None: a gate freeze is a scheduled beat of the cadence, not a defect, so no cause produced it.
