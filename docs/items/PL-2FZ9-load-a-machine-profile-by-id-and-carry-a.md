---
id: PL-2FZ9
title: Load a machine profile by id and carry a machine id through AgentUptakeSystem.for_agent, so a second profile in data/machines is reachable at all
priority: P2
effort: S
status: done
classes: feature
feature: machine-profile-framework
milestone: v0.7.0
touches: src/anesthesia_sim/core/parameters.py, src/anesthesia_sim/core/uptake_system.py, tests/unit/test_parameters.py, src/anesthesia_sim/data/machines/__init__.py, tests/unit/test_circuit.py, tests/unit/test_dashboard_frame.py, tests/unit/test_run_presentation.py, tests/unit/test_governing_equations.py, tests/integration/controller/test_controller_setup.py, docs/ARCHITECTURE.md, docs/machine-abstraction.md, docs/items/PL-4TWW-build-the-surface-that-selects-between-machine.md
added: 2026-09-20
closed: 2026-12-10
pr: 2424
payoff: a second machine profile dropped into data/machines is actually used by a run, instead of being ignored by the program and failing make check
tests: tests/unit/test_parameters.py::test_rejects_unknown_machine_id, tests/unit/test_parameters.py::test_rejects_machine_file_with_mismatched_id, tests/unit/test_parameters.py::test_every_reader_of_the_machine_files_goes_through_the_list_of_machines, tests/unit/test_parameters.py::test_a_second_machine_profile_loads_by_its_id_and_a_run_built_for_it_uses_it, tests/unit/test_parameters.py::test_every_packaged_machine_file_is_listed, tests/unit/test_parameters.py::test_a_run_can_be_built_for_every_agent_on_every_listed_machine
---

**Problem.** Load a machine profile by id and carry a machine id through AgentUptakeSystem.for_agent, so a second profile in data/machines is reachable at all

**Why it matters.** This is the keystone of the `machine-profile-framework`
group: planned-milestone item 40 (`ROADMAP.md` § "Items added later (items 30-46)") states the deliverable as
"a second profile dropped into `src/anesthesia_sim/data/machines/` should be
loadable, selectable in code, and refused where it is not admissible". Today
none of the three holds, and the failure is silent in the one direction that
matters and noisy in the one that does not.

**Measured, not inferred (2026-09-20, reproduced in this session).** A
throwaway `throwaway_probe_machine.json` was dropped into
`src/anesthesia_sim/data/machines/` - schema-valid, `schema_version: 2`,
`circuit_volume_l: 2.1`, `default_fresh_gas_flow_l_min: 1.0`, one source
entry, a `provenance_gap` - and then deleted. Three observations:

1. **The runtime ignored it completely.** `AgentUptakeSystem.for_agent(
   "sevoflurane")` still built a circuit at 6.0 L, and
   `load_reference_circle_system_parameters()` still returned the profile with
   `id='reference_circle_system'`, `circuit_volume_l=6.0`,
   `default_fresh_gas_flow_l_min=4.0`. There is no code path by which the
   second file could have been read.
2. **The unit suite did not notice.** `uv run pytest tests/unit -q` reported
   `1 failed, 1613 passed`, and the single failure was
   `tests/unit/test_doc_check.py::test_this_repository_is_clean` - which is
   `doc_check` expressed as a test, not the simulation noticing anything.
3. **`make check` failed, on provenance alone.** `uv run python -m
   tools.doc_check check` exited 1 with, verbatim:

   > `docs/MODEL.md: no provenance row for data/machines/throwaway_probe_machine.json circuit_volume_l = 2.1; every constant a clinician could read belongs in the table`

   and the matching line for `default_fresh_gas_flow_l_min = 1`. Two errors
   rather than the audit's four, because this probe declared
   `deliverable_fresh_gas_flow_range: null`; a profile declaring a range
   carries two more leaf numbers and so owes two more rows.
   `tools/doc_check.py:925-933` walks `_leaf_numbers` over every
   `data/**/*.json`, which is why the count tracks numbers rather than files.

So a second profile is invisible to the program and fatal to `make check` -
the exact inversion of what the framework is for.

**Where.** `src/anesthesia_sim/core/parameters.py:869`,
`load_reference_circle_system_parameters()`, hardcodes the one filename and
takes no argument. `src/anesthesia_sim/core/uptake_system.py:249` calls it
directly from `for_agent()`, whose signature
(`uptake_system.py:221`) is `for_agent(cls, agent_id: str)` - no machine
anywhere in it. The profile's own `id` and `display_name` are parsed into
`BreathingCircuitParameters` and read by nothing in `src/`.

**The pattern to mirror, verified.** Agents already do all of this, twenty
lines above the machine loader in the same file: `AGENT_DATA_FILENAMES` at
`core/parameters.py:828` maps id to filename; `load_agent_parameters(agent_id)`
at `:835` looks the filename up and refuses an unknown id at `:841-843` with
`unknown agent_id: ...; expected one of ...`; and `:848-851` cross-checks the
loaded `parameters.id` against the id it was asked for, raising
`{filename} declares id {...!r}, expected {...!r}`. That cross-check is the
half worth copying deliberately: the machine profile's `id` is parsed and never
compared to anything, so a profile whose `id` disagrees with its filename loads
silently today. With one shipped profile that cannot yet mislead anyone, which
is why this is framework work and not a defect - but it is a safety-critical
data path, and the identity of the machine a displayed circuit time constant
came from is exactly what `PL-WZVZ` (make an inter-machine difference
attributable to a named parameter) will need to be true.

**Why now rather than later.** The signature change is cheap while `for_agent`
has few callers and none passes a machine. Deferred, it reaches
`src/anesthesia_sim/app/controller.py:292` (`AgentUptakeSystem.for_agent(
agent_id)`), the `SimulationController(...)` construction at
`src/anesthesia_sim/app/main.py:32`, the branch-rebuild at
`controller.py:694`, and every consumer written between now and then. A default
argument - `for_agent(agent_id, machine_id="reference_circle_system")` - means
no call site changes on the day it lands.

**Done when.**

- `core/parameters.py` holds a `MACHINE_DATA_FILENAMES` mapping and
  `load_machine_parameters(machine_id)` beside `AGENT_DATA_FILENAMES` and
  `load_agent_parameters`, refusing an unknown id in the same words and with a
  `SimulationConfigurationError`.
- That loader cross-checks the loaded profile's `id` against the id it was
  asked for, mirroring `core/parameters.py:848-851`.
- `AgentUptakeSystem.for_agent` takes `machine_id` with
  `"reference_circle_system"` as its default, so no existing call site is
  edited, and passes it through instead of calling the fixed-filename loader.
- `load_reference_circle_system_parameters()` either delegates to the new
  loader or is retired in favour of it - one code path reads
  `data/machines/`, not two.
- `tests/unit/test_parameters.py` holds `test_rejects_unknown_machine_id` and a
  mismatched-id test mirroring `test_rejects_agent_file_with_mismatched_id`
  (`tests/unit/test_parameters.py:196`).

**Explicitly not in scope.** No second shipped profile - item 40 ships one, and
which machines exist is item 1's with no timeframe. No machine chooser or any
display surface (`PL-WZVZ`, held behind item 34's View contract). No extraction
of the delivery and removal rates from `core/governing_equations.py:355-360`
and `core/circuit.py:433-448`: that refactor costs the same with one profile or
ten, which is exactly why it waits. No displayed number changes.

**What would falsify this.** If a run turns out to name its machine through a
run-definition object rather than through `for_agent` - the shape
`docs/machine-abstraction.md` uses for a run's opening conditions - then the
keyword argument is the wrong seam and the registry should hang off that object
instead. The registry and the id cross-check survive either way; only the
`for_agent` signature is at risk. It would also be falsified if machines were
selected by filename rather than by id, but that contradicts the profile
already carrying an `id` field and the agent precedent beside it.

**Checked 2026-11-22** against `d4e8200`: still applies. `src/anesthesia_sim/core/parameters.py` has no `MACHINE_DATA_FILENAMES` and no `load_machine_parameters`. `load_reference_circle_system_parameters()` (line 1599) still reads one fixed file and takes no argument. `AgentUptakeSystem.for_agent(cls, agent_id: str)` (`core/uptake_system.py` line 296) still calls it directly. `src/anesthesia_sim/data/machines/` holds one profile. `for_agent` now has 12 callers under `src/` and 104 under `tests/`, so a default argument is still the way to avoid editing them. `core/run_definition.py` does not name a machine, so the condition the brief gives for choosing a different seam has not arisen.

**Built 2026-12-10.** `MACHINE_DATA_FILENAMES` and `load_machine_parameters(machine_id)` sit beside the agent list and loader in `core/parameters.py`, and refuse an unknown id and a file declaring another id in the agent loader's words. `load_reference_circle_system_parameters()` is kept and now delegates, the way `load_sevoflurane_parameters()` delegates to `load_agent_parameters`. Retiring it would have edited about 25 test call sites, several under `tests/reference/`, for no change in behaviour. `AgentUptakeSystem.for_agent(agent_id, machine_id="reference_circle_system")` passes the id through, so no call site changed. The default is written as a literal id, as `default()` writes `"sevoflurane"`. A default that names no listed machine fails every run at once with `unknown machine_id`, so it cannot drift silently. Three tests that handed `for_agent()` an edited profile by replacing its loader now replace `load_machine_parameters`, because the controller still names no machine. `test_a_second_machine_profile_loads_by_its_id_and_a_run_built_for_it_uses_it` is the 2026-09-20 probe as a test: a second file at 2.1 L and 1.0 L/min, listed beside the shipped one, builds a run whose circuit time constant is 126 s, while a run that names no machine stays at 90 s. No displayed number changes.

Documentation checked against the change: `docs/ARCHITECTURE.md` (§ "Data files", the startup data-flow diagram, § "Where new code belongs"), `docs/machine-abstraction.md` (Question 1 and Question 4), `docs/INTERFACE.md` (the developer notes on the circuit volume, the machine's flow range and the washout figures), `docs/PARAMETERS.md` (the vaporizer-maximum and machine-file notes), `docs/VERIFICATION.md` (the dial paragraph), `ROADMAP.md` (the Gate 4 deferral of `PL-WZVZ` and `PL-B4P7`), `src/anesthesia_sim/core/circuit.py`, `src/anesthesia_sim/data/machines/__init__.py` and `tests/reference/test_coupled_dynamics.py`'s list of loaders. `docs/ARCHITECTURE.md` gained the id refusal in its list of what the loader rejects and the new list in § "Where new code belongs". `docs/machine-abstraction.md` and the data package's docstring were reworded. The rest still hold: they describe the shipped profile, which every caller in `src/` still gets.

**Blind review, 2026-12-10, two passes.** Pass 2 found that `test_every_run_simulates_the_shipped_reference_adult` in `tests/integration/controller/test_controller_setup.py` pins `for_agent`'s parameters to `agent_id` alone, so the new `machine_id` broke it. The assertion now names both, and its docstring says that a machine id names a packaged apparatus profile and carries nothing about a patient, so `docs/VERIFICATION.md`'s hazard row on a real patient's data still holds. Both passes found that nothing checked every listed profile. Two tests in `tests/unit/test_parameters.py` now check that every packaged machine file is listed and that a run opens for each agent on each listed machine. The fastest-process search in `tests/unit/test_governing_equations.py` now runs on each listed machine, so a second profile with a smaller circuit fails it until `docs/MODEL.md` and `docs/VERIFICATION.md` restate the fastest time constant. Both passes also found that a run's machine would not survive a rebuild once a run can open on another machine. No caller names a machine yet, so this is recorded in `PL-4TWW` (the machine chooser) as part of its Done when.
