---
id: PL-0VBB
title: No check compares the model's own results in the published-comparison tables of docs/MODEL.md and docs/VERIFICATION.md with the tests that produce them, so a changed figure passes
priority: P2
effort: M
status: done
classes: defect
feature: executable-instructions
touches: docs/MODEL.md, docs/VERIFICATION.md, tests/reference/
deferred-from: v0.8.0 - captured after the freeze, and the figures are right today; best done before the patient model changes them
added: 2026-12-26
closed: 2026-12-26
pr: 2467
filed-pr: 2454
payoff: a reader of the model's comparison with volunteer measurements always sees what the current model gives
tests: tests/reference/test_published_comparison_tables.py::test_the_model_document_prints_the_published_wash_in_measurements, tests/reference/test_published_comparison_tables.py::test_the_verification_document_prints_the_published_wash_in_measurements, tests/reference/test_published_comparison_tables.py::test_the_verification_document_prints_the_published_elimination_measurements, tests/reference/test_published_comparison_tables.py::test_the_model_document_prints_the_pinned_elimination_ratios, tests/reference/test_published_comparison_tables.py::test_the_verification_document_prints_the_pinned_shipped_ratio, tests/reference/test_published_comparison_tables.py::test_the_verification_document_prints_the_pinned_open_circuit_ratio, tests/reference/test_published_comparison_tables.py::test_the_model_document_prints_the_early_wash_in_distances, tests/reference/test_published_comparison_tables.py::test_the_model_document_prints_desfluranes_early_wash_in
---

**Problem.** No check compares the model's own results in the published-comparison tables of docs/MODEL.md and docs/VERIFICATION.md with the tests that produce them, so a changed figure passes

**Why it matters.** These tables say how far the model is from measurements in volunteers. If a change to the model moves a result and only the test is updated, the document goes on stating the old distance. A reader would then judge the model by a number it no longer gives.

**Evidence, 2026-12-26.** The five-minute elimination ratio for sevoflurane, 0.2328 (+3.79 SD), was changed to 0.2338 (+3.89 SD) in `docs/MODEL.md`. `tools/doc_check.py`, `tests/unit/test_doc_check.py` and nine test files that read the document all passed, 1,626 tests in all. `tests/reference/test_published_wash_in_and_elimination.py` holds 0.2328 as an expected value, and nothing compares the two. The audit of `PL-DNNK` changed 300 printed figures in the four specifications by one digit each, and the checks noticed 86.

**What to do.** Add tests that read these tables and compare each model result with the value the published-data tests expect, as `tests/reference/test_time_constant_figures.py` does for the time constants. Start with the wash-in and elimination tables, which `docs/MODEL.md` and `docs/VERIFICATION.md` both print.

**What this does to an earlier decision.** The design round of `PL-P3GZ` decided on 2026-11-11 that no table is generated, and to reopen that where "a table that neither check holds" is found. These tables meet that condition. A test keeps the sentence around each table under a person's control, so it is preferred to generating the table.

**Done when.** Changing one digit of any model result in those tables fails a test.

**Generator check.** None. It is a missing comparison, found by the audit.

## What was built, 2026-12-26

`tests/reference/test_published_comparison_tables.py` reads the five tables,
and the two ratios printed beside them, and compares each figure with the value
`tests/reference/test_published_wash_in_and_elimination.py` expects, at the
number of decimal places the table prints. Eight tests, 28 cases, 0.7 s. No
tolerance is chosen: a printed `0.90` agrees with `0.900`, and `0.2338` printed
for `0.2328` does not.

The tables are the 30-minute wash-in comparison and the five-minute elimination
comparison, each printed in both documents, and the early wash-in distances,
printed in `docs/MODEL.md` alone. The two that `docs/VERIFICATION.md` prints
sit in one section, so a wash-in row and an elimination row are told apart by
the cells that follow the figures rather than by heading, and the same section
prints the model's shipped and open-circuit ratios in its prose.

**Detection, measured.** A script changed one digit of one figure at a time in
the two documents and reverted it. All 20 edits failed a test: the shipped and
open-circuit elimination ratios and their distances in both documents, the
published wash-in mean, spread and inspired percent, the published elimination
mean, and eight of the early wash-in distances, including desflurane's named
7.5-minute and 10-minute figures. `git status` afterwards showed both documents
unchanged.

**Documents checked.** `docs/VERIFICATION.md` now names the new test beside the
tables, because that document is the specification for the tests the model must
pass. `docs/MODEL.md` is unchanged: its reader is a clinician, and its one test
name, in the Gas Man section, is about a comparison rather than a figure.
`README.md` still says validation is one test, which is true, and prints none of
these figures. `docs/PARAMETERS.md` prints none of them. `docs/INTERFACE.md` has
nothing on published comparisons.

**Filed, not fixed.** `PL-H6DX`: two docstrings in
`tests/reference/test_published_wash_in_and_elimination.py` copy the elimination
tables, and nothing holds those copies to the documents. A third copy, of the
early wash-in table, had already dropped the +1.71 SD at 7.5 minutes that
`docs/MODEL.md` prints, because the complete row does not fit in 100 columns.
This branch replaced that row with the window's range and put the four figures
in a sentence below it.
