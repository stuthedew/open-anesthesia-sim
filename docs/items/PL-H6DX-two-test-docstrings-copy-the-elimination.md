---
id: PL-H6DX
title: Two test docstrings copy the elimination comparison tables, and nothing holds them to the documents
priority: P3
effort: S
status: ready
classes: defect
feature: executable-instructions
touches: tests/reference/
deferred-from: v0.8.0 - captured after the freeze; the two copies agree with the documents today, and no displayed value depends on them
added: 2026-12-26
filed-pr: 2467
payoff: a developer reading a published-data test sees the distances the model gives now
---

**Problem.** Two test docstrings copy the elimination comparison tables, and nothing holds them to the documents

**Why it matters.** The two tables say how far the model's five-minute
elimination ratio is from the measurements in volunteers, once as the
simulator ships and once with an open circuit. A session that changes the
model updates the figures where a test fails, and a docstring fails nothing.
The copy then states a distance the model no longer gives, and the next reader
of the test takes it for the measured result.

**Evidence, 2026-12-26.** `tests/reference/test_published_wash_in_and_elimination.py`
holds both tables in docstrings:
`test_five_minute_elimination_ratio_regression_pin` prints the model's ratio,
the published mean and the distance for all four cohorts, and
`test_five_minute_elimination_ratio_without_rebreathing_regression_pin` prints
the shipped and open-circuit distances beside the published mean.
`docs/VERIFICATION.md` prints the same two tables in its section "Published
wash-in and elimination validation test", and `docs/MODEL.md` prints the
elimination table in "Elimination at five minutes: does not agree".
`PL-0VBB` added `tests/reference/test_published_comparison_tables.py`, which
holds every figure those documents print to the values the tests expect. No
check reads the docstring copies.

The same file carried a third copy, of the early wash-in table, and it had
already drifted: its desflurane row omitted the +1.71 SD at 7.5 minutes that
`docs/MODEL.md` prints, because the complete row does not fit in 100 columns.
`PL-0VBB` removed that table from the docstring and left a sentence pointing to
the two documents, whose copies a test now reads. That is the first of the two
routes below, taken for one of the three copies.

**Generator check.** None. It is a missing comparison, of the same kind the
audit of `PL-DNNK` found, and this one turned up while `PL-0VBB` was being
built. `PL-KHZM` (the time constants, closed), `PL-0VBB` (the comparison
tables) and `PL-WLBJ` (the source-tier counts) are the other three. Each is
one place where a printed figure has nothing holding it to the model, and the
fix is a reader test for that place.

**What to do.** Decide whether a test docstring should print a table of
results at all, now that a test holds the documents' copies. Two routes:
replace each table with a sentence saying what the test asserts and a pointer
to the document's section, or read the docstrings in
`tests/reference/test_published_comparison_tables.py` as that file reads the
documents. The first removes the copy, which is what `CLAUDE.md` asks for a
shared fact. The second keeps the figures in front of a developer reading the
test, at the cost of a check that has to parse a docstring.

**Done when.** Changing one digit of either elimination table, in a document or
in a docstring, fails a test; or no docstring in that file prints a table of
results.
