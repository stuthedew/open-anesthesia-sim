---
id: PL-3TJR
title: A figure test of the known limitations passes while any one document still states the figure, so a reworded copy stops being checked without a failure
priority: P1
effort: S
status: done
classes: defect, test, safety
feature: tests-detect-wrong-values
milestone: v0.7.0
touches: tests/reference/test_known_limitations_figures.py
deferred-from: v0.7.0 - filed 2026-11-28 after the freeze; hazard contained: every copy the test reads matches again since pull request 2383 and gives the model's figure, so no printed value is wrong or unchecked today; what is open is that the next reworded copy would drop out silently
added: 2026-11-28
closed: 2026-11-29
pr: 2390
filed-pr: 2383
payoff: a figure that docs/MODEL.md and docs/PARAMETERS.md both print stays compared with the model in both documents
tests: tests/reference/test_known_limitations_figures.py::test_a_copy_reworded_out_of_its_pattern_fails_the_read, tests/reference/test_known_limitations_figures.py::test_a_copy_in_a_text_not_named_fails_the_read, tests/reference/test_known_limitations_figures.py::test_the_variable_bypass_overshoot_at_altitude_follows_from_the_fuller_form
---

**Problem.** A figure test of the known limitations passes while any one document still states the figure, so a reworded copy stops being checked without a failure

**Found 2026-11-28** by a blind review pass on pull request 2383 (`PL-0217`).
`_one` in `tests/reference/test_known_limitations_figures.py` passes when at
least one match of its pattern is found in `docs/MODEL.md` and the evidence
section of `docs/PARAMETERS.md` together, and every match gives the same
figures. Its docstring says a figure may be stated in both documents, "so that
neither copy can drift from the other". When one copy is reworded so the
pattern no longer matches it, the test still passes on the other copy, and the
reworded copy is no longer compared with anything. `PL-0217` respelled
"saturated vapour pressure" in `docs/PARAMETERS.md`, the pattern still said
"vapour", and the isoflurane vapor pressure behind the "about 16% high at 585
mmHg" altitude argument dropped out of the comparison with no failure. That
pull request fixed the pattern, but not the way the test can lose a copy.

**Why it matters.** The test claims to hold both printed copies of a figure to
the model. A copy that silently stops matching can then be changed to a wrong
value, and the test still passes.

**Done when.** Each pattern that `_one` checks states which documents print
the figure, and the test fails when any of them no longer matches, with a
regression test that rewords one copy and fails. The same question is asked of
the other reference tests that read a figure from more than one document.


**Done 2026-11-29.** `_one` in `tests/reference/test_known_limitations_figures.py`
now takes the documents that print each figure, and names a document twice
where it prints the figure twice. `_statements` requires each named document
to state the figure as many times as the call says, and every other document
to state it not at all. The three documents are read whole: `docs/MODEL.md`,
`docs/PARAMETERS.md` and `docs/VERIFICATION.md`. Reading
`docs/VERIFICATION.md` replaces the lung store test's separate search of it.
Counted on 2026-11-29 over the 37 patterns: 19 are printed in `docs/MODEL.md`
alone, 13 in `docs/PARAMETERS.md` alone, 4 in both, and 1, the lung store's
shares, in `docs/MODEL.md` and `docs/VERIFICATION.md`. `docs/PARAMETERS.md`
prints two figures twice in the same words: Lowe and Ernst's "4.84 L/min at
70 kg", and the "own blood:gas values, 0.6 for sevoflurane and 1.4 for
isoflurane" of Baker's other set. The two row reads, Yasuda's muscle spreads
and the fourth-compartment table, now require their 3 and 4 rows in
`docs/MODEL.md`.

A pattern cannot find a copy that gives the figure in other words. Every place
the three documents print a number that the test reads was listed, and seven
such copies were found. Each now has a pattern of its own, and the test
requires it to give the same figure as the copy whose arithmetic it checks:

1. the notes for developers in `docs/PARAMETERS.md`: "the 5.8 % and 5.5 % from
   their ratio", "reads a store 5.8 % high", "the 713 mmHg, the 6.2 % and the
   6.6 % from 47 mmHg", and "the muscle group's 85 to 135 minutes";
2. `docs/PARAMETERS.md`'s humidification factor, "by exactly 713/760";
3. `docs/MODEL.md`'s "(47/713)" beside the 6.6 %;
4. `docs/MODEL.md` § "Time constants": sevoflurane's "isolated time constants
   of 135 minutes for muscle", which the test computes for sevoflurane.

Changing any one of these in the text the tests read fails its test. The other
copies of the same numbers either mean something else, such as the −4.84 SD
in a wash-in table, or are read by the test named beside them, such as the
24.055 L/mol in `docs/PARAMETERS.md` § "Agent amount". The rest of § "Time
constants" is read by no test, which `PL-KHZM` records.

Two regression tests use the real documents with one change.
`test_a_copy_reworded_out_of_its_pattern_fails_the_read` puts "vapour" back
in the copy of isoflurane's vapor pressure in `docs/PARAMETERS.md`, the drop that
pull request 2383 found. `test_a_copy_in_a_text_not_named_fails_the_read` adds
an undeclared copy to `docs/VERIFICATION.md`. Replayed against the code before
the fix, with `_section_text` patched in the same way and
`_one(ISOFLURANE_VAPOR_PRESSURE)` called, the first fails with "Failed: DID
NOT RAISE AssertionError".

The other reference tests were asked the same question. Each reads a figure
from one section and requires exactly one match there:
`test_interface_figures.py`, `test_mac_awake_washout_figures.py`,
`test_displayed_precision_figures.py`, `test_solver_error_figures.py`,
`test_parameter_source_figures.py` and `test_published_vapour_to_liquid.py`.
`test_supported_input_range_figures.py` reads `docs/INTERFACE.md` and
`docs/MODEL.md` separately, with exactly one match in each. None of them can
lose a copy this way.

An independent review of the first version found that it read only the
evidence section of `docs/PARAMETERS.md`, so the two same-word copies above
went unread, and that the docstrings claimed every printed copy was compared.
Both are fixed: the documents are read whole, and the docstrings say which
copies are compared.

Files checked: `docs/VERIFICATION.md`, `docs/PARAMETERS.md`, `docs/MODEL.md`
and `README.md`, none of which describes how this test searches;
`tests/reference/test_parameter_source_figures.py` and
`tests/reference/test_published_vapour_to_liquid.py`, whose docstrings cite
this test for how it reads a table and a published input, which did not
change.

**Owner's read, 2026-11-29.** The change to this test's code waited for the
project owner's read, asked as whether the test may fail whenever any printed
copy of a figure stops matching, instead of passing while one copy still
matches. The owner's standing answer of the same day, which the project's
coordinator applied to this question: "Have all of these research best practice? If not,
please do and then if obvious answer then go with that, or re-present after"
(project owner, 2026-11-29). The research gives one answer, so "Require every
copy" was taken:

1. Shore J. Fail fast. *IEEE Software* 2004;21(5):21-25,
   doi:10.1109/MS.2004.1331296, read in full from
   martinfowler.com/ieeeSoftware/failFast.pdf on 2026-11-29. A system that
   fails fast "fails immediately and visibly" when a problem occurs, while
   working around problems makes software "fail slowly": it keeps working
   after the error and fails in strange ways later. A test that passes on one
   copy while another has dropped out is the slow kind.
2. This project's safety standard, in `CLAUDE.md`, prefers an obvious failure
   to a plausible-looking number when correctness cannot be established, and
   `.claude/rules/test-oracles.md` item 6 asks that a regression test fail
   against the code before the fix, which the first regression test does.
