---
id: PL-WLBJ
title: No check compares the source-tier counts stated in docs/MODEL.md and docs/PARAMETERS.md with the data files, so a wrong count passes
priority: P3
effort: S
status: done
classes: defect
feature: executable-instructions
milestone: v0.7.7
touches: docs/MODEL.md, docs/PARAMETERS.md, docs/ARCHITECTURE.md, tools/source_tier_counts.py, tests/reference/
deferred-from: v0.8.0 - captured after the freeze, and the counts are right today
added: 2026-12-26
closed: 2026-12-26
pr: 2475
filed-pr: 2454
payoff: the stated share of values that rest on primary measurements always matches the stored values
tests: tests/reference/test_source_tier_count_figures.py::test_the_counted_files_are_the_data_files_the_simulator_loads, tests/reference/test_source_tier_count_figures.py::test_the_model_document_states_the_counts_of_the_data_files, tests/reference/test_source_tier_count_figures.py::test_the_parameters_document_states_the_counts_of_the_data_files, tests/reference/test_source_tier_count_figures.py::test_the_model_document_splits_the_tier_3_values_as_the_files_do, tests/reference/test_source_tier_count_figures.py::test_the_parameters_document_splits_the_tier_3_rows_as_the_files_do, tests/reference/test_source_tier_count_figures.py::test_the_parameters_document_counts_the_rows_that_adopt_another_source, tests/reference/test_source_tier_count_figures.py::test_each_document_puts_every_value_with_no_adopted_source_in_the_machine_file
---

**Problem.** No check compares the source-tier counts stated in docs/MODEL.md and docs/PARAMETERS.md with the data files, so a wrong count passes

**Why it matters.** The counts tell a reader how much of the model rests on primary measurements. A wrong count overstates or understates that.

**Evidence, 2026-12-26.** `docs/MODEL.md` says that of 49 stored values 27 are tier 1, seven tier 2 and 13 tier 3. `tools/source_tier_counts.py` prints the same counts, so the sentence is right today. It was then changed to 28 and 12, and `tools/doc_check.py` and the tests that read the document all passed. The same sentence was wrong once before, when it said 29 rows and 26 at tier 3 (`PL-9LXK`).

**What to do.** Add one test that reads the counts from both sentences and compares them with the counts that `tools/source_tier_counts.py` works out.

**What this does to an earlier decision.** The owner chose a command that prints the counts over a marker beside the sentence (2026-09-13, `PL-9LXK`), because a marker catches only what somebody remembered to mark. A test marks nothing and rewrites nothing, so that decision still applies.

**Done when.** Changing any count in either sentence fails the test.

**Generator check.** None. It is a missing comparison, found by the audit.

**What was built, 2026-12-26.** `tests/reference/test_source_tier_count_figures.py`
reads both sentences that state the counts, the sentences that split the tier-3
values by file, the two sentences about the values no source covers, and the two
places that count the rows adopting a source other than Gas Man. It compares
every one of those counts with the counts worked out from the parameter files,
and it names digits and words alike, so "seven", "13" and "thirty-four" are all
read. One test also checks that the counted files are the files the simulator
loads, by the names `core/parameters.py` lists and by loading each one.

The counting itself moved out of `tools/source_tier_counts.py`'s printing code
into `totals()`, which the printed report and the test now share, so the test
cannot drift from the tool the documents' note sends a developer to. A second
new function, `parameter_documents()`, reads the files both of them count. The
tool refuses to count a stored value whose source entry is cited and not
adopted, which would otherwise belong to no tier and to no count.

**Detection measured, 2026-12-26.** Each count was changed one at a time and the
test run against it: 22 of 22 changed counts failed the test, across both
documents. Two changes to the data were caught as well, an adopted source moved
from tier 1 to tier 2 and an adopted source no longer covering its values. Every
run restored the file it changed, and `git status` was clean after each.

**Documentation sweep, 2026-12-26.** Three statements said that nothing checks
these counts, and each is corrected: the note to developers in
`docs/PARAMETERS.md` § "Where this project stands", the paragraph on the data
files in `docs/ARCHITECTURE.md`, and the docstring of
`tools/source_tier_counts.py`, which also named `docs/PARAMETERS.md` alone where
both documents state the counts. Files checked and left alone:
`docs/MODEL.md` § "How sources are ranked", whose counts are right and which
names no test by the split-by-reader decision (`PL-KNHK`);
`docs/VERIFICATION.md` § "How this document is held to the tree", whose rule
allows a count that is dated, checked, or copied from a tool, so a count that
has moved from copied to checked still follows it; `docs/apparatus.md`, whose
one-line summary of the tool is unchanged; and `ROADMAP.md`, where the three
lines naming a stored amount are about the agent accounting identity.

**What the two blind reviews found, 2026-12-26.** Nine findings over two passes,
four of them the same fault seen twice. All nine are fixed.

1. should-fix, both passes. The printing code of `tools/source_tier_counts.py`
   still counted the stored values with a loop of its own, although the commit
   message said the counting had moved into `totals()`. The two disagreed on a
   value claimed by an entry that is cited and not adopted: the printed report
   dropped it from every line, and `totals()` refused to count. `main` also kept
   its own copy of the file-reading loop. Fixed: one function,
   `stored_value_tiers()`, gives the tier of each stored value, and the printed
   report, the totals and the test all read it. The printed report is unchanged,
   byte for byte, against the run before the change.
2. should-fix, both passes. The count of rows that adopt a source other than
   Gas Man was worked out as every value minus the tier-3 values minus the
   unsourced ones, which treats tier 3 and Gas Man as the same thing, and the
   test's docstring said another test checked that. It did not. Fixed: a new
   test reads the citation of every adopted tier-3 entry and fails where one
   does not name Gas Man, which is what adopting a second simulator's parameter
   set would look like.
3. should-fix, pass 1. "The three blood:gas coefficients" was counted as the
   tier-3 values of the three agent files, which is the same number only while
   the blood:gas coefficient is the one tier-3 value in each. Fixed: the count
   now reads the stored value named `blood_gas_partition_coefficient`.
4. should-fix, pass 2. Nothing ran `doc_check.check_source_tiers`, which the
   tool refuses to print a count without. The pass measured both cases: a
   misspelt path in an `authority_for` list moves a value to no tier, and a
   second entry naming one value moves it to another tier, each quietly. Fixed:
   a test runs that check, so the fault is named where it is, and
   `stored_value_tiers()` refuses a value claimed by two adopted entries.
5. should-fix, both passes. The new sentence in `docs/ARCHITECTURE.md` claimed
   more than was built, because several counts in the same two subsections are
   still unchecked. Fixed: the sentence now says which counts the test reads.
6. optional, pass 1. Two adopted entries claiming one stored value let the
   later entry win with no complaint. Fixed with finding 4.

**Detection measured again after the fixes, 2026-12-26.** The 22 changed counts
are still caught, and so are five changes to the data: an adopted source moved
between tiers, an adopted source no longer covering its values, a tier-3
citation that stops naming Gas Man, a misspelt path in an `authority_for` list,
and the blood:gas coefficient resting on a primary measurement instead of Gas
Man. Each of the last three failed the test written for it.

**Self-audit, 2026-12-26.** `bin/docket verify --self PL-WLBJ` returned ACCEPT,
with `make check` passing in 16 minutes 6 seconds. It did not measure whether
the one changed test file outside `tests/unit/` still catches what it caught
before, because the mutation step runs only the unit tests; the detection runs
above are that measurement. Its standing caveat, that a new test may assert
the value the model does produce rather than the value it should, does not
apply to these tests: each compares two independent statements of one count, the
documents' prose and the data files, and neither is derived from the other.

**What is still unchecked.** `PL-V0W7` records the seven counts inside the list
of rows that adopt a source other than Gas Man, and four more counts of values
and of cited papers in the same two subsections.
