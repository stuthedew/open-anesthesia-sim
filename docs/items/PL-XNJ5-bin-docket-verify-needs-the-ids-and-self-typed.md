---
id: PL-XNJ5
title: bin/docket verify needs the ids and --self typed, though the branch already records which items this session closes
priority: P3
effort: S
status: ready
classes: infra
feature: executable-instructions
touches: subprojects/docket/src/docket/cli.py, subprojects/docket/tests, subprojects/docket/README.md, .claude/skills/docket/modes/close-out.md
added: 2026-12-26
payoff: a session closes its own work with one command that asks the right question
---

**Problem.** bin/docket verify needs the ids and --self typed, though the branch already records which items this session closes

**Reproduced 2026-12-26.** `bin/docket verify` with no arguments exits 2 with
"the following arguments are required: item".

**Why it matters.** `modes/close-out.md` spends a passage on naming every id and
passing `--self`, and says why the bare form asks the wrong question. The branch
already records both answers: which items it closes, and whose claim holds them.
`PL-PFK1` records sessions that left the flag out and met a `REJECT` on correct
work.

**Done when.** `bin/docket verify` with no ids audits every item that this branch
closes, as `--self` does, and says which items it took. It refuses, and says
what to type, where the branch closes nothing or the claim is another session's.
Naming an id asks the delegated review, as today. The passage in `close-out.md`
that explains the flag is cut to what a session still decides.

**Generator check.** Not a generator: the item comes from an audit the owner asked for, and each of its rules is a separate fact. No head in `bin/docket generators --misread` states this one.
