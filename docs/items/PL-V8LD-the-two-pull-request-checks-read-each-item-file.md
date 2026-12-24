---
id: PL-V8LD
title: The two pull request checks read each item file on main with its own git show, so in a project container they take 7 minutes of every make check and the close-out audit passes its 30-minute limit
priority: P2
effort: S
status: done
classes: defect, infra
milestone: v0.7.4
touches: tools/pr_title_check.py, tests/unit/test_pr_title_check.py, tests/unit/test_pr_record_check.py
deferred-from: v0.8.0 - measured and filed 2026-12-24, after the 2026-12-10 freeze
added: 2026-12-24
closed: 2026-12-24
pr: 2445
payoff: the close-out audit finishes inside its limit in a project container, so a branch is closed with the audit's own verdict
tests: tests/unit/test_pr_title_check.py::test_a_read_is_asked_through_the_batched_runner, tests/unit/test_pr_title_check.py::test_a_silence_from_the_runner_is_asked_again_so_the_caller_gets_git_s_reason
---

**Problem.** The two pull request checks read each item file on main with its own git show, so in a project container they take 7 minutes of every make check and the close-out audit passes its 30-minute limit

**Measured 2026-12-24**, on the branch of pull request #2441 in a project
container with four cores. `make check` finished its test run about 23 minutes
after it started, and then reached these two checks. `bin/docket verify --self`
stops `make check` at 1,800 s (`_run` in `subprojects/docket/src/docket/verify.py`),
which came during the second of the two, so the audit printed `REJECT` although
no check had failed. The session ran the remaining checks by hand to close the
branch. Run side by side there, `tools/pr_title_check.py --discover` took 215 s
and `tools/pr_record_check.py --discover` took 216 s. On GitHub they took 18 s
and 16 s.

**Cause.** Both call `closed_items_at` in `tools/pr_title_check.py`, which runs
one `git show` for each file in `docs/items/` at the base. There were 3,443
files. One `git` call takes about 60 ms in a project container, where a wrapper
script screens each command, so the reads take about 210 s.

**Why it matters.** The audit is the close-out's proof, and in a project
container it can now fail on its time limit with every check green. The next
branch will meet the same limit, because the test run and the number of item
files both grow.

**A likely fix.** `GitRunner` in `subprojects/docket/src/docket/vcs.py` already
answers many `git show REF:PATH` reads from one `git cat-file --batch` process
(`PL-0J9K`). `closed_items_at` could read through one `GitRunner` rather than
through `_git`. `pr_record_check.py` uses the same function, so one change
speeds up both.

**Built 2026-12-24.** `_git` in `tools/pr_title_check.py` asks through one
`GitRunner`, whose `git cat-file --batch` answers every `git show REF:PATH`
from a single process, which is the home `PL-0J9K` built for this. The runner
is made once for the command and closed at exit, because a `cat-file` process
must not outlive what opened it, and it remembers nothing: the batch is the
point, and a memo over a whole command could answer a moved ref from before it
moved.

A silence from the runner is asked again through `read_git`. The runner reports
only that git said nothing, while the caller is owed the reason git gave, and
`pr_record_check.py` prints that reason when it cannot read a tree. That costs
one process on the failing path alone.

**Measured in this container, 2026-12-24.** `tools/pr_title_check.py
--discover` took 10.9 s and `tools/pr_record_check.py --discover` took 9.4 s,
against 215 s and 216 s before. The store holds 3,452 item files today.

**Tests.** `test_a_read_is_asked_through_the_batched_runner` and
`test_a_silence_from_the_runner_is_asked_again_so_the_caller_gets_git_s_reason`
in `tests/unit/test_pr_title_check.py` hold the two halves. Both test modules
gained a fixture that refuses a `git cat-file --batch` process and lets every
other `Popen` through, because their fakes answer `subprocess.run` and the
batch would otherwise read the repository the suite itself runs in.

**Documents checked.** `docs/mutation-testing.md` says nothing about these two
checks. `docs/apparatus.md` and `docs/maintainer.md` name the checks but not
how they read the store.

**Generator check.** Not a generator: one function, found once, and the home it
now reads through is the one every other batched read in the repository uses.
