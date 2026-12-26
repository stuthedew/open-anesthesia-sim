---
id: PL-Q370
title: Search the whole repository for implicit state machines and file the wrong states they can reach
priority: P2
effort: M
status: done
classes: housekeeping
feature: implicit-state-machines
touches: docs/items
added: 2026-12-26
closed: 2026-12-26
pr: 2458
payoff: the choice of which hidden state machines to make explicit starts from a list that was checked by running
verify: grep -qF '**Searched 2026-12-26, at commit' docs/items/PL-Q370-*.md
sweep: every implicit state machine in the simulator, the interface and the tooling, and files each wrong state that can be reached
---

**Problem.** Search the whole repository for implicit state machines and file the wrong states they can reach

**What counted as one.** Said, Quante and Koschke (MODELSWARD 2018, doi:10.5220/0006593501170128) call a variable a state variable when it keeps its value over several calls, the earlier value is used, and it influences a control decision. A state machine is implicit here when such variables hold its states and no single named state, table or type does.

**Searched 2026-12-26, at commit `3f332290` (v0.7.5).** A script listed every attribute that is written outside its constructor and read in a condition: 162 under `src/`, and 22 under `tools/`, `subprojects/docket/` and `.claude/hooks/`. Each was read and sorted into a machine or not one. Suspected wrong states were then tried by running the real code.

**What was found.** Twenty items, all under the feature `implicit-state-machines`. The most serious are `PL-0VY7` (a setting that climbs by itself), `PL-P9SG` (a corner drag that crashes the app or leaves a line across the chart), `PL-DV2W` (a preview that outlives its drag) and `PL-SZ8Y` (an agent change that fails part way). No wrong simulated value was found on any ordinary route.

**Which are worth making explicit.** The search recommends, in order: the setting slider with its box and its preview, the drags on the Area layout, the agent change as one replaced record, and the run's status as one named value where `app/dashboard_frame.py` now works it out in seven functions. The last has no defect behind it.

**Go-ahead.** Asked for "the state machine stuff worth doing (according to researched best practice)" (project owner, 2026-12-26). So the choice of which machines to rebuild is settled from published sources, not put to the owner. The design round that follows this search makes that choice and records it in the items of this feature.

**Not checked.** A Mac, touch, a screen reader and GitHub itself. Several small machines were only read.

**Where the full list is.** Every machine, with its states, transitions and tests, is in the project's shared folder as `implicit-state-machines.md`, beside the scripts that reproduce each fault.

**Generator check.** One-off: a search asked for by the project owner, not a fault with a cause.
