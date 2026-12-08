---
id: PL-Z887
title: The propagator accepts an interval up to 86 400 s, but its floating-point error was measured only from 1 ms to 3600 s, so a propagator over a longer interval is accepted without a measured error
status: untriaged
feature: floating-point-domain
added: 2026-12-08
filed-pr: 2414
---

**Problem.** The propagator accepts an interval up to 86 400 s, but its floating-point error was measured only from 1 ms to 3600 s, so a propagator over a longer interval is accepted without a measured error

**Found 2026-12-08** by a generalist blind review of `PL-LHCL` step (e)
slice 1. That slice made `matrix_exponential` and `squarings_for` take a
`TimeStep`, which accepts 1 ms to 86 400 s. Before it, they accepted any
positive finite interval, so the slice narrowed the accepted range rather
than widening it. The comment on `SIMULATION_STEP_S` in
`core/simulation_step.py` says the propagator's floating-point error was
measured from 1e-3 s to 3600 s (`PL-X9KD`). The reviewer counted 18 squarings
for each shipped agent at 24 hours against 13 at one hour, and each squaring
can double the rounding the propagator carries.

**Exposure today, as read on 2026-12-08.** A run forms its propagator over
1 s. The preview forms one over 1 s steps for its exact first stretch, then
over the gap between two drawn chart columns (`predicted_states_at` in
`app/controller.py`'s preview), and over 1 s gaps between two columns where
a ratio leaves its domain. `PL-GJ1W` part (c) holds a day-long prediction at
columns 579 s apart to a 50-digit solution. No shipped path was found that
forms a propagator over more than 3600 s, but the column spacing's upper
bound was not traced.

**Two routes.** Measure the error from 3600 s to 86 400 s across the
settings envelope as `PL-X9KD` did, and state the measured range; or give the
propagator its own interval type with a 3600 s ceiling. The first keeps one
step type and is preferred if the measurement shows no growth past the
agent balance's squaring allowance (`PL-TLKY`).
