---
id: PL-Z5WB
title: bin/docket claim leaves a session to remember six separate steps that its own reads could print
priority: P2
effort: M
status: ready
classes: infra
feature: executable-instructions
touches: subprojects/docket/src/docket/cli.py, subprojects/docket/tests, subprojects/docket/README.md, .claude/skills/docket/modes/start.md
added: 2026-12-26
payoff: a session starting an item is told the steps that item needs, instead of having to remember them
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
