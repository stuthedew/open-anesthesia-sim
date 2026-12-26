---
id: PL-WLBJ
title: No check compares the source-tier counts stated in docs/MODEL.md and docs/PARAMETERS.md with the data files, so a wrong count passes
priority: P3
effort: S
status: done
classes: defect
feature: executable-instructions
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

**What is still unchecked.** `PL-V0W7` records the seven counts inside the list
of rows that adopt a source other than Gas Man, and four more counts of values
and of cited papers in the same two subsections.
