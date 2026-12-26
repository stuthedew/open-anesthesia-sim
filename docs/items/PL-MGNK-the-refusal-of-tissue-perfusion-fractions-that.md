---
id: PL-MGNK
title: The refusal of tissue perfusion fractions that do not sum to 1 leaves out the sum it refused
priority: P3
effort: S
status: ready
classes: defect
feature: executable-instructions
touches: src/anesthesia_sim/core/parameters.py, tests/unit/test_parameters.py, tests/unit/test_patient.py, .claude/rules/sources-and-docstrings.md
deferred-from: v0.8.0 - filed 2026-12-26 from the owner's audit of agent-facing text, after the 2026-12-10 freeze
added: 2026-12-26
payoff: an error about tissue perfusion fractions says what they summed to, so the wrong input can be found
---

**Problem.** The refusal of tissue perfusion fractions that do not sum to 1 leaves out the sum it refused

**Reproduced 2026-12-26.** `require_perfusion_fractions_sum_to_one(0.75)` in
`src/anesthesia_sim/core/parameters.py` raises "tissue perfusion fractions must
sum to 1" and does not say that the sum was 0.75.

**Why it matters.** `.claude/rules/sources-and-docstrings.md` requires a refusal
to state the condition and the value that failed it, so that a rejected input can
be traced. Of the refusals in `core/` that show no value, the audit found this to
be the one that should: Pydantic prints the input for the others that check a
number.

**Done when.** The message gives the sum it refused, spelled the way the other
refusals in `core/` spell a number, NaN included, and tests pin the message for a
sum above 1, a sum below 1 and NaN.

**Generator check.** Not a generator: `PL-T137` fixed the messages in
`core/validation.py`, and this is the one refusal outside that module that it did
not reach.
