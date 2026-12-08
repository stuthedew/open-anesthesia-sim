---
id: PL-1BC0
title: The audit's comparison of a branch's changed tests runs past its 2-hour limit when the branch changes a test in the envelope sweep, so the audit has no answer for that branch
priority: P2
effort: M
status: ready
classes: defect, infra
feature: verify-false-reject
touches: subprojects/docket/src/docket/verify.py, tools/diff_mutation.py, docs/mutation-testing.md
deferred-from: v0.7.0 - found after the gate froze; it changes how the close-out audit runs and no simulated or displayed value
added: 2026-12-08
filed-pr: 2405
payoff: a branch that changes the envelope sweep's tests can be closed with the audit's own verdict instead of one assembled by hand
recurrences: 2026-12-08 PL-P4F4
---

**Problem.** The audit's comparison of a branch's changed tests runs past its 2-hour limit when the branch changes a test in the envelope sweep, so the audit has no answer for that branch.

`bin/docket verify --self` runs `tools/diff_mutation.py --verdict` and stops
it at `MUTATION_TIMEOUT_S`, 7,200 s, in `subprojects/docket/src/docket/verify.py`.
The harness also stops a background command at two hours. The verdict has two
parts. The first mutates the lines the branch changed, and took about five
minutes on PL-TLKY's branch. The second, the comparison that `PL-7FPD` added,
runs the base version of each changed test against the mutants of every module
those tests import and of the display package, and then runs the branch's
version against the mutants the base version caught.

**Measured on PL-TLKY's branch, 2026-12-07 and 2026-12-08.** The audit started
at about 22:45 UTC. The first part ended at 22:49. The comparison's base run
started at 22:53 and held results for 8,975 of 9,230 mutants at 00:19. The
harness stopped the whole audit at 00:42, still inside the base run, so the
branch run had not started. The base run selected 11 tests, from
`tests/unit/test_bare_numbers.py`, `tests/unit/test_matrix_exponential.py`,
`tests/unit/test_numerical_envelope.py`, `tests/unit/test_numerical_envelope_sweep.py`
and `tests/unit/test_rounding.py`. The 10 of them that still exist on the
branch expand to 113 parametrized cases, which take 39 s together on an idle
container. One of them,
`test_every_core_operation_holds_its_equations_at_every_envelope_corner`, reaches
nearly every function in `core/`, so each core mutant runs its cases.

`docs/mutation-testing.md` foresaw this for a display test: a change that
reaches every test of a file "could pass the limit, so the audit would then
have no answer". The envelope sweep is a core test with the same reach, and a
change to the floating-point bounds changes it.

**What PL-TLKY did instead.** It ran the same `--verdict` command in a one-off
GitHub Actions job with a 345-minute limit, on its own branch, and removed the
job before merging. On the hosted runner the whole command took 2 h 45 min:
6 min for the first part, 2 h 30 min for the comparison's base run, and 9 min
for its branch run (run 47962888463, 2026-12-08).

**Why it matters.** The audit is the close-out's proof that the unit tests
catch a mutation of each changed line, and a missing answer is never read as
a pass. A branch that changes the floating-point bounds must change the
envelope sweep, so every such branch reaches this limit, and its session must
either assemble the verdict by hand or leave the item open.

**What to weigh.** Two routes would give the audit an answer:

1. Keep the comparison's working trees between runs, keyed on the base commit
   and the branch's content, so that a second audit resumes from the results
   mutmut recorded in its `.meta` files. Check first whether mutmut 3.8.1 skips
   a mutant whose result is recorded.
2. Run the comparison for such a branch in CI, where a job may run for six
   hours, and have the audit read its result.

**Done when** an audit of a branch that changes the envelope sweep's tests
returns a verdict, or says which run to make for one, without a session
assembling it by hand.

**Generator check.** Not a generator on present evidence: this is the first
branch measured past the limit since `PL-D59R` narrowed the comparison on
2026-10-31, and the cause is one test file's reach rather than a rule that
keeps producing items.
