---
id: PL-TLKY
title: At the one-second step the agent balance's fixed limit of one part in 10**9 is below one propagator's derived rounding bound at the stiffest envelope corners (9.3e-9 at 22 squarings), so the check refuses the first step at 8 of the 96 corners, and it is two thirds of the derived bound for a shipped agent's longest run (1.5e-9); decide whether the limit should widen by what squarings add, which PL-D88N recorded as the shape for the day a shipped step first needed a squaring
priority: P1
effort: M
status: done
classes: safety
feature: floating-point-domain
milestone: v0.7.0
touches: src/anesthesia_sim/core/rounding.py, src/anesthesia_sim/core/agent_simulation_validation.py, src/anesthesia_sim/core/uptake_system.py, src/anesthesia_sim/core/matrix_exponential.py, src/anesthesia_sim/core/stored_states.py, src/anesthesia_sim/core/numerical_envelope.py, tests/integration/approved_interface_strings.json, tests/unit/test_numerical_envelope.py, docs/MODEL.md, docs/VERIFICATION.md, docs/INTERFACE.md, docs/ARCHITECTURE.md, .claude/rules/run-is-its-definition.md, tests/unit/test_numerical_envelope_sweep.py, tests/unit/test_agent_simulation_validation.py, tests/unit/test_bare_numbers.py, tests/unit/test_generated_runs.py, tests/unit/test_matrix_exponential.py, tests/unit/test_record_writes.py, tests/unit/test_resume_at.py, tests/unit/test_rounding.py, tests/unit/test_state_capture.py, tests/unit/test_stored_states.py, src/anesthesia_sim/core/simulation.py, tests/unit/test_simulation.py, tests/unit/test_uptake_system_failure.py, tests/unit/test_record_restores.py
deferred-from: v0.7.0 - not live: checked 2026-11-22 at d4e8200c: the fixed limit refuses only at the envelope's stiffest corners (alveolar volume 0.01 L, blood:gas coefficient 10 000), which no shipped agent or patient file reaches; a shipped agent's step needs at most three squarings and its 24-hour residual was at most 9.8e-12, and the limit errs only toward a halt, so no user can see a wrong value now
added: 2026-11-21
closed: 2026-12-08
pr: 2405
payoff: The check that halts a run whose agent does not add up neither halts a correct run nor lets a real accounting error pass, at every step a run can take.
tests: tests/unit/test_agent_simulation_validation.py::test_the_relative_limit_widens_by_what_each_steps_squarings_add, tests/unit/test_agent_simulation_validation.py::test_a_residual_just_inside_the_widened_limit_passes_and_just_outside_it_halts, tests/unit/test_agent_simulation_validation.py::test_a_day_of_the_stiffest_steps_stays_inside_the_largest_allowance, tests/unit/test_numerical_envelope_sweep.py::test_every_core_operation_holds_its_equations_at_every_envelope_corner, tests/unit/test_numerical_envelope_sweep.py::test_a_step_after_a_settings_change_widens_the_limit_by_the_new_settings_squarings, tests/unit/test_rounding.py::test_a_steps_squarings_add_ten_times_one_less_than_their_power_of_two, tests/unit/test_rounding.py::test_the_widened_limit_is_never_below_the_summed_bound_of_a_supported_run, tests/unit/test_resume_at.py::test_a_branch_is_held_to_its_parent_s_widened_limit_and_steps_as_its_parent_does, tests/unit/test_stored_states.py::test_a_second_s_allowance_above_what_the_steps_before_it_can_add_is_refused
---

**Problem.** At the one-second step the agent balance's fixed limit of one part in 10**9 is below one propagator's derived rounding bound at the stiffest envelope corners (9.3e-9 at 22 squarings), so the check refuses the first step at 8 of the 96 corners, and it is two thirds of the derived bound for a shipped agent's longest run (1.5e-9); decide whether the limit should widen by what squarings add, which PL-D88N recorded as the shape for the day a shipped step first needed a squaring

**Where it was found.** `PL-SZ6G` (a run's time as a whole number of seconds), 2026-11-21, after `core/rounding.py` was merged in.

**What was measured.** `tests/unit/test_numerical_envelope_sweep.py` takes one one-second step at each of 96 volume and coefficient corners, from 3 openings, 27 flow corners and 2 sets of perfusion fractions: 15 552 first steps. Every step that needs fewer than 22 squarings passes the agent balance. Of the 864 that need 22, the check refuses 76, at 8 corners, and the largest imbalance is 1.7e-9 of the agent handled. All 8 have an alveolar volume of 0.01 L and a blood:gas coefficient of 10 000, with the circuit or the venous pool at 10 000 L. At the 0.1 s step the same corners passed their first step and halted within seconds (`PL-D88N`, the fixed mass-balance tolerance). A shipped agent's step needs 2 squarings at its default flows and 3 at the widest. Its derived bound over 24 h is `run_rounding(3, 86 400)`, 1.5e-9, and the measured residual is at most 9.8e-12.

**What `PL-D88N` recorded.** The project owner kept the limit fixed on 2026-10-31 (ratified), with a test that required every shipped step to need no squaring. The item says that the first failure of that test is "the moment to choose a tolerance that widens only by what the squarings add", and names that shape as its option C. The one-second step is that failure. `PL-SZ6G` restated the test as "at most three squarings" and kept the limit, because the derived bound for the longest shipped run did not grow: it was 1.9e-9 for 24 h at 0.1 s.

**Checked 2026-11-22**, at `d4e8200c`. `grep -n "AGENT_ACCOUNTING_RELATIVE_TOLERANCE" src/anesthesia_sim/core/rounding.py` prints `AGENT_ACCOUNTING_RELATIVE_TOLERANCE: Final = 1e-9`, and its docstring still says that a run at the stiffest envelope corners halts on its first step "although nothing is wrong with its accounting". The limit is still fixed.

**Why it matters.** The agent balance is the check that halts a run whose agent does not add up. A limit below the rounding that a correct step can carry halts a correct run, and a limit above what rounding explains lets a real accounting error pass. Today the fixed limit errs only toward halting, and only at inputs no shipped agent or patient reaches. A shipped agent's longest run has a derived bound of one and a half times the limit, so the limit no longer covers the arithmetic's own worst case.

**Decision needed.** Whether the limit stays at 1e-9 for every run, or widens by what the squarings of the run's own step add. The choice is the owner's, because it sets the threshold of a safety check in `core/`.

**Recommendation:** widen by the squarings, `PL-D88N`'s option C, and keep 1e-9 as the least the limit can be. With `PROPAGATOR_ROUNDING_UNITS` of 10 for each step, option C adds 10 times (2**3 - 1) times 86 400 times 2.2e-16 to a shipped agent's longest run, which is 1.3e-9, so its limit would be at most 2.3e-9. A profile at the stiffest corners could then take its steps. No shipped or realistic profile is near those corners today, so nothing a user can reach changes either way, and the item is not urgent.

**Done when.** The agent balance's limit is the one the owner chose, `docs/MODEL.md` and `core/rounding.py` state it and its reason, and a test shows that a correct one-second step at the stiffest envelope corners passes or halts as that choice says.

**Generator check.** An instance of the fact that `PL-GJ1W` (no one place states how far a computed value can be from the exact one) names: how far a computed value can be from the exact one, and so what a comparison on it proves. That head is still open, so this is not a re-entry. `PL-D88N` recorded this case in advance as the moment to choose, so its fix did not miss it.

**Answered 2026-11-22 (project owner, 2026-11-22, ratified, over keeping the fixed 1e-9 for every run).** The owner asked that each item needing him be settled by standard practice. The limit widens by what the run's own squarings add, `PL-D88N`'s option C, and 1e-9 stays the least it can be. Standard practice in floating-point work is that a tolerance for a computed quantity comes from a rounding error analysis of the computation, not from a fixed number chosen once. `core/rounding.py` already derives the propagator's bound that way, from the model in Higham and Mary, "A new approach to probabilistic rounding error analysis", MIMS EPrint 2018.33, eq. 1.2 and Lemma 2.2 (cited in that module and read there on 2026-11-22). The owner's rule of 2026-11-14 is that published error bounds are derived and measured values serve only as checks. A fixed limit below the derived bound breaks that rule. For a shipped agent's longest run the limit becomes at most 2.3e-9, as worked out above. A real accounting error larger than the derived bound still halts the run.

**Done when, as answered.** The agent balance's limit is 1e-9 plus 10 times (2**s - 1) times 2**-52 for each step of the accounting period, where s is the number of squarings that step needs, read from `core/rounding.py`. `docs/MODEL.md` states the limit and its reason. A test shows that a correct one-second step at the stiffest envelope corners passes, and that an imbalance just above the widened limit still halts. (Corrected 2026-12-07 from "the larger of 1e-9 and the derived rounding bound", which was `PL-D88N`'s option A, as the 2026-11-23 note below explains.)

**Checked 2026-11-23, before building (thread for the v0.7.0 P1 items).** Two
findings change the work, so it was not started in that thread.

1. **The answered formula is stated two ways.** The recommendation the owner
   ratified is `PL-D88N`'s option C, which adds what the squarings add to the
   fixed limit: 1e-9 plus 10 times (2**s - 1) times `MACHINE_EPSILON` for each
   step, which is at most 2.3e-9 for a shipped agent's longest run, as the
   answer itself works out. "Done when, as answered" instead says "the larger
   of 1e-9 and the derived rounding bound", which is `PL-D88N`'s option A,
   the one the owner turned down on 2026-10-31. It would give 1.53e-9 for the
   same run. The ratified option and its worked figure are option C, so build
   option C, and correct the "Done when" line in the same commit.
2. **The item is larger than S.** The validator does not know the squarings
   of the step it checks, and an allowance summed over the steps of an
   accounting period is run state. It has to be captured and restored with
   the totals, and carried by a resumed run, as `TotalsCompensation` carries
   the compensation terms through `AgentUptakeSystem.resume_at` and the record
   of stored states. Otherwise a resumed run would be held to a tighter limit
   than the run it came from, and identical inputs would no longer give
   identical results. The squaring count also has to leave
   `core/matrix_exponential.py`, which keeps it private in `_squarings_for`.
   The work touches `core/agent_simulation_validation.py`,
   `core/uptake_system.py`, `core/matrix_exponential.py`,
   `core/stored_states.py`, the record-write and restore registries in
   `tests/unit/`, and `docs/VERIFICATION.md` § "Mass-balance identity". It is
   M, not S.

**Built 2026-12-07 (thread for the floating-point P1 items).** Option C, as
answered and as corrected above.

1. `core/rounding.py` gains `squaring_allowance(s)`, which is
   `PROPAGATOR_ROUNDING_UNITS * (2**s - 1) * MACHINE_EPSILON`. It refuses the
   same counts `propagator_rounding` refuses, through one shared check.
2. `core/matrix_exponential.py` gains `squarings_for(matrix, interval_s)`,
   which returns the count `matrix_exponential` uses and refuses what it
   refuses. `AgentUptakeSystem` caches the count beside the propagator and
   records it on the validator each step (`record_step_squarings`), before the
   balance check.
3. `AgentSimulationValidator.relative_limit` is 1e-9 plus the summed
   allowance, and each check result carries the limit it was held to. The
   halt message names that limit.
4. The summed allowance is run state. It rides in `TotalsCompensation` beside
   the two compensation terms, is captured and restored with them, is stored
   for every second by `StoredStates` (three carried values a second, 2.1 MB
   for 24 h), and is passed by `AgentUptakeSystem.resume_at`, so a branch is
   held to its parent's limit and steps bit for bit as its parent does. The
   session kept the class name, because renaming it would touch the
   application's controller and simulation modules for no change in
   behavior. A separate `record_step_squarings` call left the 37 test callers
   of `record_external_agent_transfer` unchanged.

**Failing first.** The fix's code with only the comparison put back to the
fixed limit (`relative_error <= AGENT_ACCOUNTING_RELATIVE_TOLERANCE` in
`AgentSimulationValidator.check_agent_accounting`), then
`uv run pytest -q -p no:randomly tests/unit/test_numerical_envelope_sweep.py -k every_core_operation_holds`:
1 failed, `AgentSimulationValidationError: ... relative_error=1.712484e-09 against
a relative limit of 1.031322e-08` (the message prints the widened limit that
the reverted comparison ignored). `uv run pytest -q -p no:randomly
tests/unit/test_generated_runs.py`: 1 failed, `relative_error=1.499467e-09`,
on the `PL-D88N` example at the stiffest corner, which now takes all 50 steps.

**Measured 2026-12-07.** A scratch script ran sevoflurane from empty at 8%,
the widest flows, the reference adult's and circuit's other volumes and every
tissue:blood coefficient at 1, for 24 h. With the limit fixed at 1e-9 it
reproduced the 2026-11-21 halts exactly (11 s, 765 s, 904 s), and found that
alveolar gas 0.01 L with blood:gas 12 halts at 9 597 s, past the hour the
earlier table covered. With the widened limit no run halts within 24 h, and
at every step the imbalance is at most 3.3% of that step's limit. At the
stiffest corner (22 squarings) the limit reaches 8.0e-4 after 24 h, so there
the check catches only a large accounting error. No shipped profile is near:
`test_every_shipped_agent_steps_with_at_most_three_squarings_at_any_supported_setting`
holds a shipped step to three squarings and its longest run's limit to
2.4e-9. Three 24-hour runs took 9.8 s together, about 38 microseconds a step,
which sizes `PL-GJ1W` part (c).

**The limit is never below the summed bound of a supported run.** The summed
bound gains 10 times 2**-52 more than the limit on each step, 1.9e-10 over
86 400 steps, less than the 1e-9 the limit starts from. It would stop holding
past 450 359 steps. `test_the_widened_limit_is_never_below_the_summed_bound_of_a_supported_run`
holds it.

**Docs checked.** `docs/VERIFICATION.md` § "Mass-balance identity", the list
of limits under § "Supported simulation step", the sweep paragraph and the
reasons for the envelope's limits under § "The numerical envelope", § "The
mass-balance check at the hardest corners" (rewritten, with the re-measured
table), and § "How far a computed value can be from the exact one" (table row
and the agent-balance paragraph). `docs/MODEL.md` § "Conservation of agent"
now states the limit and its reason. `docs/INTERFACE.md` § "A run of the
supported length fits in memory" (size updated) and its branch paragraph
(unchanged, still true). `docs/ARCHITECTURE.md` on stored states (updated)
and on `resumed_at` (unchanged, still true). `.claude/rules/run-is-its-definition.md`
(updated). `README.md` and `docs/PARAMETERS.md` state no figure for the limit.

**Review fold 2026-12-07.** Two blind review passes reported the same two
findings, and both are fixed.

1. Should fix: nothing bounded the squaring allowance from above, so a branch
   or a restored state handed a large one, such as 0.1, would have let a tenth
   of the agent handled go missing without a halt. `core/numerical_envelope.py`
   now states `MOST_STEP_SQUARINGS = 22`, the most squarings the one-second step
   needs at any envelope corner, and the envelope tests read it rather than a
   copy. `core/rounding.py` derives `MOST_SQUARING_ALLOWANCE` from it: 86 400
   steps of 22 squarings, times 1 + 86 400 `MACHINE_EPSILON` for the rounding
   of the sum (Higham and Mary, Lemma 2.2, as cited in that module), about
   8.05e-4. `AgentSimulationValidator.record_step_squarings` refuses a step of
   more than 22 squarings, and `_require_squaring_allowance` refuses an
   allowance above the cap in `TotalsCompensation`, in the validator's
   `__setattr__`, and so in a restore, a copy and a pickle. A step of more
   than 22 squarings would halt a run. No supported setting makes one: the
   corner measurement of 2026-11-21 found 22 at most, and the matrix
   exponential's own cap is 32.
2. Optional: `core/numerical_envelope.py`'s docstring said that a run at the
   stiffest corners halts sooner than 24 h. It now says the run completes 24 h
   because the limit widens, and points at the two `docs/VERIFICATION.md`
   sections that hold the measurements.

**Failing first, for the fold.** With the source files put back to the commit
before the fold (`git stash push -- src/`),
`pytest -q -p no:randomly` on the three new refusal tests and the new case
of `test_a_count_of_squarings_the_propagator_cannot_take_is_refused_and_changes_nothing`
gave 4 failed, each `Failed: DID NOT RAISE SimulationConfigurationError`.
`test_a_day_of_the_stiffest_steps_stays_inside_the_largest_allowance` passed
there and passes now, as an acceptance test should.

**The halt message's wording.** The message now names the widened limit it
compared against ("against a relative limit of ..."), so the approved
interface wording list was rewritten for it. The change adds the compared
limit that the refusal-message rule asks for and changes nothing a user is
told to do, so it needs no read by the owner.

**Docs checked, for the fold.** `docs/VERIFICATION.md` § "The mass-balance
check at the hardest corners" gains a paragraph on the cap. `docs/MODEL.md`
§ "Conservation of agent" states no figure that the cap changes.
`docs/INTERFACE.md` states no squaring count. `README.md` and
`docs/PARAMETERS.md` state no figure for the limit.

**Deep review 2026-12-07.** Three more review passes read the change after the
fold: one on how the allowance moves through a run's state, one on the
derivations and the documents' figures, and one on whether the tests catch
wrong behavior (30 mutations of `src/`). Each finding and what was done:

1. Should fix, state pass: a record accepted any allowance up to the day's
   cap at any second, so a saved run of 10 s edited to hold 5e-4 loaded, and
   a loss of 1e-4 of the agent then passed. `core/rounding.py` now has
   `largest_squaring_allowance(steps)`, the most that `steps` steps of 22
   squarings can add with the rounding of their sum, and
   `MOST_SQUARING_ALLOWANCE` is its value for 86 400 steps. `StoredStates`
   refuses an allowance above it for the second it is stored at, in the
   constructor, `append`, `restart_from` and a load, because a run's
   accounting period starts no earlier than 0 s and takes one step a second.
   The reviewer's two other checks, that the allowance never falls and that
   it grows by at most one stiff step's widening a second, were not added.
   For a record that opens at 0 s they give the same largest allowance at
   every second as the per-second bound, and an allowance that falls only
   narrows the limit. They would be tighter only for a record that opens
   later, after a reset or at a fork, and the application saves no runs to
   disk, so no record reaches a run from outside it.
2. Should fix, documents pass: three passages of `docs/VERIFICATION.md` still
   said a run at the hardest corners halts. Rerun on 2026-12-07, a run held
   at the 0.99 ceiling at the hardest corner completes 24 h and ends at
   0.990101965229242. The three passages now say so, and the accuracy
   paragraph states the summed bound `run_rounding`, 8.0e-4 at 22 squarings,
   that every run stays within.
3. Should fix, documents and tests passes: the shipped agents' 24-hour limit,
   2.343e-9, was written "at most 2.3e-9" in `docs/MODEL.md`,
   `core/rounding.py` and a test docstring. Each now says 2.34e-9, at most
   2.4e-9.
4. Optional, documents pass: `docs/MODEL.md` said the allowance grows by all
   the rounding a second can add, and `docs/VERIFICATION.md` gave 9.3e-9 where
   it read as the limit. Both are reworded: the allowance grows by the
   squarings' part only, and the limit at 22 squarings is 10.3 parts in 10^9.
5. Not taken, documents pass (suspected): the reviewer asked for a sentence
   linking the propagator bound's scale to the balance check's. The module
   docstring of `core/rounding.py` already says that, with every number
   nonnegative, a relative bound holds for each number through the sums and
   products, which is the link.
6. Should fix, tests pass: no test refused a branch whose system holds the
   record's state and compensation terms but another allowance, and the
   refusal did not name the allowance.
   `test_an_opening_record_is_refused_where_the_system_holds_another_squaring_allowance`
   is the test, and the message now names the allowance.
7. Should fix, tests pass: `docs/VERIFICATION.md` cited a test constant this
   change removed. It now cites `MOST_STEP_SQUARINGS` in
   `core/numerical_envelope.py`.
8. Should fix, tests pass: four tolerances had no stated reason. Each is now a
   multiple of `MACHINE_EPSILON` with the count of roundings behind it, and
   passes `abs=0`. Writing the fifth test showed why that is needed:
   `pytest.approx` adds an absolute limit of 1e-12 whatever `rel` says, so a
   comparison of values near 1e-14 passed whatever the code computed.
9. Optional, tests pass: nothing tested the length check of a saved record's
   carried values, or that the cap itself is accepted, or that a settings
   change refreshes the squaring count. Three tests do now, and each fails on
   the mutation it is for (below).
10. Optional, tests pass: stale wording that said "two terms" or "compensation
    terms" where the allowance is now included, in
    `core/agent_simulation_validation.py`, `core/stored_states.py`,
    `core/uptake_system.py` and `core/simulation.py`. All reworded.
11. Not taken, tests pass (suspected): a `SquaringAllowance` type. One helper,
    `_require_squaring_allowance`, is the single check, and both records call
    it. Renaming `TotalsCompensation` was not taken either, because the
    application's controller and simulation modules use the name and no
    behavior would change.

**Failing first, for the deep review.** Each new test was run against a copy of
`src/` with one change, with `PYTHONPATH` pointing at the copy.

- The count kept from the first propagator
  (`self._propagator_squarings = self._propagator_squarings or squarings_for(...)`):
  `test_a_step_after_a_settings_change_widens_the_limit_by_the_new_settings_squarings`
  failed with `assert 6.661338147750939e-15 == 1.55431223447...e-14 ± 6.9e-30`.
  Before it passed `abs=0`, the same test passed on this mutant.
- The carried-length check made `<` instead of `!=`:
  `test_saved_stored_states_with_carried_values_of_the_wrong_length_are_refused`
  failed with `Failed: DID NOT RAISE SimulationConfigurationError`.
- The cap made inclusive (`>=`):
  `test_an_allowance_exactly_at_the_cap_is_accepted_where_it_is_written`
  failed with the refusal "squaring_allowance must be at most
  0.000804662512636672 ... and 0.000804662512636672 is not".
- `stands_at` comparing only the two compensation terms:
  `test_an_opening_record_is_refused_where_the_system_holds_another_squaring_allowance`
  failed with `Failed: DID NOT RAISE SimulationConfigurationError`.
- The per-second bound removed from `StoredStates`: the two new refusal tests
  in `tests/unit/test_stored_states.py` failed with `DID NOT RAISE`.

**Docs checked, for the deep review.** `docs/VERIFICATION.md` § "The numerical
envelope", § "The mass-balance check at the hardest corners", § "The margin
between 0.99 and 1" and § "How far a computed value can be from the exact
one". `docs/MODEL.md` § "Conservation of agent". `docs/INTERFACE.md`,
`README.md` and `docs/PARAMETERS.md` state no figure that this changes.

**Audit, 2026-12-08.** `bin/docket verify --self PL-TLKY` started at about
22:45 UTC on 2026-12-07 and was stopped by the session's two-hour limit at
00:42, inside the mutation check's comparison of the changed tests, so it gave
no verdict (`PL-1BC0`). Its first part had finished. It found seven surviving
mutants on changed lines: the refusal of an interval in `_shifted`, four
mutants of the opening-record refusal's text in `SimulationState.__post_init__`,
and two of the reset of the stored squaring count in
`AgentUptakeSystem.__setstate__`. `92634e24` added whole-message tests for the
first five. Each new assertion failed with its mutant applied by hand
(`uv run pytest -q tests/unit/test_matrix_exponential.py -k not_a_positive_duration`
failed 4 of 4 with `"XXinterval_sXX"`, and
`test_an_opening_record_is_refused_where_the_system_holds_another_squaring_allowance`
failed with the record's name in lower case). The reset is marked
`# pragma: no mutate`, because the next step rebuilds the propagator and writes
the count before the step reads it, so no value written there can change a
result.

The audit's own command, `tools/diff_mutation.py --verdict --base origin/main`,
then ran to the end in a one-off GitHub Actions job on `63043b52` (run
47962888463, 2 h 45 min), and the job was removed in the closing commit. It
returned 228 caught, nothing uncaught and nothing undecided. The comparison
ran 1,229 mutants that the base versions of the changed tests catch against
the branch's versions, and all 1,229 were still caught. `make check` passed on
`92634e24` with 13,942 tests passed and 3 skipped, at 100% coverage. The
branch adds no line that the audit counts as a suppression.

