---
id: PL-XMTB
title: A mutation comparison that was stopped early passes when it is run again, without testing anything
priority: P2
effort: S
status: done
classes: defect
feature: implicit-state-machines
milestone: v0.7.8
touches: tools/diff_mutation.py, tests/unit/test_diff_mutation.py, docs/mutation-testing.md
deferred-from: v0.8.0 - the resuming it corrects was built on 2026-12-24 under PL-1BC0, after the 2026-12-10 freeze, so the problem did not exist at the freeze
added: 2026-12-26
closed: 2026-12-26
pr: 2489
payoff: a weakened test cannot pass its check because the first run was stopped
tests: tests/unit/test_diff_mutation.py::test_a_comparison_stopped_while_its_tree_is_copied_starts_from_nothing, tests/unit/test_diff_mutation.py::test_a_comparison_stopped_before_its_first_result_still_names_the_weakened_test, tests/unit/test_diff_mutation.py::test_a_comparison_with_no_mutant_is_refused_each_time_it_runs
---

**Problem.** A mutation comparison that was stopped early passes when it is run again, without testing anything

**What happens.** `tools/diff_mutation.py --verdict` checks that a branch has not weakened a test. In the run, a real test was replaced with `assert True`. The comparison was killed after 2.2 s, and the same command was run again. The second run took 3.3 s, exited 0, reported `"uncaught": []` and said that there was "nothing to keep catching". Not stopped, the same command names the weakened test.

**Cause.** The key that says "this comparison can be resumed" is written before the two copies of the tree are built. On the second run, "no mutant was ever generated" reads the same as "every mutant has been run", because `not_checked` returns an empty list for both.

**Why it matters.** It is a check that passes with nothing behind it. `docket.toml` tells a session to run the same command again after a time limit, so the second run is the normal next step. The first run has to stop before the first result is written, which was within the first few seconds here. A first run that ends because mutmut is not installed leads to the same pass.

**Not checked.** Whether `bin/docket verify` then accepts the branch follows from reading `verify.mutation_check` and was not run.

**Design, 2026-12-26: record the stage that was reached.** The two trees have three states: being built, built with no result yet, and holding results. The key file stands for all three today.

1. **Write the key last**, once both trees are whole. A run stopped while they are being built then starts again from nothing.
2. **Tell "nothing generated yet" from "everything run".** `not_checked` returns nothing for both. Where no file of the compared modules has a recorded mutant, `_compared_statuses` runs the comparison as a first run does.
3. **A comparison with no mutant at all is not a pass.** If mutmut finishes with status 0 and no mutant is recorded, refuse and say so. `NO_TEST_REACHES_A_MUTANT` stays an answer (`PL-WYDF`).

**First of the workflow items.** It is the only one in which a check passes with nothing behind it.

**Done when.** The key is written after both trees, and tests stop the first run while a tree is being copied, and again after the copy and before any result. Each second run names the weakened test. A third test finds that a comparison with no mutants is refused.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), in a clone of this repository.

**Built 2026-12-26, with three corrections to the design.** The first two come
from reading the source of mutmut 3.8.1, the version this repository pins.

1. **The key is written after the base tree, and not after both.** The branch's
   tree is copied again on every run, so a stopped copy of it is never reused.
   Only the base tree is kept between runs.
2. **A run that stopped before mutmut had generated every mutant starts again
   from an empty `mutants/` directory.** The design had it run "as a first run
   does". That is not enough. mutmut treats a half-written file as one that has
   not changed, and generates no mutants for it.
3. **An exit status of 0 does not show that mutmut finished.** It also exits 0
   when it is interrupted from the keyboard. The comparison is now refused when
   any mutant it asked for still has no result, as well as when no mutant is
   recorded at all.

**Run for real on 2026-12-26, with mutmut 3.8.1.** In a clone, every assertion
in `tests/unit/test_exponential_approach.py` was replaced with `assert True`.
The comparison was killed after 2.2 s, run again and killed after 12 s, and
then left to finish. The third run named the mutants that only the original
test catches, in 166 s.

**Documents checked:** `docs/mutation-testing.md` (changed), and `docket.toml`,
whose advice to run the same command again is now safe to follow.
