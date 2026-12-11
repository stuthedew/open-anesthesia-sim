---
id: PL-J5N2
title: Point ROADMAP.md's scoping beat and milestone-entry rules at the scope-milestone skill, once the v0.8.0 re-scope lands
priority: P3
effort: S
status: blocked
classes: infra
feature: decision-ownership
touches: ROADMAP.md
blocked-by: v0.8.0
added: 2026-12-11
payoff: a reader of ROADMAP.md learns that a milestone is scoped by the scope-milestone skill and needs the owner's recorded answers
verify: grep -qF 'scope-milestone' ROADMAP.md
---

**Problem.** Point ROADMAP.md's scoping beat and milestone-entry rules at the scope-milestone skill, once the v0.8.0 re-scope lands

**Why it matters.** `PL-V51P` (the scope-milestone skill) made every
milestone's scoping run through `.claude/skills/scope-milestone/SKILL.md`,
where the owner chooses the direction in their own words and the session
writes the section only after the owner confirms a record of every answer.
`ROADMAP.md` § "The cadence" beat 1 still says only "Scope the milestone here"
and that a milestone without the frozen-list heading has not been scoped. A
reader of the roadmap alone would not learn that a section also needs the
record, which `tools/doc_check.py`'s `check_scoping_records` now requires.

**Why it waits.** The v0.8.0 re-scope is pending in its own thread, and that
thread rewrites the v0.8.0 section of `ROADMAP.md`. Two branches editing the
roadmap at once would conflict, so this edit follows the re-scope's merge.

**What to change.**

1. Beat 1 of § "The cadence": scope the milestone by the `scope-milestone`
   skill, and say that a section counts as scoped only once its scoping item
   holds the owner's answers, as the documentation check enforces.
2. § "Writing a milestone entry": a short pointer to the skill for how the
   section's choices are reached, with no copy of its steps.

**Generator check.** A one-off: a pointer that follows the new skill, not a fact that a reader misread.

**Done when.** Both passages point at the skill, and `make check` passes.
