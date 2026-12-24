---
id: PL-73TD
title: pytest.approx also allows 1e-12 whenever abs is not given, so a rel limit written for a small value decides nothing
priority: P2
effort: M
status: done
classes: defect, test
feature: tests-detect-wrong-values
milestone: v0.7.3
touches: .claude/rules/test-oracles.md, tests/conftest.py, tests/integration/controller/test_controller_setup.py, tests/integration/simulation_view/test_simulation_view_two_runs.py, tests/integration/test_compartment_schematic_view.py, tests/reference/test_circuit_wash_in_closed_form.py, tests/reference/test_compartment_amounts_against_oracles.py, tests/unit/test_agent_simulation_validation.py, tests/unit/test_blood.py, tests/unit/test_chart_frame.py, tests/unit/test_circuit.py, tests/unit/test_compartment_primitives.py, tests/unit/test_compartment_schematic.py, tests/unit/test_exponential_approach.py, tests/unit/test_liquid_agent.py, tests/unit/test_matrix_exponential.py, tests/unit/test_model_rewrite.py, tests/unit/test_state_capture.py, tests/unit/test_tissue.py, tests/unit/test_tolerance_spacing.py
deferred-from: v0.7.0 - found after the gate froze; it loosens test limits at rounding scale and changes no simulated or displayed value
added: 2026-12-07
closed: 2026-12-10
pr: 2425
filed-pr: 2405
payoff: a test limit written for a value near the size of rounding decides the result, so a wrong value of that size fails the test instead of passing on pytest's hidden default
tests: tests/unit/test_tolerance_spacing.py::test_a_rel_limit_that_the_default_absolute_limit_overrides_fails, tests/unit/test_tolerance_spacing.py::test_each_element_is_checked_against_the_default_absolute_limit, tests/unit/test_tolerance_spacing.py::test_a_rel_limit_below_the_spacing_is_not_told_to_add_abs_zero, tests/unit/test_tolerance_spacing.py::test_giving_abs_lets_the_rel_limit_decide, tests/unit/test_tolerance_spacing.py::test_a_rel_limit_at_or_above_the_default_absolute_limit_is_left_alone, tests/unit/test_matrix_exponential.py::test_two_compartment_exchange_matches_its_closed_form
---

**Problem.** pytest.approx also allows 1e-12 whenever abs is not given, so a rel limit written for a small value decides nothing

`ApproxScalar.tolerance` in pytest 9.2.0 (`_pytest/approx.py`) returns the
larger of `rel` times the expected value and the absolute limit, and the
absolute limit is `DEFAULT_ABSOLUTE_TOLERANCE`, 1e-12, whenever the caller
gives no `abs`. Only a call that gives `abs` and no `rel` drops the other
limit. So `pytest.approx(x, rel=4 * MACHINE_EPSILON)` with `x` near 1e-14
accepts anything within 1e-12 of `x`: a written limit decides the result
only where `rel` times the expected value is above 1e-12.

**How it was found (2026-12-07, `PL-TLKY`).** A new test of the squaring
allowance compared values near 1.5e-14 with `rel=2 * MACHINE_EPSILON`. It
passed against a mutant that kept the step's squaring count from the first
propagator, which adds 6.7e-15 where 1.55e-14 is right. With `abs=0` it
fails on that mutant. `PL-TLKY` gives `abs=0` to the five comparisons it
wrote.

**How large it is.** A scratch pytest plugin recorded every `pytest.approx`
element compared with `rel` given, `abs` not given, and `rel` times the
expected value below 1e-12. The run of `tests/unit`, `tests/integration` and
`tests/reference` stopped at 84%, because the plugin's wrapper made
`tests/unit/test_tolerance_spacing.py` fail, so the count is a lower bound:
31 distinct lines, all but one with a nonzero expected value. Five of them
are the comparisons `PL-TLKY` has since given `abs=0`. At one line
the written limit would have failed and the default let the test pass:
`test_two_compartment_exchange_matches_its_closed_form` in
`tests/unit/test_matrix_exponential.py`, at the 0.1 s interval, where the
second compartment's expected value is 1.33e-4 and `rel` is 4.6e-15. Its
closed form computes `1 - exp(-k t)` by subtraction, and at that interval
it differs from the same form written with `math.expm1` by 1.1 parts in
10^14, so the oracle there is less exact than the limit asks. The plugin is
`/tmp/claude-0/-home-user/9590e00b-88f5-5f8e-91ee-024a8722f5dc/scratchpad/approxprobe/approx_probe_plugin.py`
(scratch, lost with the container).

**What to do.** The comparison wrapper in `tests/conftest.py` already
refuses a `pytest.approx` limit below the spacing of floats at the compared
value (`PL-NYFZ`). Make it also refuse a comparison that gives `rel` but no
`abs` where `rel` times the expected value is below 1e-12, with a message
saying to give `abs` (0, or a limit with its reason). Then give each of the
lines it finds its `abs`, and fix the closed form in the matrix exponential
test. Rule 7 of `.claude/rules/test-oracles.md` should say the same in one
sentence. The check is deterministic, and the failure is silent: a test with
a written limit passes while the limit decides nothing.

**Why it matters.** A tolerance written next to a comparison tells a reader
how close the code must come to its oracle. Where the default decides
instead, a test of a value near the size of rounding passes whatever the code
computes, while its comment says the limit is a few roundings. Mutation
testing will not show it either, because a mutant that changes such a value
by less than 1e-12 survives as if no test read it.

**Done when.** The suite refuses a `pytest.approx` comparison that gives `rel`
and no `abs` where `rel` times the expected value is below pytest's default
absolute limit, and its message says to give `abs` with a reason. Every
comparison the refusal finds gives its `abs`, the matrix exponential test's
closed form no longer loses digits to the subtraction, and rule 7 of
`.claude/rules/test-oracles.md` says that `abs` must be given.

**Generator check.** The fact misread is the limit that `pytest.approx`
actually applies, which is not always the one the test writes. `PL-NYFZ`
covered the other side of the same fact, a limit below the spacing of floats,
and no generator head states it, so this is a one-off sibling of `PL-NYFZ`
rather than a re-entry of a fix that should have covered it.

**Built 2026-12-10.** The comparison wrapper in `tests/conftest.py` now asks
pytest for the limit that `rel` alone gives, by building the same comparison
with `abs=0`, and fails the test where the tolerance pytest applies is larger.
Reading the limit from pytest keeps pytest's rule for combining `rel` and
`abs` in one place.

A scratch plugin that records rather than fails ran the whole suite twice
(14,527 tests each time, 3 skipped). It found 31 lines where `rel` was given,
`abs` was not, and `rel` times the expected value was below 1e-12. One is
`test_the_tolerance_is_pytests_own_combination_of_rel_and_abs` in
`tests/unit/test_tolerance_spacing.py`, which now gives `abs=1e-12` on
purpose. The other 30 give `abs=0`. The second run recorded, for each line,
the largest difference as a share of the written limit. Apart from the matrix
exponential line, the largest share was a quarter, in
`test_either_form_closes_the_textbook_share_of_the_gap`, so each line passes
its written limit with room to spare. Two of the 30 lines are in
`tests/reference/` (`test_circuit_wash_in_matches_a_closed_form_written_from_literals`
and `test_each_amount_matches_the_coupled_oracle`), so the pull request waits
on the owner's read of those two lines.

The matrix exponential closed form now computes the share of the gap closed
as `-expm1(-k t)`. At 0.1 s the second compartment's expected value then
matches the propagator exactly, and the other five elements differ by at
most 5% of their written limit. The old closed form fails with `abs=0`: the copy of
the test with the subtraction restored failed at 0.1 s with "Max absolute
difference: 1.4907779871675686e-18", "Max relative difference:
1.1187995000990573e-14", and the expected value printed as
"0.00013324800261669406 ± 6.1e-19".

The two new refusal tests fail against the conftest before this change:
`uv run pytest -q tests/unit/test_tolerance_spacing.py` with `tests/conftest.py`
taken from the claim commit failed
`test_a_rel_limit_that_the_default_absolute_limit_overrides_fails` and
`test_each_element_is_checked_against_the_default_absolute_limit`, each with
"Failed: DID NOT RAISE Failed".

The same run counted bare `pytest.approx` comparisons, which give neither
limit, of nonzero values below 1e-6, where the same default decides. It
found five test lines, filed as `PL-24W4`.

**Docs checked.** `docs/VERIFICATION.md` (the matrix exponential section and
the lines naming `test_circuit.py` and `test_tissue.py`), `docs/INTERFACE.md`
(the lines naming the changed chart, schematic, controller and two-run
tests), `docs/PARAMETERS.md` (the line naming `test_circuit.py`),
`docs/ARCHITECTURE.md` (the paragraphs naming `tests/conftest.py` and
`test_compartment_schematic.py`), `docs/apparatus.md`, `docs/maintainer.md`
and `docs/mutation-testing.md` (the lines naming `conftest.py`), and
`subprojects/docket/README.md` (the two lines naming `conftest.py`). None
states a tolerance or the closed form that this change alters.
`docs/releases/v0.6.15.md` names `PL-NYFZ` as released history and stays as
it is.

**Owner's read, 2026-12-10.** The pull request held for the owner's read of
the two `tests/reference/` lines. The question put to him, recorded as the
Owner-ask on `e4247035` and posted as a decision card, was whether those two
tests should hold the simulator to the closeness their own text states, with
`abs=0`, or keep pytest's 1e-12 allowance written out. He answered "Whatever
is best practice" (project owner, 2026-12-10, ratified, over writing the
1e-12 allowance down). The research behind the recommendation gives one
answer. PEP 485, the design note for `math.isclose`
(https://peps.python.org/pep-0485/, read in full), sets the default absolute
tolerance to zero because "Any non-zero default might result in user's tests
passing totally inappropriately". NumPy's `numpy.testing.assert_allclose`
takes `rtol=1e-07, atol=0` (the NumPy v2.2 manual's page for it, read in
full), so it also allows no absolute difference unless one is given. Both
lines keep `abs=0`, as built.
