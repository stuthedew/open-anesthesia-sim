---
paths:
  - "/src/**"
  - "/tests/**"
---

# Before writing new code, read where it goes and one instance of the pattern

Read `docs/ARCHITECTURE.md` first. Its § "Where new code belongs" routes each
pattern: a compartment, an agent or patient profile, a panel or control, a
rendering of an interpreted value, a chart series. Its § "Tests (`tests/`)" says
which test tree a new test belongs in, and what a case under
`tests/reference/` may import (`PL-39K7`).

## Which bar a test under `tests/` is held to

A test that imports `anesthesia_sim` is the simulator's, and `CLAUDE.md`'s
safety-critical standard applies to it. A test that imports none of it is
apparatus. The rule for it is `.claude/rules/apparatus-standard.md` § "What a
test on this side is for", which does not load on this path by itself, so open
it (`PL-3YRT`).

## Then read one existing instance end-to-end before writing yours

Read one instance whole, and match its structure and naming. Write your own
prose as `.claude/rules/plain-writing.md` says, even where the instance's
sentences are dense. These rules name the instances:

- `.claude/rules/core-domain.md` names the compartment.
- `.claude/rules/sources-and-docstrings.md` names a function that refuses, and
  an error message that says what it refused.
- `.claude/rules/ui-reader.md` names a reference value on screen.

Where no rule names an instance of your pattern, say so in the reply and record
it with `bin/docket new`, rather than picking the nearest match.
