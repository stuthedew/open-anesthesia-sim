---
id: PL-N7N7
title: The owner's goal, the most realistic model that researched best practice supports, is not in the design rules
priority: P2
effort: S
status: done
classes: planning
feature: owner-rules-in-repo
milestone: v0.7.3
touches: .claude/rules/expert-review.md, .claude/skills/scope-milestone/SKILL.md
added: 2026-12-12
closed: 2026-12-12
pr: 2437
filed-pr: 2437
verify: grep -qF 'Recommend the most realistic model that the sources support' .claude/rules/expert-review.md
---

**Problem.** The project owner said, during the v0.8.0 re-scope (PL-VZHT),
"I want it to implement with the most realistic way we can across all body
sizes. Research best practice" (project chat, 2026-12-12 04:29Z), and then
"That is what we are going for in general with this project." (04:32Z). No
rule states this goal. `.claude/rules/expert-review.md` lists "choosing
fidelity appropriate to the learning objective" among the fields a review
covers, and a session could take that as a reason to recommend a simpler
model than the sources support. The scope-milestone skill's step 6 asks for a
recommendation but does not say which way to lean.

**Why it matters.** A session that recommends the simpler model by default
spends one of the owner's answers to get the realistic one back, as happened
with the heavy-patient question in PL-VZHT.

**The change.** Add a principle to `.claude/rules/expert-review.md`, which is
resident and governs the moment an approach is chosen: recommend the most
realistic model that sources read in full support, and say what the sources
cannot cover. Add the same lean to step 6 of the scope-milestone skill.

**Done when.** Both files carry the principle with the owner's words and
date.

**Closed 2026-12-12.** `.claude/rules/expert-review.md` now has the principle
"Recommend the most realistic model that the sources support", with the
owner's words, and step 6 of `.claude/skills/scope-milestone/SKILL.md` points
at it. Files checked for a statement that now disagrees: `CLAUDE.md`
(§ "Proactive expert review and domain best practices" already asks for the
specialist standard and does not ask for less fidelity), `ROADMAP.md`
§ "Development pathway" (its organizing goal gets the owner's wording when
the v0.8.0 section is written, PL-VZHT), `.claude/rules/core-domain.md`,
`.claude/rules/sources-and-docstrings.md` and
`.claude/skills/scope-milestone/writing.md`.

**Generator check.** None found: the heavy-patient question in PL-VZHT was the
one recommendation that leaned simpler than the sources allowed.
