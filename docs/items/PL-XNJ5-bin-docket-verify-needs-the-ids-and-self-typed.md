---
id: PL-XNJ5
title: bin/docket verify needs the ids and --self typed, though the branch already records which items this session closes
priority: P3
effort: S
status: done
classes: infra
feature: executable-instructions
milestone: v0.7.7
touches: subprojects/docket/src/docket/cli.py, subprojects/docket/tests, subprojects/docket/README.md, .claude/skills/docket/modes/close-out.md
added: 2026-12-26
closed: 2026-12-26
pr: 2474
payoff: a session closes its own work with one command that asks the right question
tests: subprojects/docket/tests/test_cli.py::test_verify_with_no_id_audits_what_this_branch_closes, subprojects/docket/tests/test_cli.py::test_verify_with_no_id_refuses_a_branch_another_session_claimed, subprojects/docket/tests/test_cli.py::test_verify_with_no_id_refuses_a_branch_that_closes_nothing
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

**Built 2026-12-26.** `bin/docket verify` with no id reads what the branch closes
by comparing the item files it changed with the base's copies, names those items
on its first line, and audits them as `--self` does. It refuses, with exit 1,
where the branch closes nothing or where another session's claim holds one of
them. A claim that names no session refuses nothing. `--self` with an id still
works, and naming an id alone still asks for the delegated review.

**Documents checked 2026-12-26.** `modes/close-out.md` step 5 lost the
explanation of the flag, and keeps what a session decides about each check's
answer. The README's list of commands and its section on scoped verification
describe the new form. `modes/start.md` and the `pull-request` skill name
`verify` with an id, for a touched path and for a delegated branch, and both are
still right.
