# docket: capture

Read this when something needs recording - a passing thought, a finding this
session will not fix - or when the session is about to do repository work that
no item names.

## Mode: capture

Triggered by the owner raising a passing thought they are not developing, or
by a finding this session makes that it will not fix.

`.claude/skills/docket/modes/start.md` § "Fix a small defect in place" decides
whether this session may fix a finding instead. Everything below is about a
finding that is being recorded.

```bash
docket new "The induction curve looks wrong at low flows"
```

Do not ask whether to record a finding. Write the brief into the item if the
context is live, because it is cheap to write now and expensive to reconstruct
later, but never let a missing brief stop the capture. Append it below the
`**Problem.**` line that capture wrote (`PL-D188`). Commit the new item on its
own, so that it survives an abandoned branch.

**A passing thought is captured at once, and an idea being designed is not yet
captured.** "The induction curve looks wrong at low flows", dropped in passing,
is recorded immediately, because the owner has moved on. An idea being worked
through with you is still changing, and `.claude/skills/docket/modes/ideas.md`
§ "Mode: turn an idea into work" has it. If unsure, ask yourself whether the
next reply is likely to change what the item says: if it is, propose rather than
create.

**A finding that completes a frozen or in-progress item is not a new item.**
Work the two together, on one branch, and close them together. A freeze closes
new behavior and features, not the completeness of a fix (`ROADMAP.md` § "The
gate is a snapshot, not a moving target").

Where a thread is still open when the session ends, update
`docs/WORKING_NOTES.md` too, but only for a thread that spans more than one
item, outlives its item, or has none. One item's own reasoning goes in that
item, at any length.

Where the branch carries only item files, it opens its pull request at its
first push and arms auto-merge, as `.claude/skills/pull-request/SKILL.md` says.

### Findings that belong together

**A diagnosis that produces more than one item files them under one
`feature:`, in the same call.** The project owner tracks problems rather than
ids, and `feature:` is the store's only grouping: ungrouped items are ranked
and reported as unrelated work (`PL-N638`).

```bash
docket new --feature session-start-cost \
  "Attribute the session-start hook's wall-clock cost to a stage" \
  "Replace the per-blob git show fan-out with one git cat-file --batch" \
  "Memoize the runner: 82 of 192 git subprocesses are exact duplicates"
```

`docs/features.toml` lists every feature with one line on what belongs in it.
Join an existing feature when its line covers the work. Start a new one only
for a goal that two or more items share, and add its line to the file first
(`PL-Q3BN`). Give a lone finding no feature. `docket new` with no `--feature`
prints the three features the title reads most like; take one only where its
line fits (project owner, 2026-11-22, ratified, over each session naming
features freely, `PL-LRWK`).

**Name a feature for what completes.** It is a group whose end the owner would
notice, such as `session-start-cost` at 5 items or `core-boundaries`, closed at
6. A standing theme, such as developer tooling, never finishes (`PL-S0MB`).
Anything release-sized is a `ROADMAP.md` milestone. Moving an item into a
feature has two effects: a small feature outranks a large one inside its band,
and `docket gate --feature <name>` splits the store's debt by the same field
(`PL-RFHH`).

**A review, audit or survey that files what it finds runs under an item of
its own, marked as a sweep, before its first finding is filed.** Capture it
with `bin/docket new`, write what it looks for with `bin/docket set <id>
--sweep "..."`, and lead each commit that files its findings with its id. Keep
the sweep open until the last finding is filed. `bin/docket inflow` counts the
findings as ordinary inflow otherwise (`PL-40ZB`).

### Recover work that is only on a branch

**Run `bin/docket stranded` before you act on the digest's line about it**,
because the digest is written once, at session start, and the item may have
merged since. A recovery then overwrites the merged copy with an older one
(`PL-KBFN`). The command prints what to do for each kind:

- **An item that exists only on a branch**: it prints the `git checkout` line,
  or the pull request that carries the item, in which case wait for the merge
  (`PL-MTHC`). It cannot tell live work from an abandoned branch, so that
  judgment is yours. Leave a branch that someone is working. From one that
  nobody will merge, restore the file, commit it on its own, and say in the
  reply which branch it came off.
- **An item that `main` already holds, edited on a branch**: it prints a `git
  diff`. Read it and carry across what is worth keeping, by hand. A section
  appended to a brief is usually carried whole (`PL-KSCW`).
- **A commit pushed after its pull request merged**: restart the branch on
  `main` and carry the commit forward as a new pull request, as below
  (`PL-3D2M`). `bin/docket branch` says the same while you still hold the
  commit.

**Confirm the merge before you restart a branch**, because the restart discards
what the branch held. Look at the pull request's state, or at `git log --oneline
origin/main` for a squash subject naming the branch's ids. A branch whose pull
request is open is live work: leave it (`PL-5TRV`). `<branch>` is the branch
that `stranded` named, and `<commit>` each commit it named:

```bash
git fetch origin main
git checkout -B <branch> origin/main
git cherry-pick <commit>
git push -u origin <branch>
```

Where the remote still holds the old branch, that push is rejected as behind
it. Never force it, because GitHub refuses a forced push on every branch
(`PL-39Y1`). Check that every commit `git log --oneline
origin/main..origin/<branch>` lists is either on `main` or carried by the
cherry-pick. Then end the reply by asking the project owner to archive and
delete the old branch, with the owner's push below filled in, and push again
once it is gone.

**A session deletes no branch on the remote, and no remote-tracking ref.**
`.github/workflows/branch-sweep.yml` archives and deletes finished `claude/*`
branches daily (`PL-X8SV`). A stale `origin/<branch>` can be the only surviving
copy of an item (`PL-JK0M`). Name a branch to the project owner in only two
cases: the restart above is waiting for it to go, or `python3
tools/branch_sweep.py` lists it under "Kept", held by something the owner may
want to end. Then give them the push that archives and deletes it, with the
branch and the full forty-character tip that `git ls-remote origin
refs/heads/<branch>` prints:

```
git fetch origin <branch> && git push --atomic --force-with-lease=refs/heads/<branch>:<tip> origin <tip>:refs/archive/<branch>/<tip> :refs/heads/<branch>
```

It copies the tip to `refs/archive/<branch>/<tip>` first, so the branch can be
restored (`docs/maintainer.md` § "Sweep branches now, or restore one the sweep
deleted").

After a history rewrite, a clone's release tags keep the purged content
reachable until `git fetch --tags --force origin` moves them (`PL-YGF3`).

## Mode: housekeeping nobody filed

Triggered by the session being about to *do* repository work that no item
names: resolving a merge, a docs sweep, a lint fix, recovering a stranded item,
backfilling a field the store wants.

**The rule: file the item first, then start it under its id** — `docket new`,
then **Mode: start an item**, in `.claude/skills/docket/modes/start.md`. Every
command that looks for work in flight matches ids, so other sessions cannot see
work that has none, even after it is pushed (`PL-CP74`).

**Class it `housekeeping`, and it needs no argument for itself** (project owner,
2026-09-19, ratified, over pointing the requirement at a standing rationale and
over dropping the item altogether, `PL-TQFB`). `docket check` then excuses
`**Why it matters.**` and `**Done when.**`. It still needs its `payoff:` line,
and a record of what shows it is done when it closes (triage.md § "What shows
an item is done, and when it is recorded"):

```bash
bin/docket new "Triage the 12 untriaged captures standing in the queue on 2026-09-19"
bin/docket set PL-CSV0 --priority P2 --effort S --classes housekeeping \
  --touches docs/items --status ready --payoff "..."
```

**A title about one item names its id**, as in "Carry PL-54V0's
owner-ratification record across ...", because the near-duplicate search reads
the title (`PL-0HLS`). A pass that also fixes a defect is two items. Keep it
below `P1`, because it is process work.

**File it when the work gets a commit of its own.** A one-line fix that rides
inside a commit already led by an item's id needs nothing more, and neither
does a fix that the fix-in-place rule in
`.claude/skills/docket/modes/start.md` admits.

**Deleting remote branches is never filed, claimed or committed**, even when
that is why the session exists, and neither is clearing this clone's tracking
refs for them (project owner, 2026-09-26, ratified, over filing branch cleanup
as housekeeping, `PL-S8LZ`). Run `python3 tools/branch_sweep.py` and hand the
owner only a branch under "Kept" that should go anyway. The other groups in its
output need nobody. Where it says that the remote's branch list could not be
read, name no branch at all (`PL-TL6T`).
