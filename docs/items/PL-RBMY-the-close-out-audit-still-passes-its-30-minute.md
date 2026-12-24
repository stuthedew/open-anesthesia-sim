---
id: PL-RBMY
title: The close-out audit still passes its 30-minute limit on make check in a project container after PL-V8LD, because the test suite alone now runs for more than 26 minutes
priority: P2
effort: M
status: done
classes: defect, infra
feature: verify-false-reject
milestone: v0.7.5
touches: subprojects/docket/src/docket/verify.py, subprojects/docket/tests/test_verify.py, subprojects/docket/README.md, .claude/skills/docket/modes/picking.md, tests/unit/test_supported_range_edges.py, tests/integration/test_area_header_page_scroll.py
deferred-from: v0.8.0 - measured and filed 2026-12-24, after the 2026-12-10 freeze
added: 2026-12-24
closed: 2026-12-24
pr: 2452
payoff: the close-out audit refuses a branch for a check that failed or hung, never for a test suite that is merely long
tests: subprojects/docket/tests/test_verify.py::test_a_check_that_goes_on_printing_outlasts_the_limit_on_silence, subprojects/docket/tests/test_verify.py::test_a_check_that_goes_silent_is_stopped_and_shows_the_last_it_printed, subprojects/docket/tests/test_verify.py::test_a_check_that_closes_its_output_and_goes_on_is_stopped_too, subprojects/docket/tests/test_verify.py::test_a_check_that_ignores_the_request_to_stop_is_killed, subprojects/docket/tests/test_verify.py::test_the_project_s_check_says_how_long_it_took
---

**Problem.** The close-out audit still passes its 30-minute limit on make check in a project container after PL-V8LD, because the test suite alone now runs for more than 26 minutes

**Seen 2026-12-24**, closing the v0.7.4 cut (`PL-H8HQ`) at `57e2cc0d` in a project container with four cores. `bin/docket verify --self PL-H8HQ` printed `REJECT`, and its one failed line was `Command 'make check' timed out after 1800 seconds`. The suite was still running 1,561 s after it started, with nothing else of the session's on the machine but calls that slept. Earlier the same day the whole audit took 26 minutes, for the v0.7.3 cut. An earlier run of the audit on this branch also had its suite running after 1,184 s, and was stopped before it ended.

**What the session did instead.** It ran the 25 other lines of `make check` by hand, four at a time. All passed, in about 95 s together. It took the test suite's pass from GitHub, where both parts and the coverage check passed on the same commit. Then it merged.

**Why it matters.** The audit is the close-out's proof. Where it runs out of time with nothing wrong, each session has to work out again that the `REJECT` is only the limit, which is how a real one gets skimmed. `PL-V8LD` took about 7 minutes out of `make check` and the suite has used the room again: `PL-C5TS` and `PL-3QYG` both added Qt tests the same day.

**Not measured.** Which tests take the time here, and how much of the suite's growth came from those two items. GitHub ran the two parts side by side in about 9 minutes each.

**First step.** Run the suite here once with `--durations=40` on an idle container. Then decide between a longer limit in `subprojects/docket/src/docket/verify.py` (`_run`, 1,800 s), an audit that takes GitHub's result for the same commit, and cheaper Qt tests.

**Generator check.** Two items now name this limit, `PL-V8LD` and this one, with one cause each. A third would make it a generator: a fixed limit on a suite that grows.

**Cause, found 2026-12-24.** The audit stopped `make check` 1,800 s after it
started, whether or not it was still working. The suite grows and a project
container is slower than GitHub's runners, so any limit on the total is reached
in time. On GitHub the pytest step took about 505 s in late November and 858 s
on 2026-12-24. Over the newest 100 successful push runs (#10014 to #10565) its
median is 705 s, and over the last five it is 957 s.

**Where the suite's time goes.** Run once here on the unmodified branch, with
nothing beside it: 14,915 tests passed in 1,095 s. Of the 1,541 s of test time
added since 2026-11-28, three tests are 972 s, and the Qt tests this brief
suspected are not the main part:

1. `test_each_checked_type_admits_only_what_its_functions_compute`, 537 s
   (added 2026-12-08, #2413).
2. `test_a_page_scrolled_sideways_keeps_each_line_of_an_area_s_header_and_pinned_row_whole`,
   284 s (added 2026-11-28, #2372).
3. `test_a_generated_run_of_the_supported_length_keeps_what_must_hold`, 150 s.

**Built 2026-12-24.**

1. **The audit stops the check only once it has printed nothing for ten
   minutes**, and says what it last printed. It has no limit on the total, and
   its report gives the time the check took, so growth shows at each close-out.
   A check that hangs goes silent, however slow the machine is, and pytest
   prints a dot as each test ends. CircleCI's `no_output_timeout` has the same
   default of ten minutes
   (<https://raw.githubusercontent.com/circleci/circleci-docs/main/docs/reference/modules/ROOT/pages/configuration-reference.adoc>),
   and so does Travis CI's limit
   (<https://docs.travis-ci.com/user/common-build-problems/>). The audit also
   stops everything the check started. Stopping only the shell left the tests
   running.
2. **The first test reads each unchangeable starting record once.** It opened a
   new simulated run for each of about 47,000 drawings, to copy six fractions
   from it. Its cases that took 175 s, 78 s and 41 s in the full run now take
   about 6 s each. After 148,000 uses, each of the 22 shared records still
   equalled two built afresh, field by field.
3. **The second test finds the scroll boxes around a widget by walking up from
   it**, where it searched the whole page for each widget. Run beside the old
   search at 503,214 placements, it found the same boxes every time.

The third test runs whole simulations, so its time is its work, and it is
unchanged.

**Not taken.** A longer total limit, which the suite would reach again. Taking
GitHub's result for the same commit, which would leave the audit unable to
close a branch on its own evidence.

**Left as it is.** `PYTEST_BASELINE_S` in `tools/main_ci_status.py` is 695 s,
and the drift line at session start says that the last five runs are 1.38 times
that. A median taken today gives 705 s, which would leave the line as it is, and
this branch shortens the suite. Measure it again if the line is still there
after the next 100 runs on `main`.

**Documents checked 2026-12-24.** `subprojects/docket/README.md` now describes
the limit, and `.claude/skills/docket/modes/picking.md` no longer gives 1,800 s.
`docs/mutation-testing.md` names the changed tests that the mutation check
leaves out. `docs/apparatus.md`, `docs/maintainer.md`, `docs/worker.md` and
`.claude/skills/docket/modes/close-out.md` say nothing of the old limit.

**Generator check, 2026-12-24.** Not a generator. The limit on the total is
gone, so a third item cannot name it.
