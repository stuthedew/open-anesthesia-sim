---
id: PL-V2BK
title: CLAUDE.md still asks every session for two things that a check and a command now do: avoid detached runs, and add the product lane to bin/docket next
priority: P3
effort: S
status: done
classes: housekeeping
feature: executable-instructions
milestone: v0.7.7
touches: CLAUDE.md, docs/resident-instructions.md
added: 2026-12-26
closed: 2026-12-26
pr: 2471
payoff: sessions load no launch text for two rules that the tools now keep
---

**Problem.** CLAUDE.md still asks every session for two things that a check and a command now do: avoid detached runs, and add the product lane to bin/docket next

**Why it matters.** Launch text that repeats a check costs context in every session and changes nothing.

**Done 2026-12-26.** `CLAUDE.md` no longer says how to start a long run, because `.claude/hooks/detached_run_guard.py` refuses a command that leaves a process running (`PL-789W`). It names `bin/docket next` without a lane, and that command, run on `main`, ranked the product lane (`PL-2X23`). The check-in before a wait and the `uptime` after a gap have no check, so both stay.

**Documents checked.** `docs/resident-instructions.md` § "The measured cut, 2026-12-26" records the cut. `.claude/skills/docket/SKILL.md`, `modes/picking.md`, `modes/coordinator.md`, `docs/maintainer.md` and `subprojects/docket/README.md` point to the product focus or describe the command, and each is still right.

**Done when.** Neither passage is in `CLAUDE.md`, and the ledger says what replaced each.

**Generator check.** None. The cut was planned when the two checks were filed.
