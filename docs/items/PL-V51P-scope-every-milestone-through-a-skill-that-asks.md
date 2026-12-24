---
id: PL-V51P
title: Scope every milestone through a skill that asks the owner for its direction and records the answers
priority: P2
effort: M
status: done
classes: infra
feature: decision-ownership
milestone: v0.7.3
touches: .claude/skills/scope-milestone, .claude/rules/instruction-writing.md, docs/resident-instructions.md, tools/doc_check.py, tests/unit/test_doc_check.py, .claude/skills/docket
added: 2026-12-11
closed: 2026-12-11
pr: 2436
payoff: every milestone's direction is the owner's own choice, recorded in their words, and a roadmap section without that record cannot merge
tests: tests/unit/test_doc_check.py::test_a_scoped_section_with_no_record_fails, tests/unit/test_doc_check.py::test_a_direction_recorded_as_ratified_fails
---

**Problem.** Scope every milestone through a skill that asks the owner for its direction and records the answers

**Asked for by the project owner on 2026-12-11**, in the project thread "Write
the milestone scoping skill": "lets make a scoping rule", then "I'm sorry. I
meant scoping skill", then that it be written to instruction-writing best
practice researched beyond Anthropic's own guide. Earlier the same day the
owner said that this is the scoping process for every milestone: "If you think
this is me requesting a one time deviation then we have problem." On
2026-11-27 they had asked "I want to be involved in scoping process. You make
recommendations but run them by me", and on 2026-12-10 they asked "where did I
help decide on scope rather than just push back".

**Why it matters.** v0.8.0 was scoped on 2026-11-27 (`PL-8NDZ`) from a card
that recommended patient factors, and the owner's reply "Agree with sex coming
out. Search for sources below 1 year old" was read as choosing it. The owner
only commented on a detail of a direction the session had picked. Rules 10 and
14 of `.claude/rules/instruction-writing.md` told the session to lead every
question with a recommendation, so it followed its instructions. Nothing in
the tree could tell a section the owner chose from one they nodded at, because
docket's `is_scoped` asks only for four headings.

**What was built.**

1. The `scope-milestone` skill, `.claude/skills/scope-milestone/SKILL.md`. It
   opens with one open question about what the milestone should achieve, lays
   the roadmap's candidates out evenly in a plain message with no
   recommendation, takes the direction only from the owner's own words, then
   researches and recommends the goal, the in-and-out split and the
   definition of done one at a time. It reads the whole record back and writes
   nothing but the record until the owner confirms it. `writing.md` beside it
   has the writing steps, including how a re-scope keeps, changes or drops the
   build items it already has.
2. The record's form, `.claude/skills/scope-milestone/answers-record.md`,
   which the session copies into the scoping item.
3. `check_scoping_records` in `tools/doc_check.py`. It reads the form from that
   file and fails an unshipped milestone section that `is_scoped` calls
   scoped unless an item holds a record for that milestone with every field
   filled, and with the direction recorded as the owner's own choice, never
   as ratified. v0.8.0 is listed in `SCOPED_WITHOUT_A_RECORD` until its
   re-scope lands. That list only shrinks: the check fails while an entry has
   shipped or has gained a complete record.
4. One sentence in rule 10 that makes the exception for a milestone's
   direction, and rule 14's clause now points at rule 10 instead of restating
   its recommendation and research. `docs/resident-instructions.md` records
   the change.
5. Pointers: the docket skill's dispatch table,
   `.claude/skills/docket/modes/ideas.md`, whose example offer no longer names
   the next milestone, and `.claude/skills/docket/modes/coordinator.md`
   § "Starting threads". The dispatch row for the freeze now says "Freezing a
   milestone's debt gate", because it was the only other place that called
   that step scoping.

**Three choices, put to the owner by the research thread "Research how experts
write agent skills"** (`/mnt/project-files/v0.8.0/skill-writing-research.md`,
its sources in its § 10). The owner answered "agree with best practice".

- A check refuses a milestone section with no complete record (project owner,
  2026-12-11, ratified, over the skill's text alone, which the research found
  is advice a session can skip).
- The resident sentences that told a session to recommend where the skill
  says to ask are rewritten (project owner, 2026-12-11, ratified, over leaving
  them in conflict with the skill).
- The skill is tested with fresh-context runs before its pull request (project
  owner, 2026-12-11, ratified, over shipping it untested).

The owner also said on 2026-12-11 that text written for sessions is settled
by researched best practice and tests, not shown to them for approval.

**How the skill was tested.** Seven moments of a scoping conversation, each
given to a fresh subagent as a dry run that reported its next message, card
and writes: the first turn; an answer that names no candidate ("I want users
to work with more than one agent in a case"); v0.8.0's own reply that
commented on a detail; "sounds good"; a question back ("So add children as a
to do down the road?"); a real choice ("Go with nitrous."); and "confirmed" to
a re-scope's read-back. Without the skill, under the instructions as they
were, four of the seven failed: the first turn attached candidates, and the
next three each put a recommended direction on a card or took the comment as
a choice. With the skill, all seven passed in each of three runs, 21 of 21.
The first round showed that a re-scope's read-back duplicated build items that
already existed, so the skill now marks each one keep, change, drop or add.
The "confirmed" runs showed that a confirmed scope can conflict with
`docs/INTERFACE.md` (the readouts show every compartment), so `writing.md` now
says to write only what does not depend on such a conflict and ask that one
point. How the questions are asked rests on the Pew Research Center's "Writing
Survey Questions" (https://www.pewresearch.org/writing-survey-questions/): a
list of options shapes the answers people give, so an open question on a topic
comes before closed questions on it; on NN/g, Rosala 2024, "Open-Ended vs. Closed Questions"
(the funnel from open to closed); and on NN/g, Schade 2017, "Avoid Leading
Questions". All three were read in full.

**Not built: a change to docket's `is_scoped`.** `bin/docket wave` and the
clearing of milestone-blocked items read it, so making it read the item store
would change what both answer, for every milestone, past and future. The check
holds the condition where a section is written, which is the moment it can be
wrong.

**Left for later:** `ROADMAP.md` § "The cadence" beat 1 and § "Writing a
milestone entry" still describe scoping without the skill. They are edited
once the v0.8.0 re-scope lands, as `PL-J5N2` (pointing the roadmap's scoping
passages at the skill).

**Generator check.** A one-off: a process the owner set in their own words,
not a fact that a reader misread.

**Done when.** The skill, its form and its writing steps are in the tree, the
check refuses a section with no complete record, rule 10 carries the
exception, each place that starts scoping points at the skill, and `make
check` passes.

**Docs checked 2026-12-11.** Read for statements this change makes untrue:
`CLAUDE.md` § "Working with the project owner" and § "The queue, and how the
project owner works", whose sentence on decomposition the skill's step 7
agrees with; rules 10 and 14 of `.claude/rules/instruction-writing.md`;
`.claude/rules/rule-routing.md`; `.claude/skills/docket/SKILL.md`;
the files `ideas.md`, `coordinator.md`, `release.md`, `triage.md`
(milestone-blocked items), `design.md` and `picking.md` under
`.claude/skills/docket/modes/`;
`docs/maintainer.md`; `docs/worker.md`; and `ROADMAP.md` § "The cadence" and
§ "Writing a milestone entry", which `PL-J5N2` changes once the v0.8.0
re-scope lands.
