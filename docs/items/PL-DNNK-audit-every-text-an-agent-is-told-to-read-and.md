---
id: PL-DNNK
title: Audit every text an agent is told to read, and sort each rule by what can hold it: a check that exists, a check worth building, or judgment that no check can carry
priority: P2
effort: M
status: ready
classes: session-cost
feature: executable-instructions
touches: docs/resident-instructions.md, CLAUDE.md, docs/features.toml
deferred-from: v0.8.0 - it changes how sessions are instructed, not the patient model, so the release does not wait on it
added: 2026-12-26
payoff: each rule a session is asked to remember is either enforced by a check or known to need a person's judgment
---

**Problem.** The project owner asked on 2026-12-26 to audit "all unstructured agent-facing text in this repo (AGENTS.md, skills, cursor rules, architecture/spec markdown docs) and replace as much of it as possible with executable code, types, lints, and tests". Nothing in the repository lists that text, says when each file reaches a session, or says which of its rules a check already enforces.

**Why it matters.** Text is advice. A rule in a check is applied every time, and it costs a session nothing until it is broken. `PL-MR85` sorted the four files loaded at launch on 2026-11-21. The path-scoped rules, the skills, `docs/worker.md`, `docs/apparatus.md`, the architecture document and the specifications have never been sorted.

**What to do.**

1. List every file that a session loads or is told to read, with its size and the moment it arrives. The repository has no Cursor rules, so the list says so.
2. Sort each rule in the files that instruct a session into one of five groups: a check already enforces it, a check worth building could enforce it, the same rule is stated in another file, it is history or a reason, or it is judgment that no check can carry.
3. For the specifications, which clinicians and developers also read, count what a check already verifies and name what is a hand-kept copy of the code.
4. File one item for each check worth building, and one for each group of text that can go.

**Done when.** The list and the sort are in this item, with each check named by its file, and each build item is filed.

**Generator check.** None. The owner asked for the audit, and no fact was misread to produce it.
