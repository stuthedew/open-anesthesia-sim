---
paths:
  - "/src/anesthesia_sim/core/run_definition.py"
  - "/src/anesthesia_sim/core/simulation.py"
  - "/src/anesthesia_sim/core/stored_states.py"
  - "/src/anesthesia_sim/core/prediction.py"
  - "/src/anesthesia_sim/app/controller.py"
  - "/src/anesthesia_sim/app/run_series.py"
  - "/src/anesthesia_sim/app/chart_frame.py"
---

# Each second of a run has one stored state, and every reader takes it from the run's record

A run takes one step per second, and each step appends the state it wrote to
the run's record, `SimulationState.stored_states`
(`src/anesthesia_sim/core/stored_states.py`). The owner chose this design over
two others (project owner, 2026-11-21, ratified, over one rule at tenths of a
second and over keeping a run as its settings with every state computed from
them, `PL-7CY5`), because states computed by more than one route agreed only to
rounding.

## Read a reached second's state from the record

Code that shows a state, tests a mark against one or opens a branch from one
calls `stored_states.state_at(CaseInstant(second))`. Copy the controller's
readers in `src/anesthesia_sim/app/controller.py`: `snapshot()`,
`drawn_window`, `_step_ending_here` and `_open_at`.

The step is the only code that computes the state of a reached second.
`tools/import_boundary_check.py` keeps every other module under `app/` from
importing what steps the model (`PL-CD5H`), so the controller's own code is
left to you. A second reader there reads the record again and not a
compartment, because a fraction read back from a compartment can differ in the
last bit from the one the step wrote (`PL-MH9J`).

## Draw and show whole seconds only

The record holds no state between two seconds. A value between two stored
seconds would be a second route to a displayed number, so nothing interpolates
one. A chart point, a readout and a mark each fall on a whole second.

## Keep states in the record and nowhere else

A reader takes the states it needs from the record each time it runs, and keeps
no list of its own between calls. A branch holds its own record, which starts
as a copy of its parent's up to the fork (`StoredStates.through`).

Code that places a system at a stored state also passes the compensation terms
stored beside that state (`TotalsCompensation`, `AgentUptakeSystem.resume_at`).
A branch then continues its parent's totals bit for bit.

## The preview is the one computed state

`preview_window` shows what the run would do past the second it has reached, so
the record holds no state for it. `src/anesthesia_sim/core/prediction.py`
computes the states from the one stored at the reach, and they go only into the
window that the chart draws.

## `RecordedQuantity` and `RecordedSeries` name a trace

A `RecordedSeries` (`src/anesthesia_sim/app/run_series.py`) binds a trace to one
pair of substance and quantity, so that a value cannot be drawn under another
agent's name (`PL-2FM6`).

## A window with more seconds than columns

`drawn_seconds` and `extreme_seconds` in
`src/anesthesia_sim/app/chart_time_base.py` choose the seconds that the chart
draws. Read their docstrings before you change which points are drawn
(`PL-BLZJ`).
