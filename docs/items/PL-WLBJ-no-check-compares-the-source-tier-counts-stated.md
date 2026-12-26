---
id: PL-WLBJ
title: No check compares the source-tier counts stated in docs/MODEL.md and docs/PARAMETERS.md with the data files, so a wrong count passes
priority: P3
effort: S
status: ready
classes: defect
feature: executable-instructions
touches: docs/MODEL.md, docs/VERIFICATION.md, tests/reference/
deferred-from: v0.8.0 - captured after the freeze, and the counts are right today
added: 2026-12-26
filed-pr: 2454
payoff: the stated share of values that rest on primary measurements always matches the stored values
---

**Problem.** No check compares the source-tier counts stated in docs/MODEL.md and docs/PARAMETERS.md with the data files, so a wrong count passes

**Why it matters.** The counts tell a reader how much of the model rests on primary measurements. A wrong count overstates or understates that.

**Evidence, 2026-12-26.** `docs/MODEL.md` says that of 49 stored values 27 are tier 1, seven tier 2 and 13 tier 3. `tools/source_tier_counts.py` prints the same counts, so the sentence is right today. It was then changed to 28 and 12, and `tools/doc_check.py` and the tests that read the document all passed. The same sentence was wrong once before, when it said 29 rows and 26 at tier 3 (`PL-9LXK`).

**What to do.** Add one test that reads the counts from both sentences and compares them with the counts that `tools/source_tier_counts.py` works out.

**What this does to an earlier decision.** The owner chose a command that prints the counts over a marker beside the sentence (2026-09-13, `PL-9LXK`), because a marker catches only what somebody remembered to mark. A test marks nothing and rewrites nothing, so that decision still applies.

**Done when.** Changing any count in either sentence fails the test.

**Generator check.** None. It is a missing comparison, found by the audit.
