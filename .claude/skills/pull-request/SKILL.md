---
name: pull-request
description: Open, arm, update and merge this repository's pull requests, and act on their CI. Use it when approved work is finished and green and its pull request should open; at a branch's first push; before arming auto-merge, and before each later push while a pull request is open; when a pull request is behind main; when a check fails on a pull request; and after creating or updating a pull request's title or body.
---

# pull-request

## Open the pull request with the work

**Once the owner has approved a piece of work, the pull request opens as soon
as that work is finished and its checks are green** (project owner,
2026-08-31). Do not ask first, because the approval *was* the invitation. This
rule also answers a web harness that says not to open one unless the owner
explicitly asks, and a session-level auto-pull-request switch set *off*
(project owner, 2026-09-19, ratified, over asking per pull request while it is
off).

- **A claimed item's pull request is already open, as a draft**, because
  `bin/docket claim` opened it (`PL-86DN`). For that work, opening the pull
  request means rewriting its placeholder title and body and marking it ready.
  Where `claim` said it opened none, open it as a draft yourself before any
  work.
- **A branch carrying only item files opens its pull request at its first push
  and arms auto-merge**, so a capture reaches `main` even when its session ends
  before any work does (project owner, 2026-09-23, ratified, over "a branch
  carrying only captured items is not a pull request", `PL-WNCT`).
- **A headless worker's branch opens its pull request only after its review**
  (`PL-GZFR`). Run `bin/docket verify <id>` on the branch, and open the pull
  request when the work holds up. When the work is sent back, name the branch to
  the owner for deletion, because `bin/docket next` treats its item as in flight
  until the branch is gone.

## Write the title and body

**Write the body for the project owner, who reads it to decide whether the
change can merge.** Say in one short paragraph what changes and why. Then say
what the owner should look at, or that nothing needs a review. Then give the
result of the checks in a sentence. Keep the body short by being selective:
leave out each detail that does not change what the owner does next. The item
file holds the record of the work, and the diff shows each edit, so the body
repeats neither. The two bodies below show how much one holds.

**Write it in the owner's words, not in the words of the files the branch
changes.** A body tends to copy the vocabulary of its diff, and the owner has
not read the diff. For each thing a sentence names, ask what the owner would
call it. Name a file by its path. Name a paper by its first author, journal
and year the first time, such as "Yasuda et al., Anesthesiology 1991". Say
that a rule is written in a file, and who reads that file. Do not say that it
"stood", "lives" or "sits" there. When a phrase in your draft also appears in
the diff, say it again in plain words.

For a branch that added a test and changed no simulator code:

> A new test fails when a public parameter, field or return value in `core/`
> is a plain `float` or `int`, unless the test's list names it. The list has
> 173 entries, grouped by the reason each one is not yet a checked type. This
> is step (a) of `PL-LHCL` (give every number in `core/` a checked type),
> which stays open. No file under `src/` changes, so every simulated and
> displayed value is the same.
>
> The blind review found two things worth knowing. Thirteen checks compare
> two numbers in a way that accepts NaN. Twenty-one of the listed numbers
> belong to records that check nothing. `PL-LHCL` records both, for the later
> steps that give those numbers checked types.
>
> Nothing needs your review. The full test suite passes, and the new test
> failed first when its list was emptied.

For a branch that added item files only:

> This branch adds four item files and changes nothing else. Three record the
> design round on the interface's look, so that a later session can pick it
> up. The fourth records your question about the sessions' network allowlist.
>
> Nothing needs your review before it merges. The questions for you are in
> `PL-HS9M` (the order of work for the interface), `PL-BVC5` (how the
> controls are drawn) and `PL-6VZF` (the network allowlist).

**A pull request title names the change plainly and briefly.** The title
becomes the squash commit's subject, the one line of `main`'s history that a
reader sees for the change. After the item ids that the `pr-title` check
requires, write a short phrase rather than a whole sentence: what the change
does, to what, and the reason when it fits. Use names a reader of the
repository already knows, such as a CI job, a check or a panel, not a term
coined while building the change. Give each number the thing it counts. When a
branch closes several items, name what they change together.

The project owner chose this title, on `#1523`: "PL-ZWQS: rebalance the CI test
split to offset part 1's lint steps".

## Run the blind review passes before a simulator pull request is ready

**A simulator pull request is not marked ready or armed until its blind
generalist review passes have run and their findings are dealt with.**
`python3 tools/blind_review.py` says how many it owes, and step 9 of
`.claude/skills/docket/modes/close-out.md` says how to run them and where their
findings go (`PL-TDV9`).

## Ask `bin/docket arm` before arming and before every later push

**Whether a pull request arms is `bin/docket arm`'s answer, asked before
arming and before every later push while a pull request is open.** It gives one
of three answers, and says what to do next:

- **`arm`**: mark the pull request ready and arm auto-merge. Name in the report
  each path outside the store that it armed.
- **`hold`**: leave it unarmed, and disarm it before the push that brings the
  hold. The required `merge-hold` check refuses to merge a held pull request,
  but it does not count the blind review passes, so a simulator change that
  still owes one would merge on green (`PL-KH7Y`).
- **`behind N`**: bring `origin/main` in and ask again.

**The owner reads only a real decision or a high-risk change, and housekeeping
merges on green** (project owner, 2026-10-17, `PL-DKBG`). Which one a simulator
change is stays your call. Record it as an `Owner-read:` trailer, whose form
`arm` prints. Two kinds of change have a rule of their own:

- **A rewrite of a specification document is housekeeping when it changes no
  value, equation, code span or citation** (project owner, 2026-11-02, ratified,
  `PL-ZTZF`). `python3 tools/model_rewrite.py lost` decides that part. It must
  add nothing, and each fact it lists as dropped must be history or a duplicate
  the document still holds. The owner then reads only a sentence whose meaning
  needs a clinician's judgment, such as what a hazard row promises.
- **A change of on-screen wording is housekeeping unless it changes clinical
  meaning.** The session rewrites the approved wording list itself, and the
  docstring of `tests/integration/test_interface_wording.py` names the four
  kinds of change that need the owner (`PL-NRP7`).

**An ask quotes the text the owner is to judge**, before and after and with its
surrounding paragraph, in the reply itself (project owner, 2026-11-02,
`PL-77QB`). Record the answer on a commit that changes nothing else, as
`Owner-read: given - <date>, "<their words>"`, and push it. Record only what the
owner said, and never a go-ahead they did not give.

**A question in a reply's closing block whose answer will produce a commit
waits on a draft.** Say on its line that the answer produces a commit, and put
it before any line whose answer would merge or close the branch that commit
belongs in. The item stays claimed on the branch at `needs-decision`, and the
pull request stays a draft, until the answer is committed (`PL-JHHC`).

## Bring `origin/main` in once

**Bring `origin/main` into an open pull request once, when it is armed or being
merged and `behind` is all that stops it; again only if another merge lands
first** (project owner, 2026-09-23, ratified, over a merge queue, which a
user-owned repository cannot have). Each base merge runs the checks again, so
one taken while the pull request waits on review is paid for twice. A pull
request that is behind while it waits is neither red nor conflicted, and is not
work. `.github/workflows/update-armed.yml` brings an armed one up to date
(`PL-S5MF`).

Bring `main` in sooner only on a genuine conflict, on a notice that `main` is
green again, or before editing work the session will push anyway (`PL-6MW8`).

**Squash-merge directly a pull request that GitHub will not arm because it is
already green and current, without asking** (project owner, 2026-10-03,
ratified, over the owner's click, `PL-NXRJ`; 2026-10-26, `PL-D902`). It needs
exactly what an armed auto-merge needs: green checks, a current branch and
`bin/docket arm` answering arm. Where a harness permission check refuses the
call, report it as a blocked tool call.

## When a check fails

**`main` red for a reason outside the item stops the session.** Say so to the
owner before any retry, and wait (project owner, 2026-09-25, ratified, `PL-NZC0`).

**A check that fails again on the same pull request stops it too, unless the
session reproduced the new failure and found a cause no earlier failure of
that check there had.** Then it fixes that cause and carries on. A repeated
cause, a failure it cannot explain, or a need for a stronger model stops it.
The reply then says what failed, why, and what it wants, and asks nothing where
nothing needs weighing.

**Four failed runs of one check on one pull request stop it whatever the
causes.** That reply says the check failed four times and names each cause. It
asks the owner a real question with options and a recommendation, such as a
retry on a stronger model, a narrower or split change, or setting the item
aside, and never only whether to try again (project owner, 2026-10-19,
ratified, over a stop at every second failure; the question at four is the
owner's own, `PL-M44T`).

## Read the published body back

**After creating or updating a pull request, read the published title and body
back and compare them with what was sent.** The note beside a body sent with
`-F body=@/absolute/path` gives the command that compares it. The server can change a body and
still return success. An angle-bracket placeholder such as `<id>` is taken
for an HTML tag and vanishes, in a code span or not (`PL-1DN9`).

**Leave the `🤖 Generated with [Claude Code]` line out, and put the session link
on a line of its own.** Every create and update removes that line and a link
below it, and adds a `---` rule and a `_Generated by [Claude Code]_` footer at
the end (`PL-1RB0`, `PL-RK4Y`). So a read-back that shows the footer is the
expected result, and a trailer such as `Co-authored-by` cannot ride the body.
The attribution lines at the top survive.
