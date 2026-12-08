---
id: PL-8HHR
title: predicted_states_at forms each propagator over gap_s * SIMULATION_STEP_S, a gap already in seconds multiplied by the step in seconds, which is right only while the step is 1 s
status: untriaged
feature: floating-point-domain
added: 2026-12-08
filed-pr: 2414
---

**Problem.** predicted_states_at forms each propagator over gap_s * SIMULATION_STEP_S, a gap already in seconds multiplied by the step in seconds, which is right only while the step is 1 s

**Found 2026-12-08** by a blind review of `PL-LHCL` step (e) slice 1. In
`predicted_states_at` (`src/anesthesia_sim/core/prediction.py`), `gap_s` is
the difference of two `CaseInstant`s, so it is already a time in seconds. The
propagator is formed over `TimeStep(gap_s * SIMULATION_STEP_S)`, which
multiplies it by the step length in seconds again. The result is the right
interval only because `SIMULATION_STEP_S` is 1. The line was there before
slice 1; slice 1 only wrapped it in `TimeStep`. No displayed value is wrong
today.

**Fix.** Form the propagator over `TimeStep(gap_s)`. A test that fails first
needs a step other than 1 s, which the whole-second design does not allow, so
the fix can be checked by reading alone, or by a test that patches
`SIMULATION_STEP_S`.
