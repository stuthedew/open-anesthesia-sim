---
id: PL-0DRD
title: RunFrame.agent_id and HoverReading.quantity in the chart frame are read only by tests
priority: P3
effort: S
status: done
classes: refactor
feature: unit-test-review
milestone: v0.7.0
touches: src/anesthesia_sim/app/chart_frame.py, tests/unit/test_chart_frame.py, tests/integration/simulation_view/test_simulation_view_run_values.py, tests/integration/simulation_view/test_simulation_view_held_window.py
deferred-from: v0.7.0 - present at the freeze, not safety or science, and no learner sees a wrong value from it; the release waits on the owner test drive and two live safety entries, so it is deferred rather than holding the release (triage 2026-11-27)
added: 2026-11-23
closed: 2026-12-07
pr: 2403
filed-pr: 2306
payoff: the chart frame carries only what the view draws, so its tests check what a learner sees
tests: tests/unit/test_chart_frame.py::test_two_compartments_within_one_hover_radius_answer_under_their_own_names, tests/unit/test_chart_frame.py::test_every_compartment_of_one_run_answers_at_one_instant, tests/integration/simulation_view/test_simulation_view_run_values.py::test_a_panel_that_refuses_the_first_frame_after_an_agent_change_keeps_that_frame, tests/integration/simulation_view/test_simulation_view_held_window.py::test_an_agent_change_while_held_follows_the_new_case
---

**Problem.** `RunFrame.agent_id` and `HoverReading.quantity` in `src/anesthesia_sim/app/chart_frame.py` are read by no code in `src/`. Tests read them: `frame.runs[0].agent_id` in `tests/integration/simulation_view/test_simulation_view_run_values.py` and `tests/integration/simulation_view/test_simulation_view_held_window.py`, and `reading.quantity` in `tests/unit/test_chart_frame.py`. A field kept only for a test makes the frame larger than what the view draws from it, and the test then checks a value no reader shows.

`PL-PZSF` found it on 2026-11-23 and kept both, since removing them needs the tests changed first.

`HoverReading.quantity`'s docstring says it is stored on each reading so that a hover never leaves the reader to infer which trace a value is on (`PL-0RZ0`). So before removing it, check how the hover box names each value's trace today, and whether that label should be read from this field.

**What to do.** Make each test check what a reader sees instead, such as the run's agent display name or the hover text, then remove the two fields. If a test needs a field to tell two runs or two quantities apart, keep that field and say why in a comment.

**Why it matters.** A field that only tests read lets those tests pass on a value that no reader sees, while what the view actually draws goes unchecked by them.

**Reproduced 2026-11-27.** On `main` at `f653c1eb`, no module under `src/` reads either field. The hover box names each value's trace from the compartment that `format_compared_trace_hover` receives with each point, not from `HoverReading.quantity`, so removing the field does not take the trace's name off the hover. The test paths above were corrected the same day: both integration tests now sit under `tests/integration/simulation_view/`.

**Done when.** Neither field is in `src/anesthesia_sim/app/chart_frame.py`, and each test that read one checks what a reader sees instead, such as the run's agent name or the hover text. Where a test needs a field to tell two runs or two quantities apart, that field stays, with a comment saying which test needs it.

**Generator check.** One-off. A field outlived its last reader, and `PL-PZSF` found it while sorting the mutation survivors of `PL-00Y5`. The fact it concerns is which fields the view draws from the frame, and no head states it.

**Checked 2026-11-28.** Not reclassified by `PL-W0WC`. It stays `refactor`: its subject is two fields that no code in `src/` reads. The tests that read them check a value no user sees, but the brief does not name a displayed value that no other test checks, so it is not a known gap in expected test coverage.

**Done 2026-12-07.** Both fields are gone from `src/anesthesia_sim/app/chart_frame.py`, and no test needed one to tell two runs or two quantities apart. The two integration tests that read `frame.runs[0].agent_id` now read `agent_display_name`, the name the hover prints, against the literal "Desflurane". The two hover tests that read `reading.quantity` now read the compartment and run from the hover's own text: the contention test compares the label of each line, such as "Muscle · Run 1", and the instant test compares the instants and keeps its check of the three printed lines. `HoverReading`'s docstring now says that the box's text names the compartment beside each value, so a later reader does not re-add the field for the reason `PL-0RZ0` gave. Documents checked: `docs/INTERFACE.md` (its `agent_id` mention is the snapshot's, which keeps the field), `docs/ARCHITECTURE.md` and `docs/MODEL.md` name neither field.
