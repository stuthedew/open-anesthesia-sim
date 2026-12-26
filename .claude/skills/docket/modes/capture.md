# docket: capture

Read this when something needs recording - a passing thought, a finding this
session will not fix - or when the session is about to do repository work that
no item names.

Part of the `docket` skill. `.claude/skills/docket/SKILL.md` is its front
page and decides which file a session reads.

## Mode: capture

Triggered by the owner raising a passing thought they are not developing, or
by a finding this session makes that it will not fix.

**Whether a finding this session made is one it may fix instead is decided in
`.claude/skills/docket/modes/start.md` § "Fix a small defect in place", not
here.** That section holds the tests that all have to pass and the cap per
branch; the door has one copy, and a second one here is how the two drift
apart. Read it there, and treat everything below as being about a finding that
is being recorded.

**Capture covers findings the owner raises and findings you make on your own
alike.** `bin/docket new` takes several titles in one call, because ideas
arrive in clusters. Do not ask whether to record a finding — filing an item is
not a decision the owner needs to make. Where a thread is still open when the
session ends, update `docs/WORKING_NOTES.md` too — but only for a thread
spanning more than one item, outliving its item, or having none. One item's own
reasoning goes in that item, at any length.

**A passing thought is the opposite case to an idea being designed, and the
difference is whether a design conversation is happening.** The idea being
designed is `.claude/skills/docket/modes/ideas.md` § "Mode: turn an idea into
work". A thought dropped in passing — "the
induction curve looks wrong at low flows" — is captured immediately, because
the owner has moved on and nothing is lost by recording it. An idea being
worked through with you is not captured yet, because it is still changing. If
unsure, ask yourself whether the next reply is likely to change what the item
says: if it is, propose rather than create.

```bash
docket new "The induction curve looks wrong at low flows"
```

That is the whole procedure. No id to allocate, no band to choose, no file to
edit, nothing to conflict with another branch. Write the brief into the item
if the context is live and worth keeping — it is expensive to reconstruct
later and cheap to write now — but never let a missing brief stop the
capture.

**Append the brief below what capture wrote, rather than writing a second
problem statement above or around it.** Capture writes one line — the title
under a `**Problem.**` — precisely so that appending is the correct operation,
and the fuller sections elaborate the statement already there. `docket check`
errors where a required heading is left empty with a `**Problem.**` starting
again below it, which is the shape an older four-heading template produced and
which reads as an item with no brief at all (`PL-D188`).

**A finding that completes a frozen or in-progress item is not a new item.**
When work turns up something such an item needs in order to be properly
finished, the two are worked together - one branch, closed together - rather
than filed as sequential items. A freeze closes new behavior and features, not
the completeness of a fix; `ROADMAP.md` § "The gate is a snapshot, not a moving
target" carries the rule and the reasoning.

Never hold a finding in conversation until the current work lands. The
container is ephemeral; an uncommitted thought is one interruption from gone.
Commit the new item on its own so it survives an abandoned branch.

Where the branch carries only item files, it opens its pull request at its
first push and arms auto-merge, as `.claude/skills/pull-request/SKILL.md` says.

**A diagnosis that produces more than one item files them under one
`feature:`, in the same call.**

`docs/features.toml` lists every feature with one line on what belongs in it.
Join an existing feature when its line covers the work. Start a new one only
for a goal that two or more items share, named for what finishing it looks
like, and add its line to the file first, because `docket new` and `docket
check` refuse a feature the file does not list (`PL-Q3BN`). Give a lone finding
no feature. `docket new` with no `--feature` prints the three features the
title reads most like; take one only where its line fits (project owner,
2026-11-22, ratified, over each session naming features freely, `PL-LRWK`).

```bash
docket new --feature session-start-cost \
  "Attribute the session-start hook's wall-clock cost to a stage" \
  "Replace the per-blob git show fan-out with one git cat-file --batch" \
  "Memoize the runner: 82 of 192 git subprocesses are exact duplicates"
```

One flag, spent at the only moment anybody knows the items are one problem.
Without it the group exists in the reply and nowhere else: `feature:` is the
store's only grouping, and `docket feature <name>`, `docket status` and
`recommend`'s finish-a-feature preference all read it, so an ungrouped group
is ranked, surfaced and reported as unrelated work forever. The project owner
tracks problems rather than ids - "when do we fix the slow session start",
not "when do PL-XD3C, PL-0J9K and PL-MMVF land" - and five items filed across
five commits on 2026-09-16 carried no feature at all (`PL-N638`).

**A review, audit or survey that files what it finds runs under an item of
its own, marked as a sweep, before its first finding is filed.** Capture it
with `bin/docket new`, write what it looks for with `bin/docket set <id>
--sweep "..."`, and lead each commit that files its findings with its id.
`bin/docket inflow` tells a sweep's filings from ordinary inflow only by the
sweep's id in the filing commit's subject, and only while the sweep is open.
The guard hook review of 2026-11-03 had no item, and its twenty findings went
in one commit led by their own ids. So they counted as ordinary inflow, and
gave two of the twelve `P1` filings and thirteen of the new paths that the
v0.6.17 cut reported as missed predictions (`PL-40ZB`).

**Pitch the name at what completes.** A feature here is a group with a "done
when" the owner would notice closing: `session-start-cost` at 5 items,
`doc-consistency-checks` at 4, `core-boundaries` closed at 6. Not a standing
theme - `dev-tooling` reached 220 items without ever answering whether anything
finished, so `docket.toml`'s `retired_features` lists it with
`parallel-sessions` and `queue-hygiene`, and `bin/docket check` refuses an open
item carrying one (`PL-S0MB`). The big end already has a home: anything
release-sized is a `ROADMAP.md` milestone, so the gap this closes is at the
small end, where a two-to-five item fix would otherwise scatter.

**Two consequences to know before using it.** A small feature outranks a
large one inside its band, because `recommend` orders by open items
remaining, fewest first - so grouping tightly also pulls the rest of a group
up `docket next` once one of them lands, which is the point rather than a
side effect. And `docket gate --feature <name>` splits the store's debt by
this same field, so moving an item into a fine group moves it out of the
milestone feature's list a gate freeze starts from - a first cut only, since
what a milestone clears itself is whatever its `Required scope` names
(`PL-RFHH`).

The digest names an item that exists only on a branch when it finds one, and
`bin/docket stranded` prints it with the `git checkout` line that restores the
file - **except where a pull request is open on that branch, when it prints the
pull request instead: wait for it to merge.** A copy recovered from a branch
whose pull request will land the item is a second add of the same file, and
the merge that brings the first one in conflicts on it; keeping either side
whole there drops what the other recorded, which is how `PL-8ZGY`'s agreed
corrections were lost (`PL-MTHC`). `bin/docket claim` says the same when asked
for an item this branch holds no copy of, and refuses a copy made after the one
a pull request carries. Past that, the command cannot tell live work from an
abandoned branch, so that judgment is the reply's: leave a branch someone is
working, and recover from one nobody will merge - restore the file, commit it
on its own, and say in the reply which branch it came off.

**Run the command; do not act on the digest's copy of its line.** The digest is
written once, at session start, and then resent on every turn for the rest of
the session, so its stranded line ages while the reply reading it does not. The
command refreshes the default branch before it compares and the digest cannot,
which is the difference between "this item is lost" and "this item merged nine
minutes ago" - and the recovery is a `git checkout` that overwrites the merged
copy with the older one, which is what `PL-XLQ5` cost (`PL-KBFN`, `PL-39B7`).

**A second list below it names items `main` already holds, and hands a `git
diff` rather than a recovery.** An item file is created once and appended to by
every session that learns something about it, so the unmerged *section* is the
commoner loss, and this list is what reports it (`PL-KSCW`). Read the diff and
carry across what is worth keeping - a section appended to a brief usually
whole, a field both sides have edited never from a command line. There is no
`git checkout` for these on purpose: `main` holds a copy of its own, and
restoring the branch's over it discards whatever landed since. A branch holding
an *older* copy is not listed at all, which is the other half of the same
comparison (`PL-MBTZ`).

**The same command's second half is not about items at all, and it is not a
judgment call in the same way.** It names a branch whose pull request already
took part of its work and left the rest - a commit pushed after the merge,
which nothing merges and nothing else reports (`PL-3D2M`). Restart the branch
on the merged `main` and carry the commit forward as a new pull request, never
by pushing to the merged branch again, which is what lost it. `<branch>` is the
branch `stranded` named, and `<commit>` each commit it named:

```bash
git fetch origin main
git checkout -B <branch> origin/main
git cherry-pick <commit>
git push -u origin <branch>
```

The remote still holds the old branch, because the commit pushed after the
merge recreated it, so that push is rejected as behind it. Never force it:
GitHub refuses a forced push on every branch, and this recipe named
`--force-with-lease` until 2026-11-11 (`PL-39Y1`). Check that every commit
`git log --oneline origin/main..origin/<branch>` lists is either on `main` or
carried by the cherry-pick. Then end the reply by asking the project owner to
archive and delete the old branch, with the owner's push below filled in, and
push again once it is gone. That push also moves this clone's stale
`origin/<branch>`, so the ref needs no deleting (`PL-82J5`). Where the remote
no longer holds the branch, the push lands the first time.

**`bin/docket branch` names this case while the commit is still
recoverable**, which is the cheaper end of the same problem: it prints the
restart advice above rather than "merge the base in" where the base already
holds a whole commit of the branch (`PL-8M8H`). That is the session holding the
commit being told, rather than the next session finding it stranded. Reaching
`stranded` still means the push already happened.

**None of these deletes a branch on the remote; the branch sweep does.**
GitHub deletes a branch when its own pull request merges, and
`.github/workflows/branch-sweep.yml` deletes a finished `claude/*` branch daily
(`PL-X8SV`). This one is not finished while its commit reads as left behind,
but a commit carried across stops reading that way once its change is on `main`
(`vcs.change_landed`): from then on `stranded` stops naming the branch, and the
sweep copies its tip to `refs/archive/<branch>/<tip>` and deletes it. So restart
the branch and delete nothing on the remote. The reply names a branch to the project owner
only where `python3 tools/branch_sweep.py` keeps one that should go anyway,
or where a restarted branch cannot be pushed until the old one is gone,
with the sweep's own push for them to run, since the same push from a session
is refused (`docs/worker.md` § "Ref operations a session cannot perform"). Fill
in the branch and the full forty-character tip the session judged, which
`git ls-remote origin refs/heads/<branch>` prints:

```
git fetch origin <branch> && git push --atomic --force-with-lease=refs/heads/<branch>:<tip> origin <tip>:refs/archive/<branch>/<tip> :refs/heads/<branch>
```

It copies the tip to `refs/archive/<branch>/<tip>` and deletes the branch as one
transaction, refused whole where the branch has moved since it was judged, so a
branch deleted by hand restores as a swept one does (`docs/maintainer.md` §
"Sweep branches now, or restore one the sweep deleted"). A bare
`git push origin --delete` copies nothing, and a branch the sweep keeps is the
one some reading still holds (`PL-Y3GK`). The fetch puts the tip in the owner's
clone for the push to name. `.claude/hooks/git/pre-push` points here when it
refuses a session's push that deletes a branch. None of it weakens the
prohibition below on deleting a remote-tracking ref.

**These commands destroy a branch, so confirm the merge before running
them.** The check requires the base to have taken one of the branch's
commits whole, which is what a squash merge leaves and what two sessions
writing identical `docket record` lines does not (`PL-5TRV`, `#372` reported
as merged while its pull request was open with two commits on it). That
narrows the false verdict; it does not remove the reader's part. One look at
the pull request's state settles it, and where the session cannot reach
GitHub, `git log --oneline origin/main` for a squash subject naming the
branch's ids does. A branch whose pull request is open is live work: leave it.

**Clearing branch refs does not finish the job after a history rewrite.** A
local clone keeps purged content reachable through its release tags, which
still point at pre-rewrite commits until something re-points them by force -
observed 2026-09-06 across `v0.3.7` to `v0.4.4`, against a remote that was
already clean, and `git log --all` is what shows it (`PL-YGF3`):

```bash
git fetch --tags --force origin
```

`bin/docket branch` prints that line itself where it finds a rewritten
history, which is the moment it is wanted; this is for the pass that clears
refs without being on a diverged branch.

**Never delete a remote-tracking ref, by a prune or by name.** A stale
`origin/<branch>` can be the only surviving copy of an item captured on a
branch nobody merged, which is why `fetch_remote` does not prune and what
`stranded` recovers - `PL-HKF4` came within one prune of exactly that.
`.claude/hooks/git/reference-transaction` refuses any git command a session
runs that would delete one, whatever its spelling, and prints the restart
above, which is why `CLAUDE.md` does not state the prohibition (`PL-JK0M`,
`PL-82J5`). `PL-1Q3S` and `PL-PF8H` are the two ways such a ref arises.

## Mode: housekeeping nobody filed

Triggered by the session being about to *do* repository work that no item
names: resolving a merge, clearing a stale `origin/<branch>` ref, a docs
sweep, a lint fix, recovering a stranded item, backfilling a field the store
wants. `CLAUDE.md` § "The queue, and how the project owner works" keeps the
rule in one line, and this mode holds the rest (`PL-Z90G`).

**The rule: file the item first, then start it under its id** — `docket new`,
then **Mode: start an item**, in
`.claude/skills/docket/modes/start.md`. This is the cheap half of a problem the project has
already paid for the expensive half of. `show`, `next`,
`concurrent` and the digest all match ids, so work carrying no id gets a clean
answer from every one of them, correctly and uselessly. Only `flight` lists such
a branch, and without an item it cannot say what the branch is for. And unlike a race between two
sessions starting the same item, which closes the moment one of them pushes,
this stays invisible after *both* have pushed (`PL-CP74`).

**Class it `housekeeping`, and it owes no argument for itself.** The id is
load-bearing; the brief is not. `docket check` excuses a `housekeeping` item
`**Why it matters.**` and `**Done when.**`, so the whole of filing one is:

```bash
bin/docket new "Triage the 12 untriaged captures standing in the queue on 2026-09-19"
bin/docket set PL-CSV0 --priority P2 --effort S --classes housekeeping \
  --touches docs/items --status ready --payoff "..."
```

Filed before the work starts, the capture meets the near-duplicate search on a
clean tree, where all it can search on is what the title names. So
**a title about one item names its id**, as `PL-4CPP`'s did ("Carry PL-54V0's
owner-ratification record across ..."), and an open item already declaring
that item's file is printed under it. `--touches docs/items` on `new` would add
nothing: the store directory names no item, and the search counts it for
nothing (`PL-0HLS`).

`**Problem.**` is what `docket new` writes from the title, and that is the
brief. The two sections that go are the two such a pass cannot answer without
restating the category - "why it matters" is the standing rule above, and "done
when" is what the item records when it closes. That record is still owed, in
one of the forms triage.md § "What shows an item is done, and when it is
recorded" lists: the exemption is the argument, never the proof - and
`payoff:` stands too, for the same reason. It is one line rather than a section, the ranking can still put a
housekeeping item in front of the owner, and "the queue stops carrying twelve
captures nobody can read" is not a restatement of the category.

Two limits. `docket check` refuses the class beside a `debt_classes` entry -
`defect`, `safety`, `science`, `refactor`, `perf` - because debt is the work
that most needs a brief, and a pass that also fixed a defect is two items. And
it is process work, so `docket check` advises against a `P1` band where such
items outnumber the product work.

Measured before it was built: 22 items titled "Triage ..." carrying 1,127 lines
of brief, 12 repeating the same rationale and 2 holding a finding a later
session needs (`PL-TQFB`, project owner, 2026-09-19, ratified, over pointing
the requirement at a standing rationale and over dropping the item altogether -
the second was refused because the id is what the in-flight mark reads). The existing 22 are left as they are; this is
for the next one.

It buys a record as well as visibility. Housekeeping is obvious enough that two
sessions recommend it in the same hour; unfiled, it leaves nothing behind
saying it was already done, so the next session rediscovers it and recommends
it again.

**How small is too small to file is the judgment here, and the line is whether
the work gets a commit of its own.** A rule demanding an item for a one-line
typo fix would convert the queue into a log, which is worse than the collisions
it prevents — so a fix riding inside a commit already led by an item's id is
filed by that id and needs nothing more. A fix that the fix-in-place rule in
`.claude/skills/docket/modes/start.md` admits needs nothing more either, even though it takes a commit of its own:
that commit leads with the current item's id, so every id-matcher still sees
it. File it when it is the reason this session exists, or when it will take a
branch of its own.

**Deleting remote branches is never filed**, even when that is why the session
exists, and neither is clearing this clone's tracking refs for them. Neither
changes anything in the repository, so nothing is filed, claimed or committed,
and no pull request opens (project owner, 2026-09-26, ratified, over filing
branch cleanup as housekeeping with a pull request of its own, `PL-S8LZ`).
`.github/workflows/branch-sweep.yml` deletes finished `claude/*` branches
daily. So the reply runs `python3 tools/branch_sweep.py` and hands the owner
only a branch the sweep keeps that should go anyway (project owner,
2026-09-26, ratified, over a list built by hand, `PL-X8SV`).

The dry run sorts the branches so that only one group needs a look. It checks
each branch against `git ls-remote`, because a session's clone keeps a
tracking ref for every branch deleted since it started. A pull request's own
branch is one of those once GitHub deletes it at merge. The dry run lists
such a branch under "Already deleted on origin", and a branch with no reason
to stay but its 72-hour grace period under "Kept only by the grace period".
The daily sweep deletes that second kind on its own. Neither group is ever
handed to the owner. Only a branch under "Kept", held by something the owner
may want to end, such as a pull request that should be closed, can be. When
the dry run says the remote's branch list could not be read, the reply names
no branch at all (`PL-TL6T`).

No check enforces this. `bin/docket flight` lists a `claude/*` branch ahead of
`main` that carries no id in its name and leads no commit subject with one,
and one whose work outside the queue claims nothing. Housekeeping filed as an
item is claimed like any other work, with `bin/docket claim <id>` before its
first commit. A check in `make check` and CI refused both kinds of branch
until the project owner retired it on 2026-11-21 (`PL-HS2T`).
