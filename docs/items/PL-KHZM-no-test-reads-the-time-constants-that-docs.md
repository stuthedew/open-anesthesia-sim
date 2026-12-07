---
id: PL-KHZM
title: No test reads the time constants that docs/MODEL.md § Time constants prints, so an edit to a printed figure alone fails nothing
priority: P3
effort: S
status: ready
classes: defect, test
feature: tests-detect-wrong-values
touches: tests/reference/test_coupled_dynamics.py
deferred-from: v0.7.0 - filed 2026-11-29 after the freeze; each printed figure that the pinned modes cover matched them when checked by hand on 2026-11-29, so no value on show is wrong; what is open is that a later hand edit would go unchecked
added: 2026-11-29
filed-pr: 2390
payoff: a time constant that docs/MODEL.md prints cannot drift from the model's without a test failing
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
