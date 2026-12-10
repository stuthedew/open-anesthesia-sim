---
id: PL-QYFQ
title: No end-to-end test takes all six of the compartment schematic's drawn amounts against an oracle independent of core/: the one test that runs patient inputs to the drawn labels checks only the circuit's amount, so a v0.7.0 definition-of-done line holds only in part
priority: P1
effort: S
status: done
classes: defect
feature: schematic
milestone: v0.7.0
touches: tests/integration/test_compartment_schematic_view.py
added: 2026-12-10
closed: 2026-12-10
pr: 2428
payoff: a fault between the snapshot and any painted amount in the schematic fails a test
tests: tests/integration/test_compartment_schematic_view.py::test_patient_inputs_reach_every_drawn_amount_through_the_model
---

**Problem.** v0.7.0's definition of done asks for an end-to-end test that runs patient inputs through the model to the schematic's drawn labels and compares each amount at stated instants with an oracle independent of `core/`. The only such test, `test_patient_inputs_reach_the_drawn_circuit_label_through_the_model`, checks the circuit's amount alone, at 30 s with no ventilation. `tests/reference/test_compartment_amounts_against_oracles.py` checks all six amounts against the coupled oracle, but it stops at the snapshot and never reaches a drawn label. The check of the definition of done on 2026-12-10, before the cut, found the gap.

**Why it matters.** A fault between the snapshot and the painted label in any container but the circuit, such as a wrong amount paired with a container, would pass both tests. The schematic's amounts are clinical values on screen.

**Done when.** One test runs the reference adult at the coupled oracle's operating point to 60 s and 600 s, and asserts each of the six painted amounts against the oracle's fraction times the compartment's capacity, written to two significant figures by the test's own formatter.

**Fixed 2026-12-10.** `test_patient_inputs_reach_every_drawn_amount_through_the_model` in `tests/integration/test_compartment_schematic_view.py` does this for sevoflurane, with the oracle's states transcribed from `PINNED_REFERENCE_STATES` in `tests/reference/test_coupled_dynamics.py`. It compares the strings the canvas reports it paints (`SchematicCanvas.painted_strings`). The first draft compared the reading record instead, and the second blind review pass found that its second assertion repeated the first. Drawing the fat amount 2% high in `container_readings` fails both cases ("Fat at 60 s", "Fat at 600 s"), and the circuit-only test still passes under that fault. The closest expected amount to a rounding boundary is 8.149 mL against a boundary at 8.15 mL, about 1e-4 of the amount, and the model matches the oracle to about 1e-9, so the test does not depend on a rounding accident.

**Generator check.** A one-off: the end-to-end test was built for one container when the definition of done asked for every amount.
