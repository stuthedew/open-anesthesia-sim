---
id: PL-TB24
title: End the pause on new workflow mechanisms, at the owner's word of 2026-12-07
priority: P2
effort: S
status: done
classes: housekeeping
milestone: v0.7.0
touches: CLAUDE.md, .claude/skills/docket/modes, docs/maintainer.md, docs/resident-instructions.md, docs/items
added: 2026-12-07
closed: 2026-12-07
pr: 2397
payoff: workflow commands, checks and rules can be built again when they are worth building, without a standing hold
verify: grep -qF 'The pause on new workflow mechanisms ended on 2026-12-07' .claude/skills/docket/modes/triage.md
---

**Problem.** End the pause on new workflow mechanisms, at the owner's word of 2026-12-07

The project owner asked for it in a Projects thread on 2026-12-07 at 16:48Z, in
the words "Stop workflow pause" (project owner, 2026-12-07).

**What the pause was.** From 2026-09-22, while any open workflow-lane item
carried `generator: live`, no new workflow command, check, field or rule was
built unless the owner asked (`PL-KVDK`, narrowed to the workflow lane
2026-10-17). It was stated in `CLAUDE.md` § "What this project is" and in full
in `.claude/skills/docket/modes/triage.md`. No code enforced it: `bin/docket`
and `tools/` only record and rank `generator: live`, and neither reads the
pause.

**What changed.**

1. `CLAUDE.md` loses the pause paragraph and the sentence in § "Prefer
   deterministic tooling over repeated model work" that said the pause
   suspended it.
2. `.claude/skills/docket/modes/triage.md` replaces the full rule with a dated
   paragraph that records its end, and renames its section to § "Generators,
   and how they rank". `.claude/skills/docket/modes/picking.md` and
   `docs/maintainer.md` point at the new name.
3. `docs/resident-instructions.md` records the removal in a section of its own,
   and its table row for the generator rules points at the new name.
4. Two open items whose briefs still named the pause are repaired: `PL-8349`
   (the outside-contributor study), whose constraint said any mechanism it
   recommended waited for the pause to lift, and `PL-2Y1L` (the macOS CI job),
   which said to check the pause before building.

**What stays.** The two endings for a ranking generator, the tier a live
generator ranks in, product focus, and the sentence asking apparatus inflow to
decline are separate rules, and they are unchanged.

**Items the pause held.** No open item has `blocked` status or a `blocked-by`
because of the pause. `PL-8349` was the only open brief that deferred work to
it. `PL-XFDQ` (the Projects plugin probe) is `ready`, and it waits on the owner
enabling the plugin, not on the pause.

**Generator check.** One-off: work the owner asked for.

**Docs checked.** `CLAUDE.md`, `.claude/rules/*.md`, `.claude/skills/docket/`
(every mode), `.claude/skills/pull-request/SKILL.md`, `ROADMAP.md`,
`docs/maintainer.md`, `docs/worker.md`, `docs/apparatus.md`,
`docs/resident-instructions.md`, `docs/WORKING_NOTES.md`, `tools/`,
`subprojects/docket/src/`, and every open item, searched for the pause and the
section name.
