---
id: PL-PRHZ
title: The agent cost View's liquid caption names 20 °C but not 1 atm, though v0.7.0's Required scope entry 13 and its definition of done ask both of the View's captions to name the temperature and the pressure that the conversion from vapor uses
priority: P1
effort: S
status: done
classes: defect, safety
feature: schematic
milestone: v0.7.0
touches: src/anesthesia_sim/app/agent_cost.py, tests/unit/test_agent_cost.py, tests/unit/test_display_units.py, tests/integration/approved_interface_strings.json
added: 2026-12-10
closed: 2026-12-10
pr: 2428
payoff: every agent amount on the agent cost View names 20 °C and 1 atm, as v0.7.0's scope asks
tests: tests/unit/test_agent_cost.py::test_each_caption_says_what_its_unit_measures, tests/unit/test_display_units.py::test_every_agent_amount_unit_names_the_reference_condition
---

**Problem.** The agent cost View's liquid caption read "Liquid used by the vaporizer, at 20 °C." It named the temperature and not the pressure. `ROADMAP.md` § "v0.7.0 - the schematic", Required scope entry 13, says the View's two captions each name the temperature and the pressure, and the definition of done says every agent amount on the View names 20 °C and 1 atm. The check of v0.7.0's definition of done against the tree, run on 2026-12-10 before the cut, found the gap.

**Why it matters.** The liquid figure is converted from the vapor amount, and the conversion divides by the molar volume at 20 °C and 1 atm. So both values are part of how the figure was computed, and the label should name the condition the figure was computed at. `PL-HQPF`'s build left the pressure out on its own judgment, because a liquid's volume barely changes with pressure. No owner decision recorded that departure from the scope the owner ratified on 2026-11-10.

**Done when.** The liquid caption reads both values from `REFERENCE_CONDITION_LABEL`, and the tests assert "at 20 °C and 1 atm." on both captions.

**Fixed 2026-12-10.** `LIQUID_CAPTION` in `src/anesthesia_sim/app/agent_cost.py` now reads `REFERENCE_CONDITION_LABEL`, so it says "Liquid used by the vaporizer, at 20 °C and 1 atm." `test_each_caption_says_what_its_unit_measures` and `test_every_agent_amount_unit_names_the_reference_condition` assert the new text, and the approved on-screen wording list was rewritten for it. The change brings the caption to what the scope already asked for, so it changes no clinical meaning that the owner had not already chosen.

**Generator check.** A one-off: one caption departed from its scope line. The definition-of-done check is the mechanism that found it, and it runs before every milestone cut.
