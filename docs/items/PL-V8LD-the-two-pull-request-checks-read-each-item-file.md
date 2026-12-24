---
id: PL-V8LD
title: The two pull request checks read each item file on main with its own git show, so in a project container they take 7 minutes of every make check and the close-out audit passes its 30-minute limit
status: untriaged
touches: tools/pr_title_check.py, tests/unit/test_pr_title_check.py
added: 2026-12-24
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
