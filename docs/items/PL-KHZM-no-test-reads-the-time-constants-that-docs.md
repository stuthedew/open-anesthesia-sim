---
id: PL-KHZM
title: No test reads the time constants that docs/MODEL.md § Time constants prints, so an edit to a printed figure alone fails nothing
priority: P3
effort: S
status: done
classes: defect, test
feature: tests-detect-wrong-values
milestone: v0.7.0
touches: tests/reference/test_coupled_dynamics.py, tests/reference/test_time_constant_figures.py, tests/unit/test_governing_equations.py, docs/VERIFICATION.md
deferred-from: v0.7.0 - filed 2026-11-29 after the freeze; each printed figure that the pinned modes cover matched them when checked by hand on 2026-11-29, so no value on show is wrong; what is open is that a later hand edit would go unchecked
added: 2026-11-29
closed: 2026-12-07
pr: 2394
filed-pr: 2390
payoff: a time constant that docs/MODEL.md prints cannot drift from the model's without a test failing
tests: tests/reference/test_time_constant_figures.py::test_each_table_row_gives_the_modes_at_its_flows, tests/reference/test_time_constant_figures.py::test_the_fastest_time_constant_spans_the_range_printed, tests/reference/test_time_constant_figures.py::test_the_slowest_terms_and_the_isolated_ones_are_those_printed, tests/unit/test_governing_equations.py::test_the_fastest_time_constant_is_the_one_the_model_document_prints
---

**Problem.** No test reads the time constants that docs/MODEL.md § Time constants prints, so an edit to a printed figure alone fails nothing

**Found 2026-11-29** while checking every copy of the figures that
`tests/reference/test_known_limitations_figures.py` reads (`PL-3TJR`). The
table in `docs/MODEL.md` § "Time constants" gives the six time constants and
the oscillation period at the default and maximum flows, and the bullets under
it restate some of them in words: 13.7 to 16.6 s, 5.83 s, 47 000 s to
187 000 s, "about 172 minutes and 46 hours", "about 1 minute and 6 minutes",
and 384 to 1 540 s. `test_modal_time_constants_are_the_pinned_ones` in
`tests/reference/test_coupled_dynamics.py` holds the same values as literals
beside the document, and its failure message says to re-derive the document's
table. So a change to the model fails there. A change to a printed figure
alone fails nothing: a search of `tests/` on 2026-11-29 found no test that
reads this section's text. The `derived:` markers under the table name the
inputs, and they report a changed input, not a wrong figure.

**Why it matters.** A clinician reads these time constants to judge how fast
the model can respond. A figure edited by hand, or left behind by a partial
update, would be wrong with no failure.

**Done when.** A test reads each figure that this section prints, the table
and the bullets, and compares it with the modes it computes, at the number of
significant figures printed, as `tests/reference/test_known_limitations_figures.py`
does for the known limitations.

**Generator check.** One-off. The other figure tests read their section's
text. This section's test was written to pin the modes and left the printed
figures to the failure message.

**Done 2026-12-07.** `tests/reference/test_time_constant_figures.py` reads
every figure in the section and compares it, at the precision the section
prints it, with the six modes that `_modal_time_constants` in
`tests/reference/test_coupled_dynamics.py` computes from the oracle's
derivative, or with arithmetic on the stored parameters. It reads the table
row by row, the flows of each row included, and each bullet with a pattern of
its own: the ranges of the fastest and slowest terms, sevoflurane's two
slowest terms and its isolated fat and vessel-rich time constants, the
number of rows that oscillate, their periods and the decay over half a
period. It also reads the opening paragraph's 37.5 s and 20.7 s. Two figures
were already computed elsewhere. Isoflurane's 5.83 s needs a search over the
supported ranges, so
`test_the_fastest_time_constant_is_the_one_the_model_document_prints` in
`tests/unit/test_governing_equations.py` now reads its five figures from the
section in place of literals. The muscle group's 135 minutes is read by
`test_the_muscle_group_equilibrates_in_the_minutes_printed`.

Each of 16 hand edits to a printed figure, one at a time, failed the new
tests, and 5.84 s in place of 5.83 s failed the changed unit test. The
edits changed a table figure, a row's flows, a range's end, the hours, the
minutes, the count of rows, $e^{17}$ and $2.5\times10^{7}$.

Files checked for statements this change makes false: `docs/MODEL.md`
§ "Time constants", `docs/VERIFICATION.md`, which now names the new test
beside `test_modal_time_constants_are_the_pinned_ones`, and that test's docstring,
whose failure message still says to change the document's table, which is
still true.

The two blind review passes, on 2026-12-07, found two gaps, and both are
fixed. Both passes found that the third bullet opens with an ordering, that
every group changes more slowly than its isolated time constant, and that the
test held each figure but not the ordering. It now asserts that the two
slowest terms are longer than the muscle and fat groups' isolated time
constants. The first pass found that `docs/VERIFICATION.md` restates 5.83 s
in its control-timing section, with "about a sixth", "about 16%" and
$1 - e^{-1/5.83} = 0.158$, and names the figure again under the alveolar gas
equation. Before this change the unit test's literal 5.83 bound those copies
to the model. Reading the figure from `docs/MODEL.md` alone would have let
them fall behind. The unit test now reads all five and derives the fraction,
the percentage and the ordinal from the computed time constant and
`SIMULATION_STEP_S`. An edit to each of 0.158, "sixth", 16% and the second
5.83 failed it. The new reference module also takes its unit constants from
`core/units.py` rather than defining its own.
