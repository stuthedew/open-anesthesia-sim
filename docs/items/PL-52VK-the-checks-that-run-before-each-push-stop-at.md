---
id: PL-52VK
title: The checks that run before each push stop at their 100-second limit in a project container, so a push there goes out unchecked: the document check alone takes 134 s
priority: P2
effort: S
status: done
classes: defect, infra
milestone: v0.7.5
touches: .claude/hooks/push_check_guard.py, tests/unit/test_push_check_guard.py, tools/doc_check.py, tests/unit/test_doc_check.py, tools/rules_paths_check.py, tests/unit/test_line_splits.py, subprojects/docket/src/docket/vcs.py, subprojects/docket/src/docket/instructions.py, subprojects/docket/src/docket/python.py
deferred-from: v0.8.0 - measured and filed 2026-12-24, after the 2026-12-10 freeze
added: 2026-12-24
closed: 2026-12-24
pr: 2452
filed-pr: 2450
payoff: a push from a project container is checked before it goes out, so a fault the checks can find is fixed before it costs a red run on GitHub
tests: tests/unit/test_push_check_guard.py::test_a_check_that_finished_behind_a_slow_one_keeps_its_answer, tests/unit/test_push_check_guard.py::test_a_check_with_a_long_report_finishes_behind_a_slow_one, tests/unit/test_doc_check.py::test_no_digest_leaves_the_hook_unrun_and_says_its_size_was_not_measured, tests/unit/test_doc_check.py::test_a_run_asks_git_once_for_the_tracked_files_and_for_the_default_branch_s_files
---

**Problem.** The checks that run before each push stop at their 100-second limit in a project container, so a push there goes out unchecked: the document check alone takes 134 s

**Measured 2026-12-24** in a project container with four cores, while cutting v0.7.4 (`PL-H8HQ`). The push of `f6367f95` ran with nothing else on the machine, and `.claude/hooks/push_check_guard.py` reported that all six of its checks stopped at the limit: `doc_check`, `docket check`, `workflow_paths_check`, `fixture_id_check`, `type_ignore_check` and the line-split tests. The push before it, at `c78566a5`, got the same report, though the close-out audit may have been running beside it. By hand, `tools/doc_check.py check` took 134 s and `bin/docket check` 26 s, both beside the audit's test run. `PL-DST3` measured `doc_check` at 38 to 101 s on 2026-11-03, which is where `DEADLINE = 100` comes from.

**Why it matters.** The guard exists to stop a push that would fail on GitHub. Where it always runs out of time, every push waits 100 s and is then let through unchecked, and the note that says so becomes one that sessions learn to skip.

**Where the time goes.** A `cProfile` run of `doc_check` with the machine otherwise idle took 184 s, profiler included. 48 s of it was 128 child processes, of which `measure_digest`, which runs the session-start digest, accounts for 37 s. `check_quoted_sources` took 45 s, `check_host_claims` 18 s, `check_math_delimiters` 17 s and `check_citations` 15 s.

**Not measured.** Why the five other checks also stopped at the limit, when `docket check` alone took 26 s. All six start together on four cores, so they may only be waiting for each other.

**First step.** Time the six checks together on an idle container. Then decide between making `doc_check` faster and having the guard run only the checks that finish well inside its limit.

**Generator check.** Not a generator on this evidence: it is one limit, set once from a measurement that the document check has since outgrown. `PL-V8LD` fixed a different cost, one `git` process for each item file.

**Cause, found 2026-12-24.** There were two.

1. **The guard threw away answers it already had.** `push_check_guard.py`
   starts its six checks together, and then waited for them one after another,
   `doc_check` first. Once `doc_check` had used the 100 s, each later check was
   asked with no time left, and Python's `communicate(timeout=0)` raises even
   for a process that finished long before. So a check that had already found a
   failure was reported as stopped, and the push went out. Run together on an
   idle container, the five others all finish within 13 s.
2. **`doc_check` used the whole 100 s.** 30 s of it ran the session-start digest
   only to print the digest's size, which no verdict uses. It asked git 97 times
   for two lists of files, and each git process costs about 55 ms here, because
   the container screens every git command. It also split the same text into
   words, and parsed the same modules, several times.

**Built 2026-12-24.** The guard keeps each check's answer as it finishes, so
one slow check no longer hides what the others found. It runs `doc_check` with
`--no-digest`, a new option that leaves the digest unrun and prints that its
size was not measured. `make check` still measures it. `doc_check` now lists the
files once in each run, through one `GitRunner`, and splits each text once. No
check was removed, and the limit is still 100 s.

**Measured 2026-12-24** in a project container with four cores.

1. The whole guard, all six checks together, took 54.8 s and 49.7 s in two runs.
2. `doc_check` alone took 93.0 s at `origin/main` and 49.7 s on this branch as
   the guard runs it, one straight after the other. The same commit took 33 s an
   hour earlier, so the container's own speed varies by about 1.4 times.
3. The report of `doc_check` before and after differs only in the digest's row
   and in the line that says the digest was not measured.

The first push after the change was refused, correctly, for two faults in this
branch's own new code. `type_ignore_check` and the line-split tests had named
them.

**Not taken.** A longer limit, or fewer checks in the guard: either leaves the
time where it was. Going round the container's git wrapper, which is a security
measure.

**Not changed.** The session-start digest itself asks git about 165 times, a few
for each unmerged branch, and takes about 15 s of a session's start in a
container. The questions differ from branch to branch, so listing the files once
does not help there.

**Documents checked 2026-12-24.** `docs/apparatus.md`,
`docs/resident-instructions.md` and the `pull-request` skill name the guard, and
what they say is still true. None says how long it takes.
