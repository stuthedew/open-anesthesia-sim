---
id: PL-1VWD
title: Three refusal messages in core/ spell vapour and litres the British way (liquid_agent.py's vapour-to-liquid ratio and liquid volume refusals, agent_simulation_validation.py's TotalsCompensation refusal), where PL-KXRB moves app/'s strings to US spelling
priority: P3
effort: S
status: ready
classes: defect, ux
feature: prose-quality
touches: src/anesthesia_sim/core/liquid_agent.py, src/anesthesia_sim/core/agent_simulation_validation.py, tests/unit/test_liquid_agent.py
deferred-from: v0.7.0 - filed 2026-11-28 after the freeze; not safety or science, and no user sees a wrong value from it, so it is deferred rather than holding the release
added: 2026-11-28
filed-pr: 2378
payoff: a user who reads a refusal from the model meets the same spelling as the rest of the interface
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
