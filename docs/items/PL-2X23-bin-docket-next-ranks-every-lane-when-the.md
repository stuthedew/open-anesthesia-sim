---
id: PL-2X23
title: bin/docket next ranks every lane when the project has declared a product focus, so a session has to remember to add the lane
priority: P2
effort: S
status: done
classes: infra
feature: executable-instructions
milestone: v0.7.7
touches: subprojects/docket/src/docket/cli.py, subprojects/docket/src/docket/config.py, subprojects/docket/src/docket/render.py, subprojects/docket/tests, subprojects/docket/README.md, .claude/skills/docket/SKILL.md, .claude/skills/docket/modes/picking.md, docket.toml
added: 2026-12-26
closed: 2026-12-26
pr: 2469
payoff: a session that asks what is next gets simulator work without having to remember to ask for it
tests: subprojects/docket/tests/test_cli.py::test_next_with_no_lane_ranks_the_lane_the_focus_declares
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

**Built 2026-12-26.** `docket next` given no lane reads `focus`, and its first
line names the lane and says that `docket next all` ranks the whole queue. A
lane named on the command line is used whatever the focus.

`docket next --oldest` given no lane still reads the whole queue. It answers
"what have we forgotten", and the lane that the focus leaves out is where owed
work waits longest.

`CLAUDE.md` still says "picks from `bin/docket next product`". The thread that
owns that file shortens it once this is merged. Until then the two agree.

**Documents checked 2026-12-26.** `.claude/skills/docket/SKILL.md` and
`modes/picking.md` lost the passages that asked for the lane. The README, the
comment on `focus` in `docket.toml` and the field's own comment in `config.py`
say what the key now does. `modes/coordinator.md` asks a thread to run `docket
next` in its lane, which still works. `docs/maintainer.md` names the command and
nothing about a lane.
