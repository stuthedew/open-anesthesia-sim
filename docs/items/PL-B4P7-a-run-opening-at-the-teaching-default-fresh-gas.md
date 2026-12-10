---
id: PL-B4P7
title: A run opening at the teaching-default fresh gas flow records nothing saying so, so once a second machine profile can reach a run nothing can label that flow as the project's teaching choice rather than the machine's
priority: P3
effort: M
status: blocked
classes: safety, anticipated, ux
feature: machine-profile-framework
touches: src/anesthesia_sim/core/uptake_system.py, src/anesthesia_sim/app/controller.py, src/anesthesia_sim/core/circuit.py
blocked-by: PL-2FZ9, PL-TBMK
deferred-from: v0.7.0 - deferred to Gate 4 on beat 3's terms (PL-LF0P, following PL-DB64's disposition for the same holding condition): waits on PL-2FZ9 and through it on a second machine profile reaching a run, which no release schedules; safety, but not live at 0947408 - one machine profile, so no run can open at another machine's flow
added: 2026-09-27
---

**Problem.** A run opening at the teaching-default fresh gas flow records nothing saying so, so once a second machine profile can reach a run nothing can label that flow as the project's teaching choice rather than the machine's

**Found by PL-QW19's review, 2026-09-27; not live yet.** Since `PL-QW19` a
machine profile may state no startup fresh gas flow, and
`AgentUptakeSystem.for_agent()` then opens the run at
`TEACHING_DEFAULT_FRESH_GAS_FLOW_L_MIN` (`core/circuit.py`). Nothing records
which happened: the circuit holds a flow, not where it came from. Today the one
shipped profile states its 4.0 L/min, so the question cannot arise. Once
`PL-2FZ9` (load a machine profile by id) lets a silent profile reach a run, a
machine-parameter display such as `PL-WZVZ`'s could not tell "this machine's
flow" from "the project's teaching choice", and a user could read 4 L/min as
a property of, or a recommendation for, the selected machine.

**Three places to settle together, when it goes live.**

- `for_agent()` should carry the flow's origin (stated by the profile, or the
  teaching default) where a display can read it.
- `SimulationController._build_state`'s docstring
  (`src/anesthesia_sim/app/controller.py`) says a `None` override "leaves that
  data-file value in place". With a silent profile it leaves the teaching
  default, which is not a data-file value of that profile.
- A silent profile whose declared deliverable range excludes the teaching
  default is refused by `BreathingCircuit` as "fresh_gas_flow_l_min of 4.0 is
  outside what this machine can deliver", which never says the 4.0 was the
  fallback. `PL-QW19`'s brief asked for that refusal in the circuit's own words,
  so this is about what the message says, not whether it refuses.

**Also worth weighing then.** The teaching default's rationale is a 90 s circuit
time constant at the reference profile's 6.0 L. At a smaller assembled volume
the same flow opens a shorter lag, about 50 s at the 3.3 L the survey records
for a Perseus A500 with its patient circuit (`docs/machine-survey.md` § "(a1)").

**Why it matters.** Once a silent profile can reach a run, a machine-parameter
display could show the teaching default as the selected machine's own flow or as
a recommendation for it: the correct number with the wrong provenance, which the
safety-critical standard counts as a safety failure. `PL-2FZ9` made a second
profile reachable by a run on 2026-12-10, and no caller in `src/` names one
yet. The item is still blocked on `PL-TBMK`, which writes the second profile,
and is classed `anticipated` so it waits at that item's band.

**Checked 2026-10-25 (`PL-F2NX`, Gate 3's staleness sweep): still true, and `PL-TBMK` is added to `blocked-by`.** The one shipped profile still states 4.0 L/min, and `AgentUptakeSystem.for_agent` still records nothing about where a flow came from. Loading a profile by id (`PL-2FZ9`) does not make the hazard live by itself. A run also needs a profile that states no flow, and `PL-TBMK` writes the second profile, which is the one likely to state none, since no manufacturer publishes a startup flow (`PL-QW19`). With `PL-2FZ9` alone in `blocked-by`, closing it would have shown this `safety` item as ready while nothing could reach the hazard, the false ready `PL-0H5D` recorded for `PL-WZVZ`. Its band moves from `P2` to `P3` with the new blocker, because an `anticipated` safety item waits at its blocker's band, and `PL-TBMK` is `P3`, as `PL-WZVZ` already is for the same blocker. The deferral to Gate 4 still holds.

**Checked 2026-11-22** against `d4e8200`: still applies, and still blocked. `AgentUptakeSystem.for_agent` in `src/anesthesia_sim/core/uptake_system.py` still chooses `TEACHING_DEFAULT_FRESH_GAS_FLOW_L_MIN` when the profile states no flow, and it records nothing about which value it used. The docstring of `SimulationController._build_state` in `src/anesthesia_sim/app/controller.py` still says a `None` leaves the data-file value in place. The one shipped profile still states 4.0 L/min. `PL-2FZ9` is ready but not done, and `PL-TBMK` is still blocked.
