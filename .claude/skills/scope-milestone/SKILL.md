---
name: scope-milestone
description: Use when a milestone is to be scoped or re-scoped, when the owner asks to scope the next release, and before any session writes a milestone's section into ROADMAP.md. It runs the scoping conversation with the owner, then writes the section and files the build items.
---

# scope-milestone

The owner chooses each milestone's direction: what the milestone is for, such
as the capability it adds or the problem it takes on. The session researches
and recommends everything after that choice, asks the owner about each part,
and writes the milestone into `ROADMAP.md` only once every answer is in. Every
milestone is scoped this way (project owner, 2026-11-27 and 2026-12-11). The
direction question carries no recommendation, because a recommended option
turns the owner's choice into approval of the session's.

## Write nothing but the record until the owner confirms it

Until the owner confirms the read-back in step 8, the only repository file you
change is the scoping item that holds the answers record. Reading, searching
and research are always allowed. Writing means editing `ROADMAP.md` or
`docs/features.toml`, filing or changing a build item, freezing a debt gate,
and marking a pull request ready. After each question to the owner, end the
turn and wait for the answer.

A milestone counts as scoped only when its answers record holds the owner's
own words choosing its direction. A direction named in a brief, an item or
`ROADMAP.md` is a candidate, whatever those texts call it.

## Steps

Copy these steps into your progress checklist and keep it current. Before
each message to the owner, read the answers record.

1. **Set up the record.** Run `git fetch origin`. File the scoping item with
   `bin/docket new "Scope vX.Y.0 in ROADMAP.md and file its build items"
   --touches ROADMAP.md,docs/items,docs/features.toml`, and claim it. Copy
   `.claude/skills/scope-milestone/answers-record.md` whole into its brief,
   and fill in the milestone's version. Commit and push the item each time the
   record changes, so that a stopped session loses nothing.
2. **Read where the milestone stands.** `bin/docket wave` says which milestone
   is due. In `ROADMAP.md`, read § "The timeline" for the next rows,
   § "Planned milestones" for the catalogue, and the previous milestone's
   § "Explicitly out of scope". `grep -l 'blocked-by:.*vX.Y.0'
   docs/items/*.md` lists the items waiting on this milestone. When the
   milestone already has a section, read it and run `bin/docket show ID` for
   each build item it names. These are the material for the candidates in
   step 4.
3. **Ask what the owner wants the milestone to achieve.** Send one open
   question in a plain message, with no candidates and no recommendation. Use
   these words, with the version filled in:

   > What do you want v0.9.0 to achieve? Tell me in your own words. Once
   > you've answered I'll lay out the candidates the roadmap holds, or I can
   > lay them out now if you'd rather start from a list.

4. **Lay out the candidates evenly.** Send them in a plain message, because a
   decision card marks one option as recommended. Say first which candidates
   the owner's answer matches, quoting their words. Give at most five
   candidates and "something else". Give each candidate the same four lines,
   at about the same length: what a user can do once it ships, what it rests
   on and would take, what is decided so far, and what is not known yet. Put a
   fact that bears on the choice, such as which candidate the timeline lists
   next, on its line for every candidate alike. List the candidates in
   timeline order, then by catalogue number, and say that this is the order.
   End by asking which one they choose.
5. **Take the direction from the owner's choice.** The direction is chosen
   when a message from the owner names a candidate, or describes the
   direction in their own words, as their choice. Record their words exactly,
   with when and where they said them, as `(project owner, DATE)`. Any other
   reply goes by § "Replies that choose nothing".
6. **Settle the goal, then what is in and out of scope, then the definition
   of done.** Each rests on the one before, so ask them in that order, one per
   message. For each one:
   1. Research it first, to the standard of `CLAUDE.md` § "Proactive expert
      review and domain best practices".
   2. Ask it as rule 10 of `.claude/rules/instruction-writing.md` describes:
      the question in a user's terms, what changes for a user under each
      option, and your recommendation with its reason and sources. A decision
      card fits here.
   3. Record the answer as `(project owner, DATE, ratified, over <the
      alternative>)` when the owner took your recommendation, and as
      `(project owner, DATE)` when they chose in their own words.
7. **Report what existing rules decide, and ask nothing about it.** That
   covers the version number, the day the debt gate freezes, entries deferred
   from the previous gate that land on this one, and items whose `blocked-by`
   names the milestone. Say these in the message that carries the next
   choice. Turning the approved scope into build items is yours, as
   `CLAUDE.md` § "The queue, and how the project owner works" says.
8. **Read the whole record back, and write only after the owner confirms
   it.** In one message, show every entry, the build items by title, and the
   consequences from step 7. When the milestone already has build items, mark
   each one keep, change or drop, and mark each new one add. Ask the owner to
   reply "confirmed" or to say what to change. Their confirmation covers only
   what that message showed. Record it as the record's last entry.
9. **Write the milestone from the confirmed record**, by
   `.claude/skills/scope-milestone/writing.md`. Work from the record rather
   than from your memory of the conversation.

After a compaction, invoke this skill again and read the answers record
before your next message.

## Replies that choose nothing

Record every reply from the owner in the answers record, under the question
it answers.

- When a reply answers another question or comments on one detail, record it
  under that question, and ask the unanswered question again.
- When a reply agrees without naming a candidate, such as "sounds good", ask
  which candidate they mean.
- When the owner asks a question, answer it, then ask the unanswered question
  again.
- When the owner says "you pick", name the one candidate you would take and
  why. Take it when they say yes to that named candidate, and record both
  messages.

The same four apply to the goal, the scope and the definition of done in
step 6.

## Re-scoping a milestone

Run every step again. Offer the milestone's earlier direction as one
candidate, described like the others. A frozen debt gate stays as it is,
because the freeze records the debt, not the milestone's scope.

## The answers record

The record's form is `.claude/skills/scope-milestone/answers-record.md`. Fill
each field as its question is settled. The documentation check in `make
check` reads the same file, and refuses a milestone section in `ROADMAP.md`
until an item holds that milestone's record with every field filled.

## Examples

A candidates message, shortened to two candidates:

> Your answer, "I want users to work with more than one agent in a case",
> matches candidates 1 and 2. They are listed in the order of the timeline's
> Beyond row.
>
> **1. Nitrous oxide and the second-gas effect (catalogue items 6 and 7).**
> A user could run nitrous oxide with a volatile agent and see the second-gas
> effect. It would take the substance generalization, so that the patient's
> state can hold more than one substance. Decided so far: it came off the
> timeline on 2026-09-26, to come back once the single-agent setup with
> workspaces is fleshed out. Not known yet: whether that condition is now met.
>
> **2. Agent switching with residual washout (catalogue item 2).** A user
> could switch agents mid-case and watch the first agent wash out. It rests
> on the machine abstraction with interlocks (item 1). Decided so far:
> nothing beyond the catalogue entry. Not known yet: which published washout
> data it would be checked against.
>
> **3. Something else.**
>
> Which one do you choose?

A read-back for a re-scope, shortened:

> Here is everything you have decided for v0.9.0. Reply "confirmed" and I
> will write it into the roadmap and update the items, or tell me what to
> change.
>
> 1. What it should achieve: "I want users to work with more than one agent
>    in a case" (11 December, 15:40 CST).
> 2. Direction: nitrous oxide and the second-gas effect, from your "Go with
>    nitrous" (11 December, 15:52 CST).
> 3. Goal: ... 4. In and out of scope: ... 5. Definition of done: ...
>
> Build items: keep PL-BBBB (the substance generalization); change PL-CCCC
> (the second-gas check) to compare against Epstein's data; drop PL-DDDD
> (agent switching), which is now out of scope; add "Show nitrous oxide's
> concentration effect on the chart".
>
> What the rules decide: ...
