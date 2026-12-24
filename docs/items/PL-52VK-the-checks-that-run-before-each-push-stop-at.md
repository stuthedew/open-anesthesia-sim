---
id: PL-52VK
title: The checks that run before each push stop at their 100-second limit in a project container, so a push there goes out unchecked: the document check alone takes 134 s
status: untriaged
added: 2026-12-24
filed-pr: 2450
---

**Problem.** The checks that run before each push stop at their 100-second limit in a project container, so a push there goes out unchecked: the document check alone takes 134 s

**Measured 2026-12-24** in a project container with four cores, while cutting v0.7.4 (`PL-H8HQ`). The push of `f6367f95` ran with nothing else on the machine, and `.claude/hooks/push_check_guard.py` reported that all six of its checks stopped at the limit: `doc_check`, `docket check`, `workflow_paths_check`, `fixture_id_check`, `type_ignore_check` and the line-split tests. The push before it, at `c78566a5`, got the same report, though the close-out audit may have been running beside it. By hand, `tools/doc_check.py check` took 134 s and `bin/docket check` 26 s, both beside the audit's test run. `PL-DST3` measured `doc_check` at 38 to 101 s on 2026-11-03, which is where `DEADLINE = 100` comes from.

**Why it matters.** The guard exists to stop a push that would fail on GitHub. Where it always runs out of time, every push waits 100 s and is then let through unchecked, and the note that says so becomes one that sessions learn to skip.

**Where the time goes.** A `cProfile` run of `doc_check` with the machine otherwise idle took 184 s, profiler included. 48 s of it was 128 child processes, of which `measure_digest`, which runs the session-start digest, accounts for 37 s. `check_quoted_sources` took 45 s, `check_host_claims` 18 s, `check_math_delimiters` 17 s and `check_citations` 15 s.

**Not measured.** Why the five other checks also stopped at the limit, when `docket check` alone took 26 s. All six start together on four cores, so they may only be waiting for each other.

**First step.** Time the six checks together on an idle container. Then decide between making `doc_check` faster and having the guard run only the checks that finish well inside its limit.

**Generator check.** Not a generator on this evidence: it is one limit, set once from a measurement that the document check has since outgrown. `PL-V8LD` fixed a different cost, one `git` process for each item file.
