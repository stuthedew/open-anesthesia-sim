---
id: PL-24W4
title: A bare pytest.approx of a nonzero value below 1e-6 is decided by pytest's 1e-12 absolute default rather than its one part in a million, at five test sites
status: untriaged
feature: tests-detect-wrong-values
touches: tests/conftest.py, tests/unit/test_tolerance_spacing.py, .claude/rules/test-oracles.md
added: 2026-12-10
filed-pr: 2425
---

**Problem.** A bare pytest.approx of a nonzero value below 1e-6 is decided by pytest's 1e-12 absolute default rather than its one part in a million, at five test sites

A `pytest.approx` that gives neither `rel` nor `abs` applies the larger of
one part in a million of the expected value and 1e-12 (`ApproxScalar.tolerance`
in pytest 9.2.0's `_pytest/approx.py`). Below an expected value of 1e-6 the
1e-12 is the larger, so the comparison allows more than one part in a
million: 0.17% at 5.8e-10, and 1,000% at 1e-13. `.claude/rules/test-oracles.md`
rule 7 says a bare `pytest.approx` chooses no value and needs no comment, so a
reader assumes the one part in a million.

**How it was found (2026-12-10, `PL-73TD`).** A scratch pytest plugin
recorded every bare `pytest.approx` element with a nonzero expected value
below 1e-6 over the whole suite (14,527 tests). It found six lines. One is
`test_the_default_tolerance_passes_at_every_scale` in
`tests/unit/test_tolerance_spacing.py`, which tests the defaults on purpose.
The other five are:

1. `test_the_window_ends_on_the_sample_the_readouts_were_built_from` in
   `tests/integration/controller/test_controller_running.py`, at 8.3e-9.
2. `test_hiding_a_trace_changes_only_what_is_drawn` in
   `tests/integration/simulation_view/test_simulation_view_readouts.py`, at
   values down to 7.0e-9.
3. `test_each_curve_is_drawn_from_its_own_compartment_and_ends_at_the_readout`
   and `test_a_hidden_trace_is_not_drawn_and_is_current_when_shown_again` in
   `tests/integration/test_qt_chart.py`, at values down to 5.8e-10.
4. `test_the_scale_floor_carries_the_relative_error_before_anything_is_delivered`
   in `tests/unit/test_agent_simulation_validation.py`, at 1e-13.

In every one of them the compared values were equal, so each passes as an
exact comparison or with `rel=1e-6, abs=0`. The hazard is the next wrong value:
a curve or readout that differs from its source by less than 1e-12 passes.

**What to do.** Decide whether the comparison wrapper in `tests/conftest.py`
also refuses a bare `pytest.approx` whose nonzero expected value is below
1e-6. An expected value of exactly 0 is the case pytest's absolute default
exists for, and it would stay allowed. Then give the five lines a written
limit, or `==` where the value is read rather than computed, and say the same
in rule 7. `PL-73TD` built the refusal for a `rel` with no `abs`, which is the
same misread fact, so its message and tests are the pattern to follow.
