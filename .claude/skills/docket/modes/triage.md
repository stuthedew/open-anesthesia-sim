# docket: triage

Read this when folding untriaged captures into the queue, on a grooming pass,
when recording a generator, or when closing an item needs what shows its work.

## Mode: triage

Triggered by the digest reporting untriaged items, or by a grooming pass.

```bash
bin/docket triage
```

It prints each untriaged item's body, the fields still unset, the brief sections
still missing, and the rules the answers must satisfy. Take the rules from there
rather than from this file.

### Keep out of another session's items

1. **Skip an item marked `IN FLIGHT`, or `Its file is already edited on
   <branch>`.** A second answer there is a second resolution of the same file,
   and the merge keeps one of them. Say in the reply which branch you left it
   to. The branch named is where to look first, and may not be the only one.
2. **Claim the ids this pass will answer before spending anything on them**
   (`PL-JP35`). The marks show only what has been pushed, and a pass pushes
   nothing until it has answers. So run `bin/docket claim` with every id you are
   taking, and the `--trailer` lines your commits end with, before you work on
   any of them or send an agent. The claim is all or nothing. Where another
   branch holds one of the ids, it exits 3 and names that id: leave that one and
   claim the rest. Where it exits 4, run the command its message prints.
3. **Read the marks again before every push** (`PL-XJ22`), because another
   branch may have claimed an item while this pass ran. Run `bin/docket flight`
   immediately before the push. For any answered id that it lists on another
   branch, restore `origin/main`'s copy (`git checkout origin/main -- <path>`),
   commit that, and name the branch in the reply.
4. **Last, yield every id the pass leaves open, before the push that arms the
   branch**: `bin/docket yield` with those ids and the same `--trailer` lines.
   Dropping or blocking an item ends its claim; leaving it at `ready` or
   `needs-decision` does not, and `bin/docket arm` will not arm a branch while
   any claim on it is open. The push that arms the branch also rewrites the
   draft's title and body and marks it ready, as
   `.claude/skills/pull-request/SKILL.md` says.

### Fill in the fields

Fill in what capture skipped: `priority`, `effort`, `classes`, `touches`, and
`feature` when the item belongs with related work. Write the brief first, by
hand, because `--status ready` is refused until the sections it needs exist.
Then write the fields with `bin/docket set`, not into the file (`PL-L4YG`):

```bash
bin/docket set <id> --priority P2 --effort S --classes defect --touches a.py \
  --status ready --payoff '...'
```

An item that should not be done becomes `status: dropped` with a reason:
`bin/docket set <id> --status dropped --reason "..." --closed DATE`. Keep the
file, because the reason is what stops the finding being raised again. Dropping
an item closes it, so a pull request that is already open needs the dropped id
in its title before the push (`PL-X1S4`).

**A defect is a work product that does not meet a requirement or
specification that applies to it now** (project owner, 2026-11-28, ratified,
from ISO/IEC/IEEE 24765:2017, over leaving `defect` undefined, `PL-W0WC`). A
work product is everything the project writes and maintains: code, tests, data
files, documents, tools and checks, item briefs, and anything published from
the repository. The requirement can be a rule in `CLAUDE.md` or
`.claude/rules/`, a specification in `docs/`, what a tool or check says it does,
a claim a document makes about itself, the owner's decision on a name or a
spelling, or the plain requirement that a statement be true. Class an item
`defect` when its brief names both the work product and the requirement it
fails. Planned new capability stays `feature` or `planning`, a change of
structure that no rule requires stays `refactor`, and a measurement or a study
is not a defect. Three cases need a ruling:

1. A third-party package is not this project's work product. The pin, the
   workaround and the code that uses the package are.
2. A fault seen in generated output is a defect in the code that generates it.
3. A closed item's brief records its own moment, so it is a defect only if it
   was wrong when written (`.claude/rules/citation-drift.md`).

**A known gap in expected test coverage is a defect** (project owner,
2026-11-28, `PL-W0WC`). Coverage is expected where a stated rule asks for it:
`.claude/rules/test-oracles.md`, the end-to-end and reference-case clauses of
`CLAUDE.md`'s safety-critical standard, `docs/mutation-testing.md`'s rule for
which modules are mutated, or what a check says it covers. Class it `safety` as
well where the untested behaviour, if it were wrong, would put a wrong, stale,
unreadable or mislabelled value in front of a user. A test that no stated rule
asks for keeps the class `test`.

**An item whose subject is a second copy of a fact the repository already
holds is classed `defect`, and `safety` as well where the safety-critical
standard applies, even while the copies agree** (project owner, 2026-10-24,
ratified, over classing a copy `refactor` until the copies disagree, `PL-ZZ03`).

**A reclassified item keeps its `added:` date** (project owner, 2026-11-28,
`PL-W0WC`), so that an old problem never shows as a new defect in a trend. Write
the change into the brief as a dated paragraph, `**Reclassified 2026-11-28.**`,
that names the old and new classes, the requirement the work product fails, and
the item whose rule it applies.

**An item whose work is to search on purpose and file what it finds - an
inventory, an audit, a survey - gets `sweep:`**, written with `bin/docket set
<id> --sweep "what it looks for"`, so that `bin/docket inflow` counts the items
it files apart from ordinary inflow (`PL-CJGH`).

### Choose the status

- **`ready`**: the next step is work, and the brief says what will be true when
  it is done (§ "What shows an item is done, and when it is recorded").
- **`needs-decision`**: the next step is a decision. Triage sets the status and
  does not answer the question, because an answer means reading the code around
  it and weighing the alternatives, which is a work session's job.
- **`blocked` with `blocked-by: <version>`**: the item waits for a milestone to
  be scoped. Only a scoping round resolves it, so it is not debt. `docket
  check` says when it is ready to promote, and a session then reads it against
  the tree and runs `bin/docket set <id> --status ready`. A patch track
  (`v0.5.x`) is not a version anything can wait on.
- **`blocked` with `blocked-by: <date>`**: the work cannot start before a day,
  such as a re-measurement two weeks after a change. Write the first day it may
  start as `YYYY-MM-DD`. A date only in the brief stops nothing (`PL-XNF3`).

### Whose decision a `needs-decision` item is

The status says that the next step is a decision, never whose. Rule 14 of
`.claude/rules/instruction-writing.md` has the test: the owner's are the
*consequential* questions, such as whether a feature enters `ROADMAP.md`, the
order features come in, which of two defensible products this is, and anything a
user would see or the safety-critical standard covers. Two kinds of question are
yours although they look like the owner's:

- **A question that turns on what the project wants, but whose consequence is
  one document's wording** (project owner, 2026-09-19), such as how a milestone
  records a fact about itself, or which of two defensible phrasings a section
  carries. Where one specific point does need the owner, ask that point alone.
- **An answer that extends a ratified decision** without choosing what it was
  chosen over: the same guard at a further write, a further field or a further
  site. Reopening a ratified decision means picking one of the alternatives
  that its record names, and only that goes back to the owner (`PL-JZV8`).

**Many items are both.** Do the half that does not depend on the answer, and say
that is what you did. Put the direction half in the reply with a recommendation,
and leave the item open. A measurement can settle what is true, and the owner may
still choose a different disposition from the one it suggests to you
(`PL-8GV5`).

**Record the recommendation in the item, not only in the reply**, because the
reply is deleted with its session and the item is what the owner answers
(`PL-KQHN`). Research current best practice on the question first, and put the
sources beside the recommendation (`PL-W7HW`). **Mark it** where a skimming
reader will land on it, with `**Recommendation:**`. Where you owe none, say so
and why, in a marked statement: the deciding number cannot be measured, or the
answer follows from a count that nobody has taken yet.

### Record the owner's answer

1. **Write it underneath the question, and leave the question in place**, dated
   and with its kind: `(project owner, DATE, ratified)` and what it was chosen
   over, or the plain form where the owner specified it. `**Answered 2026-09-19
   under PL-4Q9B**` is the shape (`PL-RWJD`).
2. **Move the status in the same commit**, to `ready`, `blocked`, or closed, and
   rewrite the Done-when in the decided form (`PL-JNWS`). Where a question is
   still open beneath a partial answer, ask it below the answer under a
   `**Decision needed.**` heading, because the check reads only the last
   question or answer label in the brief.
3. **Mark every passage above it that the answer ended**, with `[superseded
   YYYY-MM-DD: what replaced it]`, dated for when it stopped being true.
   `bin/docket set` prints the passages its write contradicts (`PL-8YXJ`).

### Generators, and how they rank

**A root cause of more than two items is pulled, not queued** (project owner,
2026-09-17). A mechanism that a session identifies as the cause of three or more
items is a *generator*. Identifying one is your judgment. `bin/docket check`
enforces the form of the record:

- `root-cause-of:` on the causing item names the items it explains.
- `misread:` states in one line the fact that the members misread.
- `generator:` says whether it still produces members: `live - <why it is still
  being handed members>`, or `spent - <why it cannot produce another>`. **At
  close, the reason names what stops the next member**: `spent - check: <the
  check>`, `type:`, `single writer:`, or `none: <why there is none>`
  (`PL-D8L0`).

**The count decides the record; expected recurrence decides the rank** (project
owner, 2026-09-21, ratified, over keeping the count for both). A `live` one ranks
above everything but `P0`, a `safety`-classed `P1` included, because every
session it stays open through pays for it again. `set` raises it to `P1` on its
own, so leave `--priority` off that write. A `spent` one is recorded for the
audit and is ordinary work.

**A ranking generator takes one of exactly two endings: fix it in this session,
or end the reply with a ready-to-paste prompt that starts a fresh session on
it.** Filing it and carrying on is not a third. **Found in a product session, it
takes the second, after the product item**, unless it blocks that item (project
owner, 2026-09-25, ratified, over holding the ending for heads found in product
work and over fixing each one here once the item is done, `PL-2866`). A Projects
thread reports it to its coordinator instead.

**A defect in the machinery that finds and ranks generators ranks with one, and
takes the same two endings** (project owner, 2026-09-19, `PL-4MPJ`), because
while identification is broken a generator is never recorded. Record it as
`impairs-generators:` on an item whose `touches` include one of
`generator_paths`, in prose that names the function that broke.

**Work on a generator's cause runs at `xhigh`, whatever arm the effort trial
drew** (project owner, 2026-11-02). A cloud session first runs `python3
tools/effort_trial.py move --to xhigh --reason "generator cause"`. Work on the
generator's downstream items stays in the trial, and a Projects thread is in
neither arm (`PL-6LVZ`).

### Ask every item touching the apparatus, and every product defect, where it came from

**Each item touching the apparatus is scrutinized for an unresolved generator
or a cause the code does not recognize** (project owner, 2026-09-22;
2026-09-28, ratified, over asking only the workflow lane, `PL-4NZ7`). **Product
work is asked too, unless it is classed only as new work** (`PL-K5CX`).
`bin/docket triage` marks each item that `Owes a Generator check`. Where it says
undecided, set `touches` first.

Keep asking *why did this exist?* until the answer is a design fact rather than
the symptom: a representation choice, a missing single source of truth, an
invariant no code enforces, an external behaviour nothing models, or a rule that
forces the work.

**Then name the fact this item's reader misread, and compare it with every
head's.** The fact is the thing that, held once as a record every reader
consults, would have made the item impossible. `bin/docket generators --misread`
prints each head's `misread:` line. Compare at the fact, not at the reader: a
second reader misreading a fact a head already states belongs to that head, even
where it shares no function, file or tool with the head's members (`PL-5MYR`).
Then search for whether any one function or check already encodes that fact. The
answer is one of these:

- **An instance of a head's fact, filed after the head closed.** The head's fix
  did not stop the mechanism (`PL-04KR`). `bin/docket generators` gives the
  close date.
- **A re-entry**: the same defect, or the same mechanism at a sibling site, as
  an item closed within 30 days whose fix should have covered it.
- **One fact misread by two or more other items, and no head's `misread:`
  states it.** That is a generator, so record it as the section above says.
  Three instances of one head filed after it closed count the same way.
- **A one-off, bookkeeping, or work the owner asked for.** This is the common
  answer, not a failure to find anything. Prefer it over a weak cluster: sharing
  a file or a feature is not sharing a mechanism.

Write the answer into the brief as one `**Generator check.**` line, naming the
fact, and the head or the item where there is one. **Where the answer is either
of the first two, also record it as a field** with `bin/docket set <id>
--reenters PL-XXXX`, naming the closed head or item whose fix should have
covered this one, because `bin/docket inflow` counts the field and not the prose
(`PL-WXKD`). Where `docket new` could not ask GitHub for the pull request that
adds the item, record the number with `bin/docket set <id> --filed-pr N`
(`PL-C47M`).

### What a grooming pass also does

"Nothing" is a common answer to each of these, and the reply says so.

1. **Compare the heads with each other** (`PL-5MYR`). Read `bin/docket
   generators --misread` once, whole, and ask whether any two lines state one
   fact. The sort puts only the same wording side by side. Treat each overlap
   pair it prints as a lead. Then act in the pass:
   - Two heads state one fact, and no wider head names it: record the fact as a
     generator.
   - Two heads state one fact that a wider head already names: rewrite each
     narrower head's `misread:` in that head's words.
   - A shared member belongs to one head only: remove it from the other's
     `root-cause-of:`, and say why in that head's brief.
2. **Review the checks that fired** (project owner, 2026-10-01, `PL-562K`). Read
   one `make check` run and `bin/docket check`'s advisories, and ask of each
   line that fired without failing anything the question in
   `.claude/rules/apparatus-standard.md` § "A check earns its place every run, or
   it is retired". File an item to route the line to where its decision is
   taken, or to retire it with the count that
   `.claude/rules/expert-review.md` § "Count before a choice" asks for. A check
   that did not fire may be doing its job, so leave it.
3. **Regroup the features** (project owner, 2026-11-22, ratified, over
   regrouping only when someone notices, `PL-LRWK`). Run `bin/docket feature
   --similar`, whose lists are ranked guesses. For each pair of features that
   read alike, open both groups' items, and merge them where they are one goal.
   First replace the folded name's line in `docs/features.toml` with `old = {
   use = "new" }`, and widen the kept name's line to cover what it takes in.
   Then retag every item with `bin/docket set ID --feature NEW --overwrite`,
   which refuses the other order. Give an open item with no feature the one
   whose description covers it. Name a new feature for two or more open items
   that share a goal and a path. Fold an open feature holding one item into its
   nearest neighbour, or take the feature off. Record each merge in the pass's
   item.
4. **Re-test the dead-ends list** (project owner, 2026-10-19, ratified,
   `PL-5J1S`). Read `python3 tools/dead_ends.py emit` and ask two questions of
   each entry. Would a session propose this approach before opening any file?
   If only while editing one part of the tree, move the entry into a
   path-scoped rule whose `paths:` cover that part, as
   `.claude/rules/dead-ends-apparatus.md` does. Does the entry refuse only the
   approach it names? Reword one that would also refuse a sound neighbour. An
   entry whose question no longer exists goes under § "Retired" at the end of
   `docs/dead-ends.md` with the reason. Age alone is never a reason. No check
   refuses a removal with neither record, so write the move down.

### What shows an item is done, and when it is recorded

An item set to `ready` names no command. Its `**Done when.**` section says in
words what will be true, closely enough that a later session can tell whether
it is. For a code change, name the behaviour a test will show: "a test shows
that the run refuses a step of 0 s".

**Reproduce the fault before the item is set to `ready`.** Run the one command
that shows the defect itself, and write what it showed into the brief with its
date (project owner, 2026-09-19, ratified, over leaving it to a periodic sweep,
`PL-JB3Z`). Some briefs rest on a premise that was false when they were filed.
Capture needs no such step.

**An item records what shows its work when it closes, and the record is read
once, on the branch that closes it** (project owner, 2026-11-20, ratified,
over changing the form for code items only, and over keeping a command that
`make check` ran again on every later branch, `PL-LFJZ`). What it records
depends on its work:

| The item's work | What it records when it closes |
| --- | --- |
| Code | The tests the branch added or changed, in `tests:` |
| A document, or a deletion | One search for fixed text, in `verify:` |
| A question, a count or a decision whose result is in its own brief | A dated paragraph in the brief |
| A release (`resource: release-train`) | The command it already carries |

1. **Code.** `bin/docket set PL-K7QX --status done --closed 2026-11-21 --tests
   tests/unit/test_run.py::test_refuses_a_zero_step`. `--tests` repeats or
   takes a comma-separated list, and each entry names a whole test.
2. **A document, or a deletion.** `--verify "grep -qF 'a few words the work
   adds' docs/MODEL.md"`, or `! grep -qF 'the words the work removes'
   docs/WORKING_NOTES.md src/anesthesia_sim/app/chart.py`. docket runs no shell.
   It treats each run of spaces and line breaks as one space, and a path may
   glob. In a developer document, write a sentence that restates a fact of the
   tree as the requirement, and then the test that checks it (`PL-WKKH`).
3. **A result in the item's own brief.** The brief holds a paragraph that opens
   with a bold label carrying the date, such as `**Answered 2026-11-21.**` or
   `**Counted 2026-11-21.**`, and states the result. The front matter needs
   nothing.

Where none of these can show the work, say why in `not-delegable:`. An open item
that still carries a command written before 2026-11-21 replaces it when it
closes: `--tests tests/unit/test_run.py::test_refuses_a_zero_step --verify ''`.

A closed item's record says what showed the work on that branch, so leave it
when a test is later renamed or removed. Where an item turns out not to be done,
reopen it.

### What the reply says, and what it must not

**Triage is a queue pass, not a work session, and its reply is a summary rather
than a to-do list** (project owner, 2026-09-04). It says two things:

1. **What was triaged**: each item by id and glossed title, the fields it
   landed on, one line of why. A dropped item says what its `reason` was; one
   left `needs-decision` says what the open question is.
2. **Where the queue stands as a result**: `bin/docket status`, by feature. Say
   what shape the counts describe.

Then it stops: no ranking of what to work on, no release offer. Usually nothing
needs the owner, and the reply says so in one line.

**Do not work the finding.** Commit and push the triage edits, and leave the fix,
the design question and any other pull request to their own sessions. The pull is
strongest where the finding is most interesting, and interesting is not the
test.

**Escalate only a `P0`, a compounding-friction finding or a ranking
generator** (`PL-9KGT`). `CLAUDE.md`'s bullet "Friction that compounds is
recommended the moment it is found, not filed" has the tests for the second.
Name each in a sentence or two, and hand over the means to act on it
*elsewhere*: `bin/docket next` where the queue already holds the work, or the
exact line to paste into a fresh session. A ranking generator takes the
ready-to-paste prompt.
