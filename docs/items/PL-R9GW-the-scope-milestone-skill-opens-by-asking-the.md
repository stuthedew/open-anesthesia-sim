---
id: PL-R9GW
title: The scope-milestone skill opens by asking the owner what the milestone should achieve, when the owner's ideas are already captured on the roadmap and grouping them into candidate releases is the session's job
status: untriaged
feature: planning-cadence
touches: .claude/skills/scope-milestone, .claude/skills/docket/modes/ideas.md
added: 2026-12-12
filed-pr: 2437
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
