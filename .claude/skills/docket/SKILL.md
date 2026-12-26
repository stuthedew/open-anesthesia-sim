---
name: docket
description: Read, add to, and work this repository's development queue in docs/items/. Use it for every queue workflow - choosing what to work on next or what can run at the same time, including when the owner has time and no plan; recording an idea, bug or finding that this session will not fix; turning an idea into items; starting a named item ("let's do PL-K7QX"); running a design round on a needs-decision item; triaging, reprioritizing or grooming; freezing a debt gate or shipping a release; closing an item out; and filing repository work that no item names, such as a merge, a stale ref or a stranded item.
---

# docket

The queue lives in `docs/items/`, one file per item.
`subprojects/docket/README.md` documents the format and the commands. This skill
says when to reach for which, and holds the judgments that the tool leaves to
you. Run everything through `bin/docket <command>`.

**Ask a command rather than reading the store.** `next`, `list`, `check` and
`concurrent` answer questions about the queue. Read an item's file when you
implement it.

## Always

**Check repository state; never recall it.** Run the command against the remote
before you repeat what a state is: `bin/docket show <id>` for an item's status,
`git log origin/main` for what has merged, `git fetch --tags` for what is
tagged, and the pull request's own state for whether it is open. Say what the
check showed when it changes the answer.

Run `make docket` after editing the store. Commit item changes with the work
they describe, because an uncommitted queue is a lost queue.

**A sweep verdict goes in the swept item's brief, not in the reply.** A sweep
checks many open items against the tree and reaches a verdict on each: it still
reproduces, it was solved another way, or its brief overstates what is left.
Write each verdict on an item that stays open into its brief as a dated
paragraph, `**Checked 2026-10-17:** ...`, in the commit the sweep makes. A
reply is deleted with its session (`PL-NGLM`).

**Every item you offer carries its relation to the gate, in whichever mode
names it** (project owner, 2026-09-13, `PL-J790`). That covers a `next` answer,
the closing line of a design round, and the last paragraph of a session that
has just finished something else. `docket next` and `bin/docket show` print the
relation, and `.claude/skills/docket/modes/picking.md` § "Mode: recommend what
to work on" says how to state it.

## The two modes this queue serves

**Ideation** must stay cheap, because it often happens when usage is nearly
exhausted, and an idea lost to a rate limit is the worst outcome available.
Capture with `docket new`, which takes several titles in one call. Take no
detours, and read nothing you were not already reading.

**Implementation** is for spending usage on work: `docket next` picks, and the
session goes deep.

An idea raised mid-session is captured, and the session carries on with its
work. It becomes work only when the owner says so.

## Which file the mode is in

**Read the file for the mode you are in before acting. This table is a
dispatch, not a summary.** Each file carries the judgments and refusals that one
row cannot hold.

| When | Read |
| --- | --- |
| The owner describes something they want; an idea arrives mid-task; or the queue has thinned and a planned milestone is worth scoping | `.claude/skills/docket/modes/ideas.md` |
| A milestone is to be scoped or re-scoped | the `scope-milestone` skill, `.claude/skills/scope-milestone/SKILL.md` |
| A passing thought to record, or a finding this session will not fix; or repository work no item names - a merge, a stale ref, a docs sweep, a stranded item | `.claude/skills/docket/modes/capture.md` |
| "What should we work on next", "I have some time", "what's left", "what is next debt", "what have we forgotten"; or planning a batch that can run together | `.claude/skills/docket/modes/picking.md` |
| About to start a named item | `.claude/skills/docket/modes/start.md` |
| An item at `needs-decision`, or a brief that asks for a decision, before any code is written for it | `.claude/skills/docket/modes/design.md` |
| Untriaged items to fold into the queue, your own new capture's fields included; a grooming pass; recording a generator, or a defect in the machinery that finds them; or recording what shows a closing item's work | `.claude/skills/docket/modes/triage.md` |
| Freezing a milestone's debt gate, or there is finished work to ship | `.claude/skills/docket/modes/release.md` |
| An item's work is done and wants closing out | `.claude/skills/docket/modes/close-out.md` |
| Coordinating a Claude Code Project on this repository, or working a thread its coordinator started | `.claude/skills/docket/modes/coordinator.md` |
