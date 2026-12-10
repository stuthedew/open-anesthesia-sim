---
id: PL-W735
title: Docstrings and comments in src/ call the person using the simulator "the reader"
priority: P3
effort: L
status: done
classes: defect, docs
feature: prose-quality
milestone: v0.7.0
touches: src/anesthesia_sim, tests
deferred-from: v0.7.0 - filed 2026-11-28 after the freeze; no user sees it, so it is deferred rather than holding the release
added: 2026-11-28
closed: 2026-11-29
pr: 2391
payoff: a developer reading a docstring can tell the person using the simulator from the person reading the code
verify: ! grep -qF "the reader's price" src/anesthesia_sim/app/agent_cost.py
---

**Problem.** Docstrings and comments in src/ call the person using the simulator "the reader"

**Found 2026-11-28 by `PL-4VHG`**, which changed "the reader" to "the user"
in the specification documents and in the three refusal messages under
`src/anesthesia_sim/layout/` that said it. No string that the interface
shows or a refusal raises says "reader" any more: an `ast` scan of every
string literal in `src/` that is not a docstring found none outside "screen
reader". Docstrings and comments still do. A whole-word count of "the
reader", "a reader", "reader's" and "readers" gives 701 in 65 files under
`src/`, on the branch of pull request 2378 and the documents branch after it.
Examples are the module docstring of `src/anesthesia_sim/app/qt_agent_cost.py`
and the "the reader's price" docstrings in `src/anesthesia_sim/app/agent_cost.py`.

**Why it matters.** The project owner decided on 2026-11-27 that the person
using the simulator is "the user" everywhere (`PL-PGVL`). In a docstring,
whose reader is a developer, "the reader" can mean either that developer or
the person at the screen, and a developer has to work out which.

**What to do.** Change each use that means the person using the simulator to
"the user" or "a user". Keep "reader" where it means someone reading the code
or a document, a screen reader, or a function that reads a value. The tests
under `tests/` carry the same word in their docstrings and are in scope. Work
file by file, because many uses mean the code's reader. A docstring change
alone moves no value, so the change merges on green.

**Done when.** No docstring or comment under `src/` or `tests/` calls the
person using the simulator "the reader" or "a reader", and the item lists
each file it checked.

**Done 2026-11-29.** A scan read every comment and every bare string, docstrings
included, in each `.py` file under `src/` and `tests/`, and found 1,380 uses
of "reader" or "readers" outside "screen reader" and outside paths such as
`.claude/rules/ui-reader.md`. Each use was read in its sentence. 1,091 lines
now say "user" where the word meant the person using the simulator, three of
them reworded by hand because "a user of the refusal" reads badly
(`core/exceptions.py`'s `SettingLimit`, `app/run_series.py` and
`core/concentration.py`). The script that did the replacement changed only
words inside comments and docstrings, so no string the interface shows or a
test compares changed.

Kept as "reader", 283 uses:

1. Every use in the 32 test files that do not import the simulator, such as
   `tests/unit/test_doc_check.py`. There the word means a person reading a
   document, or a function that reads a file. Two of them,
   `tests/unit/test_contrast_check.py` and `tests/unit/test_diff_mutation.py`,
   hold the simulator's imports only inside the source text they test, so the
   first change took them for simulator tests. The arming check named them,
   and both are back to their wording on `main`.
2. A person reading the code or a data file, or a function that reads a
   value or a file, in these files under `src/anesthesia_sim/`: `app/area_layout.py`,
   `app/bookmarks.py`, `app/control_record.py`, `app/controller.py`,
   `app/simulation_view.py`, `app/theme.py`, `app/view_contract.py`,
   `app/view_registry.py`, `app/wash_in.py`, `core/agent_simulation_validation.py`,
   `core/circuit.py`, `core/concentration.py`, `core/governing_equations.py`,
   `core/liquid_agent.py`, `core/mac.py`, `core/matrix_exponential.py`,
   `core/parameters.py`, `core/prediction.py`, `core/run_definition.py`,
   `core/stored_states.py`, `core/tissue.py`, `core/uptake_system.py`,
   `layout/migrations.py`, `layout/model.py`, `layout/serialization.py`,
   `layout/store.py` and `layout/tree.py`.
3. The same senses in these simulator tests: `benchmarks/test_frame_cost.py`,
   `integration/controller/test_controller_branching.py`,
   `integration/controller/test_controller_stored_states.py`,
   `integration/controller/test_controller_supported_length.py`,
   `unit/test_chart_frame.py`, `unit/test_layout_model.py`,
   `unit/test_layout_serialization.py`, `unit/test_layout_shipped.py`,
   `unit/test_parameters.py`, `unit/test_simulation.py`,
   `unit/test_supported_ranges.py`, `unit/test_uptake_system_failure.py`,
   `unit/test_user_files.py` and `unit/test_wash_in.py`.
4. A reader of a specification document or of a validation test, such as
   "the numbers a reader is told" about a published table, in
   `tests/reference/test_control_resolution.py`,
   `test_displayed_precision_figures.py`, `test_interface_figures.py`,
   `test_known_limitations_figures.py`,
   `test_late_washout_against_published_fits.py`,
   `test_parameter_source_figures.py`,
   `test_published_wash_in_and_elimination.py`,
   `test_solver_error_figures.py` and `test_supported_input_range_figures.py`,
   and the same sense in `tests/unit/test_playback.py`. The first blind
   review pass found two of the last four, which the first change had wrongly
   altered, and a check of the rest of `tests/reference/` found the other two.
5. The four quotations of `ROADMAP.md`'s heading "Completed: v0.6.0 - the
   layout is the reader's", in `app/area_layout.py`, `app/view_contract.py`
   and `app/view_registry.py`, because the cited heading still says it.

The files changed are these, under `src/anesthesia_sim/` or `tests/`:
`app/agent_cost.py`, `app/area_layout.py`, `app/bookmarks.py`,
`app/chart_frame.py`, `app/chart_time_base.py`, `app/compartment_schematic.py`,
`app/compartment_selection.py`, `app/control_record.py`,
`app/control_timeline.py`, `app/controller.py`, `app/dashboard_frame.py`,
`app/display_units.py`, `app/failures.py`, `app/formatting.py`, `app/main.py`,
`app/pinned_heading.py`, `app/playback.py`, `app/preferences.py`,
`app/qt_agent_cost.py`, `app/qt_agent_price.py`, `app/qt_chart.py`,
`app/qt_schematic.py`, `app/qt_widgets.py`, `app/run_presentation.py`,
`app/run_series.py`, `app/run_surfaces.py`, `app/run_view.py`,
`app/simulation_view.py`, `app/stylesheets.py`, `app/theme.py`,
`app/unconditional_set.py`, `app/view_contract.py`, `app/view_registry.py`,
`app/views.py`, `app/wash_in.py`, `app/workspace_tabs.py`, `app_metadata.py`,
`core/concentration.py`, `core/exceptions.py`, `core/governing_equations.py`,
`core/liquid_agent.py`, `core/parameters.py`, `core/run_definition.py`,
`core/validation.py`, `data/workspaces/__init__.py`, `layout/__init__.py`,
`layout/exceptions.py`, `layout/migrations.py`, `layout/model.py`,
`layout/run_identity.py`, `layout/shipped.py`, `layout/sizing.py`,
`layout/store.py`, `layout/tree.py`, `layout/workspace.py`, `user_files.py`,
`benchmarks/frame_cost.py`, `benchmarks/readme_screenshot.py`,
`benchmarks/style_trial.py`, `benchmarks/style_trial_checks.py`,
`integration/controller/test_controller_bookmarks.py`,
`integration/controller/test_controller_branching.py`,
`integration/controller/test_controller_control_timeline.py`,
`integration/controller/test_controller_discard.py`,
`integration/controller/test_controller_run_definition.py`,
`integration/controller/test_controller_running.py`,
`integration/simulation_view/simulation_view_support.py`,
`integration/simulation_view/test_simulation_view_bookmarks.py`,
`integration/simulation_view/test_simulation_view_branch_control.py`,
`integration/simulation_view/test_simulation_view_branch_display.py`,
`integration/simulation_view/test_simulation_view_branch_refusals.py`,
`integration/simulation_view/test_simulation_view_charts.py`,
`integration/simulation_view/test_simulation_view_comparison.py`,
`integration/simulation_view/test_simulation_view_foreground.py`,
`integration/simulation_view/test_simulation_view_halt.py`,
`integration/simulation_view/test_simulation_view_held_window.py`,
`integration/simulation_view/test_simulation_view_loops.py`,
`integration/simulation_view/test_simulation_view_new_case.py`,
`integration/simulation_view/test_simulation_view_page.py`,
`integration/simulation_view/test_simulation_view_readouts.py`,
`integration/simulation_view/test_simulation_view_run_stops_itself.py`,
`integration/simulation_view/test_simulation_view_run_values.py`,
`integration/simulation_view/test_simulation_view_two_runs.py`,
`integration/simulation_view/test_simulation_view_whole_interface.py`,
`integration/test_agent_cost_view.py`,
`integration/test_chart_screen_scale.py`,
`integration/test_compartment_schematic_view.py`,
`integration/test_dark_appearance.py`, `integration/test_failed_start_over.py`,
`integration/test_failure_log.py`, `integration/test_interface_wording.py`,
`integration/test_keyboard_focus.py`, `integration/test_layout_adapter.py`,
`integration/test_layout_keyboard.py`, `integration/test_layout_safety.py`,
`integration/test_qt_chart.py`, `integration/test_qt_rendering.py`,
`integration/test_qt_widgets.py`, `integration/test_run_surfaces.py`,
`integration/test_view_chooser.py`, `integration/test_view_contract.py`,
`integration/test_workspace_saving.py`, `integration/test_workspace_tabs.py`,
`reference/test_control_resolution.py`, `reference/test_coupled_dynamics.py`,
`reference/test_sevo_patient.py`, `unit/test_agent_cost.py`,
`unit/test_agent_simulation_validation.py`, `unit/test_app_metadata.py`,
`unit/test_bootstrap.py`, `unit/test_chart_frame.py`,
`unit/test_chart_time_base.py`, `unit/test_checked_number.py`,
`unit/test_compartment_primitives.py`, `unit/test_compartment_schematic.py`,
`unit/test_compartment_selection.py`,
`unit/test_control_timeline.py`, `unit/test_dashboard_frame.py`,
`unit/test_display_units.py`,
`unit/test_exceptions.py`, `unit/test_formatting.py`,
`unit/test_governing_equations.py`, `unit/test_layout_migrations.py`,
`unit/test_layout_serialization.py`, `unit/test_layout_shipped.py`,
`unit/test_layout_store.py`, `unit/test_patient.py`, `unit/test_playback.py`,
`unit/test_preferences.py`, `unit/test_readme_claims.py`,
`unit/test_run_presentation.py`, `unit/test_run_series.py`,
`unit/test_supported_ranges.py`, `unit/test_uptake_system_failure.py`,
`unit/test_user_files.py`, `unit/test_view_registry.py`,
`unit/test_wash_in.py`.
