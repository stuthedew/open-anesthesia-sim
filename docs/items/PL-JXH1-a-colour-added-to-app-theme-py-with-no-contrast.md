---
id: PL-JXH1
title: A colour added to app/theme.py with no contrast requirement and no exemption passes the contrast check
priority: P2
effort: S
status: done
classes: infra
feature: executable-instructions
milestone: v0.7.6
touches: tools/contrast_check.py, tests/unit/test_contrast_check.py, .claude/rules/ui-color.md, docs/apparatus.md
added: 2026-12-26
closed: 2026-12-26
pr: 2463
payoff: a new colour cannot reach the screen without its contrast being measured or its exemption stated
tests: tests/unit/test_contrast_check.py::test_a_colour_no_table_names_fails_the_build
---

**Problem.** A colour added to app/theme.py with no contrast requirement and no exemption passes the contrast check

**Reproduced 2026-12-26.** With `PROBE_COLOR = "#FEFEFE"` added to
`src/anesthesia_sim/app/theme.py`, `tools/contrast_check.py` still reports 0
errors.

**Why it matters.** `.claude/rules/ui-color.md` says that such a colour "is
unchecked while looking checked", and asks each session to add the entry. A
colour that nobody declared can reach the screen at a contrast a user cannot
read.

**Done when.** `tools/contrast_check.py` refuses a colour in `app/theme.py` that
no entry in `REQUIREMENTS` measures and no entry in `EXEMPT` names, following an
alias to the colour it names. The rule in `ui-color.md` keeps the part that is a
judgment: which background and criterion are the right ones.

**Generator check.** Not a generator: the item comes from an audit the owner asked for, and each of its rules is a separate fact. No head in `bin/docket generators --misread` states this one.

**Built 2026-12-26.** `check_every_colour_is_named` in `tools/contrast_check.py`
refuses a colour in the theme that neither table names. `make check` and CI
already run that tool. The shipped theme needed no new entry. Its four unnamed
constants are aliases of colours that are named: `CONTROL_MARK_COLOR`,
`PREVIEW_REGION_COLOR`, `WASH_IN_COLOR` and `EQUILIBRIUM_LINE_COLOR`. A constant
that writes a measured value out again is refused, because only an alias says
that the two are one colour.

One entry satisfies the check. A colour drawn on a second surface that nobody
declared is still measured by nothing there, and judgment 1 of
`.claude/rules/ui-color.md` now asks for that alone.

**Documents checked 2026-12-26.** `.claude/rules/ui-color.md` judgment 1 lost the
instruction that the check replaces. `docs/apparatus.md` names the new refusal.
The descriptions of the tool in `docs/INTERFACE.md`, `docs/VERIFICATION.md` and
`ROADMAP.md` say nothing that this changes.
