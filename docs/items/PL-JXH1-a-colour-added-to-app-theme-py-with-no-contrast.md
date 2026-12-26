---
id: PL-JXH1
title: A colour added to app/theme.py with no contrast requirement and no exemption passes the contrast check
priority: P2
effort: S
status: ready
classes: infra
feature: executable-instructions
touches: tools/contrast_check.py, tests/unit/test_contrast_check.py, .claude/rules/ui-color.md
added: 2026-12-26
payoff: a new colour cannot reach the screen without its contrast being measured or its exemption stated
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
