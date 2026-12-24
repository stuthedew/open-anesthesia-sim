---
id: PL-R9GW
title: The scope-milestone skill opens by asking the owner what the milestone should achieve, when the owner's ideas are already captured on the roadmap and grouping them into candidate releases is the session's job
priority: P2
effort: S
status: done
classes: planning
feature: planning-cadence
milestone: v0.7.3
touches: .claude/skills/scope-milestone, .claude/skills/docket/modes/ideas.md
added: 2026-12-12
closed: 2026-12-12
pr: 2437
filed-pr: 2437
verify: grep -qF 'Never ask the owner what a milestone should achieve' .claude/skills/scope-milestone/SKILL.md
---

**Problem.** Step 3 of the `scope-milestone` skill (PL-V51P, #2436) told the
session to open scoping with one open question: "What do you want v0.9.0 to
achieve?" The v0.8.0 re-scope (PL-VZHT) sent it on 2026-12-11. The owner
rejected it on 2026-12-12 01:15Z, in the project chat:

> This is awful. remember the whole idea was a send you ideas at all times,
> and then you help me me organize them into a schedule. See all the rolling
> wave discussion. Radar o'reilley analogies etc. Why did we do all that for
> you to just turn around and say what do we do?

**Why it matters.** The owner sends ideas whenever they come, and sessions
capture them: an idea not ready to build is a line in `ROADMAP.md`
§ "Planned milestones", and a specific change is a queue item
(`.claude/skills/docket/modes/ideas.md`). `CLAUDE.md` § "The queue, and how
the project owner works" gives the owner direction and the session
everything that makes it real, decomposition included. An open question
hands that organizing work back to the owner and ignores the ideas already
recorded.

**The change.** Scoping now opens with the session's grouping of the owner's
captured ideas into at most five candidate releases, in the roadmap's own
order, each idea traced to its catalogue entry and the owner's dated words,
with the full grouping written to the milestone's shared folder. The owner
picks one or names something else. The direction still carries no
recommendation (rule 10 of `.claude/rules/instruction-writing.md`), and the
goal, scope and definition of done are still recommended and asked one at a
time after it. The answers record drops its open-question section, and
`.claude/skills/docket/modes/ideas.md` stops promising to start with the
open question.

**Done when.** `.claude/skills/scope-milestone/SKILL.md` has no open
question to send, and step 3 groups the captured ideas.

**Generator check.** None found. One skill step, written on 2026-12-11 in
PL-V51P, produced this finding, and no other open item traces to it.

**Closed 2026-12-12.** Step 3 of `.claude/skills/scope-milestone/SKILL.md`
now groups the owner's captured ideas into candidate releases, step 4 sends
them with the grouping file, and the opening says never to ask the owner what
a milestone should achieve. `.claude/skills/scope-milestone/answers-record.md`
dropped the open-question section, so the direction is section 1, and
`tests/unit/test_doc_check.py` names it so.
`.claude/skills/docket/modes/ideas.md`'s example and paragraph now promise
the grouping. Files checked for the old wording:
`.claude/skills/scope-milestone/SKILL.md`,
`.claude/skills/scope-milestone/writing.md`,
`.claude/skills/scope-milestone/answers-record.md`,
`.claude/skills/docket/modes/ideas.md`,
`.claude/skills/docket/modes/coordinator.md`,
`.claude/rules/instruction-writing.md` (rule 10 still asks the direction with
no recommendation, which holds), `CLAUDE.md` and `docs/maintainer.md`.

**Added 2026-12-12 02:12Z, before merge.** The owner asked how many
candidates a version should take, and handed versioning to sessions: "i want
you to keep me on track for versioning (really, you handle all the
versioning) so you tell me to pick however many of these categories for this
version, and then we do it, and repeat". Step 4 now tells the owner to pick
one candidate and says which can be picked now, and the opening says that
the session sets how many candidates a version takes. Sources read in full
on 2026-12-12: `ROADMAP.md` § "Versioning decision", where a minor number
marks one capability boundary; Semantic Versioning 2.0.0
(https://semver.org/), which sets no size for a release; DORA, "Working in
small batches" (https://dora.dev/capabilities/working-in-small-batches/,
updated 2025-12-08), which warns that regrouping small batches before release
delays feedback; and Shape Up chapters 7 and 8
(https://basecamp.com/shapeup/2.1-chapter-07,
https://basecamp.com/shapeup/2.2-chapter-08), where a team takes one project
a cycle and bets only one cycle ahead.

**Added 2026-12-12 02:14Z, before merge.** The owner said the ideas left out
of every candidate read as "just a paragraph" and asked for the format that
best practice gives a list of items. The new § "Listing the ideas left out"
gives it: a bulleted list introduced by a complete sentence, one line per
idea with a bold name, its catalogue numbers, a colon and a short reason.
Sources read in full on 2026-12-12: Loranger, "7 Tips for Presenting Bulleted
Lists in Digital Content" (Nielsen Norman Group, 2017); Google developer
documentation style guide, "Lists"; Digital.gov plain language guide,
"Lists".

**Added 2026-12-12 02:20Z, before merge.** The owner set a standing direction:
"we are tabling anything not related to the pure inhalational anesthesia
simulator until we have a mature program, gui etc.", with interface work
still on the table and the rest coming later "as major updates" (project
owner, 2026-12-12). Step 3 now groups only the ideas inside the organizing
goal that `ROADMAP.md` § "Development pathway" states, and § "Listing the
ideas left out" lists the ideas beyond it apart, as later major updates. The
skill points at the roadmap rather than restating the goal, so that the
roadmap stays the one place it is stated. The re-scope's step 9 writes the
owner's wording into that section (PL-VZHT).
