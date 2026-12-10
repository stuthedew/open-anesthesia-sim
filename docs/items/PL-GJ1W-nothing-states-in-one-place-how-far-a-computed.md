---
id: PL-GJ1W
title: Nothing states in one place how far a computed value in core/ or app/ can be from the exact one, so each comparison picks its own allowance (13 tolerance constants, and none where nobody thought of rounding) and no test runs generated settings over many steps: seven items from 2026-10-25 to 2026-11-01 on error that accumulates or a rounded result compared exactly
priority: P1
effort: L
status: done
classes: safety
feature: floating-point-domain
milestone: v0.7.0
touches: src/anesthesia_sim/core, tests/unit, docs/MODEL.md, docs/VERIFICATION.md, docs/maintainer.md, tests/hypothesis_profiles.py, .github/workflows/drift.yml
deferred-from: v0.7.0 - filed 2026-11-11, after the gate froze; a large structural change whose design waits on the owner's answer. Hazard not live, checked 2026-11-16 at 68fc719a: every item it cites is closed, so no rounding error it reports still reaches a user; the item prevents the next instance, and open pull request #2121 builds its rounding bounds
added: 2026-11-11
closed: 2026-12-08
pr: 2412
payoff: a user is not shown a run that halts, a trend labelled the wrong way or two readings that disagree because of rounding in the last digits
tests: tests/unit/test_generated_runs.py::test_a_generated_run_keeps_what_must_hold_after_every_action, tests/unit/test_generated_runs.py::test_a_generated_run_of_the_supported_length_keeps_what_must_hold
not-delegable: a root cause built in several pull requests that change core/ signatures or comparison allowances, each read by the project owner, and run at extra-high effort
root-cause-of: PL-D88N, PL-XST1, PL-9B1M, PL-81Q2, PL-N559, PL-9SL5, PL-QVBR
generator: spent - check: test_a_generated_run_keeps_what_must_hold_after_every_action and test_a_generated_run_of_the_supported_length_keeps_what_must_hold in tests/unit/test_generated_runs.py run drawn settings for up to the full 24 h on every pass, and 50 times as many each week, and hold each state to an exact solution within the allowance that core/rounding.py states once, so a rounded result compared exactly fails there
misread: How far a computed value can be from the exact one, and so what a comparison on it proves
---

**Problem.** Nothing states in one place how far a computed value in core/ or app/ can be from the exact one, so each comparison picks its own allowance (13 tolerance constants, and none where nobody thought of rounding) and no test runs generated settings over many steps: seven items from 2026-10-25 to 2026-11-01 on error that accumulates or a rounded result compared exactly

**The seven members, and what each fix built** (read from each item on
2026-11-11).

| Item | What went wrong | Fixed by | Found by |
| --- | --- | --- | --- |
| `PL-XST1` | Plain `+=` over 8.64e7 steps drifted the accounting totals to 1.0e-9, 2.4% short of a false halt at 18.96 h | Kahan summation | An estimate from reading the code |
| `PL-D88N` | The fixed 1e-9 accounting tolerance halts a run at the stiffest envelope corners in 4.3 s, on rounding the propagator's own bound allows | Kept fixed, documented, and a test that shipped settings need zero squarings | A blind review |
| `PL-9B1M` | One step from a full state rounds a fraction up to 3.5e-11 past 1 and is refused; the display path drew 1.000033 | An input ceiling of 0.99 | The envelope sweep |
| `PL-81Q2` | 59 chained 32-squaring propagators accumulate 3.3e-5 on the display path | Measured, no change | A review of `PL-9B1M` |
| `PL-N559` | At zero cardiac output F_A settles a few units in the last place above F_I, and an exact `> 1.0` labelled the steady state as elimination | `WASH_IN_ROUNDING_ALLOWANCE = 1e-6` | A reviewer replay |
| `PL-9SL5` | `start_s + column * spacing_s` put the last column one rounding unit past `stop_s` in about one window in forty | Pin the last column | A reviewer replay |
| `PL-QVBR` | The stepped and canonical readings of one step differ by about 1e-14, so a MAC target decided by exact comparison read reached on the trunk and not on its branch | `HEIGHT_BAND = 1e-5` and `LIVE_READING_GAP = 1e-6` | A lifecycle review |

**The cause.** A computed value differs from the exact one by rounding, and
the difference grows with the number of operations behind it. Nothing in the
tree states that difference in one place. `core/matrix_exponential.py` states
it for one propagator (2**s times machine epsilon after s squarings), and
`docs/MODEL.md` states 4.9e-14 between the stepped and canonical readings.
Every comparison that has to allow for it picked its own number:
`src/anesthesia_sim/` defines 13 tolerance constants, six of them 1e-9 and
three 1e-12, each beside its own use. A comparison where nobody thought of
rounding has no allowance at all, which is `PL-N559`, `PL-9SL5` and `PL-QVBR`.

No test exercises this. The mass-balance check runs on every step of a real
run, which is why three of the seven surfaced as a halt and not as a wrong
value. But the tests step from listed settings, mostly once. The envelope
sweep steps once from each of 96 corners. No test draws settings across the
ranges, changes them during a run, steps thousands of times, and asserts what
must hold after every step.

This is a second cause, separate from `PL-LHCL`'s. `PL-LHCL` is about a
number that came in outside its range. Every input here was inside its range.

**Why it matters.** A user reads the label "elimination", the word
"reached" and the last column of a chart. Each of these was wrong, or halted
a correct run, because of rounding in the last digits.

**Decided 2026-11-11: build the design below** (project owner, 2026-11-11,
ratified, over building the range part alone and over building neither).
It was the owner's because it changes the allowance of comparisons a user's readings depend on, and adds test time to every run of the suite.

1. One module in `core/` states the rounding a computed value can carry: for
   one propagator, for one step, and for a run of n steps. Each figure is
   either a bound that is tight enough to use, as the propagator's 2**s times
   machine epsilon is, or a measurement with its margin and a test that
   measures it again. A worst-case bound summed over every step is not used:
   `PL-D88N` measured it 58 times looser than the 1e-9 it would replace.
   Every allowance in `core/` and `app/` that exists because of rounding
   reads this module, and the 13 separate constants go.
2. A generated test draws settings across the supported ranges and at their
   edges, changes them during a run, and steps thousands of times inside one
   action. It asserts after every action what must always hold: the agent
   balance closes; every fraction stays between the lowest and highest of the
   opening state and the delivered concentration; the stepped and canonical
   readings agree; two routes to one instant agree; the same actions replayed
   give the same bits. Between setting changes the system is linear with a
   known exact solution, so the test also compares the state with the
   50-digit reference that `tests/unit/test_numerical_envelope.py` already
   has. Each assertion allows the rounding that the module in 1 states, and
   no more. The test steers its draws toward the largest residual, with
   Hypothesis's `target`.
3. A weekly job runs the full 24 h at the 1 ms step floor, which is 8.64e7
   steps and too long for every commit.

**What could still get past it.** A property nobody stated. A threshold that
a computed value lands on exactly, unless the test draws its thresholds from
the run's own readings. Growth that appears only past the length a per-commit
test can run, which is what the weekly job and the stated bound are for.

**Established practice, read 2026-11-11.** A background reader opened each
source below and quoted it; two quotes were checked against the downloaded
text. The session's network refused the publishers of Oberkampf and Roy 2010,
Roache 2002, Salari and Knupp 2000, ASME V&V 40, the FDA's 2023 guidance and
Higham 2002, so none of those was read and nothing here rests on them.

- Verification standards separate finding errors in the code from estimating
  the error of one calculation, and list round-off under the second, apart
  from discretization error (Anderson AE, Ellis BJ, Weiss JA. Comput Methods
  Biomech Biomed Engin 2007;10(3):171-184, doi:10.1080/10255840601160484,
  section 4.1; Galappaththige S et al. PLoS Comput Biol 2022,
  doi:10.1371/journal.pcbi.1010541). Code verification ranks an exact
  analytical solution first as the thing to compare against (Anderson,
  section 4.2.1). That is design part 2's 50-digit reference.
- A tolerance needs a source: "consider them equal if they are within some
  error bound E ... raises as many questions as it answers. What should the
  value of E be?" (Goldberg D. ACM Comput Surv 1991;23(1):5-48,
  doi:10.1145/103162.103163, p. 28). A tighter tolerance in a test finds more
  faults (Kelly, cited in Kanewala U, Bieman JM. Inf Softw Technol
  2014;56(10):1219-1232, arXiv:1804.01954, section 3.3).
- A worst-case rounding bound is pessimistic, and replacing its
  size-dependent constants by their square roots is the stated rule of thumb
  (Croci M et al. R Soc Open Sci 2022;9:211631, doi:10.1098/rsos.211631,
  section 6.1). Unbiased rounding grows as the square root of the number of
  steps in a billion-step integration, and compensated summation cuts it by
  one to two orders of magnitude (Rein H, Spiegel DS. MNRAS
  2015;446(2):1424-1437, arXiv:1409.4779). That matches what `PL-D88N` and
  `PL-XST1` measured here, and it is why part 1 measures run-length growth.
- Carrying an interval with every value was weighed and refused: "the bounds
  can blow up catastrophically" (Johansson F. IEEE Trans Comput
  2017;66(8):1281-1292, arXiv:1611.02831, section 1; Goldberg p. 27).
- Generated tests have stated limits. Random generation "is not especially
  good at satisfying difficult properties" (MacIver DR et al. J Open Source
  Softw 2019;4(43):1891, doi:10.21105/joss.01891). A stateful Hypothesis test
  runs 50 actions by default, so a defect that needs millions of steps is out
  of its reach, which is what part 3 is for. A relation checked this way is a
  necessary property only (Chen TY et al. Computer 2016;49(6):48-55,
  doi:10.1109/MC.2016.176), and a hand-chosen list of relations "can miss
  some important" ones (Kanewala and Bieman, section 3.3).

**Build order, one pull request each.** (a) The generated test, with each of
the seven members replayed against it with its fix reverted and the result
recorded here per member. The prediction put to the owner was five of seven:
not `PL-XST1`, which needs the weekly run, and `PL-QVBR` only once the test
draws thresholds from the run's own readings. If fewer than five fail, say so
here before building further. (b) The module that states the rounding, and
each allowance moved onto it. (c) The weekly 24 h run at the 1 ms step.
`PL-LHCL`'s walking test lands first where the two touch the same signature.

**Part (a) built, 2026-11-11: `tests/unit/test_generated_runs.py`.** Each
plan is a shipped agent, or volumes and coefficients drawn from the numerical
envelope, with the flows and the dial drawn across their supported ranges. A
plan has up to four actions, and each action changes at most one setting and
takes up to 2 000 steps. After every action the test checks seven things: the
range of every fraction, the agent balance, each running total against an
exact sum, the state against the 50-digit solution, the stepped state against
the canonical one, a sampled window's last column, and the wash-in reading.
It then replays the plan and requires the same bits. Each run of the suite
draws 100 plans, always the same ones, in about 11 s.

**Replays, 2026-11-11.** Each row reverts one fix in the working tree, runs
`uv run pytest tests/unit/test_generated_runs.py -q -x`, and restores the
tree. "Drawn plans needed" was measured before the three listed plans below
were added. Every row was run again after the blind review's fixes, at 100
drawn plans and then at 1 000, with the same result. The failure messages are
from that second run.

| Item | What was reverted | Fails in the suite's run | Drawn plans needed | Failure |
| --- | --- | --- | --- | --- |
| `PL-XST1` | `record_external_agent_transfer` adds each transfer with a plain `+`. | Yes | 100 | "a running total against the exact sum of its step amounts: a difference of 3.25e-19 is 1.08 times its rounding allowance", after 51 steps. |
| `PL-D88N` | No code: the fix kept the tolerance and documented the halt. The test's acceptance of that halt was removed. | Yes, on a listed plan | 1 000 | `AgentSimulationValidationError` with a relative error of 1.04e-9, after 24 steps. |
| `PL-9B1M` | `MAXIMUM_INPUT_FRACTION = 1.0`. | Yes, on a listed plan | 300 | "alveolar partial_pressure_fraction of 1.000000000000001 is outside 0 to 1", after 1 step. |
| `PL-81Q2` | No code: the item changed none. The squarings were removed from the test's allowances for the canonical state and the window. | No | 1 000 | "the stepped state against the canonical state: a difference of 2.37e-12 is 1.09 times its rounding allowance", after 103 steps. The 59-column chain that the item measured was not reached. |
| `PL-N559` | `WASH_IN_ROUNDING_ALLOWANCE = 0.0`. | Yes, on a listed plan | 1 000 | "a run that only washes in is described as elimination", after 1 step with every flow at zero. |
| `PL-9SL5` | `RunDefinition.evaluate` forms every column time as `start_s + column * spacing_s`. | Yes | 100 | "the last column is at 238.2 and not at the 238.20000000000002 asked for". |
| `PL-QVBR` | The reverse of #1917's changes to `app/bookmarks.py` and `app/controller.py`. | No | Passed at 1 000 | None. The test sets no MAC target and opens no branch. |

Six of the seven fail the test with their fix reverted. The prediction was
five. `PL-XST1` was predicted to need the weekly run. It fails within 51 steps,
because the test holds each running total to twice Kahan's bound of the exact
sum, and a plain sum leaves that bound at once. `PL-QVBR` passes, as predicted.

**What the replays show about the test's reach.** The 100 drawn plans alone
catch two of the seven, `PL-XST1` and `PL-9SL5`. The conditions of `PL-N559`,
`PL-9B1M` and `PL-D88N` are listed in the test as three fixed plans, so the
suite's run covers them. A new defect of their kind would be found by the
drawn plans only after 300 to 1 000 draws, which take 25 to 80 s. So the
weekly run in (c) needs several thousand draws as well as the 24 h run.

**Measured while building: rounding grows in proportion to the steps at the
envelope's slow corners.** Design part 1 refuses a bound summed over every
step, on `PL-D88N`'s measurement of shipped agents. That does not hold across
the envelope. A state held at equilibrium in a 10 000 L tissue drifted by
1.6e-12 over 4 308 steps. Over 600 drawn plans the largest drift was 0.79 of
the summed bound with its margin of three, and 38 times a bound that grows as
the square root of the steps. The test therefore allows the summed bound for
a stepped state.

**Decided 2026-11-11: for (b), the module states the figure for n steps as
the summed bound, and the agent balance keeps its fixed 1e-9** (project owner,
2026-11-11, ratified, over design part 1's refusal of a bound summed over
every step). The owner's words were "If this would be best practice then
agree", so the sources were read before the decision was recorded. They
support it. The worst-case bound for n operations grows in proportion to n. A
bound that grows as the square root of n holds only where the rounding errors
are independent and average zero. Both papers say that this fails when the
same operation repeats or the errors share a sign, and one step repeated n
times is that case.

- Higham NJ, Mary T. A new approach to probabilistic rounding error analysis.
  SIAM J Sci Comput 2019;41(5):A2815-A2835, doi:10.1137/18M1226312. Read as
  MIMS EPrint 2018.33, https://eprints.maths.manchester.ac.uk/2731/1/paper.pdf.
  Section 5: "under the assumption that rounding errors are independent and
  of zero mean", the bounds are of the order of the square root of n times u
  "instead of nu". Section 4.2: "two cases where Model 2.1 is invalid and the
  probabilistic bound does not hold. In the first case the rounding errors
  have nonzero mean and in the second case they are dependent."
- Connolly MP, Higham NJ, Mary T. Stochastic rounding and its probabilistic
  backward error analysis. SIAM J Sci Comput 2021;43(1):A566-A585,
  doi:10.1137/20M1334796. Read as MIMS EPrint 2020.12,
  https://eprints.maths.manchester.ac.uk/2778/1/paper.pdf. Section 7, on a
  sum that stops changing under round to nearest: "This leads to necessarily
  negative rounding errors", and the error then grows as nu.
- Croci et al. 2022, section 6.1, already cited above: the two assumptions
  "are often satisfied in practice, but it is easy to construct examples where
  either of the assumptions fails and the backward error almost attains the
  worst-case bound". Read at https://pmc.ncbi.nlm.nih.gov/articles/PMC8905452/.

A background reader opened each source and quoted it on 2026-11-11. The two
MIMS quotations were then checked against the downloaded text. None of the
three papers analyses a propagator applied n times, so the measurement above
is the evidence for this model and the papers are the reason it was expected.
The publishers' own pages, and Higham's *Accuracy and Stability of Numerical
Algorithms*, were refused by the session's network and were not read.

**Blind review, 2026-11-11: four findings, all fixed.** The test held the
agent balance to the relative bound alone, where the model passes a step on
either bound. It accepted a halt wherever a step needed a squaring, and now
accepts one only where the summed rounding of the steps taken has reached
1e-9. Its allowances were pooled over the whole run, and are now summed action
by action. Its coefficients were not drawn across the whole envelope. After
the fixes, over 1 000 drawn plans, the largest difference was 0.95 of its
allowance: the stepped state against the 50-digit solution, over 35 steps.
The margin of three on one propagator's bound is therefore nearly used.

**Allowances the test states for now, which (b) moves into the module.** Three
have no home in `core/` yet: the rounding of the clock, which the run
definition reads as a difference of two rounded instants; a floor of about
1e-292 below which a float no longer carries 53 bits; and twice Kahan's bound
for a running total.

**Part (b) built, 2026-11-11: `src/anesthesia_sim/core/rounding.py`.** The
module has two parts. The first holds the bounds that follow from the
arithmetic: `propagator_rounding` for one propagator, which is also the bound
for one step; `run_rounding` for n steps, which is n times that, as the owner
decided; `clock_rounding`; `RUNNING_TOTAL_ROUNDING`, twice Kahan's bound; and
`SMALLEST_FULL_PRECISION_MAGNITUDE`, the floor of about 1e-292. The last three
are the allowances that the test stated for itself after part (a). The second
part holds each fixed allowance, with what it is measured against, what the
rounding measured and the test that measures it again. The agent balance keeps
its fixed 1e-9 there.

**What moved, and what did not.** Ten constants moved with their values
unchanged: the two agent-balance tolerances, `FLOW_FRACTION_TOLERANCE`, the two
cardiac-output tolerances, `WASH_IN_ROUNDING_ALLOWANCE`, `LIVE_READING_GAP`,
`HEIGHT_BAND`, and the three constants of 1e-9 that read a quotient as a whole
count. Those three became one, `WHOLE_COUNT_TOLERANCE`, read by
`app/playback.py`, `app/chart_frame.py` and `app/chart_time_base.py`. No
comparison changed its allowance. Three things stayed, each decided by the
session:

- `BORDER_ALIGNMENT_TOLERANCE` and `LAYOUT_SIZE_SUM_TOLERANCE` stay in
  `layout/`. The design names `core/` and `app/`, and these two allow for
  rounding in the shares of a window, which no computed clinical value reads.
- `MINIMUM_RELATIVE_SCALE_L` stays in `core/agent_simulation_validation.py`.
  It keeps the relative error from being 0/0 and allows for no rounding.
- The names of the moved constants are unchanged, so every mention in
  `docs/MODEL.md`, the data files and the release notes still names them.

The problem statement counts 13 tolerance constants, six of them 1e-9. The
count of 13 is right and includes the two in `layout/`. Seven of them were
1e-9.

**A bound is stated only up to 32 squarings.** `propagator_rounding` refuses a
number of squarings above `MAXIMUM_SQUARINGS`, because the matrix exponential
module never builds such a propagator. The test used to compute an allowance
for one and then discard it when the run definition refused. It now requires
that refusal.

**The steps of `run_rounding` are a `StepCount`,** the existing checked count.
`squarings`, the three results and the two arguments of `clock_rounding` are
plain numbers. They are listed in `tests/unit/test_bare_numbers.py` with the
reason, and its count rose from 173 to 180. `PL-LHCL` is the item that gives
such values checked types.

**Sources read again for the module and `docs/MODEL.md`, 2026-11-11.** Higham
and Mary 2019 (sections 4.2 and 5) and Connolly, Higham and Mary 2021
(section 7) were read as their MIMS EPrints, in the text extracted from each
downloaded PDF. Croci et al. 2022 section 6.1 was read by a background reader
in the full text at PubMed Central. Goldberg 1991, Theorem 8, was read in the
Oracle reprint: each term is perturbed by at most twice his machine epsilon,
which is 2**-53 for a 64-bit float. Croci et al. state the two assumptions as
"zero mean and mean independence", for round to nearest.

**A wrong example found and corrected.** The comment on the chart's grid
tolerance said that 0.9 s over 0.01 s can come out just below 90. In 64-bit
floats that quotient is exactly 90. The module and its test use 0.7 / 0.1,
which is 6.999999999999999.

**Blind review of (b), 2026-11-11: two passes, five findings, all fixed.**
Each was checked against the code before it was fixed.

1. Pass 1, blocking, and pass 2, should-fix: a step inside the numerical
   envelope exceeds the bound with its margin of 3. Reproduced: the plan that
   pass 1 gave fails the generated test with "a difference of 1.277e-14 is
   1.13 times its rounding allowance". Fixed by the margin of 8, below.
2. Pass 1, optional: no drawn or listed plan needed more than 32 squarings
   over one segment, so the branch that requires the run definition's refusal
   never ran. A listed plan now holds the stiffest corner for 1 700 s, which
   needs 33. The window check also asked the module for the squarings of the
   window's spacing under a short segment's matrix, which could pass the cap
   once a longer plan existed. It is now capped at 32.
3. Pass 2, optional: an interval between two rounded instants can be wrong by
   more than one unit in the last place of the later instant. Reproduced: 1.25
   units from step 2 356 to step 6 244 at 0.01 s, and 1.17 units from step
   82 188 to step 326 590 at 0.1 s. Each instant carries half a unit and the
   subtraction half more, so `clock_rounding` now returns 1.5 units over the
   interval.
4. Pass 2, optional: two property tests in `tests/unit/test_rounding.py` had
   no `derandomize` setting. `b76478c0` gave it to them. `PL-V067` then
   landed on `main` and moved that setting into a profile that every property
   test runs under, so the merge at `d12dcab7` removed it from the two
   decorators again. Both tests draw the same inputs on every ordinary run.

**Decided in the session, 2026-11-11: the margin on one propagator's bound is
8, not 3.** The design's part 1 allows "a measurement with its margin and a
test that measures it again", and the margin of 3 was that. It was set from a
shipped agent's sweep (0.6 to 2.7, 2026-10-03) and the envelope's corners
(2.5, 2026-10-26), and neither covers the inside of the envelope. No simulator
code reads the bound, so the change moves no user-visible comparison. It
moves the allowances of `tests/unit/test_generated_runs.py`,
`tests/unit/test_numerical_envelope_sweep.py` and `tests/unit/test_rounding.py`,
and the figures in `docs/MODEL.md`. What was measured, all in leading terms,
2**s times 2**-52:

- 240 000 propagators drawn across the envelope, four seeds of 60 000, each
  compared with a 50-digit exponential. The largest error in a fraction's row
  was 3.47, at 7 squarings. The largest at each number of squarings from none
  to 19 was 3.23, 3.29, 3.30, 3.23, 3.33, 3.18, 3.08, 3.47, 2.94, 3.24, 2.87,
  3.08, 3.08, 3.27, 3.08, 3.00, 2.81, 2.75, 2.69 and 1.18.
- 120 000 states after one step, with the opening fraction drawn as well:
  3.63 at most, and 18 above 3.
- The corner that pass 2 reported, with 400 opening fractions: 3.91 at most.
- The five worst propagators, each stepped 1, 30, 300 and 2 000 times: the
  state stayed 2.6 to 3.5 per step from the 50-digit solution at every length.
  So the error of one step repeats, and the summed bound is the right shape.

The margin is about twice the largest of these, and a power of two so that the
bound is exact in binary. Routes weighed and refused: a margin of 4 or 5,
which leaves 2% to 28% above 3.91 and would fail again on correct code in the
weekly run's thousands of draws; and a bound proved from a count of the
rounded operations. A first-order count by this session put that near 8.5
with no squarings, but the session did not check the count against a published
analysis, so the module does not state it (inferred, not verified). With the
margin of 8 the summed bound for 24 h at the 1 ms step is 1.5e-7, which is 154
times the agent balance's 1e-9 and 6.5 times below `LIVE_READING_GAP`. The
test that held `LIVE_READING_GAP` to ten times the bound now holds it to five
times, as a warning distance. At the interface's 0.1 s step the summed bound
for 24 h is 1.5e-9, above the agent balance's limit. The balance does not rest
on the bound: a correct 24-hour run of a shipped agent left a residual below
4e-11.

**Replays after the review's fixes, 2026-11-11.** Each row reverts one fix on
a clean tree, runs `uv run pytest
tests/unit/test_generated_runs.py -q -x`, and restores the tree. The reverts
are the ones in the table of part (a), made where the code now is:
`PL-N559`'s is `WASH_IN_ROUNDING_ALLOWANCE = 0.0` in `core/rounding.py`, and
`PL-81Q2`'s passes zero squarings to `propagator_rounding` and `run_rounding`
for the canonical state and the window. The seven were run at `b76478c0`, and
again at `d12dcab7` after `main` changed how the test's runs are drawn
(`PL-V067`). Both gave the table below. The run at 1 000 drawn plans was made
at `b76478c0` only.

| Item | Fails in the suite's run | Failure |
| --- | --- | --- |
| `PL-XST1` | Yes | "a running total against the exact sum of its step amounts: a difference of 3.33e-16 is 1.4 times its rounding allowance", after 34 steps. |
| `PL-D88N` | Yes, on a listed plan | `AgentSimulationValidationError` with a relative error of 1.04e-9. |
| `PL-9B1M` | Yes, on a listed plan | "alveolar partial_pressure_fraction of 1.000000000000001 is outside 0 to 1". |
| `PL-81Q2` | No. It also passes at 1 000 drawn plans. | None. |
| `PL-N559` | Yes, on a listed plan | "a run that only washes in is described as elimination", after 1 step with every flow at zero. |
| `PL-9SL5` | Yes | "the last column is at 0.08099999999999999 and not at the 0.081 asked for", after 81 steps. |
| `PL-QVBR` | No | None. The reverse of #1917 applied to `app/bookmarks.py` and left a conflict in `app/controller.py`. The test imports neither module, so it passes whatever they hold. |

Five of the seven fail. Before the margin changed, at `d05f089d`, the same
replays gave six: `PL-81Q2` passed the suite's run and failed at 1 000 drawn
plans, with "the stepped state against the canonical state: a difference of
4.21e-12 is 1.03 times its rounding allowance" after 97 steps. That failure
was 3% past an allowance that correct code also exceeds, by up to 30%. With
the margin at 8, the allowance for the steps taken covers what removing the
squarings from the canonical state and the window takes away. The weekly run
in (c) should replay `PL-81Q2` at its several thousand draws.

**Mutation check of (b), 2026-11-11.** `make mutate` on the whole branch was
stopped at a one-hour limit after 157 mutants (`PL-33CG`, the mutation check
that did not finish in an hour). Of its 12 survivors, five were refusal
messages in `core/rounding.py`, which the tests matched on one word. Each
message is now compared in full. The other seven are in `grid_spacing_s`
and `percent_axis_ticks`, on lines the branch did not change. A run on the
module alone, `mutmut run "anesthesia_sim.core.rounding.x_*"`, then caught
all 35 of its mutants. The mutants of the other functions the branch touched
were not run.

**Checks after the review's fixes.** `make check` passed at `ce6b6737`, with
12 321 tests, and again at `d12dcab7` with `main` merged in: 12 360 tests
passed and 3 were skipped, with every line and branch of `core/` covered.

**The bound on one step is derived, 2026-11-14 (project owner, ratified, over
the measured margin of 8).** The project owner asked whether a measured factor
is best practice for a published bound. It is not. The standard is a bound
derived in advance from the standard model of floating-point arithmetic, with
the measurement kept as a check that the bound is not vacuous. The owner agreed,
and `PROPAGATOR_MARGIN = 8.0` became `PROPAGATOR_ROUNDING_UNITS = 10.0`.

The derivation. Write u = 2**-53. Every rounded operation returns the exact
result times (1 + d) with |d| <= u, and a product of m such factors lies within
gamma_m = m u / (1 - m u) of 1. After the shift every number in the
computation is nonnegative, so a relative bound on each number carries through
sums and products without cancellation. Errors are measured in the row sums of
the propagator's fraction block (the six fraction rows and the unit state),
with the forcing column divided by the delivered fraction F_D. In that weighted
norm the scaled argument X = (A + mu I) dt / 2**s has rows summing to
mu dt / 2**s plus the agent the rows create, so it is at most 0.065. The unit
state's row of A + mu I is mu on the diagonal, so mu dt / 2**s is at most the
norm that the module scales to 1/16. Zeros stay exact: no fraction row of any
computed matrix has a nonzero entry in the two accumulator columns. Stage by
stage, in units of u:

1. Each term of the series. Term k carries 5k roundings of its own: for each
   order, the shift's addition on the diagonal, the scaling by the interval,
   the product of each entry and the division by k, each at most u, and one
   compensated sum, at most u + gamma_8**2. It then passes through 13 - k
   plain additions.
   The identity term passes through all 12. The rows of term k sum to at most
   0.065**k / k!. The sum over k gives 13.15.
2. Truncation after 12 terms: 0.065**13 / 13! / (1 - 0.065/14), which is
   5.4e-10.
3. The decay factor e^(-mu dt / 2**s): the product mu times the interval
   rounds once (relative error at most 0.065 u in the exponential), glibc's
   `exp` adds at most one unit in the last place (2u), and the product with
   the series rounds once. That gives 3.07, over a series whose rows,
   multiplied by the exact decay, sum to at most 1.002.
4. The scaled propagator therefore carries e_0 = 16.22.
5. Squaring: P'^2 - P^2 = (P' - P) P' + P (P' - P), so
   e_(k+1) <= e_k (2 g_k + e_k) + sigma (g_k + e_k)**2, where g_k bounds the
   exact propagator's row sums over 2**k scaled intervals and
   sigma = (1 + u)(1 + u + gamma_8**2) - 1 is one product entry's rounding,
   2.0000000000000072.
6. Applying the propagator to the state adds sigma (g + e_s).

For s = 0 the total is 18.23 u, or 9.113 times `MACHINE_EPSILON`, and at every
s up to 32 it stays below 9.129 times 2**s `MACHINE_EPSILON`. The constant is
that rounded up to 10. `tests/unit/test_rounding.py` recomputes the derivation
from `SERIES_TERMS`, `MAXIMUM_SERIES_ARGUMENT_NORM` and `STATE_SIZE` in decimal
arithmetic that rounds every step upward, and requires 10 to be its ceiling.
Most of the bound is the twelve plain additions that build the series: 12 of
the 18.2 units of u.

The derivation's three conditions:

- `sum` is CPython's Neumaier sum. Read in CPython 3.14's
  `Python/bltinmodule.c` (`cs_add`, `cs_to_double` and the float path of
  `builtin_sum`): with the default start of 0, the first float becomes the
  running sum, each later term is added with Dekker's correction (the larger
  operand first), and the corrections are summed plainly and added at the end.
  That is the operation sequence of Ogita, Rump and Oishi's Sum2, so their
  Proposition 4.5 applies: |res - s| <= u |s| + gamma_(n-1)**2 S.
- The C library's `exp` is within one unit in the last place. `math.exp` calls
  the C library's `exp` (`FUNC1(exp, exp, ...)` in CPython 3.14's
  `Modules/mathmodule.c`). glibc's `e_exp_data.c` states "ulp error: 0.509
  (0.511 without fma)" for its table size and polynomial order, and `e_exp.c`
  states the worst case as below 0.5 + 1.11/N ulp plus the polynomial's error,
  with 0.25/N more without fused multiply-add. Other C libraries are assumed,
  not shown, to meet one unit.
- The fraction rows create agent at a rate r with r dt <= 2**-9. Each
  equation's row sums to zero with F_D as a fraction. The stored rows depart
  from that by the rounding of their entries, at most about 4 u mu, which is
  1.2e-7 over the interval at 32 squarings, and by tissue flows above the
  cardiac output. `UptakeEquationSettings` refuses an excess above 1e-12 L/s
  plus 1e-9 of the cardiac output. At 10 L/min into a 0.01 L venous pool for
  86 400 s that is 1.45e-3, below 2**-9 = 1.95e-3. The exact propagator's
  rows then sum to at most e^(r dt) over the interval, and the derivation
  carries that factor.

Underflow adds at most 2**-1074 at each operation, which the scale floor
`SMALLEST_FULL_PRECISION_MAGNITUDE` covers by more than 40 binary orders of
magnitude.

Sources read in this session, 2026-11-14:

- Higham NJ, Mary T. A new approach to probabilistic rounding error analysis.
  MIMS EPrint 2018.33, https://eprints.maths.manchester.ac.uk/2673/1/paper.pdf,
  full text: eq. 1.1 (gamma_n) on p. 2, eq. 1.2 (the standard model) on p. 3,
  Lemma 2.2 (the deterministic bound |theta_n| <= gamma_n) on p. 4.
- Ogita T, Rump SM, Oishi S. Accurate sum and dot product. SIAM J Sci Comput
  2005;26(6):1955-1988, authors' copy
  https://www.tuhh.de/ti3/paper/rump/OgRuOi05.pdf, full text: eq. 1.1
  (Dekker's FastTwoSum exact when |a| >= |b|) and eq. 1.3 (Neumaier's bound)
  on p. 2, eps = 2**-53 for double on p. 5, Algorithm 4.4 (Sum2) on p. 11 and
  Proposition 4.5, eq. 4.8, on p. 12.
- CPython 3.14 source,
  https://raw.githubusercontent.com/python/cpython/3.14/Python/bltinmodule.c
  and .../Modules/mathmodule.c.
- glibc source, `sysdeps/ieee754/dbl-64/e_exp.c` and `e_exp_data.c` at the
  head of https://sourceware.org/git/?p=glibc.git (this machine runs glibc
  2.39, whose `exp` is the same 2018 implementation).

Not sourced, and derived in place instead: the bound on a product of
nonnegative matrices (Higham's *Accuracy and Stability of Numerical
Algorithms*, chapter 3, is refused by this environment's proxy, so the product
bound was derived from the standard model and Proposition 4.5 rather than
cited); the series tail bound, which is the module's own; e^x <= 1/(1 - x) for
0 <= x < 1; and the row sums of exp(A t) being at most e^(r t) when A is
Metzler with row sums at most r. The glibc manual's table of known errors was
refused (HTTP 403 and robots), so the 1-ulp figure rests on the source comment.
The claim that glibc 2.39 has the same `exp` as the head was not checked
against the 2.39 tag (inferred, not verified).

The measurement, kept as the check. The 2026-11-11 figures above still apply:
3.47 units at most in a fraction's row of 240 000 drawn propagators, 3.63 in
120 000 states, and 3.91 at the corner that pass 2 reported. On 2026-11-14 a
second draw of 240 000 one-step propagators (four seeds of 60 000, the same
distributions as `_plans` in `tests/unit/test_generated_runs.py`, each fraction
of the state drawn on its own from 0 to the input ceiling, four states per
propagator) was compared with `_decimal_exponential`. The scale was the
derivation's: the larger of the largest fraction in the state and F_D, and the
propagator's error was taken in the weighted row sums as well. Largest per
seed, in units of 2**s 2**-52: propagator 3.60, 3.23, 3.55 and 3.08; state 3.34,
3.21, 3.54 and 3.08. The weighted and unweighted propagator errors agreed to
three figures in every seed. The script was a scratch file and is not in the
tree. `tests/unit/test_rounding.py` keeps a 200-step draw of the same kind in
the suite, steered toward the largest error, and the four worst steps of
2026-11-11, which must pass 3 units.

The stop rule set for this change held: the 24-hour bound at the 1 ms step is
8.64e7 times 10 times 2**-52, which is 1.92e-7 of the largest fraction, about
500 times below the 1e-4 that a percentage shown to two decimals resolves, and
the derived bound is 2.6 times the measured worst case of 3.91, far below a
factor of 1 000. Figures that moved: 1.8e-15 to 2.2e-15 with no squarings,
7.6e-6 to 9.5e-6 at 32, 1.5e-7 to 1.9e-7 for 24 h at 1 ms (1.5e-9 and 1.5e-8 to
1.9e-9 and 1.9e-8 at 0.1 s and 0.01 s), the agent balance's ratio from 154 to
192, and `LIVE_READING_GAP` from 6.5 to 5.2 times the bound. The test holding
`LIVE_READING_GAP` to five times the bound still passes, with 4% to spare.

**Left for (b).** The project owner's review of the change to `core/` and
`docs/MODEL.md`. The pull request is #2121.

**Prose review skipped.** The project owner said "skip copy edit" on
2026-11-11, so the copy editor read none of the branch's docstrings and
comments, and did not edit the pull request's title and body. The
`Prose-review:` record says read 0.

**Done when.** The module in 1 exists and each rounding allowance reads it.
The generated test in 2 exists, and each of the seven members is replayed
against it with its fix reverted, with the result recorded here per member.
The weekly job in 3 runs. `docs/MODEL.md` states the bounds.

**Generator check.** This is a head. No other head's `misread:` states the
fact. `PL-58D7`'s fact is the input domain of an operation, and three of the
seven members were filed under it.

**Held 2026-11-21 behind `PL-Z6C8`.** The owner chose on 2026-11-21 to compute every run by one rule: whole-second time, one exact 1 s step, and every state stored and read back (`PL-7CY5`, feature `run-computed-one-way`). That removes `LIVE_READING_GAP`, `_GRID_UNIT_COUNT_TOLERANCE`, probably `STEP_COUNT_TOLERANCE`, and the two-readings half of `HEIGHT_BAND`, and the variable step with its 1 ms floor goes. So build parts (b) and (c) wait until `PL-Z6C8` lands. Part (b) then covers the nine or ten allowances that remain, and part (c)'s 24-hour run is 86 400 steps of about 2.5 s, which can run on every push instead of weekly.

**Checked 2026-11-22** against `d4e8200`: partly done. Part (a) is `tests/unit/test_generated_runs.py`, and part (b) is `src/anesthesia_sim/core/rounding.py`, merged as #2121. The hold behind `PL-Z6C8` has ended, because #2180 (whole-second stepping) merged as `d4e8200`, and `LIVE_READING_GAP` and `_GRID_UNIT_COUNT_TOLERANCE` are gone from `src/`. What is left is part (c), the full 24-hour run of 86 400 one-second steps. Nothing runs it. The module docstring of `tests/unit/test_generated_runs.py` still calls it "A planned weekly job", and no workflow in `.github/workflows/` runs it. The brief's own note of 2026-11-21 says that at 86 400 steps it can run on every push instead.

**Part (c) built, 2026-12-08.** `tests/unit/test_generated_runs.py` gains a
second test, `test_a_generated_run_of_the_supported_length_keeps_what_must_hold`.
It draws runs whose actions, up to four, add up to 86 400 one-second steps,
the supported length, and holds each run to the first test's checks after
every action. Every pass of the suite runs two plans the test lists, then
three that Hypothesis draws. Its first draw is always the simplest plan, which
checks nothing, so two of the three can fail (§ "Blind review, 2026-12-08"
below). The first listed plan is the stiffest envelope corner at the input
ceiling, where every step needs 22 squarings. The second is sevoflurane at its
highest dial, with fresh gas at 0.5 L/min and ventilation and cardiac output at
their maximum, whose agent balance was the worst of any shipped agent's over
24 h. In one run on 2026-12-08, after the review's fixes, the five day-long
runs took 40 s together, and the first test's 100 plans took 15 s.

The step is one second rather than the 1 ms the build order named, because
#2180 made every run step in whole seconds.

The weekly `generated-runs` job in `.github/workflows/drift.yml` runs both
tests with `GENERATED_RUN_DRAWS_MULTIPLIER` set to 50, under the `exploring`
Hypothesis profile, with the date as the seed. Each week it draws 5 000 new
plans of up to 8 000 steps and 100 new plans of the supported length. It gives
each test 3 000 s, because `pyproject.toml`'s limit of 300 s per test stopped
both tests in a local run of the job's command on 2026-12-07. Run the job's way
on 2026-12-08, with the seed 20261208 and two workers, both tests passed, in
679 s and 629 s. Run again after the review's fixes, they passed in 915 s and
771 s.

**Replay, 2026-12-07: the weekly job's draws find a defect of `PL-81Q2`'s
kind.** A temporary copy of the test held the predicted state against the
50-digit solution to `run_rounding(0, ...)`, the allowance with the squarings
left out, as part (a)'s replay of `PL-81Q2` did for the canonical state. Run as
the weekly job runs it, with the seed 20261207, a plan the test lists failed
after one step at 14.7 times its allowance, and three other listed plans failed
too. With the listed plans turned off, the fifth drawn plan failed after 127
steps at 256 times its allowance. In part (a) the same kind of defect passed
the suite's 100 draws and was found only at 1 000.

**Blind review, 2026-12-08.** Both passes found that Hypothesis first tries
the simplest day-long plan: no agent, every flow and the dial at zero. Every
compartment then stays at zero for 24 h, and every check compares zero with
zero. With the count at 2, each pass of the suite ran only one day-long plan
that could fail. A script that listed the plans the test is given, without
running them, showed the simplest plan first under both Hypothesis profiles and
two seeds. `DAY_EXAMPLES` is now `1 + 2 * DRAWS_MULTIPLIER`, so each pass draws
two plans that can fail and each week draws 100.

Pass 2 also found that the day-long test held only the one-second route of
prediction, `predicted_states`, to the 50-digit solution. Past its first hour a
preview draws from `predicted_states_at` instead, which applies one propagator
over each gap between two chart columns. Both tests now also predict at the
columns of a chart with the fewest columns any chart has
(`CHART_COLUMN_BUDGET_PER_SERIES`), 579 s apart over a 24 h action. They hold
the last of those states to the 50-digit solution, within the summed
`propagator_rounding` of each gap's squarings. A copy of `predicted_states_at`
that reused the first gap's propagator for every gap failed the day-long test
on the sevoflurane plan, at 1.2e6 times this allowance, and no check before it
in that run failed. With the correct code, the largest ratio to this allowance
was 0.036 on the stiffest-corner plan, 0.0098 on the sevoflurane plan and 0.098
on a drawn desflurane plan of four actions. The first test took 21.3 s without
this comparison and 15.2 s with it, in single runs, so its cost is inside the
spread between runs.

**Docs checked, for part (c).** `docs/VERIFICATION.md`: four passages name
the generated runs, and two now say that the runs include the full 24 h and
that a weekly job draws more. `docs/maintainer.md`: the list of the drift
workflow's report-only checks now includes `generated-runs`. `docs/mutation-testing.md`:
its note on the 20-second test still holds, since the first test took 22 s.
`tests/hypothesis_profiles.py`: now names the one exception to the rule that
both profiles keep each test's number of draws. `docs/apparatus.md`,
`docs/ARCHITECTURE.md`, `README.md` and `CONTRIBUTING.md` name neither the
generated runs nor the drift workflow's jobs. After the review: the
module docstring's fifth check names both routes of prediction, and
`docs/VERIFICATION.md` § "Prediction agreement test" says that a preview past
its first hour uses the second route and which tests hold it.


**Audit, 2026-12-08.** `bin/docket verify --self PL-GJ1W` started at 06:38
UTC and was stopped by the session's two-hour limit at 08:38, inside the
mutation check's run of the branch's tests, so it gave no verdict
(`PL-1BC0`). The audit's own command, `tools/diff_mutation.py --verdict --base
origin/main`, ran to the end in a one-off GitHub Actions job on `ed7ca10f`
(run 48003871580, 1 h 56 min), and the job was removed in the closing commit.
It returned nothing caught, nothing uncaught and nothing undecided, because no
function that mutmut mutates changed. The comparison ran the 964 mutants that
the base version of `tests/unit/test_generated_runs.py` catches against the
branch's version, and all 964 were still caught. `make check` passed on
`fb3ad1d9` with 13,976 tests passed. The branch adds no suppression: no added
line holds `noqa`, `type: ignore`, a `pragma`, a skip or an expected failure.
