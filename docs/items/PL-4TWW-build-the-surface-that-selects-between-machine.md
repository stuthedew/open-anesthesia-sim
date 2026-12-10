---
id: PL-4TWW
title: Build the surface that selects between machine profiles, which planned-milestone item 40 deliberately omits and item 1 does not schedule
priority: P3
effort: M
status: blocked
classes: ux, anticipated
feature: machine-profile-framework
touches: src/anesthesia_sim/app
blocked-by: PL-TH35, PL-R1WQ, PL-TBMK
added: 2026-09-21
payoff: makes the machine a thing a user can choose, which is what turns PL-WZVZ's attribution requirement from a table nobody reaches into the explanation beside the choice
---

**Problem.** Build the surface that selects between machine profiles, which planned-milestone item 40 deliberately omits and item 1 does not schedule

**Why it matters.** `PL-WZVZ`'s `Done when.` opens with "selecting between
machines shows the parameters that differ", and nothing in the project builds a
selection surface. Planned-milestone item 40 is explicit that it ships a second
profile loadable and **selectable in code**, "with no chooser and no displayed
value changing", and planned-milestone item 1 keeps the interlock baseline. So
the chooser is wanted, named in another item's done condition, and scheduled
nowhere.

**Filed so the condition is in a field rather than in prose** (`PL-0H5D`).
`PL-WZVZ` recorded only its display-surface blockers, so closing those in v0.6.0
would have reported it promotable while this was still missing.

**What blocks it, and note the first two are the same two `PL-WZVZ` carries.**
This is itself a new display surface, so planned-milestone item 34's standing
rule reaches it: `PL-TH35` (the View contract) and `PL-R1WQ` (the view
registry). And `PL-TBMK`, because a chooser over one profile is a control with
one option — the surface is only meaningful once there is a second machine.

**The attribution requirement travels with it.** Whatever this surface is, it is
where `PL-WZVZ`'s rule lands: a machine is never presented as a trade name
alone, and the parameters that differ, their units and their sources are shown
beside the choice. Build them together rather than building the chooser and
filing the explanation.

**`anticipated`** because no machine is selectable today, so no trade name is
displayed and nothing is being misattributed.

**Done when.** A user can choose between the machine profiles the build
carries; the choice names the parameters that differ rather than only the
machines; and the surface states once that these are the parameters the model
uses, not the whole difference between the machines.

**Checked 2026-11-22** against `d4e8200`: still applies, and still blocked. `PL-TH35` and `PL-R1WQ` are done, but `PL-TBMK` (a second machine profile) is open and blocked. `src/anesthesia_sim/data/machines/` still holds only `reference_circle_system.json`, and nothing under `src/` selects between machine profiles.

**Found 2026-12-10 by the review of `PL-2FZ9`, which made a machine selectable in code: a run's machine must survive every rebuild.** `AgentUptakeSystem.for_agent(agent_id, machine_id)` defaults the machine to the reference circle system, and the system it returns keeps no record of which machine it was built for. `SimulationController._build_state` in `src/anesthesia_sim/app/controller.py` calls `for_agent(agent_id)` with no machine. It runs at construction and on an agent change, and a branch or a preview is built as a new controller, so it runs there too. `_disagreements_with` compares the equation settings, which carry the circuit volume and flow but neither the machine nor its deliverable flow range. So once a run can open on another machine, a rebuild would fall back to the reference profile and keep the carried-over volume and flow, which look plausible. It would drop the chosen machine's flow range, accept flows that machine cannot set, and no check would fire. The chooser therefore also makes the controller hold the run's machine id, pass it to every build, record it where `PL-WZVZ` can read it, and compare it in `_disagreements_with`. Done when, added: an agent change, a Reset, a branch and a preview each keep the machine the run was opened on, and a test changes each of them on a second profile and finds that profile's flow range still in force.
