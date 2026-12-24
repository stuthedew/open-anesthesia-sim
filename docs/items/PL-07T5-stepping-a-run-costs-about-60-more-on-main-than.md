---
id: PL-07T5
title: Stepping a run costs about 60% more on main than at v0.6.24 (six simulated hours of one-second steps in 1.84 s against 1.15 s, measured while cutting v0.7.0); core/'s changes since are mostly PL-LHCL's checked types, and which change costs the time is unmeasured
priority: P3
effort: M
status: done
classes: perf
feature: floating-point-domain
milestone: v0.7.4
touches: src/anesthesia_sim/core
deferred-from: v0.7.0 - filed after the freeze, not safety or science; no user sees a wrong value
added: 2026-12-10
closed: 2026-12-24
pr: 2446
payoff: a run steps as fast as it did before the checked types, or the cost is measured and accepted
---

**Problem.** Stepping a run costs about 60% more on `main` at `b9ca3128` than at v0.6.24. Six simulated hours of one-second steps in the default case took 1.18 s and 1.11 s on v0.6.24's tree, and 1.80 s and 1.88 s on `main`'s, run one after the other in the same container on 2026-12-10. A 24-hour run in the trajectory script took about 4.4 s on v0.6.24 and 7.7 s on `main`. Every value the two trees compute is identical (`/mnt/project-files/release-trajectory/v0.7.0-against-v0.6.24.txt`).

**Why it matters.** No user sees a wrong value, and a step takes well under a millisecond on either tree (about 50 against 85 microseconds). The cost is paid on every fast-forward, every long run and every test that steps a run, and it grows as more of `core/` takes checked types (`PL-LHCL` has slices 4e and 5 to go).

**Done when.** The step is profiled, the part of it the checked types add is named, and either it is reduced with no change to any computed value or the item records that it is accepted, with the measured cost per step.

Most of what changed in `core/` since v0.6.24 is `PL-LHCL`'s checked types (#2413 to #2420), with `PL-TLKY` (#2405, the agent balance's limit) and `PL-N7CP` (#2411, the chart window's search). Which change costs the time has not been measured.

**Generator check.** A one-off so far: the first measurement of step cost across a release. No earlier item records a step getting slower. The trajectory script that each release runs already prints each case's time, which is how this was seen.

## Measured and decided

**Measured and accepted 2026-12-24.** The step costs 120.6 us against 68.3 us
at v0.6.24, and 71% of what it gained is the checked types that `PL-LHCL`
added, each checking a value where it is formed. The cost is accepted. The
measurement, the decomposition by module and the one reduction that keeps every
check are below.

**The regression reproduces.** In a project container with four cores, six
simulated hours of whole-second steps in the default sevoflurane case took
2.446, 2.457 and 2.482 s on `main` at `d742731b`, and 1.457, 1.415 and 1.460 s
on v0.6.24's tree, run one after the other through the same interpreter. One
step costs 120.6 us against 68.3 us, the best of five runs of 400 steps each
under `timeit`. The scripts are in `/tmp` and are not kept; each is listed in
"How it was measured" below.

**Where the time goes.** `cProfile` over 3,600 steps, with each function's own
time summed by the module it is in:

| Module | On `main` | On v0.6.24 | Growth |
| --- | --- | --- | --- |
| `core/agent_amount.py` | 0.258 s | not a module yet | +0.258 s |
| `builtins`, mostly `isinstance` and `float.__new__` | 0.446 s | 0.263 s | +0.183 s |
| `core/numerical_envelope.py` | 0.175 s | 0.034 s | +0.141 s |
| `core/agent_capacity.py` | 0.128 s | not a module yet | +0.128 s |
| `core/checked_number.py` | 0.225 s | 0.117 s | +0.108 s |
| `core/agent_simulation_validation.py` | 0.194 s | 0.112 s | +0.082 s |
| `core/tissue.py` | 0.192 s | 0.129 s | +0.063 s |
| `core/validation.py` | 0.142 s | 0.085 s | +0.057 s |
| `core/concentration.py` | 0.160 s | 0.108 s | +0.052 s |
| Everything else | 1.044 s | 0.791 s | +0.253 s |
| Whole step | 2.964 s | 1.739 s | +1.225 s |

A step makes 1,406 function calls on `main` and 682 at v0.6.24. The five
modules that hold the checked types and their checks, with the built-in calls
they make, are 0.875 s of the 1.225 s of growth, or 71% of it.

**The constructors did not get slower; a step builds more of them.**
`Fraction(0.5, name="a plain name")` costs 0.96 us on `main` and 0.97 us at
v0.6.24. A step now builds about 21 `Fraction`s, 17 `AgentAmount`s and 25
`AgentCapacity`s, against about 18 checked values of any kind at v0.6.24. At
roughly 0.95 us each, the 45 extra constructions are about 43 us of the 52 us
the step gained. So the regression is `PL-LHCL`'s checked types doing what they
were built to do: each of those values is now checked where it is formed,
through `require_not_another_quantity`, `require_a_number` and its own range
check.

**Why the step reads its state three times.** Reading the whole case state out
of the compartments costs 13.2 us on `main` against 1.3 us at v0.6.24, because
each of the nine entries is now built as a checked value. `SimulationState.step`
reads it twice: `_require_the_state_it_stopped_at` compares it with the state
the run recorded when it last stopped, and `_note_resting_state` records it
again for the next step to compare against. `AgentUptakeSystem._advance_step`
reads it a third time to propagate it. The first two are the check that catches
a write to a compartment between steps, and a cache or a change counter in
place of the comparison would be evaded by exactly the write the comparison
exists to catch. So the two reads stay, at 26.4 us of the step.

**Accepted, at 120.6 us a step.** No reduction is taken. Removing a
construction means removing a check, with the one exception below, and
`CLAUDE.md`'s safety-critical standard puts correctness and auditability above
speed on this path. At 120.6 us a step, a 24-hour case fast-forwards in about
10.4 s and six hours in 2.6 s, which no interface in this milestone waits on.

**The one reduction that keeps every check, measured at about 6%.** A tissue
group's capacity is its volume times its tissue:gas coefficient, and a group's
capacity is built 15 times a step although neither input changes within a step.
The tuple of tissue groups is built nine times a step from the same three
fields. Caching both, so each is formed once and again whenever an input is
written, brought six simulated hours from 2.446 s to 2.284 s, a measured 6.4%.
It is not taken here: it stores a value derived from two others beside them in a
guarded compartment, and no check would catch the stored copy going stale. It
is recorded in `PL-18MM` for a session that wants it with a test that the
stored capacity and its inputs cannot disagree.

**How it was measured.** Three throwaway scripts, each importing one tree's
`src` directly: a timer over 21,600 whole-second steps, a `cProfile` run over
3,600 steps summed by module, and a `timeit` of `case_state`, a tissue group's
fraction and capacity, and a whole step. v0.6.24 was read in a `git worktree` at
its tag. The release's own trajectory comparison
(`/mnt/project-files/release-trajectory/v0.7.0-against-v0.6.24.txt`) already
shows the two trees compute identical values.

**Documents checked before closing.** `docs/MODEL.md` and `docs/VERIFICATION.md`
state no timing, and `docs/PARAMETERS.md` and `docs/INTERFACE.md` neither.
`README.md` claims no speed. Nothing in the tree records a step's cost, so this
item is its record.
