---
id: PL-3TJR
title: A figure test of the known limitations passes while any one document still states the figure, so a reworded copy stops being checked without a failure
priority: P1
effort: S
status: done
classes: defect, test, safety
feature: tests-detect-wrong-values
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
now takes the documents that print each figure, and `_statements` requires
each named document to state it as many times as the call says and every
other document to state it not at all. The three documents read are
`docs/MODEL.md`, the evidence section of `docs/PARAMETERS.md`, and
`docs/VERIFICATION.md`, which replaces the lung store test's separate search
of it. Counted on 2026-11-28 over the 30 patterns: 19 are printed in
`docs/MODEL.md` alone, 8 in the evidence section alone and 3 in both. Only the
lung store's shares, one of the 19, also appear in `docs/VERIFICATION.md`. The two row reads,
Yasuda's muscle spreads and the fourth-compartment table, now require their 3
and 4 rows in `docs/MODEL.md`.

Two regression tests use the real documents with one change.
`test_a_copy_reworded_out_of_its_pattern_fails_the_read` puts "vapour" back
in the evidence section's copy of isoflurane's vapor pressure, the drop that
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

Files checked: `docs/VERIFICATION.md`, `docs/PARAMETERS.md`, `docs/MODEL.md`
and `README.md`, none of which describes how this test searches;
`tests/reference/test_parameter_source_figures.py` and
`tests/reference/test_published_vapour_to_liquid.py`, whose docstrings cite
this test for how it reads a table and a published input, which did not
change.
