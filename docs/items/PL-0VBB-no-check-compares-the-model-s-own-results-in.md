---
id: PL-0VBB
title: No check compares the model's own results in the published-comparison tables of docs/MODEL.md and docs/VERIFICATION.md with the tests that produce them, so a changed figure passes
priority: P2
effort: M
status: done
classes: defect
feature: executable-instructions
milestone: v0.7.7
touches: docs/MODEL.md, docs/VERIFICATION.md, tests/reference/
deferred-from: v0.8.0 - captured after the freeze, and the figures are right today; best done before the patient model changes them
added: 2026-12-26
closed: 2026-12-26
pr: 2467
filed-pr: 2454
payoff: a reader of the model's comparison with volunteer measurements always sees what the current model gives
tests: tests/reference/test_published_comparison_tables.py::test_the_model_document_prints_the_published_wash_in_measurements, tests/reference/test_published_comparison_tables.py::test_the_verification_document_prints_the_published_wash_in_measurements, tests/reference/test_published_comparison_tables.py::test_the_verification_document_prints_the_published_elimination_measurements, tests/reference/test_published_comparison_tables.py::test_the_model_document_prints_the_pinned_elimination_ratios, tests/reference/test_published_comparison_tables.py::test_the_verification_document_prints_the_pinned_shipped_ratio, tests/reference/test_published_comparison_tables.py::test_the_verification_document_prints_the_pinned_open_circuit_ratio, tests/reference/test_published_comparison_tables.py::test_the_verification_document_restates_the_distances_in_its_prose, tests/reference/test_published_comparison_tables.py::test_each_table_heads_its_columns_in_the_order_the_tests_read, tests/reference/test_published_comparison_tables.py::test_each_early_wash_in_table_heads_its_columns_with_the_windows_the_tests_use, tests/reference/test_published_comparison_tables.py::test_both_documents_print_the_early_wash_in_distances, tests/reference/test_published_comparison_tables.py::test_both_documents_print_desfluranes_early_wash_in
---

**Problem.** No check compares the model's own results in the published-comparison tables of docs/MODEL.md and docs/VERIFICATION.md with the tests that produce them, so a changed figure passes

**Why it matters.** These tables say how far the model is from measurements in volunteers. If a change to the model moves a result and only the test is updated, the document goes on stating the old distance. A reader would then judge the model by a number it no longer gives.

**Evidence, 2026-12-26.** The five-minute elimination ratio for sevoflurane, 0.2328 (+3.79 SD), was changed to 0.2338 (+3.89 SD) in `docs/MODEL.md`. `tools/doc_check.py`, `tests/unit/test_doc_check.py` and nine test files that read the document all passed, 1,626 tests in all. `tests/reference/test_published_wash_in_and_elimination.py` holds 0.2328 as an expected value, and nothing compares the two. The audit of `PL-DNNK` changed 300 printed figures in the four specifications by one digit each, and the checks noticed 86.

**What to do.** Add tests that read these tables and compare each model result with the value the published-data tests expect, as `tests/reference/test_time_constant_figures.py` does for the time constants. Start with the wash-in and elimination tables, which `docs/MODEL.md` and `docs/VERIFICATION.md` both print.

**What this does to an earlier decision.** The design round of `PL-P3GZ` decided on 2026-11-11 that no table is generated, and to reopen that where "a table that neither check holds" is found. These tables meet that condition. A test keeps the sentence around each table under a person's control, so it is preferred to generating the table.

**Done when.** Changing one digit of any model result in those tables fails a test.

**Generator check.** None. It is a missing comparison, found by the audit.

## What was built, 2026-12-26

`tests/reference/test_published_comparison_tables.py` reads the eight tables,
three in `docs/MODEL.md` and five in `docs/VERIFICATION.md`, and the four
distances that `docs/VERIFICATION.md` restates in its prose. It compares each
figure with the value `tests/reference/test_published_wash_in_and_elimination.py`
expects, at the number of decimal places the document prints. Eleven tests, 41
cases, 1.0 s. No tolerance is chosen: a printed `0.90` agrees with `0.900`, and
`0.2338` printed for `0.2328` does not.

Two checks beyond the figures. Each printed distance is derived again from the
mean and spread printed beside it in the same row, so a row that no longer
follows from its own figures fails even where every figure matches the store.
And each table's heading row is compared as printed, because a row pattern
finds a figure by its position.

The tables are the 30-minute wash-in comparison and the five-minute elimination
comparison, each printed in both documents, and the early wash-in distances,
printed in `docs/MODEL.md` alone. The two that `docs/VERIFICATION.md` prints
sit in one section, so a wash-in row and an elimination row are told apart by
the cells that follow the figures rather than by heading, and the same section
prints the model's shipped and open-circuit ratios in its prose.

**Detection, measured twice.** A script changed one figure at a time in the two
documents and reverted it in a `finally` block. The first run, of 20 edits,
covered the shipped and open-circuit elimination ratios and their distances in
both documents, the published wash-in mean, spread and inspired percent, the
published elimination mean, and eight of `docs/MODEL.md`'s early wash-in
distances. The second run, of 15, covered what the blind reviews added: the
eight early wash-in distances in `docs/VERIFICATION.md`, the four column
headings, the two prose restatements, and a published mean rewritten to one
decimal place fewer. All 35 edits failed a test, and `git status` after each run
showed both documents unchanged.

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

### What the two blind reviews found, 2026-12-26

Both passes named the same blocking fault, independently: `docs/VERIFICATION.md`
prints the early wash-in table as well, at line 2736, in a subsection of the
validation section, and the tests read only the copy in `docs/MODEL.md`. The
paragraph this branch added made the gap worse by telling a reader of the
authoritative specification that the section's figures were now held. Fixed:
both early wash-in tests now run against each document, and the added paragraph
says which tables and figures it means.

1. **blocking, both passes.** The early wash-in table of `docs/VERIFICATION.md`
   is read by nothing. Fixed.
2. **should-fix, both passes.** The minute windows the tests take distances
   over are a hand copy of the column headings, which nothing reads, so an
   edit to a heading alone passes. Fixed by deriving the heading row from the
   windows and comparing it as printed.
3. **should-fix, pass 2.** A printed mean or spread can be rewritten to another
   precision, such as `0.157 ± 0.020` to `0.16 ± 0.02`, leaving the distance
   beside it describing a comparison nobody made. Fixed by deriving each
   distance again from the printed mean and spread. The precision itself is
   still unheld, which is `PL-2FQT`.
4. **should-fix, pass 1.** `_as_printed` was imported from the module that
   rounds half to even, where the sibling published-data test defines one that
   rounds half away from zero and says why. Fixed by importing that one.
5. **should-fix, both passes.** Desflurane's row in this branch's first rewrite
   of a docstring read as a steady rise, where its distance peaks at 10 minutes.
   Fixed by removing the table from the docstring and pointing to the two
   documents, whose copies a test now holds.
6. **optional, pass 1.** The module docstring said that the figures printed
   outside these tables are read by the sibling test, which covers only the
   ones no comparison asserts. Fixed: the four distances that
   `docs/VERIFICATION.md` restates in prose are now read here, and the
   docstring says what the sibling covers.
7. **should-fix, pass 1, rejected.** A cell's two figures are compared without
   their order, so the two ends of a window could be printed either way round.
   The table itself has no single order: it prints the end nearest the
   published mean first in three rows and the earlier minute first in the
   fourth, which the module records beside the pattern. Holding an order would
   mean choosing one and rewriting both documents, which is a change to what
   they print rather than a check on it.
8. **optional, pass 2, rejected.** Two distances land within 1e-15 of a decimal half, so
   their last digit follows from the stored ratios rather than from the
   rounding rule. Rejected as a finding about this change: both rounding modes
   give the printed figure, and the measurement that would change it is the
   model's, not the test's.
