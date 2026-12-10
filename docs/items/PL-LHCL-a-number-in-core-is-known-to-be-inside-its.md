---
id: PL-LHCL
title: A number in core/ is known to be inside its valid range only where a checked type holds it, and 151 parameters and fields are still bare float or int, so each sweep (PL-ZGYX) finds the ones someone listed and the next arrives after it closes: a blood flow of 5e-324 L/min is accepted (PL-GKG4) and a restored Keyframe holds instant_s = -50.0 (PL-8W1Q)
priority: P1
effort: L
status: done
classes: safety
feature: floating-point-domain
milestone: v0.7.1
touches: src/anesthesia_sim/core, src/anesthesia_sim/app/formatting.py, src/anesthesia_sim/app/agent_cost.py, src/anesthesia_sim/app/controller.py, tests/unit, tests/integration, docs/MODEL.md, docs/VERIFICATION.md, docs/ARCHITECTURE.md, docs/mutation-testing.md, pyproject.toml, .claude/rules/core-domain.md, tools/restated_constants.py
deferred-from: v0.7.0 - filed 2026-11-11, after the gate froze; a large structural change whose design waits on the owner's answer. Hazard not live, checked 2026-11-16 at 68fc719a: both wrong values it cites are fixed (PL-GKG4's 5e-324 L/min blood flow and PL-8W1Q's restored Keyframe at -50 s are done), and no open item reports a wrong value from a bare number reaching a user; PL-VZ57's unconfirmed lead names core/ functions that take bare numbers, with no wrong value shown. The item prevents the next instance
added: 2026-11-11
closed: 2026-12-10
pr: 2429
filed-pr: 2095
payoff: every number that crosses a function boundary in core/ is either a checked type or on one short list that says why it is bare, so a new unchecked way in fails a test the day it is written
tests: tests/unit/test_governing_equations.py::test_a_state_vector_refuses_a_fraction_outside_zero_to_one, tests/unit/test_governing_equations.py::test_a_state_vector_refuses_an_amount_built_as_another_quantity, tests/unit/test_governing_equations.py::test_a_state_vector_restored_from_a_pickle_or_a_copy_is_checked_again, tests/unit/test_matrix_exponential.py::test_propagate_refuses_a_matrix_not_built_as_a_propagator, tests/unit/test_matrix_exponential.py::test_a_propagator_refuses_a_matrix_that_is_no_exponential, tests/unit/test_matrix_exponential.py::test_a_system_matrix_refuses_a_negative_off_diagonal_entry, tests/unit/test_matrix_exponential.py::test_a_matrix_restored_from_a_pickle_or_a_copy_is_checked_again, tests/unit/test_record_restores.py::test_every_checked_tuple_in_core_is_rebuilt_through_its_constructor, tests/unit/test_resume_at.py::test_nine_numbers_not_built_as_a_state_vector_cannot_resume_a_system, tests/unit/test_resume_at.py::test_a_step_result_cannot_hold_numbers_not_built_as_a_state_vector
not-delegable: a root cause built in several pull requests that change core/ signatures or comparison allowances, each read by the project owner, and run at extra-high effort
root-cause-of: PL-GKG4, PL-8W1Q, PL-8JV2, PL-8LQZ
generator: spent - check: tests/unit/test_bare_numbers.py walks every parameter, field and return in core/ and fails on a bare float or int that its list does not give a reason for
misread: Which values a quantity may take, and whether a number in hand was already checked against them
reenters: PL-ZGYX
---

**Problem.** A number in core/ is known to be inside its valid range only where a checked type holds it, and 151 parameters and fields are still bare float or int, so each sweep (PL-ZGYX) finds the ones someone listed and the next arrives after it closes: a blood flow of 5e-324 L/min is accepted (PL-GKG4) and a restored Keyframe holds instant_s = -50.0 (PL-8W1Q)

**What each earlier fix built, and what got past it** (verified against the
tree on 2026-11-11, on `main` at the commit this branch starts from).

- `PL-ZGYX` (closed 2026-10-11) read 113 hand checks in a one-time sweep and
  filed each bare number it listed. It built no standing check, and its brief
  says so under "No check for it". Four items re-entered it afterwards:
  `PL-8JV2`, `PL-8LQZ`, `PL-GKG4` and, through `PL-S11T`, `PL-8W1Q`.
- `PL-GKG4` still reproduces. `TissueGroup.time_constant_s` and
  `VenousBloodCompartment.time_constant_s` take `blood_flow_l_min: float` and
  check only that it is finite and not negative. A flow of 5e-324 L/min is
  accepted and returns a time constant of `inf`, and the largest float is
  accepted and returns 3.4e-306 s. `TissueGroup.blood_flow_l_min_at` takes a
  `CardiacOutput` and returns a bare `float`, so the range that the cardiac
  output proved is lost at that return.
- `PL-8W1Q` still reproduces. `Keyframe.__new__` followed by
  `__setstate__([-50.0, state])`, which is what a pickle load does, gives a
  `Keyframe` whose `instant_s` is a bare `-50.0`. The constructor refuses that
  value. The `__setstate__` there is the one `dataclass(slots=True)` writes,
  and it runs no check. Only `UptakeEquationSettings` and
  `TissueGroupEquationSettings` restore through `_restore_through_checks`.
- `PL-N7MM` (closed 2026-10-25) built `tests/unit/test_record_writes.py`, which
  walks every class in `core/` and fails on a mutable field with no write
  rule. That is the one earlier fix with a standing check, and no later item
  re-enters it. It covers a write to a field. It does not cover a restore, or
  a parameter of a function.

**Counted 2026-11-11.** An AST read of `src/anesthesia_sim/core/` found 151
parameters and dataclass fields annotated `float` or `int` (or either with
`None`). 86 of them are on a public function or class outside the six modules
that define the checks themselves (`validation.py`, `supported_ranges.py`,
`checked_number.py`, `numerical_envelope.py`, `concentration.py`,
`simulation_step.py`). By quantity: an agent amount in litres, 25 (the
compartments, the circuit and the accounting validator); a blood flow, 5; a
compartment's own step, 4; an instant, interval or window bound in
`run_definition.py` and `matrix_exponential.py`, 10; the parameter payloads
and liquid-agent values, about 25; the rest are the closed form's arguments
and accounting results.

**The cause.** Whether a number was checked is a fact about its history. A
checked type carries that fact with the number. A bare `float` does not, so
the fact lives in whoever reads the call chain. `tests/unit/test_supported_range_edges.py`
already finds its functions by type: it draws every function that takes a
checked type, and so it draws nothing for a function that takes a bare
`float`. A bare number therefore escapes the type and the generated test
together. A sweep finds the bare numbers someone thought to list, and the
store has shown that twice.

**Why it matters.** A flow, a dose, an instant or an amount outside the range
its formula is valid for gives a number that looks right. The safety-critical
standard in `CLAUDE.md` asks for a refusal there. Each of these was found by a
reviewer, after the code shipped.

**Decided 2026-11-11: build the design below** (project owner, 2026-11-11,
ratified, over building the range part alone and over building neither).
It was the owner's because it changes most function signatures in `core/`, which is safety-critical code they read.

1. Every `float` or `int` on a public parameter, field or return in `core/` is
   a checked type, or is named on one list in a test with the reason it is
   bare. A test that walks `core/`, as `tests/unit/test_record_writes.py`
   does, fails on a bare number that is not on the list. The list starts at
   the 86 above and only shrinks.
2. A derived quantity gets a type that only its derivation builds. A blood
   flow is built from a `CardiacOutput` and a perfusion fraction and from
   nothing else, so `PL-GKG4`'s three hand checks go.
3. A record has one way to be built. Every checked record in `core/` restores
   through its constructor's checks from one shared helper, and the same
   walking test fails on a checked record that does not (`PL-8W1Q`'s triaged
   route).
4. The hand-written list of 16 edges in
   `tests/unit/test_numerical_envelope_sweep.py` is replaced by edges read
   from the types, as `tests/unit/test_supported_range_edges.py` already
   reads them.

**Established practice, read 2026-11-11.** A range cannot be made
unrepresentable in a type system of this kind, and the stated remedy is the
one this repository already uses for the flows and concentrations: "use an
abstract newtype with a smart constructor" (King A. Parse, don't validate.
2019. https://lexi-lambda.github.io/blog/2019/11/05/parse-don-t-validate/).
The same essay names what a hand check costs: validation makes it "extremely
difficult or impossible to determine if everything was actually validated up
front". Types that state a relation between values restrict what they can say
so that checking stays decidable (Jhala R, Vazou N. Refinement Types: A
Tutorial. arXiv:2010.07763, section 2.3), so a relation stays with the record
that holds both values. Meyer's 1992 paper on design by contract was not
reachable from this session and nothing here rests on it.

**What it costs.** Signature changes across `core/` and the tests that call
it, in several pull requests, each read by the owner. A checked type on a
value computed at every step (an agent amount) costs a construction per step,
which has to be measured against the 61 µs step before it is taken.

**What could still get past it.** A relation between two values, which a type
of one value cannot state and which stays with the record that holds both. A
number on the bare list. A range that is itself wrong, which is validation
and not this item.

**Build order, one pull request each.** (a) The walking test and the bare
list, with nothing else changed, so the count is fixed before it shrinks. (b)
The blood-flow type, which closes `PL-GKG4`. (c) Restores through the
constructor's checks, which closes `PL-8W1Q`. (d) The edges read from the
types, replacing the hand-written 16. (e) The remaining bare numbers by
quantity, agent amounts last, after the cost of a checked type per step is
measured against the 61 µs step. Each replays its escape as a test that fails
first.

**Done when.** The walking test exists and fails on a new bare number and on
a checked record that restores without its checks. `PL-GKG4` and `PL-8W1Q` are
closed by it. Each past escape in this brief is replayed as a test that failed
before the change. The bare list is in the test with a reason per entry.

**Generator check.** This is a head. Its fact is `PL-ZGYX`'s, and this item
re-enters that head: four items were filed against the fact after it closed.

**Built 2026-11-11, step (a): the walking test and the list.**
`tests/unit/test_bare_numbers.py` reads the source of every module in `core/`
and collects each public parameter, dataclass field and return whose
annotation names `float` or `int`. Each must be in the test's `LISTED` table,
under the reason it is bare. `MOST_BARE_NUMBERS` is 164, and a longer list
fails. Nothing under `src/` changed.

The count is 164 and not the 151 or 86 counted above, for three reasons. The
design's point 1 includes returns, which the earlier count left out. The walk
also counts a `float` inside another type, such as `Keyframe.state:
tuple[float, ...]`, so that a container cannot hide one. And no module is
exempt: the six guard modules are listed too, under the reason `THE_CHECK`, so
a new function there that takes a bare number also fails. By reason: the check
itself 35, a checked type's plain number 2, a count shown in a refusal 1 (these
38 stay bare); blood flow 7, perfusion fraction 6, compartment step 4, instant
or window 11, state vector 8, stored parameter 25, closed form 9, agent amount
38, derived value 18 (these 126 are steps (b) and (e)).

**Failed first.** With `LISTED` empty, `uv run pytest -q -p no:randomly
tests/unit/test_bare_numbers.py` gave `1 failed, 12 passed`:
`test_every_bare_number_in_core_is_listed_with_its_reason` failed with
`AssertionError: these public parameters, fields or returns in core/ are a
bare float or int`, naming all 164.
`test_the_walk_names_each_bare_number_that_a_past_item_reported` replays the
signatures that `PL-GKG4` and `PL-HSFV` reported, and `Keyframe`'s bare state,
as text, and requires the walk to name each one. `PL-8JV2`'s number was in
`layout/`, which this walk does not read, and `PL-8LQZ` was a relation between
two values, which the brief says a type of one value cannot state. Their own
regression records are in their items.

**Next, for the session that picks this up.** Steps (b) to (e) of the build
order above, one pull request each. For (b), `BloodFlow` belongs beside
`CardiacOutput` in `core/supported_ranges.py`. `TissueGroup.blood_flow_l_min_at`
is the one place the product is formed, and the venous pool's flow is the whole
cardiac output. `TissueGroup.perfusion_fraction` is a bare `float` checked in
`__setattr__`, so (b) decides whether it becomes a `Fraction`. Note that a
perfusion fraction of 5e-324 times a cardiac output still gives a flow of
5e-324 L/min, so building the type from its two factors does not by itself
keep `time_constant_s` finite. (b) has to say whether `inf` is the right
result there, as it is at zero flow, or whether the flow has a smallest
positive value. Each of (b) and (c) removes its entries from `LISTED` and
lowers `MOST_BARE_NUMBERS`.

**The blind review of step (a), 2026-11-11, and what it changed.** One pass
gave four findings, each checked by a run and each fixed in the test. The
list now holds 173 entries, not the 164 above.

1. The walk matched only the names `float` and `int`, so it missed nine
   boundaries behind `Matrix = tuple[tuple[float, ...], ...]` and
   `MacMultiple`, a `NewType` that checks nothing. It now collects each
   module-level alias of a bare type across `core/`, and treats an annotation
   that names one as bare. Seven matrix entries have their own reason, and
   `MacAwakeReference`'s two fields are stored parameters. Failed first: five
   alias cases run against the walk as it stood (`bare_numbers_in` from the
   commit before the fix) gave `5 failed`, each
   `AssertionError: assert set() == {...}`, for a subscript alias, a
   `NewType`, an alias of an alias, a `type` statement and a `TypeAlias`.
2. Thirteen entries sat under the permanent reason "the check itself" though
   their guards compare two numbers and never check either:
   `require_within_the_capacity`, `require_room_for_the_agent_held`,
   `require_a_capacity_with_room_for_the_agent`,
   `require_held_within_input_ceiling`, `require_within_input_ceiling` and
   `require_perfusion_fractions_sum_to_one`. Each returns for NaN, and the
   first five for a negative number. They are now under a reason of their own
   that step (e) removes, so 25 entries stay bare, not 38.
3. Two reasons said "checked by the record that holds it", which is false
   for 21 entries. `TissueGroupState(nan)`, `FreshGasExchange(nan, -1.0)`,
   `AgentSimulationValidatorState`, `AgentSimulationValidationResult` and
   `UptakeStepResult` build with NaN, `ReferenceAdultParameters` checks only
   its five volumes, and `MacAwakeReference(MacMultiple(nan),
   MacMultiple(-3.0), "x")` builds. The 18 amounts on records that check
   nothing have their own reason. Every other reason now says that something
   checks the number only where a run showed it. Steps (c) and (e) should
   read this before deciding that agent amounts can go last: the result and
   state records are the unguarded ones.
4. The count test asserted `<=`, so entries removed without lowering the
   count left room for new ones. It now asserts equality.

By reason, after the review: the check itself 22, a checked type's plain
number 2, a count shown in a refusal 1 (these 25 stay bare); compared by a
guard 13, blood flow 7, perfusion fraction 6, compartment step 4, instant or
window 11, state vector 8, matrix 7, stored parameter 27, closed form 9,
agent amount 20, unchecked amount on a record 18, derived value 18 (148).

**The copy edit of step (a), 2026-11-11.** The copy editor read the test's 14
docstrings and comments and rewrote 11. All 11 rewrites were applied and none
was reverted. It raised four queries, each answered in the file:

1. The count's comment said the count "only goes down", and the count test's
   message said it "is never raised", while the module docstring said that
   adding an entry means raising the count. The docstring is the rule: an
   entry may be added, and raising the count shows a reviewer that the change
   adds a bare number. The comment and the message now say so.
2. "A run on 2026-11-11" did not say what was run. The comment now says that
   a reason claims a check only where that check refused NaN or a value
   outside its range.
3. `_names_a_bare_number`'s docstring said the names to look for include the
   aliases, though the default is `float` and `int`. It now says which names
   the default holds and which the walk passes.
4. "A restore" was not explained. The comment above `PAST_ESCAPES` and the
   `PLAIN_NUMBER` reason now say "loaded from a pickle or a copy".

The editor also noted that the reason strings used "types" as a verb with the
item id as its subject. Each now ends "It is to get a checked type …
(PL-LHCL)".

**Built 2026-11-11, step (b): the blood-flow type, which closes `PL-GKG4`.**
`PL-GKG4`'s item has the record: the two types in `core/blood_flow.py`, the
failed-first run, and the four decisions taken while building. The bare list
went from 173 to 165, and the reasons `BLOOD_FLOW` and `PERFUSION_FRACTION`
are gone. Step (a)'s open question is answered there: `inf` is the result for
a flow too small for a finite time constant, and the flow has no smallest
positive value.

**For steps (c) to (e), found while building (b).**

- A type built from two quantities does not fit the tables in
  `tests/unit/test_checked_number.py`, which build each type from one number.
  `BloodFlow` is listed there in `BUILT_FROM_TWO_QUANTITIES`, and `_built`
  builds it. The next derived type goes in the same two places.
- `tests/unit/test_supported_range_edges.py` finds a quantity's type through
  a `require_supported_*` guard in two modules. A function that takes a
  `BloodFlow` or a `PerfusionFraction` is therefore not drawn. Step (d) should
  read the edges from every `CheckedQuantity` subclass instead.
- CPython's `sum` adds a `float` subclass without the compensation it gives a
  plain `float`. Wherever a bare number that is summed becomes a checked type,
  add it as `float(value)`, or the sum can change in its last digit.
- The cost of a checked type built on every step, measured 2026-11-11 on a
  loaded machine with `timeit` (best of 15 repeats), `main` at `e084968ac`
  against step (b): `TissueGroup.blood_flow_l_min_at` 0.10 us against 0.28 us,
  `AgentUptakeSystem.settings_key` 2.4 to 2.6 us against 3.4 us,
  `equation_settings` 11.2 to 11.8 us against 10.8 to 11.3 us, and one
  `advance` of 0.1 s 34 to 37 us on both. So one derived type built three
  times a step costs about 0.6 us and does not move the step. Step (e) should
  measure the agent amounts the same way before typing them, because a step
  reads and writes those far more often.

**Checked 2026-11-22** against `d4e8200`: partly done. Steps (a) to (c) have landed: (a) the walking test `tests/unit/test_bare_numbers.py` (#2099), (b) the blood-flow type (#2114), and (c) restores that run each record's checks, which `PL-8W1Q` built in #2166 rather than this item. Steps (d) and (e) are left. `tests/unit/test_supported_range_edges.py` still finds a quantity through its `require_supported_*` guard rather than from each checked type. The bare list has grown rather than shrunk: `MOST_BARE_NUMBERS` was 165 after step (b), 172 after #2121 and is 169 at `d4e8200`.

**Step (d) built 2026-12-08.** `tests/unit/test_supported_range_edges.py` now
draws every subclass of `CheckedQuantity`, twelve types, instead of the
quantities that a `require_supported_*` guard takes. The guards reached five
of them: `AlveolarVentilation`, `CardiacOutput`, `CaseInstant`,
`FreshGasFlow` and `StepCount`. The bounds are read from every module that
defines a checked type. A type built from two others, `BloodFlow`, is drawn
from the values its parts admit. `NARROWED` now also names the agent's MAC
and vaporizer maximum, the dial that a controller accepts, and the MAC that a
chart frame can hold. `ALONGSIDE` derives the MAC axis's top from the drawn
MAC, as both callers do. A function that takes a type at several places gets
every pair of the type's edge values at every pair of places, from one small
table of rows (`_covering_rows`), so a snapshot's six fractions cost about as
much as one pair of them. With a separate pass for each pair of places, the
fraction case took 183 s, and every combination at more places took over
300 s. With the table it takes 28 s, and the draw and the sweep together take
145 s (measured 2026-12-08 in this container, beside a mutation run). The
guard-based draw took about 22 s.

The draw found three values that a checked type admitted and a function could
not compute with. Each is fixed, and each fix has a test that failed on the
code before it (`.claude/rules/test-oracles.md` rule 6), replayed by stashing
`src/` and running the new tests:

1. `run_rounding` and `largest_squaring_allowance` returned a bound for a
   `StepCount` past `MAXIMUM_STEP_COUNT`, where no derivation covers it, and
   raised `OverflowError` for a count of 5,001 digits. Both now refuse a count
   past the supported run through `require_supported_step_count`.
   `test_a_bound_for_more_steps_than_the_longest_run_is_refused` failed with
   `DID NOT RAISE SimulationConfigurationError` and
   `OverflowError: int too large to convert to float`.
2. `MacPercent` admitted 5e-324, for which `mac_multiple` returned `inf`. It
   now refuses a MAC below `MINIMUM_MAC_PERCENT`, 100% divided by the largest
   `float`, about 5.6e-307%. This is a limit of the arithmetic, not a clinical
   one. It reverses the sentence in `MacPercent`'s docstring that the check
   sets no other lower bound, written under `PL-F9TC`, which was a session's
   choice. `test_a_mac_too_small_to_divide_100_percent_by_is_refused` failed
   with `DID NOT RAISE SimulationConfigurationError`.
3. The 1 MAC line raised `ValueError` for a MAC below 0.005%, because
   `reference_percent_digits` refused a percent that rounds to zero
   (`PL-7LZ7`). It now returns `<0.01`, so the line reads `<0.01%`.
   `docs/INTERFACE.md` § "Displayed precision" gives that form to a positive
   value that would round to 0.00%, so the choice follows that requirement
   rather than taste. No shipped agent reaches it: the smallest MAC printed is
   isoflurane's 1.17%.
   `test_a_mac_below_the_readouts_resolution_is_stated_as_below_it` failed
   with `ValueError: a percent stated as a multiple of the MAC must be finite
   and at least 0.01%, got 0.001`.

A fourth, `mac_axis_ticks` building about 1e306 ticks for a top unrelated to
its MAC, cannot be reached from the interface and is `PL-T8P5`.

**Point 4 of the plan, the sweep's edges, is met in a different form.** The
plan said the hand-written edges in `tests/unit/test_numerical_envelope_sweep.py`
would be read from the types. They stay written out. They are the sweep's
expected values, transcribed from `docs/VERIFICATION.md` § "Every input's
range", and reading them from the modules would test each type against
itself, so a bound that moved would pass (`CLAUDE.md`: "A test's expected
value and a published value beside its citation stay copies";
`.claude/rules/test-oracles.md` rule 1). The part of the goal that still
holds, that no type goes unswept, is now a check:
`test_every_checked_type_is_swept_at_its_own_interval` fails on a type with
no row. It failed before `MacPercent` was given one, with `add a row to EDGES
in test_numerical_envelope_sweep.py for ['MacPercent']`. `docs/VERIFICATION.md`'s
table gained the MAC's row.

The mutation run deselects the renamed draw, as it deselected the old one,
because the draw would call mutmut's copies (`pyproject.toml`,
`docs/mutation-testing.md`).

**The blind review of step (d), 2026-12-08, and what it changed.** Two passes
read the diff without this session's reasoning, and both found the same three
things.

1. Should fix: the draw let a record that takes a type at several places
   refuse any drawing, so such a record could refuse every value and pass.
   Only the three records whose own check ties two places of one type may now
   refuse a drawing (`TIED_PLACES`), and each of them must build at one
   drawing at least. That check then found one more table entry: the
   equations' settings refuse a dial above the coupled model's input ceiling
   of 99% (`PL-9B1M`), so the drawn value 99.99999999999999% never built.
   That is a designed limit, and `NARROWED` now names it.
2. Optional: a `Percent`'s top was written as `PERCENT_PER_UNIT_FRACTION`, so
   the draw, which reads `MAXIMUM_` constants, never drew 100% or the value
   below it. The check now uses `MAXIMUM_PERCENT`.
3. Optional: an agent file's MAC was checked only as above zero, so a MAC of
   1e-310% was refused later, by `MacPercent`, outside the errors that the
   file's payload collects. The payload now applies the same floor
   (`MacPercentInFile`). Replayed against the parameters module before this
   change, `test_an_agent_file_with_a_mac_too_small_to_divide_by_is_refused_by_its_payload`
   failed with `assert '1 validation error for _AgentPayload\nmac_at_age_40_percent\n'
   in "mac_at_age_40_percent of 1e-310 is too small to be a MAC: ..."`.

**Docs checked for step (d):** `docs/VERIFICATION.md` (the MAC paragraph
gained the agent file's floor, and the range table the MAC's row),
`docs/MODEL.md`, `docs/PARAMETERS.md`, `docs/INTERFACE.md`,
`docs/ARCHITECTURE.md`, `docs/mutation-testing.md` and
`.claude/rules/core-domain.md`. None but the first and
`docs/mutation-testing.md` states anything that this step changed.

**Audit of step (d), 2026-12-08.** `bin/docket verify --self PL-LHCL PL-P4F4`
accepted both items on `ec6d0594`. Its mutation check caught 19 mutants and
missed none on a changed line, and `make check` passed. The first hosted run
of the audit's command ended with no answer, because the comparison ran the
renamed draw test's base version under mutmut (`PL-P4F4`, fixed on this
branch). The rerun, hosted run 48027089038, returned 19 caught, nothing
uncaught and nothing undecided, and all 259 mutants that the base version of
`tests/unit/test_numerical_envelope_sweep.py` catches were still caught. The
comparison left out `tests/unit/test_concentration.py` and
`tests/unit/test_formatting.py`, because their changed base tests fail on this
branch's code: those tests held the two behaviours this step changed, a MAC of
5e-324% accepted and a MAC below 0.005% refused on the 1 MAC line. The one-off
hosted job was removed in the closing commit. The item stays open for step (e).

**Step (e), planned 2026-12-08.** At `6187da21` the bare list held 185
entries. 31 are permanent: the check itself, the plain number a type stores,
the values a refusal shows, and the patient's age, which waits on `PL-8F9D`.
The other 154 come off in five pull requests, one quantity group each, so that
each one is small enough to review:

1. The time step and the case instant: nine entries, the four under the
   compartment-step reason, the four under the instant-or-window reason and
   the closed form's step. No stored value changes.
2. The stored values: the default flows, the machine's deliverable range,
   molar mass, liquid density, weight, schema versions, MAC-awake and the MAC
   multiple, and the vapour ratio (27 under `STORED_PARAMETER`, with the
   derived values that come from them). The default flows stay range-checked
   where `AgentUptakeSystem.for_agent` builds them, as `PL-0YYV`'s note in
   `core/parameters.py` explains. The deliverable range is the machine's own
   statement (`PL-8PS6`), so it is not a `FreshGasFlow`.
3. The numerical bookkeeping: the squaring counts, the rounding allowances
   and the relative limits.
4. The agent amounts, the capacities, the fractions, the time constants and
   the closed form's start and end values (`AGENT_AMOUNT`,
   `UNCHECKED_AMOUNT`, `COMPARED_BY_A_GUARD`, `CLOSED_FORM`). A checked type
   here is built at every step, so its cost is measured against the 61 µs
   step first. This slice changes how `tests/reference/` builds a circuit and
   sets an amount, so the owner reads it.
5. The state vectors and the matrices, with the same cost measurement.

`tests/reference/test_published_vapour_to_liquid.py` calls
`liquid_volume_ml` with a bare vapour volume, so slice 2 or 4 keeps that call
working or has the owner read the change.

**Step (e) slice 1 built 2026-12-08: the time step and the case instant.**
`TimeStep` in `core/supported_ranges.py` replaces `require_compartment_step`.
It refuses a step shorter than 1 ms or longer than the 24-hour run length
when it is built, with the messages the compartments gave before. Each
compartment's `advance`, `BreathingCircuit.advance_fresh_gas`,
`exponential_approach`, `matrix_exponential` and `squarings_for` now take a
`TimeStep`. The compartments and the propagator refuse a bare number with
`TypeError`. `MINIMUM_COMPARTMENT_STEP_S` is renamed `MINIMUM_TIME_STEP_S`,
because the propagator uses the same floor: its error was measured only from
1 ms up (`PL-X9KD`). `RunDefinition.segment_at` and `reaching_segment_at` now
take a `CaseInstant` and refuse anything else.

Two values got past before this slice. `matrix_exponential` and
`squarings_for` checked only that the interval was positive and finite, so a
propagator could be formed over 1e-9 s or 1e9 s. `segment_at` and
`reaching_segment_at` took any finite `float`, so a stretch could be looked up
at 6.5 s, an instant no run reaches.

`BreathingCircuit.advance` keeps its plain-number step for good. The
preserved v0.0.2 wash-in tests call it with one and must stay unchanged
(`docs/VERIFICATION.md` § "Preserved circuit reference tests"). It builds the
`TimeStep` itself, so a step outside the range is still refused there. The
bare list gives it a fourth permanent reason, `PRESERVED_INTERFACE`.

The bare list went from 185 entries to 177. Eight entries left it, and the
circuit's v0.0.2 step moved to the permanent reason, so 145 of the 154 remain
for slices 2 to 5. The tissue and venous-pool step
tests now check both routes: `TimeStep` refuses the out-of-range step when it
is built, and the compartment refuses the same value passed as a bare number.
The amount held does not change either way.

**Failed first.** A replay that uses only interfaces the old code had, run in
a worktree at `ee42da12` with `uv run pytest -q -p no:cacheprovider
test_replay_e1.py`, failed all three cases. The propagator over 1e-9 s and
over 1e9 s failed with `Failed: DID NOT RAISE any of (TypeError, Exception)`,
and `segment_at(6.5)` with `Failed: DID NOT RAISE TypeError`. The same file
passes on this branch. The tests that keep this behaviour are
`test_both_entry_points_refuse_an_interval_not_built_as_a_time_step` in
`tests/unit/test_matrix_exponential.py` and
`test_a_run_definition_refuses_an_instant_not_built_as_one` in
`tests/unit/test_run_definition.py`.

**A run's lookup instant reverses an earlier build call.** `PL-CN5S` kept the
instants a run is only asked about as a plain `float` (pull request 1354,
which the owner read), so that a drawn window need not build two
`CaseInstant`s. This item's design, decided after it (project owner,
2026-11-11, ratified), lists every bare number with a reason or gives it a
type, and its list already said these instants would get one. The cost that
`PL-CN5S` named no longer applies: every caller in `app/` already passes a
`CaseInstant`, and `reaching_stretches`, the window's own lookup, took one
before this slice.

**Docs checked for slice 1:** `docs/VERIFICATION.md` (the step-floor
paragraph, the stepped-alone section's opening, the propagator's measured
range and the range table's step row), `docs/INTERFACE.md` (the supported run
length's pointer to the step type, and the paragraph on instants a run is
asked about), the module docstring of `core/supported_ranges.py` (the same
paragraph, which also named a `state_at` that does not exist), `docs/MODEL.md`,
`docs/PARAMETERS.md`, `docs/ARCHITECTURE.md`, `docs/mutation-testing.md` and
`.claude/rules/core-domain.md`. The last five state nothing this slice changed.

**The blind review of slice 1, 2026-12-08, and what it changed.** Two passes
read the diff in their own worktrees: one for the type boundary and state, one
for whether the tests catch a wrong implementation, by 27 single-edit
mutations.

1. Must-fix, fixed. `docs/INTERFACE.md` and the `core/supported_ranges.py`
   module docstring still said a run's lookup instant is a plain `float`.
2. Should-fix, fixed. `docs/VERIFICATION.md` still said code steps a
   compartment by a plain number, and `test_simulation_step.py` said a
   compartment takes a `float` step.
3. Should-fix, fixed. Three mutants survived: `squarings_for` ignoring the
   interval (the rewrite had held the interval at 1 s; a new test varies it
   from 0.0625 s to 86 400 s), `TimeStep` converting its argument with
   `float()` (new tests refuse `True`, a string, a `Decimal`, `None` and
   `10**400`), and `require_time_step` without its swapped-quantity check (a
   new test compares the whole refusal for a case instant, a count and a
   flow). Each mutant now fails a test.
4. Optional, fixed. `BreathingCircuit.advance`'s docstring gained its
   `TypeError`, `exponential_approach`'s docstring says that its callers check
   the step, two test docstrings lost a sentence about a 0.1 s run step, and
   the 86 400 s comparisons name their limit as a numerical one.
5. Filed. `predicted_states_at` multiplies a gap in seconds by the step in
   seconds, which is right only while the step is 1 s (`PL-8HHR`). It was there
   before this slice.

**The generalist blind review of slice 1, 2026-12-08.** `tools/blind_review.py`
gave two passes the branch as committed in `e36b9f8c`. Pass 2 found nothing.
Pass 1 found one optional fault: the range table lists 1 ms to 86 400 s for the
propagator's interval, and its error was measured only to 3600 s. The slice
narrowed what the propagator accepts, so this is not new exposure.
`docs/VERIFICATION.md` now says that a longer interval is accepted and
unmeasured, and `PL-Z887` holds the measurement or the cap.

**Audit of slice 1, 2026-12-08.** The mutation verdict ran in a one-off hosted
job (run 48042515411, `uv run --locked --group mutation python
tools/diff_mutation.py --verdict --base origin/main`, 27 minutes). It counted
77 mutants caught and 23 not caught. The local `bin/docket verify --self` was
stopped once the hosted verdict had answered.

1. Six were real. A mutant that changed the parameter name in
   `segment_at`'s or `reaching_segment_at`'s refusal survived, because the
   test matched only part of the message.
   `test_a_run_definition_refuses_an_instant_not_built_as_one` now compares
   the whole message. With `"XXinstant_sXX"` written into
   `reaching_segment_at` by hand, all four of its cases fail.
2. One is equivalent while the run steps by one second.
   `predicted_states_at` forms its propagator over `gap_s * SIMULATION_STEP_S`,
   and dividing by the 1 s step gives the same interval. `PL-8HHR` holds the
   fix, which removes the multiplication.
3. Sixteen were "caught by the base version, survived on this branch's
   version" of `tests/unit/test_concentration.py`, whose only change was to
   build its step as a `TimeStep`. They mutate
   `agent_amount_display_precision`, `AgentAmountPrecision.__post_init__`
   and `SupportedSchemaVersions.__post_init__`, which that file does not
   test. Three of them were applied by hand, one at a time. Each stops
   `tests/unit/test_formatting.py` or `tests/unit/test_parameters.py` at
   collection, because a module-level constant is built through the mutated
   check when the package is imported.

The closing commit also corrects the module docstring of
`tests/unit/test_supported_range_edges.py`, which still said that a lookup
instant is a plain `float` drawn by no type.

**Step (e) slice 2 built 2026-12-08: the stored values.** The patient's
default alveolar ventilation and cardiac output, and the machine's default
fresh gas flow, are now an `AlveolarVentilation`, a `CardiacOutput` and a
`FreshGasFlow` on the parameter records. The parse functions in
`core/parameters.py` build them when a file is read. So a file that states a
flow outside its supported range is refused when it is loaded, with the
message a refused control gives, and each record refuses a bare `float` with
`TypeError`. `AgentUptakeSystem.for_agent` and
`PatientCompartments.from_parameters` pass the typed values on.
`MacAwakeReference` now checks its fraction as positive and finite, its
spread as nonnegative and finite, and its band through
`mac_awake_band_fractions`, whenever it is built. It also refuses a value
built as another checked quantity, such as a `Fraction` of one atmosphere.
`ReferenceAdultParameters` checks its weight as positive and finite.
`AgentParameters` refuses a `mac_awake` that is not a `MacAwakeReference`,
and `BreathingCircuitParameters` a declared range that is not a
`DeliverableFreshGasFlowRange`.

Two values got past before this slice. A `MacAwakeReference` built directly
or by `replace` held a NaN fraction, a negative spread or a band reaching
1 MAC, and the chart refused the band only when it drew it. An agent record
held any object as its `mac_awake`, so even the new band check could be
passed by. A patient record built the same way held a weight of NaN, zero or
less.

The other stored values were already checked by the record that holds them:
`LiquidDensity`'s three fields, `DeliverableFreshGasFlowRange`'s two bounds,
and `AgentParameters.molar_mass_g_mol`, which the vapour ratio checks when
the record forms it. `.claude/rules/core-domain.md` § "Where it stops" says
such a record is already the checked type for its fields. So the bare list
gives them a permanent reason, `CHECKED_BY_ITS_RECORD`, beside the
`MacAwakeReference` fields and the weight. The five schema versions get
`VERSION_NUMBER`, because the model computes nothing with them. The band
function's two arguments and the vapour ratio's molar mass are guards, under
`THE_CHECK`. Five computed values move to `DERIVED`. `liquid_volume_ml`'s
vapour volume and its result move to `AGENT_AMOUNT`, so slice 4 decides them
with the other amounts and `tests/reference/test_published_vapour_to_liquid.py`
stays as it is. `STORED_PARAMETER` is gone. The list went from 177 entries to
174, and 125 of them remain for slices 3 to 5.

**The plan's line on the default flows is reversed.** The plan above said the
default flows stay range-checked where `AgentUptakeSystem.for_agent` builds
them. That is how `PL-0YYV` built them, as part of `PL-51B7`'s slice 1
(project owner, 2026-10-04, ratified, over a range check in the settings
record alone). `PL-0YYV`'s reason was that `core/parameters.py` should keep no
second copy of the ranges. Building the type in the parse function keeps no
copy either, because the type's own guard is the one statement of each range.
It also removes three bare fields, and the two places that built the type
from them. The refusal comes at the same moment for a user, because
`for_agent` reads the files when it builds the run, and it gives the same
message. No shipped value changes.

**Failed first.** A replay that uses only interfaces the old code had, run
against `b99ac117`'s source exported with `git archive` and put first on the
path (`PYTHONPATH=base/src python -m pytest -q -p no:cacheprovider
test_replay_e2.py`), failed 14 of its 15 cases. The five MAC-awake bands and the four
weights failed with `Failed: DID NOT RAISE Exception`. The bare cardiac
output, a stand-in object as the MAC-awake reference, a MAC-awake built as a
`Fraction` and a pair of numbers as the machine's range failed with `Failed:
DID NOT RAISE TypeError`, and a MAC-awake fraction of `10**400` with `Failed:
DID NOT RAISE SimulationConfigurationError`. The fifteenth case, a molar mass
of NaN, passed on the old code too, because forming the vapour ratio already
refused it. The tests that keep this behaviour are in
`tests/unit/test_parameters.py`: the five that start
`test_a_mac_awake_record_refuses_`,
`test_an_agent_record_refuses_a_mac_awake_that_is_not_a_mac_awake_reference`,
`test_a_patient_record_refuses_a_weight_that_is_not_positive_and_finite`,
`test_a_patient_record_refuses_a_default_flow_not_built_as_its_checked_type`
and `test_a_machine_record_refuses_a_deliverable_range_that_is_not_one`.

**Docs checked for slice 2:** `docs/INTERFACE.md` (§ "Supported input
ranges", the opening-flow refusal and the MAC-awake note for developers),
`docs/VERIFICATION.md` (§ "Every input's range"), `docs/ARCHITECTURE.md` (how
`for_agent` passes each value), `docs/MODEL.md` and `docs/PARAMETERS.md` (the
provenance markers for the three flows and the weight, whose values did not
change), `.claude/rules/core-domain.md`, and the docstrings of
`mac_awake_band_fractions`, `MacAwakeReference`, `ReferenceAdultParameters`,
`BreathingCircuitParameters`, `AgentUptakeSystem.for_agent` and
`PatientCompartments.from_parameters`. Only the docstrings needed changes.

**The blind review of slice 2, 2026-12-08, and what it changed.** Two passes
read the change in their own copies: one for the type boundary and state, one
for whether the tests catch a wrong implementation, by 59 single-edit
mutations, of which 6 survived and 3 were equivalent.

1. Should-fix, fixed. `AgentParameters` accepted any object as its
   `mac_awake`, and `BreathingCircuitParameters` a tuple as its range. Both
   now refuse what is not the record that checks itself.
2. Should-fix, fixed. The docstrings of `require_fresh_gas_flow`,
   `require_alveolar_ventilation` and `require_cardiac_output` list where
   each flow is stored and checked. They now name the two parameter records.
3. Should-fix, fixed. The three tests of a file with an out-of-range flow
   matched only "supported input range", so swapping the ventilation and the
   cardiac output in the parse function passed them. Each now compares the
   whole message.
4. Optional, fixed. `MacAwakeReference` accepted a `Fraction` of one
   atmosphere as a fraction of MAC (`PL-BQ46`), and let an `int` too large
   for a `float` escape as `OverflowError`. It now refuses both by name.
5. Optional, fixed. `MacMultiple`'s docstring said only the loader bounds the
   MAC-awake fraction. Three tests gained cases that the surviving mutants
   showed missing: a weight given as a string or a `bool`, a bare zero flow,
   and the band refusal's `ValueError` kept as its cause.

**The generalist blind review of slice 2, 2026-12-08.** `tools/blind_review.py`
gave two passes the branch as committed in `747fef78`. Each found two optional
faults, and one fault was found by both. All three are fixed.

1. `MacAwakeReference` checked its two numbers and its band but not
   `mac_reference_basis`, which the loader requires to be a nonempty string.
   A record built by `replace` could hold an empty basis, so its fraction had
   no stated denominator. The record now refuses one, with the loader's
   wording and the field's name.
2. `BreathingCircuitParameters` refused a range that is not a
   `DeliverableFreshGasFlowRange` with a second copy of the circuit's guard,
   worded differently. The guard is now public, as
   `require_a_machine_range` in `core/circuit.py`, and the record calls it.
3. The supported ranges of the three flows start at zero, so a default built
   as `FreshGasFlow(0.0)`, `AlveolarVentilation(0.0)` or `CardiacOutput(0.0)`
   passed the records, while the loader refuses a zero default in a file. The
   records now check each default as positive and finite, the sign guard that
   `.claude/rules/core-domain.md` leaves with the record that holds the field.

**Audit of slice 2, 2026-12-08.** The mutation verdict ran in a one-off hosted
job (run 48055253690, the same command as slice 1's, 23 minutes). It counted
94 mutants caught and 3 not caught. All three were real. Each changed the
spread's name in `MacAwakeReference`'s refusal of a value built as another
quantity, and only the fraction's refusal was tested.
`test_a_mac_awake_record_refuses_a_value_built_as_another_quantity` now
covers the spread as well and compares the whole message. With
`"mac-awake standard_deviation_fraction_of_mac"` written into the record by
hand, its spread case fails.

The full `make check` failed once on this slice, in
`tests/unit/test_supported_range_edges.py`. The records now refuse a default
flow of zero, which the flows' types admit, so the test's draw of
`FreshGasFlow(0.0)` and the two others was refused. The test now names the
three records in `NARROWED` with the sign guard that each applies
(`5bd8eb26`).

**Step (e) slice 3 built 2026-12-08: the squaring count and the squaring
allowance.** The number of squarings that a propagator takes is now a
`SquaringCount` (`core/matrix_exponential.py`), a whole number from 0 to
`MAXIMUM_SQUARINGS`, 32. `squarings_for` builds it, and `MOST_STEP_SQUARINGS`
is built as one. `propagator_rounding`, `squaring_allowance`, `run_rounding`
and `AgentSimulationValidator.record_step_squarings` take it, and each refuses
a bare `int` with `TypeError`. How far the agent balance's limit widens is now
a `SquaringAllowance` (`core/rounding.py`), from zero to
`MAXIMUM_SQUARING_ALLOWANCE`, about 8.05e-4. `squaring_allowance` and
`largest_squaring_allowance` return it, and `TotalsCompensation`, the
validator's field and `StoredStates` hold it. The two hand checks,
`_require_squarings` in `core/rounding.py` and `_require_squaring_allowance`
in `core/agent_simulation_validation.py`, are gone, so each range is stated
once, in its type's constructor. `MOST_SQUARING_ALLOWANCE` is renamed
`MAXIMUM_SQUARING_ALLOWANCE`, so that `tests/unit/test_supported_range_edges.py`
reads it as a bound and draws every checked type at it.

No value outside either range got past before this slice, because each place
that took a count or an allowance checked its range by hand. What got past was
a number built as another quantity. A `StepCount` of 3 was taken as three
squarings, and a `Fraction` of one atmosphere was taken as an allowance. Both
are now refused by name.

The bare list lost ten entries and gained the two constructors under
`THE_CHECK`, so it went from 174 entries to 166. Because `core/matrix_exponential.py`
and `core/rounding.py` now define checked types, the edges test also draws
every type at 0.0625, at 32 and at the allowance's cap. It builds a validator
for `record_step_squarings`, and `TYPICAL` holds the compensation's two terms
and a run's step count. The sweep in `tests/unit/test_numerical_envelope_sweep.py`
has a row for each new type, with its bounds written out.

**The relative limits move to slice 4.** The plan above put the relative
limits in this slice. `AgentSimulationValidator.relative_limit`, and
`relative_error` and `relative_limit` on `AgentSimulationValidationResult`,
stay under `DERIVED`. The result record also holds six agent amounts that
slice 4 types, and its relative error is a ratio of two of them. Typing the
record's fields in one slice lets one review read the whole record.
`propagator_rounding`'s and `run_rounding`'s results stay under `DERIVED` too.
No function in `core/` takes either one, and only tests compare values with
them. Whether they keep a permanent reason instead of a type is for the end
of step (e). It would narrow point 2 of the decided design, that a derived
quantity gets a type that only its derivation builds, so it goes to the
coordinator then rather than being decided here.

**Failed first.** A replay that uses only interfaces the old code had, run
against `2ee8db15`'s source exported with `git archive` and put first on the
path (`PYTHONPATH=base/src python -m pytest -q -p no:cacheprovider -p
no:randomly test_replay_e3.py`), failed all six of its cases with `Failed: DID
NOT RAISE TypeError`. The cases hand a bare `int` and a `StepCount` to the
three bounds and to `record_step_squarings`, and a bare `float` and a
`Fraction` to `TotalsCompensation`, to a write of the validator's field and to
`restore_state`. The tests that keep this behaviour are
`test_each_bound_refuses_a_count_not_built_as_a_squaring_count`,
`test_each_bound_refuses_a_count_of_steps_as_a_count_of_squarings` and
`test_another_quantity_is_not_taken_as_an_allowance` in
`tests/unit/test_rounding.py`;
`test_a_count_of_squarings_the_propagator_cannot_take_is_refused_and_changes_nothing`
and `test_a_squaring_allowance_not_built_as_one_is_refused_where_it_is_written`
in `tests/unit/test_agent_simulation_validation.py`;
`test_a_count_not_built_as_a_squaring_count_is_refused_whatever_its_value` in
`tests/unit/test_matrix_exponential.py`; and
`test_a_compensation_refuses_an_allowance_not_built_as_one` in
`tests/unit/test_resume_at.py`.

**Docs checked for slice 3:** `docs/VERIFICATION.md` (§ "The mass-balance
check at the hardest corners", where one sentence now names the type that
holds the cap, and the two statements of the 32-squaring limit),
`docs/ARCHITECTURE.md` (the stored allowance), `docs/MODEL.md`,
`docs/PARAMETERS.md`, `docs/INTERFACE.md` and `.claude/rules/core-domain.md`,
which do not mention the count or the allowance, and the docstrings of
`squarings_for`, the three bounds, `largest_squaring_allowance`,
`TotalsCompensation`, `AgentSimulationValidator` and its
`record_step_squarings`, `StoredStates` and `AgentUptakeSystem`.

**The generalist blind review of slice 3, 2026-12-08.** `tools/blind_review.py`
gave two passes the branch as committed in `963f33bb`. Neither found a fault.
The full `make check` passed on the same tree (14 173 passed).

**Audit of slice 3, 2026-12-08.** The mutation verdict ran in a one-off hosted
job (run 48065578471, the same command as slice 1's, 27 minutes). It counted
53 mutants caught and none missed, and the 638 mutants that the changed test
files caught before this slice were all still caught. mutmut does not mutate
`__new__`, so the two new constructors had no mutants. Their refusals are held
instead by the whole-message tests in `tests/unit/test_matrix_exponential.py`
and `tests/unit/test_rounding.py`, which name each bound and each value.

**Slice 4 planned 2026-12-08: the agent amounts, in three pull requests.**
After slice 3 the list holds 166 entries. The groups that slice 4 was to
take hold 61 of them (`AGENT_AMOUNT` 22, `UNCHECKED_AMOUNT` 18,
`COMPARED_BY_A_GUARD` 13 and `CLOSED_FORM` 8), and 29 more sit under
`DERIVED`, most of them capacities, time constants and fractions of the same
compartments. That is too much for one review, so slice 4 is split by the
record that holds the amounts:

1. **4a, the compartments' amounts.** A new type, `AgentAmount`, holds an
   amount of agent vapour in liters. It is built only as a nonnegative finite
   number, which is all that an amount is alone. Its upper limit is the
   capacity of the compartment that holds it, which is a relation between two
   fields, so it stays with each compartment's `__setattr__`
   (`.claude/rules/core-domain.md` § "Where it stops"). A signed
   `AgentChange` holds a finite change in an amount, such as what a
   compartment's `advance` returns. 4a gives the types to each compartment's
   `agent_amount_l`, each compartment's state record, the patient's and the
   system's totals, the capacity guards' amount parameters, and the two
   transfers that `UptakeStepResult` reports. The transfers came forward from
   4b because the change type needs a record that stores it: the edges test
   (`tests/unit/test_supported_range_edges.py`) fails a checked type that no
   function takes.
2. **4b, the accounting.** The validator's three totals and two compensation
   terms, its state and result records, `FreshGasExchange`, the anchor that
   `reset` and `resume_at` take, `liquid_volume_ml`, and the relative limit
   and error.
3. **4c, the compartments' derived values.** Capacities, time constants,
   partial-pressure fractions, rates and the closed form.

Slice 5, the state vectors and matrices, follows as planned.

**No published-data test changes, which reverses the plan's line above.**
`tests/reference/` calls three amount interfaces with a plain number:
`BreathingCircuit.set_agent_amount` (`test_multi_agent.py`),
`AgentSimulationValidator.record_external_agent_transfer`
(`test_late_washout_against_published_fits.py` and
`test_published_wash_in_and_elimination.py`) and `liquid_volume_ml`
(`test_published_vapour_to_liquid.py`). Each of these keeps a plain `float`
parameter and builds the type itself, as `BreathingCircuit.advance` already
does, so those tests stay as they are. The constructor still refuses a value
built as another quantity, such as a `Fraction`. The list's
`PRESERVED_INTERFACE` reason is widened from the circuit's v0.0.2 method to
an interface that any published-data test calls with a plain number.

**The cost to weigh.** One `AgentUptakeSystem.advance()` took 28.8 µs on
2026-12-08 13:02 UTC, and one checked float takes about 0.3 µs to build,
each the best of five timed repeats on this container. 4a builds about ten
amounts a step: five compartment writes, the patient's total twice, the
system's total, and two changes. The estimate was about 3 µs, or 10% of the
step. `docs/INTERFACE.md` § "The code and tests behind the interface
boundary" sets the bound that matters: at most 1 000 steps in a 100 ms tick,
derived when a step took about 53 µs. Each pull request measures the step
before and after.

**4a measured 2026-12-08 14:55 UTC.** The best of five repeats of 20 000
steps of the default sevoflurane system at a 2% dial, run three times on
each tree in turn: 28.4, 28.9 and 36.9 µs on `main` at `871a7c63`, and
36.2, 37.3 and 47.6 µs with 4a, the third pair under load. So 4a adds about
8 µs, 28% of the step, which is more than the estimate. A profile of 1 000
steps counts ten `AgentAmount` builds and ten stored-amount checks a step,
and each build runs the shared number check, the float-range check and the
sign check. 1 000 steps now take about 37 ms of the 100 ms tick, against
about 29 ms before, so the bound still holds with room. 4b and 4c add
builds of their own, so each measures again.

**Failed first.** A replay that uses only interfaces the old code had, run
against `871a7c63`'s source in a worktree (`.venv/bin/python -m pytest -q -p
no:randomly -p no:cacheprovider test_replay_state_amount.py`), failed with
`Failed: DID NOT RAISE TypeError`: `TissueGroupState(agent_amount_l=math.nan)`
was stored. With 4a the same case passes. The tests that keep this behaviour
are `test_a_compartment_state_refuses_an_amount_not_built_as_one` and
`test_a_step_result_refuses_a_transfer_not_built_as_a_change` in
`tests/unit/test_agent_amount.py`.

**Docs checked for slice 4a:** `docs/VERIFICATION.md` (the input table's row
for an amount of agent, which now names `AgentAmount` and each compartment's
capacity check); `docs/ARCHITECTURE.md` (the tree line for
`core/agent_amount.py`, the count of sign-and-finiteness guards, and the
paragraph on `SimulationConfigurationError`); `docs/INTERFACE.md` (the note
for developers on supported inputs, the snapshot's
`compartment_agent_amounts` and the schematic's `agent_amount_l`, all still
true); `docs/MODEL.md` and `docs/PARAMETERS.md`, which do not name the type or
the guards; `.claude/rules/core-domain.md` § "Where it stops", which now names
the evidence and the two types; and the docstrings of `core/checked_number.py`,
`core/validation.py`, each compartment's state record and `advance`, and
`UptakeStepResult`. The `SimulationConfigurationError` paragraph listed the
modules that hold checked types and had missed slice 3's two, and its list of
the types built from an `int` alone had missed `SquaringCount`. Both now
point at what decides them, `core/checked_number.py`'s list and a subclass of
`int`, rather than naming the modules again.

**The generalist blind review of slice 4a, 2026-12-08.** `tools/blind_review.py`
gave two passes the branch as committed in `b79efe24`. Neither found a fault.

**Audit of slice 4a, 2026-12-08.** The mutation verdict ran in a one-off hosted
job (run 48086465442, the same command as slice 1's, 2 hours 21 minutes). It
counted 164 mutants caught and 31 not caught. It did not compare ten changed
test files with their base versions, because those base versions fail on this
branch's source: the branch changed what they check.

1. Twenty-four changed the name given to an amount or a change built in seven
   places where the build cannot refuse: each compartment's
   `set_partial_pressure_fraction` and `advance`, and the two transfers in
   `AgentUptakeSystem._advance_step`. A capacity times a fraction from 0 to 1
   is a nonnegative finite amount. `exponential_approach` returns a value
   between its two nonnegative amounts, as `core/exponential_approach.py`
   says. A difference of two amounts that are each no larger than a
   compartment's capacity is finite. So no input reaches those names. The
   seven builds now take the type's default name, as each `advance` already
   did for the change it returns, and those mutants no longer exist.
2. Four changed the name in `BreathingCircuit.set_agent_amount`'s refusal of a
   negative or non-finite amount, which no test made.
   `test_rejects_an_agent_amount_that_is_negative_or_not_finite` in
   `tests/unit/test_circuit.py` now compares the whole message. Each of the
   four, written into the source by hand, fails it.
3. Three were real gaps in what a step reports. Each flipped a sign in the
   patient's uptake or in the ventilatory transfer. No unit test read the two
   transfers' values. The published-data tests read them only at equilibrium,
   where the patient's uptake is zero, so a flipped sign on it changes nothing
   there. `test_a_step_reports_the_transfers_that_the_circuit_and_patient_balances_give`
   in `tests/unit/test_agent_amount.py` now checks the ventilatory transfer
   against the circuit's balance, and the uptake against the change in each
   patient compartment, a minute into a 2% wash-in. Each of the three,
   written into the source by hand, fails it.

**Step (e) slice 4b built 2026-12-08: the accounting's amounts.** The agent
balance check's three totals are now `AgentAmount`s, and the two compensation
terms that make their sums exact are `AgentChange`s. So are the same fields of
the check's saved state (`AgentSimulationValidatorState`), its result
(`AgentSimulationValidationResult`, with the unaccounted agent an
`AgentChange` and its size an `AgentAmount`), the carried terms
(`TotalsCompensation`), the agent that a step delivers and exhausts
(`FreshGasExchange`), and the anchor that `AgentUptakeSystem.resume_at` takes.
Each of these refuses a bare number with `TypeError`. The controller's
`ResumePoint`, which only stores the anchor until `resume_at` reads it,
declares the type and checks none of its fields. `record_external_agent_transfer` keeps plain number parameters,
because published-data tests call it with plain numbers, and builds both
amounts itself (`PRESERVED_INTERFACE`). The list of bare numbers falls from
151 to 127. `liquid_volume_ml` and the check's relative error and limit,
which the plan put here, move to slice 4e. The compartments' derived values,
planned as one slice 4c, now take three pull requests. 4c types the
capacities and the partial-pressure fractions, 4d the time constants, the
rates and the closed form, and 4e `liquid_volume_ml`, the relative error and
limit, and the derived values left after that.

One refusal is new. The edges test drew a stored amount near the largest
`float`, whose share of the agent handled overflowed, and the check reported
a share of infinity. `check_agent_accounting` now refuses a share that is not
finite (`test_an_accounting_whose_share_cannot_be_stated_is_refused`).

4a's audit found 24 surviving mutants that renamed builds no input can make
refuse. So 4b names only the builds that an input reaches: each transfer that
a caller hands in, each total, the unaccounted agent, and the terms that a
saved record carries. The two that no test made now have whole-message
tests (`test_an_accounting_whose_unaccounted_agent_is_not_finite_is_refused`
and `test_a_saved_record_whose_carried_term_is_not_finite_is_refused_as_it_loads`).
The compensation terms, the size of the unaccounted agent, both exchanges and
`resume_at`'s totals take the type's default name, because each is built from
values that are already checked or that cannot be negative.

**4b measured 2026-12-08.** Five rounds of the best of five repeats of 20 000
steps, on 4a and then 4b each round: 44.4, 45.8, 41.7, 43.7 and 41.7 µs on 4a,
and 41.5, 40.3, 49.2, 45.1 and 42.5 µs on 4b. The accounting builds its
amounts once a step, so no change shows above the noise.

**Failed first.** A replay that uses only interfaces 4a had
(`test_replay_accounting_amount.py`, run with `.venv/bin/python -m pytest -q
-p no:randomly -p no:cacheprovider`) failed three times on 4a's source with
`Failed: DID NOT RAISE TypeError`: a `FreshGasExchange`, a validator state
anchored at -1.0 L and a result with a NaN error were each stored. With 4b
all three pass. The tests that keep this behaviour are
`test_an_accounting_record_refuses_a_value_not_built_as_its_type` and
`test_every_amount_the_accounting_holds_is_built_as_its_type` in
`tests/unit/test_agent_amount.py`.

**Docs checked for slice 4b:** `docs/VERIFICATION.md` (the input table's row
for the accounting period's opening amount, now an `AgentAmount`, and the new
refusal of a share that is not finite; § "Conservation of agent mass" on the
carried compensation terms, still true); `docs/ARCHITECTURE.md` and `docs/INTERFACE.md` (the
passages on the stored compensation terms and the resume, still true);
`docs/MODEL.md` and `docs/PARAMETERS.md`, which do not name the types;
`.claude/rules/core-domain.md` § "Where it stops", still true; and the
docstrings of `core/agent_amount.py`, `core/agent_simulation_validation.py`,
`FreshGasExchange`, `resume_at` and `ResumePoint`.

**The generalist blind review of slice 4b, 2026-12-08.** `tools/blind_review.py`
gave two passes the branch as committed in `d4892e14`. Pass 2 found nothing.
Pass 1 found one optional fault: this record said that `ResumePoint` refuses a
bare number, and it has no check. The record above now says what it does. No
caller can build one with a plain number, because its one constructor reads
the anchor from the validator, which holds an `AgentAmount`, and strict type
checking refuses a `float` there.

**The full check of slice 4b, 2026-12-08.** `make check` on `d4892e14` failed
one of 14 371 tests, because the edges test for `AgentAmount`
(`test_each_checked_type_admits_only_what_its_functions_compute[AgentAmount]`
in `tests/unit/test_supported_range_edges.py`) ran past its 300-second limit.
Slice 4b added `AgentSimulationValidationResult` to that test's `RECEIVERS`,
and the entry built a whole default run for each drawing of the result's five
agent amounts. Under the profiler those builds took 237 of the run's 325
seconds, 110 565 of them. The result is frozen, so the test now builds it once
at import, as `OPENING_VALIDATION`, and every drawing shares it. Run alone
without coverage, the test took 163 s before the change and 27 s after it, and
the whole file passes in 129 s on four workers. The `Fraction` case is now the
slowest in the file, at 80 s, and slice 4c changes the fractions, so 4c times
it again.

**The mutation copy check of slice 4b, 2026-12-08.** The `mutation-copy` job
on #2418 ran past its 15-minute limit on `5c2cc75f` and again on `acb3b8b1`.
That job runs the unit tests once in a copy of the tree in which every file
is mutated, so that every call into a mutated function passes through
mutmut's wrapper. Run that way here, 4,921 tests passed in 16 minutes, and
`test_a_generated_run_of_the_supported_length_keeps_what_must_hold` in
`tests/unit/test_generated_runs.py` failed by passing the 300-second limit on
one test. Alone in each copy on four cores, it took 242 s at `57a357cd` and
314 s with slice 4b, whose steps build more checked numbers. Slices 4c to 4e
add more, so the test was taken out of mutmut's runs in `pyproject.toml`
rather than given a longer limit. With every file mutated it fails mutmut's
first step, and in a run that mutates only the changed files it would still
run five day-long simulations for each mutant that every faster test misses.
The first test in the same file holds runs of up to 8 000 steps to the same
checks and stays in. The list of the tests left out in
`docs/mutation-testing.md` now names it. It also names the fifth, which it
had missed (`PL-SZ6G`), and counts the edges test's 17 cases, where it said
12.

**Audit of slice 4b, 2026-12-08.** The mutation verdict ran in a one-off hosted
job on `5c2cc75f` (run 48128752960, the same command as slice 1's, 43
minutes). It counted 190 mutants caught and 3 not caught. It did not compare
twelve changed test files with their base versions, because those base
versions fail on this branch's source: the branch changed what they check.
The three not caught each renamed or cleared the name with which
`check_agent_accounting` refuses a stored amount not built as an
`AgentAmount`, and no test passed it a bare number.
`test_the_check_refuses_a_stored_amount_not_built_as_its_type` now does and
compares the whole message. Each of the three, applied by hand, fails it.

**Step (e) slice 4c built 2026-12-08: the capacities and the partial-pressure
fractions.** A new type, `AgentCapacity` in `core/agent_capacity.py`, holds the
amount of agent vapor a compartment can hold at a partial pressure of one
atmosphere, in liters. It is built only from a `CompartmentVolume` and a
`PartitionCoefficient`, and a gas phase passes `GAS_PHASE_COEFFICIENT`, which
is 1.0. A capacity runs from about 1e-5 L to 1e8 L, far outside the volume's
own range, so it cannot be rebuilt from its number alone, and no split of that
number into a volume and a coefficient is exact at both ends. So the type keeps
its two factors, and a saved one is rebuilt from them through the constructor.
Its coefficient parameter is named `coefficient`, as `PartitionCoefficient`'s
own constructor names it, because it is blood:gas for the venous pool,
tissue:gas for a tissue group and 1 for a gas phase. The core vocabulary
check refuses a partition coefficient's name that does not name its two
phases (`tools/core_vocabulary_check.py`, rule 3).
The venous pool's and each tissue's `capacity_l` now return it. Each
compartment's `partial_pressure_fraction`, a tissue's venous outflow fraction
and the patient's mixed venous fraction now return a `Fraction`, and
`require_within_input_ceiling` takes a `Fraction` or a `Percent`. The list of
bare numbers falls from 127 to 112.

The capacity guards move from `core/agent_amount.py` into the new module with
the type they take. `require_held_within_input_ceiling` moves there too, from
`core/supported_ranges.py`, because that module cannot import the capacity
type: `core/matrix_exponential.py` imports it, and the capacity's module
imports `core/numerical_envelope.py`, which imports
`core/matrix_exponential.py`. The input ceiling's check is now public as
`above_the_input_ceiling`, so both ceiling checks keep one wording.

`tissue_return_partial_pressure_fraction` stays under `DERIVED`. It is a
perfusion-weighted sum whose weights sum to one only within
`FLOW_FRACTION_TOLERANCE`, 1e-12, so with every tissue full it can exceed one
by about 1e-12, and a `Fraction` would refuse a state that is allowed.

**One behaviour changes.** A compartment that holds more agent than its
capacity, which only a write that bypasses its guards can make, now refuses at
the first read of its fraction. Before, the read returned a plain number above
one, and the snapshot's `Fraction` refused it later. The three compartments'
rollback tests and the uptake failure test now expect the refusal at the read.

**4c measured 2026-12-08.** A step builds 13 capacities, at about 0.28 µs each,
and 11 fractions where 4b built 6, at about 0.34 µs each, so 4c adds about
5.4 µs to a step. Five rounds of the best of five repeats of 20 000 steps gave
51.4, 73.6, 49.9, 48.1 and 54.7 µs on 4b, and 60.4, 59.2, 48.4, 55.7 and
62.2 µs on 4c, on a host whose timings varied by a third between rounds. The
edges test's `Fraction` case, which slice 4b's record said 4c would time
again, took 82 s on four workers, against 80 s on 4b.

**Failed first.** A replay that uses only interfaces 4b had
(`test_replay_capacity.py`, run on 4b's source with `-p no:randomly -p
no:cacheprovider -p no:xdist`) failed three times with `DID NOT RAISE
SimulationConfigurationError`: the alveoli, the venous pool and the fat group,
each over its capacity, reported a plain fraction above one. With 4c all three
pass. The rollback tests in `tests/unit/test_alveolar.py`,
`tests/unit/test_blood.py` and `tests/unit/test_tissue.py`, and
`tests/unit/test_agent_capacity.py`, keep this behaviour.

**Docs checked for slice 4c:** `docs/ARCHITECTURE.md` (the module tree, which
gains `agent_capacity.py`); `.claude/rules/core-domain.md` (the capacity
instance); `docs/VERIFICATION.md`, `docs/MODEL.md` and `docs/PARAMETERS.md`,
which do not name the types; and the docstrings of `core/agent_capacity.py`,
`core/agent_amount.py` and each compartment's `capacity_l` and
`partial_pressure_fraction`. The module tree in `docs/ARCHITECTURE.md` said
the capacity takes a coefficient only for blood and tissue, which an earlier
draft of this slice did, and now says that a gas phase passes 1.

**The generalist blind review of slice 4c, 2026-12-08.** `tools/blind_review.py`
gave two passes the branch as committed in `f48739b1`. Both found the same
fault, which pass 1 rated optional and pass 2 should-fix. A compartment over
its capacity, which only a write that bypasses its guard can make, now refuses
when its fraction is read. `SimulationState.advance` reads every fraction to
compare the system's state with the one it stored, outside the step that
restates a refusal as a numerical error. So the run raised a configuration
error, which tells a caller that the value can be corrected and the run
carried on, and which the run's `advance` did not list. Its
`_require_the_state_it_stopped_at` now reports a state that it cannot read as
a changed state: a `SimulationExecutionError` that says to reset the run and
names what the read found.
`test_a_compartment_put_over_its_capacity_between_two_steps_refuses_the_next_step`
in `tests/unit/test_simulation.py` failed before the fix with `fat
partial_pressure_fraction of 2.0 is outside 0 to 1`, raised as a
`SimulationConfigurationError`, and passes now. Pass 2 also found, as optional,
that the alveolar gas had no `capacity_l`. Its two guards and the system's
input-ceiling check each built the capacity, while its fraction divided by the
bare volume, and the four agreed only because a volume times 1 is the volume.
The alveolar compartment now has a `capacity_l` that all four read, and the
circuit's `set_agent_amount` builds one capacity for its guard and its
fraction.

**Audit of slice 4c, 2026-12-08.** The mutation verdict ran in a one-off hosted
job on `099b1268` (run 48167307988, the same command as slice 1's, 27
minutes). It counted 82 mutants caught and 8 not caught. It did not compare
nine changed test files with their base versions, because those base versions
fail on this branch's source: the branch changed what they check. Ten changed
functions have no mutants, because mutmut does not mutate a property or
`__new__`: `AgentCapacity.__new__` and `__reduce__`, each compartment's
`capacity_l` and `partial_pressure_fraction`, the mixed venous fraction and a
tissue's venous outflow fraction. The eight not caught each changed the text of
the refusal that `_require_the_state_it_stopped_at` gives for a changed state:
the three middle lines of the message, with the recovery step among them. The
tests matched only its opening clause.
`_refuses_the_next_step_and_stays_put` in `tests/unit/test_simulation.py` now
compares the whole message in each of the four tests that call it. For the
compartment over its capacity, the message includes what the read found. Each
of the eight, applied by hand, fails it.


**Step (e) slice 4d built 2026-12-08: the time constants and the closed form.**
A compartment's time constant is now a `TimeConstant`, in
`core/exponential_approach.py`. It is checked to be greater than zero when it
is built, and it admits `inf`, the time constant where nothing flows. Zero is
refused because the closed form divides by it, and a NaN is refused too. The
guard is `require_positive_or_infinite`, a new guard in `core/validation.py`
beside `require_positive_finite`. The tissue groups', the venous pool's and the
circuit's `time_constant_s` return it, each still with its branch for zero
flow. The step's length in time constants, `dt/tau`, is a
`TimeConstantsElapsed`, checked to be nonnegative and finite. Only the circuit
builds one, from the gas that a step admits.

The closed form now takes and returns the type of what it advances.
`exponential_approach` takes two `AgentAmount`s, a `TimeStep` and a
`TimeConstant`, and returns an `AgentAmount`.
`exponential_approach_in_time_constants` takes two `Fraction`s and a
`TimeConstantsElapsed`, and returns a `Fraction`. Both compute one private
line, `_approach`. So `mypy` now refuses a patient compartment's fraction
passed to the amount form. Each result lies
between its two ends, so it is built as its type without a refusal. The
callers no longer wrap the result, and they build the equilibrium as an
`AgentAmount`. The list of bare numbers falls from 112 to 104: the three time
constants and the closed form's eight arguments and results leave it, and the
two constructors and the new guard join `THE_CHECK`. The `CLOSED_FORM` reason
is gone.

No run's step calls a compartment's closed form or its time constant:
`AgentUptakeSystem.advance` steps the whole model through the propagator. So
4d builds no type on a run's step, and no step cost was measured.

**The rates wait for slice 5.** The plan put the five rates of
`core/governing_equations.py` here: the three flows and a tissue's blood flow
in liters per second, and a tissue's wash-in rate. Each is read only to build
the system matrix, and two of them are stored in it as they are. How a rate is
typed depends on how slice 5 types the matrix's entries, so a type chosen now
could be built twice. The five move from `DERIVED` to a new reason,
`MATRIX_RATE`, and get their type with the matrix. Slice 5 has one more thing
to keep: `UptakeEquationSettings` sums the tissues' `blood_flow_l_s` to check
it against the cardiac output, and CPython's `sum` compensates for rounding
only where every term is exactly a `float` (`TissueGroupEquationSettings`'s
docstring, `PL-5BD7`). A first draft of this paragraph said that a typed rate
in the matrix would change a propagator. It would not: `_shifted` in
`core/matrix_exponential.py` adds the shift to every entry, so the shifted
matrix that the squarings and the series read holds plain `float`s.

**One interface takes a time constant as a step.** `BreathingCircuit.advance`
keeps the v0.0.2 plain-number step for the preserved tests, and builds the
`TimeStep` itself. The preserved washout test,
`test_zero_delivered_concentration_washes_out_circuit` in
`tests/unit/test_circuit.py`, steps the circuit by its own time constant.
`TimeStep` refuses a value built as another checked quantity, so `advance` now
takes a `TimeConstant` as that many seconds, and refuses every other checked
quantity as before. `docs/VERIFICATION.md` § "Preserved circuit reference
tests" requires that test to stay unchanged. The tissue and venous tests that
step by one time constant now build the step from the time constant's
number.

**Two stale pointers from slice 4c fixed.** The module docstring of
`core/validation.py` and the sweep table's docstring in
`tests/unit/test_numerical_envelope_sweep.py` placed the capacity guards in
`core/agent_amount.py`. Slice 4c moved them to `core/agent_capacity.py`.

**The sweep table's infinite edge.** `TimeConstant`'s row in
`tests/unit/test_numerical_envelope_sweep.py` runs from the smallest positive
`float` to `inf`. No value lies above `inf`, so the test now passes only the
lower edge's outer neighbour for a row whose upper edge is `inf`.

**Docs checked for slice 4d:** `docs/ARCHITECTURE.md` (the module tree's line
for `exponential_approach.py`, which now names the two types);
`core/__init__.py` § "Zero flow is tested with `== 0.0`, never against a
tolerance", which still holds, since each `time_constant_s` keeps its branch;
`docs/VERIFICATION.md` § "Every input's range", which lists inputs, and
neither new type is one; `docs/VERIFICATION.md` § "Preserved circuit reference
tests"; `docs/MODEL.md` § "Tissue groups", § "Venous blood" and § "Breathing
circuit", which define the time constant the new type holds, and § "Time
constants", which it is not;
`.claude/rules/core-domain.md`, whose list of types stops at the capacity and
whose rule the new types follow without a new case; and the docstrings of
`core/exponential_approach.py`, `core/validation.py`, each `time_constant_s`
and `BreathingCircuit.advance`.

**Blind review of slice 4d, 2026-12-08.** Both passes found the same
optional fault. The module docstring of `core/exponential_approach.py` said
that the types stop a patient compartment from anchoring its fraction. They
stop only a fraction passed to the amount form. A compartment can still
advance its fraction through `exponential_approach_in_time_constants` and
re-form its amount from the result, which is the round trip that reversed the
sign of a change. The docstring now says what the types stop, and names
`test_a_compartment_never_reports_uptake_as_a_return_at_an_admitted_flow` in
`tests/unit/test_compartment_primitives.py` as what catches the round trip.
Pass 1 also proposed run-time checks of the four arguments in
`exponential_approach`. They were not added. `require_time_step`'s docstring
in `core/supported_ranges.py` records that the approach takes the types and
checks nothing, because each compartment checks its step before it calls the
approach. Each argument here is built inside `core/` (each `time_constant_s`,
and the amounts that each compartment's `__setattr__` checks), and `mypy
--strict` in `make check` refuses a swapped or untyped argument. Pass 2 also
found that `TimeConstant`'s docstring cited `docs/MODEL.md` § "Time
constants", which gives the whole model's six time constants. The type holds
each compartment's own time constant, which § "Tissue groups", § "Venous
blood" and § "Breathing circuit" define, and the docstring now cites those.

**Audit of slice 4d, 2026-12-08.** `tools/diff_mutation.py --verdict` ran
once in a hosted job that the closing commit removes (run 48187015673 on
`b9323970`, 19 minutes). It caught 73 mutants and did not catch 4. Each of
the four is in a function this slice did not change, and the base version of
`tests/unit/test_numerical_envelope_sweep.py` and
`tests/unit/test_validation.py` caught it: three in
`SupportedSchemaVersions.__post_init__` in `core/parameters.py`, and one in
`_largest_allowance` in `core/rounding.py`, which passes `None` as the count
of squarings. Each of those functions runs when its module is imported.
Written into the source by hand on this branch, each of the four stops
`tests/unit/test_numerical_envelope_sweep.py` from being collected: the three
with the schema window's refusal, and the fourth with a `TypeError`. So the
branch's tests catch all four. The verdict counted them because of how it
selects the tests it runs against a mutant, as it did for
`format_compartment_amount` in #2196. Five changed test
files were not compared, because their changed tests check what this slice
changed: `test_bare_numbers.py`, `test_blood.py`, `test_checked_number.py`,
`test_exponential_approach.py` and `test_tissue.py`. Three changed functions
have no mutants, because mutmut does not mutate `__new__` or a property: the
two new types' constructors and the circuit's `time_constant_s`.

**Step (e) slice 4e built 2026-12-08: the liquid volume, the accounting's
shares, and the derived values left.** Three new checked types, and the last
derived values given a permanent reason.

1. `VapourPerLiquid`, in `core/liquid_agent.py`, is the milliliters of vapor
   that one milliliter of liquid gives. It is positive and finite, and
   `vapour_volume_per_liquid_volume` builds it, so
   `AgentParameters.vapour_volume_per_liquid_volume` and the snapshot's
   `agent_vapour_per_liquid` carry it. `liquid_volume_ml` refuses a ratio not
   built as one, with `require_vapour_per_liquid`.
2. `LiquidVolume`, in the same module, is the milliliters of liquid that
   `liquid_volume_ml` returns, nonnegative and finite. The cost panel's record,
   `DeliveredShown` in `app/agent_cost.py`, now checks that its `liquid_ml` is
   one (`require_liquid_volume`), because the cost is computed from it. The
   amount of vapor that `liquid_volume_ml` takes stays a plain number, because
   `tests/reference/test_published_vapour_to_liquid.py` passes one, and the
   function builds the `AgentAmount` itself (`PRESERVED_INTERFACE`). Its
   refusal message is the one it gave before.
3. `ShareOfAgentHandled`, in `core/agent_simulation_validation.py`, is the
   accounting's relative error and its relative limit, nonnegative and finite.
   The result record checks both fields.
4. `BreathingCircuit.accepted_fresh_gas_flow_range_l_min` returns its two
   ends as `FreshGasFlow`s. Both lie inside the envelope, because the stored
   machine range overlaps it. The private helper that computes the ends stays
   plain, because it also runs on a range about to be written, whose ends the
   overlap guard has not yet checked.

One test changed what it provokes. The cost test of an amount that cannot be
converted set the ratio to infinity, which the type now refuses. It now sets
1e308 L of vapor, whose liquid volume overflows, and checks that the vapor
figure is still shown.

**The derived values that stay bare, decided 2026-12-08.** Slice 4e was to
type "the derived values left after that". Each one left is a value for which
a type of its own would add no check that is not already made where it is
formed or read, so each gets a permanent reason instead.
`.claude/rules/core-domain.md` says a derived value "is checked where it
becomes a guarded parameter, by building the type there", which these follow.

1. `PERFUSION_SUM`: the two `total_perfusion_fraction` returns and the guard
   that compares the sum with one. Each term is a checked `PerfusionFraction`,
   so the sum is finite and positive. The old reason said the guard accepts
   NaN. It did, and the review below made it refuse NaN.
2. `CHECKED_WHERE_FORMED`: the two edges `mac_awake_band_fractions` returns.
   That function is the band's one check (`PL-WRVX`).
3. `WEIGHTED_SUM`: the tissue return fraction, which can exceed one by about
   1e-12 (slice 4c recorded why).
4. `ROUNDING_BOUND`: `propagator_rounding` and `run_rounding`. No model
   equation reads them, and `squaring_allowance` builds its own checked type.
5. `COMPARISON_KEY`: `AgentUptakeSystem.settings_key`, compared for equality
   only.

`DERIVED`, `AGENT_AMOUNT` and `COMPARED_BY_A_GUARD` are gone. The list of
bare numbers falls from 104 to 99: eight entries became typed, three
constructors joined `THE_CHECK`, and the rest moved between reasons. What is
left for `PL-LHCL` is slice 5: `STATE_VECTOR`, `MATRIX` and `MATRIX_RATE`.

**Slice 4e's review, 2026-12-09.** The first pass found nothing. The second
found two faults, both optional, and both are fixed with a test that failed
on the code before the fix.

1. `liquid_volume_ml` multiplied the vapor by 1000 before it divided by the
   ratio. So from about 1.8e305 L of vapor the product overflowed, and the
   function said the liquid volume was not finite when it was. It now divides
   first, so it overflows only where the liquid volume does. The cost test
   above and the overflow test in `test_liquid_agent.py` relied on the false
   refusal at 1e306 L, and now use 1e308 L, whose liquid volume does
   overflow. For an ordinary amount, the liquid volume can differ in its last
   binary digit, far below what any display shows.
2. `require_perfusion_fractions_sum_to_one` tested whether the difference
   from one exceeded the tolerance, which passed NaN. It now tests whether
   the difference is within the tolerance, which refuses NaN.

**Audit of slice 4e, 2026-12-10.** `tools/diff_mutation.py --verdict` ran
once in a hosted job that the closing commit removes (run 48200420018 on
`6470457f`, 18 minutes). It caught 81 mutants and did not catch 7.

1. Three were in `require_liquid_volume`, which passes `None` as the name,
   the value or the type to the check for another quantity. No test passed
   that check another quantity.
   `test_a_liquid_volume_check_refuses_another_quantity_by_name` now passes an
   `AgentAmount` and compares the whole message. With each mutant written into
   the source by hand, the test fails.
2. Four changed the name with which `check_agent_accounting` builds the
   relative error as a `ShareOfAgentHandled`. That construction cannot refuse
   the share: the error is a checked amount, the scale is at least
   `MINIMUM_RELATIVE_SCALE_L`, and a share that is not finite is refused just
   before. So no message could show the name, and the four mutants change
   nothing a user or a test can see. The name is removed, with a comment that
   says why the construction cannot refuse.

**Docs checked for slice 4e:** `docs/ARCHITECTURE.md` (the lines for
`liquid_agent.py` and `agent_simulation_validation.py` name the new types);
`docs/INTERFACE.md` § "Agent amounts in milliliters, and the cost", which says
no other code calls `liquid_volume_ml`, still true; `docs/VERIFICATION.md` §
"Mass-balance identity" and § "The mass-balance check at the hardest corners",
which name `relative_limit`, whose value is unchanged; `docs/MODEL.md` § "Units and
symbols", which the conversion cites and which this slice does not change.

**Step (e) slice 5 built 2026-12-09: the state vectors and the matrices.**
Three checked tuples replace the plain tuples, and the five rates and four
other values left get permanent reasons. This is the last slice of step (e).

1. `StateVector`, in `core/governing_equations.py`, is a state of the
   equations. It runs the checks that `require_canonical_state` ran on a plain
   tuple, once, when it is built: nine entries, each finite, each fraction from
   0 to 1, each amount from 0 to `MAXIMUM_CUMULATIVE_AGENT_L`, and the constant
   exactly one. A fraction is refused as a `Fraction` refuses it, so the
   messages are the ones the guard gave. It stores plain floats, because
   CPython's `sum` compensates for rounding only on terms of exact type
   `float`. `require_canonical_state` is gone. A run's stored states, its
   keyframes, `resume_at`, `stands_at` and `predicted_states` take only this
   type, and `require_state_vector` refuses anything else with a `TypeError`.
   `state_vector()`, `case_state()`, `state_at` and each predicted state
   return one.
2. `SystemMatrix`, in `core/matrix_exponential.py`, is the matrix the
   equations make, checked square, finite and Metzler when it is built.
   `build_system_matrix` returns one, and `matrix_exponential` and
   `squarings_for` take only this type. Before, they ran the three checks on
   whatever tuple they were given.
3. `Propagator`, in the same module, is the matrix's exponential, checked
   square, finite, with no negative entry and not the zero matrix. The check
   for a negative entry is new. `propagate` takes only this type, so it no
   longer checks the matrix's shape at every step. `multiply` is private now,
   because only the squarings use it, on square matrices.
4. `CheckedTuple`, in `core/checked_number.py`, is the base of the three. Its
   `__reduce__` makes a pickle at every protocol and both copies rebuild the
   tuple through its constructor. Before it, an edited protocol-0 pickle
   loaded a `StateVector` whose inspired fraction was 1.7 and whose constant
   was 5.0, because protocols 0 and 1 rebuild a tuple subclass through
   `tuple.__new__`. That was found while this slice was built. A test that
   edits a pickle of each type at every protocol failed first.

**Failed first.** On the code before this slice, `propagate` took any square
tuple. Given a matrix holding NaN it returned `(nan, 1.0)`, and given one
holding -0.5 it returned a fraction of -0.25, with no error (run 2026-12-09).
It now takes only a `Propagator`, which refuses both.
`test_propagate_refuses_a_matrix_not_built_as_a_propagator` and
`test_a_propagator_refuses_a_matrix_that_is_no_exponential` check the two
refusals. The protocol-0 pickle that loaded a state holding 1.7 and 5.0 was
run on this slice's code before `CheckedTuple` existed, and the pickle tests of
the three checked tuples replay it.

**Measured cost, 2026-12-09, the best of nine repeats in the container.** A
step took 52.0 µs, against 50.2 µs on the code before this slice. The state's
checks cost about 1.4 µs, because a fraction or an amount inside its range is
compared rather than built, against 4.6 µs for the full checks. A run's
step builds two states: the one it reads to check that nothing changed the
system since the last step, and the one it stores. The propagation between
them runs on plain numbers, and each compartment builds the checked type of
the entry it takes. An hour's prediction took 21.0 ms, against 15.8 ms, because each of its 3,600
states is built as a `StateVector`. 1,000 steps still take about half of the
100 ms tick (`docs/INTERFACE.md`).

**The values that stay bare, decided 2026-12-09.** Each gets a permanent
reason in `tests/unit/test_bare_numbers.py`.

1. `MATRIX_ENTRY`: the five rates the matrix's entries are formed from. Each
   is computed from checked flows, volumes and coefficients, and each is
   written, scaled by a checked positive factor, to at least one entry off
   the diagonal. So `SystemMatrix` refuses a rate that is negative or not
   finite. `.claude/rules/core-domain.md` says a derived value is checked
   where it becomes a guarded parameter, and the matrix is that parameter.
2. `ARITHMETIC`: the state that `propagate` multiplies and the product it
   returns. `core/matrix_exponential.py` holds no physiology, so it cannot
   tell an amount from a fraction. Each caller builds a `StateVector` from the
   product, or a checked type from each entry it keeps.
3. `STORED_SERIES`: the fractions `StoredStates.fraction_series` returns for
   the chart, each checked as part of a state when the record stored it.
4. `COPY_PROTOCOL`: the memo that `copy.deepcopy` passes to `__deepcopy__`.
5. `predicted_states_at(opening)` joins `PRESERVED_INTERFACE`, because two
   published-data tests pass it a hand-built tuple. The function builds the
   `StateVector` itself.

`STATE_VECTOR`, `MATRIX` and `MATRIX_RATE` are gone. The list of bare numbers
falls from 99 to 81: twenty-one entries became typed and three constructors
joined `THE_CHECK`. The one temporary reason left is the patient's age, which
waits on `PL-8F9D`.

**Slice 5's review, 2026-12-10.** The second pass found nothing. The first
found one fault, optional, fixed with a test that failed on the code before
the fix. `StateVector` built each fraction as a `Fraction`, which refuses a
value built as another quantity, but checked each amount of agent only for
its sign and finiteness, so it stored a `Percent(0.5)`, a `Fraction(0.5)` or
an `AgentChange(5.0)` as that many liters. It now builds each amount as an
`AgentAmount`, which refuses all three, and its messages for a negative or
non-finite amount are the ones it gave before.
`test_a_state_vector_refuses_an_amount_built_as_another_quantity` compares
each whole message. On the code before the fix each of its three cases failed
with "DID NOT RAISE TypeError".

**Audit of slice 5, 2026-12-10.** `tools/diff_mutation.py --verdict` ran
once in a hosted job that the closing commit removes (run 48503627211 on
`fe18fa62`, 26 minutes). It caught 142 mutants and did not catch 6. Each of
the six changed the name with which `UptakeStepResult` or
`AgentUptakeSystem.stands_at` refuses a state not built as a `StateVector`,
and no test passed either one a plain state.
`test_a_step_result_cannot_hold_numbers_not_built_as_a_state_vector` and
`test_a_system_cannot_be_compared_with_numbers_not_built_as_a_state_vector`
now pass a list and a tuple and compare the whole message. With each mutant
written into the source by hand, the test for its site fails. mutmut does not
mutate `__new__`, so the three new types' constructors have no mutants, and
the audit says nothing about how well their tests detect a change to them.

**Docs checked for slice 5:** `docs/VERIFICATION.md` § "Every input's range"
(the table's row for the state a run starts from, and the paragraph on that
state, which named `require_canonical_state` and said a run's definition takes
a state, which it has not since `PL-Z6C8`), and the Metzler paragraph before §
"Supported simulation step", which now says where each property is checked;
`docs/ARCHITECTURE.md` § "Data flow" and the line for `checked_number.py`; `tools/restated_constants.py`, which
named the renamed test of the largest total of agent; `docs/MODEL.md`, which
names none of the changed functions.
