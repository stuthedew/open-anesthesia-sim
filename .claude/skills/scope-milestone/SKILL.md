---
name: scope-milestone
description: Use when a milestone is to be scoped or re-scoped, when the owner asks to scope the next release, and before any session writes a milestone's section into ROADMAP.md. It runs the scoping conversation with the owner, then writes the section and files the build items.
---

# scope-milestone

The owner sends ideas whenever they come, and sessions capture them: on the
roadmap as catalogue entries, and in the queue. Scoping starts from those
ideas. The session groups them into candidate releases, and the owner chooses
the milestone's direction from that grouping: what the milestone is for, such
as the capability it adds or the problem it takes on. The session researches
and recommends everything after that choice, asks the owner about each part,
and writes the milestone into `ROADMAP.md` only once every answer is in. Every
milestone is scoped this way (project owner, 2026-11-27, 2026-12-11 and
2026-12-12). The direction question carries no recommendation, because a
recommended option turns the owner's choice into approval of the session's.
Never ask the owner what a milestone should achieve. Organizing the ideas they
have already given is the session's work (project owner, 2026-12-12,
`PL-R9GW`). Versioning is the session's work too: the session says how many
candidates a version takes and which number it gets, and the owner picks
which candidate (project owner, 2026-12-12).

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
   is due. In `ROADMAP.md`, read § "The timeline" for the next rows and its
   Beyond row, § "Development pathway" for the order after them, every entry
   in § "Planned milestones" that has not shipped, and the previous
   milestone's § "Explicitly out of scope". `bin/docket status` lists the
   open features, and those no milestone names are captured ideas too.
   `grep -l 'blocked-by:.*vX.Y.0' docs/items/*.md` lists the items waiting on
   this milestone. When the milestone already has a section, read it and run
   `bin/docket show ID` for each build item it names.
3. **Group the owner's captured ideas into candidate releases.** Take every
   idea from step 2 that has not shipped, and group the ideas by what a user
   could do once they ship, into at most five candidate releases. When the
   milestone is being re-scoped, its earlier direction is one of them. Group
   only the ideas inside the organizing goal that `ROADMAP.md`
   § "Development pathway" states. An idea beyond that goal, such as an
   intravenous agent or ECMO, waits until the goal is met, and is listed apart
   as a later major update (project owner, 2026-12-12). An idea that must wait for another candidate goes on that candidate's lines
   rather than into a candidate of its own. Write the whole grouping to a
   file in the milestone's shared folder, or into the scoping item where the
   session has no shared folder. Give each candidate its ideas by catalogue
   number or item id, with the owner's words and date wherever an entry gives
   them. List the ideas left out of every candidate, with the reason for each,
   as § "Listing the ideas left out" says.
4. **Lay out the candidates evenly.** Send them in a plain message, because a
   decision card marks one option as recommended. Attach or link the grouping,
   and say in one sentence that it traces every idea to where the owner
   recorded it. Give at most five candidates and "something else", and list
   the ideas left out as § "Listing the ideas left out" says. Tell the owner
   to pick one, and say which candidates can be picked now. A minor version
   marks one capability boundary (`ROADMAP.md` § "Versioning decision"), and
   each candidate is one. One at a time also brings each to the owner's test
   drive soonest. Give each candidate the same four lines, at about the same
   length: what a user can do once it ships, what it rests on and would take,
   what is decided so far, and what is not known yet. Put a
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
      option, and your recommendation with its reason and sources. Recommend
      the most realistic option that the sources support, as
      `.claude/rules/expert-review.md` says (project owner, 2026-12-12). A
      decision card fits here.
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

## Listing the ideas left out

Show the ideas that no candidate takes as a bulleted list, never as a
paragraph (project owner, 2026-12-12). Introduce the list with a complete
sentence that says the order carries no meaning. Use bullets rather than
numbers for the same reason, because readers take a numbered list as steps to
follow in turn. Give each idea one line: its name in bold, its catalogue
numbers in brackets, a colon, and the reason it is left out as a short phrase
with no final period. Keep the reasons about the same length and in the same
grammatical form. Sources: Loranger, "7 Tips for Presenting Bulleted Lists in
Digital Content" (Nielsen Norman Group, 2017); Google developer documentation
style guide, "Lists", on description lists with run-in headings; Digital.gov
plain language guide, "Lists".

Give the later major updates from step 3 a second list in the same form,
under its own heading, so that the owner sees which ideas wait for the
organizing goal and which are only waiting for their turn.

> These ideas are in no candidate, in no particular order:
>
> - **Undo a discarded run** (item 45): placed by you after v0.8.0
> - **Gas-phase conditions in each compartment** (item 39): no displayed
>   value depends on them yet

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

> I've grouped the ideas on the roadmap into candidate releases, listed in
> the order of the timeline's Beyond row. The attached file traces each idea
> to where you recorded it.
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
> 1. Direction: nitrous oxide and the second-gas effect, from your "Go with
>    nitrous" (11 December, 15:52 CST).
> 2. Goal: ... 3. In and out of scope: ... 4. Definition of done: ...
>
> Build items: keep PL-BBBB (the substance generalization); change PL-CCCC
> (the second-gas check) to compare against Epstein's data; drop PL-DDDD
> (agent switching), which is now out of scope; add "Show nitrous oxide's
> concentration effect on the chart".
>
> What the rules decide: ...
