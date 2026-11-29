---
id: PL-3TJR
title: A figure test of the known limitations passes while any one document still states the figure, so a reworded copy stops being checked without a failure
priority: P1
effort: S
status: ready
classes: defect, test, safety
feature: tests-detect-wrong-values
touches: tests/reference/test_known_limitations_figures.py
deferred-from: v0.7.0 - filed 2026-11-28 after the freeze; hazard contained: every copy the test reads matches again since pull request 2383 and gives the model's figure, so no printed value is wrong or unchecked today; what is open is that the next reworded copy would drop out silently
added: 2026-11-28
payoff: a figure that docs/MODEL.md and docs/PARAMETERS.md both print stays compared with the model in both documents
filed-pr: 2383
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

