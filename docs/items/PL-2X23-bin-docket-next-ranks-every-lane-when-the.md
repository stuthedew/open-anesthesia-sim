---
id: PL-2X23
title: bin/docket next ranks every lane when the project has declared a product focus, so a session has to remember to add the lane
priority: P2
effort: S
status: ready
classes: infra
feature: executable-instructions
touches: subprojects/docket/src/docket/cli.py, subprojects/docket/tests, subprojects/docket/README.md, .claude/skills/docket/SKILL.md, .claude/skills/docket/modes/picking.md, docket.toml
added: 2026-12-26
payoff: a session that asks what is next gets simulator work without having to remember to ask for it
---

**Problem.** bin/docket next ranks every lane when the project has declared a product focus, so a session has to remember to add the lane

**Reproduced 2026-12-26.** `docket.toml` declares `focus = "product"`, and the
session-start digest ranks that lane. A bare `bin/docket next` ranks every lane
and led with `PL-928V`, which no lane places, above the product lane's `PL-VJD2`.

**Why it matters.** `CLAUDE.md`, the front page of the `docket` skill and
`modes/picking.md` each tell a session to type the lane, because the command
ignores the setting. `PL-0D4X` records a session that ran the bare command and
was handed the wrong lane's work.

**Done when.** `bin/docket next` with no lane ranks the lane that `focus`
declares and says so on its first line, `bin/docket next all` ranks the whole
queue, and a project that declares no focus gets the whole queue as before. The
two skill passages that ask for the lane go.

**Generator check.** Not a generator: the item comes from an audit the owner asked for, and each of its rules is a separate fact. No head in `bin/docket generators --misread` states this one.
