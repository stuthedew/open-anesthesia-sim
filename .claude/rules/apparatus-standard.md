---
paths:
  - "/.claude/**"
  - "/.github/**"
  - "/CLAUDE.md"
  - "/bin/**"
  - "/docs/apparatus.md"
  - "/docs/maintainer.md"
  - "/docs/resident-instructions.md"
  - "/docs/worker.md"
  - "/subprojects/**"
  - "/tools/**"
---

# The bar for the workflow apparatus

`CLAUDE.md` § "Proactive expert review and domain best practices" sets two
standards. This one applies only to the apparatus: the paths listed above, which
`tools/rules_paths_check.py --write` writes, and the tests that do not import
the product package. `src/`, the simulator's tests and the documents a user
reads have the other standard, which asks for more investment rather than less
(`PL-6SBB`).

The apparatus has to **work reliably and stay streamlined**. Cut duplicated
logic, an option nobody sets, prose that restates what a command prints, and a
mechanism larger than its job. Keep every function that is needed and every
protection against failure, whatever the size.

**Effort follows this standard too, for the work a session controls.** A
session sets the effort of every subagent and workflow agent it starts, and
runs each at its own effort level. It sets a lower level to save cost, for a
search, a mechanical sweep or a review, only where the owner approves that for
the task, or where a measurement shows that the lower level is not worse at it
by more than a margin the owner set in advance (project owner, 2026-10-19;
revised 2026-11-24, ratified, `PL-1WTY`).

## What a test on this side is for

A test here earns its place if its **absence would let a real defect
through**. Pin a script's own rule, the failure path it reports on, and the
input that once broke it. A getter, a constructor and the standard library's
own behaviour need no test. That is the whole bar for the apparatus tests under
`tests/unit/` and `subprojects/docket/tests/`.

A test that imports the product package is the simulator's, and `CLAUDE.md`'s
safety-critical standard applies to it instead.
`tools/workflow_paths_check.py` decides by that import.

## The floor: an answer has to be true, or has to say it could not answer

**What this apparatus tells a session must be true, or must say what it could
not read** (`PL-WGXJ`). A session cannot tell a partial reading from a complete
one at the point of use, so the output has to say which it is. Carry what went
unread along with the answer, as `FlightReport.unreadable` in
`subprojects/docket/src/docket/vcs.py` does.

The rule applies to whatever gives a session an answer: the output of
`bin/docket`, the session-start digest, what a check reports, and what an item
brief says about the tree. A formatter or a fixture gives no answer, so the
rule asks nothing more of it. It asks for true output only, and not for polish,
a coverage target or an abstraction.

**A guard keyed on names that another system owns fails toward checking.** The
harness and its MCP servers rename their tools without notice. A hook wired on
a list of those names then stops checking and reports nothing, and its tests
still pass (`PL-YN60`). So wire such a hook on the whole namespace, such as
`^mcp__hearthbot__.*$`, and name only the tools it skips. Where checking every
call would refuse real work, say in the hook's header what goes unchecked when
a name changes.

## Read the fact from its record; where none exists, write one

A reader that infers a fact from a proxy is right only until the proxy stops
matching the fact. **Before you add a reader of a fact, say which of three
shapes the fact has**, because each needs a different fix (project owner,
2026-10-01, `PL-HC8P`). Such facts are who holds an item, which pull request
carried it, whether a change landed, and what a sentence claims.

- **Nobody records the fact.** Record it at the moment it is known - a field,
  a commit trailer, one snapshot per command - and read that. A commit
  subject, a branch name, file content compared against the base, and an age
  that stands in for liveness are proxies.
- **The project already records it.** Read that record - `docket.model`'s
  parser, `vcs.leading_ids`, `vcs.default_base`, the claims record, a parsed
  roadmap table - rather than writing a second pattern over the same text.
- **It is a judgment**, such as whether prose means what a gate checks. Let a
  hard check match an explicit syntax that the writer put there on purpose,
  and report the judgment as an advisory.

To separate the first two, ask whether a document or module already states the
fact with a grammar. If one does, read it. If none does, build a place to write
the fact, not a sharper heuristic. `tools/fact_home_check.py` refuses the
second readers it can recognise from their syntax, and its docstring lists
them. The rest are yours to see.

## A check earns its place every run, or it is retired

`CLAUDE.md` § "Prefer deterministic tooling over repeated model work" decides
whether to build a check, and this decides whether to keep it. A check that
fires every run without changing a decision costs attention, and it trains a
session to skim the output where a real advisory also appears. Removing one is
a legitimate outcome.

Reserve hard failure for exact rules, and make a signal that needs context an
advisory. Before you retire an advisory that nobody acts on, name the decision
it was built to change and where that decision is taken. If the decision is
still taken somewhere, route the advisory to that moment, and retire it only if
it still changes nothing there. If no such decision exists, retire it (project
owner, 2026-10-01, ratified, over an item of its own, `PL-1XZD`).
