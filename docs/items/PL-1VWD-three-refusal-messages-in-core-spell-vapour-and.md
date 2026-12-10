---
id: PL-1VWD
title: Three refusal messages in core/ spell vapour and litres the British way (liquid_agent.py's vapour-to-liquid ratio and liquid volume refusals, agent_simulation_validation.py's TotalsCompensation refusal), where PL-KXRB moves app/'s strings to US spelling
priority: P3
effort: S
status: done
classes: defect, ux
feature: prose-quality
milestone: v0.7.0
touches: src/anesthesia_sim/core/liquid_agent.py, src/anesthesia_sim/core/agent_simulation_validation.py, tests/unit/test_liquid_agent.py, tests/unit/test_parameters.py, tests/unit/test_agent_simulation_validation.py
deferred-from: v0.7.0 - filed 2026-11-28 after the freeze; not safety or science, and no user sees a wrong value from it, so it is deferred rather than holding the release
added: 2026-11-28
closed: 2026-11-28
pr: 2382
filed-pr: 2378
payoff: a user who reads a refusal from the model meets the same spelling as the rest of the interface
tests: tests/unit/test_liquid_agent.py::test_the_ratio_refuses_inputs_whose_ratio_is_not_a_positive_finite_number, tests/unit/test_liquid_agent.py::test_liquid_volume_refuses_a_result_that_overflows, tests/unit/test_agent_simulation_validation.py::test_terms_not_built_as_a_totals_compensation_are_refused_by_name
---

**Problem.** Three refusal messages in core/ spell vapour and litres the British way (liquid_agent.py's vapour-to-liquid ratio and liquid volume refusals, agent_simulation_validation.py's TotalsCompensation refusal), where PL-KXRB moves app/'s strings to US spelling

**Found 2026-11-28 by `PL-KXRB`**, whose scope is the strings in
`src/anesthesia_sim/app/`. A search of the string literals under
`src/anesthesia_sim/core/` that are not docstrings found three messages with a
British form:

1. `vapour_volume_per_liquid_volume`'s refusal in
   `src/anesthesia_sim/core/liquid_agent.py`: "... give a vapour-to-liquid
   ratio of ...".
2. `liquid_volume_ml`'s refusal in the same file: "... L of vapour at ... mL of
   vapour per mL of liquid gives a liquid volume that is not finite".
3. The `TotalsCompensation` refusal in
   `src/anesthesia_sim/core/agent_simulation_validation.py`: "... which checks
   that each is a finite number of litres".

**Reproduced 2026-11-28** on `1f2f74a9` by that search. Code names such as
`vapour_volume_l` are identifiers and are outside this item.

**Why it matters.** A refusal message can reach a user in the failure log or a
halt's details, and the interface around it now uses US spelling. Mixed
spelling makes the text look unedited.

**Done when.** The three messages say vapor and liters, and any test that
compares a whole message changes with it, such as the two in
`tests/unit/test_liquid_agent.py`. No identifier changes.

**Generator check.** Not a generator: the remainder of `PL-KXRB`'s spelling
change, in the one package its brief did not name. It is filed rather than
fixed in place because `core/` is on the list of paths where a defect is always
filed.

**Done 2026-11-28.** The three messages now say "vapor-to-liquid ratio",
"L of vapor at ... mL of vapor per mL of liquid" and "a finite number of
liters". The two tests in `tests/unit/test_liquid_agent.py` that compare a
whole message, and the partial match in `tests/unit/test_parameters.py`,
change with them. The `TotalsCompensation` refusal had only a partial match,
in `tests/unit/test_stored_states.py`, so a new test in
`tests/unit/test_agent_simulation_validation.py` compares its whole message.
No identifier changes. Files checked for a quotation of the old wording:
`docs/MODEL.md`, `docs/INTERFACE.md`, `docs/VERIFICATION.md`,
`docs/PARAMETERS.md`, `README.md`, and every file under `src/` and `tests/`.
None quotes it.

