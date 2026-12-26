---
id: PL-FW2H
title: Cut the docket skill to what a command does not print and no other file says, and test the shorter text on fresh agents
priority: P2
effort: M
status: ready
classes: docs
feature: executable-instructions
touches: .claude/skills/docket, docs/items
added: 2026-12-26
payoff: a session that opens a docket mode reads only what the commands do not tell it
---

**Problem.** Cut the docket skill to what a command does not print and no other file says, and test the shorter text on fresh agents

**Why it matters.** The audit (`PL-DNNK`) sorted 51% of this text as history, as a copy of another file, as something a command prints, or as something a check enforces. Reading it costs context each time the file loads. `PL-19YP` cut the launch text by a third on the same grounds, and fresh agents still met 90 of 92 criteria.

**What to do.** Remove what a check or a command already covers, what repeats another copy, and what is history, after confirming that the history is in its item. Keep a repeat that a session needs before the other copy loads. Test the shorter text on new situations before it merges, by the method in `PL-19YP`, and put back what the test shows is needed.

**Done when.** This brief records what was cut, where each piece of history is held, and the result of the test.

**Generator check.** None. It is work the owner asked for (project owner, 2026-12-26).
