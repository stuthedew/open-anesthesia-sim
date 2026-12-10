---
id: PL-4NF3
title: Rename learner to user in bin/docket arm's owner-ask text (subprojects/docket/src/docket/arming.py READ_ASK) and in the docket tests that pin it, which PL-PGVL left because a change to those tests holds the pull request for the owner's read
priority: P3
effort: S
status: done
classes: defect
milestone: v0.7.0
touches: subprojects/docket/src/docket/arming.py, subprojects/docket/tests/test_cli.py, subprojects/docket/tests/test_arming.py
deferred-from: v0.7.0 - reclassified as a defect on 2026-11-28 (PL-W0WC) with the problem unchanged; not safety or science, and no user sees a wrong value from it, so it is deferred rather than holding the release
added: 2026-11-27
closed: 2026-11-28
pr: 2381
filed-pr: 2328
payoff: a session reads one wording of how to put a question to the owner, in the user's terms
tests: subprojects/docket/tests/test_cli.py::test_arm_read_ask_asks_in_user_terms_with_screenshots
---

**Problem.** Rename learner to user in bin/docket arm's owner-ask text (subprojects/docket/src/docket/arming.py READ_ASK) and in the docket tests that pin it, which PL-PGVL left because a change to those tests holds the pull request for the owner's read

**Why it matters.** The project owner asked on 2026-11-27 that the person using the simulator be called "the user" everywhere (`PL-PGVL`). `bin/docket arm` still tells a session to word an owner question "in clinical or learner terms" and to say "what a learner sees", while rule 10 of `.claude/rules/instruction-writing.md` and `docs/maintainer.md` now say "in clinical terms, as a user would put it". So a session reading both gets two wordings of one rule.

**Done when.** `READ_ASK` and the comment above it in `subprojects/docket/src/docket/arming.py` match rule 10's wording, and `subprojects/docket/tests/test_cli.py` and `subprojects/docket/tests/test_arming.py` use "user". Choose a phrase for the question that does not contain "what a user sees", because `test_arm_read_ask_asks_in_learner_terms_with_screenshots` checks that its phrases appear in order and "what a learner sees" comes later in the text. The pull request holds for the owner's read because it edits tests that pin the gate's answers. The Owner-ask is that the gate refuses and accepts exactly what it did before, so only its wording changes.

**Generator check.** One-off: the remainder of `PL-PGVL`.

**Reclassified 2026-11-28.** From `housekeeping` to `defect`, under `PL-W0WC`'s definition of a defect. `bin/docket arm`'s owner-ask text does not meet the project owner's decision of 2026-11-27 that the person using the simulator is called "the user" (`PL-PGVL`). The class `housekeeping` cannot sit beside a debt class, so `defect` replaces it.

**Done 2026-11-28.** `READ_ASK` in `subprojects/docket/src/docket/arming.py` now says "Word the question in clinical terms, as a user would put it", which is rule 10's wording, and "say what a user sees" and "what the owner or a user would notice" where it said "learner". The comment above `READ_ASK` and the one above the simulator-hold text say "user" too. In `subprojects/docket/tests/test_cli.py` and `subprojects/docket/tests/test_arming.py`, every example ask says "user" or "users", and `test_arm_read_ask_asks_in_learner_terms_with_screenshots` is renamed `test_arm_read_ask_asks_in_user_terms_with_screenshots`. The order test still passes, because "as a user would put it" does not contain "what a user sees". No branch of the gate changed: only text the gate prints and the example asks the tests feed it. The two test files pass in full (604 tests).
