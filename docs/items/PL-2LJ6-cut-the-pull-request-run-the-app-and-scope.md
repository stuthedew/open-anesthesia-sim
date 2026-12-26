---
id: PL-2LJ6
title: Cut the pull-request, run-the-app and scope-milestone skills to what a check cannot do and no other file says, and test the shorter text on fresh agents
priority: P2
effort: M
status: ready
classes: docs
feature: executable-instructions
touches: .claude/skills/pull-request/SKILL.md, .claude/skills/run-the-app/SKILL.md, .claude/skills/scope-milestone, docs/items
added: 2026-12-26
payoff: a session that uses one of these skills reads only what it has to judge or could not look up
---

**Problem.** Cut the pull-request, run-the-app and scope-milestone skills to what a check cannot do and no other file says, and test the shorter text on fresh agents

**Why it matters.** The audit (`PL-DNNK`) sorted about half of the text in these skills, `docs/worker.md` and the model review as history, as a copy of another file, as something a command prints, or as something a check enforces. Reading it costs context each time the file loads. The model review skill is rewritten by `PL-3H3M`. `docs/worker.md` keeps its text, because a worker under another harness has none of the hooks that enforce those rules. `PL-19YP` cut the launch text by a third on the same grounds, and fresh agents still met 90 of 92 criteria.

**What to do.** Remove what a check or a command already covers, what repeats another copy, and what is history, after confirming that the history is in its item. Keep a repeat that a session needs before the other copy loads. Test the shorter text on new situations before it merges, by the method in `PL-19YP`, and put back what the test shows is needed.

**Done when.** This brief records what was cut, where each piece of history is held, and the result of the test.

**Generator check.** None. It is work the owner asked for (project owner, 2026-12-26).
