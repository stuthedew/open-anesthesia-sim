---
id: PL-Z5WB
title: bin/docket claim leaves a session to remember six separate steps that its own reads could print
priority: P2
effort: M
status: done
classes: infra
feature: executable-instructions
milestone: v0.7.7
touches: subprojects/docket/src/docket/cli.py, subprojects/docket/src/docket/render.py, subprojects/docket/src/docket/vcs.py, subprojects/docket/tests, subprojects/docket/README.md, .claude/skills/docket/modes/start.md
added: 2026-12-26
closed: 2026-12-26
pr: 2470
payoff: a session starting an item is told the steps that item needs, instead of having to remember them
tests: subprojects/docket/tests/test_cli.py::test_claim_names_what_another_live_branch_has_done_to_the_item
---

**Problem.** bin/docket claim leaves a session to remember six separate steps that its own reads could print

**Reproduced 2026-12-26.** `modes/start.md` asks a session to do these by hand
when it starts an item: run `show` for a status moved on another branch, read
the `RE-CONFIRM` block, run `concurrent` for files that a branch in flight has
changed, triage an untriaged item first, take a design round on one at
`needs-decision`, and rename the session after the item. `cmd_claim` in
`subprojects/docket/src/docket/cli.py` prints none of them.

**Why it matters.** Each step is a read that docket already makes, and a line
printed at the write is followed more often than prose. The Generator check line
was carried by 220 of 339 items (65%) while it was only a rule, and by 227 of 233
(97%) once `bin/docket set` printed the reminder (counted by the audit on
2026-12-26 from filing dates, so sessions getting used to the rule is part of
it).

**Done when.** After `bin/docket claim` writes a claim, it prints the lines that
apply to that item and none that do not: a status moved on another branch, the
`RE-CONFIRM` block, the declared files that a live branch has changed, the step
that the item's own status asks for first, and the session title to set. It
refuses nothing new. `modes/start.md` loses the instructions that the output
replaces.

**Generator check.** Not a generator: the item comes from an audit the owner asked for, and each of its rules is a separate fact. No head in `bin/docket generators --misread` states this one.

**Built 2026-12-26.** `claim` prints a block headed "before you start" with the
first four of those facts, and prints nothing where none applies. `claim`
already named the branches it could not read, so the block does not repeat them.

**The session title is left out.** A Projects thread is titled by the goal, with
no id in it, and one thread can hold several items. `claim` cannot tell a thread
from a session of its own, so the line would be wrong in most of the sessions
that read it. `modes/start.md` keeps the instruction.

**A defect fixed on the way.** `vcs.files_in_flight` said that a branch holding
nothing but its claim could not be read, because its diff is empty and it has a
commit. `docket concurrent` therefore reported each newly claimed branch as
unread, and this block would have done so at every claim. It now counts only
commits that change a file.

**Documents checked 2026-12-26.** `modes/start.md` lost the passage that sent a
session to `concurrent` for the observed half, and points at the block. It keeps
what to do about each line, which is judgment. The README's account of a claim
describes the block. `modes/coordinator.md`, `modes/triage.md` and
`docs/worker.md` do not name these steps.
