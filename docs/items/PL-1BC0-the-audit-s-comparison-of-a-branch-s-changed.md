---
id: PL-1BC0
title: The audit's comparison of a branch's changed tests runs past its 2-hour limit when the branch changes a test in the envelope sweep, so the audit has no answer for that branch
priority: P2
effort: M
status: done
classes: defect, infra
feature: verify-false-reject
milestone: v0.7.4
touches: subprojects/docket/src/docket/verify.py, tools/diff_mutation.py, docs/mutation-testing.md
deferred-from: v0.7.0 - found after the gate froze; it changes how the close-out audit runs and no simulated or displayed value
added: 2026-12-08
closed: 2026-12-24
pr: 2445
filed-pr: 2405
payoff: a branch that changes the envelope sweep's tests can be closed with the audit's own verdict instead of one assembled by hand
tests: tests/unit/test_diff_mutation.py::test_a_stopped_comparison_keeps_its_trees_and_the_next_run_resumes, tests/unit/test_diff_mutation.py::test_a_comparison_whose_source_has_moved_builds_its_trees_again, tests/unit/test_diff_mutation.py::test_a_finished_comparison_leaves_no_trees_behind, tests/unit/test_diff_mutation.py::test_not_checked_names_the_mutants_the_run_has_not_decided, subprojects/docket/tests/test_verify.py::test_a_run_past_its_limit_carries_the_project_s_note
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

**Route chosen, 2026-12-24: keep the comparison's trees, and resume into them.**
Route 1 of the two above. What decided it is what mutmut 3.8.1 does with a
result it has already recorded, read in
`.venv/lib/python3.15/site-packages/mutmut/__main__.py` in this session:

- Generating the mutants of a file keeps the exit code recorded for every
  function whose source hash is unchanged, and resets to `None` only the
  functions that changed (lines 199 to 213). A change to the configuration or
  to a watched non-Python file resets every result (lines 628 to 660), so
  mutmut itself refuses a stale resume.
- The run loop skips a mutant whose result stands, but **only when the command
  names no mutants**: `if not mutant_names and result is not None: continue`
  (line 1029). `mutant_names` are the patterns the command carries (line 938),
  and `tools/diff_mutation.py` always passes patterns, so today a second run
  repeats the whole comparison.
- Each result is written to the file's `.meta` as it lands (lines 913 to 918),
  so a run stopped part way keeps what it decided.

So a resume needs three things, and nothing more: the two trees have to outlive
the run, `mutants/` must not be emptied at the start of a resumed run, and the
resumed run must name the mutants whose `.meta` records no result instead of the
patterns. `recorded_exit_codes` already reads those files.

**Why not route 2, the CI job.** A session cannot start one. The repository's
own hook, `.claude/hooks/gh_write_guard.py`, lets a `gh api` write through only
when its endpoint is under this repository's `pulls` (line 298), so
`workflow_dispatch` is refused, and the job would have to be triggered by a
marker file and a push, its result read back from an artifact. That is a
workflow, a trigger convention and an artifact reader, against one tool's own
scratch directory for route 1. Route 2 stays the fallback if a resumed
comparison still cannot finish in two sittings, and PL-TLKY's own run shows it
works: 2 h 45 min on a hosted runner, inside a job's six-hour limit.

**What this does not fix.** `bin/docket verify --self` stops the command at
`MUTATION_TIMEOUT_S` with `subprocess.run`'s timeout, which kills the tool and
not mutmut's worker processes. Any worker left behind would compete with the
next sitting. Measured on neither run so far; `PL-H4PV` records it.

**Built 2026-12-24: the comparison keeps its trees and the next run goes on
from them.** Five changes:

1. `tools/diff_mutation.py` keeps the two trees in `mutation-comparison/`,
   which `.gitignore` holds, instead of a temporary directory that goes with
   the run. `_kept_trees` writes a key beside them, and `_comparison_key`
   builds that key from the commit the branch is compared against, the
   selected tests, and a digest of every file the trees are copied from. A run
   whose key differs builds the trees again. The directory goes once the
   comparison has an answer, so the next branch starts clean.
2. `not_checked` reads the mutants that mutmut has generated but not run, from
   the `.meta` file beside each compared file, where mutmut writes `None` for
   each one it has not decided.
3. `_compared_statuses` takes `resuming`. With it, the base run names those
   mutants in place of its patterns, because mutmut lets a recorded result
   stand only when the command names no mutant at all. Where none is left it
   does not start mutmut and reads the recorded results as they are.
4. `run` takes `keep`, which leaves `mutants/` as it is, so the recorded
   results survive into the resumed run.
5. `bin/docket verify` says what to do. docket names no mutation tool, so it
   cannot know whether a project's own tool can be run again; the project
   writes that sentence as `mutation_timeout_note` in `docket.toml`, and the
   message the check prints when the command runs past its limit ends with it.

**What a session sees.** The resumed run prints, to stderr, how many of the
compared mutants are still to run, so the log of each sitting says how far the
comparison has got.

**Measured.** `tests/unit/test_diff_mutation.py` and the docket tests pass:
147 and 61 of them, on 2026-12-24. The resume itself is not measured against
the envelope sweep, because that run takes two hours a sitting; the first
branch that changes those tests will measure it, and `PL-1BC0`'s own test
proves that a stopped comparison keeps its trees, that the next run is told it
is resuming, and that a comparison of another tree builds its trees again.
