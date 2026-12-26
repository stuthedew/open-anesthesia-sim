---
id: PL-0VBB
title: No check compares the model's own results in the published-comparison tables of docs/MODEL.md and docs/VERIFICATION.md with the tests that produce them, so a changed figure passes
priority: P2
effort: M
status: ready
classes: defect
feature: executable-instructions
touches: docs/MODEL.md, docs/VERIFICATION.md, tests/reference/
deferred-from: v0.8.0 - captured after the freeze, and the figures are right today; best done before the patient model changes them
added: 2026-12-26
filed-pr: 2454
payoff: a reader of the model's comparison with volunteer measurements always sees what the current model gives
---

**Problem.** No check compares the model's own results in the published-comparison tables of docs/MODEL.md and docs/VERIFICATION.md with the tests that produce them, so a changed figure passes

**Why it matters.** These tables say how far the model is from measurements in volunteers. If a change to the model moves a result and only the test is updated, the document goes on stating the old distance. A reader would then judge the model by a number it no longer gives.

**Evidence, 2026-12-26.** The five-minute elimination ratio for sevoflurane, 0.2328 (+3.79 SD), was changed to 0.2338 (+3.89 SD) in `docs/MODEL.md`. `tools/doc_check.py`, `tests/unit/test_doc_check.py` and nine test files that read the document all passed, 1,626 tests in all. `tests/reference/test_published_wash_in_and_elimination.py` holds 0.2328 as an expected value, and nothing compares the two. The audit of `PL-DNNK` changed 300 printed figures in the four specifications by one digit each, and the checks noticed 86.

**What to do.** Add tests that read these tables and compare each model result with the value the published-data tests expect, as `tests/reference/test_time_constant_figures.py` does for the time constants. Start with the wash-in and elimination tables, which `docs/MODEL.md` and `docs/VERIFICATION.md` both print.

**What this does to an earlier decision.** The design round of `PL-P3GZ` decided on 2026-11-11 that no table is generated, and to reopen that where "a table that neither check holds" is found. These tables meet that condition. A test keeps the sentence around each table under a person's control, so it is preferred to generating the table.

**Done when.** Changing one digit of any model result in those tables fails a test.

**Generator check.** None. It is a missing comparison, found by the audit.
