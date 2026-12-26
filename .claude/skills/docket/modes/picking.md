# docket: picking

Read this when the question is what to work on next, or when planning a batch
of items that can run at the same time.

## Mode: recommend what to work on

Triggered by "what should we work on next", "I have some time", "what's left",
"what is next debt", "what have we forgotten".

```bash
docket wave            # which beat of the plan is due - read this first
docket status          # features first - lead with this
docket next            # the specific next item, with its reason, in the lane `docket.toml`'s `focus` declares
docket next product    # ...the simulator only
docket next workflow   # ...the apparatus only
docket next all        # ...the whole queue, with the lane of its answer
docket next --oldest   # owed work longest-waiting first - "what is next debt"
docket picks           # "what's left": the gate's open work by feature, and the build that can start
```

**Start above the queue.** `docket wave` says where the project stands on the
roadmap: the version, the step of the release train, the frozen debt gate and
how much of it is closed. The queue cannot answer that. Where the step and the
top of the queue disagree, say so rather than following the queue: the step is
what the plan says, and only the project owner moves the plan forward. `wave`
prints counts and gives no verdict, so whether a gate should open early, or a
milestone is scoped well, is yours to add.

Then answer in this order:

1. **The recommendation**, in one line: "I'd take `PL-K7QX` (decide what the
   interface shows after a halted step)."
2. **Where the release stands**, in two or three sentences of prose. Name the
   release being built and what it is for, what is left of it, and what closing
   it unblocks. For example: "v0.3.0 is the foundation release — no new
   capability, just Gate 0's inherited backlog. Eight of its twenty entries are
   open: four core-correctness items wanting the strongest model, and the four
   `core-boundaries` refactors. Closing it opens v0.4.0, the teachable case."
3. **The choice, by feature.** "We could finish chart-readout — two items left,
   both small — or start vaporizer-controls, which is four. Outside those,
   PL-026 is safety-tagged and wants doing regardless." Nobody chooses what to
   do next by reading twenty item titles. Name specific items once a direction
   is picked, or when something individually urgent outranks the grouping.

Lead with the answer `docket next` gives, and add the judgment that the tool
cannot have: whether the item is still real, whether its placement is right
about a milestone whose prose the tool cannot read, and how it fits what the
owner said they were trying to do.

**`docket next --oldest` answers "what is next debt" and "what have we
forgotten"** (`PL-Q89J`). Its picks are usually off the gate, so offer them
under the off-gate rule below, and name the plan's own pick, which its last line
prints. An old brief can describe code that has since moved, so read it against
the tree before starting it.

**`bin/docket generators` answers "are the generators dealt with?"** Fixing a
generator closes its head and leaves its members owed, so a head that reads
`done` can sit over a cluster that is mostly open (`PL-XF5V`).
`.claude/skills/docket/modes/triage.md` § "Generators, and how they rank" says
what to do on finding one, including a defect in the machinery that finds them.

### Lanes

**A prompt that names a lane has already asked for it.** "Next workflow item",
"what's next on the simulator", "workflow lane": run `docket next workflow` or
`docket next product` as the first command, and stay in that lane (`PL-0D4X`).
Otherwise run `docket next` as it is, or name a lane where another session is
running. The owner runs two sessions at once so that one can take the simulator
while the other takes the apparatus.

**Say what the lane set aside.** `next` prints the items that need both halves,
and the items that declare no `touches`. Give the count with the pick:
"PL-K7QX is the workflow lane's pick; three items span both halves and are
waiting for a session that can take the lot."

### How to offer an item

**Give its relation to the gate.** `docket next` prints it under each item, and
`bin/docket show` prints it on the `plan:` line. It is one of four: on the
gate, placed in a later milestone, ruled out by the milestone, or placed
nowhere. "Placed nowhere" means that no milestone *section* places the item. A
row of the timeline table may still name it, so read the row for the current
step before you say that the roadmap is silent.

**Say what the work buys, in consequence terms, before naming what it does**
(project owner, 2026-09-19). Lead with what closing the item changes for the
owner: it gets faster, fewer bugs reach `main`, a check stops lying, a release
stops needing a person to remember a step. Name the mechanism second, in one
clause:

> `PL-XZD0` (nothing reconciles CI's checks against the required list) - stops
> a renamed CI job silently leaving pull requests waiting forever on a check
> that can never arrive. It has happened twice. P2, not on the gate.

This matters most for a **workflow-lane** item, because the owner has no other
way to judge one.

The item's `payoff:` line holds that sentence, so offer it as written
(`PL-WYKF`). When an item has none, write it as you start the item. `docket
check` can only see that the line exists, so check yourself that it states a
consequence and does not restate the title:

```bash
bin/docket set PL-XZD0 --payoff "stops a renamed CI job leaving pull requests \
  waiting forever on a check that can never arrive"
```

**Give a reason of your own for the pick.** `docket next` sorts by band,
placement and feature progress, and that is not an argument that the work is
worth doing now. If you cannot say what an item buys, say so, and offer the
next one.

**Say when an item is off the gate, and why it goes first anyway.** These
grounds are enough: a `P0`; a finding that is `safety` or `science`, or whose
problem predates the freeze, which `ROADMAP.md` excepts; and friction that
compounds, as `CLAUDE.md` defines it. Being the obvious next step of the
conversation is not one. Where none of the grounds hold, say plainly that the
item is off the gate, and let the owner weigh it.

**Keep process work out of P1**, however annoying it is. The band means that a
clinician could be misled. `docket set` pins a live generator to P1 on its own,
and that is the one exception (project owner, 2026-09-27, `PL-06JJ`).

**Use the model and the effort that `docket next` prints**, for the change and
for its review. Say so before work starts, because a model switch mid-session
costs a cold cache.

### When a fresh session should take it

When this session is only long, reset it in place: push, then ask for
`/compact` (`.claude/skills/docket/modes/start.md` § "Check the spend before
starting, and reset in place", `PL-YJG1`). Recommend a **fresh session** when
this one was about something else. Give the exact line to paste, on its own,
with the id and title verbatim, because that message names the next session
and its branch:

```text
PL-K7QX Decide what the interface shows after a halted step
```

**Where this session holds a claim on the item, the line carries the takeover
too.** Without it, the fresh session's `bin/docket claim` refuses while this
branch's claim is live. The owner pasting it is the owner's word that `--over`
needs:

```text
PL-K7QX Decide what the interface shows after a halted step. Claim it with: bin/docket claim PL-K7QX --over claude/this-branch-name --reason "handed off by the session that held it"
```

## Check the other sessions before recommending work

**Before recommending repository work - an item to start, or work that carries
no item id - check whether another session is already on it or has asked for
it.** `bin/docket` sees another session only once that session has pushed a
claim, and a release cut, a tag, a merge or a branch deletion has no id until
somebody starts it (`PL-66FP`, two sessions cut the same release).

Call `list_sessions` from the `claude-code-remote` MCP server (`mine: true`,
`limit: 8`), and read `post_turn_summary.needs_action` in the `RUNNING` and
`IDLE` rows. Where one already asks for what you were about to recommend, name
that session instead. Finding nothing proves nothing, because a session still
in its turn has not written its line yet. `list_sessions` leaves out Projects
threads, so a session outside the Project starts nothing that the Project's
Order list reserves (`PL-DR3G`).

## Mode: work several items at once

Triggered by "can we do these together", or by planning a batch.

```bash
docket concurrent            # a batch that can run together
docket concurrent --in-scope --limit 4   # four of them from the step's scope: the gate's entries while one is open
docket concurrent PL-K7QX    # what can run alongside this one
```

**Report what it rules out, never what it certifies.** A declared overlap
proves contention. No overlap proves only that nobody foresaw a collision, and
an item with no `touches` has not been analysed at all, so fill its `touches`
in. The `<id>` form also lists what the branches in flight have already
changed. That is stronger evidence, so report it separately, and say that a
clean list means no branch has touched these files *yet*.

**Read the tier, not merely the presence of a conflict.** Only "Cannot run
alongside" refuses the work. "Shares a file" and "Same area only" say what to
sequence: both items can start, and the smaller change lands first
(`PL-VRMK`).

**Builders in one container share its scratch folder, its cores and its
turn.** Write these three rules into every builder's brief, since no checked-in
brief carries them.

1. **Give each builder its own scratch files.** Name a subfolder of the
   scratchpad after the builder's item id, such as `<scratchpad>/pl-k7qx/`,
   and have it write its pull request body, its verify log and every other
   file there (`PL-5PL5`).
2. **Run every long command in the foreground.** A subagent is not woken when
   its background command finishes, so it would end its turn with tested work
   unpushed (`PL-9K28`). Brief it to run anything that takes minutes in the
   foreground, with the Bash tool's `timeout` at its 600,000 ms maximum. A
   command that can take longer is the parent's to run.
3. **Run one full suite at a time.** One `make check` already uses every core,
   and four at once take longer than four in turn (`PL-GH8L`). So builders
   iterate on the tests their change reaches and on the fast linters. The parent
   runs `make check` and `bin/docket verify --self` on each finished branch, one
   branch after another.
