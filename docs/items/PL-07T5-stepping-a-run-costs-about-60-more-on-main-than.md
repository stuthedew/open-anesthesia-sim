---
id: PL-07T5
title: Stepping a run costs about 60% more on main than at v0.6.24 (six simulated hours of one-second steps in 1.84 s against 1.15 s, measured while cutting v0.7.0); core/'s changes since are mostly PL-LHCL's checked types, and which change costs the time is unmeasured
priority: P3
effort: M
status: ready
classes: perf
feature: floating-point-domain
touches: src/anesthesia_sim/core
deferred-from: v0.7.0 - filed after the freeze, not safety or science; no user sees a wrong value
added: 2026-12-10
payoff: a run steps as fast as it did before the checked types, or the cost is measured and accepted
---

**Problem.** Stepping a run costs about 60% more on `main` at `b9ca3128` than at v0.6.24. Six simulated hours of one-second steps in the default case took 1.18 s and 1.11 s on v0.6.24's tree, and 1.80 s and 1.88 s on `main`'s, run one after the other in the same container on 2026-12-10. A 24-hour run in the trajectory script took about 4.4 s on v0.6.24 and 7.7 s on `main`. Every value the two trees compute is identical (`/mnt/project-files/release-trajectory/v0.7.0-against-v0.6.24.txt`).

**Why it matters.** No user sees a wrong value, and a step takes well under a millisecond on either tree (about 50 against 85 microseconds). The cost is paid on every fast-forward, every long run and every test that steps a run, and it grows as more of `core/` takes checked types (`PL-LHCL` has slices 4e and 5 to go).

**Done when.** The step is profiled, the part of it the checked types add is named, and either it is reduced with no change to any computed value or the item records that it is accepted, with the measured cost per step.

Most of what changed in `core/` since v0.6.24 is `PL-LHCL`'s checked types (#2413 to #2420), with `PL-TLKY` (#2405, the agent balance's limit) and `PL-N7CP` (#2411, the chart window's search). Which change costs the time has not been measured.

**Generator check.** A one-off so far: the first measurement of step cost across a release. No earlier item records a step getting slower. The trajectory script that each release runs already prints each case's time, which is how this was seen.
