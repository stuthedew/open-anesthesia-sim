---
id: PL-2FQT
title: Nothing holds how precisely the documents print a published measurement, so 0.90 rewritten as 0.900 passes and credits the abstract with a precision it does not report
priority: P3
effort: S
status: ready
classes: defect
feature: executable-instructions
touches: docs/MODEL.md, docs/VERIFICATION.md, tests/reference/
deferred-from: v0.8.0 - captured after the freeze; both documents print each figure as its abstract gives it today
added: 2026-12-26
filed-pr: 2467
payoff: a reader of a published mean sees the precision the paper reported, and no more
---

**Problem.** Nothing holds how precisely the documents print a published measurement, so 0.90 rewritten as 0.900 passes and credits the abstract with a precision it does not report

**Why it matters.** The spread beside a published mean is how a reader judges
whether the model's distance from the volunteers is large. Yasuda et al.
reported sevoflurane's 30-minute ratio as 0.850 ± 0.018 and desflurane's as
0.90 ± 0.01, and the documents print each as the paper gives it. An edit that
tidies the column to one precision, in either direction, either drops a digit
the paper reported or adds one it did not. The second is the worse of the two,
because it credits a measurement in seven or eight volunteers with a precision
nobody measured.

**Evidence, 2026-12-26.** `tests/reference/test_published_comparison_tables.py`
compares each printed figure with the stored value at the number of decimal
places printed, so `0.900` and `0.90` both pass against 0.9. A blind review of
`PL-0VBB` reproduced it: rewriting `0.157 ± 0.020` as `0.16 ± 0.02` in
`docs/MODEL.md` left all 24 cases of that file passing, and the branch then
closed the half of it that matters most by deriving each printed distance from
the printed mean and spread. The precision itself is still unheld, in both
documents, because `PublishedMeasurement` stores a float and nothing records
how many places the abstract printed.

**What to do.** Give each published measurement the precision its source
reports, where the test can read it. The field belongs beside the value in
`tests/reference/test_published_wash_in_and_elimination.py`, which is the
module that owns the published figures, so the change also touches the code of
a test the project holds for the owner's read.

**Generator check.** None. It is one more place where a printed figure has
nothing holding it, of the kind the audit of `PL-DNNK` found.

**Done when.** Changing `0.90 ± 0.01` to `0.900 ± 0.010` in either document
fails a test.
