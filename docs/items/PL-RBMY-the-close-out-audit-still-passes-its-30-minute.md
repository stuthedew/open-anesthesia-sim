---
id: PL-RBMY
title: The close-out audit still passes its 30-minute limit on make check in a project container after PL-V8LD, because the test suite alone now runs for more than 26 minutes
status: untriaged
added: 2026-12-24
---

**Problem.** The close-out audit still passes its 30-minute limit on make check in a project container after PL-V8LD, because the test suite alone now runs for more than 26 minutes

**Seen 2026-12-24**, closing the v0.7.4 cut (`PL-H8HQ`) at `57e2cc0d` in a project container with four cores. `bin/docket verify --self PL-H8HQ` printed `REJECT`, and its one failed line was `Command 'make check' timed out after 1800 seconds`. The suite was still running 1,561 s after it started, with nothing else of the session's on the machine but calls that slept. Earlier the same day the whole audit took 26 minutes, for the v0.7.3 cut. An earlier run of the audit on this branch also had its suite running after 1,184 s, and was stopped before it ended.

**What the session did instead.** It ran the 25 other lines of `make check` by hand, four at a time. All passed, in about 95 s together. It took the test suite's pass from GitHub, where both parts and the coverage check passed on the same commit. Then it merged.

**Why it matters.** The audit is the close-out's proof. Where it runs out of time with nothing wrong, each session has to work out again that the `REJECT` is only the limit, which is how a real one gets skimmed. `PL-V8LD` took about 7 minutes out of `make check` and the suite has used the room again: `PL-C5TS` and `PL-3QYG` both added Qt tests the same day.

**Not measured.** Which tests take the time here, and how much of the suite's growth came from those two items. GitHub ran the two parts side by side in about 9 minutes each.

**First step.** Run the suite here once with `--durations=40` on an idle container. Then decide between a longer limit in `subprojects/docket/src/docket/verify.py` (`_run`, 1,800 s), an audit that takes GitHub's result for the same commit, and cheaper Qt tests.

**Generator check.** Two items now name this limit, `PL-V8LD` and this one, with one cause each. A third would make it a generator: a fixed limit on a suite that grows.
