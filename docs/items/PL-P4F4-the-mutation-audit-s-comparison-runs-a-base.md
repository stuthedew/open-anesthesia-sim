---
id: PL-P4F4
title: The mutation audit's comparison runs a base test that the base's own table deselected when the branch renames that test, so mutmut fails with 'failed to collect stats' and the audit gives no verdict
priority: P2
effort: S
status: done
classes: defect, infra
feature: verify-false-reject
milestone: v0.7.0
touches: tools/diff_mutation.py, tests/unit/test_diff_mutation.py
deferred-from: v0.7.0 - found after the gate froze; it changes how the close-out audit runs and no simulated or displayed value
added: 2026-12-08
closed: 2026-12-08
pr: 2413
payoff: a branch that renames a test the mutation run deselects gets the audit's own verdict instead of no answer
tests: tests/unit/test_diff_mutation.py::test_a_deselected_test_that_the_branch_renames_is_not_compared
---

**Problem.** The mutation audit's comparison runs a base test that the base's own table deselected when the branch renames that test, so mutmut fails with 'failed to collect stats' and the audit gives no verdict.

Found on `PL-LHCL` step (d), pull request #2413, 2026-12-08. The branch renamed
`test_each_guard_admits_only_what_its_functions_compute` in
`tests/unit/test_supported_range_edges.py` to
`test_each_checked_type_admits_only_what_its_functions_compute`, and changed the
`--deselect` entry in `pyproject.toml`'s `[tool.mutmut]` table to the new name.
`compare_tests` in `tools/diff_mutation.py` leaves out the tests that
`deselected(table)` names, and `table` is the branch's. So the base version's
old test was selected, and its clean run passed. mutmut then ran it in the
base copy, where it calls the mutated copies of the code and fails, which is
why the table deselects it. The one-off hosted run of
`tools/diff_mutation.py --verdict --base origin/main` on `b72ba31b` (run
48024668279) ended with `mutmut exited 1 in /tmp/diff_mutation_f4bohfrg/base`
and `failed to collect stats. runner returned 1`.

**Why it matters.** Every branch that renames a deselected test gets no
verdict from the audit, so its close-out falls back to a verdict assembled by
hand. The failure is loud, so no wrong verdict reaches a close-out.

**The fix.** Leave out the tests that either table deselects: the branch's,
and the base's as `git show <fork>:pyproject.toml` holds it.

**Built 2026-12-08.** `base_deselected` in `tools/diff_mutation.py` reads the
base's table, and `compare_tests` leaves out what either table names.
`test_a_deselected_test_that_the_branch_renames_is_not_compared` failed
before the change, because the base run was asked for and its note
`Compared: the base version of tests/unit/test_d.py catches no mutant of
anesthesia_sim.app` came back. It passes after it. One case is left: where the
base selection is a whole file, because the branch deleted the file or
`changed_tests` cannot tell what changed, mutmut in the base copy reads the
branch's table, so a renamed deselected test in that file still runs. That
run fails as this one did, so the audit says it has no answer rather than
giving a wrong one.

**Done when.** A test in `tests/unit/test_diff_mutation.py` renames a
deselected test on a branch, changes the branch's table to the new name, and
shows that the comparison runs nothing; and #2413's hosted verdict returns an
answer.

**Generator check.** Not a generator: one observation, and its cause is one
missing input to one function. `PL-1BC0` shares its feature, because both
leave a branch's audit without a verdict, but its cause is the audit's time
limit.

**Closed 2026-12-08.** With the fix, #2413's hosted verdict (run 48027089038)
returned an answer in 11 minutes: 19 caught, nothing uncaught and nothing
undecided. `bin/docket verify --self PL-LHCL PL-P4F4` accepted both items.
